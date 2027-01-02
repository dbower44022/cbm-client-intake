"""FastAPI routes for the mentor assignment dashboard (``/assignments/api``)."""

from __future__ import annotations
from core.branding import abbr

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field

from core import action_log, assignment_declines, history, photo_metadata
from core.config import get_settings
from core.espo import EspoError, forbidden_hint, is_forbidden, validation_message

from . import auth, service
from .espo_user import client_for

log = logging.getLogger("cbm_intake.assignments")

router = APIRouter(prefix="/assignments/api", tags=["assignments"])


class AssignIn(BaseModel):
    mentorProfileId: str = Field(min_length=1)


class NotesIn(BaseModel):
    # Empty string is a valid value — it clears the notes.
    notes: str = Field(default="", max_length=65535)


class InlineImageIn(BaseModel):
    """An image pasted/picked into a rich-text editor, uploaded as an EspoCRM
    Inline Attachment (base64-JSON — small images only, the service caps the
    size)."""
    filename: str = "pasted-image"
    contentType: str
    dataBase64: str
    field: str = "description"


class EngagementEditIn(BaseModel):
    """An Edit-mode save. ``changes`` carries ONLY the fields the user actually
    touched (the frontend diffs against its render-time snapshot), so an
    unchanged value that has since drifted out of its CRM enum is never
    re-sent — the same rule Mentor Administration saves under. Keys outside
    ``service.ENGAGEMENT_EDIT_FIELDS`` are dropped by the service."""

    changes: dict[str, Any] = Field(default_factory=dict)


def _require_user(request: Request) -> dict:
    """The shared staff session + THIS app's team gate, per request.

    Sign-in happens once at the portal (`/`, ungated); authorization is
    enforced here: the user must be an admin, in an ASSIGN_ALLOWED_TEAMS team,
    or hold an ASSIGN_ALLOWED_ROLES role. 401 = not signed in (the frontend
    sends the user to the portal); 403 = signed in but not entitled to this app.
    """
    user = auth.current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    settings = get_settings()
    if not auth.is_member(
        user, settings.assign_allowed_teams_list, settings.assign_allowed_roles_list
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Your account is not authorized to use Client Administration "
                f"(requires {auth.team_requirement(settings.assign_allowed_teams_list)})."
            ),
        )
    return user


def _crm_failure(request: Request, exc: EspoError, message: str) -> HTTPException:
    """Turn a per-user CRM error into the right HTTP response. An expired token
    clears the (shared staff) session and returns 401 so the UI re-prompts login,
    rather than a confusing 502."""
    if auth.session_expired(exc):
        auth.clear_session(request)
        return HTTPException(
            status_code=401, detail="Your session has expired — please sign in again."
        )
    actor = (auth.current_user(request) or {}).get("userName", "?")
    log.warning("%s (user=%s): %s", message, actor, exc)
    # A CRM validation rejection is the caller's data, not a server fault —
    # answer with a readable 400 naming the field, never a raw 502/504.
    friendly = validation_message(exc)
    if friendly:
        return HTTPException(status_code=400, detail=friendly)
    # A CRM 403 is a permission gap — name the exact missing grant (Doug's
    # ask 2026-07-16) so the CRM admin knows what to add.
    if is_forbidden(exc):
        hint = forbidden_hint(exc)
        return HTTPException(
            status_code=403,
            detail=(
                f"{message}: your CRM role is missing {hint} — "
                f"ask {abbr()} staff to grant it."
                if hint else
                f"{message}: your account doesn't have permission to do this "
                f"in the CRM — ask {abbr()} staff if you need it."
            ),
        )
    return HTTPException(status_code=502, detail=f"{message}: {exc}")


@router.post("/logout")
async def logout(request: Request) -> dict:
    auth.clear_session(request)
    return {"status": "ok"}


