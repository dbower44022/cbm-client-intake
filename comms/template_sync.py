"""Shared email templates in a chapter (``TEMPLATES_FROM_CENTRAL``, off;
prds/179-review-email-templates-plan.md, task 5; RT6, RT7, RT8).

**Receiving** (:func:`check_in`), by the worker's check-in with the central
system. It asks for the version of the released set, fetches the set only when
that changed, and puts each template into this chapter's CRM under the
applications' own account. The central system sends nothing and never learns a
chapter's wording.

- **A chapter's own wording is never overwritten.** A template of the same
  name with other wording is this chapter's *local version* from the start, and
  so is one whose wording in the CRM is no longer what was written there last.
  The CRM is read again just before every write. Only a template with no text
  at all is filled in.
- **A local version stays** when new shared wording arrives. The chapter is
  told (:func:`reminders`), sees both and chooses (:func:`keep`,
  :func:`use_shared`).
- **A retired template** stays in the CRM and is the chapter's own.
- **The central system not answering changes nothing**: what was received stays
  in use. Switched off, nothing more arrives and nothing here is in force.
- A template deleted from the CRM arrives again at the next check.

**Nothing is received by an application that does not fill in ``[[orgName]]``
and ``[[orgAbbr]]``**: ``comms.templates.parse_template``, the one way any
email takes a template, fills them, and a test fails when another way is made.

**Reviews at the central system** (RT7): this chapter's people with the
Marketing role have their Reminders from the answer kept at each check-in, and
the ones an author named get an email from here, once for each sending.
An application with a second connection, to the production central system,
asks that one who its reviews wait for and nothing else
(:func:`check_production_reviews`; ruling 179.5). Each row and email then names
its system, and each system's answer is kept apart.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from central import contract
from core.config import Settings
from core.espo import EspoError, is_forbidden

from . import template_editor as editor
from . import template_review as review
from .shared_templates import PRODUCTION_ID, STATE_ID, shared_store
from .template_drafts import now as _now
from .template_editor import EditorError

log = logging.getLogger("cbm_intake.comms.template_sync")

CHECK_SECONDS = 300
#: The browser tab Central services opens in.
CENTRAL_TARGET = "cbm-central"
PRODUCTION_TARGET = "cbm-central-production"

OLDER = "The central system runs an older version that has no shared email templates. What was received stays in use."
OFF = "The central system does not offer shared email templates. What was received stays in use."
KEPT = " What was received stays in use."
NO_GRANT = ("The applications' CRM account may not create or change email templates, so shared templates wait. Ask a CRM "
            "administrator to give it create, read and edit on Email Templates.")


def _iso(when: datetime) -> str:
    return when.astimezone(timezone.utc).isoformat()


def own_client(settings: Settings) -> Optional[Any]:
    """The applications' own CRM account, or None where there is none."""
    if settings.espo_dry_run or not settings.espo_api_key:
        return None
    from core.espo import EspoClient

    return EspoClient(settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds)


# --- receiving ----------------------------------------------------------------


def _clean(raw: Any) -> list[dict[str, Any]]:
    """The templates of an ``email_templates`` answer that can be used. The
    body goes through the same cleaning as one written here."""
    out = []
    for t in raw if isinstance(raw, list) else []:
        try:
            files = [{k: str(a[k]) for k in ("id", "name", "contentType", "digest")} for a in t.get("attachments") or []]
            row = {"id": str(uuid.UUID(t["id"])), "name": str(t["name"]).strip(), "revision": int(t["revision"]),
                   "wording": {"subject": str(t["subject"]), "body": editor.clean_body(str(t["body"])),
                               "category": str(t.get("category") or ""), "attachments": files}}
            editor._check_content(row["wording"]["subject"], row["wording"]["body"])
        except (KeyError, TypeError, ValueError, AttributeError, EditorError) as exc:
            log.warning("shared templates: one was left out, it cannot be used: %s", exc)
            continue
        if row["name"] and row["revision"] > 0:
            out.append(row)
    return out


