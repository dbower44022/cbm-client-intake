"""Routes for the email template editor (``/email-templates/api``), plan
``prds/email-template-editor-plan.md`` phase 1.

Behind ``EMAIL_TEMPLATE_EDITOR`` (read per request; off, every route answers
404 and no door shows). Who may open it (ruling E1 B, E2 A): a member of a team
that may open one of the applications with a door — Event Administration,
Marketing Management, Submission Admin, Client Administration or Mentor
Administration. Administrators always pass. Every CRM call runs as the
signed-in member, so the CRM's grants decide what each member may change.

While ``TEMPLATE_REVIEW`` is on (prds/179-review-email-templates-plan.md) the
routes that write a wording to the CRM are refused, and the ``/drafts`` routes
take their place. They hold no rule of their own: ``comms/template_review.py``
decides everything, and is given the signed-in member, never a name or an id
the page sent. Off, the ``/drafts`` routes answer 404. The Discussion's routes
(a comment, its picture, a file attached to a draft) stand behind the same
check, so the address of a picture is worth nothing to anyone else.

Every create, save and delete is recorded in ``CActionLog`` (decision 9) by
``log_action`` alone: ``EmailTemplate`` has no stream to post a note on, and
the action log's record link does not list it, so the template's id and name
ride in the details.
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Any, Iterator
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from assignments import auth
from assignments.auth import clear_session, current_user, is_member
from assignments.espo_user import client_for
from core.branding import abbr
from core.config import get_settings
from core.espo import EspoError, forbidden_hint, is_forbidden, is_not_found, validation_failure

from . import template_editor as service
from . import template_review as review
from .template_comments import comment_store
from .template_drafts import draft_store

router = APIRouter(prefix="/email-templates/api", tags=["email-templates"])
log = logging.getLogger("cbm_intake.comms.template_editor")

APP = "Email templates"
#: The editor's page. A door opens it in this named browser tab.
PAGE_URL = "/shared/template-editor.html"


def door_teams(settings: Any) -> list[str]:
    """The teams of the applications that have a door (E1 B)."""
    teams: list[str] = []
    for attr in ("events_allowed_teams_list", "campaigns_allowed_teams_list",
                 "ops_allowed_teams_list", "assign_allowed_teams_list",
                 "mentor_admin_allowed_teams_list"):
        for t in getattr(settings, attr, None) or []:
            if t not in teams:
                teams.append(t)
    return teams


def allowed(user: dict | None, settings: Any = None) -> bool:
    """True when the switch is on and ``user`` may open the editor."""
    settings = settings or get_settings()
    return bool(user) and bool(settings.email_template_editor) and is_member(user, door_teams(settings))


def _require_user(request: Request) -> dict:
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    settings = get_settings()
    if not settings.email_template_editor:
        raise HTTPException(status_code=404, detail="The email template editor is not switched on.")
    if not is_member(user, door_teams(settings)):
        raise HTTPException(status_code=403, detail=(
            "Your account may not open the email template editor. It is for the teams of "
            "Event Administration, Marketing Management, Submission Admin, Client "
            "Administration and Mentor Administration."))
    return user


def _client(request: Request) -> tuple[dict, Any]:
    user = _require_user(request)
    return user, client_for(get_settings(), user)


def _crm_failure(request: Request, exc: EspoError, message: str) -> HTTPException:
    """A CRM refusal in words: an expired sign-in is 401, a 403 names the
    missing grant, a 404 says the template is gone, a rejected field says which."""
    if auth.session_expired(exc):
        clear_session(request)
        return HTTPException(status_code=401, detail="Your session has expired — please sign in again.")
    actor = (current_user(request) or {}).get("userName", "?")
    log.warning("%s (user=%s): %s", message, actor, exc)
    if is_forbidden(exc):
        hint = forbidden_hint(exc)
        return HTTPException(status_code=403, detail=(
            f"{message}: your CRM role is missing {hint} — ask a CRM administrator to grant it."
            if hint else
            f"{message}: your CRM role does not allow this — ask {abbr()} staff to grant it."))
    if is_not_found(exc):
        return HTTPException(status_code=404, detail=(
            f"{message}: the template is no longer in the CRM. Someone may have deleted it."))
    invalid = validation_failure(exc)
    if invalid:
        return HTTPException(status_code=400, detail=invalid)
    return HTTPException(status_code=502, detail=f"{message}: the CRM did not answer. Try again.")


def _refused(exc: service.EditorError) -> HTTPException:
    return HTTPException(status_code=exc.status, detail=str(exc))


def _actor(user: dict) -> str:
    return user.get("name") or user.get("userName") or ""


async def _log(user: dict, action: str, tpl: dict, summary: str, fields: Any = None,
               body_changed: bool = False) -> None:
    from core.action_log import log_action

    details: dict[str, Any] = {"templateId": tpl.get("id") or "", "template": tpl.get("name") or ""}
    details.update({k: tpl[k] for k in ("draftId", "draftVersion") if tpl.get(k)})
    if fields:
        details["fields"] = fields
    if body_changed:
        details["bodyChanged"] = True
    await log_action(
        app=APP, category="Email template", action=action,
        parent_type="", parent_id="", summary=summary,
        actor_id=user.get("userId") or "", actor_name=_actor(user), details=details)


@contextmanager
def _in_words(request: Request, message: str) -> Iterator[None]:
    """Every failure of a review route as an answer in words."""
    try:
        yield
    except review.WordingChanged as exc:
        raise HTTPException(status_code=exc.status, detail={
            "message": str(exc), "changed": exc.changed, "draft": exc.draft, "crm": exc.crm})
    except service.EditorError as exc:
        raise _refused(exc)
    except EspoError as exc:
        raise _crm_failure(request, exc, message)
    except (SQLAlchemyError, OSError) as exc:
        log.warning("%s: the drafts' database failed: %s", message, exc)
        raise HTTPException(status_code=503, detail=(
            f"{message}: the application's database did not answer. Try again."))


def _drafts() -> Any:
    store = draft_store(get_settings())
    if store is None:
        # Never a fall back to saving in the CRM: that would skip the review.
        raise HTTPException(status_code=503, detail=(
            "Email templates are reviewed before they are released, and drafts need the application's "
            "database, which is not set up here. Ask a CRM administrator."))
    return store


def _talk() -> Any:
    return comment_store(get_settings())     # there whenever :func:`_drafts` is


async def _page(client: Any, store: Any, who: review.Person, **which: Any) -> dict:
    """One template's page, with its Discussion."""
    out = await review.page(client, store, who, get_settings(), **which)
    out["discussion"] = await review.discussion(_talk(), draft_id=(out["draft"] or {}).get("id") or "",
                                                template_id=out["id"])
    return out


