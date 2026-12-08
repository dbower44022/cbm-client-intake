"""FastAPI routes for My settings (``/mysettings/api``),
prds/member-settings-plan.md (rulings MS1 to MS7).

Behind ``MEMBER_SETTINGS`` (read per request; off answers 404, as an
unmounted page would). Every signed-in member may open it; there is no team
gate, because everything on it is the member's own.

Phase 1 reads only what already exists. The page saves through the
endpoints that own each setting: the text size and the home page through
``/api/portal/preferences``, the digest through the same, and Remind me
again through ``/api/courses/{id}/remind``. Nothing is stored here.

Phase 2 is the password (MS5): changed in place through the CRM's own
``PUT UserSecurity/password``, as the member, with the current password;
or a reset link through the CRM's own recovery email. A password is never
logged, stored or sent back; the change is recorded in the action log
without it.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from assignments.auth import (
    AuthError,
    clear_session,
    current_user,
    refresh_membership,
    request_password_reset,
    session_expired,
    set_session,
)
from assignments.espo_user import client_for
from core import action_log
from core.branding import abbr
from core.config import Settings, get_settings
from core.espo import EspoError

router = APIRouter(prefix="/mysettings/api", tags=["mysettings"])
#: This page's name in the action log.
APP = "My settings"
log = logging.getLogger("cbm_intake.mysettings")


def _require_member(request: Request) -> dict[str, Any]:
    if not get_settings().member_settings:
        raise HTTPException(status_code=404, detail="Not Found")
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return user


def _crm_preferences_url(settings: Settings, user: dict[str, Any]) -> str:
    """The CRM's own Preferences screen for this member (MS1: the CRM keeps
    the choices for its own screens). Empty where there is no CRM."""
    base = (settings.espo_base_url or "").rstrip("/")
    if settings.espo_dry_run or not base or not user.get("userId"):
        return ""
    return f"{base}/#Preferences/edit/{user['userId']}"


@router.get("/me")
async def me(request: Request) -> dict:
    """Everything the page draws, in one read: who is signed in, which of
    its sections apply on this deployment, and My access."""
    user = _require_member(request)
    settings = get_settings()
    # My access answers "why can't I see X?", so it reads the membership
    # fresh, as the portal's own session read does.
    try:
        user = await refresh_membership(settings, user)
        set_session(request, user)
    except AuthError as exc:
        clear_session(request)
        raise HTTPException(status_code=401, detail=str(exc))
    except Exception as exc:  # noqa: BLE001 — the cached membership still answers
        log.warning("my settings: membership refresh failed for %s: %s", user.get("userName"), exc)

    from portal.router import _apps_for, _directories_for

    store = getattr(request.app.state, "submission_store", None)
    return {
        "user": {"id": user.get("userId") or "", "name": user.get("name") or user.get("userName"),
                 "userName": user.get("userName"), "isAdmin": bool(user.get("isAdmin"))},
        "access": {
            "teams": sorted(user.get("teams") or [], key=str.lower),
            "apps": [{"title": a["title"], "url": a["url"], "target": a.get("target", "")}
                     for a in _apps_for(user, settings)],
            "directories": [d["title"] for d in _directories_for(user, settings)],
        },
        "sections": {
            # Saved per member only where there is a database to keep it.
            "preferencesSaved": store is not None,
            "homePage": bool(settings.home_v2),
            "newsDigest": bool(settings.chapter_news and settings.news_digest),
            "trainingReminders": bool(settings.training_courses),
        },
        "crmPreferencesUrl": _crm_preferences_url(settings, user),
    }


# --- phase 2: the password (MS5) ----------------------------------------------

#: The CRM's password rules, by their setting names (EspoCRM 9.3 and 10.0,
#: ``Tools/UserSecurity/Password/Checker``), and how each is said.
RULES = (
    ("passwordStrengthLength", "at least {n} character{s}"),
    ("passwordStrengthLetterCount", "at least {n} letter{s}"),
    ("passwordStrengthNumberCount", "at least {n} digit{s}"),
    ("passwordStrengthSpecialCharacterCount",
     "at least {n} character{s} that {verb} not a letter or digit"),
)
BOTH_CASES = "both capital and small letters"

#: The CRM's refusals of ``PUT UserSecurity/password`` (its X-Status-Reason),
#: and what the member is told. Nothing was changed in any of them.
REFUSALS = (
    ("wrong password", "Your current password is not right. Nothing was changed."),
    ("password is weak", "The new password does not meet the CRM's rules{rules}. Nothing was changed."),
    ("exceeds max length", "The new password is too long for the CRM. Nothing was changed."),
    ("authentication method", "Your sign-in is managed outside the CRM, so its password cannot be "
                              "changed here. Nothing was changed."),
)


def password_rules(settings_data: dict[str, Any]) -> list[str]:
    """The CRM's password rules in words, from its Settings as the member
    reads them (none of them is an administrator-only setting)."""
    out = []
    for key, words in RULES:
        try:
            n = int(settings_data.get(key) or 0)
        except (TypeError, ValueError):
            n = 0
        if n > 0:
            out.append(words.format(n=n, s="" if n == 1 else "s", verb="is" if n == 1 else "are"))
    if settings_data.get("passwordStrengthBothCases"):
        out.append(BOTH_CASES)
    return out


async def _rules_for(settings: Settings, user: dict[str, Any]) -> Optional[list[str]]:
    """The rules, or None when the CRM could not say."""
    try:
        data = await client_for(settings, user).action("GET", "Settings")
    except EspoError as exc:
        log.warning("my settings: password rules unread for %s: %s", user.get("userName"), exc)
        return None
    return password_rules(data if isinstance(data, dict) else {})


@router.get("/password/rules")
async def rules(request: Request) -> dict:
    user = _require_member(request)
    found = await _rules_for(get_settings(), user)
    return {"known": found is not None, "rules": found or []}


class PasswordIn(BaseModel):
    # No length limits here: a refused field echoes its input in FastAPI's
    # 422 answer, and a password is never sent back. Checked in the endpoint.
    currentPassword: str = ""
    newPassword: str = ""


MAX_PASSWORD = 256


@router.put("/password")
async def change_password(body: PasswordIn, request: Request) -> dict:
    """Change the member's own password in place (MS5). The CRM checks the
    current password and its own rules; its refusal is said in words."""
    user = _require_member(request)
    settings = get_settings()
    if not body.currentPassword:
        raise HTTPException(status_code=400, detail="Type your current password. Nothing was changed.")
    if not body.newPassword:
        raise HTTPException(status_code=400, detail="Type a new password. Nothing was changed.")
    if len(body.newPassword) > MAX_PASSWORD or len(body.currentPassword) > MAX_PASSWORD:
        raise HTTPException(status_code=400, detail="That password is too long. Nothing was changed.")
    if body.newPassword == body.currentPassword:
        raise HTTPException(status_code=400, detail=(
            "The new password is the same as the current one. Nothing was changed."))
    try:
        await client_for(settings, user).action(
            "PUT", "UserSecurity/password",
            {"password": body.newPassword, "currentPassword": body.currentPassword})
    except EspoError as exc:
        if session_expired(exc):
            clear_session(request)
            raise HTTPException(status_code=401, detail="Your session has expired — please sign in again.")
        said = str(exc).lower()
        for marker, words in REFUSALS:
            if marker in said:
                extra = ""
                if "{rules}" in words:
                    found = await _rules_for(settings, user)
                    extra = (": " + "; ".join(found)) if found else ""
                log.info("my settings: password change refused for %s (%s)", user.get("userName"), marker)
                raise HTTPException(status_code=400, detail=words.format(rules=extra))
        # The CRM's words name the reason; the request body (the passwords) is
        # never part of an EspoError.
        log.warning("my settings: password change failed for %s: %s", user.get("userName"), exc)
        raise HTTPException(status_code=502, detail=(
            "The CRM could not change your password just now. Nothing was changed. "
            "Try again in a minute; if it fails again, tell a " + abbr() + " administrator."))
    log.info("my settings: %s changed their own password", user.get("userName"))
    await action_log.log_action(
        app=APP, category="Users", action="Own password changed", parent_type="", parent_id="",
        summary=f"{user.get('name') or user.get('userName')} changed their own password in My settings",
        actor_id=user.get("userId") or "", actor_name=user.get("name") or user.get("userName") or "",
        details={"userId": user.get("userId") or ""})
    return {"changed": True, "message": (
        "Your password is changed. Use the new one the next time you sign in, here and in the CRM.")}


async def _own_email(settings: Settings, user: dict[str, Any]) -> str:
    """The member's own sign-in email address, as the CRM holds it."""
    client = client_for(settings, user)
    try:
        rec = await client.get("User", user.get("userId") or "", select="emailAddress")
        if isinstance(rec, dict) and rec.get("emailAddress"):
            return str(rec["emailAddress"])
    except EspoError as exc:
        if session_expired(exc):
            raise
        log.info("my settings: own User read refused for %s: %s", user.get("userName"), exc)
    data = await client.action("GET", "App/user")
    return str(((data or {}).get("user") or {}).get("emailAddress") or "")


