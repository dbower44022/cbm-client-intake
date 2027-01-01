"""FastAPI routes for My settings (``/mysettings/api``),
prds/member-settings-plan.md (rulings MS1 to MS7).

Behind ``MEMBER_SETTINGS`` (read per request; off answers 404, as an
unmounted page would). Every signed-in member may open it; there is no team
gate, because everything on it is the member's own.

Phase 1 reads only what already exists. The page saves through the
endpoints that own each setting: the text size and the home page through
``/api/portal/preferences``, the digest through the same, and Remind me
again through ``/api/courses/{id}/remind``. Nothing is stored here.

My details (phase 3, MS2) left this page with ruling MP4: one edit place,
My Profile (prds/my-profile-plan.md).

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

    from portal import calendar_meetings, reminder_rules
    from portal.router import _apps_for, _directories_for, _home_sections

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
            # How many days of the member's Google Calendar the home page
            # looks at (#178); absent where it looks at none.
            **({"calendarDays": reminder_rules.current(settings).days["calendar"]}
               if store is not None and calendar_meetings.applies(user, settings) else {}),
        },
        # The keys of the home page panels this member is entitled to, by the
        # home page's own rule, for the Home page panel's list of what is
        # shown. Their titles are the home page's own (CBMHome.panels).
        "homePanels": _home_sections(user, settings) if settings.home_v2 else [],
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
        "Your password is changed. Use the new one the next time you sign in.")}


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


# --- my details (MS2, replaced by MP4) -----------------------------------------
#
# Ruling MP4 of prds/my-profile-plan.md (Doug, 12-13-26) replaced MS2: name,
# phone and photo have one edit place, My Profile, for every signed-in
# member. The details endpoints that stood here are removed; the page's My
# details panel is a link to My Profile. The save of a sign-in's own name,
# phone and picture, with its action-log rows, moved to
# ``mentorprofile/service.py`` (a sign-in with no member record and no
# Contact).