def _reviewing(request: Request) -> tuple[dict, Any, Any, review.Person]:
    """The member, their CRM client, the drafts and who is acting."""
    user, client = _client(request)
    settings = get_settings()
    if not settings.template_review:
        raise HTTPException(status_code=404, detail="Review of email templates is not switched on.")
    with _in_words(request, "The draft could not be opened"):
        return user, client, _drafts(), review.person(user, settings)


def _no_direct_save() -> None:
    """A page opened before the switch went on would still save to the CRM."""
    if get_settings().template_review:
        raise HTTPException(status_code=409, detail=(
            "Email templates are now reviewed before they are released, so nothing was saved. Copy anything you "
            "typed, reload this page, then save it as a draft."))


async def _record(user: dict, done: review.Done) -> None:
    if done.action:
        await _log(user, done.action, {"id": done.draft["template_id"], "name": done.draft["name"],
                                       "draftId": done.draft["id"], "draftVersion": done.draft["version"]}, done.summary,
                   fields=done.fields, body_changed=done.body_changed)


async def _answer(request: Request, user: dict, client: Any, store: Any, who: review.Person,
                  done: review.Done) -> dict:
    """Record what was done, then the page as it stands now."""
    await _record(user, done)
    draft = done.draft if done.draft["closed_at"] is None else None
    out: dict[str, Any] = {"closed": True}
    if draft or done.draft["template_id"]:
        try:
            out = await _page(client, store, who, draft=draft, template_id=done.draft["template_id"] or "")
        except (EspoError, SQLAlchemyError, OSError) as exc:
            log.warning("the page could not be read after '%s': %s", done.action, exc)
            raise HTTPException(status_code=502, detail=(
                "That was done, but the page could not be read again. Reload the page to see it."))
    return {**out, "changed": bool(done.action)}


