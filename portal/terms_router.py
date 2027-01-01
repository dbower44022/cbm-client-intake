"""The terms page's own two requests (topic 177; the rules are ``core/terms.py``)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from assignments.auth import SESSION_KEY, current_user
from assignments.espo_user import client_for
from core import action_log, terms
from core.config import get_settings

router = APIRouter(prefix="/api/portal/terms", tags=["portal"])


class AcceptIn(BaseModel):
    agreed: bool = False
    #: Who the page was drawn for, so that an acceptance is never recorded for
    #: a person who signed in later in another tab of the same browser.
    userId: str = ""


def _user(request: Request) -> dict[str, Any]:
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return user


def _keep(request: Request, user: dict[str, Any], answer: dict[str, Any]) -> dict[str, Any]:
    """Put the answer in the session, leaving the rest of it, and the age of
    its membership, as they are."""
    request.session[SESSION_KEY] = {**user, terms.KEY: answer}
    return request.session[SESSION_KEY]


@router.get("")
async def read(request: Request, quick: bool = False) -> dict:
    """What the page shows. The CRM is asked again when the page opens, so a
    person who accepted elsewhere goes straight on; ``quick`` is the open
    page's own look, every half minute, at whether it is still needed."""
    user, settings = _user(request), get_settings()
    if terms.owes(settings, user) and not quick:
        answer = await terms.check(settings, user)
        if answer["state"] == terms.OWED and terms.may_change_settings(user):
            answer[terms.SETTINGS_ONLY] = True
        user = _keep(request, user, answer)
    if not terms.owes(settings, user):
        if terms.state_of(user) == terms.OWED and terms.active(settings, user):
            _keep(request, user, {"state": terms.OK})
        return {"required": False}
    return {
        "required": True,
        "userId": user["userId"],
        "name": user.get("name") or user["userName"],
        "changedOn": user[terms.KEY].get("changedOn") or None,
        "documents": {"conduct": settings.policy_mentor_ethics_url, "terms": settings.policy_terms_url,
                      "privacy": settings.policy_privacy_url},
        "organization": settings.organization_name,
        "contact": settings.chapter_email or None,
        "settingsOnly": terms.may_change_settings(user),
    }


@router.post("/accept")
async def accept(body: AcceptIn, request: Request) -> Any:
    """The person's own acceptance. Nothing is written for a person who does
    not owe one, and nothing without the tick."""
    user, settings = _user(request), get_settings()
    if body.userId != user["userId"]:
        raise HTTPException(status_code=409, detail=(
            f"This browser is now signed in as {user.get('name') or user['userName']}, so nothing "
            "was accepted. Reload the page to carry on."))
    if not terms.owes(settings, user):
        return {"status": "ok"}
    if not body.agreed:
        raise HTTPException(status_code=400, detail="Tick the box first, to say that you agree.")
    try:
        done = await terms.accept(settings, user)
    except terms.NotRecorded:
        words = ("Your acceptance could not be recorded, so you cannot go on yet. Try again in a few "
                 "minutes. If it happens again, tell an administrator.")
        if user.get("isAdmin"):
            # The one way left to the switch (Accept the terms at sign-in).
            _keep(request, user, {**user[terms.KEY], terms.SETTINGS_ONLY: True})
            words = ("Your acceptance could not be recorded, so you cannot go on yet. Try again in a few "
                     "minutes. As an administrator you can open System Settings meanwhile, and nothing else.")
        return JSONResponse(status_code=502, content={
            "detail": words, "settingsOnly": bool(user.get("isAdmin"))})
    _keep(request, user, {"state": terms.OK})
    parent_type, parent_id = done.parent
    await action_log.record_action(
        client_for(settings, user),
        app=action_log.APP_MENTOR_PROFILE, category=action_log.CAT_RECORD_EDIT,
        action=action_log.ACT_TERMS_ACCEPTED, parent_type=parent_type, parent_id=parent_id,
        summary="Accepted the terms of use, the privacy policy and the code of conduct at sign-in",
        actor_id=user["userId"], actor_name=user.get("name") or user["userName"],
        details={"userId": user["userId"], "fields": done.fields,
                 **({"contactDate": done.contact_date} if done.contact_date else {}),
                 **({"notWritten": done.failed} if done.failed else {})},
    )
    return {"status": "ok"}
