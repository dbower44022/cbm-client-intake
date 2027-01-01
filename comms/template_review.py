"""Reviewing an email template before it is released (``TEMPLATE_REVIEW``;
prds/179-review-email-templates-plan.md, task 1; rulings RT1, RT4 and RT5).

EVERY RULE OF THE REVIEW IS IN THIS MODULE, and each is enforced here, on the
server. The page only draws what this module answers.

- A draft is kept in the application's database (``comms/template_drafts.py``)
  and never in the CRM, so the wording in use does not change, and no email
  window and no automatic email can find a draft, until the release.
- The states: *Draft*, *In review*, *Returned*, *Approved*; a release or a
  discard closes the draft. One open draft for each template.
- **Nobody approves a draft they wrote.** An author is anyone who saved it, a
  file added or removed included. Who is acting comes from the sign-in
  (:func:`person`) and from nothing the page sends.
- A save after the approval cancels it. A save while the draft is in review
  leaves it there, and an approval names the version it was read at, so nobody
  approves a wording they have not seen.
- Approve and Release are two steps. The author or the approver releases.
- The release reads the CRM again. If the wording there is no longer the one
  the draft started from, the release stops and hands back both wordings
  (:class:`WordingChanged`).
- ``named_templates()`` protects names here as it does in the editor.
- The Discussion (task 2, ``comms/template_comments.py``): anyone who may open
  the editor may comment on an open draft, with or without a picture, and may
  mark a comment dealt with or open again. A comment is never edited, carries
  the version it was made on, and makes nobody an author. An approval names
  the open comments its page showed, so nobody approves past one they have not
  seen. Comments are kept after a release and go with a discarded draft.

Who approves: the Marketing Admin Team and CRM administrators (the plan), the
team read from ``OPS_ALLOWED_TEAMS`` as ``feedback/config.py`` reads it.

The functions that change something return a :class:`Done`, which holds what
the action log needs; the router writes the log.

Preview of a draft: :func:`preview` says why it does not use the CRM.

The central system's shared templates (task 4, ``central/templates/``) go
through the same rules. What a rule reads from the settings (the reviewers'
name, whether an approval is required, where the templates are kept) comes from
the object given as ``settings``: a chapter's own, or ``SharedRules``. In this
module "the CRM" is whatever ``client`` answers for.

The Reminders and the email to the people an author names (task 3) are
``template_reminders.py``, which reads ``submitted_*``, ``approved_*``,
``returned_*`` and ``notify``.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import html
import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional, Sequence

from core.config import Settings
from core.espo import EspoError, is_not_found
from core.history import value_changes

from . import template_editor as editor
from .template_drafts import OpenDraftExists, now
from .template_editor import EditorError
from .templates import leftover_tokens

log = logging.getLogger("cbm_intake.comms.template_review")

DRAFT, REVIEW, RETURNED, APPROVED = "draft", "review", "returned", "approved"
RELEASED, DISCARDED = "released", "discarded"
#: The states of an open draft, as the page names them.
STATE_LABELS = {DRAFT: "Draft", REVIEW: "In review", RETURNED: "Returned", APPROVED: "Approved"}
#: What the action log calls "no open draft".
IN_USE = "In use"

MAX_FILE = 10 * 1024 * 1024       # the page's own limit for one file
MAX_FILES = 20 * 1024 * 1024      # what one email may carry
MAX_COMMENT = 4000
MAX_PICTURE = 1_500_000           # as the report form's (central/reports.py)
MAX_PICTURE_TEXT = 1000

#: What a file's first bytes say it is. Only these are ever served as what they
#: are; anything else is a download the browser does not interpret.
_KINDS = ((b"\x89PNG\r\n\x1a\n", "image/png"), (b"\xff\xd8\xff", "image/jpeg"),
          (b"GIF87a", "image/gif"), (b"GIF89a", "image/gif"), (b"%PDF-", "application/pdf"))
PICTURE_KINDS = ("image/png", "image/jpeg")

CONTENT = ("name", "subject", "body", "categoryId", "categoryName", "attachments")
FIELD_WORDS = {"name": "Name", "subject": "Subject", "body": "Body",
               "categoryId": "Category", "attachments": "Attachments"}


class WordingChanged(EditorError):
    """The CRM's wording is not the one the draft started from."""

    def __init__(self, message: str, *, draft: dict[str, Any], crm: dict[str, Any], changed: list[str]) -> None:
        super().__init__(message, 409)
        self.draft, self.crm, self.changed = draft, crm, changed


@dataclass(frozen=True)
class Person:
    """Who is acting, from their sign-in."""
    id: str
    name: str
    reviewer: bool


@dataclass
class Done:
    """What was done, for the answer and the action log."""
    draft: dict[str, Any]
    action: str = ""             # "" = nothing changed, nothing to record
    summary: str = ""
    fields: dict[str, Any] = field(default_factory=dict)
    body_changed: bool = False


def reviewer_teams(settings: Settings) -> list[str]:
    return list(getattr(settings, "ops_allowed_teams_list", None) or ["Marketing Admin Team"])


def person(user: dict[str, Any], settings: Settings) -> Person:
    from assignments.auth import is_member

    user_id = str(user.get("userId") or "")
    if not user_id:
        raise EditorError("Your sign-in does not say who you are. Sign out, then sign in again.", 401)
    return Person(user_id, str(user.get("name") or user.get("userName") or ""),
                  is_member(user, reviewer_teams(settings)))


def place(settings: Any) -> str:
    """Where the templates in use are kept, in words."""
    return getattr(settings, "template_place", "") or "in the CRM"


# --- wordings -----------------------------------------------------------------


def wording(tpl: dict[str, Any]) -> dict[str, Any]:
    """A template as :func:`template_editor.read_one` gives it, as a wording."""
    return {**{k: tpl.get(k) or "" for k in CONTENT[:-1]},
            "attachments": [{"id": a["id"], "name": a["name"]} for a in tpl.get("attachments") or []]}