# --- payloads -----------------------------------------------------------------


class TemplateIn(BaseModel):
    name: str = ""
    subject: str = ""
    body: str = ""
    categoryId: str = ""


class ChangesIn(BaseModel):
    changes: dict[str, Any] = {}


class AttachmentIn(BaseModel):
    filename: str = ""
    contentType: str = ""
    dataBase64: str = ""


class PreviewIn(BaseModel):
    contactId: str = ""


class DraftIn(BaseModel):
    """The first save of a draft. ``mark`` is the mark of the wording shown."""
    templateId: str = ""
    mark: str = ""
    fields: dict[str, Any] = {}


class AtVersion(BaseModel):
    """What every action on a draft names: the version the page showed."""
    version: int


class DraftChangesIn(AtVersion):
    changes: dict[str, Any] = {}


class DraftFileIn(AtVersion, AttachmentIn):
    pass


class ApproveIn(AtVersion):
    """``shown``: the open comments the approval pop-up listed."""
    shown: list[str] = []


class CommentIn(AtVersion):
    text: str = ""
    pictureBase64: str = ""
    pictureText: str = ""


class DealtIn(BaseModel):
    dealt: bool


class ReturnIn(AtVersion):
    comment: str = ""


class AcceptIn(AtVersion):
    mark: str = ""


# --- routes -------------------------------------------------------------------


@router.get("/door")
async def door(request: Request) -> dict:
    """Whether the doors show for this member. Never an error: off, signed
    out or not on a door team all answer ``on: false``."""
    return {"on": allowed(current_user(request)), "url": PAGE_URL}


@router.get("/session")
async def session(request: Request) -> dict:
    user = _require_user(request)
    out = {"userName": user["userName"], "name": user.get("name") or "",
           "isAdmin": bool(user.get("isAdmin")), "eventNames": list(service.set_names(service.SET_EVENTS) or ())}
    if get_settings().template_review:
        out["review"] = True
    return out


@router.get("/templates")
async def list_templates(
    request: Request,
    q: str = Query(default=""),
    category: list[str] = Query(default=[]),  # once, or once for each value (#139)
    set: str = Query(default=""),  # noqa: A002 — the door's filter, ?set=events
    draft: list[str] = Query(default=[]),  # a draft's state, while templates are reviewed
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=service.PAGE_SIZE, ge=1, le=service.MAX_PAGE),
    orderBy: str = Query(default="name"),
    order: str = Query(default="asc"),
) -> dict:
    user, client = _client(request)
    settings = get_settings()
    if settings.template_review:
        with _in_words(request, "The templates could not be listed"):
            return await review.list_page(client, _drafts(), states=draft, q=q, category_id=category, which=set,
                                          offset=offset, limit=limit, order_by=orderBy, order=order,
                                          settings=settings)
    try:
        return await service.list_page(client, q=q, category_id=category, which=set,
                                       offset=offset, limit=limit, order_by=orderBy, order=order)
    except EspoError as exc:
        raise _crm_failure(request, exc, "The templates could not be listed")


@router.get("/categories")
async def list_categories(request: Request) -> dict:
    _, client = _client(request)
    return await service.categories(client)


@router.get("/contacts")
async def contacts(request: Request, q: str = Query(default="")) -> dict:
    _, client = _client(request)
    try:
        return {"contacts": await service.search_contacts(client, q)}
    except EspoError as exc:
        raise _crm_failure(request, exc, "Contacts could not be searched")


@router.get("/templates/{template_id}")
async def read_template(template_id: str, request: Request) -> dict:
    user, client = _client(request)
    settings = get_settings()
    if settings.template_review:
        with _in_words(request, "The template could not be opened"):
            return await _page(client, _drafts(), review.person(user, settings), template_id=template_id)
    try:
        return await service.read_one(client, template_id)
    except EspoError as exc:
        raise _crm_failure(request, exc, "The template could not be opened")