@router.post("/password/reset-link")
async def reset_link(request: Request) -> dict:
    """Email me a reset link instead (MS5): the CRM's own recovery email,
    the same one as "Forgot your password?" on the sign-in page."""
    user = _require_member(request)
    settings = get_settings()
    from passwords import service as app_passwords

    if app_passwords.enabled(settings):
        return await _app_reset_link(request, user, settings)
    try:
        email = await _own_email(settings, user)
    except EspoError as exc:
        if session_expired(exc):
            clear_session(request)
            raise HTTPException(status_code=401, detail="Your session has expired — please sign in again.")
        log.warning("my settings: own email unread for %s: %s", user.get("userName"), exc)
        email = ""
    if not email:
        raise HTTPException(status_code=400, detail=(
            "Your sign-in has no email address in the CRM, so no reset link can be sent. "
            "Ask a " + abbr() + " administrator to add one."))
    try:
        await request_password_reset(settings, user.get("userName") or "", email)
    except AuthError as exc:
        said = str(exc)
        # The CRM sends the email before it answers, so a CRM that cannot
        # reach its mail server answers late or not at all: the sign-in
        # page's "could not be reached" would mislead here (User
        # Administration stop 3, 12-03-26, on the Association's system).
        if "could not be reached" in said:
            log.warning("my settings: reset link for %s: no answer from the CRM", user.get("userName"))
            raise HTTPException(status_code=400, detail=(
                f"The CRM did not answer within {settings.request_timeout_seconds} seconds, so it "
                "is not known whether the email went. This usually means the CRM cannot reach "
                f"its mail server. If no email arrives, tell a {abbr()} administrator."))
        raise HTTPException(status_code=400, detail=said)
    return {"sent": True, "message": (
        f"A reset link is on its way to {email}. Follow it to choose a new password.")}


