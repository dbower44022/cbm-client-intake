"""The Courses tab's API (prds/145-course-editor-plan.md, task 5): the course
editor and the approval screen, under ``/central/api/courses``.

Mounted on ``central.router.router``, so it sits beside the other central
screens and signs people in the same way (CS7, ``central/access.py``). It
answers 404 unless both ``CENTRAL_SERVICES`` and ``CENTRAL_COURSES`` are on,
read per request. Every rule is in ``workflow.py``; every action is written
to the central history, category *Courses*.
"""

from __future__ import annotations

from datetime import datetime, timezone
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


# --- Review this draft (CE7, D11; task 6) ----------------------------------------------------


def _claude(request: Request, settings: Any):
    """The Claude client: a test's fake, else this system's own key."""
    factory = getattr(request.app.state, "anthropic_client", None)
    if factory is not None:
        return factory()
    import anthropic

    return anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key, timeout=120.0, max_retries=1)


@router.post("/{course_id}/review")
async def course_review(course_id: str, request: Request):
    """*Review this draft*: Claude's notes beside each step. A press that
    cannot run answers ``reviewed: false`` with the words saying why."""
    from ..router import _actor, _people
    from . import review

    who = await _who(request)
    body = await _body(request)
    try:
        got = await workflow.to_review(_store(), course_id, body, who)
    except Refused as exc:
        return _refused(exc)
    settings = get_settings()
    words = review.unavailable_reason(
        settings, has_client=getattr(request.app.state, "anthropic_client", None) is not None)
    budget = float(settings.course_review_monthly_budget or 0)
    if not words:
        try:
            spent = review.spent_this_month(await _people().list_history(limit=5000), courses.CATEGORY)
        except Exception:  # noqa: BLE001 — a fault reading the spend never opens the budget
            spent = None
        if spent is None:
            words = review.UNREADABLE
        elif spent >= budget:
            words = review.SPENT.format(budget=budget)
    if words:
        return {"reviewed": False, "words": words}
    outcome = await review.review(
        _claude(request, settings), got["model"], model_id=settings.course_review_model or "claude-opus-5-5",
        ceiling=float(settings.course_review_cost_ceiling or 0), secrets=review.secrets_for(settings))
    done = not outcome.error
    summary = (f"Reviewed version {got['version']} of {got['title']} ({course_id}): "
               f"{len(outcome.notes)} {'note' if len(outcome.notes) == 1 else 'notes'}" if done
               else f"Review of version {got['version']} of {got['title']} ({course_id}) failed: {outcome.error}")
    details = {"courseId": course_id, "version": got["version"], "cost": round(outcome.cost, 6),
               "model": outcome.model}
    if done:
        details.update(summary=outcome.summary, notes=outcome.notes)
    else:
        details["error"] = outcome.error
    # The central history alone: a review changes nothing, and its notes are
    # not a CRM action. Its cost counts against the month's budget from here.
    try:
        await _people().add_history({
            "actor_chapter_id": who.get("chapterId") or "", "actor_user_id": who.get("userId") or "",
            "actor_name": _actor(who)[:255], "category": courses.CATEGORY, "action": review.ACTION,
            "summary": summary, "details": details})
    except Exception as exc:  # noqa: BLE001 — the trainer still gets the notes
        import logging

        logging.getLogger("cbm_intake.central.courses.review").warning(
            "course review: the history entry could not be written: %s", exc)
    if not done:
        return {"reviewed": False, "words": outcome.error}
    return {"reviewed": True,
            "review": {"version": got["version"], "at": datetime.now(timezone.utc).isoformat(),
                       "by": _actor(who), "summary": outcome.summary, "notes": outcome.notes,
                       "model": outcome.model}}