@router.post("/templates")
async def create_template(body: TemplateIn, request: Request) -> dict:
    user, client = _client(request)
    _no_direct_save()
    try:
        tpl = await service.create(client, body.model_dump(), owner_id=(user or {}).get("userId") or "")
    except service.EditorError as exc:
        raise _refused(exc)
    except EspoError as exc:
        raise _crm_failure(request, exc, "The template could not be created")
    await _log(user, "Template created", tpl, f"Created the email template “{tpl['name']}”",
               fields={k: {"to": tpl.get(k) or ""} for k in service.LOGGED if tpl.get(k)})
    return tpl


@router.put("/templates/{template_id}")
async def save_template(template_id: str, body: ChangesIn, request: Request) -> dict:
    user, client = _client(request)
    _no_direct_save()
    try:
        before, after, sent = await service.update(client, template_id, body.changes)
    except service.EditorError as exc:
        raise _refused(exc)
    except EspoError as exc:
        raise _crm_failure(request, exc, "The template could not be saved")
    if sent:
        from core.history import value_changes

        await _log(user, "Template saved", after, f"Saved the email template “{after['name']}”",
                   fields=value_changes(before, after, service.LOGGED), body_changed="body" in sent)
    return {**after, "saved": sent}


@router.delete("/templates/{template_id}")
async def delete_template(template_id: str, request: Request) -> dict:
    user, client = _client(request)
    try:
        before = await service.delete(client, template_id)
    except service.EditorError as exc:
        raise _refused(exc)
    except EspoError as exc:
        if is_forbidden(exc) and not auth.session_expired(exc):
            # The usual cause: the role deletes at *own* and the template is
            # assigned to someone else, or to no one (stop 1, 12-08-26).
            log.warning("The template could not be deleted (user=%s): %s",
                        (user or {}).get("userName", "?"), exc)
            raise HTTPException(status_code=403, detail=(
                "The template could not be deleted: your CRM role deletes only the "
                "templates assigned to you, and this one is not assigned to you. "
                "Ask a CRM administrator to delete it or to assign it to you."))
        raise _crm_failure(request, exc, "The template could not be deleted")
    await _log(user, "Template deleted", before, f"Deleted the email template “{before['name']}”",
               fields={k: {"from": before.get(k) or ""} for k in service.LOGGED if before.get(k)})
    if get_settings().template_review:
        # Best-effort: the template is gone. A draft left open says so itself.
        try:
            done = await review.template_deleted(_drafts(), _talk(), template_id)
        except (HTTPException, service.EditorError, SQLAlchemyError, OSError) as exc:
            log.warning("the draft of deleted template %s stays open: %s", template_id, exc)
        else:
            if done:
                await _record(user, done)
    return {"status": "ok", "name": before["name"]}


@router.post("/templates/{template_id}/attachments")
async def add_attachment(template_id: str, body: AttachmentIn, request: Request) -> dict:
    user, client = _client(request)
    _no_direct_save()
    try:
        tpl = await service.add_attachment(client, template_id, filename=body.filename,
                                           content_type=body.contentType, data_base64=body.dataBase64)
    except service.EditorError as exc:
        raise _refused(exc)
    except EspoError as exc:
        raise _crm_failure(request, exc, "The file could not be attached")
    await _log(user, "Template attachment added", tpl,
               f"Attached “{body.filename}” to the email template “{tpl['name']}”")
    return tpl


@router.delete("/templates/{template_id}/attachments/{attachment_id}")
async def remove_attachment(template_id: str, attachment_id: str, request: Request) -> dict:
    user, client = _client(request)
    _no_direct_save()
    try:
        tpl = await service.remove_attachment(client, template_id, attachment_id)
    except EspoError as exc:
        raise _crm_failure(request, exc, "The attachment could not be removed")
    await _log(user, "Template attachment removed", tpl,
               f"Removed an attachment from the email template “{tpl['name']}”")
    return tpl


