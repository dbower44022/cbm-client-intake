"""The rules the shared email templates add to the review's own
(prds/179-review-email-templates-plan.md, task 4; RT1, RT4, RT5).

Everything about drafts, approval and the Discussion is in
``comms/template_review.py``, the same code a chapter's own templates go
through. Here is only what is different on the central system:

- **The Marketing role** writes, discusses, approves and releases. Nobody
  approves their own draft; a person is known by their chapter and their user
  id there, so the same user id in two chapters is two people.
- **The approval is always required** (:class:`SharedRules`): a constant, read
  from no setting.
- **A release that names a chapter in plain words is stopped**
  (:func:`chapters_named`); ``[[orgName]]`` and ``[[orgAbbr]]`` take the name's
  place.
- **Retiring** takes a template off the shared list and from no chapter. A
  template the applications find by its name is not retired.
- **What a chapter is told**: the released templates, never a draft; who in
  that chapter a review waits for; and it tells which templates it has a local
  version of, never the wording.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Iterable, Optional

from comms import template_editor as editor
from comms import template_review as review
from comms.template_drafts import now

ROLE = "marketing"
#: The name the actions carry in the central history.
CATEGORY = "Email templates"
OFF = "Shared email templates are not switched on at the central system."
NO_ROLE = ("The shared email templates are for the Marketing role. A central services administrator can grant it to you "
           "on the People tab.")
NO_FILE = "No released template carries this file."
MAX_LOCAL = 500


@dataclass(frozen=True)
class SharedRules:
    """What ``template_review`` and ``template_editor`` read from a chapter's
    settings, as it stands for the shared templates."""
    ops_reply_template: str = ""

    @property
    def template_approval_required(self) -> bool:
        return True

    @property
    def ops_allowed_teams_list(self) -> list[str]:
        return ["network's Marketing team"]

    @property
    def template_place(self) -> str:
        return "on the central system"


def rules(settings: Any) -> SharedRules:
    return SharedRules(ops_reply_template=settings.ops_reply_template)


def key(chapter_id: str, user_id: str) -> str:
    return f"{chapter_id}/{user_id}"


def person(who: dict[str, Any], name: str) -> review.Person:
    """The signed-in person, who holds the Marketing role."""
    return review.Person(key(who["chapterId"], who["userId"]), name, True)


def marketing(people: list[dict[str, Any]], chapters: dict[str, str]) -> list[dict[str, str]]:
    """Everyone with the Marketing role in a chapter still listed, as the
    review names them, for the author to choose whom to email."""
    out = [{"id": key(p["chapter_id"], p["user_id"]),
            "name": f"{p.get('name') or p.get('user_name') or 'Not named'} ({chapters[p['chapter_id']]})"}
           for p in people if ROLE in p["roles"] and p["chapter_id"] in chapters]
    return sorted(out, key=lambda p: p["name"].casefold())


# --- a chapter's name in plain words ------------------------------------------

_TAG = re.compile(r"<[^>]*>")
_BLOCK = re.compile(r"<\s*/?\s*(?:p|div|br|li|ul|ol|h[1-6]|table|tr|td|th|blockquote)\b[^>]*>", re.IGNORECASE)


def plain(body: str) -> str:
    """The body's words as a reader sees them: a name split by bold type is
    one name, and two paragraphs are not."""
    return re.sub(r"\s+", " ", html.unescape(_TAG.sub("", _BLOCK.sub(" ", body or "")))).replace("\u2019", "'")


def _says(text: str, words: str, *, as_written: bool) -> bool:
    words = re.sub(r"\s+", " ", words or "").strip().replace("\u2019", "'")
    return len(words) > 1 and bool(re.search(rf"(?<!\w){re.escape(words)}(?!\w)", text, 0 if as_written else re.IGNORECASE))


def chapters_named(wording: dict[str, Any], chapters: Iterable[dict[str, Any]]) -> list[str]:
    """Every chapter's name, abbreviation or short name found in the subject or
    the body, as it is listed. The name is found in any capitals, the two short
    forms only as they are written, so that an ordinary word is not taken for one."""
    text = plain(wording["subject"]) + " \n " + plain(wording["body"])
    out: dict[str, None] = {}
    for c in chapters:
        if _says(text, c["name"], as_written=False):
            out.setdefault(c["name"])
        else:
            for short in (c.get("abbreviation"), c.get("short_name")):
                if short and _says(text, short, as_written=True):
                    out.setdefault(short)
    return list(out)


def naming_words(names: list[str]) -> str:
    """Why a wording that names ``names`` is not released, or ``""``."""
    if not names:
        return ""
    return (f"This draft names a chapter in plain words: {', '.join(f'“{n}”' for n in names)}. Every chapter sends this "
            "template, so write [[orgName]] for the chapter's name or [[orgAbbr]] for its short form. Each chapter's own "
            "name is filled in when the email is sent.")


# --- the page -----------------------------------------------------------------


def _iso(value: Any) -> str:
    return value.astimezone(timezone.utc).isoformat() if isinstance(value, datetime) else ""


async def more(stores: Any, chapters: list[dict[str, Any]], page: dict[str, Any]) -> dict[str, Any]:
    """What the page of a shared template shows beside the review's own."""
    row = await stores.library.get(page["id"]) if page["id"] else None
    names = {c["id"]: c["name"] for c in chapters}
    local = [{"chapter": names.get(x["chapter_id"], "A chapter no longer listed"), "madeAt": _iso(x["made_at"])}
             for x in await stores.library.local() if row and x["template_id"] == row["id"]]
    draft = page["draft"]
    warning = naming_words(chapters_named(draft, chapters)) if draft else ""
    if draft and warning and not draft["why"]["release"]:
        draft["why"]["release"] = warning
    return {**page, "revision": row["revision"] if row else 0, "local": local, "warning": warning}


