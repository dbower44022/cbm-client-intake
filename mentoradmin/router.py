"""FastAPI routes for the Mentor Admin app (``/mentoradmin/api``).

Uses the shared staff session (sign in once at the portal ``/``), gated per
request to the **Mentor Administration Team** (admins always pass). All
reads/writes run as the logged-in user (their token) — EspoCRM enforces their
edit permissions on CMentorProfile.
"""

from __future__ import annotations
from core.branding import abbr, render_text

import asyncio
import json
import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel

from assignments import service as assign_service
from assignments.auth import (
    team_requirement,
    clear_session,
    current_user,
    is_member,
    session_expired,
)
from assignments.espo_user import client_for
from core import action_log, contact_detail_lists as detail_lists, history, photo_metadata, terms
from core.admin_client import admin_client_factory
from core.app_config import make_app_config_store
from core.config import Settings, get_settings
from core.espo import EspoClient, EspoError, forbidden_hint, is_forbidden, validation_message
from core.gdrive import DriveError
from core.google_directory import ResolvedGoogle, resolve_google_directory
from docs import service as docs_service

from . import password_mail, registration_store, service

router = APIRouter(prefix="/mentoradmin/api", tags=["mentoradmin"])
log = logging.getLogger("cbm_intake.mentoradmin")

class UpdateIn(BaseModel):
    changes: dict
    # When False (the browser default), the save only writes fields — the
    # provisioning of a mentor's login is driven separately by the live status
    # window via the streaming /provision endpoint. True keeps the inline
    # (non-streaming) provisioning for API clients / the JS-off fallback.
    provision: bool = True


def _registration(settings: Settings) -> dict[str, Any]:
    """The arguments that turn member registration's rules on in the service
    (#130, ``MEMBER_REGISTRATION``, read per request). Empty while it is off,
    so every call is then exactly today's."""
    store = registration_store.for_request(settings)
    return {} if store is None else {"registration": store}


class TeamsIn(BaseModel):
    teamIds: list[str] = []


class GoogleSetupIn(BaseModel):
    # Blank service_account_json on an update keeps the stored key (lets an admin
    # toggle flags / change the delegated admin without re-pasting the secret).
    service_account_json: str = ""
    delegated_admin: str = ""
    directory_check: bool = True
    create_mailbox: bool = False
    # The "All Members" Google Group a new mentor mailbox joins. Blank = skip the
    # group step (the address is its own switch — there is no flag).
    members_group: str = ""


def _require_user(request: Request) -> dict:
    """The shared staff session + THIS app's team gate, per request (401 = not
    signed in — the frontend sends the user to the portal; 403 = signed in but
    not on the Mentor Administration Team; admins always pass)."""
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    settings = get_settings()
    if not is_member(user, settings.mentor_admin_allowed_teams_list):
        raise HTTPException(
            status_code=403,
            detail=(
                "Your account is not authorized to use Mentor Administration "
                f"(requires {team_requirement(settings.mentor_admin_allowed_teams_list)})."
            ),
        )
    return user


def _require_admin(request: Request) -> dict:
    user = _require_user(request)
    if not user.get("isAdmin"):
        raise HTTPException(status_code=403, detail="Administrator access required.")
    return user


def _crm_failure(request: Request, exc: EspoError, message: str) -> HTTPException:
    if session_expired(exc):
        clear_session(request)
        return HTTPException(status_code=401, detail="Your session has expired — please sign in again.")
    # Log the full CRM error (includes the response body) so failures like a
    # value rejected by EspoCRM are diagnosable from the run logs.
    actor = (current_user(request) or {}).get("userName", "?")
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


# --- Action history (plan prds/mentor-login-integrity-plan.md § 4.1) --------
# Every mutating endpoint records what it changed: a stream note on the mentor
# profile naming WHAT changed (never the values — a mentor can read their own
# profile's stream) and a CActionLog row carrying the before and after values
# (read only by the application's key-based role). Best-effort throughout.


def _field_label(name: str) -> str:
    for f in service.EDITABLE_FIELDS:
        if f["name"] == name:
            return render_text(f["label"])
    return name


# One normalising rule for every History-tab application (ruling Q5.4).
_same_value = history.same_value


async def _record(
    client: Any, user: dict, mentor_id: str, *, category: str, action: str,
    summary: str, details: dict[str, Any] | None = None, outcome: str = "Success",
    note_summary: str | None = None,
) -> None:
    """``note_summary`` replaces ``summary`` in the stream note when the
    summary carries a value a mentor must not read there (a file name)."""
    try:
        note = None
        if note_summary is not None:
            note = action_log._default_note(  # the standard line, other words
                action_log.APP_MENTOR_ADMIN, note_summary, user.get("name", ""))
        await action_log.record_action(
            client, app=action_log.APP_MENTOR_ADMIN, category=category, action=action,
            parent_type=service.MENTOR_PROFILE, parent_id=mentor_id, summary=summary,
            actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
            details=details, outcome=outcome, note=note,
        )
    except Exception as exc:  # noqa: BLE001 — history must never break the action
        log.warning("could not record %s for mentor %s: %s", action, mentor_id, exc)


def _links_sentence(links: dict[str, Any]) -> str:
    parts = []
    if "profileLogin" in links:
        parts.append("login set on the mentor profile from its Contact")
    if "contactLoginAdded" in links:
        parts.append("login added to the mentor's Contact")
    return "; ".join(parts)


def _sweep_entry(row: dict[str, Any]) -> tuple[str, str, dict[str, Any]]:
    """(action, summary, details) for one mentor the status sweep changed."""
    changed = row["changed"]
    parts = []
    links = _links_sentence(changed)
    if links:
        parts.append(links)
    rs = changed.get("recordStatus")
    if rs:
        parts.append(f"record status {rs.get('from') or 'blank'} → {rs.get('to') or 'blank'}")
    action = (action_log.ACT_USER_LINKS_RECONCILED if links
              else action_log.ACT_RECORD_STATUS_SYNCED)
    return action, "Update Mentor Status: " + "; ".join(parts) + ".", changed


@router.post("/logout")
async def logout(request: Request) -> dict:
    clear_session(request)
    return {"status": "ok"}


@router.get("/session")
async def session(request: Request) -> dict:
    user = _require_user(request)
    return {
        "userName": user["userName"],
        "name": user["name"],
        "isAdmin": user["isAdmin"],
        # True => the detail screen shows the Documents tab (DOC-MGMT: mentor
        # documents anchored to the mentor's linked Contact record).
        "docsEnabled": get_settings().gdrive_docs,
        # True => show the Analytics tab (record-scoped analytics for this mentor,
        # served by the analytics app; Phase C). Only when analytics is enabled.
        "analyticsEnabled": get_settings().analytics_active,
        # True => the Login faults list (mentor login integrity step 4b).
        "integrityFaults": _integrity_on(),
        # True => the History tab (mentor login integrity step 5, plan § 4.5).
        "historyEnabled": history.history_on(),
        # True => the Feedback tab (feedback surveys, phases 8 and 9).
        "feedbackEnabled": get_settings().feedback_surveys,
        # The Ambassador tab (Ambassador Program PRD § 5.3), read-only.
        "ambassadorEnabled": get_settings().ambassador_program,
        # True => the roster's Feedback figures button (topic 124, AA4): the
        # Feedback page drawn here (analytics/hosts.py), under HOSTED_FIGURES.
        "hostedFigures": get_settings().hosted_figures,
        # True => the record page's Other Actions ▾ with Send a new temporary
        # password (topic 149, TEMP_PASSWORD_EMAIL). Off: no menu at all.
        "tempPasswordEmail": get_settings().temp_password_email,
        # True => teams are chosen before approval, and a Member's record is
        # shown and checked as a member's (#130, MEMBER_REGISTRATION).
        "memberRegistration": get_settings().member_registration,
        # True => the Resources tab: what this member opened (#158, RS21).
        "resourcesEnabled": await _resources_on(),
    }


@router.get("/mentors")
async def mentors(request: Request) -> dict:
    user = _require_user(request)
    settings = get_settings()
    client = client_for(settings, user)
    shows_terms = terms.active(settings, user)
    try:
        # {"mentors": [...], "metricsAvailable": bool} — served as-is.
        roster, people = await asyncio.gather(
            assign_service.list_all_mentors(client),
            terms.for_staff(terms.everyone(settings)) if shows_terms else asyncio.sleep(0))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load mentors")
    if shows_terms:
        # Who has accepted the terms (#177, TS6), by core/terms.py's one rule.
        roster["termsAvailable"] = people is not None
        for row in roster["mentors"]:
            found = people.profiles.get(row["id"]) if people else None
            row["termsAccepted"] = ("Yes" if found.accepted else "No") if found else None
    return roster


async def _add_terms(user: dict, rec: dict) -> None:
    """``terms`` on a member's record while the terms page is on (#177, TS6)."""
    settings = get_settings()
    if terms.active(settings, user):
        rec["terms"] = terms.words(await terms.for_staff(terms.of_profile(settings, rec)))


