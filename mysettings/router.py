"""FastAPI routes for My settings (``/mysettings/api``),
prds/member-settings-plan.md (rulings MS1 to MS7).

Behind ``MEMBER_SETTINGS`` (read per request; off answers 404, as an
unmounted page would). Every signed-in member may open it; there is no team
gate, because everything on it is the member's own.

Phase 1 reads only what already exists. The page saves through the
endpoints that own each setting: the text size and the home page through
``/api/portal/preferences``, the digest through the same, and Remind me
again through ``/api/courses/{id}/remind``. Nothing is stored here.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from assignments.auth import AuthError, clear_session, current_user, refresh_membership, set_session
from core.config import Settings, get_settings

router = APIRouter(prefix="/mysettings/api", tags=["mysettings"])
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
