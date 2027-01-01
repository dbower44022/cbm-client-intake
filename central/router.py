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
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from assignments.auth import clear_session, current_user
from core.config import get_settings

from . import access, bootstrap, contract, reports, service, triage
from .repairs import router as repairs_router
from .repairs import service as repairs_service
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


def _roles_in_force() -> tuple[str, ...]:
    """The roles offered and in force now: the course roles only while
    ``CENTRAL_COURSES`` is on (prds/145-course-editor-plan.md D2), Marketing only
    while ``CENTRAL_TEMPLATES`` is (#179), Developer only while
    ``DEFECT_VERIFICATION`` is (#170), read per request."""
    settings = get_settings()
    return access.offered(settings.central_courses, settings.central_templates, settings.defect_verification)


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
                                     _store(), _people(), roles_in_force=_roles_in_force())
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
    # The central system's own history first (phase 6, #116 item 4): it needs
    # no CRM, and is what the History tab shows. Best-effort, like the CRM's.
    try:
        await _people().add_history({
            "actor_chapter_id": user.get("chapterId") or "", "actor_user_id": user.get("userId") or "",
            "actor_name": _actor(user)[:255], "category": category, "action": action,
            "summary": summary, "details": details})
    except Exception as exc:  # noqa: BLE001 — history never fails the action
        log.warning("central history write failed (%s): %s", action, exc)
    if get_settings().central_only_active:
        return  # no CRM to write the action log through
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
            # Phase 6 (stop 6a, ruling 1): the member's page offers to claim
            # the administrator role with a code from the deployment's console.
            "claimOffered": who["via"] == "chapter" and await bootstrap.claim_offered(_people()),
            "codeHours": service.CODE_HOURS, "apiVersion": contract.API_VERSION,
            # The Courses tab (prds/145-course-editor-plan.md, task 5): shown
            # while CENTRAL_COURSES is on, read per request.
            "coursesOn": bool(get_settings().central_courses),
            # The Resources tab (prds/158-resources-design-plan.md, task 6).
            "resourcesOn": bool(get_settings().central_resources),
            # The Email templates tab (prds/179-review-email-templates-plan.md, task 4).
            "templatesOn": bool(get_settings().central_templates),
            # The verification and repair of defects (#170).
            "repairsOn": repairs_router.switched_on()}


@router.post("/claim")
async def claim_administrator(request: Request) -> dict:
    """Claim the administrator role with a one-time code from the console
    (``central/bootstrap.py``)."""
    who = await _identity(request)
    body = await _body(request)
    try:
        person, fields = await bootstrap.claim(_people(), who, str(body.get("code") or ""))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    chapter = {"id": who["chapterId"], "name": who["chapterName"]}
    await _log(who, "Claim administrator role", chapter,
               f"{_actor(who)} claimed the administrator role with a code from the console",
               fields, category=bootstrap.CATEGORY,
               extra={"person": person.get("name") or person.get("user_name") or ""})
    return {"roles": person["roles"], "roleWords": access.role_words(person["roles"])}


@router.get("/history")
async def history(request: Request) -> dict:
    """The central system's own history (phase 6, #116 item 4), newest first:
    every administrator action, the console's included. Administrators only."""
    await _require_admin(request)
    rows = await _people().list_history()
    return {"history": [{
        "at": r["at"].isoformat() if hasattr(r["at"], "isoformat") else r["at"],
        "who": r.get("actor_name") or "", "category": r.get("category") or "",
        "action": r.get("action") or "", "summary": r.get("summary") or "",
        "fields": (r.get("details") or {}).get("fields") or {},
    } for r in rows]}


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
    roles = _roles_in_force()
    return [access.public_person(p, names, roles) for p in await _people().list()]


@router.get("/people")
async def people(request: Request) -> dict:
    await _require_admin(request)
    return {"people": await _people_payload(), "roles": [
        {"key": r, "label": access.ROLE_WORDS[r]} for r in _roles_in_force()]}