@router.post("/mentors/status-check")
async def mentor_status_check(request: Request) -> dict:
    """"Update Mentor Status" — verify every mentor's login User + mailbox.

    Sweeps the roster and reports, per mentor, whether the linked EspoCRM
    login User actually exists (and is active), whether the ``@cbmentors.org``
    mailbox exists in Google Workspace, and whether that mailbox is in the All
    Members group; also re-syncs the stored recordStatus from live completeness.
    The User reads run as the provisioning admin when that account is configured
    (regular staff can't read Users); the mailbox and group checks report
    ``unavailable`` until the Google Directory integration (and a group address)
    is configured in Email Setup.

    It **reports only**. No sweep or background job ever creates a mailbox: a
    mailbox is created only from the status window, which a person watches. Its
    temporary password is emailed from the shared mailbox to the recovery email
    held by Google and is never shown to staff, stored or logged (topic 149,
    TP1, TP2, with ``TEMP_PASSWORD_EMAIL`` on; off, the window shows it for
    staff to relay).
    """
    user = _require_user(request)
    settings = get_settings()
    client = client_for(settings, user)

    user_client = client
    factory = _provision_factory(settings)
    if factory is not None:
        try:
            user_client = await factory()
        except Exception as exc:  # noqa: BLE001 — admin login unavailable
            # The sweep silently downgrades to the staff token, which usually
            # cannot read Users — every mentor then reports an unverifiable
            # login. Name the downgrade so the sweep results are explainable.
            log.warning(
                "status-check: provisioning admin login failed — falling back "
                "to the staff token (login checks may report unknown): %s", exc,
            )
            user_client = client

    google = await _resolve_google(settings)
    directory = google.directory if google.check_enabled else None

    try:
        rows = await service.verify_all_mentor_statuses(
            client, user_client=user_client, directory=directory,
            members_group=google.members_group,
        )
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not verify mentor statuses")
    for row in rows:
        changed = row.pop("changed", None)  # history only; never sent to the page
        if not changed:
            continue
        try:
            action, summary, details = _sweep_entry({**row, "changed": changed})
        except Exception as exc:  # noqa: BLE001 — history never breaks the sweep
            log.warning("status sweep: could not describe the change on %s: %s", row.get("id"), exc)
            continue
        await _record(client, user, row["id"], category=action_log.CAT_RECORD_EDIT,
                      action=action, summary=summary, details=details)
    return {
        "mentors": rows,
        "mailboxCheckEnabled": directory is not None,
        "groupCheckEnabled": bool(directory is not None and google.members_group),
        "membersGroup": google.members_group,
    }


# --- Resources: what this member opened (#158, task 8, ruling RS21) ----------
# Read only. The central system keeps the record by the member's user id; this
# side reads the login of the mentor profile as the staff member. 404 unless
# clients' links are offered here (RESOURCES and RESOURCES_CLIENT_LINKS).


async def _resources_on() -> bool:
    from resources import client

    return await client.offered(get_settings())


@router.get("/mentors/{mentor_id}/resources")
async def mentor_resources(mentor_id: str, request: Request) -> dict:
    from resources import client_link
    from resources.service import Refused

    if not await _resources_on():
        raise HTTPException(status_code=404, detail="Not found.")
    user = _require_user(request)
    settings = get_settings()
    client = client_for(settings, user)
    try:
        prof = await client.get(service.MENTOR_PROFILE, mentor_id,
                                select="assignedUserId,assignedUsersIds,assignedUsersNames")
        login = service.assigned_user_id(prof)
        return {"signIn": bool(login),
                "opened": await client_link.member_opened(settings, user, login) if login else []}
    except Refused as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load what this member opened")


# --- Login faults (mentor login integrity plan § 4.2, step 4b) -------------
# The daily check's open faults, and acknowledging one ("known — being
# handled", with a note). Shown only with INTEGRITY_DIGEST on: the list, the
# badge and the email are one switch, turned on for an instance after its
# report-only backlog has been read.


class AcknowledgeIn(BaseModel):
    note: str = ""


def _integrity_on() -> bool:
    settings = get_settings()
    return bool(settings.integrity_digest and settings.database_url)


def _integrity_store():
    from integrity.store import get_store

    store = get_store(get_settings())
    if not _integrity_on() or store is None:
        raise HTTPException(
            status_code=404,
            detail="The login fault list is switched off on this instance "
                   "(INTEGRITY_DIGEST at System Settings).")
    return store


def _fault_out(r: dict[str, Any]) -> dict[str, Any]:
    from integrity.check import CONDITIONS

    def stamp(v: Any) -> Any:
        return v.isoformat() if v is not None else None

    return {
        "id": r["id"], "condition": r["condition"],
        "conditionLabel": CONDITIONS.get(r["condition"], ""),
        "summary": r["summary"], "mentors": r.get("mentors") or [],
        "login": (r.get("login") or {}).get("userName"),
        "firstSeen": stamp(r.get("first_seen")), "lastSeen": stamp(r.get("last_seen")),
        "isNew": r.get("notified_at") is None and r.get("ack_at") is None,
        "acknowledged": ({"by": r.get("ack_by"), "at": stamp(r.get("ack_at")),
                          "note": r.get("ack_note") or ""} if r.get("ack_at") else None),
    }


@router.get("/integrity/faults")
async def integrity_faults(request: Request) -> dict:
    _require_user(request)
    store = _integrity_store()
    return {"faults": [_fault_out(r) for r in await store.open_faults()]}


@router.post("/integrity/faults/{fault_id}/acknowledge")
async def acknowledge_fault(fault_id: str, body: AcknowledgeIn, request: Request) -> dict:
    user = _require_user(request)
    store = _integrity_store()
    note = (body.note or "").strip()
    if not note:
        raise HTTPException(status_code=400, detail=(
            "Write a note saying how this fault is being handled — the note is "
            "what the next person reading the list sees."))
    row = await store.acknowledge(fault_id, by_id=user.get("userId", ""),
                                  by=user.get("name") or user.get("userName", ""), note=note[:2000])
    if row is None:
        raise HTTPException(status_code=404, detail=(
            "That fault is no longer open — the daily check stopped finding it. "
            "Refresh the list."))
    mentors = row.get("mentors") or []
    # CActionLog only, never a stream note: the mentor reads their own
    # profile's stream, and a fault names other people's logins.
    await action_log.log_action(
        app=action_log.APP_MENTOR_ADMIN, category=action_log.CAT_PROVISIONING,
        action=action_log.ACT_LOGIN_FAULT_ACKNOWLEDGED,
        parent_type=service.MENTOR_PROFILE if mentors else "",
        parent_id=mentors[0]["id"] if mentors else "",
        summary=f"Login fault acknowledged: {row['summary']} Note: {note[:500]}",
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
        details={"faultId": row["id"], "condition": row["condition"],
                 "mentors": [m["id"] for m in mentors], "note": note[:2000]},
    )
    return {"fault": _fault_out(row)}


@router.get("/mentors/{mentor_id}/history")
async def mentor_history(mentor_id: str, request: Request) -> dict:
    """The History tab (plan § 4.5): the mentor profile's action history
    merged with the CRM's own notes. The signed-in person's own read of the
    profile gates it; the action history is read under the key."""
    user = _require_user(request)
    if not history.history_on():
        raise HTTPException(status_code=404, detail="The History tab is not switched on.")
    client = client_for(get_settings(), user)
    try:
        return await history.record_history(client, service.MENTOR_PROFILE, mentor_id, viewer=user)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load the history")


# --- Feedback (feedback surveys, phases 8 and 9; decisions 3 and 4) -------------
# Every response about the mentor's engagements, read as the staff member (the
# Mentor Administration Role reads every response, decision 1); one response's
# answers; Mark follow-up done; and a survey sent by hand to one of the
# mentor's engagements, from the shared mailbox, through the same pop-up and
# the same flow as a mentor's own (feedback/flow.py, rulings FS1 to FS5): a
# preview that creates nothing, Send, one open survey per client at a time, a
# reminder, a cancel, and the list of every survey sent. 404 while
# FEEDBACK_SURVEYS is off.


class FeedbackDoneIn(BaseModel):
    note: str = ""


class FeedbackSendIn(BaseModel):
    engagementId: str = ""
    survey: str = "mentoring-feedback"
    contactId: str = ""
    token: str = ""


def _feedback_on() -> None:
    if not get_settings().feedback_surveys:
        raise HTTPException(status_code=404, detail="Not found.")


