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
take their place. They are in ``comms/template_review_routes.py``, which the
central system's tab uses too, and hold no rule of their own:
``comms/template_review.py`` decides everything, and is given the signed-in member, never a name or an id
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
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from assignments import auth
from assignments.auth import clear_session, current_user, is_member
from assignments.espo_user import client_for
from core.branding import abbr
from core.config import get_settings
from core.espo import EspoError, forbidden_hint, is_forbidden, is_not_found, validation_failure

from . import template_editor as service
from . import template_reminders as reminders
from . import template_review as review
from . import template_sync as sync
from .template_comments import comment_store
from .template_drafts import draft_store
from .template_review_routes import AttachmentIn, Desk, DraftIn, PreviewIn, Seat, add_routes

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


def _reader(seat: Seat) -> Any:
    """The chapter's own key, which reads the team and the addresses; the
    member's sign-in where there is none."""
    from portal.router import _org_client

    return _org_client(seat.rules) or seat.client


async def _with_shared(tpl: dict[str, Any]) -> dict[str, Any]:
    """A template's page with what it is of the shared ones (#179, task 5)."""
    settings = get_settings()
    if sync.on(settings):
        tpl["shared"] = sync.about((await sync.rows_by_template(settings)).get(tpl["id"]))
    return tpl


async def _changed_here(client: Any, template_id: str, by: str) -> None:
    """Best-effort: the next check-in finds a local version by itself."""
    try:
        await sync.changed_here(get_settings(), client, template_id, by)
    except (EspoError, SQLAlchemyError, OSError) as exc:
        log.warning("template %s: not recorded as a local version yet: %s", template_id, exc)


class _Desk(Desk):
    """A chapter's own templates: the CRM as the signed-in member, the
    chapter's drafts, and the CRM's action log."""

    async def seat(self, request: Request) -> Seat:
        user, client = _client(request)
        settings = get_settings()
        if not settings.template_review:
            raise HTTPException(status_code=404, detail="Review of email templates is not switched on.")
        with self.in_words(request, "The draft could not be opened"):
            return Seat(user, client, _drafts(), _talk(), review.person(user, settings), settings)

    def refused_by_record(self, request: Request, exc: EspoError, message: str) -> HTTPException:
        return _crm_failure(request, exc, message)

    async def page(self, seat: Seat, **which: Any) -> dict[str, Any]:
        out = await super().page(seat, **which)
        # The shared wording arrived by the application, not by hand in the CRM.
        if out["changedOutside"] and not out["draft"] and await sync.as_written(seat.rules, out):
            out["changedOutside"] = []
        return await _with_shared(out)

    async def check_start(self, seat: Seat, body: DraftIn) -> None:
        await sync.check_change(seat.rules, body.templateId, body.local)

    async def release(self, seat: Seat, draft_id: str, version: int) -> review.Done:
        done = await super().release(seat, draft_id, version)
        await _changed_here(seat.client, done.draft["template_id"], seat.who.name)
        return done

    async def group(self, seat: Seat) -> list[dict[str, str]]:
        return await reminders.team(_reader(seat), seat.rules)

    async def tell(self, seat: Seat, draft: dict[str, Any]) -> list[str]:
        return await reminders.tell(seat.rules, _reader(seat), draft["notify"], template=draft["name"],
                                    by=seat.who.name, draft_id=draft["id"])

    async def record(self, seat: Seat, done: review.Done) -> None:
        await _log(seat.user, done.action, {"id": done.draft["template_id"], "name": done.draft["name"],
                                            "draftId": done.draft["id"], "draftVersion": done.draft["version"]},
                   done.summary, fields=done.fields, body_changed=done.body_changed)


desk = _Desk()


def _no_direct_save() -> None:
    """A page opened before the switch went on would still save to the CRM."""
    if get_settings().template_review:
        raise HTTPException(status_code=409, detail=(
            "Email templates are now reviewed before they are released, so nothing was saved. Copy anything you "
            "typed, reload this page, then save it as a draft."))


# --- payloads -----------------------------------------------------------------


class TemplateIn(BaseModel):
    name: str = ""
    subject: str = ""
    body: str = ""
    categoryId: str = ""


class ChangesIn(BaseModel):
    changes: dict[str, Any] = {}
    local: bool = False          # the member chose Make a local version (RT6)


class SharedIn(BaseModel):
    """The shared revision the page showed, and the mark of the chapter's own."""
    revision: int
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
    if sync.on(get_settings()):
        out["fromCentral"] = True
    return out


