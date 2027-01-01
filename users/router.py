"""FastAPI routes for User Administration (``/users/api``),
prds/user-administration-plan.md.

Behind ``USER_ADMIN`` (read per request; off answers 404, as an unmounted
page would). Every endpoint needs a CRM administrator (ruling U1) and runs
with that administrator's own sign-in, so the CRM's own checks apply and its
Action History names the real person. A non-administrator is told so in
words.

Phase 1 reads, phase 2 edits, phase 3 adds the account actions and
Preferences. No route creates an account (Doug, 12-14-26: New Account was
removed; a person's sign-in is made by Mentor Administration's provisioning). A new API key is shown once and never stored or logged
(Doug's ruling 12-03-26, option A).
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse

from assignments.auth import clear_session, current_user, session_expired
from assignments.espo_user import client_for
from core import terms
from core.config import get_settings
from core.espo import (EspoError, EspoTransportError, forbidden_hint, is_forbidden, is_not_found,
                       validation_message)

from passwords import service as app_passwords
from passwords import store as app_password_store

from . import service

router = APIRouter(prefix="/users/api", tags=["users"])
log = logging.getLogger("cbm_intake.users")

ADMIN_ONLY = ("User Administration is for CRM administrators only. Ask an "
              "administrator if an account needs changing.")


def _require_admin(request: Request) -> dict[str, Any]:
    if not get_settings().user_admin:
        raise HTTPException(status_code=404, detail="Not Found")
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    if not user.get("isAdmin"):
        raise HTTPException(status_code=403, detail=ADMIN_ONLY)
    return user


def _crm_failure(request: Request, exc: EspoError, message: str) -> HTTPException:
    if session_expired(exc):
        clear_session(request)
        return HTTPException(status_code=401, detail="Your session has expired — please sign in again.")
    log.warning("%s (user=%s): %s", message, (current_user(request) or {}).get("userName", "?"), exc)
    friendly = validation_message(exc)
    if friendly:
        return HTTPException(status_code=400, detail=f"{message}: {friendly}")
    if is_not_found(exc):
        return HTTPException(status_code=404, detail=f"{message}: that user account no longer exists.")
    if is_forbidden(exc):
        hint = forbidden_hint(exc)
        return HTTPException(status_code=403, detail=(
            f"{message}: the CRM refused — {hint}." if hint else f"{message}: the CRM refused."))
    return HTTPException(status_code=502, detail=f"{message}: {exc}")


@router.post("/logout")
async def logout(request: Request) -> dict:
    clear_session(request)
    return {"status": "ok"}


@router.get("/session")
async def session(request: Request) -> dict:
    user = _require_admin(request)
    return {"userName": user["userName"], "name": user["name"], "isAdmin": True,
            # What the accounts grid declares to the shared filter panel (UI-31).
            "listFilters": service.list_filters(with_terms=terms.active(get_settings(), user))}


@router.get("/users")
async def users(request: Request, q: str = "", filter: str = "active", page: int = 1,
                sort: str = "", status: str = "", type: list[str] = Query(default=[]),  # noqa: A002
                offset: Optional[int] = Query(default=None, ge=0),
                limit: int = Query(default=service.PAGE, ge=1, le=service.MAX_PAGE),
                accepted: str = Query(default="", alias="terms")) -> dict:
    user = _require_admin(request)
    settings, chosen = get_settings(), None
    if accepted in ("yes", "no") and terms.active(settings, user):
        people = await terms.for_staff(terms.everyone(settings, client_for(settings, user)))
        if people is None:
            raise HTTPException(status_code=502, detail=(
                "Who has accepted the terms could not be read. Press Clear to see the accounts "
                "without that filter, or try again in a few minutes."))
        chosen = {uid for uid, found in people.users.items() if found.accepted == (accepted == "yes")}
    try:
        return await service.list_users(client_for(get_settings(), user),
                                        q=q, filt=filter, page=page, sort=sort,
                                        status=status, types=type, offset=offset, limit=limit, chosen=chosen)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load the user accounts")


async def _detail(user: dict, client: Any, user_id: str) -> dict[str, Any]:
    """One account; while the terms page at sign-in is on, with the day the
    person accepted them (#177, TS6), by core/terms.py's rule."""
    settings = get_settings()
    detail = await service.user_detail(client, user_id)
    if terms.active(settings, user) and detail["type"] in ("regular", "admin"):
        found = await terms.for_staff(terms.of_user(settings, client, user_id))
        security = next(s for s in detail["sections"] if s["key"] == "security")
        security["fields"].insert(1, {"label": "Terms accepted on", "kind": "parts", "value": terms.words(found)})
    return detail


@router.get("/users/{user_id}")
async def user_detail(user_id: str, request: Request) -> dict:
    user = _require_admin(request)
    try:
        return await _detail(user, client_for(get_settings(), user), user_id)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load the user account")


@router.get("/users/{user_id}/access")
async def user_access(user_id: str, request: Request) -> dict:
    user = _require_admin(request)
    try:
        return await service.access_in_words(client_for(get_settings(), user), user_id)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not read what this account may do")


async def _google() -> Any:
    """The Google Workspace directory as Mentor Administration resolves it
    (the in-app configuration first, then the environment), or None."""
    from mentoradmin.router import _resolve_google

    try:
        resolved = await _resolve_google(get_settings())
    except Exception as exc:  # noqa: BLE001 — the mailbox line says so
        log.info("users: Google Workspace not resolved: %s", exc)
        return None
    return resolved.directory


async def _open_faults() -> Any:
    """The login integrity check's open faults, or None where it is off."""
    from integrity.store import get_store

    settings = get_settings()
    if not (settings.integrity_digest and settings.database_url):
        return None
    store = get_store(settings)
    if store is None:
        return None
    try:
        return await store.open_faults()
    except Exception as exc:  # noqa: BLE001
        log.info("users: login faults unreadable: %s", exc)
        return None


@router.get("/users/{user_id}/person")
async def user_person(user_id: str, request: Request) -> dict:
    user = _require_admin(request)
    from integrity.digest import mentor_url

    settings = get_settings()
    try:
        return await service.person(
            client_for(settings, user), user_id, google=await _google(),
            faults=await _open_faults(),
            mentor_url=lambda mid: mentor_url(settings, mid) or f"/mentoradmin/?mentor={mid}")
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not read who this account belongs to")


# --- phase 2: edit (the create was removed 12-14-26) ----------------------------------


def _refused(exc: service.Refused) -> HTTPException:
    detail: Any = exc.detail
    if exc.extra:
        detail = {"message": exc.detail, **exc.extra}
    return HTTPException(status_code=exc.status, detail=detail)


def _actor(user: dict) -> str:
    return user.get("name") or user.get("userName") or ""


async def _log(user: dict, action: str, user_id: str, summary: str,
               fields: dict[str, Any]) -> None:
    """One CActionLog row with the old and new values (ruling Q5.4). No stream
    note: a user's own stream is what that person reads.

    The row names the account in its details, not as its record: the action
    log's ``record`` link does not list User on any CRM (read on the
    Association's 12-03-26), and a row naming a type the link does not list is
    refused whole. Server Administration's rows are written the same way."""
    from core.action_log import log_action

    await log_action(app=service.APP, category="Users", action=action,
                     parent_type="", parent_id="", summary=summary,
                     actor_id=user.get("userId") or "", actor_name=_actor(user),
                     details={"userId": user_id, "fields": fields})


@router.get("/options")
async def options(request: Request) -> dict:
    user = _require_admin(request)
    try:
        return await service.form_options(client_for(get_settings(), user))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load the teams and roles")


@router.put("/users/{user_id}")
async def update(user_id: str, request: Request) -> dict:
    user = _require_admin(request)
    body = await request.json()
    client = client_for(get_settings(), user)
    try:
        out = await service.update_user(client, user_id, body.get("fields") or {},
                                        actor_id=user.get("userId") or "")
    except service.Refused as exc:
        raise _refused(exc)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not save the account")
    moved = service.changes(out["before"], out["after"])
    if moved:
        await _log(user, "Edit user", user_id,
                   f"Changed {', '.join(sorted(moved))} on {out['after'].get('userName')}", moved)
    return {"changed": sorted(moved),
            "detail": await _detail(user, client, user_id)}


# --- phase 3: account actions and Preferences -----------------------------------------


#: What the page says when the CRM cannot send an email (stop 3, 12-03-26:
#: the Association's CRM timed out reaching smtp.gmail.com, took a minute to
#: say so, and the page showed only "Request failed (504)").
MAIL_FAILED = ("{message}: the CRM could not send the email, because it could not reach "
               "its mail server. {state} A CRM administrator must fix the CRM's outgoing "
               "mail; the CRM's own log names the reason.")
MAIL_TIMEOUT = ("{message}: the CRM did not answer within 20 seconds, so it is not known "
                "whether the email went. This usually means the CRM cannot reach its mail "
                "server; the CRM's own log names the reason.")


async def _do(request: Request, message: str, coro, *, mail: str = ""):
    """Run one service call, mapping a refusal and a CRM failure to words.
    ``mail`` marks an action that makes the CRM send an email, and says what
    a failed send leaves behind."""
    try:
        return await coro
    except service.Refused as exc:
        raise _refused(exc)
    except EspoTransportError as exc:
        if mail and "timeout" in str(exc).lower():
            log.warning("%s (user=%s): %s", message,
                        (current_user(request) or {}).get("userName", "?"), exc)
            raise HTTPException(status_code=400, detail=MAIL_TIMEOUT.format(message=message))
        raise _crm_failure(request, exc, message)
    except EspoError as exc:
        if mail and "email sending error" in str(exc).lower():
            log.warning("%s (user=%s): %s", message,
                        (current_user(request) or {}).get("userName", "?"), exc)
            raise HTTPException(status_code=400,
                                detail=MAIL_FAILED.format(message=message, state=mail))
        raise _crm_failure(request, exc, message)


@router.get("/users/{user_id}/actions")
async def actions(user_id: str, request: Request) -> dict:
    user = _require_admin(request)
    client = client_for(get_settings(), user)
    st = await _do(request, "Could not read the account",
                   service.actions_state(client, user_id))
    # The two password actions say what they do: the application's own link
    # with APP_PASSWORD_MAIL on, the CRM's email with it off.
    return {**st, "appPasswordMail": app_passwords.enabled(get_settings())}


@router.post("/users/{user_id}/password/generate")
async def password_generate(user_id: str, request: Request) -> dict:
    user = _require_admin(request)
    client = client_for(get_settings(), user)
    if app_passwords.enabled(get_settings()):
        return await _app_password_generate(request, user, client, user_id)
    st = await _do(request, "The CRM did not send a new password",
                   service.generate_password(client, user_id, actor_id=user.get("userId") or ""),
                   mail="The password was not changed.")
    await _log(user, "Generate password", user_id,
               f"Had the CRM email a new password to {st['userName']} ({st['emailAddress']})",
               {"password": {"to": "generated and emailed"}})
    return {"message": f"The CRM emailed a new password to {st['emailAddress']}. "
                       "The old password no longer works."}


@router.post("/users/{user_id}/password/link")
async def password_link(user_id: str, request: Request) -> dict:
    user = _require_admin(request)
    client = client_for(get_settings(), user)
    if app_passwords.enabled(get_settings()):
        return await _app_password_link(request, user, client, user_id)
    st = await _do(request, "The CRM did not send the link",
                   service.send_password_link(client, user_id),
                   mail="The current password still works.")
    await _log(user, "Send password link", user_id,
               f"Had the CRM email a password-change link to {st['userName']} ({st['emailAddress']})",
               {})
    return {"message": f"The CRM emailed a password-change link to {st['emailAddress']}. "
                       "The current password keeps working until the link is used."}


async def _app_password_link(request: Request, user: dict[str, Any], client: Any,
                             user_id: str) -> dict:
    """Send password link with APP_PASSWORD_MAIL on: the application makes the
    link and emails it through Gmail; the CRM sends nothing
    (prds/crm-email-elimination-plan.md). Read as the signed-in administrator."""
    from comms.service import CommsError

    try:
        sent = await app_passwords.send_link(
            store=getattr(request.app.state, "password_store", None), admin=client,
            settings=get_settings(), user_id=user_id, purpose=app_password_store.RESET,
            created_by=user.get("userName") or "")
    except app_passwords.Refused as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc))
    except CommsError as exc:
        raise HTTPException(status_code=502, detail=(
            f"The link was not emailed: {exc} The current password still works."))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not read the account")
    await _log(user, "Send password link", user_id,
               f"Emailed a password-change link to {sent.user_name} ({sent.email})", {})
    return {"message": f"A password-change link was emailed to {sent.email}. The current "
                       "password keeps working until the link is used."}