@router.get("/mentors/{mentor_id}/feedback")
async def mentor_feedback(mentor_id: str, request: Request) -> dict:
    from feedback import service as fb_service
    from feedback import views as fb_views

    _feedback_on()
    user = _require_user(request)
    client = client_for(get_settings(), user)
    if not await fb_service.entity_available(client):
        return {"available": False, "reason": fb_views.UNAVAILABLE}
    try:
        responses = await fb_views.list_responses(client, "mentorProfileId", mentor_id)
        page = await client.list("CEngagement", where=[
            {"type": "equals", "attribute": "mentorProfileId", "value": mentor_id}],
            select="id,name,clientOrganizationName,engagementStatus", max_size=200)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load the feedback")
    engagements = sorted(({"id": e["id"], "name": e.get("clientOrganizationName") or e.get("name") or "",
                           "status": e.get("engagementStatus") or ""}
                          for e in page.get("list", [])), key=lambda e: e["name"].lower())
    from feedback import flow as fb_flow

    settings = get_settings()
    store, survey_store, _ = _fb_stores(request, settings)
    sent: list = []
    try:
        sent = await fb_flow.sent_list(
            settings, store=store, survey_store=survey_store,
            engagement_ids=[e["id"] for e in engagements], viewer=user, responses=responses,
            companies={e["id"]: e["name"] for e in engagements})
    except Exception as exc:  # noqa: BLE001 — the answers still show
        log.warning("feedback: surveys sent for mentor %s not read: %s", mentor_id, exc)
    return {"available": True, "responses": responses, "engagements": engagements, "sent": sent}


def _fb_stores(request: Request, settings):
    from feedback import runtime as fb_runtime
    from feedback.purpose import surveys as fb_surveys

    return (fb_runtime.feedback_store(settings),
            getattr(request.app.state, "survey_store", None) or fb_runtime.survey_store(settings),
            fb_surveys())


def _fb_refused(exc: Exception) -> HTTPException:
    return HTTPException(status_code=getattr(exc, "status", 400), detail=str(exc),
                         headers={"X-CBM-Refusal": getattr(exc, "code", "") or "refused"})


def _fb_to(result: dict) -> str:
    name, address = result.get("toName") or "", result.get("toAddress") or ""
    return f"{name} <{address}>" if name and address else (name or address)


async def _fb_engagement(client, mentor_id: str, engagement_id: str) -> None:
    """The engagement must be this mentor's; read as the staff member."""
    if not engagement_id:
        raise HTTPException(status_code=400, detail="Choose the engagement to ask about.")
    eng = await client.get("CEngagement", engagement_id, select="mentorProfileId")
    if (eng.get("mentorProfileId") or "") != mentor_id:
        raise HTTPException(status_code=400, detail="That engagement is not this mentor's.")


@router.get("/feedback/{response_id}")
async def feedback_detail(response_id: str, request: Request) -> dict:
    from feedback import views as fb_views

    _feedback_on()
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        return await fb_views.detail(client, response_id)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load the response")


@router.post("/feedback/{response_id}/done")
async def feedback_done(response_id: str, body: FeedbackDoneIn, request: Request) -> dict:
    from feedback import views as fb_views

    _feedback_on()
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        result = await fb_views.mark_done(client, response_id, body.note)
    except fb_views.FollowUpError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not mark the follow-up done")
    await action_log.record_action(
        client, app="Mentor Administration", category=action_log.CAT_RECORD_EDIT,
        action=action_log.ACT_FEEDBACK_FOLLOW_UP_DONE,
        parent_type=result["parentType"], parent_id=result["parentId"],
        summary=f"Follow-up done on {result['name'] or 'a feedback response'}.",
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
        details={"responseId": response_id, "fields": result["fields"]},
    )
    return {"response": result["response"]}


@router.get("/mentors/{mentor_id}/feedback/send-preview")
async def mentor_feedback_preview(mentor_id: str, request: Request, engagementId: str = "",
                                  survey: str = "mentoring-feedback", link: str = "") -> dict:
    """Everything the Send feedback survey pop-up shows for one of the
    mentor's engagements (ruling FS1). It creates nothing."""
    from feedback import channels as fb_channels
    from feedback import flow as fb_flow

    _feedback_on()
    user = _require_user(request)
    settings = get_settings()
    client = client_for(settings, user)
    store, survey_store, loaded = _fb_stores(request, settings)
    try:
        await _fb_engagement(client, mentor_id, engagementId)
        return await fb_flow.preview(
            settings, client=client, store=store, survey_store=survey_store, surveys=loaded,
            channel=await fb_channels.staff_channel(settings, user), engagement_id=engagementId,
            survey_key=survey, link_id=link)
    except fb_flow.FlowError as exc:
        raise _fb_refused(exc)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not prepare the feedback survey")


@router.post("/mentors/{mentor_id}/feedback/send")
async def mentor_feedback_send(mentor_id: str, body: FeedbackSendIn, request: Request) -> dict:
    """A staff member sends the mentoring or the evaluation survey to a client
    contact of one of the mentor's engagements, from the shared mailbox
    (decision 3; rulings FS3 and FS4). The quiet period does not apply to a
    send by hand (BE33); one open survey per client at a time does."""
    from feedback import channels as fb_channels
    from feedback import config as fb_cfg
    from feedback import flow as fb_flow

    _feedback_on()
    user = _require_user(request)
    settings = get_settings()
    client = client_for(settings, user)
    store, survey_store, loaded = _fb_stores(request, settings)
    try:
        await _fb_engagement(client, mentor_id, body.engagementId)
        result = await fb_flow.send_now(
            settings, client=client, store=store, survey_store=survey_store, surveys=loaded,
            channel=await fb_channels.staff_channel(settings, user),
            engagement_id=body.engagementId, contact_id=body.contactId, survey_key=body.survey,
            token=body.token)
    except fb_flow.FlowError as exc:
        raise _fb_refused(exc)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not send the feedback survey")
    if not result.get("already"):
        await action_log.record_action(
            client, app="Mentor Administration", category=action_log.CAT_COMMUNICATION,
            action=action_log.ACT_FEEDBACK_SENT,
            parent_type="CEngagement", parent_id=body.engagementId,
            summary=f"{fb_cfg.survey_title(result['surveyKey'])} survey sent to "
                    f"{result['toName'] or result['toAddress']}.",
            actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
            details={"survey": result["surveyKey"], "contactId": result["contactId"], "fields": {
                "feedbackSurveySentTo": {"from": None, "to": _fb_to(result)},
                "openUntil": {"from": None, "to": (result["until"] or "")[:10]}}},
        )
    return {"status": "sent", "already": bool(result.get("already")),
            "toName": result.get("toName") or "", "toAddress": result.get("toAddress") or "",
            "until": result.get("until"), "warning": result.get("warning") or ""}


@router.post("/mentors/{mentor_id}/feedback/sends/{link_id}/remind")
async def mentor_feedback_remind(mentor_id: str, link_id: str, body: FeedbackSendIn,
                                 request: Request) -> dict:
    """A staff member's reminder: the same link again, from the shared
    mailbox (ruling FS4)."""
    from feedback import channels as fb_channels
    from feedback import flow as fb_flow

    _feedback_on()
    user = _require_user(request)
    settings = get_settings()
    client = client_for(settings, user)
    store, survey_store, loaded = _fb_stores(request, settings)
    try:
        await _fb_engagement(client, mentor_id, body.engagementId)
        result = await fb_flow.remind(
            settings, client=client, store=store, survey_store=survey_store, surveys=loaded,
            channel=await fb_channels.staff_channel(settings, user),
            engagement_id=body.engagementId, link_id=link_id, token=body.token)
    except fb_flow.FlowError as exc:
        raise _fb_refused(exc)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not send the reminder")
    if not result.get("already"):
        await action_log.record_action(
            client, app="Mentor Administration", category=action_log.CAT_COMMUNICATION,
            action=action_log.ACT_FEEDBACK_REMINDED,
            parent_type="CEngagement", parent_id=body.engagementId,
            summary=f"Feedback survey reminder sent to {result['toName'] or result['toAddress']}.",
            actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
            details={"survey": result["surveyKey"], "contactId": result["contactId"], "fields": {
                "feedbackReminderSentTo": {"from": None, "to": _fb_to(result)}}},
        )
    return {"status": "sent", "already": bool(result.get("already")),
            "toName": result.get("toName") or "", "toAddress": result.get("toAddress") or "",
            "until": result.get("until"), "warning": result.get("warning") or ""}


@router.post("/mentors/{mentor_id}/feedback/sends/{link_id}/cancel")
async def mentor_feedback_cancel(mentor_id: str, link_id: str, body: FeedbackSendIn,
                                 request: Request) -> dict:
    """Cancel a waiting survey: its link stops working (ruling FS5)."""
    from feedback import flow as fb_flow

    _feedback_on()
    user = _require_user(request)
    settings = get_settings()
    client = client_for(settings, user)
    _, survey_store, _ = _fb_stores(request, settings)
    try:
        await _fb_engagement(client, mentor_id, body.engagementId)
        result = await fb_flow.cancel(settings, survey_store=survey_store,
                                      engagement_id=body.engagementId, link_id=link_id)
    except fb_flow.FlowError as exc:
        raise _fb_refused(exc)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not cancel the survey")
    await action_log.record_action(
        client, app="Mentor Administration", category=action_log.CAT_COMMUNICATION,
        action=action_log.ACT_FEEDBACK_CANCELLED,
        parent_type="CEngagement", parent_id=body.engagementId,
        summary=f"Feedback survey to {result['toName'] or result['toAddress']} cancelled.",
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
        details={"survey": result["surveyKey"], "fields": {
            "feedbackSurveyState": {"from": "Waiting", "to": "Cancelled"},
            "feedbackSurveySentTo": {"from": _fb_to(result), "to": None}}},
    )
    return {"cancelled": True, "toName": result["toName"]}