async def _rows_with_shared(listed: dict[str, Any]) -> dict[str, Any]:
    settings = get_settings()
    if sync.on(settings):
        shared = await sync.rows_by_template(settings)
        for row in listed["templates"]:
            row["shared"] = sync.about(shared.get(row["id"]))
    return listed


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
        with desk.in_words(request, "The templates could not be listed"):
            return await _rows_with_shared(await review.list_page(
                client, _drafts(), states=draft, q=q, category_id=category, which=set, offset=offset, limit=limit,
                order_by=orderBy, order=order, settings=settings))
    try:
        return await _rows_with_shared(await service.list_page(
            client, q=q, category_id=category, which=set, offset=offset, limit=limit, order_by=orderBy, order=order))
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
        seat = await desk.seat(request)
        with desk.in_words(request, "The template could not be opened"):
            return await desk.page(seat, template_id=template_id)
    try:
        return await _with_shared(await service.read_one(client, template_id))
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
        await sync.check_change(get_settings(), template_id, body.local)
        before, after, sent = await service.update(client, template_id, body.changes)
    except service.EditorError as exc:
        raise _refused(exc)
    except EspoError as exc:
        raise _crm_failure(request, exc, "The template could not be saved")
    if sent:
        from core.history import value_changes

        await _log(user, "Template saved", after, f"Saved the email template “{after['name']}”",
                   fields=value_changes(before, after, service.LOGGED), body_changed="body" in sent)
        await _changed_here(client, template_id, _actor(user))
    return {**await _with_shared(after), "saved": sent}


@router.delete("/templates/{template_id}")
async def delete_template(template_id: str, request: Request) -> dict:
    user, client = _client(request)
    try:
        await sync.check_delete(get_settings(), template_id)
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
                await desk.record(await desk.seat(request), done)
    return {"status": "ok", "name": before["name"]}


@router.post("/templates/{template_id}/attachments")
async def add_attachment(template_id: str, body: AttachmentIn, request: Request, local: bool = Query(default=False)) -> dict:
    user, client = _client(request)
    _no_direct_save()
    try:
        await sync.check_change(get_settings(), template_id, local)
        tpl = await service.add_attachment(client, template_id, filename=body.filename,
                                           content_type=body.contentType, data_base64=body.dataBase64)
    except service.EditorError as exc:
        raise _refused(exc)
    except EspoError as exc:
        raise _crm_failure(request, exc, "The file could not be attached")
    await _log(user, "Template attachment added", tpl,
               f"Attached “{body.filename}” to the email template “{tpl['name']}”")
    await _changed_here(client, template_id, _actor(user))
    return await _with_shared(tpl)


@router.delete("/templates/{template_id}/attachments/{attachment_id}")
async def remove_attachment(template_id: str, attachment_id: str, request: Request, local: bool = Query(default=False)) -> dict:
    user, client = _client(request)
    _no_direct_save()
    try:
        await sync.check_change(get_settings(), template_id, local)
        tpl = await service.remove_attachment(client, template_id, attachment_id)
    except service.EditorError as exc:
        raise _refused(exc)
    except EspoError as exc:
        raise _crm_failure(request, exc, "The attachment could not be removed")
    await _log(user, "Template attachment removed", tpl,
               f"Removed an attachment from the email template “{tpl['name']}”")
    await _changed_here(client, template_id, _actor(user))
    return await _with_shared(tpl)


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


# --- a local version and the shared wording (TEMPLATES_FROM_CENTRAL; RT6) ------


def _choosing(request: Request) -> tuple[dict, Any, Any]:
    user, client = _client(request)
    settings = get_settings()
    if not sync.on(settings):
        raise HTTPException(status_code=404, detail="Shared email templates are not switched on.")
    return user, client, settings


@router.get("/templates/{template_id}/shared")
async def compare_with_shared(template_id: str, request: Request) -> dict:
    """This chapter's wording and the shared one, side by side."""
    _, client, settings = _choosing(request)
    with desk.in_words(request, "The two wordings could not be read"):
        return await sync.both(settings, client, template_id)


@router.post("/templates/{template_id}/shared/keep")
async def keep_ours(template_id: str, body: SharedIn, request: Request) -> dict:
    user, client, settings = _choosing(request)
    with desk.in_words(request, "Your choice could not be recorded"):
        row = await sync.keep(settings, review.person(user, settings), template_id, body.revision)
    await _log(user, "Local version kept", {"id": template_id, "name": row["name"]},
               f"Kept this chapter's version of “{row['name']}” over shared revision {body.revision}",
               fields={"keptOver": {"from": row["local"]["kept"], "to": body.revision}})
    return {"status": "ok"}


@router.post("/templates/{template_id}/shared/use")
async def use_the_shared_one(template_id: str, body: SharedIn, request: Request) -> dict:
    user, client, settings = _choosing(request)
    with desk.in_words(request, "The shared wording could not be put into use"):
        row, before, after = await sync.use_shared(settings, client, review.person(user, settings), template_id,
                                                   body.revision, body.mark)
    from core.history import value_changes

    names = {k: ", ".join(a["name"] for a in w["attachments"]) for k, w in (("b", before), ("a", after))}
    await _log(user, "Shared wording put into use", {"id": template_id, "name": row["name"]},
               f"Replaced this chapter's version of “{row['name']}” with shared revision {body.revision}",
               fields=value_changes({**before, "attachments": names["b"], "version": "This chapter's own"},
                                    {**after, "attachments": names["a"], "version": f"Shared, revision {body.revision}"},
                                    ("name", "subject", "attachments", "version")),
               body_changed=before["body"] != after["body"])
    return {"status": "ok"}


# --- drafts and their review (TEMPLATE_REVIEW) --------------------------------

add_routes(router, desk)