@router.get("/session")
async def session(request: Request) -> dict:
    user = _require_user(request)
    from evaluation import intake as eval_intake

    return {"userName": user["userName"], "name": user["name"], "isAdmin": user["isAdmin"],
            # The History tab on the engagement popup (plan § 4.5, step 5b).
            "historyEnabled": history.history_on(),
            # The Business profile tab (Business Evaluation phase 6, BE26).
            "businessProfileEnabled": eval_intake.enabled(get_settings()),
            # The Mentor match tab (Business Evaluation phase 7, BE28).
            "mentorMatchEnabled": bool(get_settings().mentor_match),
            # The engagement list's Status filter (UI-31): every status, and
            # the statuses the list opens on, its starting view.
            "engagementStatuses": list(service.ENGAGEMENT_STATUSES),
            "defaultStatuses": list(service.DEFAULT_FILTER_STATUSES)}


def _key_client(request: Request):
    """The org-wide key's CRM client (or the dry run), or None."""
    factory = getattr(request.app.state, "evaluation_client", None)
    try:
        return factory() if factory is not None else None
    except Exception as exc:  # noqa: BLE001 — the caller degrades without it
        log.warning("org-wide CRM client not available: %s", exc)
        return None


@router.get("/engagements/{engagement_id}/business-profile")
async def engagement_business_profile(engagement_id: str, request: Request) -> dict:
    """The Business profile tab (BE26): the client's business profile answers
    and the evaluation areas they picked, area and status only. The staff
    member's own read of the engagement gates it; never a report (BE17)."""
    from evaluation import intake as eval_intake

    user = _require_user(request)
    settings = get_settings()
    if not eval_intake.enabled(settings):
        raise HTTPException(status_code=404, detail="The Business profile tab is not switched on.")
    client = client_for(settings, user)
    try:
        return await eval_intake.business_profile_view(
            client, _key_client(request), getattr(request.app.state, "survey_store", None),
            engagement_id)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load the business profile")


def _match_claude(request: Request, settings: Any) -> Any:
    """The Claude client for one mentor match run (a test may set
    ``app.state.mentor_match_claude``, a factory)."""
    factory = getattr(request.app.state, "mentor_match_claude", None)
    if factory is not None:
        return factory()
    import anthropic

    return anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key, timeout=180.0,
                                    max_retries=1)


def _require_match(request: Request) -> tuple[dict, Any]:
    from evaluation import match as eval_match

    user = _require_user(request)
    settings = get_settings()
    if not eval_match.switched_on(settings):
        raise HTTPException(status_code=404, detail="The mentor match is not switched on.")
    return user, settings


@router.get("/engagements/{engagement_id}/mentor-match")
async def engagement_mentor_match(engagement_id: str, request: Request) -> dict:
    """The Mentor match tab (BE28): the latest kept run, or none. The staff
    member's own read of the engagement gates it."""
    user, settings = _require_match(request)
    client = client_for(settings, user)
    try:
        eng = await client.get(service.ENGAGEMENT, engagement_id,
                               select="mentorProfileId,mentorProfileName")
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load the mentor match")
    store = getattr(request.app.state, "mentor_match_store", None)
    latest = None
    if store is not None:
        try:
            latest = await store.latest(engagement_id)
        except Exception as exc:  # noqa: BLE001 — the tab still offers a run
            log.warning("mentor match %s: kept run not read: %s", engagement_id, exc)
    return {"latest": latest, "kept": store is not None,
            "assignedTo": eng.get("mentorProfileName") if eng.get("mentorProfileId") else None}