async def _role(request: Request, chapter_id: str, user_id: str, grant: bool) -> dict:
    user = await _require_admin(request)
    body = await _body(request)
    role = str(body.get("role") or "")
    try:
        person, changes = await access.change_role(_people(), chapter_id, user_id, role, grant,
                                                    _actor(user), roles_in_force=_roles_in_force())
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
    released = 0
    if not grant and not set(person["roles"]) & {"support", "committee"}:
        # CS17: a person who leaves both roles leaves their open reports with
        # no owner, back in the support team's queue.
        released = await triage.hand_over(_reports(), chapter_id, user_id, None, user,
                                          f"{who} no longer holds a support or committee role")
    return {"person": access.public_person(person, {chapter_id: chapter.get("name") or ""},
                                           _roles_in_force()),
            "reportsReleased": released}


@router.post("/people/{chapter_id}/{user_id}/handover")
async def hand_over(chapter_id: str, user_id: str, request: Request) -> dict:
    """An administrator moves every open report one person owns to another
    (plan, detail 5). The answer is a count: an administrator holds no right
    to reports' contents by that role alone (CS11)."""
    user = await _require_admin(request)
    body = await _body(request)
    people = _people()
    person = await people.get(chapter_id, user_id)
    if not person:
        raise HTTPException(status_code=404, detail="This person is not on the people list.")
    to_chapter, _, to_user = str(body.get("to") or "").partition("/")
    target = await people.get(to_chapter, to_user) if to_user else None
    if not target:
        raise HTTPException(status_code=400, detail="Choose the person who takes the reports over.")
    if (to_chapter, to_user) == (chapter_id, user_id):
        raise HTTPException(status_code=400, detail="Choose someone else: these are already their reports.")
    if not set(target["roles"]) & {"support", "committee"}:
        raise HTTPException(status_code=400, detail=(
            f"{target.get('name') or 'That person'} is not on the support team or the committee, "
            "so they cannot own reports. Grant them a role first."))
    name = person.get("name") or person.get("user_name") or user_id
    to_name = target.get("name") or target.get("user_name") or to_user
    moved = await triage.hand_over(_reports(), chapter_id, user_id, target, user,
                                   f"Handed over from {name} to {to_name}")
    chapter = await _store().get(chapter_id) or {"id": chapter_id, "name": ""}
    await _log(user, "Hand over reports", chapter, f"Handed {moved} open reports from {name} to {to_name}",
               {"owner": {"from": name, "to": to_name}}, category="People",
               extra={"userId": user_id, "person": name, "count": moved})
    return {"moved": moved}


@router.post("/people/{chapter_id}/{user_id}/grant")
async def grant_role(chapter_id: str, user_id: str, request: Request) -> dict:
    return await _role(request, chapter_id, user_id, True)


@router.post("/people/{chapter_id}/{user_id}/remove")
async def remove_role(chapter_id: str, user_id: str, request: Request) -> dict:
    return await _role(request, chapter_id, user_id, False)


# --- the Reports tab (phase 3, CS11) and triage (phase 4, CS13 to CS19) -----------------------


def _reports():
    store = report_store(get_settings())
    if store is None:
        raise HTTPException(status_code=503, detail=(
            "Central services needs the application database, which this deployment does not have."))
    return store


async def _chapter_rows() -> dict[str, dict]:
    return {c["id"]: c for c in await _store().list()}


async def _chapter_names() -> dict[str, str]:
    return {k: c["name"] for k, c in (await _chapter_rows()).items()}


def _today():
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).date()


def _staff_report(row: dict, chapters: dict[str, dict], who: dict | None = None,
                  counts: dict | None = None) -> dict:
    """A report in full, for a person ``reports.can_see`` allows: with its
    triage fields for the support team and the committee; for its reporter,
    what ``triage.reporter_view`` shows them, never the owner (detail 5)."""
    out = reports.public_report(row, {k: c["name"] for k, c in chapters.items()})
    if who is None or reports.sees_all(who):
        out.update(triage.triage_view(row, _today(), chapters, counts))
    else:
        mine = triage.reporter_view(row, chapters.get(row["chapter_id"]), [])
        out.update({k: mine[k] for k in ("summary", "targetDate", "outOfTurn", "targetWords",
                                         "shippedVersion", "live", "liveWords", "waitingOnYou")})
    return out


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
    chapters = await _chapter_rows()
    me = triage.person_key(who.get("chapterId") or "", who.get("userId") or "")
    counts = await _reports().follow_counts() if reports.sees_all(who) else {}
    alerts: list = []
    if reports.sees_all(who):
        # The owner's alerts (CS17): comments and missed targets on the open
        # reports this person owns.
        owned = [r for r in rows if (r.get("owner_chapter_id"), r.get("owner_user_id"))
                 == (who.get("chapterId"), who.get("userId"))]
        events_by = {r["id"]: await _reports().events(r["id"]) for r in owned}
        alerts = triage.owner_alerts(owned, events_by, who, _today())
    shown = [_staff_report(r, chapters, who, counts) for r in rows if reports.can_see(who, r)]
    if reports.sees_all(who) and repairs_router.switched_on():
        # Where each report's verification and repair stands (#170): for the
        # support team and the committee, never for a reporter.
        states = await repairs_service.badges(repairs_router.store(), rows)
        for r in shown:
            r["repairWork"] = states[r["id"]]
    return {"reports": shown,
            "seesAll": reports.sees_all(who), "me": me, "alerts": alerts}