async def _fetch(settings: Settings, links: Any, store: Any, transport: Any, when: datetime) -> str:
    """Fetch the released set and keep it; its version."""
    from reporting.service import ask_central

    answer = await ask_central(settings, links, "email_templates", {}, transport=transport)
    templates = _clean(answer.get("templates"))
    have = await store.file_ids()
    for a in (a for t in templates for a in t["wording"]["attachments"] if a["id"] not in have):
        got = (await ask_central(settings, links, "email_template_file", {}, transport=transport, file_id=a["id"])).get("file")
        try:
            data = base64.b64decode(str((got or {}).get("data") or ""), validate=True)
        except (binascii.Error, ValueError):
            data = b""
        if hashlib.sha256(data).hexdigest() != a["digest"]:
            raise ValueError(f"the file “{a['name']}” did not arrive whole")
        await store.put_file(a["id"], name=a["name"], content_type=a["contentType"], digest=a["digest"], data=data)
    held = {r["id"]: r for r in await store.rows()}
    for t in templates:
        if t["id"] not in held or held[t["id"]]["revision"] != t["revision"]:
            await store.put({**held.get(t["id"], {"crm": None, "local": None, "problem": ""}), **t, "received_at": when})
    for r in answer.get("retired") or []:
        row = held.get(str((r or {}).get("id")))
        if row and row["retired_at"] is None:
            await store.put({**row, "retired_at": when})
    await store.keep_files(a["id"] for r in await store.rows() for a in r["wording"]["attachments"])
    return str(answer.get("version") or "")


async def check_in(settings: Settings, links: Any, *, transport: Any = None, force: bool = False,
                   now: Optional[datetime] = None, crm: Any = None) -> None:
    """One pass, at most every :data:`CHECK_SECONDS`. Never raises for the
    central system or the CRM: what went wrong is kept in words."""
    from reporting.service import Unavailable, ask_central, usable

    store = shared_store(settings) if settings.templates_from_central and links is not None else None
    if store is None:
        return
    when = now or _now()
    link, state = await links.get() or {}, await store.state()
    last = state.get("checked_at")
    if not usable(settings, link) or (not force and last is not None and when - last < timedelta(seconds=CHECK_SECONDS)):
        return
    if not contract.offers(link.get("central_api_version") or "", "email_templates"):
        await store.save_state(checked_at=when, result="older", message=OLDER)
        return
    crm = crm or own_client(settings)
    try:
        version = str((await ask_central(settings, links, "email_templates_version", {}, transport=transport))["version"])
        if version != state.get("version"):
            await store.save_state(version=await _fetch(settings, links, store, transport, when))
        said = await _place_all(store, crm) if crm is not None else ""
        await _tell_local(settings, links, store, state, transport)
        people = (await ask_central(settings, links, "email_template_reviews", {}, transport=transport)).get("people")
        await store.save_state(checked_at=when, result="problem" if said else "ok", message=said, reviews=people or [])
        await _email_named(settings, store, crm)
    except Unavailable as exc:
        off = getattr(exc, "status", None) == 404
        # Switched off there: nobody has a review to do.
        await store.save_state(checked_at=when, result="off" if off else "unreachable",
                               message=OFF if off else str(exc) + KEPT, **({"reviews": []} if off else {}))
    except (KeyError, ValueError) as exc:
        log.warning("shared templates: the central system's answer cannot be used: %s", exc)
        await store.save_state(checked_at=when, result="error", message=f"The shared templates could not be read: {exc}." + KEPT)


async def check_production_reviews(settings: Settings, links: Any, *, transport: Any = None, force: bool = False,
                                   now: Optional[datetime] = None, crm: Any = None) -> None:
    """The second connection's one question (ruling 179.5): who here a review
    at the production central system waits for. Nothing else is asked or sent,
    and the answer is kept apart from the first connection's."""
    from reporting.service import Unavailable, ask_central, usable
    from reporting.store import PRODUCTION

    store = shared_store(settings) if settings.templates_from_central and links is not None else None
    if store is None or not usable(settings, await links.get(), PRODUCTION):
        return
    when = now or _now()
    last = (await store.state(PRODUCTION_ID)).get("checked_at")
    if not force and last is not None and when - last < timedelta(seconds=CHECK_SECONDS):
        return
    try:
        people = (await ask_central(settings, links, "email_template_reviews", {}, transport=transport)).get("people")
    except Unavailable as exc:
        off = getattr(exc, "status", None) == 404
        log.info("shared templates: the production central system's reviews were not read: %s", exc)
        await store.save_state(PRODUCTION_ID, checked_at=when, result="off" if off else "unreachable", message=str(exc),
                               **({"reviews": []} if off else {}))
        return
    await store.save_state(PRODUCTION_ID, checked_at=when, result="ok", message="", reviews=people or [])
    await _email_named(settings, store, crm or own_client(settings), PRODUCTION_ID)