@router.post("/engagements/{engagement_id}/mentor-match")
async def run_mentor_match(engagement_id: str, request: Request) -> dict:
    """Run the AI analysis (BE28). Advice only: nothing is assigned. A
    refused or failed run answers with a message, never a 500. Every run,
    failed or not, is in the action log with its cost."""
    from evaluation import match as eval_match

    user, settings = _require_match(request)
    client = client_for(settings, user)
    cost, outcome, summary, run = 0.0, "Success", "", None
    try:
        try:
            claude = _match_claude(request, settings) if not eval_match.ready_message(settings) else None
            result, call, prompt = await eval_match.run(
                settings, user_client=client, key_client=_key_client(request), claude=claude,
                engagement_id=engagement_id)
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not run the mentor match")
        except eval_match.MatchError as exc:
            if exc.cost is not None:  # the AI service was called: record what it cost
                cost, outcome = exc.cost, "Failed"
                summary = f"Mentor match failed: {exc} (${exc.cost:.2f})"
            raise HTTPException(status_code=400, detail=str(exc))
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001 — the AI service's own errors
            log.warning("mentor match %s failed (user=%s): %s", engagement_id,
                        user.get("userName"), exc)
            outcome = "Failed"
            summary = f"Mentor match failed: {type(exc).__name__}"
            raise HTTPException(status_code=502, detail=(
                "The AI service could not be reached or refused the request. Nothing was "
                "changed; try again in a minute."))
        cost = call.cost
        names = ", ".join(s["name"] for s in result["suggestions"]) or "no mentor"
        summary = f"Mentor match run: suggested {names} (${cost:.2f})."
        store = getattr(request.app.state, "mentor_match_store", None)
        if store is not None:
            try:
                run = await store.add(
                    engagement_id=engagement_id, run_by_id=user.get("userId") or "",
                    run_by_name=user.get("name") or "", model=call.model,
                    prompt_version=prompt.ref, input_tokens=call.input_tokens,
                    output_tokens=call.output_tokens, cost=cost, result=result)
            except Exception as exc:  # noqa: BLE001 — the result still shows
                log.warning("mentor match %s: run not kept: %s", engagement_id, exc)
        if run is None:
            from datetime import datetime, timezone

            run = {"id": None, "engagementId": engagement_id,
                   "runAt": datetime.now(timezone.utc).isoformat(),
                   "runByName": user.get("name") or "", "model": call.model,
                   "promptVersion": prompt.ref, "cost": cost, "result": result,
                   "notKept": True}
        return {"latest": run}
    finally:
        if summary:
            await action_log.log_action(
                app=action_log.APP_CLIENT_ADMIN, category=action_log.CAT_ASSIGNMENT,
                action=action_log.ACT_MENTOR_MATCH_RUN, parent_type=service.ENGAGEMENT,
                parent_id=engagement_id, summary=summary, actor_id=user.get("userId") or "",
                actor_name=user.get("name") or "",
                details={"cost": round(cost, 4),
                         "promptVersion": (run or {}).get("promptVersion"),
                         "suggested": [s["mentorProfileId"] for s in
                                       ((run or {}).get("result") or {}).get("suggestions", [])]},
                outcome=outcome)


async def _move_evaluations(request: Request, engagement_id: str, *, first: bool) -> None:
    """Assign and Reassign move the engagement's Business Evaluation records
    to its people (BE26) and, on a first assignment, tell the mentor of a
    draft already written (BE27). Best-effort; never fails the assignment."""
    try:
        from evaluation import intake as eval_intake

        await eval_intake.after_assign(get_settings(), _key_client(request), engagement_id,
                                       first=first)
    except Exception as exc:  # noqa: BLE001
        log.warning("evaluation records of %s not moved: %s", engagement_id, exc)


@router.get("/engagements/{engagement_id}/history")
async def engagement_history(engagement_id: str, request: Request) -> dict:
    """The engagement's History tab: its action history merged with the
    CRM's own notes. The signed-in person's own read of the engagement gates
    it; the action history is read under the key."""
    user = _require_user(request)
    if not history.history_on():
        raise HTTPException(status_code=404, detail="The History tab is not switched on.")
    client = client_for(get_settings(), user)
    try:
        return await history.record_history(client, service.ENGAGEMENT, engagement_id, viewer=user)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load the history")