async def more_rows(stores: Any, listed: dict[str, Any]) -> dict[str, Any]:
    """The list's rows with each template's revision and local versions."""
    revisions = {r["id"]: r["revision"] for r in await stores.library.every()}
    count: dict[str, int] = {}
    for x in await stores.library.local():
        count[x["template_id"]] = count.get(x["template_id"], 0) + 1
    for row in listed["templates"]:
        row["revision"], row["local"] = revisions.get(row["id"], 0), count.get(row["id"], 0)
    return listed


async def release(client: Any, stores: Any, who: review.Person, shared: SharedRules, chapters: list[dict[str, Any]],
                  draft_id: str, *, version: int) -> review.Done:
    """The review's own release, after the check on chapters' names. The draft
    is read at the version the release will name, so what is checked is what
    is released."""
    draft = await review.load(stores.drafts, draft_id)
    if draft["version"] == version and not review.refusals(draft, who, shared)["release"]:
        words = naming_words(chapters_named(review.content(draft), chapters))
        if words:
            raise editor.EditorError(words)
    return await review.release(client, stores.drafts, who, shared, draft_id, version=version)


def preview(tpl: dict[str, Any], revision: int) -> dict[str, Any]:
    """A released template filled with the invented person, as a draft is."""
    subject, body = review.fill(tpl["subject"], editor.clean_body(tpl["body"]), review.INVENTED)
    return {**review.filled(subject, body), "attachments": [{"name": a["name"]} for a in tpl["attachments"]],
            "contactName": review.INVENTED["name"], "invented": True, "version": revision}


async def retire(client: Any, template_id: str, shared: SharedRules) -> dict[str, Any]:
    before = await editor.read_one(client, template_id, shared)
    if before["protected"]:
        raise editor.EditorError(
            f"“{before['name']}” cannot be retired. {before['protectedReason']} A new chapter needs it.")
    await client.delete(editor.ENTITY, template_id)
    return before


# --- what chapters ask (API 1.8) ----------------------------------------------


def _version(rows: list[dict[str, Any]]) -> str:
    """Changes with every release and every retirement."""
    marks = sorted((r["id"], r["revision"], bool(r["retired_at"])) for r in rows)
    return hashlib.sha256(json.dumps(marks).encode()).hexdigest()[:16]


async def version(library: Any) -> dict[str, Any]:
    rows = await library.every()
    return {"version": _version(rows), "count": sum(1 for r in rows if not r["retired_at"])}


async def released(library: Any) -> dict[str, Any]:
    rows = await library.every()
    return {
        "version": _version(rows),
        "templates": [{"id": r["id"], "name": r["name"], "subject": r["subject"], "body": r["body"],
                       "category": r["category"], "revision": r["revision"], "releasedAt": _iso(r["released_at"]),
                       "attachments": r["attachments"] or []} for r in rows if not r["retired_at"]],
        "retired": [{"id": r["id"], "name": r["name"], "retiredAt": _iso(r["retired_at"])}
                    for r in rows if r["retired_at"]]}