@router.get("/fields")
async def fields(request: Request) -> dict:
    """The editable-field spec + live enum options, for the detail form."""
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        fields_out = [{**f, "label": render_text(f["label"])} for f in service.EDITABLE_FIELDS]
        return {"fields": fields_out, "options": await service.field_options(client)}
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load field options")


@router.get("/mentors/{mentor_id}")
async def mentor_detail(mentor_id: str, request: Request) -> dict:
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        rec = await service.get_mentor(client, mentor_id)
        rec["completeness"] = await service.check_completeness(client, rec)
        # Self-heal the stored recordStatus so the roster grid matches this live
        # badge. sync_record_status only writes when the value actually changed
        # (and never over a manual "Duplicate"), so a view corrects a drifted
        # record once, then is a no-op — the grid no longer goes stale.
        rec["recordStatus"] = await service.sync_record_status(
            client, mentor_id, rec, rec["completeness"]["status"]
        )
        try:
            lock = await service.cbm_email_lock(client, mentor_id)
        except Exception as exc:  # noqa: BLE001 — the record still opens
            log.warning("mentor %s: CBM email lock state unavailable: %s", mentor_id, exc)
            # Fail closed: the lock is permanent (TP3), so do not offer an
            # editable field.
            lock = {"locked": True, "login": None}
        rec["cbmEmailLock"] = lock
        await _add_application(mentor_id, rec)
        await _add_terms(user, rec)
        if get_settings().ui_pilot:
            rec["view"] = await _mentor_view(client, mentor_id, rec)
        # #136, task 8: the linked Contact's emails, phones, postal addresses
        # and companies are kept as lists here; the form shows them in place
        # of its single boxes.
        rec["contactLists"] = bool(rec.get("contactRecordId") and await detail_lists.lists_on())
        return rec
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load mentor")


async def _add_application(mentor_id: str, rec: dict) -> None:
    """``appliedToMentor`` ({"date", "reference"}) on a Member's record who
    filled in the volunteer form (#130, D2). Best-effort."""
    store = registration_store.for_request(get_settings())
    if store is None or service.person_word(rec) != "member":
        return
    try:
        got = await store.applied(mentor_id)
    except Exception as exc:  # noqa: BLE001 — the record still opens
        log.warning("mentor %s: applied-to-mentor record unavailable: %s", mentor_id, exc)
        return
    if got:
        rec["appliedToMentor"] = {
            "date": got["applied_at"].date().isoformat(),
            "reference": str(got["submission_id"])[:8],
        }


async def _mentor_view(client: Any, mentor_id: str, rec: dict) -> dict:
    """The designed View screen (UI-25, UI_PILOT; ``mentoradmin/views.py``)."""
    from . import views as mentor_views
    return await mentor_views.load_view(client, mentor_id, rec)


# --- The linked Contact's lists and their six actions (#136, task 8) -----------
# The same lists and actions as in Client, Partner and Funder Management. The
# contact is the one linked to the mentor profile, resolved here; the page
# names only the mentor. Every action is in the mentor's action history with
# its old and new values; the stream note on the profile names what was done,
# never a value (a mentor reads their own profile's stream).

async def _detail_contact(request: Request, user: dict, client: Any) -> str:
    try:
        return await service.contact_of(client, str(request.path_params["mentor_id"]))
    except service.MentorAdminError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


async def _record_detail(request: Request, user: dict, client: Any, contact_id: str,
                         action: str, result: dict) -> None:
    word, summary, details = detail_lists.log_details(action, result)
    await _record(client, user, str(request.path_params["mentor_id"]),
                  category=action_log.CAT_CONTACT, action=word, summary=summary, details=details)


detail_lists.register_routes(
    router, "/mentors/{mentor_id}/contactdetails",
    require_user=_require_user,
    client_of=lambda request, user: client_for(get_settings(), user),
    crm_failure=_crm_failure, contact_of=_detail_contact, record=_record_detail,
    company_records=True, app=action_log.APP_MENTOR_ADMIN)


@router.get("/mentors/{mentor_id}/photo")
async def mentor_photo(mentor_id: str, request: Request) -> Response:
    """The mentor's profile photo, through the application (the browser
    cannot reach the CRM)."""
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        rec = await client.get(service.MENTOR_PROFILE, mentor_id, select="profilePhotoId")
        if not rec.get("profilePhotoId"):
            raise HTTPException(status_code=404, detail="No profile photo.")
        picture = await photo_metadata.download(client, rec["profilePhotoId"])
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load the photo")
    if picture is None:
        raise HTTPException(status_code=404, detail="No profile photo.")
    data, content_type = picture
    return Response(content=data, media_type=content_type, headers={"Cache-Control": "private, no-store"})


@router.get("/mentors/{mentor_id}/resume")
async def mentor_resume(mentor_id: str, request: Request) -> Response:
    """The mentor's résumé file, through the application."""
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        rec = await client.get(service.MENTOR_PROFILE, mentor_id, select="resumeUploadId,resumeUploadName")
        if not rec.get("resumeUploadId"):
            raise HTTPException(status_code=404, detail="No résumé on file.")
        data, content_type = await client.download_attachment(rec["resumeUploadId"])
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load the résumé")
    # A header carries plain ASCII only: "Résumé.pdf" goes as "Rsum.pdf".
    name = (rec.get("resumeUploadName") or "resume").encode("ascii", "ignore").decode().replace('"', "") or "resume"
    return Response(content=data, media_type=content_type,
                    headers={"Cache-Control": "private, no-store",
                             "Content-Disposition": f'inline; filename="{name}"'})


# --- Permission-team assignment (Status tab) ---------------------------------
# Permission Teams live on the mentor's linked login User, so listing teams and
# reading/writing the User's membership run under the provisioning admin service
# account (staff tokens can't touch User/Team). Unavailable when that account
# isn't configured (mentor_provision_users off) — the frontend shows a note.


async def _team_admin_client(request: Request, settings: Settings):
    """The provisioning admin client for User/Team operations, or an HTTP error.

    Returns None (with the caller deciding how to report it) when team
    assignment isn't configured on this server."""
    factory = _provision_factory(settings)
    if factory is None:
        return None
    try:
        return await factory()
    except Exception as exc:  # noqa: BLE001 — admin service-account login failed
        log.warning("team assignment: provisioning admin login failed: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="Could not sign in the service account that manages team membership.",
        )


@router.get("/mentors/{mentor_id}/teams")
async def mentor_teams_get(mentor_id: str, request: Request) -> dict:
    """The mentor's Status-tab team state: all Permission Teams, which the
    mentor's login User belongs to, and whether a login exists yet."""
    settings = get_settings()
    user = _require_user(request)
    client = client_for(settings, user)
    admin_client = await _team_admin_client(request, settings)
    if admin_client is None:
        return {"available": False, "reason": "Team assignment isn't configured on this server."}
    try:
        extra = _registration(settings)
        if extra:
            extra["team_name"] = settings.mentor_team_name
        data = await service.get_mentor_teams(client, admin_client, mentor_id, **extra)
    except service.MentorAdminError as exc:  # the stored choice is unreadable (#130)
        raise HTTPException(status_code=503, detail=str(exc))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load teams")
    data["available"] = True
    return data


@router.put("/mentors/{mentor_id}/teams")
async def mentor_teams_put(mentor_id: str, body: TeamsIn, request: Request) -> dict:
    """Set the mentor's login User's Permission-Team membership."""
    settings = get_settings()
    user = _require_user(request)
    client = client_for(settings, user)
    admin_client = await _team_admin_client(request, settings)
    if admin_client is None:
        raise HTTPException(
            status_code=503, detail="Team assignment isn't configured on this server."
        )
    try:
        extra = _registration(settings)
        if extra:
            extra.update(team_name=settings.mentor_team_name,
                         by=user.get("name") or user.get("userName", ""))
        result = await service.set_mentor_teams(
            client, admin_client, mentor_id, body.teamIds, **extra)
        log.info(
            "mentor CMentorProfile/%s teams set by %s (%d team(s))",
            mentor_id, user["userName"], len(result.get("assignedTeamIds") or []),
        )
        names = result.pop("teamNames", None) or {}
        before = result.pop("previousTeamIds", None) or []
        # Before a sign-in exists (#130) the control may show the default team
        # without it being chosen; the history says what was chosen.
        early = bool(result.get("chosenBeforeApproval"))
        after = (result.pop("chosenTeamIds", None) if early
                 else result.get("assignedTeamIds")) or []
        added = [names.get(t, t) for t in after if t not in before]
        removed = [names.get(t, t) for t in before if t not in after]
        if added or removed:
            parts = ([f"added {', '.join(added)}"] if added else []) + \
                    ([f"removed {', '.join(removed)}"] if removed else [])
            moved = {"from": [names.get(t, t) for t in before],
                     "to": [names.get(t, t) for t in after]}
            if early:
                await _record(
                    client, user, mentor_id, category=action_log.CAT_PROVISIONING,
                    action=action_log.ACT_TEAMS_CHANGED,
                    summary=f"Teams chosen before approval: {'; '.join(parts)}.",
                    note_summary="Teams chosen before approval changed.",
                    details={"fields": {"teamsChosenBeforeApproval": moved}},
                )
            else:
                await _record(
                    client, user, mentor_id, category=action_log.CAT_PROVISIONING,
                    action=action_log.ACT_TEAMS_CHANGED,
                    summary=f"Teams changed: {'; '.join(parts)}.",
                    details=moved,
                )
        return {"status": "ok", **result}
    except service.MentorAdminError as exc:
        # No login User yet — nothing to assign teams to (Doug's message).
        raise HTTPException(status_code=400, detail=str(exc))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not save teams")