async def _app_password_generate(request: Request, user: dict[str, Any], client: Any,
                                 user_id: str) -> dict:
    """Generate password with APP_PASSWORD_MAIL on: the old password stops
    working, and a link to choose a new one is emailed through Gmail. No
    password is emailed (prds/crm-email-elimination-plan.md)."""
    from comms.service import CommsError

    if (user.get("userId") or "") == user_id:
        raise HTTPException(status_code=400, detail=(
            "Change your own password in My settings, not here."))
    try:
        sent = await app_passwords.generate_and_send(
            store=getattr(request.app.state, "password_store", None), admin=client,
            settings=get_settings(), user_id=user_id, created_by=user.get("userName") or "")
    except app_passwords.Refused as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc))
    except CommsError as exc:
        await _log(user, "Generate password", user_id,
                   "Stopped the old password; the link to choose a new one was not emailed",
                   {"password": {"from": "", "to": "replaced; link not emailed"}})
        raise HTTPException(status_code=502, detail=(
            f"The old password no longer works, but the link was not emailed: {exc} "
            "Use Email a password-change link to send one."))
    except EspoError as exc:
        raise _crm_failure(request, exc, "The password was not changed")
    await _log(user, "Generate password", user_id,
               f"Stopped the old password of {sent.user_name} and emailed a link to choose "
               f"a new one to {sent.email}",
               {"password": {"from": "", "to": "replaced; link emailed"}})
    return {"message": f"The old password no longer works. A link to choose a new one was "
                       f"emailed to {sent.email}."}


