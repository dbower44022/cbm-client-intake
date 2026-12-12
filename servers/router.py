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

from assignments.auth import clear_session, current_user, is_member, team_requirement
from core.config import get_settings

from . import actions as _actions
from . import releases as _releases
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
            f"(requires {team_requirement(teams)})."))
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


def _cloud_for(server: dict, cloud: dict) -> Any:
    did = server.get("droplet_id")
    return cloud.get(f"droplet:{did}") if did else None


@router.get("/servers")
async def servers(request: Request) -> dict:
    _require_user(request)
    s = get_settings()
    latest = service.agent_version()
    store = _store()
    from . import cloud as _cloud

    await _cloud.refresh_if_stale(store, s)
    await _releases.refresh_if_stale()
    rows = await store.list_servers()
    cloud = {k: _cloud.mark_stale(v) for k, v in (await store.cloud()).items()}
    limits = service.Limits(s)
    out = []
    for r in rows:
        row = service.public_server(r, limits, latest, cloud=_cloud_for(r, cloud))
        row["crm_release"] = _releases.for_server(r.get("last_reading"))
        out.append(row)
    return {"servers": out,
            "releases": _releases.page_state(),
            "agentVersion": latest, "account": cloud.get("account"),
            "hosting": cloud.get("hosting"), "tokenSet": bool((s.do_api_token or "").strip()),
            "snapshotTokenSet": bool((s.do_snapshot_token or "").strip()),
            "menu": _actions.menu(),
            "setup": service.setup_steps(s, rows),
            "setupLink": ("/setup/#integrations/digitalocean/wizard" if s.integrations_tab
                          else "/setup/")}


@router.get("/servers/{server_id}/trend")
async def trend(server_id: str, request: Request, range: str = "24h") -> dict:
    _require_user(request)
    store = _store()
    server = await store.get_server(server_id)
    if not server or server.get("removed_at"):
        raise HTTPException(status_code=404, detail="That server is not listed.")
    if range not in ("24h", "30d"):
        raise HTTPException(status_code=400, detail="The range is 24h or 30d.")
    return await service.trend(store, server_id, range)


@router.get("/droplets")
async def droplets(request: Request) -> dict:
    """The hosting account's droplets, for linking a server by hand."""
    _require_user(request)
    from core.digitalocean import DigitalOceanClient, DOError

    token = (get_settings().do_api_token or "").strip()
    if not token:
        raise HTTPException(status_code=409, detail=(
            "No DigitalOcean token is set. An administrator sets it at System Settings, "
            "Server Administration — DigitalOcean token."))
    from .cloud import droplet_summary

    try:
        found = await DigitalOceanClient(token).droplets()
    except DOError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return {"droplets": [droplet_summary(d) for d in found]}


@router.put("/servers/{server_id}/droplet")
async def link_droplet(server_id: str, request: Request) -> dict:
    user = _require_user(request)
    _require_admin(user, "link a server to its droplet")
    body = await request.json()
    droplet_id = str(body.get("dropletId") or "").strip()
    if droplet_id and not droplet_id.isdigit():
        raise HTTPException(status_code=400, detail="A droplet id is a number.")
    store = _store()
    server = await store.get_server(server_id)
    if not server or server.get("removed_at"):
        raise HTTPException(status_code=404, detail="That server is not listed.")
    await store.set_droplet(server_id, droplet_id)
    await _log(user, "Link droplet", server,
               f"Linked {server['name']} to droplet {droplet_id or '(none)'}")
    return {"status": "ok", "dropletId": droplet_id}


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
    return {"server": service.public_server(server, service.Limits(get_settings()),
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


# --- the action menu (phase 3) -----------------------------------------------------------


def _public_action(a: dict) -> dict:
    keep = ("id", "action", "params", "asked_by", "asked_at", "snapshot_id", "state",
            "finished_at", "output", "step_at", "dump_path")
    return {**{k: a.get(k) for k in keep}, "label": _actions.label(a["action"])}


@router.get("/servers/{server_id}/actions")
async def list_actions(server_id: str, request: Request) -> dict:
    _require_user(request)
    rows = await _store().actions(server_id, limit=200)
    return {"actions": [_public_action(a) for a in rows]}


@router.post("/servers/{server_id}/actions")
async def run_action(server_id: str, request: Request) -> dict:
    user = _require_user(request)
    _require_admin(user, "run an action on a server")
    body = await request.json()
    store = _store()
    server = await store.get_server(server_id)
    if not server or server.get("removed_at"):
        raise HTTPException(status_code=404, detail="That server is not listed.")
    action = str(body.get("action") or "")
    try:
        row = await _actions.request(store, server, action, body.get("params") or {},
                                     str(body.get("confirm") or ""), _actor(user),
                                     get_settings().do_snapshot_token or "")
    except _actions.ActionRefused as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail)
    await _log(user, _actions.label(action), server,
               f"{_actions.label(action)} on {server['name']}"
               + (f" ({', '.join(f'{k} {v}' for k, v in row['params'].items())})" if row["params"] else ""))
    return {"action": _public_action(row)}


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
