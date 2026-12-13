"""FastAPI routes for central services (prds/central-services-plan.md, phase 1).

Two routers, both behind ``CENTRAL_SERVICES`` (read per request; off, every
route answers 404):

- ``router`` (``/central/api``): the administrator's screens. Phase 1 opens
  them to CRM administrators only, signed in with this deployment's own
  sign-in; a signed-in person who is not one is refused in words. Phase 2
  brings the hand-off from a chapter's application (CS7).
- ``chapter_router`` (``/central/api/v1``): what chapters' applications call.
  No session: the enrollment trade proves itself with the one-time code, every
  other request with the chapter's token and the handshake headers
  (``central/contract.py``).
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from assignments.auth import clear_session, current_user
from core.config import get_settings

from . import contract, service
from .store import chapter_store

router = APIRouter(prefix="/central/api", tags=["central"])
chapter_router = APIRouter(prefix=contract.PREFIX, tags=["central-chapters"])
log = logging.getLogger("cbm_intake.central")

ADMIN_ONLY = ("Central services is open to CRM administrators only for now. "
              "Ask a CRM administrator if you need it.")
MAX_BODY_BYTES = 64 * 1024


def _on() -> None:
    if not get_settings().central_services:
        raise HTTPException(status_code=404, detail="Central services is not switched on.")


def _require_admin(request: Request) -> dict:
    _on()
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    if not user.get("isAdmin"):
        raise HTTPException(status_code=403, detail=ADMIN_ONLY)
    return user


def _store():
    store = chapter_store(get_settings())
    if store is None:
        raise HTTPException(status_code=503, detail=(
            "Central services needs the application database, which this deployment does not have."))
    return store


def _actor(user: dict) -> str:
    return user.get("name") or user.get("userName") or ""


async def _log(user: dict, action: str, chapter: dict, summary: str,
               fields: dict[str, Any] | None = None) -> None:
    from core.action_log import log_action

    details: dict[str, Any] = {"chapterId": chapter.get("id") or "", "chapter": chapter.get("name") or ""}
    if fields:
        details["fields"] = fields
    await log_action(
        app=service.APP, category="Chapters", action=action,
        # No CRM record: a chapter lives in the central system's database.
        parent_type="", parent_id="", summary=summary,
        actor_id=user.get("userId") or "", actor_name=_actor(user), details=details)


async def _body(request: Request) -> dict:
    try:
        body = await request.json()
    except ValueError:
        raise HTTPException(status_code=400, detail="The request is not JSON.")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="The request is not an object.")
    return body


def _labels(changes: dict[str, Any]) -> str:
    return ", ".join(service.FIELD_LABELS.get(k, k).lower() for k in changes)


# --- the administrator's screens -----------------------------------------------------------


@router.post("/logout")
async def logout(request: Request) -> dict:
    clear_session(request)
    return {"status": "ok"}


@router.get("/session")
async def session(request: Request) -> dict:
    user = _require_admin(request)
    return {"userName": user.get("userName") or "", "name": user.get("name") or "",
            "isAdmin": True, "codeHours": service.CODE_HOURS, "apiVersion": contract.API_VERSION}


@router.get("/chapters")
async def chapters(request: Request) -> dict:
    _require_admin(request)
    rows = await _store().list()
    return {"chapters": [service.public_chapter(r) for r in rows]}


@router.get("/chapters/{chapter_id}")
async def chapter(chapter_id: str, request: Request) -> dict:
    _require_admin(request)
    row = await _store().get(chapter_id)
    if not row:
        raise HTTPException(status_code=404, detail="That chapter is not listed.")
    return {"chapter": service.public_chapter(row)}


@router.post("/chapters")
async def add_chapter(request: Request) -> dict:
    user = _require_admin(request)
    body = await _body(request)
    try:
        row = await service.add_chapter(_store(), body, _actor(user))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    await _log(user, "Add chapter", row, f"Added chapter {row['name']}",
               {k: {"from": None, "to": row.get(k)} for k in service.FIELD_LABELS if row.get(k)})
    return {"chapter": service.public_chapter(row)}


@router.put("/chapters/{chapter_id}")
async def edit_chapter(chapter_id: str, request: Request) -> dict:
    user = _require_admin(request)
    body = await _body(request)
    try:
        row, changes = await service.edit_chapter(_store(), chapter_id, body)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if changes:
        await _log(user, "Edit chapter", row, f"Changed the {_labels(changes)} of {row['name']}",
                   changes)
    return {"chapter": service.public_chapter(row), "changed": list(changes)}


@router.post("/chapters/{chapter_id}/code")
async def issue_code(chapter_id: str, request: Request) -> dict:
    user = _require_admin(request)
    try:
        row, code, expires = await service.issue_code(_store(), chapter_id, _actor(user))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    await _log(user, "Issue enrollment code", row, f"Issued an enrollment code for {row['name']}")
    return {"code": code, "expiresAt": expires, "hours": service.CODE_HOURS,
            "centralUrl": (get_settings().app_base_url or str(request.base_url)).rstrip("/")}


async def _status_action(request: Request, chapter_id: str, action: str, label: str, run) -> dict:
    user = _require_admin(request)
    try:
        row, changes = await run(_store(), chapter_id, _actor(user))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    await _log(user, action, row, f"{label} {row['name']}", changes)
    return {"chapter": service.public_chapter(row)}


@router.post("/chapters/{chapter_id}/revoke")
async def revoke(chapter_id: str, request: Request) -> dict:
    return await _status_action(request, chapter_id, "Revoke token", "Revoked the token of",
                                service.revoke)


@router.post("/chapters/{chapter_id}/suspend")
async def suspend(chapter_id: str, request: Request) -> dict:
    return await _status_action(request, chapter_id, "Suspend chapter", "Suspended",
                                lambda s, i, a: service.set_status(s, i, "suspended", a))


@router.post("/chapters/{chapter_id}/restore")
async def restore(chapter_id: str, request: Request) -> dict:
    return await _status_action(request, chapter_id, "Restore chapter", "Restored",
                                lambda s, i, a: service.set_status(s, i, "restore", a))


@router.post("/chapters/{chapter_id}/left")
async def mark_left(chapter_id: str, request: Request) -> dict:
    return await _status_action(request, chapter_id, "Mark chapter as left",
                                "Marked as having left the network:",
                                lambda s, i, a: service.set_status(s, i, "left", a))


# --- what chapters call (central/contract.py) ----------------------------------------------


async def _chapter_body(request: Request) -> dict:
    raw = await request.body()
    if len(raw) > MAX_BODY_BYTES:
        raise service.Refused(413, "The request is too large.")
    if not raw.strip():
        return {}
    import json

    try:
        body = json.loads(raw)
    except ValueError:
        raise service.Refused(400, "The request is not JSON.")
    if not isinstance(body, dict):
        raise service.Refused(400, "The request is not an object.")
    # Fields this central system does not know are ignored (a chapter ahead of
    # it): never refused. See central/CLAUDE.md, "How the API is versioned".
    return body


def _refused(exc: service.Refused) -> JSONResponse:
    return JSONResponse({"detail": exc.detail, "apiVersion": contract.API_VERSION}, status_code=exc.status)


@chapter_router.post("/enroll")
async def enroll(request: Request):
    _on()
    try:
        body = await _chapter_body(request)
        return await service.enroll(_store(), body, request.headers)
    except service.Refused as exc:
        return _refused(exc)


@chapter_router.post("/handshake")
async def handshake(request: Request):
    _on()
    store = _store()
    try:
        await _chapter_body(request)
        chapter = await service.authenticate(store, request.headers.get("authorization", ""),
                                             request.headers)
        return await service.handshake(store, chapter)
    except service.Refused as exc:
        return _refused(exc)