@router.post("/users/{user_id}/two-factor/reset")
async def two_factor_reset(user_id: str, request: Request) -> dict:
    user = _require_admin(request)
    client = client_for(get_settings(), user)
    st = await _do(request, "The CRM did not reset two-factor authentication",
                   service.reset_two_factor(client, user_id, actor_id=user.get("userId") or ""))
    await _log(user, "Reset two-factor", user_id,
               f"Switched off two-factor authentication for {st['userName']}",
               {"twoFactor": {"from": True, "to": False}})
    # No pointer to the CRM's Preferences: users never sign in to the CRM
    # (Doug, 12-08-26), and the applications' sign-in cannot complete
    # two-factor anyway (OPEN-ITEMS #98).
    return {"message": "Two-factor authentication is off for this account."}


@router.post("/users/{user_id}/api-key")
async def api_key(user_id: str, request: Request) -> JSONResponse:
    """The new key reaches the page once, with ``no-store``; it is never
    written to the log, the database or the action history."""
    user = _require_admin(request)
    client = client_for(get_settings(), user)
    out = await _do(request, "The CRM did not make a new API key",
                    service.generate_api_key(client, user_id))
    st = out["state"]
    await _log(user, "Generate API key", user_id,
               f"Made a new API key for {st['userName']}; the old key no longer works",
               {"apiKey": {"to": "new key generated (not recorded)"}})
    return JSONResponse(
        {"apiKey": out["apiKey"], "secretKey": out["secretKey"],
         "authMethod": out["authMethod"]},
        headers={"Cache-Control": "no-store"})


