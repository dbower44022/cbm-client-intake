"""FastAPI routes for User Administration (``/users/api``),
prds/user-administration-plan.md.

Behind ``USER_ADMIN`` (read per request; off answers 404, as an unmounted
page would). Every endpoint needs a CRM administrator (ruling U1) and runs
with that administrator's own sign-in, so the CRM's own checks apply and its
Action History names the real person. A non-administrator is told so in
words.

Phase 1 is read only.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from assignments.auth import clear_session, current_user, session_expired
from assignments.espo_user import client_for
from core.config import get_settings
from core.espo import EspoError, forbidden_hint, is_forbidden, is_not_found, validation_message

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
    return {"userName": user["userName"], "name": user["name"], "isAdmin": True}


@router.get("/users")
async def users(request: Request, q: str = "", filter: str = "active", page: int = 1,
                sort: str = "") -> dict:
    user = _require_admin(request)
    try:
        return await service.list_users(client_for(get_settings(), user),
                                        q=q, filt=filter, page=page, sort=sort)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load the user accounts")


@router.get("/users/{user_id}")
async def user_detail(user_id: str, request: Request) -> dict:
    user = _require_admin(request)
    try:
        return await service.user_detail(client_for(get_settings(), user), user_id)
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


# --- phase 2: create and edit ---------------------------------------------------------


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


@router.post("/users")
async def create(request: Request) -> dict:
    user = _require_admin(request)
    body = await request.json()
    client = client_for(get_settings(), user)
    try:
        out = await service.create_user(client, body.get("fields") or {},
                                        send_access=bool(body.get("sendAccess", True)))
    except service.Refused as exc:
        raise _refused(exc)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not create the account")
    after = out["after"]
    await _log(user, "Create user", out["id"],
               f"Created the account {after.get('userName')} ({after.get('name') or ''})",
               service.changes({}, after))
    return {"id": out["id"], "sentAccess": bool(body.get("sendAccess", True))}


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
            "detail": await service.user_detail(client, user_id)}