# The attributes a mentor assignment moves (ruling Q5.4: old and new values).
_ASSIGN_ATTRS = ["mentorProfileId", "mentorProfileName", "engagementStatus"]


@router.get("/engagements")
async def engagements(
    request: Request,
    status: list[str] | None = Query(default=None),
) -> dict:
    user = _require_user(request)
    client = client_for(get_settings(), user)
    # Keep only known statuses; default to the action-needed set (Submitted +
    # Assignment Declined + Assignment Dormant — the primary triage view).
    statuses = [s for s in (status or []) if s in service.ENGAGEMENT_STATUSES]
    if not statuses:
        statuses = list(service.DEFAULT_FILTER_STATUSES)
    try:
        rows = await service.list_engagements(client, statuses)
        # Whether the Notes column edits in the rich editor (live CRM type of
        # CEngagement.description — feature-detected, see live_wysiwyg_fields).
        notes_rich = "description" in await service.live_wysiwyg_fields(client)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load engagements")
    # Every engagement, whatever its status, for "12 of 184 engagements"
    # (UI-31). Best-effort: the count is left out when it cannot be read.
    all_total = None
    try:
        counted = await client.list(service.ENGAGEMENT, select="id", max_size=1)
        if isinstance(counted, dict) and isinstance(counted.get("total"), int):
            all_total = counted["total"]
    except Exception:  # noqa: BLE001 — a count is decoration, never a failure
        all_total = None
    # Who has declined each engagement, and when (ruling D5): the marks beside
    # a mentor's name wherever mentors are offered for THAT engagement. Read
    # under the org-wide key after the staff member's own read of the rows.
    declines_on = await assignment_declines.mark_rows(
        assignment_declines.key_client(get_settings()), rows)
    return {
        "allTotal": all_total,
        "declinesAvailable": declines_on,
        "engagements": rows,
        "allStatuses": service.ENGAGEMENT_STATUSES,
        "selectedStatuses": statuses,
        "notesRich": notes_rich,
    }


@router.get("/mentors")
async def mentors(request: Request, all_: bool = Query(default=False, alias="all")) -> dict:
    """Eligible mentors (assign dropdown) by default; the full roster with ?all=true."""
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        # {"mentors": [...], "metricsAvailable": bool} — served as-is.
        # The roster (Available Mentors) keeps members (Doug, 12-05-26,
        # option B): browsing from Review Mentors shows them under All types
        # and Member; the page leaves them out when the list is opened from
        # an engagement to choose a mentor, and Assign refuses one anyway.
        return await (
            service.list_all_mentors(client, include_comentors=True) if all_
            else service.list_eligible_mentors(client)
        )
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load mentors")


@router.get("/mentors/{mentor_id}/detail")
async def mentor_detail(mentor_id: str, request: Request) -> dict:
    """The read-only mentor detail popup behind a name click in the Available
    Mentors list: the CRM's own detail-layout panels + a Contact panel + an
    "Other fields" sweep, read as the signed-in user so their field ACL
    applies. View-only by ruling — editing stays in Mentor Administration
    (prds/mentor-detail-popup-plan.md)."""
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        return await service.mentor_detail(client, mentor_id, user.get("userId"))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load the mentor's details")


@router.get("/mentors/{mentor_id}/view")
async def mentor_view(mentor_id: str, request: Request) -> dict:
    """The mentor pop-up's designed View screen (UI-25, UI_PILOT): the same
    screen as Mentor Administration's (``mentoradmin/views.py``), read as the
    signed-in user, view-only by ruling. The client count is the roster's,
    filled in by the page from the row it opened; the completeness check
    stays in Mentor Administration."""
    from mentoradmin import service as mentor_service, views as mentor_views
    user = _require_user(request)
    if not get_settings().ui_pilot:
        raise HTTPException(status_code=404, detail="Not found.")
    client = client_for(get_settings(), user)
    try:
        rec = await mentor_service.get_mentor(client, mentor_id, metrics=None)
        return await mentor_views.load_view(client, mentor_id, rec, base="/assignments/api")
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load the mentor's details")