@router.post("/users/{user_id}/active")
async def set_active(user_id: str, request: Request) -> dict:
    user = _require_admin(request)
    body = await request.json()
    active = bool(body.get("active"))
    client = client_for(get_settings(), user)
    out = await _do(request, "Could not change whether the account is active",
                    service.set_active(client, user_id, active, actor_id=user.get("userId") or ""))
    moved = service.changes(out["before"], out["after"])
    if moved:
        await _log(user, "Activate user" if active else "Deactivate user", user_id,
                   f"{'Activated' if active else 'Deactivated'} {out['after'].get('userName')}", moved)
    return {"changed": sorted(moved), "detail": await _detail(user, client, user_id)}


@router.get("/users/{user_id}/delete-check")
async def delete_check(user_id: str, request: Request) -> dict:
    user = _require_admin(request)
    client = client_for(get_settings(), user)
    return await _do(request, "Could not check whether the account can be deleted",
                     service.delete_check(client, user_id, actor_id=user.get("userId") or ""))


@router.delete("/users/{user_id}")
async def delete(user_id: str, request: Request) -> dict:
    user = _require_admin(request)
    client = client_for(get_settings(), user)
    out = await _do(request, "Could not delete the account",
                    service.delete_user(client, user_id, actor_id=user.get("userId") or ""))
    before = out["before"]
    await _log(user, "Delete user", user_id,
               f"Deleted the account {before.get('userName')} ({before.get('name') or ''}), "
               "never signed in and assigned to no record",
               {k: {"from": v["to"]} for k, v in service.changes({}, before).items()})
    return {"message": f"The account {before.get('userName')} is deleted."}