@router.post("/templates/{template_id}/preview")
async def preview_template(template_id: str, body: PreviewIn, request: Request) -> dict:
    user, client = _client(request)
    try:
        return await service.preview(client, template_id, contact_id=body.contactId,
                                     user_id=user.get("userId") or "")
    except service.EditorError as exc:
        raise _refused(exc)
    except EspoError as exc:
        raise _crm_failure(request, exc, "The preview could not be made")


# --- drafts and their review (TEMPLATE_REVIEW) --------------------------------


@router.get("/drafts/{draft_id}")
async def read_draft(draft_id: str, request: Request) -> dict:
    _, client, store, who = _reviewing(request)
    with _in_words(request, "The draft could not be opened"):
        return await _page(client, store, who, draft=await review.load(store, draft_id))


@router.post("/drafts")
async def start_draft(body: DraftIn, request: Request) -> dict:
    user, client, store, who = _reviewing(request)
    with _in_words(request, "The draft could not be saved"):
        done = await review.start(client, store, who, get_settings(), template_id=body.templateId,
                                  shown_mark=body.mark, fields=body.fields)
    return await _answer(request, user, client, store, who, done)


@router.put("/drafts/{draft_id}")
async def save_draft(draft_id: str, body: DraftChangesIn, request: Request) -> dict:
    user, client, store, who = _reviewing(request)
    with _in_words(request, "The draft could not be saved"):
        done = await review.save(client, store, who, get_settings(), draft_id, version=body.version,
                                 changes=body.changes)
    return await _answer(request, user, client, store, who, done)


@router.post("/drafts/{draft_id}/attachments")
async def add_draft_file(draft_id: str, body: DraftFileIn, request: Request) -> dict:
    user, client, store, who = _reviewing(request)
    with _in_words(request, "The file could not be attached"):
        done = await review.add_file(client, store, who, draft_id, version=body.version, filename=body.filename,
                                     content_type=body.contentType, data_base64=body.dataBase64)
    return await _answer(request, user, client, store, who, done)


@router.delete("/drafts/{draft_id}/attachments/{attachment_id}")
async def remove_draft_file(draft_id: str, attachment_id: str, request: Request, version: int = Query()) -> dict:
    user, client, store, who = _reviewing(request)
    with _in_words(request, "The attachment could not be removed"):
        done = await review.remove_file(store, who, draft_id, attachment_id, version=version)
    return await _answer(request, user, client, store, who, done)


@router.post("/drafts/{draft_id}/send")
async def send_draft(draft_id: str, body: AtVersion, request: Request) -> dict:
    user, client, store, who = _reviewing(request)
    with _in_words(request, "The draft could not be sent for review"):
        done = await review.send(store, who, get_settings(), draft_id, version=body.version)
    return await _answer(request, user, client, store, who, done)


@router.post("/drafts/{draft_id}/take-back")
async def take_back_draft(draft_id: str, body: AtVersion, request: Request) -> dict:
    user, client, store, who = _reviewing(request)
    with _in_words(request, "The draft could not be taken back"):
        done = await review.take_back(store, who, get_settings(), draft_id, version=body.version)
    return await _answer(request, user, client, store, who, done)


@router.post("/drafts/{draft_id}/approve")
async def approve_draft(draft_id: str, body: ApproveIn, request: Request) -> dict:
    user, client, store, who = _reviewing(request)
    with _in_words(request, "The draft could not be approved"):
        done = await review.approve(store, _talk(), who, get_settings(), draft_id, version=body.version,
                                    shown=body.shown)
    return await _answer(request, user, client, store, who, done)


@router.post("/drafts/{draft_id}/return")
async def return_draft(draft_id: str, body: ReturnIn, request: Request) -> dict:
    user, client, store, who = _reviewing(request)
    with _in_words(request, "The draft could not be returned"):
        done = await review.give_back(store, who, get_settings(), draft_id, version=body.version, comment=body.comment)
    return await _answer(request, user, client, store, who, done)


@router.post("/drafts/{draft_id}/release")
async def release_draft(draft_id: str, body: AtVersion, request: Request) -> dict:
    user, client, store, who = _reviewing(request)
    with _in_words(request, "The template could not be released"):
        done = await review.release(client, store, who, get_settings(), draft_id, version=body.version)
    return await _answer(request, user, client, store, who, done)


