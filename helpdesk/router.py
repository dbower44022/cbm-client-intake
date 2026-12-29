"""Help's endpoints (UI_HELP; UI-STANDARDS.md UI-30): ask the help agent,
and report a defect or request an enhancement.

- ``GET  /api/help/state``  whether the agent can answer now, and why not.
- ``POST /api/help/ask``    one question about the page the member is on.
- ``POST /api/help/report`` a defect or an enhancement request, sent with the
  page, the version, the time and the member to the system's alert address
  (``ALERT_EMAIL_TO``), and written to the web log as ``help-report``.

The agent's spend is kept per month in the preferences table (one row for
the whole application), within the training help's monthly budget setting.
"""

from __future__ import annotations

import datetime as _dt
import logging
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from assignments.auth import current_user
from core.config import get_settings

from . import agent

log = logging.getLogger("cbm_intake.helpdesk")
router = APIRouter(prefix="/api/help", tags=["help"])

SPEND_USER = "_helpdesk"


def _member(request: Request) -> dict[str, Any]:
    if not get_settings().ui_help:
        raise HTTPException(status_code=404, detail="Not found.")
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return user


def _month_key() -> str:
    return "help.spend." + _dt.date.today().strftime("%Y-%m")


async def _spent(request: Request) -> float:
    store = getattr(request.app.state, "submission_store", None)
    if store is None:
        return 0.0
    try:
        v = await store.get_user_preference(SPEND_USER, _month_key())
    except Exception:  # noqa: BLE001 — a database fault keeps the agent closed
        return float("inf")
    return float(v or 0)


async def _add_spend(request: Request, cost: float) -> None:
    store = getattr(request.app.state, "submission_store", None)
    if store is None or not cost:
        return
    try:
        await store.set_user_preference(SPEND_USER, _month_key(), round(await _spent(request) + cost, 4))
    except Exception:  # noqa: BLE001
        log.exception("help agent: the month's spend could not be kept")


async def _state(request: Request) -> dict[str, Any]:
    s = get_settings()
    if not s.anthropic_api_key and getattr(request.app.state, "anthropic_client", None) is None:
        return {"available": False, "words": "The help assistant is not set up for this chapter."}
    if await _spent(request) >= float(s.training_help_monthly_budget or 0):
        return {"available": False, "words": "The help assistant has reached this month's budget. "
                                              "Use the guides, or ask a staff administrator."}
    return {"available": True, "words": ""}


@router.get("/state")
async def help_state(request: Request) -> dict:
    _member(request)
    return await _state(request)


class AskIn(BaseModel):
    question: str = Field(max_length=agent.QUESTION_MAX)
    page: str = Field(default="/", max_length=300)
    appName: str = Field(default="", max_length=120)


def _client(request: Request):
    factory = getattr(request.app.state, "anthropic_client", None)
    if factory is not None:
        return factory()
    import anthropic

    return anthropic.AsyncAnthropic(api_key=get_settings().anthropic_api_key, timeout=90.0, max_retries=1)


@router.post("/ask")
async def ask(body: AskIn, request: Request) -> dict:
    _member(request)
    question = (body.question or "").strip()
    if not question:
        raise HTTPException(status_code=422, detail="Type a question first.")
    state = await _state(request)
    if not state["available"]:
        return {"answered": False, "words": state["words"]}
    s = get_settings()
    out = await agent.answer(_client(request), body.page, body.appName, question,
                             model=s.training_help_model or "claude-opus-5-5",
                             here=await agent.guides_here(s))
    await _add_spend(request, out.cost)
    log.info("help agent: %s, %s, $%.4f", body.page, "answered" if out.answer else "failed", out.cost)
    if out.answer:
        return {"answered": True, "answer": out.answer}
    return {"answered": False, "words": "Help could not answer. Try again in a minute, or ask a staff administrator."}


class ReportIn(BaseModel):
    kind: Literal["defect", "enhancement"]
    text: str = Field(min_length=1, max_length=4000)
    page: str = Field(default="", max_length=300)
    version: str = Field(default="", max_length=40)
    browser: str = Field(default="", max_length=300)


@router.post("/report")
async def report(body: ReportIn, request: Request) -> dict:
    """A defect or an enhancement request, sent to the system's alert address.
    Never fails the member: with no channel set up it is still in the log."""
    from core.monitoring import send_alert
    from core.version import __version__

    user = _member(request)
    s = get_settings()
    when = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    title = "Defect report" if body.kind == "defect" else "Enhancement request"
    text = (f"{title} from {user.get('name') or user['userName']} ({user['userName']})\n"
            f"Page: {body.page}\nVersion: {body.version or __version__}\n"
            f"Time: {when}\nBrowser: {body.browser}\n\n{body.text.strip()}")
    log.info("help-report %s from %s on %s", body.kind, user["userName"], body.page)
    await send_alert(s, text)
    return {"status": "ok"}
