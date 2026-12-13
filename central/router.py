"""FastAPI routes for central services (prds/central-services-plan.md, phase 1).

Two routers, both behind ``CENTRAL_SERVICES`` (read per request; off, every
route answers 404):

- ``router`` (``/central/api``): the central screens. A person arrives by the
  hand-off from their own chapter's application (CS7, ``central/access.py``);
  the chapter screens and the People page are for central administrators, by
  central role (CS14), and everyone else sees what a member may see.
- ``handoff_router``: ``GET /central/handoff``, where the browser brings the
  one-time ticket.
- ``chapter_router`` (``/central/api/v1``): what chapters' applications call.
  No session: the enrollment trade proves itself with the one-time code, every
  other request with the chapter's token and the handshake headers
  (``central/contract.py``).
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from assignments.auth import clear_session, current_user
from core.config import get_settings

from . import access, contract, reports, service
from .store import chapter_store, people_store, report_store

router = APIRouter(prefix="/central/api", tags=["central"])
handoff_router = APIRouter(tags=["central"])
chapter_router = APIRouter(prefix=contract.PREFIX, tags=["central-chapters"])
log = logging.getLogger("cbm_intake.central")

ADMIN_ONLY = ("The chapter screens and the People page are for central services "
              "administrators. Ask a central services administrator if you need them.")
MAX_BODY_BYTES = 64 * 1024


def _on() -> None:
    if not get_settings().central_services:
        raise HTTPException(status_code=404, detail="Central services is not switched on.")


def _people():
    store = people_store(get_settings())
    if store is None:
        raise HTTPException(status_code=503, detail=(
            "Central services needs the application database, which this deployment does not have."))
    return store


async def _identity(request: Request) -> dict:
    """Who is asking and the roles they hold now (``central/access.py``)."""
    _on()
    try:
        return await access.identity(request.session.get(access.SESSION_KEY), current_user(request),
                                     _store(), _people())
    except service.Refused as exc:
        if getattr(exc, "expired", False):
            request.session.pop(access.SESSION_KEY, None)
        raise HTTPException(status_code=exc.status, detail=exc.detail)


async def _require_admin(request: Request) -> dict:
    who = await _identity(request)
    if "administrator" not in who["roles"]:
        raise HTTPException(status_code=403, detail=ADMIN_ONLY)
    return who


def _store():
    store = chapter_store(get_settings())
    if store is None:
        raise HTTPException(status_code=503, detail=(
            "Central services needs the application database, which this deployment does not have."))
    return store


def _actor(user: dict) -> str:
    name = user.get("name") or user.get("userName") or ""
    return f"{name} ({user['chapterName']})" if user.get("chapterName") else name


async def _log(user: dict, action: str, chapter: dict, summary: str,
               fields: dict[str, Any] | None = None, category: str = "Chapters",
               extra: dict[str, Any] | None = None) -> None:
    from core.action_log import log_action

    details: dict[str, Any] = {"chapterId": chapter.get("id") or "", "chapter": chapter.get("name") or ""}
    details.update(extra or {})
    if fields:
        details["fields"] = fields
    await log_action(
        app=service.APP, category=category, action=action,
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
    # Sign Out signs out everywhere at once (UI-30): the central session and,
    # where this deployment is also the chapter, the chapter's own.
    request.session.pop(access.SESSION_KEY, None)
    clear_session(request)
    return {"status": "ok"}


@router.get("/session")
async def session(request: Request) -> dict:
    who = await _identity(request)
    return {"userName": who["userName"], "name": who["name"], "email": who["email"],
            "chapterName": who["chapterName"], "via": who["via"], "bootstrap": who["bootstrap"],
            "roles": who["roles"], "roleWords": access.role_words(who["roles"]),
            "isAdministrator": "administrator" in who["roles"], "endsAt": who["endsAt"],
            # The Reports tab (phase 3, CS11): every report in full for the
            # support team and the committee; an administrator sees the tab
            # and is told which role shows them.
            "seesReports": reports.sees_all(who),
            "codeHours": service.CODE_HOURS, "apiVersion": contract.API_VERSION}


@router.get("/chapters")
async def chapters(request: Request) -> dict:
    await _require_admin(request)
    rows = await _store().list()
    return {"chapters": [service.public_chapter(r) for r in rows]}


@router.get("/chapters/{chapter_id}")
async def chapter(chapter_id: str, request: Request) -> dict:
    await _require_admin(request)
    row = await _store().get(chapter_id)
    if not row:
        raise HTTPException(status_code=404, detail="That chapter is not listed.")
    return {"chapter": service.public_chapter(row)}


@router.post("/chapters")
async def add_chapter(request: Request) -> dict:
    user = await _require_admin(request)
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
    user = await _require_admin(request)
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
    user = await _require_admin(request)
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
    user = await _require_admin(request)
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


# --- the People page (CS7, CS14) -----------------------------------------------------------


async def _people_payload() -> list[dict[str, Any]]:
    names = {c["id"]: c["name"] for c in await _store().list()}
    return [access.public_person(p, names) for p in await _people().list()]


@router.get("/people")
async def people(request: Request) -> dict:
    await _require_admin(request)
    return {"people": await _people_payload(), "roles": [
        {"key": r, "label": access.ROLE_WORDS[r]} for r in access.ROLES]}


async def _role(request: Request, chapter_id: str, user_id: str, grant: bool) -> dict:
    user = await _require_admin(request)
    body = await _body(request)
    role = str(body.get("role") or "")
    try:
        person, changes = await access.change_role(_people(), chapter_id, user_id, role, grant,
                                                    _actor(user))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    chapter = await _store().get(chapter_id) or {"id": chapter_id, "name": ""}
    who = person.get("name") or person.get("user_name") or user_id
    words = access.ROLE_WORDS[role]
    await _log(user, "Grant role" if grant else "Remove role", chapter,
               (f"Granted {who} the {words} role" if grant else f"Removed the {words} role from {who}"),
               changes, category="People", extra={"userId": user_id, "person": who})
    return {"person": access.public_person(person, {chapter_id: chapter.get("name") or ""})}


@router.post("/people/{chapter_id}/{user_id}/grant")
async def grant_role(chapter_id: str, user_id: str, request: Request) -> dict:
    return await _role(request, chapter_id, user_id, True)


@router.post("/people/{chapter_id}/{user_id}/remove")
async def remove_role(chapter_id: str, user_id: str, request: Request) -> dict:
    return await _role(request, chapter_id, user_id, False)


# --- the Reports tab (phase 3, CS11) --------------------------------------------------------


def _reports():
    store = report_store(get_settings())
    if store is None:
        raise HTTPException(status_code=503, detail=(
            "Central services needs the application database, which this deployment does not have."))
    return store


async def _chapter_names() -> dict[str, str]:
    return {c["id"]: c["name"] for c in await _store().list()}


@router.get("/reports")
async def report_list(request: Request) -> dict:
    """Every report for the support team and the committee; a person's own
    reports for anyone else (CS11). The page shows the tab only to the
    support team, the committee and administrators."""
    who = await _identity(request)
    if reports.sees_all(who):
        rows = await _reports().list()
    else:
        rows = await _reports().list(chapter_id=who.get("chapterId") or "",
                                     user_id=who.get("userId") or "") if who.get("chapterId") else []
    names = await _chapter_names()
    return {"reports": [reports.public_report(r, names) for r in rows if reports.can_see(who, r)],
            "seesAll": reports.sees_all(who)}


async def _visible(request: Request, report_id: str) -> dict:
    who = await _identity(request)
    row = await _reports().get(report_id)
    if not row or not reports.can_see(who, row):
        raise HTTPException(status_code=404, detail=reports.NOT_FOUND)
    return row


@router.get("/reports/{report_id}")
async def report_detail(report_id: str, request: Request) -> dict:
    row = await _visible(request, report_id)
    return {"report": reports.public_report(row, await _chapter_names())}


@router.get("/reports/{report_id}/screenshot")
async def report_screenshot(report_id: str, request: Request) -> Response:
    row = await _visible(request, report_id)
    shot = await _reports().screenshot(row["id"]) if row.get("has_screenshot") else None
    if not shot:
        raise HTTPException(status_code=404, detail="This report has no screenshot.")
    # Never cached: the picture is as private as the report (CS11).
    return Response(shot[1], media_type=shot[0], headers={"Cache-Control": "private, no-store"})


# --- the browser's arrival with a ticket (CS7) ---------------------------------------------


def _refusal_page(text: str, status: int) -> HTMLResponse:
    """A refused sign-in, in words, on a page of its own (UI-29)."""
    from html import escape

    from core import branding

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="cbm-org" content="{{{{org}}}}" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Central services · {{{{org}}}}</title>
  <link rel="stylesheet" href="/shared/tokens.css" />
  <link rel="stylesheet" href="/central/styles.css" />
</head>
<body>
  <main class="cbm-container cs">
    <header class="cs__header"><div><h1>Central services</h1></div></header>
    <p class="cs__pagemsg" role="alert">{escape(text)}</p>
  </main>
  <script src="/shared/busy.js"></script>
  <script src="/shared/textsize.js"></script>
</body>
</html>"""
    return HTMLResponse(branding.render_text(page), status_code=status)


