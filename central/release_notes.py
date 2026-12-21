"""Release notes held on the central system (prds/132-release-notes-plan.md,
task 1; rulings RN1 to RN7, RN4 above all).

The repository's ``release-notes/`` folder is the source of every note. The
coordinator publishes a note here with the **publishing key**
(``scripts/publish_release_notes.py``, task 2); each chapter's application
fetches the list over its existing connection (the chapter API's
``release_notes``, API 1.6) and decides, on its own server, who sees which
note (task 3). The central system decides nothing about readers: it serves
every note to every enrolled, unsuspended chapter.

- **One note per week and kind** (``executive`` or ``technical``). A week is
  named by its Monday and its Sunday. Publishing the same week and kind again
  replaces the note and keeps its id and first publication time; the same text
  again changes nothing (``same``).
- **Only the key's hash is stored.** The key is issued by the console command
  ``python -m central.bootstrap publish-key``, printed once; a new one
  replaces the old, which is refused from then on.
- **Behind ``CENTRAL_RELEASE_NOTES``**, read per request: off, the publishing
  endpoint and the chapter endpoint answer 404 and the console command refuses.
- Every publish and every key issued is in the central system's own history,
  category *Release notes*.
"""

from __future__ import annotations

import hmac
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from core.enrollment import digest, new_token

from .service import Refused

KINDS: tuple[str, ...] = ("executive", "technical")
#: A note's Markdown at most, in characters: the longest technical note so far
#: is about a tenth of it.
MAX_MARKDOWN = 200_000
#: The publishing endpoint's body at most, in bytes.
MAX_BODY_BYTES = 1024 * 1024
CATEGORY = "Release notes"
#: Who a publish is recorded as in the central history.
PUBLISHER = "The publishing key"
#: Who a key issued in the console is recorded as (``bootstrap.CONSOLE``).
CONSOLE = "The deployment's console"

NO_KEY = ("No publishing key has been issued on this central system. Issue one in the "
          "deployment's console with: python -m central.bootstrap publish-key")
WRONG_KEY = ("The publishing key is not this central system's current key: it is wrong, or a "
             "newer one replaced it. Issue a new one in the deployment's console with: "
             "python -m central.bootstrap publish-key")

_REVISION = re.compile(r"^\d{1,4}(\.\d{1,4}){0,2}$")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _day(value: Any, name: str) -> date:
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value or "").strip())
    except ValueError:
        raise Refused(400, f"{name} must be a date written as YYYY-MM-DD.")


# --- the publishing key ----------------------------------------------------------------------


async def issue_key(notes: Any, people: Any, now: Optional[datetime] = None) -> str:
    """A new publishing key. Only its hash is kept; the old key stops working."""
    key = new_token()
    await notes.set_key_hash(digest(key), now=now)
    await people.add_history({
        "actor_name": CONSOLE, "category": CATEGORY, "action": "Issue publishing key",
        "summary": "Issued a new release notes publishing key in the deployment's console; "
                   "the previous key no longer works",
        "details": {}})
    return key


async def check_key(notes: Any, authorization: str) -> None:
    """Refuse with 401, in words, unless ``authorization`` carries the current key."""
    stored = await notes.key_hash()
    if not stored:
        raise Refused(401, NO_KEY)
    raw = str(authorization or "")
    key = raw[7:].strip() if raw.lower().startswith("bearer ") else ""
    if not key or not hmac.compare_digest(digest(key), stored):
        raise Refused(401, WRONG_KEY)


# --- a note ----------------------------------------------------------------------------------


def clean(body: dict[str, Any]) -> dict[str, Any]:
    """The note a publish carries, checked. Raises :class:`Refused` (400) in words.

    ``weekStart`` is the week's Monday; ``weekEnd``, when sent, must be its
    Sunday. ``kind`` is ``executive`` or ``technical``. ``title`` and
    ``markdown`` are required; ``revision`` is optional. Fields this central
    system does not know are ignored."""
    start = _day(body.get("weekStart"), "weekStart")
    if start.weekday() != 0:
        raise Refused(400, f"weekStart {start.isoformat()} is not a Monday: a week runs from "
                           "Monday through Sunday.")
    end = start + timedelta(days=6)
    if str(body.get("weekEnd") or "").strip() and _day(body.get("weekEnd"), "weekEnd") != end:
        raise Refused(400, f"weekEnd must be the Sunday of the week, {end.isoformat()}.")
    kind = str(body.get("kind") or "").strip().lower()
    if kind not in KINDS:
        raise Refused(400, "kind must be executive or technical.")
    title = " ".join(str(body.get("title") or "").split())
    if not title:
        raise Refused(400, "The note has no title.")
    if len(title) > 255:
        raise Refused(400, "The title is longer than 255 characters.")
    markdown = str(body.get("markdown") or "").replace("\r\n", "\n")
    if not markdown.strip():
        raise Refused(400, "The note has no text.")
    if len(markdown) > MAX_MARKDOWN:
        raise Refused(400, f"The note is longer than {MAX_MARKDOWN:,} characters.")
    revision = str(body.get("revision") or "").strip()
    if revision and not _REVISION.match(revision):
        raise Refused(400, "revision must be a number such as 0.2 or 1.0.")
    return {"week_start": start, "week_end": end, "kind": kind, "title": title,
            "revision": revision, "markdown": markdown}


def _iso(value: Any) -> str:
    return value.isoformat() if isinstance(value, (date, datetime)) else str(value or "")


def view(row: dict[str, Any]) -> dict[str, Any]:
    """A note as the API answers it, the Markdown included."""
    return {"id": row["id"], "weekStart": _iso(row["week_start"]), "weekEnd": _iso(row["week_end"]),
            "kind": row["kind"], "title": row["title"], "revision": row.get("revision") or "",
            "markdown": row["markdown"], "publishedAt": _iso(row["first_published_at"]),
            "updatedAt": _iso(row["published_at"])}


def _order(row: dict[str, Any]) -> tuple:
    return (-_day(row["week_start"], "weekStart").toordinal(), KINDS.index(row["kind"])
            if row["kind"] in KINDS else len(KINDS))


async def listing(notes: Any) -> list[dict[str, Any]]:
    """Every published note, newest week first, the executive note before the
    technical one."""
    return [view(r) for r in sorted(await notes.list(), key=_order)]


async def publish(notes: Any, people: Any, body: dict[str, Any],
                  now: Optional[datetime] = None) -> dict[str, Any]:
    """Publish one note (the publishing key already checked). Answers the note
    and ``result``: ``new``, ``changed`` or ``same``."""
    values = clean(body)
    row, result = await notes.put(values, now=now or _now())
    if result != "same":
        week = f"{values['week_start'].isoformat()} to {values['week_end'].isoformat()}"
        await people.add_history({
            "actor_name": PUBLISHER, "category": CATEGORY,
            "action": "Publish release note" if result == "new" else "Correct release note",
            "summary": f"{'Published' if result == 'new' else 'Republished'} the {values['kind']} "
                       f"release note for the week of {week}"
                       + (f", revision {values['revision']}" if values["revision"] else ""),
            "details": {"noteId": row["id"], "weekStart": values["week_start"].isoformat(),
                        "kind": values["kind"], "revision": values["revision"]}})
    return {"result": result, "note": view(row)}