# --- the CRM ------------------------------------------------------------------


def _same(crm: dict[str, Any], row: dict[str, Any]) -> bool:
    """Whether the CRM's wording is the shared one, as a reader sees it. Not
    the category: each chapter sorts its own."""
    w = row["wording"]
    return (review._text(crm["subject"]) == review._text(w["subject"])
            and review._text(editor.clean_body(crm["body"])) == review._text(w["body"])
            and sorted(a["name"] for a in crm["attachments"]) == sorted(a["name"] for a in w["attachments"]))


def _no_text(crm: dict[str, Any]) -> bool:
    from portal.needs import html_empty

    return html_empty(crm["body"]) and not crm["attachments"] and "<img" not in crm["body"].lower()


def _mark(wording: dict[str, Any]) -> str:
    """The wording's mark without its category, which each chapter chooses."""
    return review.mark({**wording, "categoryId": ""})


async def _read(crm: Any, template_id: str) -> tuple[dict[str, Any], str]:
    got = await editor.read_one(crm, template_id)
    return review.wording(got), got["modifiedAt"]


async def _write(crm: Any, store: Any, row: dict[str, Any], template_id: str = "") -> dict[str, Any]:
    """Put the shared wording into the CRM; what to keep about it."""
    w, has, held = row["wording"], await editor.shape(crm), row["crm"] or {}
    payload: dict[str, Any] = {"name": row["name"], "subject": w["subject"], "body": w["body"], "isHtml": True}
    if has["category"] and not template_id:
        found = [c["id"] for c in (await editor.categories(crm))["categories"] if c["name"].casefold() == w["category"].casefold()]
        if found:
            payload["categoryId"] = found[0]
    files = [[a["name"], a["digest"]] for a in w["attachments"]]
    if has["attachments"] and (files != held.get("files") or template_id != held.get("id")):
        ids = []
        for a in w["attachments"]:
            f = await store.file(a["id"])
            if f is None:
                raise EspoError(f"the file {a['name']} of a shared template is missing")
            ids.append(await crm.upload_attachment(
                filename=f["name"], content_type=f["content_type"], data_base64=base64.b64encode(bytes(f["data"])).decode(),
                related_type=editor.ENTITY, field="attachments"))
        payload["attachmentsIds"] = ids
    if template_id:
        await crm.update(editor.ENTITY, template_id, payload)
    else:
        template_id = (await crm.create(editor.ENTITY, payload))["id"]
    back, modified = await _read(crm, template_id)
    return {"id": template_id, "modified": modified, "mark": _mark(back), "revision": row["revision"], "files": files}


def _own(since: str, by: str = "", kept: int = 0) -> dict[str, Any]:
    return {"since": since, "by": by, "kept": kept}


async def _arrive(crm: Any, store: Any, row: dict[str, Any]) -> dict[str, Any]:
    """A shared template this CRM does not hold yet, as far as is known."""
    found = (await crm.list(editor.ENTITY, where=[{"type": "equals", "attribute": "name", "value": row["name"]}],
                            select="id,name", max_size=20)).get("list") or []
    here = [(r["id"], *await _read(crm, r["id"])) for r in found]
    for template_id, wording, modified in here:
        if not _same(wording, row) and not _no_text(wording):
            log.info("shared templates: %s has this chapter's own wording, which stays", row["name"])
            return {**row, "crm": {"id": template_id, "modified": modified, "mark": _mark(wording), "revision": 0, "files": None},
                    "local": _own(_iso(_now()))}
    for template_id, wording, modified in here:
        if _same(wording, row):
            return {**row, "local": None, "crm": {"id": template_id, "modified": modified, "mark": _mark(wording),
                                                  "revision": row["revision"], "files": None}}
    return {**row, "local": None, "crm": await _write(crm, store, row, here[0][0] if here else "")}