def content(draft: dict[str, Any]) -> dict[str, Any]:
    """A draft's row as a wording."""
    return {"name": draft["name"], "subject": draft["subject"], "body": draft["body"],
            "categoryId": draft["category_id"], "categoryName": draft["category_name"],
            "attachments": list(draft["attachments"] or [])}


def _columns(c: dict[str, Any]) -> dict[str, Any]:
    return {"name": c["name"], "subject": c["subject"], "body": c["body"], "category_id": c["categoryId"],
            "category_name": c["categoryName"], "attachments": c["attachments"]}


def _text(value: Any) -> str:
    """A text as a reader sees it: the CRM gives an empty text back as null
    and may change line endings and trailing spaces."""
    return "\n".join(line.rstrip() for line in str(value or "").replace("\r\n", "\n").split("\n")).strip()


def _compared(c: dict[str, Any], key: str) -> Any:
    if key == "attachments":
        return sorted(a.get("id") or a.get("file") or "" for a in c["attachments"])
    return _text(c[key])


def differences(a: dict[str, Any], b: dict[str, Any]) -> list[str]:
    """The fields in which two wordings differ."""
    return [k for k in FIELD_WORDS if _compared(a, k) != _compared(b, k)]


def mark(c: dict[str, Any]) -> str:
    """A short mark of a wording: the page sends back the one it showed, so
    the server knows whether the CRM's wording has moved since."""
    return hashlib.sha256(json.dumps([_compared(c, k) for k in FIELD_WORDS]).encode()).hexdigest()[:32]


def _already_released(crm: dict[str, Any], draft: dict[str, Any]) -> bool:
    """Whether the CRM holds the draft's wording already: a release that wrote
    to the CRM and was cut off before it was recorded."""
    if [k for k in differences(crm, draft) if k != "attachments"]:
        return False
    return (sorted(a["name"] for a in crm["attachments"]) == sorted(a["name"] for a in draft["attachments"])
            and {a["id"] for a in draft["attachments"] if a.get("id")} <= {a["id"] for a in crm["attachments"]})


# --- what the page is given ---------------------------------------------------


def _stamp(value: Any) -> str:
    """A time as the CRM writes one, which is what the page reads."""
    return value.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S") if isinstance(value, datetime) else ""


def _authors(draft: dict[str, Any]) -> list[dict[str, str]]:
    return list(draft["authors"] or [])


def is_author(draft: dict[str, Any], who: Person) -> bool:
    return any(a["id"] == who.id for a in _authors(draft))


def view(draft: dict[str, Any], who: Person, settings: Settings) -> dict[str, Any]:
    out = {"id": draft["id"], "templateId": draft["template_id"] or "", "state": draft["state"],
           "stateLabel": STATE_LABELS.get(draft["state"], ""), "version": draft["version"], **content(draft),
           "authors": [a["name"] for a in _authors(draft)], "isAuthor": is_author(draft, who),
           "why": refusals(draft, who, settings),
           "returnComment": (draft["return_comment"] or "") if draft["state"] == RETURNED else ""}
    for step in ("updated", "submitted", "approved", "returned"):
        out[step + "At"] = _stamp(draft[step + "_at"])
        out[step + "ByName"] = draft[step + "_by_name"] or ""
    return out