async def _app_reset_link(request: Request, user: dict[str, Any], settings: Settings) -> dict:
    """The reset link with APP_PASSWORD_MAIL on: the application's own,
    emailed through Gmail; the CRM sends nothing
    (prds/crm-email-elimination-plan.md). The member's own account only."""
    from comms.service import CommsError
    from core.admin_client import admin_client_factory
    from passwords import service as app_passwords
    from passwords.store import RESET

    factory = admin_client_factory(settings)
    if factory is None:
        raise HTTPException(status_code=503, detail=(
            "Reset links are not available just now. Ask a " + abbr() + " administrator."))
    try:
        sent = await app_passwords.send_link(
            store=getattr(request.app.state, "password_store", None), admin=await factory(),
            settings=settings, user_id=user.get("userId") or "", purpose=RESET,
            created_by=user.get("userName") or "")
    except app_passwords.Refused as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc))
    except CommsError as exc:
        log.warning("my settings: reset link for %s not emailed: %s", user.get("userName"), exc)
        raise HTTPException(status_code=502, detail=(
            "The reset link could not be emailed. Your password has not changed. Try again "
            "later, or ask a " + abbr() + " administrator."))
    except EspoError as exc:
        log.warning("my settings: reset link for %s: CRM: %s", user.get("userName"), exc)
        raise HTTPException(status_code=502, detail=(
            "The CRM could not be read, so no link was sent. Your password has not changed."))
    return {"sent": True, "message": (
        f"A reset link is on its way to {sent.email}. Follow it to choose a new password.")}


# --- phase 3: my details (MS2) --------------------------------------------------
#
# A member whose details live in My Mentor Profile (a mentor profile on their
# login, and the team that opens that page) sees them there: one edit place
# (ruling MS2). Everyone else edits their own CRM sign-in's name, phone and
# picture here, when the CRM lets them edit their own User record — the CRM's
# own answer (App/user's acl), never a permission recomputed here.

#: The User fields this page writes, and nothing else (the whitelist).
DETAIL_FIELDS = ("firstName", "lastName", "phoneNumber")
#: The sign-in picture: the User record's own avatar.
AVATAR_FIELD = "avatar"
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
MAX_PICTURE_B64_CHARS = 7_000_000

NOT_EDITABLE = ("The CRM does not let your sign-in change its own details. Ask a "
                "{abbr} administrator if your name or phone needs changing.")