async def _visible(request: Request, report_id: str) -> tuple[dict, dict]:
    who = await _identity(request)
    row = await _reports().get(report_id)
    if not row or not reports.can_see(who, row):
        raise HTTPException(status_code=404, detail=reports.NOT_FOUND)
    return who, row


def _event_view(e: dict) -> dict:
    return {"id": e["id"], "at": e["at"], "kind": e["kind"], "side": e["side"],
            "actor": e.get("actor_name") or "", "text": e.get("text") or "",
            "details": e.get("details") or {}}


@router.get("/reports/{report_id}")
async def report_detail(report_id: str, request: Request) -> dict:
    who, row = await _visible(request, report_id)
    chapters = await _chapter_rows()
    counts = await _reports().follow_counts() if reports.sees_all(who) else {}
    out = {"report": _staff_report(row, chapters, who, counts)}
    if reports.sees_all(who):
        # The page's working parts, for the support team and the committee.
        events = await _reports().events(row["id"])
        people = [p for p in await _people().list()
                  if set(p["roles"]) & {"support", "committee", "administrator"}]
        names = {k: c["name"] for k, c in chapters.items()}
        others = [r for r in await _reports().list() if r["id"] != row["id"]]
        from core.version import __version__

        out.update({
            "events": [_event_view(e) for e in events],
            "moves": triage.moves_for(row, who),
            "myRoles": sorted(triage.roles_of(who)),
            "people": [{"key": triage.person_key(p["chapter_id"], p["user_id"]),
                        "name": p.get("name") or p.get("user_name") or "",
                        "chapterName": names.get(p["chapter_id"], ""),
                        "roleWords": access.role_words(p["roles"])} for p in people],
            "sundays": [d.isoformat() for d in triage.next_sundays(_today())],
            "versions": triage.offered_versions(list(chapters.values()), __version__),
            "priorities": [{"key": k, "label": triage.PRIORITY_WORDS[k]} for k in triage.PRIORITIES],
            "originals": [{"id": r["id"], "reference": r["reference"], "title": r["title"],
                           "kindWords": reports.KIND_WORDS.get(r["kind"], r["kind"]),
                           "statusWords": triage.status_words(r.get("status") or "new")}
                          for r in others if (r.get("status") or "new") != "duplicate"],
        })
        if row.get("duplicate_of"):
            first = await _reports().get(row["duplicate_of"])
            if first:
                out["report"]["duplicateOfReference"] = first["reference"]
                out["report"]["duplicateOfTitle"] = first["title"]
        out["report"]["duplicates"] = [{"id": r["id"], "reference": r["reference"], "title": r["title"]}
                                       for r in others if r.get("duplicate_of") == row["id"]]
    return out


@router.get("/reports/{report_id}/screenshot")
async def report_screenshot(report_id: str, request: Request) -> Response:
    _, row = await _visible(request, report_id)
    shot = await _reports().screenshot(row["id"]) if row.get("has_screenshot") else None
    if not shot:
        raise HTTPException(status_code=404, detail="This report has no screenshot.")
    # Never cached: the picture is as private as the report (CS11).
    return Response(shot[1], media_type=shot[0], headers={"Cache-Control": "private, no-store"})


async def _staff_visible(request: Request, report_id: str) -> tuple[dict, dict]:
    """The report, for a change: only the support team and the committee
    change reports (CS14). A reporter is refused in words; anyone else gets
    the same 404 as a missing report."""
    who, row = await _visible(request, report_id)
    if not reports.sees_all(who):
        raise HTTPException(status_code=403, detail=(
            "Only the support team and the committee change reports. You can add to your own "
            "report from My reports in your chapter's application."))
    return who, row