@router.get("/users/{user_id}/preferences")
async def preferences(user_id: str, request: Request) -> dict:
    user = _require_admin(request)
    settings = get_settings()
    client = client_for(settings, user)
    form = await _do(request, "Could not read the account's Preferences",
                     service.preferences_form(client, user_id))
    form["logoUrl"] = settings.organization_logo_url or ""
    form["logoAlt"] = f"{settings.organization_name} logo"
    return form


@router.put("/users/{user_id}/preferences")
async def preferences_save(user_id: str, request: Request) -> dict:
    user = _require_admin(request)
    body = await request.json()
    client = client_for(get_settings(), user)
    out = await _do(request, "Could not save the account's Preferences",
                    service.save_preferences(client, user_id, body.get("fields") or {}))
    moved = out["changed"]
    await _log(user, "Edit preferences", user_id,
               f"Changed the Preferences {', '.join(sorted(moved))}", moved)
    return {"changed": sorted(moved)}


# --- phase 3a: a login's link to its Contact (U6, U7) ------------------------------


def _require_contact_link(request: Request) -> dict[str, Any]:
    user = _require_admin(request)
    if not get_settings().user_contact_link:
        raise HTTPException(status_code=404, detail="Not Found")
    return user


@router.get("/contact-links")
async def contact_links(request: Request) -> dict:
    """Every login, its Contact or why there is none, and where the Contact's
    four fields differ. Reads only, as the administrator."""
    from .contact_link import build_report

    user = _require_contact_link(request)
    from .contact_link import copying

    try:
        report = await build_report(client_for(get_settings(), user))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not check the logins against their Contacts")
    return {**report, "copying": copying(get_settings())}


@router.post("/contact-links/run")
async def contact_links_run(request: Request) -> dict:
    """Run the check now: link every login whose link is empty, as the
    administrator's own sign-in (U1), each link recorded; then the report."""
    from .contact_link import build_report, copy_to_logins, copying, fill_links, record

    user = _require_contact_link(request)
    client = client_for(get_settings(), user)
    copied: list[dict[str, Any]] = []
    try:
        report = await build_report(client)
        done = await fill_links(client, report)
        await record(done, actor_id=user.get("userId") or "", actor_name=_actor(user))
        if copying(get_settings()):
            copied = await copy_to_logins(client, client)
            await record(copied, actor_id=user.get("userId") or "", actor_name=_actor(user))
        if done or copied:
            report = await build_report(client)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not link the logins to their Contacts")
    return {"linked": sum(1 for d in done if d["ok"]),
            "copied": sum(1 for d in copied if d["ok"]),
            "copying": copying(get_settings()),
            "failed": [d for d in done + copied if not d["ok"]], "report": report}


# --- phase 4: the account health report (§ 6.4) -----------------------------------


@router.get("/health")
async def health(request: Request) -> dict:
    """Standing problems with the CRM's user accounts, each with its fix.
    Reads only, as the administrator."""
    from .health import report

    user = _require_admin(request)
    try:
        settings = get_settings()
        return await report(client_for(settings, user),
                            provision_user=settings.espo_provision_username or "")
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not check the user accounts")