IN_MENTOR_PROFILE = ("Your name, phone and photo are kept in My Mentor Profile, where "
                     "clients, fellow members and the website read them.")


async def _in_mentor_profile(settings: Settings, user: dict[str, Any], client) -> bool:
    """True when the member edits their details in My Mentor Profile: they
    may open it, and a mentor profile is on their login."""
    from assignments.auth import is_member

    if not is_member(user, settings.mentor_profile_allowed_teams_list):
        return False
    from sessions.service import resolve_manager_profile

    # A failed read is raised, never read as "no profile": that would offer a
    # mentor a second place to edit their details (MS2).
    return bool(await resolve_manager_profile(client, user.get("userId") or ""))


async def _may_edit_own_user(client, user: dict[str, Any]) -> bool:
    """The CRM's own answer: may this sign-in edit its own User record?"""
    if user.get("isAdmin"):
        return True
    data = await client.action("GET", "App/user")
    table = ((data or {}).get("acl") or {}).get("table") or {}
    level = (table.get("User") or {}).get("edit") if isinstance(table.get("User"), dict) else None
    return level in ("own", "team", "all", "yes")


def _detail_failure(request: Request, exc: EspoError, message: str) -> HTTPException:
    if session_expired(exc):
        clear_session(request)
        return HTTPException(status_code=401, detail="Your session has expired — please sign in again.")
    from core.espo import is_forbidden, validation_message

    log.warning("my settings: %s for %s: %s", message, (current_user(request) or {}).get("userName"), exc)
    friendly = validation_message(exc)
    if friendly:
        return HTTPException(status_code=400, detail=f"{message}: {friendly}")
    if is_forbidden(exc):
        return HTTPException(status_code=403, detail=f"{message}: the CRM refused. "
                             + NOT_EDITABLE.format(abbr=abbr()))
    return HTTPException(status_code=502, detail=f"{message}: the CRM could not be reached. Try again in a minute.")


async def _details_state(request: Request) -> tuple[dict[str, Any], Settings, Any, str, bool]:
    """(user, settings, client, mode, editable). Mode is ``mentor`` or ``own``."""
    user = _require_member(request)
    settings = get_settings()
    client = client_for(settings, user)
    try:
        if await _in_mentor_profile(settings, user, client):
            return user, settings, client, "mentor", False
        editable = await _may_edit_own_user(client, user)
    except EspoError as exc:
        raise _detail_failure(request, exc, "Your details could not be read")
    return user, settings, client, "own", editable


@router.get("/details")
async def details(request: Request) -> dict:
    user, settings, client, mode, editable = await _details_state(request)
    if mode == "mentor":
        return {"mode": "mentor", "editable": False, "message": IN_MENTOR_PROFILE,
                "link": "/mentorprofile/"}
    try:
        rec = await client.get("User", user.get("userId") or "",
                               select="firstName,lastName,phoneNumber,avatarId")
    except EspoError as exc:
        raise _detail_failure(request, exc, "Your details could not be read")
    return {"mode": "own", "editable": editable,
            "message": "" if editable else NOT_EDITABLE.format(abbr=abbr()),
            "values": {k: rec.get(k) or "" for k in DETAIL_FIELDS},
            "hasPicture": bool(rec.get("avatarId"))}


class DetailsIn(BaseModel):
    firstName: Optional[str] = None
    lastName: Optional[str] = None
    phoneNumber: Optional[str] = None


async def _require_own_editable(request: Request) -> tuple[dict[str, Any], Any]:
    user, _settings, client, mode, editable = await _details_state(request)
    if mode == "mentor":
        raise HTTPException(status_code=409, detail=IN_MENTOR_PROFILE + " Change them there.")
    if not editable:
        raise HTTPException(status_code=403, detail=NOT_EDITABLE.format(abbr=abbr()))
    return user, client