async def page(client: Any, store: Any, who: Person, settings: Settings, *, template_id: str = "",
               draft: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """One template's page: the wording in use, its open draft, and whether
    the wording in use was changed outside the review."""
    if draft is None and template_id:
        draft = await store.open_for(template_id)
    template_id = template_id or (draft or {}).get("template_id") or ""
    base = (draft or {}).get("base")
    tpl: dict[str, Any] = {}
    gone = False
    if template_id:
        try:
            tpl = await editor.read_one(client, template_id, settings)
        except EspoError as exc:
            gone = draft is not None and is_not_found(exc)
            if not gone:
                raise
    if not tpl:
        reason = editor.protected_reason((base or {}).get("name"), settings)
        tpl = {"id": template_id, **(base or {k: "" for k in CONTENT[:-1]} | {"attachments": []}),
               "protected": bool(reason), "protectedReason": reason, "has": await editor.shape(client)}
        changed: list[str] = []
        since = ""
    else:
        released = None if draft else await store.last_released(template_id)
        known = base if draft else (released or {}).get("released_wording")
        changed = differences(known, wording(tpl)) if known else []
        since = _stamp((released or {}).get("released_at"))
    return {**tpl, "review": True, "mark": mark(wording(tpl)), "gone": gone,
            "draft": view(draft, who, settings) if draft else None,
            "changedOutside": [FIELD_WORDS[k] for k in changed], "releasedAt": since,
            "reviewer": who.reviewer, "reviewers": _teams(settings)}


async def list_page(client: Any, store: Any, *, states: Sequence[str] = (), q: str = "", category_id: Any = "",
                    which: str = "", offset: int = 0, limit: int = editor.PAGE_SIZE, order_by: str = "name",
                    order: str = "asc", settings: Settings) -> dict[str, Any]:
    """The editor's list with each template's open draft. Drafts of new
    templates, which the CRM does not have yet, come first; ``states`` keeps
    the templates whose draft is in one of them."""
    from core import grid_filters

    every = await store.open_all()
    drafts = [d for d in every if not states or d["state"] in states]
    by_template = {d["template_id"]: d for d in drafts if d["template_id"]}
    names = editor.set_names(which)
    categories, blank = grid_filters.split([category_id] if isinstance(category_id, str) else category_id or ())
    new = [d for d in drafts if not d["template_id"]]
    needle = q.strip().casefold()
    new = [d for d in new
           if (not needle or needle in d["name"].casefold() or needle in d["subject"].casefold())
           and (names is None or d["name"] in names)
           and (not (categories or blank) or d["category_id"] in categories or (blank and not d["category_id"]))]
    column = {"subject": "subject", "modifiedAt": "updated_at"}.get(order_by, "name")
    new.sort(key=lambda d: d[column].casefold() if isinstance(d[column], str) else d[column], reverse=order == "desc")

    limit = max(1, min(int(limit or editor.PAGE_SIZE), editor.MAX_PAGE))
    first = new[offset:offset + limit]
    room = limit - len(first)
    out = await editor.list_page(
        client, q=q, category_id=category_id, which=which, offset=max(0, offset - len(new)), limit=max(1, room),
        order_by=order_by, order=order, settings=settings, ids=list(by_template) if states else None)
    rows = out["templates"][:room]
    for row in rows:
        d = by_template.get(row["id"])
        row["draft"] = {"id": d["id"], "state": d["state"], "stateLabel": STATE_LABELS[d["state"]]} if d else None
    out["templates"] = [{
        "id": "", "name": d["name"], "subject": d["subject"], "categoryId": d["category_id"],
        "categoryName": d["category_name"], "modifiedAt": _stamp(d["updated_at"]),
        "modifiedByName": d["updated_by_name"] or "", "createdByName": d["created_by_name"] or "",
        "protected": False, "protectedReason": "", "isNew": True,
        "draft": {"id": d["id"], "state": d["state"], "stateLabel": STATE_LABELS[d["state"]]},
    } for d in first] + rows
    out["total"] += len(new)
    if out.get("allTotal") is not None:
        out["allTotal"] += len([d for d in every if not d["template_id"]])
    out["offset"] = offset
    return out


# --- the checks every change goes through -------------------------------------


async def load(store: Any, draft_id: str) -> dict[str, Any]:
    """The open draft, or the words for why there is none."""
    draft = await store.get(draft_id)
    if draft is None:
        raise EditorError("This draft no longer exists. Go back to the list.", 404)
    if draft["closed_at"] is not None:
        what = "was released" if draft["state"] == RELEASED else "was discarded"
        raise EditorError(f"This draft {what} while you had it open. Go back to the list and open the "
                          "template again.", 409)
    return draft


def _moved(draft: dict[str, Any]) -> EditorError:
    return EditorError(
        f"{draft['updated_by_name'] or 'Someone'} changed this draft while you had it open: it is now version "
        f"{draft['version']}, {STATE_LABELS[draft['state']]}. Nothing you pressed was done. Copy anything you "
        "typed, then open the draft again.", 409)


async def _at(store: Any, draft_id: str, version: int) -> dict[str, Any]:
    """The open draft, if it is still at the version the page showed."""
    draft = await load(store, draft_id)
    if draft["version"] != version:
        raise _moved(draft)
    return draft


async def _change(store: Any, draft: dict[str, Any], values: dict[str, Any]) -> dict[str, Any]:
    got = await store.change(draft["id"], version=draft["version"], state=draft["state"], values=values)
    if got is None:
        raise await _overtaken(store, draft)
    return got


async def _overtaken(store: Any, draft: dict[str, Any]) -> EditorError:
    """Why the store refused a change to ``draft`` as it was read."""
    current = await load(store, draft["id"])
    if current["version"] == draft["version"] and current["state"] == draft["state"]:
        return EditorError("This draft is being released just now. Open it again in a few minutes.", 409)
    return _moved(current)


def _by(step: str, who: Optional[Person]) -> dict[str, Any]:
    return {f"{step}_at": now() if who else None, f"{step}_by_id": who.id if who else None,
            f"{step}_by_name": who.name if who else None}


def _log_view(c: Optional[dict[str, Any]], state: str, version: Any) -> dict[str, Any]:
    c = c or {}
    return {"name": c.get("name") or "", "subject": c.get("subject") or "",
            "categoryName": c.get("categoryName") or "",
            "attachments": ", ".join(a["name"] for a in c.get("attachments") or []),
            "state": state, "version": version}


def _changes(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Old and new values for the action log, always both. The body's change
    is noted and its text never stored (editor plan, decision 9)."""
    return value_changes(before, after, tuple(after))


def _done(before: Optional[dict[str, Any]], after: dict[str, Any], action: str, summary: str, *,
          started_from: Optional[dict[str, Any]] = None, **more: Any) -> Done:
    """A :class:`Done` from the draft's row before (``None``: a new draft,
    which ``started_from`` the wording in use) and after."""
    old = content(before) if before else started_from
    was = _log_view(old, STATE_LABELS[before["state"]] if before else (IN_USE if old else ""),
                    before["version"] if before else "")
    state = STATE_LABELS.get(after["state"]) or {RELEASED: IN_USE, DISCARDED: "Discarded"}[after["state"]]
    return Done(after, action, summary, {**_changes(was, _log_view(content(after), state, after["version"])), **more},
                body_changed=_text((old or {}).get("body")) != _text(after["body"]))


async def _new_content(client: Any, store: Any, settings: Settings, before: dict[str, Any], changes: dict[str, Any],
                       *, base: Optional[dict[str, Any]], template_id: str, draft_id: str) -> dict[str, Any]:
    """``before`` with ``changes`` put in, checked as the editor checks a save."""
    after = dict(before)
    if "name" in changes:
        after["name"] = str(changes.get("name") or "").strip()
    if "subject" in changes:
        after["subject"] = str(changes.get("subject") or "")
    if "body" in changes and changes.get("body") != before["body"]:
        after["body"] = editor.clean_body(str(changes.get("body") or ""))
    if "categoryId" in changes and (changes.get("categoryId") or "") != before["categoryId"]:
        after["categoryId"], after["categoryName"] = await _category(
            client, str(changes.get("categoryId") or ""), base, settings)
    editor._check_content(after["subject"], after["body"])
    await _check_name(client, store, settings, after["name"], base=base, template_id=template_id, draft_id=draft_id)
    return after


async def _category(client: Any, category_id: str, base: Optional[dict[str, Any]], settings: Settings) -> tuple[str, str]:
    if not category_id:
        return "", ""
    if base and base["categoryId"] == category_id:
        return category_id, base["categoryName"]
    got = await editor.categories(client)
    for c in got["categories"]:
        if c["id"] == category_id:
            return category_id, c["name"]
    raise EditorError(got["reason"] or f"That category is no longer {place(settings)}. Choose another.")


async def _check_name(client: Any, store: Any, settings: Settings, name: str, *, base: Optional[dict[str, Any]],
                      template_id: str, draft_id: str) -> None:
    if not name:
        raise EditorError("Give the template a name.")
    if base and name != base["name"]:
        reason = editor.protected_reason(base["name"], settings)
        if reason:
            raise EditorError(f"“{base['name']}” cannot be renamed. {reason}")
    if base and name == base["name"]:
        return
    if await editor._name_taken(client, name, except_id=template_id):
        raise EditorError(f"A template named “{name}” already exists. Choose another name.")
    for other in await store.open_all():
        if other["id"] != draft_id and other["name"] == name:
            raise EditorError(f"{other['created_by_name'] or 'Someone'} has a draft named “{name}”. "
                              "Choose another name, or open that draft from the list.")


# --- writing ------------------------------------------------------------------


async def start(client: Any, store: Any, who: Person, settings: Settings, *, template_id: str, shown_mark: str,
                fields: dict[str, Any]) -> Done:
    """The first save of a draft: of a new template, or of one in use."""
    base = None
    if template_id:
        base = wording(await editor.read_one(client, template_id, settings))
        if await store.open_for(template_id):
            raise _already_open()
        if shown_mark != mark(base):
            raise EditorError(f"This template was changed {place(settings)} while you had it open. Nothing was saved. Copy "
                              "anything you typed, then open the template again.", 409)
    blank = {k: "" for k in CONTENT[:-1]} | {"attachments": []}
    c = await _new_content(client, store, settings, base or blank, fields,
                           base=base, template_id=template_id, draft_id="")
    try:
        draft = await store.insert({
            "template_id": template_id or None, "state": DRAFT, "version": 1, **_columns(c), "base": base,
            "authors": [{"id": who.id, "name": who.name}], **_by("created", who), **_by("updated", who)})
    except OpenDraftExists:
        raise _already_open()
    return _done(None, draft, "Template draft started", f"Started a draft of the email template “{c['name']}”",
                 started_from=base)


async def insert_in_review(store: Any, by: Person, draft_id: str, t: dict[str, str]) -> dict[str, Any]:
    """A draft of a new template that came with the software, in review from
    the start (RT8). ``by`` is no person, so nobody is its author until they
    change it, and anyone who may approve can."""
    body = editor.clean_body(t["body"])
    editor._check_content(t["subject"], body)
    return await store.insert({
        "id": draft_id, "template_id": None, "state": REVIEW, "version": 1, "name": t["name"], "subject": t["subject"],
        "body": body, "category_id": t["category"], "category_name": t["category"], "attachments": [], "base": None,
        "authors": [{"id": by.id, "name": by.name}], **_by("created", by), **_by("updated", by), **_by("submitted", by)})


def _already_open() -> EditorError:
    return EditorError("Someone started a draft of this template while you had it open. Nothing was saved. Copy "
                       "anything you typed, then open the template again to work on that draft.", 409)


def _saved(draft: dict[str, Any], who: Person) -> dict[str, Any]:
    """What every save writes: a new version, the person as an author, and an
    approval cancelled."""
    values: dict[str, Any] = {"version": draft["version"] + 1, **_by("updated", who)}
    if not is_author(draft, who):
        values["authors"] = _authors(draft) + [{"id": who.id, "name": who.name}]
    if draft["state"] == APPROVED:
        values.update({"state": DRAFT, "approved_version": None, **_by("approved", None)})
    return values


async def save(client: Any, store: Any, who: Person, settings: Settings, draft_id: str, *, version: int,
               changes: dict[str, Any]) -> Done:
    draft = await _at(store, draft_id, version)
    before = content(draft)
    after = await _new_content(client, store, settings, before, changes, base=draft["base"],
                               template_id=draft["template_id"] or "", draft_id=draft_id)
    if not differences(before, after):
        return Done(draft)
    got = await _change(store, draft, {**_saved(draft, who), **_columns(after)})
    return _done(draft, got, "Template draft saved", f"Saved the draft of the email template “{got['name']}”")


async def add_file(client: Any, store: Any, who: Person, draft_id: str, *, version: int, filename: str,
                   content_type: str, data_base64: str) -> Done:
    """A file for the draft, kept with it until the release: a file put in the
    CRM with no record of its own is cleared away by the CRM."""
    draft = await _at(store, draft_id, version)
    if not (await editor.shape(client))["attachments"]:
        raise EditorError("This CRM's email templates cannot carry attachments.")
    name = filename.strip()
    try:
        data = base64.b64decode(data_base64 or "", validate=True)
    except (binascii.Error, ValueError):
        data = b""
    if not name or not data:
        raise EditorError("Choose a file to attach. An empty file cannot be attached.")
    if len(data) > MAX_FILE:
        raise EditorError("The file is too large. Attach a file smaller than 10 MB.")
    if len(data) + sum(len(f["data"]) for f in (await store.files(draft_id)).values()) > MAX_FILES:
        raise EditorError("The files added to this draft would pass 20 MB, more than one email can carry. "
                          "Remove a file first.")
    file_id = await store.add_file(draft_id, name=name, content_type=content_type or "application/octet-stream", data=data)
    try:
        got = await _change(store, draft, {
            **_saved(draft, who), "attachments": content(draft)["attachments"] + [{"file": file_id, "name": name}]})
    except BaseException:
        await store.delete_files(draft_id, file_id)
        raise
    return _done(draft, got, "Template draft file added", f"Attached “{name}” to the draft of “{got['name']}”")


async def remove_file(store: Any, who: Person, draft_id: str, attachment_id: str, *, version: int) -> Done:
    draft = await _at(store, draft_id, version)
    kept = [a for a in content(draft)["attachments"] if attachment_id not in (a.get("id"), a.get("file"))]
    if len(kept) == len(content(draft)["attachments"]):
        return Done(draft)
    got = await _change(store, draft, {**_saved(draft, who), "attachments": kept})
    await store.delete_files(draft_id, attachment_id)
    return _done(draft, got, "Template draft file removed", f"Removed a file from the draft of “{got['name']}”")


# --- the review ---------------------------------------------------------------
#
# Who may do what, and when: one check for each action. The action itself runs
# its check, and :func:`refusals` runs them all so the page can say why at once.


def _names(draft: dict[str, Any]) -> str:
    return ", ".join(a["name"] for a in _authors(draft))


def _teams(settings: Settings) -> str:
    return " or the ".join(reviewer_teams(settings))


def _not_in_review(draft: dict[str, Any], more: str = "") -> EditorError:
    return EditorError(f"This draft is not in review. It is {STATE_LABELS[draft['state']]}.{more}")


def _may_send(draft: dict[str, Any], who: Person, settings: Settings) -> None:
    if draft["state"] == REVIEW:
        raise EditorError("This draft is in review already.")
    if draft["state"] == APPROVED:
        raise EditorError("This draft is approved already. Press Release to put it into use.")
    if not is_author(draft, who):
        raise EditorError(f"Only someone who wrote this draft may send it for review: {_names(draft)}.", 403)
    if draft["base"] and not differences(draft["base"], content(draft)):
        raise EditorError("This draft is the same as the wording in use, so there is nothing to review.")


def _may_take_back(draft: dict[str, Any], who: Person, settings: Settings) -> None:
    if draft["state"] != REVIEW:
        raise _not_in_review(draft)
    if not is_author(draft, who):
        raise EditorError("Only someone who wrote this draft may take it back from review. A reviewer presses "
                          "Return with comments instead.", 403)


def _may_approve(draft: dict[str, Any], who: Person, settings: Settings) -> None:
    if is_author(draft, who):
        raise EditorError("You wrote part of this draft, so you cannot approve it. Someone else on the "
                          f"{_teams(settings)} must approve it.", 403)
    if not who.reviewer:
        raise EditorError(f"Only the {_teams(settings)} may approve a template.", 403)
    if draft["state"] == APPROVED:
        raise EditorError(f"{draft['approved_by_name']} has approved this draft already.")
    if draft["state"] != REVIEW:
        raise _not_in_review(draft, " Its author sends it for review first.")


def _may_give_back(draft: dict[str, Any], who: Person, settings: Settings) -> None:
    if is_author(draft, who):
        raise EditorError("You wrote part of this draft, so you cannot return it. To change it, type your change and "
                          "press Save draft.", 403)
    if not who.reviewer:
        raise EditorError(f"Only the {_teams(settings)} may return a template.", 403)
    if draft["state"] not in (REVIEW, APPROVED):
        raise _not_in_review(draft)


def _may_discard(draft: dict[str, Any], who: Person, settings: Settings) -> None:
    if not (is_author(draft, who) or who.reviewer):
        raise EditorError(f"Only someone who wrote this draft ({_names(draft)}) or a member of the "
                          f"{_teams(settings)} may discard it.", 403)


def _may_release(draft: dict[str, Any], who: Person, settings: Settings) -> None:
    state, author = draft["state"], is_author(draft, who)
    if state == APPROVED:
        # Judged again from the row itself, not only from its state.
        if draft["approved_version"] != draft["version"] or any(
                a["id"] == draft["approved_by_id"] for a in _authors(draft)):
            raise EditorError("The approval does not cover this version. Send the draft for review again.", 409)
        if not author and draft["approved_by_id"] != who.id:
            raise EditorError(f"Only someone who wrote this draft ({_names(draft)}) or {draft['approved_by_name']}, "
                              "who approved it, may release it.", 403)
    elif settings.template_approval_required:
        next_step = {DRAFT: "Send it for review first.", RETURNED: "Change it, then send it for review again.",
                     REVIEW: "It is in review now."}[state]
        raise EditorError(f"This draft has not been approved. {next_step} Someone who did not write it must approve "
                          "it before it is released.", 403)
    elif not author:
        raise EditorError(f"Only someone who wrote this draft may release it: {_names(draft)}.", 403)
    elif state == REVIEW:
        raise EditorError("This draft is in review. Wait for the review, or choose Take back from review in Other "
                          "actions.")
    if draft["base"] and not differences(draft["base"], content(draft)):
        raise EditorError("This draft is the same as the wording in use, so there is nothing to release.")


_CHECKS = {"send": _may_send, "takeBack": _may_take_back, "approve": _may_approve, "return": _may_give_back,
           "release": _may_release, "discard": _may_discard}


def refusals(draft: dict[str, Any], who: Person, settings: Settings) -> dict[str, str]:
    """For each action, why this member may not do it now, or ``""``."""
    out = {}
    for action, check in _CHECKS.items():
        try:
            check(draft, who, settings)
            out[action] = ""
        except EditorError as exc:
            out[action] = str(exc)
    return out


def may_be_named(draft: dict[str, Any], people: Sequence[dict[str, str]]) -> list[dict[str, str]]:
    """The people of the group an author may name: not the draft's authors,
    who cannot review it."""
    authors = {a["id"] for a in _authors(draft)}
    return [p for p in people if p["id"] not in authors]


async def send(store: Any, who: Person, settings: Settings, draft_id: str, *, version: int,
               notify: Sequence[str] = (), group: Sequence[dict[str, str]] = ()) -> Done:
    """``notify``: whom the author wants emailed as well (RT7), by id, each of
    them one of ``group``. Everyone in the group has a Reminder all the same."""
    draft = await _at(store, draft_id, version)
    _may_send(draft, who, settings)
    by_id = {p["id"]: p for p in may_be_named(draft, group)}
    if any(i not in by_id for i in notify):
        raise EditorError("Someone you chose to email is no longer among those who can review this draft. Close this, "
                          "then press Send for review again.", 409)
    named = [{"id": i, "name": by_id[i]["name"]} for i in dict.fromkeys(notify)]
    got = await _change(store, draft, {"state": REVIEW, "notify": named, **_by("submitted", who)})
    more = {"emailed": {"from": "", "to": ", ".join(p["name"] for p in named)}} if named else {}
    return _done(draft, got, "Template draft sent for review", f"Sent the draft of “{got['name']}” for review", **more)


async def take_back(store: Any, who: Person, settings: Settings, draft_id: str, *, version: int) -> Done:
    draft = await _at(store, draft_id, version)
    _may_take_back(draft, who, settings)
    got = await _change(store, draft, {"state": DRAFT, "notify": None, **_by("submitted", None)})
    return _done(draft, got, "Template draft taken back", f"Took the draft of “{got['name']}” back from review")


async def approve(store: Any, talk: Any, who: Person, settings: Settings, draft_id: str, *, version: int,
                  shown: Sequence[str] = ()) -> Done:
    """``shown``: the open comments the member was shown before approving."""
    draft = await _at(store, draft_id, version)
    _may_approve(draft, who, settings)
    if any(not c["dealt_at"] and c["id"] not in shown for c in await talk.list(draft_id, "")):
        raise EditorError("A comment on this draft is open that you have not been shown. Close this, read the "
                          "Discussion, then press Approve again.", 409)
    got = await _change(store, draft, {"state": APPROVED, "approved_version": draft["version"], **_by("approved", who)})
    return _done(draft, got, "Template draft approved", f"Approved version {got['version']} of the draft of “{got['name']}”")


async def give_back(store: Any, who: Person, settings: Settings, draft_id: str, *, version: int, comment: str) -> Done:
    """Return with comments: from review, or an approval thought better of."""
    draft = await _at(store, draft_id, version)
    _may_give_back(draft, who, settings)
    comment = comment.strip()
    if not comment:
        raise EditorError("Write what should change, so the author knows what to do.")
    if len(comment) > MAX_COMMENT:
        raise EditorError(f"The comment is longer than {MAX_COMMENT:,} characters. Shorten it.")
    got = await _change(store, draft, {"state": RETURNED, "return_comment": comment, "approved_version": None,
                                       **_by("approved", None), **_by("returned", who)})
    return _done(draft, got, "Template draft returned", f"Returned the draft of “{got['name']}” with comments",
                 comment={"from": "", "to": comment})


async def discard(store: Any, talk: Any, who: Person, settings: Settings, draft_id: str, *, version: int) -> Done:
    draft = await _at(store, draft_id, version)
    _may_discard(draft, who, settings)
    got = await _change(store, draft, {"state": DISCARDED, "closed_at": now()})
    await store.delete_files(draft_id)
    await talk.delete_all(draft_id)
    return _done(draft, got, "Template draft discarded", f"Discarded the draft of “{got['name']}”")


async def template_deleted(store: Any, talk: Any, template_id: str) -> Optional[Done]:
    """The template was deleted (which needs no approval): its open draft goes
    with it, so nothing can release wording for a template that is gone."""
    draft = await store.open_for(template_id)
    if draft is None:
        return None
    got = await _change(store, draft, {"state": DISCARDED, "closed_at": now()})
    await store.delete_files(draft["id"])
    await talk.delete_all(draft["id"])
    return _done(draft, got, "Template draft discarded", f"Discarded the draft of “{got['name']}” with its template")


# --- the Discussion (task 2; RT2, RT3) ----------------------------------------


def _kind(data: bytes) -> str:
    return next((kind for start, kind in _KINDS if data.startswith(start)), "")


def _comment(row: dict[str, Any]) -> dict[str, Any]:
    return {"id": row["id"], "version": row["version"], "text": row["body"], "author": row["author_name"],
            "at": _stamp(row["created_at"]), "picture": bool(row["picture_type"]), "pictureText": row["picture_text"] or "",
            "dealt": bool(row["dealt_at"]), "dealtBy": row["dealt_by_name"] or "", "dealtAt": _stamp(row["dealt_at"])}


async def discussion(talk: Any, *, draft_id: str = "", template_id: str = "") -> dict[str, Any]:
    """The comments on the open draft, and those of the template's earlier
    reviews, the latest review first."""
    now_on, earlier = [], {}
    for row in await talk.list(draft_id, template_id):
        if row["draft_id"] == draft_id:
            now_on.append(_comment(row))
        else:
            earlier.setdefault(row["released_at"], []).append(_comment(row))
    return {"comments": now_on, "earlier": [{"releasedAt": _stamp(at), "comments": earlier[at]}
                                            for at in sorted(earlier, reverse=True)]}


def _picture(data_base64: str, text: str) -> dict[str, Any]:
    """The picture's columns, or the words for why it is refused. What it is
    comes from its own bytes, never from a name or a type that was sent."""
    if len(data_base64) > MAX_PICTURE * 4 // 3 + 4:
        data = b"\0" * (MAX_PICTURE + 1)         # too long already: not decoded
    else:
        try:
            data = base64.b64decode(data_base64, validate=True)
        except (binascii.Error, ValueError):
            raise EditorError("The picture could not be read, so nothing was posted. Add it again.")
    if len(data) > MAX_PICTURE:
        raise EditorError(f"The picture is larger than {MAX_PICTURE / 1_000_000:g} MB, so nothing was posted. "
                          "Use a picture of a smaller part of the screen.")
    if _kind(data) not in PICTURE_KINDS:
        raise EditorError("Only a PNG or JPEG picture can be added, so nothing was posted.")
    if not text:
        raise EditorError("Say in words what the picture shows, for anyone who cannot see it.")
    if len(text) > MAX_PICTURE_TEXT:
        raise EditorError(f"What the picture shows is longer than {MAX_PICTURE_TEXT:,} characters. Shorten it.")
    return {"picture": data, "picture_type": _kind(data), "picture_text": text}


async def comment(store: Any, talk: Any, who: Person, draft_id: str, *, version: int, text: str,
                  picture_base64: str = "", picture_text: str = "") -> Done:
    """A comment on the version the member was looking at, which may be an
    earlier one than the draft has now."""
    draft = await load(store, draft_id)
    text = text.strip()
    if not 1 <= version <= draft["version"]:
        raise EditorError("This draft has no such version. Reload the page, then post your comment again.")
    if not text and not picture_base64:
        raise EditorError("Write a comment, or add a picture.")
    if len(text) > MAX_COMMENT:
        raise EditorError(f"The comment is longer than {MAX_COMMENT:,} characters. Shorten it.")
    values = _picture(picture_base64, picture_text.strip()) if picture_base64 else {}
    row = await talk.add(draft_id, {"version": version, "body": text, "author_id": who.id, "author_name": who.name, **values})
    if row is None:
        await load(store, draft_id)       # says in words how the draft closed
        raise EditorError("This draft is closed. Go back to the list and open the template again.", 409)
    said = {"comment": {"from": "", "to": text}, "picture": {"from": "", "to": row["picture_text"] or ""}}
    return Done(draft, "Template draft comment added", f"Commented on version {version} of the draft of “{draft['name']}”",
                {k: v for k, v in said.items() if v["to"]})


async def _commented(store: Any, talk: Any, comment_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
    row = await talk.get(comment_id)
    draft = await store.get(row["draft_id"]) if row else None
    if not row or not draft:
        raise EditorError("This comment no longer exists. Reload the page.", 404)
    return row, draft


async def deal(store: Any, talk: Any, who: Person, comment_id: str, *, dealt: bool) -> Done:
    """Mark a comment dealt with, or open again; after a release too."""
    row, draft = await _commented(store, talk, comment_id)
    if not await talk.set_dealt(comment_id, (who.id, who.name) if dealt else None):
        return Done(draft)
    words = ("Open", "Dealt with") if dealt else ("Dealt with", "Open")
    said = row["body"] or row["picture_text"] or ""
    return Done(draft, "Template draft comment dealt with" if dealt else "Template draft comment opened again",
                f"{'Marked as dealt with' if dealt else 'Opened again'} a comment by {row['author_name']} on the draft of "
                f"“{draft['name']}”: “{said[:80]}{'…' if len(said) > 80 else ''}”",
                {"commentState": {"from": words[0], "to": words[1]}})


async def picture(talk: Any, comment_id: str) -> tuple[str, bytes]:
    got = await talk.picture(comment_id)
    if got is None:
        raise EditorError("This picture no longer exists. Reload the page.", 404)
    return got


async def open_file(client: Any, store: Any, draft_id: str, attachment_id: str) -> tuple[str, str, bytes]:
    """A file attached to an open draft: its name, a type that is safe to
    serve (``""``: only as a download) and its bytes. A file the CRM holds is
    read as the member, and only if it is one of this draft's."""
    draft = await load(store, draft_id)
    a = next((a for a in content(draft)["attachments"] if attachment_id in (a.get("id"), a.get("file"))), None)
    gone = EditorError("This file is no longer attached to the draft. Open the draft again.", 404)
    if a is None:
        raise gone
    if a.get("file"):
        f = (await store.files(draft_id)).get(a["file"])
        if f is None:
            raise gone
        data = bytes(f["data"])
    else:
        try:
            data, _ = await client.download_attachment(a["id"])
        except EspoError as exc:
            if is_not_found(exc):
                raise EditorError(f"The file “{a['name']}” is no longer in the CRM.", 404)
            raise
    return a["name"], _kind(data), data


# --- the release --------------------------------------------------------------


async def release(client: Any, store: Any, who: Person, settings: Settings, draft_id: str, *, version: int) -> Done:
    """Put the draft's wording into the CRM, as the member who presses."""
    draft = await _at(store, draft_id, version)
    _may_release(draft, who, settings)
    claimed = await store.claim(draft_id, version=draft["version"], state=draft["state"])
    if claimed is None:
        raise await _overtaken(store, draft)
    token = claimed["claim"]
    try:
        template_id, was = await _write(client, store, settings, draft)
        after = wording(await editor.read_one(client, template_id, settings))
        got = await store.finish(draft_id, token, {
            "state": RELEASED, "closed_at": now(), "template_id": template_id, "released_wording": after,
            "attachments": after["attachments"], **_by("released", who)})
    except BaseException:
        await store.finish(draft_id, token, {})
        raise
    if got is None:
        raise EditorError("The release took too long to be recorded. Open the draft again and press Release: "
                          "nothing is written twice.", 409)
    await store.delete_files(draft_id)
    done = _done(draft, got, "Template released", f"Released version {got['version']} of the email template “{got['name']}”")
    # Two changes in one entry: the draft's state, and the wording in use.
    done.fields = _changes(_log_view(was, STATE_LABELS[draft["state"]], ""), _log_view(after, IN_USE, got["version"]))
    done.body_changed = _text((was or {}).get("body")) != _text(after["body"])
    return done


async def _write(client: Any, store: Any, settings: Settings, draft: dict[str, Any]) -> tuple[str, Optional[dict[str, Any]]]:
    """Write the wording; the template's id and the wording it replaces."""
    new, base, template_id = content(draft), draft["base"], draft["template_id"] or ""
    editor._check_content(new["subject"], new["body"])
    if not base:
        return await _create(client, store, settings, draft, new), None
    try:
        crm = wording(await editor.read_one(client, template_id, settings))
    except EspoError as exc:
        if not is_not_found(exc):
            raise
        raise EditorError(f"This template is no longer {place(settings)}: someone deleted it, so there is nothing to release "
                          "this draft into. Copy its wording into a new template, then discard this draft.", 409)
    if _already_released(crm, new):
        return template_id, base
    changed = differences(base, crm)
    if changed:
        raise WordingChanged(
            "This template was changed in the CRM after the draft was started, so the draft was not released. "
            "Changed there: " + ", ".join(FIELD_WORDS[k] for k in changed) + ".",
            draft=new, crm={**crm, "mark": mark(crm)}, changed=[FIELD_WORDS[k] for k in changed])
    await _check_name(client, store, settings, new["name"], base=base, template_id=template_id, draft_id=draft["id"])
    moved = differences(base, new)
    payload: dict[str, Any] = {k: new[k] for k in ("name", "subject", "body") if k in moved}
    if "categoryId" in moved:
        payload["categoryId"] = new["categoryId"] or None
    if "attachments" in moved:
        payload["attachmentsIds"] = await _file_ids(client, store, draft)
    await client.update(editor.ENTITY, template_id, payload)
    return template_id, base


async def _create(client: Any, store: Any, settings: Settings, draft: dict[str, Any], new: dict[str, Any]) -> str:
    data = await client.list(editor.ENTITY, where=[{"type": "equals", "attribute": "name", "value": new["name"]}],
                             select="id,name", max_size=5)
    for rec in data.get("list", []) or []:
        if _already_released(wording(await editor.read_one(client, rec["id"], settings)), new):
            return rec["id"]
        raise EditorError(f"A template named “{new['name']}” was made {place(settings)} after this draft was started. Give "
                          "the draft another name, then have it approved again.", 409)
    has = await editor.shape(client)
    payload: dict[str, Any] = {"name": new["name"], "subject": new["subject"], "body": new["body"], "isHtml": True}
    if has["category"] and new["categoryId"]:
        payload["categoryId"] = new["categoryId"]
    if has["attachments"] and new["attachments"]:
        payload["attachmentsIds"] = await _file_ids(client, store, draft)
    if has["assignedUser"]:
        payload["assignedUserId"] = _authors(draft)[0]["id"]   # its author, whoever presses Release
    return (await client.create(editor.ENTITY, payload))["id"]


async def _file_ids(client: Any, store: Any, draft: dict[str, Any]) -> list[str]:
    """The draft's files as the CRM's attachment ids, the added ones uploaded."""
    files = await store.files(draft["id"])
    out = []
    for a in content(draft)["attachments"]:
        if a.get("id"):
            out.append(a["id"])
            continue
        f = files.get(a["file"])
        if f is None:
            raise EditorError(f"The file “{a['name']}” is missing from this draft. Remove it and attach it again.", 409)
        out.append(await client.upload_attachment(
            filename=f["name"], content_type=f["content_type"], data_base64=base64.b64encode(f["data"]).decode(),
            related_type=editor.ENTITY, field="attachments"))
    return out


async def accept_crm(client: Any, store: Any, who: Person, settings: Settings, draft_id: str, *, version: int,
                     shown_mark: str) -> Done:
    """After a stopped release: go on from the CRM's wording as it is now. What
    the draft changed stays the draft's; everything else takes the CRM's. It is
    a save, so an approval ends and the draft is reviewed again."""
    draft = await _at(store, draft_id, version)
    if not is_author(draft, who):
        raise EditorError(f"Only an author of this draft may do this: {_names(draft)}.", 403)
    if not draft["base"] or not draft["template_id"]:
        raise EditorError("This draft is of a new template, so there is no wording in the CRM to go on from.")
    crm = wording(await editor.read_one(client, draft["template_id"], settings))
    if shown_mark != mark(crm):
        raise EditorError("The template was changed in the CRM again since you were shown it. Close this, then press "
                          "Release to see the wording as it is now.", 409)
    old, mine = draft["base"], content(draft)
    own = differences(old, mine)
    merged = {k: mine[k] if k in own else crm[k] for k in FIELD_WORDS}
    merged["categoryName"] = (mine if "categoryId" in own else crm)["categoryName"]
    editor._check_content(merged["subject"], merged["body"])
    await _check_name(client, store, settings, merged["name"], base=crm, template_id=draft["template_id"], draft_id=draft_id)
    got = await _change(store, draft, {**_saved(draft, who), **_columns(merged), "base": crm})
    return _done(draft, got, "Template draft carried on from the CRM's wording",
                 f"Carried the draft of “{got['name']}” on from the CRM's present wording")


# --- preview ------------------------------------------------------------------

#: The person a draft is shown filled with. Nobody: no client's details enter
#: a review, or the pictures made of one (task 2).
INVENTED = {"name": "Jordan Example", "firstName": "Jordan", "lastName": "Example",
            "emailAddress": "jordan@example.com", "phoneNumber": "(216) 555-0123", "accountName": "Example Bakery"}

_CONTACT_TOKEN = re.compile(r"\{(?:Person|Contact)\.([A-Za-z0-9_]+)\}")
_APP_TOKEN = re.compile(r"\[\[[A-Za-z][A-Za-z0-9_]*\]\]")


def fill(subject: str, body: str, values: dict[str, Any]) -> tuple[str, str]:
    """The contact's own placeholders filled; one with no value stays as it is
    written, and is listed as not filled."""
    def put(text: str, escape: bool) -> str:
        def one(m: "re.Match[str]") -> str:
            value = values.get(m.group(1))
            if isinstance(value, bool) or not isinstance(value, (str, int, float)) or value == "":
                return m.group(0)
            return html.escape(str(value)) if escape else str(value)
        return _CONTACT_TOKEN.sub(one, text)
    return put(subject, False), put(body, True)


def filled(subject: str, body: str) -> dict[str, Any]:
    """A filled wording, with the placeholders that are still in it."""
    return {"subject": subject, "bodyHtml": body, "leftoverTokens": leftover_tokens(subject, body),
            "appTokens": sorted(set(_APP_TOKEN.findall(subject + body)))}


async def preview(client: Any, store: Any, who: Person, draft_id: str, *, contact_id: str = "") -> dict[str, Any]:
    """The draft as last saved, filled by the application.

    The CRM fills only a template it stores, so the plan first asks for a
    short-lived copy in the CRM. That is not done, for three reasons. While
    the copy stands, and for good if it cannot be deleted, every email window
    would offer the unapproved wording: ``comms/templates.list_templates`` and
    ``campaigns/outreach.py`` list templates whatever their status. A member
    whose role may not create and delete templates would need a new CRM grant.
    And an invented person is no CRM record, so the CRM cannot fill a draft
    with one. So this is the plan's own second way: the contact's own
    placeholders are filled here and the rest is said to be unfilled.

    Only an author may choose a real contact; a reviewer sees the invented
    person."""
    draft = await load(store, draft_id)
    values = INVENTED
    if contact_id:
        if not is_author(draft, who):
            raise EditorError("A reviewer sees the draft filled with an invented person, never a real one.", 403)
        values = await client.get("Contact", contact_id)
    subject, body = fill(draft["subject"], editor.clean_body(draft["body"]), values)
    return {**filled(subject, body), "attachments": [{"name": a["name"]} for a in draft["attachments"] or []],
            "contactName": values.get("name") or "", "invented": not contact_id, "version": draft["version"]}
