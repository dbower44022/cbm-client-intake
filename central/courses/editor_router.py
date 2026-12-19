"""The Courses tab's API (prds/145-course-editor-plan.md, task 5): the course
editor and the approval screen, under ``/central/api/courses``.

Mounted on ``central.router.router``, so it sits beside the other central
screens and signs people in the same way (CS7, ``central/access.py``). It
answers 404 unless both ``CENTRAL_SERVICES`` and ``CENTRAL_COURSES`` are on,
read per request. Every rule is in ``workflow.py``; every action is written
to the central history, category *Courses*.
"""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response

from core.config import get_settings

from ..service import Refused
from . import service as courses
from . import workflow
from .router import OFF
from .store import course_store

router = APIRouter(prefix="/courses", tags=["central"])


def _on() -> None:
    settings = get_settings()
    if not settings.central_services:
        raise HTTPException(status_code=404, detail="Central services is not switched on.")
    if not settings.central_courses:
        raise HTTPException(status_code=404, detail=OFF)


def _store():
    store = course_store(get_settings())
    if store is None:
        raise HTTPException(status_code=503, detail=(
            "Central services needs the application database, which this deployment does not have."))
    return store


async def _who(request: Request) -> dict:
    from ..router import _identity

    _on()
    return await _identity(request)


def _refused(exc: Refused) -> JSONResponse:
    return JSONResponse(status_code=exc.status,
                        content={"detail": exc.detail, **(getattr(exc, "extra", None) or {})})


async def _log(who: dict, course_id: str, entry: dict[str, Any]) -> None:
    from ..router import _log as central_log

    extra = {"courseId": course_id}
    if entry.get("reason"):
        extra["reason"] = entry["reason"]
    await central_log(who, entry["action"], {"id": who.get("chapterId") or "", "name": who.get("chapterName") or ""},
                      entry["summary"], entry.get("fields"), category=courses.CATEGORY, extra=extra)


async def _events(course_id: str) -> list[dict[str, Any]]:
    """The course's entries in the central history, newest first."""
    from ..router import _people

    try:
        rows = await _people().list_history()
    except Exception:  # noqa: BLE001 — the history never stops the editor
        return []
    out = []
    for r in rows:
        details = r.get("details") or {}
        if r.get("category") == courses.CATEGORY and details.get("courseId") == course_id:
            out.append({"at": r["at"].isoformat() if hasattr(r.get("at"), "isoformat") else r.get("at"),
                        "who": r.get("actor_name") or "", "action": r.get("action") or "",
                        "summary": r.get("summary") or "", "details": details})
    return out


async def _body(request: Request) -> dict:
    from ..router import _body as central_body

    return await central_body(request)


@router.get("")
async def course_list(request: Request):
    who = await _who(request)
    try:
        return await workflow.list_courses(_store(), who)
    except Refused as exc:
        return _refused(exc)


@router.post("")
async def course_create(request: Request):
    who = await _who(request)
    body = await _body(request)
    try:
        out, entry = await workflow.create(_store(), body, who)
    except Refused as exc:
        return _refused(exc)
    await _log(who, out["id"], entry)
    return out


@router.get("/pictures/{digest}")
async def course_picture(digest: str, request: Request):
    """A picture a draft or revision shows, for trainers and approvers only."""
    who = await _who(request)
    try:
        pic = await workflow.picture_bytes(_store(), digest, who)
    except Refused as exc:
        return _refused(exc)
    return Response(content=bytes(pic["data"]), media_type=pic["content_type"],
                    headers={"Cache-Control": "private, max-age=3600"})


@router.get("/{course_id}")
async def course_open(course_id: str, request: Request):
    who = await _who(request)
    try:
        return await workflow.open_course(_store(), course_id, who, await _events(course_id))
    except Refused as exc:
        return _refused(exc)


@router.put("/{course_id}/draft")
async def course_save(course_id: str, request: Request):
    who = await _who(request)
    body = await _body(request)
    try:
        out, entry = await workflow.save(_store(), course_id, body, who)
    except Refused as exc:
        return _refused(exc)
    await _log(who, course_id, entry)
    return out


@router.post("/{course_id}/pictures")
async def course_upload(course_id: str, request: Request):
    who = await _who(request)
    body = await _body(request)
    try:
        return await workflow.picture(_store(), course_id, body, who)
    except Refused as exc:
        return _refused(exc)


@router.get("/{course_id}/preview")
async def course_preview(course_id: str, request: Request, version: Optional[int] = None,
                         revision: str = ""):
    who = await _who(request)
    try:
        page = await workflow.preview(_store(), course_id, who, version=version, revision=revision)
    except Refused as exc:
        return HTMLResponse(f"<!DOCTYPE html><p>{exc.detail}</p>", status_code=exc.status)
    return HTMLResponse(page, headers={"Cache-Control": "no-store"})


@router.get("/{course_id}/changes")
async def course_changes(course_id: str, request: Request):
    who = await _who(request)
    try:
        return await workflow.changes(_store(), course_id, who)
    except Refused as exc:
        return _refused(exc)


async def _act(request: Request, course_id: str, run, needs_body: bool = True):
    who = await _who(request)
    body = await _body(request) if needs_body else {}
    try:
        out, entry = await run(_store(), course_id, body, who) if needs_body else await run(_store(), course_id, who)
    except Refused as exc:
        return _refused(exc)
    await _log(who, course_id, entry)
    return out


@router.post("/{course_id}/publish")
async def course_publish(course_id: str, request: Request):
    return await _act(request, course_id, workflow.publish)


@router.post("/{course_id}/withdraw")
async def course_withdraw(course_id: str, request: Request):
    return await _act(request, course_id, workflow.withdraw, needs_body=False)


@router.post("/{course_id}/approve")
async def course_approve(course_id: str, request: Request):
    return await _act(request, course_id, workflow.approve)


@router.post("/{course_id}/return")
async def course_return(course_id: str, request: Request):
    return await _act(request, course_id, workflow.return_)


@router.post("/{course_id}/retire")
async def course_retire(course_id: str, request: Request):
    return await _act(request, course_id, workflow.ask_retire)