@router.put("/details")
async def details_update(body: DetailsIn, request: Request) -> dict:
    """Save the member's own name and phone (MS2). Sends only what changed."""
    user, client = await _require_own_editable(request)
    uid = user.get("userId") or ""
    asked = {k: (getattr(body, k) or "").strip() for k in DETAIL_FIELDS if getattr(body, k) is not None}
    if "lastName" in asked and not asked["lastName"] and not asked.get("firstName"):
        raise HTTPException(status_code=400, detail="Type at least a first or a last name.")
    if asked.get("phoneNumber"):
        from core.phone import e164_or_none

        phone = e164_or_none(asked["phoneNumber"])
        if not phone:
            raise HTTPException(status_code=400, detail=(
                "That phone number does not look complete. Type it with its area code."))
        asked["phoneNumber"] = phone
    try:
        before = await client.get("User", uid, select=",".join(DETAIL_FIELDS))
        changes = {k: v for k, v in asked.items() if (before.get(k) or "") != v}
        if not changes:
            return {"saved": False, "message": "Nothing had changed.", "values": {
                k: before.get(k) or "" for k in DETAIL_FIELDS}}
        await client.update("User", uid, {k: (v or None) for k, v in changes.items()})
        after = await client.get("User", uid, select=",".join(DETAIL_FIELDS))
    except EspoError as exc:
        raise _detail_failure(request, exc, "Your details were not saved")
    # A field rule can drop a write with HTTP 200: read back and say so.
    dropped = [k for k, v in changes.items() if (after.get(k) or "") != v]
    fields = {k: {"old": before.get(k) or "", "new": after.get(k) or ""}
              for k in changes if k not in dropped}
    if fields:
        await action_log.log_action(
            app=APP, category="Users", action="Own details changed", parent_type="", parent_id="",
            summary=f"{user.get('name') or user.get('userName')} changed their own details in My settings",
            actor_id=uid, actor_name=user.get("name") or user.get("userName") or "",
            details={"userId": uid, "fields": fields})
    values = {k: after.get(k) or "" for k in DETAIL_FIELDS}
    if dropped:
        names = {"firstName": "first name", "lastName": "last name", "phoneNumber": "phone"}
        return {"saved": bool(fields), "values": values, "message": (
            "The CRM did not keep your " + " and ".join(names[k] for k in dropped)
            + ". Ask a " + abbr() + " administrator to check your sign-in's field rules.")}
    return {"saved": True, "values": values, "message": "Saved."}


class PictureIn(BaseModel):
    filename: str = "picture"
    contentType: str
    dataBase64: str


@router.post("/details/picture")
async def picture_upload(body: PictureIn, request: Request) -> dict:
    user, client = await _require_own_editable(request)
    if body.contentType not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=400, detail="Choose a JPEG, PNG, WebP or GIF image.")
    if len(body.dataBase64) > MAX_PICTURE_B64_CHARS:
        raise HTTPException(status_code=400, detail="That image is too large. Use one under 5 MB.")
    uid = user.get("userId") or ""
    try:
        attachment_id = await client.upload_attachment(
            filename=body.filename or "picture", content_type=body.contentType,
            data_base64=body.dataBase64, related_type="User", field=AVATAR_FIELD)
        await client.update("User", uid, {f"{AVATAR_FIELD}Id": attachment_id})
    except EspoError as exc:
        raise _detail_failure(request, exc, "Your picture was not saved")
    await action_log.log_action(
        app=APP, category="Users", action="Own picture changed", parent_type="", parent_id="",
        summary=f"{user.get('name') or user.get('userName')} changed their own picture in My settings",
        actor_id=uid, actor_name=user.get("name") or user.get("userName") or "",
        details={"userId": uid})
    return {"saved": True}


@router.delete("/details/picture")
async def picture_delete(request: Request) -> dict:
    user, client = await _require_own_editable(request)
    uid = user.get("userId") or ""
    try:
        await client.update("User", uid, {f"{AVATAR_FIELD}Id": None})
    except EspoError as exc:
        raise _detail_failure(request, exc, "Your picture was not removed")
    await action_log.log_action(
        app=APP, category="Users", action="Own picture removed", parent_type="", parent_id="",
        summary=f"{user.get('name') or user.get('userName')} removed their own picture in My settings",
        actor_id=uid, actor_name=user.get("name") or user.get("userName") or "",
        details={"userId": uid})
    return {"saved": True}


@router.get("/details/picture")
async def picture(request: Request):
    """The member's own sign-in picture, through the application (the
    browser cannot reach the CRM). 404 when there is none."""
    from fastapi import Response

    user = _require_member(request)
    client = client_for(get_settings(), user)
    try:
        rec = await client.get("User", user.get("userId") or "", select="avatarId")
        aid = rec.get("avatarId")
        if not aid:
            raise HTTPException(status_code=404, detail="No picture.")
        data, content_type = await client.download_attachment(aid)
    except EspoError as exc:
        raise _detail_failure(request, exc, "Your picture could not be read")
    return Response(content=data, media_type=content_type,
                    headers={"Cache-Control": "private, no-store"})
