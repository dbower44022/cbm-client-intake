"""The public set-password page and its API (plan E1 = A).

    GET  /password/{token}          the page, or one "no longer valid" page
    GET  /api/passwords/{token}     the user name, the purpose and the rules in words
    POST /api/passwords/{token}     set the password; honeypot

While ``APP_PASSWORD_MAIL`` is off every address here answers 404. A token
that is malformed, unknown, used, replaced or expired gets the same answer,
and that check never calls the CRM. No CRM id appears in the page or in any
answer. The password is never logged or echoed: the body model has no
length limits, because FastAPI's 422 echoes a refused field's input.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from core import action_log
from core.admin_client import admin_client_factory
from core.branding import render_page
from core.config import get_settings
from core.espo import EspoError

from . import service

log = logging.getLogger("cbm_intake.passwords")

FRONTEND_DIR = Path(__file__).resolve().parent / "frontend"
NO_LONGER_VALID = "This link is no longer valid."
_TOKEN = re.compile(r"^[A-Za-z0-9_-]{30,64}$")
APP_NAME = "Sign-in"

router = APIRouter(tags=["passwords-public"])


def _on() -> None:
    if not service.enabled(get_settings()):
        raise HTTPException(status_code=404, detail="Not Found")


def _store(request: Request) -> Any:
    return getattr(request.app.state, "password_store", None)


async def admin_client() -> Any:
    factory = admin_client_factory(get_settings())
    if factory is None:
        raise HTTPException(status_code=503, detail="The service is not available just now.")
    try:
        return await factory()
    except EspoError as exc:
        log.warning("passwords: provisioning sign-in failed: %s", exc)
        raise HTTPException(status_code=503, detail="The service is not available just now.")


async def _open(request: Request, token: str) -> dict[str, Any]:
    if not _TOKEN.match(token or ""):
        raise HTTPException(status_code=404, detail=NO_LONGER_VALID)
    row = await service.open_link(_store(request), token)
    if row is None:
        raise HTTPException(status_code=404, detail=NO_LONGER_VALID)
    return row


@router.get("/password/{token}", response_class=HTMLResponse)
async def page(token: str, request: Request) -> HTMLResponse:
    _on()
    settings = get_settings()
    try:
        await _open(request, token)
    except HTTPException:
        invalid = (FRONTEND_DIR / "invalid.html").read_text(encoding="utf-8")
        return HTMLResponse(render_page(invalid, settings), status_code=404)
    html = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
    return HTMLResponse(render_page(html, settings), headers={"Referrer-Policy": "no-referrer",
                                                              "Cache-Control": "no-store"})


@router.get("/api/passwords/{token}")
async def describe(token: str, request: Request) -> dict:
    _on()
    row = await _open(request, token)
    admin = await admin_client()
    try:
        crm = await service.crm_settings(admin)
    except EspoError as exc:
        log.warning("passwords: CRM settings unread: %s", exc)
        raise HTTPException(status_code=503, detail="The service is not available just now.")
    return {"userName": row["user_name"], "purpose": row["purpose"],
            "rules": service.rules_in_words(crm, service.min_length(get_settings()))}


class PasswordIn(BaseModel):
    password: str = ""
    confirm: str = ""
    company_url: str = ""  # honeypot


@router.post("/api/passwords/{token}")
async def choose(token: str, body: PasswordIn, request: Request) -> dict:
    _on()
    if body.company_url:
        raise HTTPException(status_code=404, detail=NO_LONGER_VALID)
    await _open(request, token)
    if body.password != body.confirm:
        raise HTTPException(status_code=400, detail="The two passwords are not the same. "
                                                    "Nothing was changed.")
    admin = await admin_client()
    try:
        done = await service.set_password(store=_store(request), admin=admin, token=token,
                                          password=body.password,
                                          floor=service.min_length(get_settings()))
    except service.Refused as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc))
    except EspoError as exc:
        log.warning("passwords: CRM refused the set for a link: %s", exc)
        raise HTTPException(status_code=502, detail="The CRM did not accept the password. "
                                                    "Nothing was changed; try again.")
    await action_log.log_action(
        app=APP_NAME, category="Security", action="Password set by link",
        # CActionLog.record does not list User, and a row naming an unlisted
        # type is refused whole (users/CLAUDE.md): the account rides in details.
        parent_type="", parent_id="",
        summary=f"{done['userName']} chose a password with a {done['purpose']} link",
        actor_id=done["userId"], actor_name=done["userName"],
        details={"userId": done["userId"],
                 "fields": {"password": {"from": "", "to": "chosen with a link"}}})
    return {"message": "Your password is set. You can sign in with it now.",
            "userName": done["userName"]}