async def _answer(report_id: str, who: dict) -> dict:
    row = await _reports().get(report_id)
    return {"report": _staff_report(row, await _chapter_rows(), counts=await _reports().follow_counts()),
            "moves": triage.moves_for(row, who)}


@router.post("/reports/{report_id}/status")
async def report_status(report_id: str, request: Request) -> dict:
    who, row = await _staff_visible(request, report_id)
    body = await _body(request)
    try:
        await triage.change_status(_reports(), row, who, body, people=_people())
    except service.Refused as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail)
    return await _answer(report_id, who)


@router.post("/reports/{report_id}/{what}")
async def report_field(report_id: str, what: str, request: Request) -> dict:
    """Summary, priority, owner, target, kind, a message to the reporter or
    an internal note."""
    who, row = await _staff_visible(request, report_id)
    body = await _body(request)
    try:
        if what in ("message", "note"):
            await triage.write(_reports(), row, who, what, body.get("text"))
        elif what in ("summary", "priority", "owner", "target", "kind"):
            await triage.set_field(_reports(), row, who, what, body, people=_people())
        else:
            raise HTTPException(status_code=404, detail="Unknown change.")
    except service.Refused as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail)
    return await _answer(report_id, who)


@router.get("/review")
async def review(request: Request) -> dict:
    """The committee's review view (phase 4): for the support team and the
    committee, who see every report in full (CS11)."""
    who = await _identity(request)
    if not reports.sees_all(who):
        raise HTTPException(status_code=403, detail=(
            "The review is for the support team and the committee. Ask a central services "
            "administrator if you need one of those roles."))
    chapters = await _chapter_rows()
    rows = [r for r in await _reports().list() if reports.can_see(who, r)]
    buckets = triage.review(rows, _today())
    counts = await _reports().follow_counts()
    return {k: [_staff_report(r, chapters, counts=counts) for r in v] for k, v in buckets.items()}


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
async def handoff(request: Request, ticket: str = "", draft: str = ""):
    """``draft`` is a shared email template's draft to open first (#179): a
    chapter's Reminder adds it to the address. Only an id is ever followed."""
    _on()
    try:
        session = await access.redeem(_store(), _people(), ticket)
    except service.Refused as exc:
        log.info("central services: a sign-in link was refused (%s)", exc.status)
        return _refusal_page(exc.detail, exc.status)
    request.session[access.SESSION_KEY] = session
    log.info("central services: %s of %s signed in", session["userId"], session["chapterName"])
    if draft and get_settings().central_templates:
        try:
            return RedirectResponse(f"/central/?view=templates&draft={uuid.UUID(draft)}", status_code=303)
        except ValueError:
            log.info("central services: a sign-in link named no draft that could be one")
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
    if repairs_router.switched_on():
        # A new problem waits to be verified (#170, DR5). The chapter's answer is
        # the same with or without it, and a failure here never loses a report.
        try:
            row = next(r for r in await _reports().list(chapter_id=chapter["id"],
                                                        user_id=reports._line((body.get("reporter") or {}).get("userId"), 64))
                       if r["reference"] == answer["reference"])
            await repairs_service.arrived(repairs_router.store(), _people(), row)
        except Exception as exc:  # noqa: BLE001
            log.warning("central services: report %s was not queued to be verified (%s)", answer["reference"],
                        type(exc).__name__)
    return answer


async def _chapter_person(request: Request) -> tuple[dict, dict, dict]:
    """An authenticated chapter, its request body, and the person it names
    (API 1.3). The central system takes the chapter's word for who is asking
    (CS5); what that person sees is still ``reports.can_see``."""
    store = _store()
    body = await _chapter_body(request)
    chapter = await service.authenticate(store, request.headers.get("authorization", ""),
                                         request.headers)
    user_id = str(body.get("userId") or "").strip()[:64]
    if not user_id:
        raise service.Refused(400, "The request names no person: it carries no user id.")
    return chapter, body, {"chapterId": chapter["id"], "userId": user_id, "roles": [],
                           "name": "", "chapterName": chapter["name"]}


def _versioned(**fields) -> dict:
    return {"apiVersion": contract.API_VERSION, "majors": list(contract.MAJORS), **fields}