async def _mentor_file(request: Request, mentor_id: str, field: str, what: str) -> Response:
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        rec = await client.get("CMentorProfile", mentor_id, select=f"{field}Id,{field}Name")
        if not rec.get(f"{field}Id"):
            raise HTTPException(status_code=404, detail=f"No {what} on file.")
        data, content_type = await client.download_attachment(rec[f"{field}Id"])
    except EspoError as exc:
        raise _crm_failure(request, exc, f"Could not load the {what}")
    if field == "profilePhoto":
        picture = photo_metadata.for_serving((data, content_type), rec[f"{field}Id"])
        if picture is None:
            raise HTTPException(status_code=404, detail=f"No {what} on file.")
        data, content_type = picture
    return Response(content=data, media_type=content_type, headers={"Cache-Control": "private, no-store"})


@router.get("/mentors/{mentor_id}/photo")
async def mentor_photo(mentor_id: str, request: Request) -> Response:
    """The mentor's photo for the pop-up, through the application."""
    return await _mentor_file(request, mentor_id, "profilePhoto", "photo")


@router.get("/mentors/{mentor_id}/resume")
async def mentor_resume(mentor_id: str, request: Request) -> Response:
    """The mentor's résumé for the pop-up, through the application."""
    return await _mentor_file(request, mentor_id, "resumeUpload", "résumé")


@router.get("/engagements/{engagement_id}")
async def engagement_detail(engagement_id: str, request: Request) -> dict:
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        detail = await service.get_engagement_detail(client, engagement_id)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load engagement")
    # The engagement's declines, newest first, each reason in full (ruling
    # D5). The staff member's own read above gates them.
    detail["declines"] = await assignment_declines.detail_block(
        assignment_declines.key_client(get_settings()), engagement_id)
    return detail


@router.put("/engagements/{engagement_id}/notes")
async def update_notes(engagement_id: str, body: NotesIn, request: Request) -> dict:
    """Save the grid's internal process notes (``CEngagement.description``)."""
    user = _require_user(request)
    client = client_for(get_settings(), user)
    before = await history.snapshot(client, service.ENGAGEMENT, engagement_id, ["description"])
    try:
        result = await service.update_engagement_notes(client, engagement_id, body.notes)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not save notes")
    log.info("notes saved on CEngagement/%s by %s", engagement_id, user["userName"])
    after = await history.snapshot(client, service.ENGAGEMENT, engagement_id, ["description"])
    moved = history.field_details(before, after, ["description"])
    if moved:
        # Action history only, no stream note: these notes are staff-internal
        # and a mentor reads the engagement's stream.
        await action_log.log_action(
            app=action_log.APP_CLIENT_ADMIN, category=action_log.CAT_RECORD_EDIT,
            action=action_log.ACT_NOTES_EDITED,
            parent_type=service.ENGAGEMENT, parent_id=engagement_id,
            summary="Internal notes edited.",
            actor_id=user["userId"], actor_name=user["name"],
            details={"fields": moved},
        )
    return result


@router.post("/inlineimages")
async def upload_inline_image(body: InlineImageIn, request: Request) -> dict:
    """Store an image pasted or picked into a rich-text editor here as an
    EspoCRM Inline Attachment on ``CEngagement``; the editor swaps the base64
    for a reference to it. Runs as the user (their CRM edit ACL is the gate)."""
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        result = await service.upload_inline_image(
            client,
            filename=body.filename,
            content_type=body.contentType,
            data_base64=body.dataBase64,
            field=body.field,
        )
    except service.AssignError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not store the image")
    log.info(
        "inline image uploaded by %s (%s, CEngagement.%s, Attachment/%s)",
        user["userName"], body.contentType, body.field, result["id"],
    )
    return result