# --- Documents (Google Drive, DOC-MGMT — mentor documents) --------------------
# Mentor documents (resumes, signed agreements, …) anchor to the mentor's
# linked CONTACT record (PRD v1.2: Contact is the Phase 1 mentor anchor) and
# live under Mentors/{Name} (contactId)/ on the shared drive. Everything 503s
# unless GDRIVE_DOCS is enabled (the frontend hides the tab then).


def _docs_ready():
    """(settings, document_store) — or a 503 when the integration is off."""
    settings = get_settings()
    if not settings.gdrive_docs:
        raise HTTPException(
            status_code=503, detail="The document integration isn't enabled."
        )
    store = docs_service.get_store(settings)
    if store is None:
        raise HTTPException(
            status_code=503, detail="The document integration needs the database."
        )
    return settings, store


async def _mentor_contact_anchor(client, mentor_id: str) -> tuple[str, str]:
    """(contact_id, display_name) for a mentor's document anchor — the linked
    Contact record. A profile with no linked Contact can't own documents yet."""
    profile = await client.get(
        service.MENTOR_PROFILE, mentor_id, select="name,contactRecordId,contactRecordName"
    )
    contact_id = profile.get("contactRecordId")
    if not contact_id:
        raise HTTPException(
            status_code=400,
            detail=(
                "This mentor has no linked Contact record, so documents can't "
                "be stored for them yet — link a Contact first."
            ),
        )
    return contact_id, profile.get("contactRecordName") or profile.get("name") or ""


@router.get("/mentors/{mentor_id}/documents")
async def mentor_documents(
    mentor_id: str, request: Request, includeArchived: bool = False
) -> dict:
    user = _require_user(request)
    settings, store = _docs_ready()
    client = client_for(settings, user)
    try:
        contact_id, _ = await _mentor_contact_anchor(client, mentor_id)
        rows = await docs_service.list_documents(
            store, "Contact", contact_id, include_archived=includeArchived
        )
        return {
            "documents": rows,
            "docTypes": settings.gdrive_doc_types_list,
            "maxFileMb": settings.gdrive_max_file_mb,
        }
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load documents")


@router.post("/mentors/{mentor_id}/documents")
async def mentor_upload_document(
    mentor_id: str, request: Request, filename: str = "", docType: str = ""
) -> dict:
    """Upload one file (raw request body; filename/docType as query params,
    MIME from the Content-Type header) to the mentor's Contact folder, then
    record it in the metadata table (rollback on failure — DOC-01)."""
    user = _require_user(request)
    settings, store = _docs_ready()
    client = client_for(settings, user)
    data = await request.body()
    # Receipt log BEFORE any processing: an upload that dies later is
    # diagnosable from the run logs (who, what, how big).
    log.info(
        "mentor document upload received (%s): %r %d bytes as %s",
        mentor_id, filename, len(data), user.get("userName"),
    )
    try:
        contact_id, contact_name = await _mentor_contact_anchor(client, mentor_id)
        drive = await docs_service.drive_for_user(settings, client, user)
        row = await docs_service.upload_document(
            settings, store, drive,
            entity_type="Contact",
            record_id=contact_id,
            record_name=contact_name,
            filename=filename,
            mime_type=request.headers.get("content-type", ""),
            doc_type=docType,
            data=data,
        )
        # DOC-08 write-back (Contact is a participating entity) + DOC-09 grant
        # sync — which for Mentors/ (Contact) folders enforces the rule that
        # they are granted to NO ONE (application-only). Best-effort.
        await docs_service.post_upload_hooks(settings, drive, "Contact", contact_id, row)
        kind = f" ({docType})" if docType else ""
        await _record(
            client, user, mentor_id, category=action_log.CAT_DOCUMENT,
            action=action_log.ACT_DOCUMENT_UPLOADED,
            summary=f"Document uploaded: {row.get('filename') or filename}{kind}.",
            note_summary=f"Document uploaded{kind}.",
            details={"filename": row.get("filename") or filename, "docType": docType,
                     "bytes": len(data)},
        )
        return {"status": "ok", "document": row}
    except docs_service.DocsError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except DriveError as exc:
        log.warning("mentor document upload failed: %s", exc)
        raise HTTPException(
            status_code=502, detail="Couldn't reach Google Drive — try again."
        )
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not upload the document")


@router.get("/mentors/{mentor_id}/documents/{doc_id}/content")
async def mentor_document_content(
    mentor_id: str, doc_id: str, request: Request, original: bool = False
) -> Response:
    """DOC-03: stream a mentor document's bytes through the app. The mentor
    profile is read AS THE USER (their ACL gates viewing) to resolve the
    Contact anchor. Default = viewing (Google-native + Office formats arrive
    as PDF); ``?original=true`` = the Download action (exact stored bytes,
    attachment). Served immutable — the frontend versions the URL by
    modifiedTime (DOC-06)."""
    user = _require_user(request)
    settings, store = _docs_ready()
    client = client_for(settings, user)
    try:
        contact_id, _ = await _mentor_contact_anchor(client, mentor_id)
        drive = await docs_service.drive_for_user(settings, client, user)
        if original:
            # Stream raw bytes (P2) — large originals never buffer whole;
            # Google-native files fall through to the buffered export.
            streamed = await docs_service.stream_original(
                store, drive, "Contact", contact_id, doc_id
            )
            if streamed is not None:
                return StreamingResponse(
                    streamed["stream"],
                    media_type=streamed["mime_type"],
                    headers=docs_service.content_headers(
                        streamed["filename"], attachment=True
                    ),
                )
        doc = await docs_service.fetch_document(
            store, drive, "Contact", contact_id, doc_id, original=original
        )
    except docs_service.DocsNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except docs_service.DocsError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except DriveError as exc:
        log.warning("mentor document fetch failed: %s", exc)
        raise HTTPException(
            status_code=502,
            detail=(
                "Couldn't fetch the document from Google Drive — "
                "try again, or use Open in Drive."
            ),
        )
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load the document")
    return Response(
        content=doc["data"],
        media_type=doc["mime_type"],
        headers=docs_service.content_headers(doc["filename"], attachment=original),
    )


@router.post("/mentors/{mentor_id}/documents/refresh")
async def mentor_refresh_documents(
    mentor_id: str, request: Request, includeArchived: bool = False
) -> dict:
    """DOC-02 completion — lazy modifiedTime refresh for the mentor's Contact
    folder; fired by the frontend after the metadata render, never blocking."""
    user = _require_user(request)
    settings, store = _docs_ready()
    client = client_for(settings, user)
    try:
        contact_id, _ = await _mentor_contact_anchor(client, mentor_id)
        drive = await docs_service.drive_for_user(settings, client, user)
        rows = await docs_service.refresh_documents(
            store, drive, "Contact", contact_id, include_archived=includeArchived
        )
        return {
            "documents": rows,
            "docTypes": settings.gdrive_doc_types_list,
            "maxFileMb": settings.gdrive_max_file_mb,
        }
    except docs_service.DocsError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except DriveError as exc:
        log.warning("mentor document refresh failed: %s", exc)
        raise HTTPException(
            status_code=502, detail="Couldn't reach Google Drive — try again."
        )
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not refresh the documents")


async def _mentor_document_lifecycle(
    mentor_id: str, doc_id: str, request: Request, *, archive: bool
) -> dict:
    """DOC-07 shared handler (mentor documents on the linked Contact): the
    profile is read AS THE USER (ACL gate), then the Drive move + status flip
    run in docs.service (move first, flip after, rollback on a mid-failure)."""
    user = _require_user(request)
    settings, store = _docs_ready()
    client = client_for(settings, user)
    try:
        contact_id, _ = await _mentor_contact_anchor(client, mentor_id)
        drive = await docs_service.drive_for_user(settings, client, user)
        fn = (
            docs_service.archive_document if archive
            else docs_service.restore_document
        )
        row = await fn(store, drive, "Contact", contact_id, doc_id)
        name = (row or {}).get("filename") or "a document"
        await _record(
            client, user, mentor_id, category=action_log.CAT_DOCUMENT,
            action=(action_log.ACT_DOCUMENT_ARCHIVED if archive
                    else action_log.ACT_DOCUMENT_RESTORED),
            summary=f"Document {'archived' if archive else 'restored'}: {name}.",
            note_summary=f"Document {'archived' if archive else 'restored'}.",
            details={"filename": name},
        )
        return {"status": "ok", "document": row}
    except docs_service.DocsNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except docs_service.DocsError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except DriveError as exc:
        log.warning(
            "mentor document %s failed: %s", "archive" if archive else "restore", exc
        )
        raise HTTPException(
            status_code=502, detail="Couldn't reach Google Drive — try again."
        )
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not update the document")