@chapter_router.post("/reports/mine")
async def chapter_my_reports(request: Request):
    """The person's own reports in full, with the conversation (CS18, CS19)."""
    _on()
    try:
        chapter, _, who = await _chapter_person(request)
        rows = await _reports().list(chapter_id=chapter["id"], user_id=who["userId"])
        out = []
        for r in rows:
            if reports.can_see(who, r):
                out.append(await _reporter_view(r, chapter))
        return _versioned(reports=out)
    except service.Refused as exc:
        return _refused(exc)


@chapter_router.post("/reports/summaries")
async def chapter_summaries(request: Request):
    """Every triaged report across the network, as its summary only (CS19)."""
    _on()
    try:
        chapter, _, who = await _chapter_person(request)
        rows = [r for r in await _reports().list() if triage.summarised(r)]
        mine = {f["report_id"]: f for f in await _reports().followed_by(chapter["id"], who["userId"])}
        out = []
        for r in rows:
            view = triage.summary_view(r, chapter)
            # Since 1.4: the person's own following, never a count (stop 5a).
            own = r.get("chapter_id") == chapter["id"] and r.get("reporter_user_id") == who["userId"]
            view.update(triage.follow_fields(mine.get(r["id"])))
            view["yours"] = own
            out.append(view)
        return _versioned(reports=out)
    except service.Refused as exc:
        return _refused(exc)


async def _own(report_id: str, who: dict) -> dict:
    row = await _reports().get(report_id)
    if not row or not reports.can_see(who, row):
        raise service.Refused(404, reports.NOT_FOUND)
    return row


@chapter_router.post("/reports/{report_id}/reply")
async def chapter_reply(report_id: str, request: Request):
    """The reporter answers; a report waiting on them returns to its
    earlier status (CS13)."""
    _on()
    try:
        chapter, body, who = await _chapter_person(request)
        who["name"] = str(body.get("name") or "")[:255]
        row = await _own(report_id, who)
        await triage.reporter_reply(_reports(), row, who, body.get("text"))
        row = await _reports().get(report_id)
        return _versioned(report=await _reporter_view(row, chapter))
    except service.Refused as exc:
        return _refused(exc)


@chapter_router.post("/reports/{report_id}/seen")
async def chapter_seen(report_id: str, request: Request):
    """The reporter opened the report: a question's 30-day clock starts the
    first time they see it (CS13)."""
    _on()
    try:
        chapter, _, who = await _chapter_person(request)
        row = await _own(report_id, who)
        await triage.reporter_saw(_reports(), row)
        row = await _reports().get(report_id)
        return _versioned(report=await _reporter_view(row, chapter))
    except service.Refused as exc:
        return _refused(exc)


async def _original(row: dict) -> dict | None:
    return await _reports().get(row["duplicate_of"]) if row.get("duplicate_of") else None


async def _reporter_view(row: dict, chapter: dict) -> dict:
    return triage.reporter_view(row, chapter, await _reports().events(row["id"]), await _original(row))


async def _followed_view(row: dict, chapter: dict, follower: dict | None) -> dict:
    """A report the person follows: its summary only (CS19), their own
    following, and its last change worth a Reminder (stop 5a, decision 2)."""
    view = triage.summary_view(row, chapter)
    view.update(triage.follow_fields(follower))
    view["milestone"] = triage.milestone(row, chapter, await _reports().events(row["id"]),
                                         await _original(row))
    return view


@chapter_router.post("/reports/{report_id}/follow")
async def chapter_follow(report_id: str, request: Request):
    """Follow a triaged report, support it, or stop (API 1.4, CS19). Only a
    report the summary rule shows may be started; another's New report
    answers 404 in the same words as none."""
    _on()
    try:
        chapter, body, who = await _chapter_person(request)
        row = await _reports().get(report_id)
        if not row:
            raise service.Refused(404, reports.NOT_FOUND)
        supporting = bool(body.get("supporting"))
        following = bool(body.get("following", True)) or supporting
        await triage.follow(_reports(), row, who, following=following, supporting=supporting)
        follower = await _reports().follower(report_id, chapter["id"], who["userId"])
        return _versioned(report=await _followed_view(row, chapter, follower))
    except service.Refused as exc:
        return _refused(exc)