@router.get("/attachments/{attachment_id}")
async def inline_attachment(attachment_id: str, request: Request) -> Response:
    """Stream an inline-image attachment for display — read AS THE USER, so
    EspoCRM's ACL on the related engagement gates who sees it. Attachment
    content is immutable by id, so the browser may cache it forever."""
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        content, content_type = await service.fetch_inline_image(client, attachment_id)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load the image")
    return Response(
        content=content,
        media_type=content_type,
        headers={"Cache-Control": "private, max-age=31536000, immutable"},
    )


@router.get("/engagements/{engagement_id}/edit")
async def engagement_edit_form(engagement_id: str, request: Request) -> dict:
    """The Edit-mode form spec + current values + live option sets."""
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        return await service.get_engagement_edit_form(client, engagement_id)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not open the engagement for editing")


@router.put("/engagements/{engagement_id}")
async def update_engagement(
    engagement_id: str, body: EngagementEditIn, request: Request
) -> dict:
    """Save the Edit-mode changes and return the refreshed detail payload."""
    user = _require_user(request)
    client = client_for(get_settings(), user)
    attrs = service.edit_attributes(body.changes)
    before = await history.snapshot(client, service.ENGAGEMENT, engagement_id,
                                    history.link_attrs(attrs))
    try:
        result = await service.update_engagement(client, engagement_id, body.changes)
    except service.AssignError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not save the engagement")
    log.info(
        "edited CEngagement/%s (%s) by %s",
        engagement_id, ", ".join(result["changedFields"]), user["userName"],
    )
    # A staff edit to a CRM record is indistinguishable from a hand edit in
    # EspoCRM's own history, so the action log is what says the app did it.
    # The note names the fields; CActionLog also carries the values (Q5.4).
    after = await history.snapshot(client, service.ENGAGEMENT, engagement_id,
                                   history.link_attrs(attrs))
    await action_log.record_action(
        client, app=action_log.APP_CLIENT_ADMIN, category=action_log.CAT_RECORD_EDIT,
        action=action_log.ACT_RECORD_EDITED,
        parent_type=service.ENGAGEMENT, parent_id=engagement_id,
        summary="Engagement edited: " + ", ".join(result["changedFields"]) + ".",
        actor_id=user["userId"], actor_name=user["name"],
        details={**result, "fields": history.field_details(before, after, attrs)},
        outcome="Partial" if result["droppedValues"] else "Success",
    )
    try:
        result["detail"] = await service.get_engagement_detail(client, engagement_id)
    except EspoError as exc:
        # The save succeeded — a failed read-back is not a failed edit. The
        # frontend falls back to reloading the grid.
        log.warning("re-read after edit failed for CEngagement/%s: %s", engagement_id, exc)
    return result


@router.post("/engagements/{engagement_id}/assign")
async def assign(engagement_id: str, body: AssignIn, request: Request) -> dict:
    user = _require_user(request)
    client = client_for(get_settings(), user)
    before = await history.snapshot(client, service.ENGAGEMENT, engagement_id, _ASSIGN_ATTRS)
    try:
        result = await service.assign_engagement(client, engagement_id, body.mentorProfileId)
    except service.AssignError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Assignment failed")
    log.info(
        "assigned CEngagement/%s to CMentorProfile/%s by %s",
        engagement_id, body.mentorProfileId, user["userName"],
    )
    # Reporting log (the service already posted the on-record stream note).
    repaired = bool(result.get("repaired"))
    errs = result.get("reassignmentErrors") or []
    _summary = (
        f"Assignment repaired: {result.get('mentorName')} (re-ran re-homing)."
        if repaired else
        f"Mentor assigned: {result.get('mentorName')}. "
        f"Status → {result.get('engagementStatus')}. "
        f"Re-homed {result.get('contactsUpdated')}/{result.get('contactsTotal')} "
        f"contact(s)"
        + (", client profile" if result.get("clientProfileUpdated") else "")
        + (", company" if result.get("accountUpdated") else "")
        + (f"; {len(errs)} could not be re-homed" if errs else "") + "."
    )
    await action_log.log_action(
        app=action_log.APP_CLIENT_ADMIN, category=action_log.CAT_ASSIGNMENT,
        action=action_log.ACT_ASSIGNMENT_REPAIRED if repaired else action_log.ACT_MENTOR_ASSIGNED,
        parent_type=service.ENGAGEMENT, parent_id=engagement_id,
        summary=_summary, actor_id=user["userId"], actor_name=user["name"],
        details={**result, "fields": history.field_details(
            before, await history.snapshot(client, service.ENGAGEMENT, engagement_id, _ASSIGN_ATTRS),
            ["mentorProfileId", "engagementStatus"])},
        outcome="Partial" if errs else "Success",
    )
    # DOC-09: the assigned mentor gains the engagement folder's Drive Commenter
    # grant in the same action that grants the entitlement (no-op until the
    # record has a folder). Best-effort — never fails the assignment; the
    # nightly reconciliation is the backstop.
    from docs import grants as doc_grants

    await doc_grants.sync_record_grants_safe(
        get_settings(), service.ENGAGEMENT, engagement_id
    )
    await _move_evaluations(request, engagement_id, first=not repaired)
    return result