@router.post("/mentors/{mentor_id}/documents/{doc_id}/archive")
async def mentor_archive_document(mentor_id: str, doc_id: str, request: Request) -> dict:
    """DOC-07: soft-delete — the file moves to the Contact folder's /_Archived
    subfolder and the row leaves the default list."""
    return await _mentor_document_lifecycle(mentor_id, doc_id, request, archive=True)


@router.post("/mentors/{mentor_id}/documents/{doc_id}/restore")
async def mentor_restore_document(mentor_id: str, doc_id: str, request: Request) -> dict:
    """DOC-07: reverse of archive."""
    return await _mentor_document_lifecycle(mentor_id, doc_id, request, archive=False)


def _provision_factory(settings: Settings):
    """A lazy login factory for the provisioning admin, or None when disabled.

    EspoCRM only lets admins create Users (API keys can't), so provisioning acts
    as a dedicated admin service account — never the staff user's token. THIS
    app additionally gates on ``mentor_provision_users``: with the flag off,
    approving a mentor just saves the status. The login itself (token cache,
    re-login on expiry) lives in :mod:`core.admin_client`, shared with the
    session tools' co-mentor escalation.
    """
    if not settings.mentor_provision_users:
        return None
    return admin_client_factory(settings)


async def _resolve_google(settings: Settings) -> ResolvedGoogle:
    """The effective Google-Workspace integration: the in-app Email-Setup config
    (encrypted in Postgres) takes precedence, falling back to the GOOGLE_* env
    vars. Reads the stored config (best-effort) then resolves capabilities."""
    db_config = None
    store = make_app_config_store(settings)
    if store is not None:
        try:
            db_config = await store.get_google_config()
        except Exception:  # DB hiccup — fall back to env config
            db_config = None
        finally:
            await store.dispose()
    return resolve_google_directory(settings, db_config)


@router.put("/mentors/{mentor_id}")
async def mentor_update(mentor_id: str, body: UpdateIn, request: Request) -> dict:
    settings = get_settings()
    user = _require_user(request)
    client = client_for(settings, user)
    # Inline provisioning is the JS-off / API fallback only; it never creates a
    # mailbox (directory=None) — the browser drives the full check+create flow via
    # the streaming /provision endpoint, so the common path leaves PUT cheap.
    factory = _provision_factory(settings) if body.provision else None
    # The record as it stood, so the action history can say what moved.
    # Best-effort: an unreadable record still saves, logged without "from".
    try:
        before: dict[str, Any] = await service.get_mentor(client, mentor_id, metrics=None)
    except Exception as exc:  # noqa: BLE001
        log.warning("mentor %s: pre-save read for the action history failed: %s", mentor_id, exc)
        before = {}
    try:
        result = await service.update_mentor(
            client, mentor_id, body.changes,
            team_name=settings.mentor_team_name,
            admin_client_factory=factory,
            **_registration(settings),
        )
        comp = await service.check_completeness(client, result)
        result["completeness"] = comp
        result["recordStatus"] = await service.sync_record_status(client, mentor_id, result, comp["status"])
        # Audit: which fields changed (never the values — they may be PII).
        log.info(
            "mentor CMentorProfile/%s saved by %s (fields: %s)",
            mentor_id, user["userName"], ", ".join(sorted(body.changes)) or "-",
        )
        try:
            await _log_save(client, user, mentor_id, body.changes, before, result)
        except Exception as exc:  # noqa: BLE001 — the save already succeeded
            log.warning("mentor %s: could not record the save: %s", mentor_id, exc)
        result.pop("loginLinksReconciled", None)
        try:
            lock = await service.cbm_email_lock(client, mentor_id)
        except Exception as exc:  # noqa: BLE001 — the save stands; the page re-reads
            log.warning("mentor %s: lock state after save unavailable: %s", mentor_id, exc)
            lock = None
        if lock is not None:
            result["cbmEmailLock"] = lock
        await _add_application(mentor_id, result)
        await _add_terms(user, result)
        if settings.ui_pilot:
            # The View screen as saved, in the save's own answer, so the page
            # draws the new values at once rather than the old ones until a
            # second read arrives (#146). Best-effort: without it the page
            # reads the record again, as before.
            try:
                result["view"] = await _mentor_view(client, mentor_id, result)
            except Exception as exc:  # noqa: BLE001 — the save already succeeded
                log.warning("mentor %s: View screen after save unavailable: %s", mentor_id, exc)
        return result
    except service.MemberTeamsRequired as exc:
        # Nothing was written; the page shows the reason in a pop-up (#130, MR6).
        raise HTTPException(status_code=400, detail=str(exc),
                            headers={"X-CBM-Refusal": "member-teams"})
    except service.MentorAdminError as exc:
        # e.g. contact fields saved on a mentor with no linked Contact record —
        # nothing was written; tell the user exactly why.
        raise HTTPException(status_code=400, detail=str(exc))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not save mentor")


async def _log_save(
    client: Any, user: dict, mentor_id: str, changes: dict[str, Any],
    before: dict[str, Any], after: dict[str, Any],
) -> None:
    """One action-history entry for a save: the fields whose stored value
    moved (from, to), the login links the save's reconcile wrote, and an
    inline provisioning outcome. Nothing moved, nothing recorded."""
    moved = {
        k: {"from": before.get(k), "to": after.get(k)}
        for k in changes
        if not _same_value(before.get(k), after.get(k)) or not before
    }
    links = after.get("loginLinksReconciled") or {}
    provision = dict(after.get("provision") or {})
    provision.pop("tempPassword", None)
    if (provision and not provision.get("ok") and not provision.get("disabled")
            and await _repeats_last_failure(mentor_id, provision.get("error"))):
        # Doug's ruling 12-17-26 (#122 a): the sign-in is tried again on
        # every save, but a failure that repeats the last one word for word
        # adds no History row. The rest of the save is still recorded.
        provision = {}
    if not (moved or links or (provision and not provision.get("disabled"))):
        return
    parts = []
    if moved:
        parts.append("Saved " + ", ".join(_field_label(k) for k in moved))
    if links:
        parts.append(_links_sentence(links))
    if provision and not provision.get("disabled"):
        parts.append("login provisioning " + ("done" if provision.get("ok") else "did not complete"))
    action = (action_log.ACT_STATUS_CHANGED if "mentorStatus" in moved
              else action_log.ACT_RECORD_EDITED)
    category = action_log.CAT_STATUS if "mentorStatus" in moved else action_log.CAT_RECORD_EDIT
    details: dict[str, Any] = {"fields": moved}
    if links:
        details["loginLinks"] = links
    if provision:
        details["provision"] = provision
    await _record(client, user, mentor_id, category=category, action=action,
                  summary="; ".join(parts) + ".", details=details,
                  outcome="Partial" if provision and not provision.get("ok")
                  and not provision.get("disabled") else "Success")


_DID_NOT_COMPLETE = " — did not complete: "
# How far back the latest provisioning outcome is looked for. A profile's
# History holds few rows; a failure further back than this is treated as
# new, which writes one row too many, never one too few.
_LAST_FAILURE_ROWS = 20


def _provision_outcome(row: dict[str, Any]) -> tuple[bool, str | None]:
    """(carries a provisioning outcome, its failure text or None on success)
    for one CActionLog row. A save's row keeps the outcome in
    ``details.provision``; the provisioning window's row (``_log_provision``)
    keeps the error only in its summary, after ``_DID_NOT_COMPLETE``."""
    details = row.get("details")
    if isinstance(details, str):
        try:
            details = json.loads(details)
        except ValueError:
            details = None
    prov = details.get("provision") if isinstance(details, dict) else None
    if isinstance(prov, dict) and prov:
        if prov.get("disabled"):
            return False, None  # "provisioning is off" is not an attempt
        return True, (None if prov.get("ok") else str(prov.get("error") or ""))
    if row.get("category") == action_log.CAT_PROVISIONING:
        summary = str(row.get("summary") or "")
        if _DID_NOT_COMPLETE in summary:
            return True, summary.split(_DID_NOT_COMPLETE, 1)[1]
        return True, None
    return False, None


