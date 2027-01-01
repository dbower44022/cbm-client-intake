"""The practice mailbox page's endpoints (``/practicemail/api``),
prds/156-practice-mailbox-plan.md. Every signed-in member of a training
system may use them; anywhere else each one answers 404."""

from __future__ import annotations

import logging
from typing import Any, Awaitable, TypeVar

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from assignments.auth import current_user
from core import action_log
from core.config import Settings, get_settings
from core.gmail import GmailError, MessageGoneError, SandboxAddressRefused

from . import rules, service

log = logging.getLogger("cbm_intake.practicemail")
router = APIRouter(prefix="/practicemail/api", tags=["practicemail"])

#: This page's name in the action log.
APP = "Practice Mailbox"
ACTION = "Practice Email Sent"
T = TypeVar("T")


class WriteIn(BaseModel):
    person: str = Field(default="", max_length=40)
    initials: str = Field(default="", max_length=10)
    to: str = Field(default="", max_length=400)
    subject: str = Field(default="", max_length=2000)
    body: str = Field(default="", max_length=100_000)


class ReplyIn(BaseModel):
    messageId: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    person: str = Field(default="", max_length=400)
    body: str = Field(default="", max_length=100_000)


def _member(request: Request) -> tuple[dict[str, Any], Settings]:
    settings = get_settings()
    if not rules.active(settings):
        raise HTTPException(status_code=404, detail="Not Found")
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return user, settings


async def _answer(work: Awaitable[T], failure: str) -> T:
    try:
        return await work
    except service.Refused as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except MessageGoneError:
        raise HTTPException(status_code=400, detail="This email is no longer in the practice mailbox.")
    except SandboxAddressRefused as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except GmailError as exc:
        log.warning("practice mailbox: %s", exc)
        if str(exc).startswith("Gmail auth failed"):  # raised before anything is sent
            failure = (f"Google does not let the application open {rules.mailbox()}. Tell whoever runs the "
                       "training system: the mailbox may not exist yet, or its address in System Settings is wrong.")
        raise HTTPException(status_code=502, detail=failure)


@router.get("/me")
async def me(request: Request) -> dict[str, Any]:
    """What the page's two forms offer. Reads no mail."""
    user, settings = _member(request)
    return {
        "user": {"name": user.get("name") or user.get("userName") or ""},
        "domain": rules.domain(settings),
        "sharedMailbox": rules.shared_mailbox(settings),
        "days": rules.DAYS_SHOWN,
        "people": [{"key": k, "name": f"{first} {last}"} for k, (first, last) in rules.PEOPLE.items()],
    }


@router.get("/conversations")
async def conversations(request: Request) -> dict[str, Any]:
    _, settings = _member(request)
    return await _answer(service.conversations(settings),
                         "The practice mailbox could not be read. Try again in a minute.")


@router.get("/conversation")
async def conversation(request: Request, id: str, person: str) -> dict[str, Any]:
    _, settings = _member(request)
    if not id.isalnum() or len(id) > 64:
        raise HTTPException(status_code=400, detail="This conversation does not exist.")
    return await _answer(service.conversation(settings, id, person),
                         "This conversation could not be read. Try again in a minute.")


async def _sent(user: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
    await action_log.log_action(
        app=APP, category=action_log.CAT_COMMUNICATION, action=ACTION, parent_type="", parent_id="",
        summary=f"Practice email from {out['person']} to {out['to']}",
        actor_id=user.get("userId") or "", actor_name=user.get("name") or user.get("userName") or "")
    return out


@router.post("/write")
async def write(body: WriteIn, request: Request) -> dict[str, Any]:
    user, settings = _member(request)
    return await _sent(user, await _answer(
        service.write(settings, body.person, body.initials, body.to, body.subject, body.body), _NOT_SURE))


@router.post("/reply")
async def reply(body: ReplyIn, request: Request) -> dict[str, Any]:
    user, settings = _member(request)
    return await _sent(user, await _answer(
        service.reply(settings, body.messageId, body.person, body.body), _NOT_SURE))


#: A send that failed may still have gone (core/gmail.py never retries one).
_NOT_SURE = ("Google did not confirm that the message was sent. Press Check for new mail and look for it "
             "before you send it again.")
