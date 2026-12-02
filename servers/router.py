"""FastAPI routes for Server Administration (``/servers/api``),
prds/server-admin-plan.md § 4.2.

Behind ``SERVER_ADMIN`` (read per request). The page's endpoints are gated per
request to ``SYSTEM_MANAGEMENT_ALLOWED_TEAMS``; administrators always pass.
Changing anything — adding or removing a server, a new enrollment code — needs
a CRM administrator (SA5); a non-administrator is told so in words.

The agent's endpoints carry no session: the report proves itself with the
agent's token (or, once, its enrollment code), and the program and install
script are not secret.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse, Response

from assignments.auth import clear_session, current_user, is_member
from core.config import get_settings

from . import service
from .store import server_store

router = APIRouter(prefix="/servers/api", tags=["servers"])
log = logging.getLogger("cbm_intake.servers")

#: A report larger than this is refused; a normal one is a few kilobytes.
MAX_REPORT_BYTES = 512 * 1024
ADMIN_ONLY = "Only a CRM administrator can {what}."


def _on() -> None:
    if not get_settings().server_admin:
        raise HTTPException(status_code=404, detail="Server Administration is not switched on.")


def _require_user(request: Request) -> dict:
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    _on()
    teams = get_settings().system_management_allowed_teams_list
    if not is_member(user, teams):
        raise HTTPException(status_code=403, detail=(
            "Your account is not authorized to use Server Administration "
            f"(requires the {', '.join(teams) or 'admin'} team)."))
    return user


def _require_admin(user: dict, what: str) -> None:
    if not user.get("isAdmin"):
        raise HTTPException(status_code=403, detail=ADMIN_ONLY.format(what=what))


def _store():
    store = server_store(get_settings())
    if store is None:
        raise HTTPException(status_code=503, detail=(
            "Server Administration needs the application database, which this "
            "deployment does not have."))
    return store


def _app_url(request: Request) -> str:
    return (get_settings().app_base_url or str(request.base_url)).rstrip("/")


def _actor(user: dict) -> str:
    return user.get("name") or user.get("userName") or ""


async def _log(user: dict, action: str, server: dict, summary: str) -> None:
    from core.action_log import log_action

    await log_action(
        app=service.APP, category="Servers", action=action,
        # No CRM record: a server lives in the application database.
        parent_type="", parent_id="", summary=summary,
        actor_id=user.get("userId") or "", actor_name=_actor(user),
        details={"serverId": server.get("id") or "", "server": server.get("name") or ""})


async def _alert(text: str) -> None:
    from core import monitoring

    await monitoring.send_alert(get_settings(), text)


# --- the page ---------------------------------------------------------------------------


@router.post("/logout")
async def logout(request: Request) -> dict:
    clear_session(request)
    return {"status": "ok"}


@router.get("/session")
async def session(request: Request) -> dict:
    user = _require_user(request)
    return {"userName": user["userName"], "name": user["name"], "isAdmin": bool(user.get("isAdmin"))}


@router.get("/servers")
async def servers(request: Request) -> dict:
    _require_user(request)
    s = get_settings()
    latest = service.agent_version()
    rows = await _store().list_servers()
    return {"servers": [service.public_server(r, s.server_silence_minutes, latest) for r in rows],
            "agentVersion": latest}


@router.post("/servers")
async def add_server(request: Request) -> dict:
    user = _require_user(request)
    _require_admin(user, "add a server")
    body = await request.json()
    try:
        server, code = await service.add_server(_store(), str(body.get("name") or ""), _actor(user))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    await _log(user, "Add server", server, f"Added server {server['name']}")
    return {"server": service.public_server(server, get_settings().server_silence_minutes,
                                            service.agent_version()),
            "code": code, "command": service.install_command(_app_url(request), code),
            "minutes": service.CODE_MINUTES}


@router.post("/servers/{server_id}/code")
async def new_code(server_id: str, request: Request) -> dict:
    user = _require_user(request)
    _require_admin(user, "make an enrollment code")
    try:
        server, code = await service.renew_code(_store(), server_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    await _log(user, "New enrollment code", server, f"New enrollment code for {server['name']}")
    return {"code": code, "command": service.install_command(_app_url(request), code),
            "minutes": service.CODE_MINUTES}


@router.delete("/servers/{server_id}")
async def remove_server(server_id: str, request: Request) -> dict:
    user = _require_user(request)
    _require_admin(user, "remove a server")
    store = _store()
    server = await store.get_server(server_id)
    if not server or server.get("removed_at") or not await store.remove(server_id):
        raise HTTPException(status_code=404, detail="That server is not listed.")
    await _log(user, "Remove server", server, f"Removed server {server['name']}")
    return {"status": "removed"}


# --- the agent ----------------------------------------------------------------------------


@router.post("/agent/report")
async def agent_report(request: Request) -> Response:
    _on()
    raw = await request.body()
    if len(raw) > MAX_REPORT_BYTES:
        return JSONResponse({"detail": "The report is too large."}, status_code=413)
    try:
        payload: Any = json.loads(raw or b"{}")
    except ValueError:
        return JSONResponse({"detail": "The report is not JSON."}, status_code=400)
    if not isinstance(payload, dict):
        return JSONResponse({"detail": "The report is not an object."}, status_code=400)
    try:
        answer = await service.take_report(_store(), request.headers.get("authorization", ""),
                                           payload, alert=_alert)
    except service.ReportRefused as exc:
        return JSONResponse({"detail": exc.detail}, status_code=exc.status)
    return JSONResponse(answer)


@router.get("/agent/install.sh")
async def agent_install(request: Request) -> Response:
    _on()
    return PlainTextResponse(service.install_script(_app_url(request)),
                             headers={"Cache-Control": "no-store"})


@router.get("/agent/agent.py")
async def agent_program() -> Response:
    _on()
    return Response(service.agent_source(), media_type="text/x-python",
                    headers={"Cache-Control": "no-store"})