async def _repeats_last_failure(mentor_id: str, error: Any) -> bool:
    """Whether ``error`` is word for word the failure of the profile's latest
    History row that records a sign-in attempt (#122 a).

    Costs one CRM read, under the org-wide key, and only on a save whose
    sign-in attempt failed — never on an ordinary save. Fails open: when the
    History cannot be read, the row is written."""
    key = action_log._actionlog_client()  # noqa: SLF001 — the same key the rows are written with
    if key is None:
        return False
    try:
        page = await key.list(
            action_log.ACTION_LOG_ENTITY,
            where=[
                {"type": "equals", "attribute": "recordType", "value": service.MENTOR_PROFILE},
                {"type": "equals", "attribute": "recordId", "value": mentor_id},
            ],
            max_size=_LAST_FAILURE_ROWS, order_by="createdAt", order="desc",
            select="category,summary,details,createdAt",
        )
    except Exception as exc:  # noqa: BLE001 — a lost read writes the row, never hides one
        log.warning("mentor %s: could not read the last sign-in failure: %s", mentor_id, exc)
        return False
    for row in (page or {}).get("list") or []:
        found, failure = _provision_outcome(row)
        if found:
            return failure is not None and failure.strip() == str(error or "").strip()
    return False


def _sse(event: dict[str, Any]) -> str:
    return f"data: {json.dumps(event)}\n\n"


async def _log_provision(
    client: Any, user: dict, mentor_id: str, status: Any, outcome: dict[str, Any]
) -> None:
    """Record a provisioning run in the action history (stream note + CActionLog).

    Worth logging even though EspoCRM has its own history: this flow creates a
    Google account, adds it to a group, and at ``Accepted-Provisional`` changes
    the mentor's status — and a status change made by the app is
    indistinguishable from a hand edit in EspoCRM's history.

    **The temporary password is stripped**: it is relayed to the mentor through
    the browser, never written to a CRM record or a stream note. With
    ``TEMP_PASSWORD_EMAIL`` on (topic 149) the result never holds it; the entry
    says where the emailed password went, or why it did not go.
    """
    result = dict(outcome.get("result") or {})
    if result.get("skipped"):
        return  # nothing happened (the mentor already had a login)
    result.pop("tempPassword", None)
    if outcome.get("fields"):
        result.setdefault("fields", outcome["fields"])
    email_only = status in service.EMAIL_STATUSES
    error = outcome.get("error")
    training = bool(result.get("trainingMentor"))  # topic 146: no Google account
    if email_only and training:
        action = action_log.ACT_MAILBOX_PROVISIONED
        what = f"Training mentor {result.get('email') or ''}: no email account made"
        if result.get("statusAdvanced"):
            what += f"; status moved to {service.STATUS_PROVISIONAL}"
    elif email_only:
        action = action_log.ACT_MAILBOX_PROVISIONED
        what = f"Email account {result.get('email') or ''}".strip()
        if result.get("statusAdvanced"):
            what += f" created; status moved to {service.STATUS_PROVISIONAL}"
        elif result.get("mailboxCreated"):
            what += " created"
        else:
            what += " confirmed"
    else:
        action = action_log.ACT_LOGIN_PROVISIONED
        what = f"CRM login {result.get('userName') or result.get('email') or ''}".strip()
        what += " linked" if result.get("reused") else " created"
        if training and not result.get("reused"):
            what += " for a training mentor; no welcome email sent"
    mailed = _password_mail_words(outcome, result)
    if mailed:
        what += f"; {mailed}"
    summary = f"{what}." if not error else f"{what}{_DID_NOT_COMPLETE}{error}"
    try:
        await action_log.record_action(
            client, app="Mentor Administration",
            category=action_log.CAT_PROVISIONING, action=action,
            parent_type=service.MENTOR_PROFILE, parent_id=mentor_id,
            summary=summary,
            actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
            details=result, outcome="Failed" if error else "Success",
        )
    except Exception as exc:  # noqa: BLE001 — history must never break the stream
        log.warning("could not record the provisioning action for %s: %s", mentor_id, exc)


def _password_mail_words(outcome: dict[str, Any], result: dict[str, Any]) -> str:
    """The action log's words for the emailed password (topic 149), never the
    password: from the done result, or from the step that ended the run."""
    src = result if "passwordEmailed" in result else (outcome.get("passwordMail") or {})
    if "passwordEmailed" not in src:
        return ""
    if src.get("passwordEmailed"):
        words = f"Temporary password emailed to {src.get('passwordEmailedTo') or ''}"
    else:
        words = f"Temporary password not emailed: {src.get('passwordNotEmailed') or ''}"
    return words.strip().rstrip(".")


# --- Send a new temporary password (topic 149, task 4) -------------------------
# Rulings TP1, TP2 and TP5. Behind TEMP_PASSWORD_EMAIL, read per request; off,
# both endpoints answer 404 and the page offers no Other Actions item. The
# Mentor Administration Team presses it, as it opens the page.

_NEW_PASSWORD_TITLE = "Send a new temporary password"
_NEW_PASSWORD_OFF = "Sending a new temporary password is not switched on for this chapter."


@router.get("/mentors/{mentor_id}/new-password")
async def new_password_check(mentor_id: str, request: Request) -> dict:
    """What the pop-up says before anything is done: where the password would
    go, and the mismatch line, or why it cannot be sent. Changes nothing."""
    settings = get_settings()
    user = _require_user(request)
    if not settings.temp_password_email:
        raise HTTPException(status_code=404, detail=_NEW_PASSWORD_OFF)
    client = client_for(settings, user)
    resolved = await _resolve_google(settings)
    try:
        chk = await service.check_new_temp_password(
            client, mentor_id, directory=resolved.directory, settings=settings)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not read the mentor")
    return {"title": _NEW_PASSWORD_TITLE, "canSend": chk.ok,
            "paragraphs": chk.paragraphs(), "email": chk.address or None,
            "recoveryEmail": chk.recovery_email, "mismatch": chk.mismatch}


@router.post("/mentors/{mentor_id}/new-password")
async def new_password_send(mentor_id: str, request: Request) -> dict:
    """Send a new temporary password: re-check, set it in Google, email it to
    Google's recovery email (Email 2). The answer is the pop-up foot's words,
    never the password. Every press is in the action history."""
    settings = get_settings()
    user = _require_user(request)
    if not settings.temp_password_email:
        raise HTTPException(status_code=404, detail=_NEW_PASSWORD_OFF)
    client = client_for(settings, user)
    resolved = await _resolve_google(settings)
    try:
        result = await service.send_new_temp_password(
            client, mentor_id, directory=resolved.directory, settings=settings)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not read the mentor")
    log_line = result.pop("logLine")
    log.info("new temporary password for mentor %s by %s: %s",
             mentor_id, user.get("userName", "?"), log_line)
    try:
        await action_log.record_action(
            client, app="Mentor Administration",
            category=action_log.CAT_PROVISIONING, action="Temporary Password Sent",
            parent_type=service.MENTOR_PROFILE, parent_id=mentor_id,
            summary=f"{log_line.rstrip('.')}.",
            actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
            details={"email": result.get("email"), "recoveryEmail": result.get("recoveryEmail"),
                     "passwordSet": result.get("passwordSet"), "sentTo": result.get("sentTo")},
            outcome="Success" if result.get("ok") else "Failed",
        )
    except Exception as exc:  # noqa: BLE001 — history never breaks the action
        log.warning("could not record the new temporary password for %s: %s", mentor_id, exc)
    return result