@router.post("/engagements/{engagement_id}/reassign")
async def reassign(engagement_id: str, body: AssignIn, request: Request) -> dict:
    """Replace the engagement's primary mentor (Reassign Mentor). The stream
    note names the acting user — 'Mentor X was replaced with Mentor Y … by
    user NAME'."""
    user = _require_user(request)
    client = client_for(get_settings(), user)
    before = await history.snapshot(client, service.ENGAGEMENT, engagement_id, _ASSIGN_ATTRS)
    try:
        result = await service.reassign_engagement(
            client, engagement_id, body.mentorProfileId, actor=user.get("name")
        )
    except service.AssignError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Reassignment failed")
    log.info(
        "reassigned CEngagement/%s to CMentorProfile/%s by %s",
        engagement_id, body.mentorProfileId, user["userName"],
    )
    # Reporting log (the service already posted the on-record stream note).
    _errs = result.get("reassignmentErrors") or []
    await action_log.log_action(
        app=action_log.APP_CLIENT_ADMIN, category=action_log.CAT_ASSIGNMENT,
        action=action_log.ACT_MENTOR_REASSIGNED,
        parent_type=service.ENGAGEMENT, parent_id=engagement_id,
        summary=(
            f"Mentor reassigned to {result.get('mentorName')}"
            + (f"; {len(_errs)} record(s) could not be re-homed" if _errs else "") + "."
        ),
        actor_id=user["userId"], actor_name=user["name"],
        details={**result, "fields": history.field_details(
            before, await history.snapshot(client, service.ENGAGEMENT, engagement_id, _ASSIGN_ATTRS),
            ["mentorProfileId", "engagementStatus"])},
        outcome="Partial" if _errs else "Success",
    )
    # DOC-09: re-derive the engagement folder's Drive grants (new mentor gains,
    # the replaced mentor loses). Best-effort, like the assign path.
    from docs import grants as doc_grants

    await doc_grants.sync_record_grants_safe(
        get_settings(), service.ENGAGEMENT, engagement_id
    )
    await _move_evaluations(request, engagement_id, first=False)
    return result


# Quick-send email (the email-address links product-wide): GET /mailbox +
# POST /sendmail, behind this app's own gate. See comms/quicksend.py.
from comms.quicksend import (  # noqa: E402  (needs router + helpers above)
    register_quicksend,
    shared_staff_mailbox,
)

# Sends as the shared info@ identity when OPS_MAILBOX is set (info@ rollout
# Phase 2, Doug's ruling 2026-07-21); per-user cbmEmail fallback otherwise.
register_quicksend(
    router, _require_user, client_for, _crm_failure,
    shared_mailbox=shared_staff_mailbox, manage_templates=True,
)