@router.post("/drafts/{draft_id}/accept-crm")
async def accept_crm_wording(draft_id: str, body: AcceptIn, request: Request) -> dict:
    user, client, store, who = _reviewing(request)
    with _in_words(request, "The draft could not be carried on"):
        done = await review.accept_crm(client, store, who, get_settings(), draft_id, version=body.version,
                                       shown_mark=body.mark)
    return await _answer(request, user, client, store, who, done)


@router.delete("/drafts/{draft_id}")
async def discard_draft(draft_id: str, request: Request, version: int = Query()) -> dict:
    user, client, store, who = _reviewing(request)
    with _in_words(request, "The draft could not be discarded"):
        done = await review.discard(store, _talk(), who, get_settings(), draft_id, version=version)
    return await _answer(request, user, client, store, who, done)


@router.post("/drafts/{draft_id}/preview")
async def preview_draft(draft_id: str, body: PreviewIn, request: Request) -> dict:
    _, client, store, who = _reviewing(request)
    with _in_words(request, "The preview could not be made"):
        return await review.preview(client, store, who, draft_id, contact_id=body.contactId)


# --- the Discussion beside a draft (task 2) -----------------------------------


def _bytes(data: bytes, kind: str, name: str = "") -> Response:
    """A member's file, served as what its own bytes say it is (``kind``), or
    as a download no browser interprets."""
    headers = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
    if name:
        headers["Content-Disposition"] = f"{'inline' if kind else 'attachment'}; filename*=UTF-8''{quote(name, safe='')}"
    return Response(data, media_type=kind or "application/octet-stream", headers=headers)


@router.get("/drafts/{draft_id}/comments")
async def list_comments(draft_id: str, request: Request) -> dict:
    _, _, store, _ = _reviewing(request)
    with _in_words(request, "The Discussion could not be read"):
        draft = await review.load(store, draft_id)
        return await review.discussion(_talk(), draft_id=draft_id, template_id=draft["template_id"] or "")


@router.post("/drafts/{draft_id}/comments")
async def add_comment(draft_id: str, body: CommentIn, request: Request) -> dict:
    user, _, store, who = _reviewing(request)
    with _in_words(request, "The comment could not be posted"):
        done = await review.comment(store, _talk(), who, draft_id, version=body.version, text=body.text,
                                    picture_base64=body.pictureBase64, picture_text=body.pictureText)
    await _record(user, done)
    with _in_words(request, "The comment was posted, but the Discussion could not be read again"):
        return await review.discussion(_talk(), draft_id=draft_id, template_id=done.draft["template_id"] or "")


@router.post("/comments/{comment_id}/dealt")
async def deal_with_comment(comment_id: str, body: DealtIn, request: Request) -> dict:
    """The Discussion as it stands on the draft the page has open: a comment
    of an earlier review answers with the present draft's own."""
    user, _, store, who = _reviewing(request)
    with _in_words(request, "The comment could not be marked"):
        done = await review.deal(store, _talk(), who, comment_id, dealt=body.dealt)
    await _record(user, done)
    with _in_words(request, "The comment was marked, but the Discussion could not be read again"):
        template_id = done.draft["template_id"] or ""
        draft = await store.open_for(template_id) if done.draft["closed_at"] is not None and template_id else done.draft
        return await review.discussion(_talk(), draft_id=(draft or {}).get("id") or "", template_id=template_id)


@router.get("/comments/{comment_id}/picture")
async def comment_picture(comment_id: str, request: Request) -> Response:
    _reviewing(request)
    with _in_words(request, "The picture could not be opened"):
        kind, data = await review.picture(_talk(), comment_id)
    return _bytes(data, kind)


@router.get("/drafts/{draft_id}/attachments/{attachment_id}")
async def open_draft_file(draft_id: str, attachment_id: str, request: Request) -> Response:
    _, client, store, _ = _reviewing(request)
    with _in_words(request, "The file could not be opened"):
        name, kind, data = await review.open_file(client, store, draft_id, attachment_id)
    return _bytes(data, kind, name)