@chapter_router.post("/reports/following")
async def chapter_following(request: Request):
    """The reports a person follows, each as its summary with its last
    change worth a Reminder (API 1.4)."""
    _on()
    try:
        chapter, _, who = await _chapter_person(request)
        out = []
        for f in await _reports().followed_by(chapter["id"], who["userId"]):
            row = await _reports().get(f["report_id"])
            if row and (row.get("summary") or "").strip():
                out.append(await _followed_view(row, chapter, f))
        return _versioned(reports=out)
    except service.Refused as exc:
        return _refused(exc)


# --- courses (prds/145-course-editor-plan.md, task 3): the chapter API at 1.5 ---------------
# Mounted here so every route chapters call stays on ``chapter_router``, which
# the contract test reads. The routes live in ``central/courses/router.py``.

from .courses.router import chapter_router as _courses_chapter_router  # noqa: E402

chapter_router.include_router(_courses_chapter_router)

# The Courses tab's API (prds/145-course-editor-plan.md, task 5): the course
# editor and the approval screen, under /central/api/courses.
from .courses.editor_router import router as _courses_editor_router  # noqa: E402

router.include_router(_courses_editor_router)

# Resources (prds/158-resources-design-plan.md, task 3): the chapter API at 1.7.
from .resources.router import chapter_router as _resources_chapter_router  # noqa: E402

chapter_router.include_router(_resources_chapter_router)

# The Resources tab's API (task 6): the central Committee's review and the
# administrator's part, under /central/api/resources.
from .resources.editor_router import router as _resources_editor_router  # noqa: E402

router.include_router(_resources_editor_router)

# The shared email templates (prds/179-review-email-templates-plan.md, task 4):
# the chapter API at 1.8, and the Email templates tab's API under
# /central/api/email-templates.
from .templates.router import chapter_router as _templates_chapter_router  # noqa: E402

chapter_router.include_router(_templates_chapter_router)
from .templates.editor_router import router as _templates_editor_router  # noqa: E402

router.include_router(_templates_editor_router)

# The verification and repair of defects (prds/170-defect-resolution-plan.md),
# under /central/api/repairs: no part of the chapter API.
router.include_router(repairs_router.router)


# --- release notes (prds/132-release-notes-plan.md, task 1, RN4) ----------------------------
# Behind CENTRAL_RELEASE_NOTES, read per request. The chapter endpoint is on
# ``chapter_router`` (API 1.6) and needs a chapter token; the publishing
# endpoints are under /central/api/release-notes and need the publishing key,
# never a person's session.

from . import release_notes  # noqa: E402
from .store import release_note_store  # noqa: E402

NOTES_OFF = "Release notes are not switched on at the central system."


def _notes_on() -> None:
    _on()
    if not get_settings().central_release_notes:
        raise HTTPException(status_code=404, detail=NOTES_OFF)


def _notes():
    store = release_note_store(get_settings())
    if store is None:
        raise HTTPException(status_code=503, detail=(
            "Central services needs the application database, which this deployment does not have."))
    return store


@chapter_router.post("/release-notes")
async def chapter_release_notes(request: Request):
    """Every published release note with its Markdown (API 1.6). The chapter's
    server decides which of them a member may read."""
    _notes_on()
    try:
        await _chapter_body(request)
        await service.authenticate(_store(), request.headers.get("authorization", ""), request.headers)
        return _versioned(notes=await release_notes.listing(_notes()))
    except service.Refused as exc:
        return _refused(exc)


@router.get("/release-notes")
async def published_release_notes(request: Request):
    """Every published note, for the publishing script's comparison. Needs the
    publishing key."""
    _notes_on()
    notes = _notes()
    try:
        await release_notes.check_key(notes, request.headers.get("authorization", ""))
        return _versioned(notes=await release_notes.listing(notes))
    except service.Refused as exc:
        return _refused(exc)


@router.post("/release-notes")
async def publish_release_note(request: Request):
    """Publish one note, or replace the published note of the same week and
    kind. Needs the publishing key."""
    _notes_on()
    notes = _notes()
    try:
        await release_notes.check_key(notes, request.headers.get("authorization", ""))
        body = await _chapter_body(request, release_notes.MAX_BODY_BYTES)
        answer = await release_notes.publish(notes, _people(), body)
    except service.Refused as exc:
        return _refused(exc)
    log.info("central services: release note %s %s (%s)", answer["note"]["weekStart"],
             answer["note"]["kind"], answer["result"])
    return _versioned(**answer)