@router.post("/mentors/{mentor_id}/provision")
async def mentor_provision(mentor_id: str, request: Request) -> StreamingResponse:
    """Provision the mentor, streaming a status event per step (Server-Sent
    Events) to drive the live status window.

    **Which** of the two provisioning events runs is decided here, from the
    mentor's own status, so the state machine lives in one place and the frontend
    only has to ask (see ``service.STATUS_*``):

    * ``Accepted-Provisional`` → the Google Workspace account + the All Members
      group, then advance the record to ``Provisional``. No EspoCRM login.
    * ``Provisional`` → the same account steps as a recovery run (they should
      already have one), with no status write.
    * ``Approved`` / ``Active`` → the mailbox check plus the EspoCRM login.
    """
    settings = get_settings()
    user = _require_user(request)
    client = client_for(settings, user)
    factory = _provision_factory(settings)
    resolved = await _resolve_google(settings)
    # Topic 149: with TEMP_PASSWORD_EMAIL on, a new mailbox's password is
    # emailed and never streamed. Off: None, today's behaviour exactly.
    mailer = password_mail.mailer(settings) if settings.temp_password_email else None

    def _emit(event: dict) -> str:
        # Server-side record of the highest-privilege flow in the app (mailbox
        # + User creation) — previously the events went to the browser only.
        # step/status/message ONLY: the extras can carry the temp password.
        log.info(
            "provision %s (by %s): [%s/%s] %s",
            mentor_id, user["userName"],
            event.get("step"), event.get("status"), event.get("message", ""),
        )
        return _sse(event)

    async def stream():
        if factory is None:
            yield _emit(service._step(
                "login", "error",
                "Mentor provisioning is turned off on this server. An "
                "administrator must enable it (MENTOR_PROVISION_USERS + a service "
                "account).",
            ))
            return
        try:
            prof = await client.get(
                service.MENTOR_PROFILE, mentor_id,
                select="assignedUserId,assignedUsersIds,assignedUsersNames,mentorStatus,mentorType",
            )
        except EspoError as exc:
            yield _emit(service._step("login", "error", f"Could not read the mentor: {exc}"))
            return
        status = prof.get("mentorStatus")
        who = service.person_word(prof)  # a member is never called a mentor
        email_only = status in service.EMAIL_STATUSES
        first_step = "mailbox" if email_only else "login"

        if not email_only:
            # Idempotency: skip a mentor who already has a login, and refuse one at
            # neither kind of provisioning status.
            if service.assigned_user_id(prof):
                yield _emit(service._step("login", "done", f"This {who} already has an EspoCRM login — nothing to provision."))
                yield _emit({"step": "done", "status": "done", "message": "No provisioning needed", "result": {"skipped": True}})
                return
            if status not in service.LOGIN_STATUSES:
                yield _emit(service._step(
                    "login", "error",
                    f"This {who}'s status doesn't call for provisioning. An email "
                    "account is created at Accepted-Provisional, and a CRM login "
                    "when they are Approved or Active.",
                ))
                return
        try:
            admin_client = await factory()
        except Exception as exc:  # admin service-account login failed
            yield _emit(service._step(first_step, "error", f"Could not sign in the provisioning service account: {exc}"))
            return

        outcome: dict[str, Any] = {}
        try:
            if email_only:
                events = service.provision_mentor_email_steps(
                    client, mentor_id,
                    admin_client=admin_client,
                    directory=resolved.directory,
                    create_mailbox=resolved.create_enabled,
                    members_group=resolved.members_group,
                    # Nothing to advance for a mentor already at Provisional: that
                    # is the recovery run for a missing account, not the event.
                    advance_status=(status == service.STATUS_ACCEPTED_PROVISIONAL),
                    password_mail=mailer,
                )
            else:
                events = service.provision_mentor_user_steps(
                    admin_client, client, mentor_id,
                    team_name=settings.mentor_team_name,
                    directory=resolved.directory,
                    create_mailbox=resolved.create_enabled,
                    members_group=resolved.members_group,
                    password_mail=mailer,
                    **_registration(settings),
                )
            async for event in events:
                # Remember the shape of the run for the action log: the final
                # result, and the first error if it ended in one.
                if event.get("step") == "done":
                    outcome["result"] = event.get("result") or {}
                elif event.get("status") == "error":
                    outcome.setdefault("error", event.get("message"))
                    if event.get("fields"):  # teams added before the run failed (#130)
                        outcome["fields"] = event["fields"]
                if "passwordEmailed" in event:  # topic 149: where it went, never the password
                    outcome["passwordMail"] = {
                        k: event[k] for k in
                        ("passwordEmailed", "passwordEmailedTo", "passwordNotEmailed")
                        if k in event
                    }
                yield _emit(event)
        except Exception as exc:  # never leak a raw 500 into the stream
            outcome.setdefault("error", str(exc))
            yield _emit(service._step(first_step, "error", f"Provisioning failed: {exc}"))

        # Action history. This is the app writing to the CRM on its own behalf —
        # it creates a Google account and (at Accepted-Provisional) CHANGES THE
        # MENTOR'S STATUS, and EspoCRM's own history can't tell an app write from
        # a hand edit. Best-effort, and never touches the stream the user sees.
        await _log_provision(client, user, mentor_id, status, outcome)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


# --- Email Setup (admin-only): configure the Google Workspace integration ---

@router.get("/setup/google")
async def google_setup_get(request: Request) -> dict:
    """Current Google-Workspace config status (never the private key)."""
    _require_admin(request)
    settings = get_settings()
    store = make_app_config_store(settings)
    if store is None:
        # No DB + encryption key: the in-app store is unavailable; report whether
        # the env-var fallback is configured so the UI can explain the options.
        return {
            "available": False,
            "reason": "Set DATABASE_URL and APP_ENCRYPTION_KEY to configure Google from here.",
            "envConfigured": bool(settings.google_service_account_json and settings.google_delegated_admin),
        }
    try:
        cfg = await store.get_google_config()
        meta = await store.get_meta("google_workspace")
    finally:
        await store.dispose()
    cfg = cfg or {}
    stored = bool(cfg.get("service_account_json") and cfg.get("delegated_admin"))
    return {
        "available": True,
        "configured": stored,
        # Nothing stored here, yet provisioning has a connection: the one from
        # System Settings (resolve_google_directory's fallback). The screen
        # says so instead of "Not configured yet" (#118).
        "fromSystemSettings": (not stored) and _settings_directory(settings) is not None,
        "delegatedAdmin": cfg.get("delegated_admin", ""),
        "directoryCheck": bool(cfg.get("directory_check", True)),
        "createMailbox": bool(cfg.get("create_mailbox", False)),
        "membersGroup": cfg.get("members_group", ""),
        "updatedAt": (meta or {}).get("updatedAt"),
    }


def _settings_directory(settings: Settings):
    """The connection System Settings supplies (the GOOGLE_* values with the
    directory check on), or None. The one provisioning uses when Email Setup
    stores nothing."""
    from core.google_directory import GoogleDirectory

    return GoogleDirectory.from_settings(settings)


def _validate_service_account(raw: str) -> dict:
    try:
        info = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as exc:
        raise HTTPException(status_code=400, detail=f"Service-account JSON is not valid JSON: {exc}")
    if not isinstance(info, dict) or info.get("type") != "service_account":
        raise HTTPException(status_code=400, detail="That does not look like a Google service-account key (expected a JSON object with \"type\": \"service_account\").")
    return info


def _build_google_payload(body: GoogleSetupIn, existing: dict) -> dict:
    raw = body.service_account_json.strip()
    if raw:
        _validate_service_account(raw)
    else:
        raw = (existing or {}).get("service_account_json", "")
        if not raw:
            raise HTTPException(status_code=400, detail="Paste the service-account JSON key (none is stored yet).")
    if not body.delegated_admin.strip():
        raise HTTPException(status_code=400, detail="A delegated Workspace admin email is required.")
    return {
        "service_account_json": raw,
        "delegated_admin": body.delegated_admin.strip(),
        "directory_check": body.directory_check,
        "create_mailbox": body.create_mailbox,
        "members_group": body.members_group.strip(),
    }


@router.put("/setup/google")
async def google_setup_put(body: GoogleSetupIn, request: Request) -> dict:
    _require_admin(request)
    store = make_app_config_store(get_settings())
    if store is None:
        raise HTTPException(status_code=503, detail="In-app Google setup is unavailable (set DATABASE_URL and APP_ENCRYPTION_KEY).")
    try:
        existing = await store.get_google_config() or {}
        payload = _build_google_payload(body, existing)
        await store.set_google_config(payload)
    finally:
        await store.dispose()
    return {
        "status": "saved",
        "createMailbox": payload["create_mailbox"],
        "directoryCheck": payload["directory_check"],
        "membersGroup": payload["members_group"],
    }


@router.post("/setup/google/test")
async def google_setup_test(body: GoogleSetupIn, request: Request) -> dict:
    """Verify the configured credentials by looking up the delegated admin's own
    mailbox — a successful EXISTS proves auth + the read scope + delegation."""
    _require_admin(request)
    settings = get_settings()
    store = make_app_config_store(settings)
    existing: dict = {}
    if store is not None:
        try:
            existing = await store.get_google_config() or {}
        finally:
            await store.dispose()
    # Use the submitted values if present, else what's stored.
    raw = body.service_account_json.strip() or existing.get("service_account_json", "")
    admin = body.delegated_admin.strip() or existing.get("delegated_admin", "")
    from core.google_directory import GoogleDirectory, MailboxStatus

    # Nothing typed and nothing stored here: test the connection actually in
    # use, the one from System Settings, when there is one (#118).
    from_settings = None
    if not body.service_account_json.strip() and not existing.get("service_account_json"):
        from_settings = _settings_directory(settings)
    if from_settings is not None:
        directory, admin = from_settings, settings.google_delegated_admin
    else:
        if not raw or not admin:
            raise HTTPException(status_code=400, detail="Provide (or save) a service-account JSON and a delegated admin email first.")
        _validate_service_account(raw)
        directory = GoogleDirectory.from_config(
            {"service_account_json": raw, "delegated_admin": admin}, settings.request_timeout_seconds
        )
    if directory is None:
        raise HTTPException(status_code=400, detail="Could not build a Google client from the provided values.")
    status = await directory.mailbox_status(admin)
    if status is MailboxStatus.EXISTS and from_settings is not None:
        return {"ok": True, "message": f"The connection from System Settings works: connected to Google Workspace and found {admin}."}
    if status is MailboxStatus.EXISTS:
        return {"ok": True, "message": f"Connected to Google Workspace and found {admin}."}
    if status is MailboxStatus.MISSING:
        return {"ok": True, "message": f"Authenticated, but {admin} was not found — double-check the delegated admin address."}
    return {"ok": False, "message": "Could not authenticate. Check the service-account key, that the Admin SDK API is enabled, and that domain-wide delegation is authorized for the Directory scopes."}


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