async def _place(crm: Any, store: Any, row: dict[str, Any], listed: dict[str, str]) -> dict[str, Any]:
    """One template as it should stand in the CRM; its row as it is then."""
    held = row["crm"]
    if not held or held["id"] not in listed:
        return await _arrive(crm, store, {**row, "crm": None})
    if row["local"]:
        return row
    newer = held["revision"] < row["revision"]
    if listed[held["id"]] == held["modified"] and not newer:
        return row
    wording, modified = await _read(crm, held["id"])
    if _mark(wording) != held["mark"]:
        log.info("shared templates: %s was changed here, so it is this chapter's own version", row["name"])
        return {**row, "local": _own(_iso(_now()), kept=held["revision"])}
    if not newer:
        return {**row, "crm": {**held, "modified": modified}}
    if row["name"] != wording["name"] and await editor._name_taken(crm, row["name"], except_id=held["id"]):
        raise EditorError(f"“{wording['name']}” is now called “{row['name']}”, and this CRM has another template of that name. "
                          "Rename that one.")
    return {**row, "crm": await _write(crm, store, row, held["id"])}


async def _place_all(store: Any, crm: Any) -> str:
    """Every live template, each on its own; what went wrong, in words."""
    rows = [r for r in await store.rows() if r["retired_at"] is None]
    ids = [r["crm"]["id"] for r in rows if r["crm"]]
    wrong: dict[str, None] = {}
    try:
        listed: dict[str, str] = {}
        for i in range(0, len(ids), editor.MAX_PAGE):
            page = await crm.list(editor.ENTITY, where=[{"type": "in", "attribute": "id", "value": ids[i:i + editor.MAX_PAGE]}],
                                  select="id,modifiedAt", max_size=editor.MAX_PAGE)
            listed.update({r["id"]: r.get("modifiedAt") or "" for r in page.get("list") or []})
    except EspoError as exc:
        log.warning("shared templates: the CRM's templates could not be read: %s", exc)
        return NO_GRANT if is_forbidden(exc) else "The CRM did not answer, so shared templates wait."
    for row in rows:
        problem = ""
        try:
            after = await _place(crm, store, row, listed)
        except EditorError as exc:
            after, problem = row, str(exc)
        except EspoError as exc:
            log.warning("shared templates: %s was not written to the CRM: %s", row["name"], exc)
            after, problem = row, NO_GRANT if is_forbidden(exc) else f"“{row['name']}” could not be written to the CRM. It is tried again."
        if problem:
            wrong.setdefault(problem)
        if {**after, "problem": problem} != row:
            await store.put({**after, "problem": problem})
    return " ".join(wrong)


async def _tell_local(settings: Settings, links: Any, store: Any, state: dict[str, Any], transport: Any) -> None:
    """The chapter's whole list of local versions, when it changed: which and
    since when, never the wording."""
    from reporting.service import ask_central

    mine = [{"id": r["id"], "madeAt": r["local"]["since"]} for r in await store.rows() if r["local"] and r["retired_at"] is None]
    mark = hashlib.sha256(repr((mine, (await store.state()).get("version"))).encode()).hexdigest()[:32]
    if mark != state.get("local_sent"):
        await ask_central(settings, links, "email_templates_local", {"templates": mine}, transport=transport)
        await store.save_state(local_sent=mark)


# --- a chapter's own version --------------------------------------------------


def on(settings: Settings) -> bool:
    return bool(settings.templates_from_central) and shared_store(settings) is not None


async def status(settings: Settings) -> str:
    """How the last check went, in words for System Settings; ``""`` while off."""
    if not on(settings):
        return ""
    store = shared_store(settings)
    state, rows = await store.state(), [r for r in await store.rows() if r["retired_at"] is None]
    if not state.get("checked_at"):
        return "Shared email templates have not been asked for yet."
    own = sum(1 for r in rows if r["local"])
    return (f"Shared email templates: {len(rows)} received, {own} with a local version here."
            + (f" {state['message']}" if state.get("message") else ""))


async def rows_by_template(settings: Settings) -> dict[str, dict[str, Any]]:
    """The live shared templates by their id in this CRM; none while off."""
    if not on(settings):
        return {}
    return {r["crm"]["id"]: r for r in await shared_store(settings).rows() if r["crm"] and r["retired_at"] is None}