@handoff_router.get("/central/handoff")
async def handoff(request: Request, ticket: str = ""):
    _on()
    try:
        session = await access.redeem(_store(), _people(), ticket)
    except service.Refused as exc:
        log.info("central services: a sign-in link was refused (%s)", exc.status)
        return _refusal_page(exc.detail, exc.status)
    request.session[access.SESSION_KEY] = session
    log.info("central services: %s of %s signed in", session["userId"], session["chapterName"])
    return RedirectResponse("/central/", status_code=303)


# --- what chapters call (central/contract.py) ----------------------------------------------


async def _chapter_body(request: Request, limit: int = MAX_BODY_BYTES) -> dict:
    raw = await request.body()
    if len(raw) > limit:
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


@chapter_router.post("/handoff")
async def chapter_handoff(request: Request):
    """A one-time ticket that signs one of the chapter's people in (API 1.1)."""
    _on()
    store = _store()
    try:
        body = await _chapter_body(request)
        chapter = await service.authenticate(store, request.headers.get("authorization", ""),
                                             request.headers)
        return await access.issue_ticket(_people(), chapter, body)
    except service.Refused as exc:
        return _refused(exc)


@chapter_router.post("/reports")
async def chapter_report(request: Request):
    """One report from a chapter's worker (API 1.2, CS20): stored once,
    however many times it is delivered."""
    _on()
    store = _store()
    try:
        body = await _chapter_body(request, reports.MAX_REPORT_BODY_BYTES)
        chapter = await service.authenticate(store, request.headers.get("authorization", ""),
                                             request.headers)
        answer = await reports.receive(_reports(), chapter, body)
    except service.Refused as exc:
        return _refused(exc)
    log.info("central services: report %s from %s (%s)", answer["reference"], chapter["name"],
             answer["stored"])
    return answer
