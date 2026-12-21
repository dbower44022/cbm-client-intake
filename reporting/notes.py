"""Release notes in Help, the chapter's side (prds/132-release-notes-plan.md,
task 3; rulings RN1 to RN3, RN6).

The notes are published once on the central system (RN4, ``central/
release_notes.py``) and read here over the chapter's existing connection,
through the chapter API's ``release_notes`` (1.6). **This server decides who
reads what** (the central system serves every note to every chapter):

- every signed-in member reads each week's executive note (RN2);
- a member of a team in ``SYSTEM_MANAGEMENT_ALLOWED_TEAMS`` (the System
  Management Team, RN3), and a CRM administrator, who passes every team gate,
  also reads each week's technical note;
- a technical note asked for by anyone else answers 404 in the same words as
  a missing note (``NOT_FOUND``).

The list is kept for ten minutes per process (build choice 5), so a publish
shows within ten minutes; a failed read is never kept. The browser receives
only the notes the member may read, each drawn from its Markdown here by
``core/note_render.py``, without its change log (build choice 2), and sent
as a tree of whitelisted tags and text that the page builds node by node: no
HTML crosses the connection, and none is parsed on the page.

Behind ``RELEASE_NOTES``, read per request; off, Help has no section and the
endpoints answer 404 (``reporting/router.py``).
"""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

from assignments.auth import is_member
from central import contract

from . import service

log = logging.getLogger("cbm_intake.reporting")

#: How long the list is kept, in seconds (build choice 5).
CACHE_SECONDS = 600
KINDS = ("executive", "technical")

NOT_FOUND = "This release note does not exist or you do not have access to it."
#: The chapter is not connected to central services (the plan's design, UI-29).
UNCONNECTED = ("Release notes come from the network's central services, which this chapter is not "
               "connected to. Ask your chapter's administrator.")
#: The central system is older than the endpoint, or has not switched release
#: notes on.
OLDER = ("Release notes come from the network's central services, which do not offer them yet. "
         "Ask your chapter's administrator.")
FAILED = "Release notes could not load."

_cache: dict[str, Any] = {"url": None, "at": 0.0, "notes": None}


def clear_cache() -> None:
    _cache.update({"url": None, "at": 0.0, "notes": None})


class NotShown(Exception):
    """Release notes cannot be read here now. ``state`` is ``unconnected``,
    ``older`` or ``failed``; the message is the words to show."""

    def __init__(self, state: str, words: str):
        super().__init__(words)
        self.state = state


def may_read_technical(settings: Any, user: dict[str, Any]) -> bool:
    """The System Management Team, or a CRM administrator (RN2, RN3)."""
    return is_member(user, settings.system_management_allowed_teams_list)


def state(settings: Any, link: Optional[dict[str, Any]]) -> str:
    """``ready``, ``unconnected`` or ``older``, from the link alone."""
    link = link or {}
    url = service._url(settings)
    if not (getattr(settings, "central_reporting", False) and url and link.get("token")
            and link.get("central_url") == url):
        return "unconnected"
    if not contract.offers(link.get("central_api_version") or "", "release_notes"):
        return "older"
    return "ready"


async def fetch(settings: Any, store: Any, *, transport: Any = None,
                now: Optional[float] = None) -> list[dict[str, Any]]:
    """Every published note, newest week first, from the cache when it is
    under ten minutes old. Raises :class:`NotShown`."""
    link = (await store.get() or {}) if store is not None else {}
    where = state(settings, link)
    if where == "unconnected":
        raise NotShown(where, UNCONNECTED)
    if where == "older":
        raise NotShown(where, OLDER)
    url = service._url(settings)
    clock = time.monotonic() if now is None else now
    if _cache["notes"] is not None and _cache["url"] == url and clock - _cache["at"] < CACHE_SECONDS:
        return _cache["notes"]
    try:
        answer = await service.ask_central(settings, store, "release_notes", {}, transport=transport)
    except service.Unavailable as exc:
        if getattr(exc, "status", 0) == 404:
            # The central system's own switch is off: as good as older.
            raise NotShown("older", OLDER)
        log.warning("release notes: the central system did not answer: %s", exc)
        raise NotShown("failed", FAILED)
    notes = [n for n in (answer.get("notes") or []) if isinstance(n, dict) and n.get("id")
             and n.get("kind") in KINDS]
    _cache.update({"url": url, "at": clock, "notes": notes})
    return notes


def _entry(note: dict[str, Any]) -> dict[str, Any]:
    return {"id": str(note["id"]), "kind": note["kind"], "title": str(note.get("title") or ""),
            "revision": str(note.get("revision") or ""), "updatedAt": str(note.get("updatedAt") or "")}


def weeks(notes: list[dict[str, Any]], technical: bool) -> list[dict[str, Any]]:
    """The weeks a member may read, newest first, each with its executive
    note and, for a reader of technical notes, its technical note. A week
    with nothing the member may read is left out."""
    by_week: dict[str, dict[str, Any]] = {}
    for n in notes:
        if n["kind"] == "technical" and not technical:
            continue
        start = str(n.get("weekStart") or "")
        week = by_week.setdefault(start, {"weekStart": start, "weekEnd": str(n.get("weekEnd") or ""),
                                          "executive": None, "technical": None})
        week[n["kind"]] = _entry(n)
    return sorted(by_week.values(), key=lambda w: w["weekStart"], reverse=True)


def find(notes: list[dict[str, Any]], note_id: str, technical: bool) -> Optional[dict[str, Any]]:
    """The note with ``note_id`` if the member may read it, else None: a
    technical note is as missing to anyone outside the gate."""
    for n in notes:
        if str(n["id"]) == str(note_id):
            if n["kind"] == "technical" and not technical:
                return None
            return n
    return None


def page(note: dict[str, Any]) -> dict[str, Any]:
    """One note as Help shows it: drawn from its Markdown, the title left to
    the pop-up, the change log left off. ``body`` is the drawn note as a
    tree of whitelisted tags and text (``core.note_render.nodes``), which
    Help builds node by node and never parses as HTML."""
    from core.note_render import nodes

    return {**_entry(note), "weekStart": str(note.get("weekStart") or ""),
            "weekEnd": str(note.get("weekEnd") or ""),
            "body": nodes(str(note.get("markdown") or ""))}