async def as_written(settings: Settings, tpl: dict[str, Any]) -> bool:
    """Whether the CRM holds exactly the shared wording put there last, by the
    check-in or by *Use the shared one*. Also while switched off: where the
    wording came from does not change with the switch."""
    store = shared_store(settings)
    if store is None:
        return False
    return any(r["crm"]["id"] == tpl["id"] and not r["local"] and r["crm"]["mark"] == _mark(review.wording(tpl))
               for r in await store.rows() if r["crm"])


def about(row: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """What the page shows of a template that is a shared one."""
    if row is None:
        return None
    local = row["local"]
    return {"revision": row["crm"]["revision"], "latest": row["revision"], "local": bool(local),
            "since": local["since"] if local else "", "by": local["by"] if local else "",
            "compare": bool(local and local["kept"] < row["revision"]), "problem": row["problem"]}


FOLLOWS = ("“{name}” is a shared template: the same wording in every chapter. To change it for this chapter, choose Make a "
           "local version. It then no longer receives the network's improvements.")


async def check_change(settings: Settings, template_id: str, local: bool) -> None:
    """A change to a template that follows the shared wording is the making of
    a local version, and the member must have said so (RT6)."""
    row = (await rows_by_template(settings)).get(template_id)
    if row and not row["local"] and not local:
        raise EditorError(FOLLOWS.format(name=row["name"]), 409)


async def check_delete(settings: Settings, template_id: str) -> None:
    row = (await rows_by_template(settings)).get(template_id)
    if row:
        raise EditorError(f"“{row['name']}” is a shared template, so it cannot be deleted here: it would arrive again. "
                          + ("To give up your own version, choose Compare with the shared wording." if row["local"] else
                             "To use other wording, choose Make a local version."), 409)


async def changed_here(settings: Settings, client: Any, template_id: str, by: str) -> None:
    """The chapter put wording of its own into use: a local version from now.
    If this fails, the next check finds the same by itself."""
    row = (await rows_by_template(settings)).get(template_id)
    if row is None:
        return
    wording, modified = await _read(client, template_id)
    if _mark(wording) == row["crm"]["mark"] and not row["local"]:
        return
    local = row["local"] or _own(_iso(_now()), by, row["crm"]["revision"])
    await shared_store(settings).put({**row, "local": local, "crm": {**row["crm"], "modified": modified}})


async def _local_row(settings: Settings, template_id: str) -> dict[str, Any]:
    row = (await rows_by_template(settings)).get(template_id)
    if row is None or not row["local"]:
        raise EditorError("This template is not a local version of a shared one. Open it again.", 409)
    return row


async def both(settings: Settings, client: Any, template_id: str) -> dict[str, Any]:
    """The chapter's wording and the shared one, side by side (RT6)."""
    row = await _local_row(settings, template_id)
    ours, _ = await _read(client, template_id)
    w = row["wording"]
    return {"ours": {**ours, "mark": _mark(ours)}, "revision": row["revision"], "compare": about(row)["compare"],
            "shared": {"name": row["name"], "subject": w["subject"], "body": w["body"], "categoryName": w["category"],
                       "attachments": [{"name": a["name"]} for a in w["attachments"]]}}


def _may_choose(who: review.Person, settings: Settings) -> None:
    if not who.reviewer:
        raise EditorError(f"Only the {' or the '.join(review.reviewer_teams(settings))} may choose between the two wordings.", 403)


async def _shown(settings: Settings, template_id: str, revision: int) -> dict[str, Any]:
    row = await _local_row(settings, template_id)
    if row["revision"] != revision:
        raise EditorError("Newer shared wording arrived while you had this open. Close it, then compare again.", 409)
    return row


async def keep(settings: Settings, who: review.Person, template_id: str, revision: int) -> dict[str, Any]:
    """*Keep ours*: this shared revision is not offered again."""
    _may_choose(who, settings)
    row = await _shown(settings, template_id, revision)
    await shared_store(settings).put({**row, "local": {**row["local"], "kept": revision}})
    return row


async def use_shared(settings: Settings, client: Any, who: review.Person, template_id: str, revision: int,
                     shown_mark: str) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """*Use the shared one*: written as the member who presses, and the
    template follows the shared wording again. Its row, and the wording before
    and after."""
    from .template_drafts import draft_store

    _may_choose(who, settings)
    row = await _shown(settings, template_id, revision)
    before, _ = await _read(client, template_id)
    if _mark(before) != shown_mark:
        raise EditorError("Your version was changed while you had this open, so nothing was done. Close it, then compare again.", 409)
    drafts = draft_store(settings) if settings.template_review else None
    if drafts is not None and await drafts.open_for(template_id):
        raise EditorError("This template has a draft. Release it or discard it first, then choose again.", 409)
    store = shared_store(settings)
    await store.put({**row, "crm": await _write(client, store, row, template_id), "local": None})
    return row, before, (await _read(client, template_id))[0]


# --- Reminders and the named people's email (RT7) -----------------------------


async def _systems(settings: Settings) -> list[tuple[str, str]]:
    """Each central system whose reviews are told here: the row its answer is
    kept in, and the word that names it, ``""`` while there is one system."""
    from reporting import members
    from reporting.store import FIRST, PRODUCTION

    if not await members.in_effect(settings):
        return [(STATE_ID, "")]
    return [(PRODUCTION_ID, members.SYSTEM_WORDS[PRODUCTION]), (STATE_ID, members.SYSTEM_WORDS[FIRST])]


def _draft_path(draft_id: str, row_id: str) -> str:
    return f"/reporting/open?{'system=production&' if row_id == PRODUCTION_ID else ''}draft={draft_id}"


async def reminders(settings: Settings, user: dict[str, Any], *, chooses: bool) -> list[dict[str, Any]]:
    """This member's Reminders about shared templates: the reviews at each
    central system that wait for them or were decided, and, for those who
    ``chooses``, new shared wording of a template the chapter has its own
    version of."""
    if not on(settings):
        return []
    store = shared_store(settings)
    out = []
    for row_id, system in await _systems(settings):
        there = row_id == PRODUCTION_ID
        for p in (await store.state(row_id)).get("reviews") or []:
            if p.get("userId") != user.get("userId"):
                continue
            for d, kind in [(d, "review") for d in p.get("waiting") or []] + [(d, "reviewed") for d in p.get("decided") or []]:
                at = d.get("sentAt") if kind == "review" else d.get("at")
                # The starting templates' drafts have the same ids in both systems, so the key names production's.
                out.append({"kind": kind, "shared": True, "system": system, "state": d.get("state") or review.REVIEW,
                            "name": d["name"], "by": d.get("sentBy") or d.get("by") or "",
                            "at": datetime.fromisoformat(at) if at else None, "url": _draft_path(d["draftId"], row_id),
                            "target": PRODUCTION_TARGET if there else CENTRAL_TARGET,
                            "key": f"{'production:' if there else ''}{d['draftId']}:{at}"})
    if chooses:
        for template_id, r in (await rows_by_template(settings)).items():
            if about(r)["compare"]:
                out.append({"kind": "wording", "shared": True, "state": "", "name": r["name"], "by": "", "at": r["received_at"],
                            "url": f"/shared/template-editor.html?id={template_id}&compare=1", "target": "cbm-email-templates",
                            "key": f"{r['id']}:{r['revision']}"})
    return out


async def _email_named(settings: Settings, store: Any, crm: Any, row_id: str = STATE_ID) -> None:
    """Email the people an author at the central system named, once each time a
    draft is sent. One that fails is tried at the next check."""
    from .template_reminders import mail

    if crm is None or not (settings.ops_mailbox or "").strip():
        return
    state, system = await store.state(row_id), dict(await _systems(settings)).get(row_id, "")
    asked = {f"{d['draftId']}:{d.get('sentAt')}:{p['userId']}": (p, d) for p in state.get("reviews") or []
             for d in p.get("waiting") or [] if d.get("named")}
    done = [k for k in state.get("emailed") or [] if k in asked]
    for key, (p, d) in asked.items():
        if key in done:
            continue
        url = f"{(settings.app_base_url or '').rstrip('/')}{_draft_path(d['draftId'], row_id)}"
        if await mail(settings, crm, {"id": p["userId"]}, template=d["name"], by=d.get("sentBy") or "A colleague", url=url,
                      shared=True, system=system) != "failed":
            done.append(key)
            await store.save_state(row_id, emailed=done)
    await store.save_state(row_id, emailed=done)