async def file(library: Any, file_id: str) -> dict[str, Any]:
    """A file a released template carries; any other answers LookupError in
    the same words, a file of an earlier revision included."""
    carried = {a["id"] for r in await library.every() if not r["retired_at"] for a in r["attachments"] or []}
    f = await library.file(file_id) if file_id in carried else None
    if f is None:
        raise LookupError(NO_FILE)
    return {"id": f["id"], "name": f["name"], "contentType": f["content_type"], "size": f["size"],
            "digest": f["digest"], "data": base64.b64encode(bytes(f["data"])).decode("ascii")}


def _when(value: Any) -> datetime:
    """The time a chapter says; now where it says none, or one still to come."""
    try:
        at = datetime.fromisoformat(str(value))
    except ValueError:
        return now()
    at = at if at.tzinfo else at.replace(tzinfo=timezone.utc)
    return min(at, now())


async def set_local(library: Any, chapter_id: str, sent: Any) -> int:
    """Keep which shared templates the chapter has a local version of. One the
    central system does not hold, or has retired, is left out."""
    if not isinstance(sent, list) or len(sent) > MAX_LOCAL:
        raise ValueError(f"The list of local versions must be a list of at most {MAX_LOCAL}.")
    live = {r["id"] for r in await library.every() if not r["retired_at"]}
    made = {str(x["id"]): _when(x.get("madeAt")) for x in sent if isinstance(x, dict) and str(x.get("id")) in live}
    await library.set_local(chapter_id, made)
    return len(made)


async def reviews(drafts: Any, people: list[dict[str, Any]], chapter_id: str, user_id: str = "") -> list[dict[str, Any]]:
    """For each of the chapter's people with the Marketing role: the drafts
    that wait for their review, and their own that were approved or returned."""
    open_now = sorted(await drafts.open_all(), key=lambda d: d["updated_at"])
    out = []
    for p in people:
        if p["chapter_id"] != chapter_id or ROLE not in p["roles"] or user_id not in ("", p["user_id"]):
            continue
        me = review.Person(key(chapter_id, p["user_id"]), "", True)
        waiting, decided = [], []
        for d in open_now:
            about = {"draftId": d["id"], "name": d["name"], "version": d["version"]}
            mine = review.is_author(d, me)
            if d["state"] == review.REVIEW and not mine:
                waiting.append({**about, "sentAt": _iso(d["submitted_at"]), "sentBy": d["submitted_by_name"] or "",
                                "named": me.id in {x["id"] for x in d["notify"] or []}})
            elif d["state"] in (review.APPROVED, review.RETURNED) and mine:
                step = d["state"]
                decided.append({**about, "state": step, "at": _iso(d[f"{step}_at"]), "by": d[f"{step}_by_name"] or ""})
        if waiting or decided:
            out.append({"userId": p["user_id"], "waiting": waiting, "decided": decided})
    return out


# --- the starting templates (RT8) ---------------------------------------------

#: Who the loaded drafts are by. No person, so that anyone in the group may
#: approve one they have not changed.
CONSOLE_ID = "console"


async def load_starting(stores: Any, templates: list[dict[str, str]], shared: SharedRules, by: str, *,
                        apply: bool) -> list[dict[str, str]]:
    """Put each starting template in review, once. ``{"name", "result",
    "reason"}`` for each, where ``result`` is ``loaded``, ``would load`` or
    ``held``. A template the central system holds already, released or retired,
    or as a draft, or that was loaded before under any name, is left as it is."""
    from .starting import draft_id

    library = {r["name"] for r in await stores.library.every()}
    drafted = {d["name"] for d in await stores.drafts.open_all()}
    console = review.Person(CONSOLE_ID, by, True)
    out = []
    for t in templates:
        line = {"name": t["name"], "result": "held", "reason": ""}
        out.append(line)
        if await stores.drafts.get(draft_id(t["name"])):
            line["reason"] = "it was loaded before"
        elif t["name"] in library:
            line["reason"] = "the central system already holds a template of this name"
        elif t["name"] in drafted:
            line["reason"] = "someone has a draft of this name"
        elif not apply:
            line["result"] = "would load"
        else:
            await review.insert_in_review(stores.drafts, console, draft_id(t["name"]), t)
            line["result"] = "loaded"
    return out
