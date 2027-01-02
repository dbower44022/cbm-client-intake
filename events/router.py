"""Event Administration — the staff app at ``/events`` (Phase 5).

Uses the shared staff session (sign in once at the portal ``/``), gated per
request on ``EVENTS_ALLOWED_TEAMS`` (Marketing Admin Team by default; admins
always pass). Everything runs **as the signed-in user**, so EspoCRM enforces
their ACL and records them as the modifier — except Zoom, which has one shared
account.

What it does: create and edit events, provision the Zoom webinar, manage the
registrant list, run door check-in for in-person events, and publish the
recording. The public website reads the same records through
``events/public.py``.

Every mutation is recorded through the standard action-log path, so event
administration leaves the same audit trail as the rest of the system.
"""

from __future__ import annotations
from core.branding import abbr

import logging
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from assignments.auth import current_user, is_member, team_requirement
from assignments.espo_user import client_for
from core.action_log import CAT_COMMUNICATION, CAT_RECORD_EDIT, CAT_STATUS, record_action
from core import history
from core.admin_client import admin_client_factory
from core.config import get_settings
from core.espo import EspoError, forbidden_hint, is_forbidden, validation_failure

from . import cancel as cancel_mod
from . import config as cfg
from . import hosting
from . import notify
from . import reporting
from . import service
from . import visibility
from .zoom_sync import adopt_existing_webinar, sync_event_webinar
from campaigns import promote as promote_mod
from campaigns.service import CampaignError

log = logging.getLogger("cbm_intake.events")

api_router = APIRouter(prefix="/events/api", tags=["events-admin"])

APP_EVENTS = "Event Administration"


def _require_user(request: Request) -> dict:
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    settings = get_settings()
    teams = settings.events_allowed_teams_list
    if not is_member(user, teams):
        raise HTTPException(
            status_code=403,
            detail=(
                "Your account is not authorized to use Event Administration "
                f"(requires {team_requirement(teams)})."
            ),
        )
    return user


def _crm_failure(exc: EspoError, what: str) -> HTTPException:
    """Turn a CRM error into something a staff member can act on.

    A 403 names the exact grant that is missing (``forbidden_hint``) rather
    than surfacing as an opaque 502 — the lesson from the funder-list and
    session-tool 403s.
    """
    log.warning("events %s failed: %s", what, exc)
    if is_forbidden(exc):
        raise HTTPException(
            status_code=403,
            detail=forbidden_hint(exc)
            or f"Your CRM role does not allow that — ask {abbr()} staff to grant it.",
        )
    # A rejected FIELD is the user's to fix, not an outage. Mapping it to 502
    # told them the CRM was unavailable, which is wrong and leaves them nothing
    # to do — seen live on 2026-09-14 publishing an imported recording.
    invalid = validation_failure(exc)
    if invalid:
        for f in cfg.EVENT_FIELDS:   # the form's own word, never the CRM's name
            invalid = invalid.replace(f"\u201c{f.name}\u201d", f"\u201c{f.label}\u201d")
        raise HTTPException(status_code=400, detail=invalid)
    raise HTTPException(
        status_code=502,
        detail=f"The CRM could not complete this request ({what}).",
    )


async def _actor(request: Request):
    """The signed-in user plus a CRM client acting AS them, so EspoCRM enforces
    their ACL and records them as the modifier."""
    user = _require_user(request)
    return user, client_for(get_settings(), user)


# --- payloads --------------------------------------------------------------


class EventIn(BaseModel):
    changes: dict[str, Any] = {}


class RecordingIn(BaseModel):
    url: str = ""


class CancelIn(BaseModel):
    reason: str = ""


class SponsorsIn(BaseModel):
    """``{link name: [record ids]}`` — the exact set each picker should hold."""
    links: dict[str, list[str]] = {}


class GraphicIn(BaseModel):
    filename: str = ""
    contentType: str = ""
    dataBase64: str = ""


class PresenterAddIn(BaseModel):
    """Either an existing Contact (``contactId``) or a new person."""
    contactId: str = ""
    firstName: str = ""
    lastName: str = ""
    email: str = ""
    title: str = ""
    company: str = ""


class PresenterIn(BaseModel):
    changes: dict[str, Any] = {}


class PresenterOrderIn(BaseModel):
    ids: list[str] = []


class WebinarIn(BaseModel):
    webinarId: str = ""


class AttendanceIn(BaseModel):
    status: str
    minutes: Optional[int] = None


class RegistrantIn(BaseModel):
    firstName: str
    lastName: str = ""
    email: str = ""
    phone: str = ""
    walkIn: bool = False


# --- session + reference data ---------------------------------------------


@api_router.get("/session")
async def session(request: Request) -> dict[str, Any]:
    user = _require_user(request)
    settings = get_settings()
    return {
        "userName": user.get("userName"),
        "name": user.get("name"),
        "crmUrl": settings.espo_base_url,
        "zoomEnabled": settings.zoom_active,
        "zoomMeetingsEnabled": settings.zoom_meetings_active,
        "publicBaseUrl": settings.events_public_base_url,
        "websiteLive": settings.events_public_api,
        # M10: the Promote button and the Campaigns tab (ruling 97).
        "promote": promote_mod.is_on(settings),
        # The History tab (mentor login integrity step 5b, plan § 4.5).
        "historyEnabled": history.history_on(settings),
        # Feedback surveys (phases 8 and 9): the event's Feedback tab.
        "feedbackEnabled": settings.feedback_surveys,
        # Cancel event in Other actions (prds/events/event-cancellation-plan.md).
        "cancelEnabled": cancel_mod.is_on(settings),
    }


@api_router.get("/events/{event_id}/history")
async def event_history(event_id: str, request: Request) -> dict[str, Any]:
    """The event's History tab: its action history merged with the CRM's own
    notes. The signed-in person's own read of the event gates it."""
    user, client = await _actor(request)
    if not history.history_on():
        raise HTTPException(status_code=404, detail="The History tab is not switched on.")
    try:
        return await history.record_history(client, cfg.EVENT, event_id, viewer=user)
    except EspoError as exc:
        raise _crm_failure(exc, "load the event's history") from exc


@api_router.get("/fields")
async def fields(request: Request) -> dict[str, Any]:
    _, client = await _actor(request)
    settings_now = get_settings()
    try:
        available = await service.live_event_fields(client)
        options = await service.field_options(client)
        labels = await service.option_labels(client)
        required = await service.required_fields(client)
        # Phase B: the partner / funder pickers. Feature-detected per load, so
        # a CRM without the partner link shows no Partners picker; a role that
        # may not list the far entity gets ``options: null`` and a read-only
        # control that says so, never an empty list.
        links = []
        for link in await service.live_sponsor_links(client):
            links.append({
                "name": link.name, "label": link.label, "entity": link.entity,
                "group": cfg.SPONSOR_GROUP,
                "options": await service.sponsor_options(client, link),
            })
    except EspoError as exc:
        raise _crm_failure(exc, "read the event field options") from exc
    presenters_on = settings_now.event_presenters_active
    return {
        "links": links,
        # F4. ``enabled`` is the switch; ``available`` is whether this CRM has
        # the record type. The editor renders the group when enabled, and an
        # explanatory line instead of controls when the CRM lacks it.
        "presenters": {
            "enabled": presenters_on,
            "available": presenters_on and await service.presenters_available(client),
        },
        "fields": [
            {
                "name": f.name, "label": f.label, "type": f.type,
                "group": f.group, "big": f.big, "help": f.help,
                "appManaged": f.app_managed, "hidden": f.hidden,
                "required": f.name == "name" or f.name in required,
                # Each a list of {field, values}: showWhen when ALL hold,
                # editableWhen when ANY does. None when the field has none.
                "showWhen": [
                    {"field": name, "values": list(values)}
                    for name, values in cfg.rules_of(f.show_when)
                ] or None,
                # Other platform unlocks the Join URL only while its switch
                # is on (EH3); the server applies the same rule.
                "editableWhen": [
                    {"field": name, "values": [
                        v for v in values
                        if v != cfg.HOSTED_OTHER or settings_now.events_other_platform]}
                    for name, values in cfg.rules_of(f.editable_when)
                ] or None,
            }
            # F2/F3 fields appear only once the CRM has them (feature-detected).
            for f in service.editor_fields(available)
        ],
        "options": options,
        # The hosting method's labels are the application's, with the
        # not-set-up reason on a method whose integration is off (EH4).
        "optionLabels": {**labels, cfg.HOSTED_BY_FIELD: hosting.option_labels(settings_now)},
        # EH4/EH5: each method's explanation and readiness, and the defaults.
        "hosting": hosting.methods_payload(settings_now),
        "chapterKey": get_settings().chapter_key,
    }


# --- events ----------------------------------------------------------------


@api_router.get("/events")
async def list_events(request: Request, status: str = "") -> dict[str, Any]:
    _, client = await _actor(request)
    try:
        rows = await service.list_events(client, status=status or None)
        # Batched: one query per 100 events, not one per event (the grid lists
        # them all, so the naive loop was ~100 round-trips and a blank page).
        counts = await service.summaries_for(client, rows)
    except EspoError as exc:
        raise _crm_failure(exc, "list events") from exc
    return {
        "events": [
            {
                **service.public_event(row),
                "publishToWebsite": visibility.is_ticked(row),
                "state": visibility.staff_state(row),
                "summary_counts": counts.get(row["id"], {}),
            }
            for row in rows
        ]
    }


@api_router.get("/events/{event_id}")
async def get_event(event_id: str, request: Request) -> dict[str, Any]:
    _, client = await _actor(request)
    try:
        raw = await client.get(cfg.EVENT, event_id, select=cfg.PUBLIC_SELECT)
        if not raw:
            raise HTTPException(status_code=404, detail="Event not found.")
        registrations = await service.list_registrations(client, event_id)
        counts = service.summarise(registrations, raw.get("venueCapacity"))
        sponsors = await service.event_sponsors(
            client, event_id, await service.live_sponsor_links(client)
        )
        presenters = await _staff_presenters(client, event_id)
    except EspoError as exc:
        raise _crm_failure(exc, "read the event") from exc
    settings = get_settings()
    return {
        "sponsors": sponsors,
        # F4: None when the feature is off or the CRM lacks it (the editor tells
        # "unavailable" from "none" by it), else the entries in order.
        "presenters": presenters,
        "event": {
            **service.public_event_detail(
                raw, base_url=settings.events_public_base_url
            ),
            "raw": raw,
            # What the empty-audience carry-over rule reads, so the editor never
            # shows a blank where the record has an effective value.
            "visibility": {
                "audience": visibility.effective_audience(raw),
                "state": visibility.staff_state(raw),
                # D3-3: the Registrants and Follow-up tabs say registrations
                # are taken on the host's site.
                "outsideHost": visibility.hosted_outside(raw),
                # The event's hosting method as it counts, and the Zoom
                # product behind it, for the Zoom button's words (EH6).
                "hosting": {
                    "method": hosting.method(raw),
                    "label": hosting.label(hosting.method(raw))
                    if hosting.method(raw) in hosting.LABELS else "",
                    "product": hosting.zoom_product(raw)
                    or (hosting.stored_product(raw)
                        if (raw.get("zoomWebinarId") or "").strip() else ""),
                    "ready": hosting.ready(hosting.method(raw), settings)
                    if hosting.zoom_product(raw) else True,
                },
            },
        },
        "counts": counts,
        "registrations": registrations,
    }


@api_router.post("/events")
async def create_event(payload: EventIn, request: Request) -> dict[str, Any]:
    user, client = await _actor(request)
    try:
        event = await service.create_event(
            client, payload.changes, chapter_key=get_settings().chapter_key
        )
    except service.EventError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except EspoError as exc:
        raise _crm_failure(exc, "create the event") from exc
    await record_action(
        client, app=APP_EVENTS, category=CAT_RECORD_EDIT, action="Event Created",
        parent_type=cfg.EVENT, parent_id=event["id"],
        summary=f"Created the event \"{event.get('name')}\"",
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
    )
    return {"event": service.public_event_detail(event), "raw": event,
            "warnings": await _save_warnings(client, event)}


async def _save_warnings(client: Any, event: dict[str, Any]) -> list[str]:
    """Every warning a save reports: visibility's, the hosting method's (not
    set up, the hybrid capacity), and the Zoom overlap (EH6). Never blocking."""
    settings = get_settings()
    return (visibility.save_warnings(event) + hosting.warnings(event, settings)
            + await service.overlap_warnings(client, event, settings))


@api_router.post("/events/check")
async def check_new_event(payload: EventIn, request: Request) -> dict[str, Any]:
    """The check before creating an event: refusal, warnings, and what its
    publishing would create in Zoom, in words (EH6). Writes nothing."""
    _, client = await _actor(request)
    try:
        return await service.check_event(client, None, payload.changes,
                                         settings=get_settings())
    except EspoError as exc:
        raise _crm_failure(exc, "check the event") from exc


@api_router.post("/events/{event_id}/check")
async def check_event(event_id: str, payload: EventIn, request: Request,
                      force: bool = False) -> dict[str, Any]:
    """The check before saving an event (or, with ``force``, before the Zoom
    button): the same answers as for a new one. Writes nothing."""
    _, client = await _actor(request)
    try:
        return await service.check_event(client, event_id, payload.changes,
                                         settings=get_settings(), force=force)
    except EspoError as exc:
        raise _crm_failure(exc, "check the event") from exc


@api_router.put("/events/{event_id}")
async def update_event(
    event_id: str, payload: EventIn, request: Request
) -> dict[str, Any]:
    user, client = await _actor(request)
    settings = get_settings()
    try:
        # A copy, so "before" still says what it said once the save is done.
        before = dict(await client.get(cfg.EVENT, event_id, select=cfg.PUBLIC_SELECT) or {})
        event = await service.update_event(
            client, event_id, payload.changes, chapter_key=settings.chapter_key
        )
    except service.EventError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except EspoError as exc:
        raise _crm_failure(exc, "save the event") from exc

    # Zoom reconciles itself from the SAVED state — best-effort, so a Zoom
    # outage can never undo an event save.
    zoom = await sync_event_webinar(settings, client, event, previous=before)

    changed = sorted(payload.changes.keys())
    # Old and new values (Q5.4): the record as read before the save and as
    # the save returned it — before Zoom's own writes, which are not the
    # person's. The form sends every field; only what moved is recorded.
    moved = history.field_details(before or {}, event or {}, changed)
    await record_action(
        client, app=APP_EVENTS, category=CAT_RECORD_EDIT, action="Event Updated",
        parent_type=cfg.EVENT, parent_id=event_id,
        summary=f"Updated {', '.join(changed) or 'the event'}",
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
        details={"fields": moved, "zoom": zoom.get("action")},
    )
    return {"event": service.public_event_detail(event), "raw": event, "zoom": zoom,
            "warnings": await _save_warnings(client, event)}


@api_router.put("/events/{event_id}/sponsors")
async def set_sponsors(
    event_id: str, payload: SponsorsIn, request: Request
) -> dict[str, Any]:
    """Phase B — the exact set of partners and funders on an event.

    Its own endpoint, not a field on the generic PUT, for the same reason the
    graphic has one: these are relationships, and a ``*Ids`` value riding the
    record update is silently ignored by EspoCRM. Written as the user, with a
    foreign-record denial retried as the provisioning admin (the Marketing
    Admin Role reads partner and funder profiles, it does not edit them).
    """
    user, client = await _actor(request)
    settings = get_settings()
    try:
        links = await service.live_sponsor_links(client)
        changes = await service.set_event_sponsors(
            client, event_id, payload.links, links=links,
            admin_factory=admin_client_factory(settings),
        )
        sponsors = await service.event_sponsors(client, event_id, links)
    except EspoError as exc:
        raise _crm_failure(exc, "save the event's partners and funders") from exc
    touched = {k: v for k, v in changes.items() if v["added"] or v["removed"]}
    if touched:
        await record_action(
            client, app=APP_EVENTS, category=CAT_RECORD_EDIT,
            action="Event Sponsors Updated",
            parent_type=cfg.EVENT, parent_id=event_id,
            summary="Updated " + ", ".join(
                f"{name} (+{v['added']}/-{v['removed']})" for name, v in touched.items()
            ),
            actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
            details={"links": touched},
        )
    return {"sponsors": sponsors, "changes": changes}


@api_router.get("/events/{event_id}/cancel")
async def cancel_preview(event_id: str, request: Request) -> dict[str, Any]:
    """What Cancel event would do, for its pop-up: the date, who would be
    told, and a refusal in words when it may not be cancelled. Writes nothing."""
    _, client = await _actor(request)
    settings = get_settings()
    if not cancel_mod.is_on(settings):
        raise HTTPException(status_code=404, detail="Cancelling an event is not switched on.")
    try:
        event = await client.get(cfg.EVENT, event_id, select=cfg.PUBLIC_SELECT)
        registrations = await service.list_registrations(client, event_id) if event else []
    except EspoError as exc:
        raise _crm_failure(exc, "read the event") from exc
    from . import confirm
    return {
        "refusal": cancel_mod.refusal(event),
        "name": (event or {}).get("name") or "",
        "when": confirm.when_text(event) if event else "",
        "counts": cancel_mod.counts(registrations),
        "zoom": bool(((event or {}).get("zoomWebinarId") or "").strip()),
        "emailReady": notify.notify_active(settings),
    }


@api_router.post("/events/{event_id}/cancel")
async def cancel_event(event_id: str, payload: CancelIn, request: Request) -> dict[str, Any]:
    """Cancel the event (rulings C1, C2): status, Zoom without its email, our
    EventCancelled email to every registrant. Cannot be undone."""
    user, client = await _actor(request)
    settings = get_settings()
    if not cancel_mod.is_on(settings):
        raise HTTPException(status_code=404, detail="Cancelling an event is not switched on.")
    try:
        result = await cancel_mod.cancel_event(settings, client, event_id,
                                               reason=payload.reason)
    except cancel_mod.CancelRefused as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except EspoError as exc:
        raise _crm_failure(exc, "cancel the event") from exc
    emails = result["emails"]
    await record_action(
        client, app=APP_EVENTS, category=CAT_STATUS, action="Event Cancelled",
        parent_type=cfg.EVENT, parent_id=event_id,
        summary=(f"Cancelled the event; {emails['sent']} registrant(s) emailed"
                 + (f", {emails['failed']} not" if emails["failed"] else "")),
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
        details={"fields": {"status": {"from": result["before"], "to": result["status"]}},
                 "reason": payload.reason.strip(), "counts": result["counts"],
                 "zoom": result["zoom"].get("action"), "emailsSent": emails["sent"],
                 "emailsFailed": emails["failed"]},
    )
    event = result.pop("event")
    return {**result, "raw": event}


@api_router.post("/events/{event_id}/zoom")
async def sync_zoom(event_id: str, request: Request) -> dict[str, Any]:
    """The explicit 'Create / sync Zoom webinar' action (EV-54).

    ``force`` is on: staff sometimes want the webinar (and its registration
    URL) before the event goes on the website.
    """
    user, client = await _actor(request)
    settings = get_settings()
    try:
        event = await client.get(cfg.EVENT, event_id, select=cfg.PUBLIC_SELECT)
    except EspoError as exc:
        raise _crm_failure(exc, "read the event") from exc
    result = await sync_event_webinar(settings, client, event, force=True)
    if result.get("ok"):
        await record_action(
            client, app=APP_EVENTS, category=CAT_STATUS, action="Zoom Webinar Synced",
            parent_type=cfg.EVENT, parent_id=event_id,
            summary=(f"Zoom {'meeting' if result.get('product') == 'meeting' else 'webinar'} "
                     f"{result.get('action')}"),
            actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
            details=result,
        )
    return {"zoom": result, "raw": event}


@api_router.post("/events/{event_id}/zoom/link")
async def link_zoom(
    event_id: str, payload: WebinarIn, request: Request
) -> dict[str, Any]:
    """Adopt a webinar created directly in Zoom (EV-23)."""
    user, client = await _actor(request)
    settings = get_settings()
    try:
        event = await client.get(cfg.EVENT, event_id, select=cfg.PUBLIC_SELECT)
    except EspoError as exc:
        raise _crm_failure(exc, "read the event") from exc
    result = await adopt_existing_webinar(settings, client, event, payload.webinarId)
    if not result.get("ok"):
        raise HTTPException(
            status_code=400,
            detail=result.get("error") or result.get("reason")
            or "That webinar could not be linked.",
        )
    await record_action(
        client, app=APP_EVENTS, category=CAT_STATUS, action="Zoom Webinar Linked",
        parent_type=cfg.EVENT, parent_id=event_id,
        summary=f"Linked Zoom webinar {result.get('webinarId')}",
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
    )
    return {"zoom": result, "raw": event}


@api_router.post("/events/{event_id}/recording")
async def set_recording(
    event_id: str, payload: RecordingIn, request: Request
) -> dict[str, Any]:
    user, client = await _actor(request)
    try:
        event = await service.set_recording(client, event_id, payload.url)
    except service.EventError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except EspoError as exc:
        raise _crm_failure(exc, "save the recording link") from exc
    await record_action(
        client, app=APP_EVENTS, category=CAT_RECORD_EDIT, action="Recording Published",
        parent_type=cfg.EVENT, parent_id=event_id,
        summary="Added the recording link" if payload.url else "Removed the recording link",
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
    )
    return {"event": service.public_event_detail(event), "raw": event}


# --- follow-up email (Phase 6b, EV-64) -------------------------------------


class FollowUpIn(BaseModel):
    kind: str
    preview: bool = True


@api_router.get("/followups")
async def followup_catalogue(request: Request) -> dict[str, Any]:
    """What can be sent, and whether the stack is configured to send it."""
    _require_user(request)
    settings = get_settings()
    from . import confirm
    return {
        # Feedback surveys on: the Survey card sends the feedback survey.
        "feedbackSurveys": settings.feedback_surveys,
        "kinds": notify.catalogue(),
        "enabled": notify.notify_active(settings),
        "remindersAutomatic": settings.events_reminders,
        # D3: the registrant's own emails ride a switch of their own; the tab
        # says whether they are on, and names their templates.
        "confirmations": {"enabled": confirm.active(settings), "kinds": confirm.catalogue()},
    }


@api_router.post("/events/{event_id}/followups")
async def send_followup(
    event_id: str, payload: FollowUpIn, request: Request
) -> dict[str, Any]:
    """Preview or send one follow-up for one event.

    Preview is the default: `preview: false` is what actually sends, so a
    mis-scripted call cannot email the roster by accident.
    """
    user, client = await _actor(request)
    follow_up = notify.BY_KIND.get(payload.kind)
    if follow_up is None:
        raise HTTPException(status_code=404, detail=f"Unknown follow-up {payload.kind!r}.")
    try:
        event = await client.get(cfg.EVENT, event_id, select=cfg.PUBLIC_SELECT)
        if not event:
            raise HTTPException(status_code=404, detail="Event not found.")
        settings = get_settings()
        if follow_up.kind == notify.KIND_SURVEY and settings.feedback_surveys:
            # Feedback surveys (phases 8 and 9, decision 3): the Survey card
            # sends each attendee their own feedback link, from the shared
            # mailbox, in place of the EventSurvey template.
            from feedback import event_send as fb_event
            from feedback import runtime as fb_runtime
            from feedback.purpose import surveys as fb_surveys

            result = await fb_event.follow_up_survey(
                settings, client, event,
                store=fb_runtime.feedback_store(settings),
                survey_store=getattr(request.app.state, "survey_store", None)
                or fb_runtime.survey_store(settings),
                surveys=fb_surveys() or {},
                registrations=await service.list_registrations(client, event_id),
                dry_run=payload.preview, created_by=user.get("userName") or "",
                record_sent=notify.record_sent)
        else:
            result = await notify.send_follow_up(
                settings, client, event, follow_up, dry_run=payload.preview
            )
    except EspoError as exc:
        raise _crm_failure(exc, "send the follow-up") from exc
    if not payload.preview and result.get("sent"):
        await record_action(
            client, app=APP_EVENTS, category=CAT_COMMUNICATION,
            action="Event Follow-up Sent",
            parent_type=cfg.EVENT, parent_id=event_id,
            summary=f"Sent the {follow_up.kind} follow-up to {result['sent']} registrant(s)",
            actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
        )
    return result


# --- feedback (feedback surveys, phases 8 and 9; decisions 3 and 4) --------
# The event's responses, read as the staff member (the Marketing Admin Role
# reads every response, decision 1), one response's answers, and Mark
# follow-up done. 404 while FEEDBACK_SURVEYS is off.


class FeedbackDoneIn(BaseModel):
    note: str = ""


def _feedback_on() -> None:
    if not get_settings().feedback_surveys:
        raise HTTPException(status_code=404, detail="Not found.")


@api_router.get("/events/{event_id}/feedback")
async def event_feedback(event_id: str, request: Request) -> dict[str, Any]:
    from feedback import service as fb_service
    from feedback import views as fb_views

    _feedback_on()
    _, client = await _actor(request)
    if not await fb_service.entity_available(client):
        return {"available": False, "reason": fb_views.UNAVAILABLE}
    try:
        return {"available": True,
                "responses": await fb_views.list_responses(client, "eventId", event_id)}
    except EspoError as exc:
        raise _crm_failure(exc, "load the feedback") from exc


@api_router.get("/feedback/{response_id}")
async def event_feedback_detail(response_id: str, request: Request) -> dict[str, Any]:
    from feedback import views as fb_views

    _feedback_on()
    _, client = await _actor(request)
    try:
        return await fb_views.detail(client, response_id)
    except EspoError as exc:
        raise _crm_failure(exc, "load the response") from exc


@api_router.post("/feedback/{response_id}/done")
async def event_feedback_done(response_id: str, payload: FeedbackDoneIn,
                              request: Request) -> dict[str, Any]:
    from feedback import views as fb_views

    _feedback_on()
    user, client = await _actor(request)
    try:
        result = await fb_views.mark_done(client, response_id, payload.note)
    except fb_views.FollowUpError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except EspoError as exc:
        raise _crm_failure(exc, "mark the follow-up done") from exc
    await record_action(
        client, app=APP_EVENTS, category=CAT_RECORD_EDIT, action="Feedback Follow-up Done",
        parent_type=result["parentType"], parent_id=result["parentId"],
        summary=f"Follow-up done on {result['name'] or 'a feedback response'}.",
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
        details={"responseId": response_id, "fields": result["fields"]},
    )
    return {"response": result["response"]}


# --- reporting (Phase 6c) --------------------------------------------------


@api_router.get("/reports/program")
async def program_report(
    request: Request, start: str = "", end: str = ""
) -> dict[str, Any]:
    """EV-74 — events held, unique attendees, repeat rate for a period."""
    _, client = await _actor(request)
    try:
        return await reporting.program_totals(client, start=start, end=end)
    except EspoError as exc:
        raise _crm_failure(exc, "build the programme report") from exc


@api_router.get("/reports/conversion")
async def conversion_report(
    request: Request, start: str = "", end: str = ""
) -> dict[str, Any]:
    """EV-73 — attendees who became clients AFTER their first attended event."""
    _, client = await _actor(request)
    try:
        return await reporting.conversion_report(client, start=start, end=end)
    except EspoError as exc:
        raise _crm_failure(exc, "build the conversion report") from exc


@api_router.get("/contacts/{contact_id}/events")
async def contact_events(contact_id: str, request: Request) -> dict[str, Any]:
    """EV-71 — one person's event history."""
    _, client = await _actor(request)
    try:
        return {"events": await reporting.contact_history(client, contact_id)}
    except EspoError as exc:
        raise _crm_failure(exc, "read the contact's event history") from exc


# --- event graphic ---------------------------------------------------------
#
# A file field can't ride the generic field PUT, and the browser can't reach
# EspoCRM, so upload and display each get their own endpoint. Display proxies
# the attachment through the app exactly as the mentor photo does.


@api_router.post("/events/{event_id}/graphic")
async def upload_graphic(
    event_id: str, payload: GraphicIn, request: Request
) -> dict[str, Any]:
    user, client = await _actor(request)
    try:
        event = await service.set_event_graphic(
            client, event_id,
            filename=payload.filename,
            content_type=payload.contentType,
            data_base64=payload.dataBase64,
        )
    except service.EventError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except EspoError as exc:
        raise _crm_failure(exc, "save the event graphic") from exc
    await record_action(
        client, app=APP_EVENTS, category=CAT_RECORD_EDIT, action="Event Graphic Updated",
        parent_type=cfg.EVENT, parent_id=event_id,
        summary="Uploaded the website graphic",
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
    )
    return {"event": service.public_event_detail(event), "raw": event}


@api_router.delete("/events/{event_id}/graphic")
async def delete_graphic(event_id: str, request: Request) -> dict[str, Any]:
    user, client = await _actor(request)
    try:
        event = await service.clear_event_graphic(client, event_id)
    except EspoError as exc:
        raise _crm_failure(exc, "remove the event graphic") from exc
    await record_action(
        client, app=APP_EVENTS, category=CAT_RECORD_EDIT, action="Event Graphic Updated",
        parent_type=cfg.EVENT, parent_id=event_id,
        summary="Removed the website graphic",
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
    )
    return {"event": service.public_event_detail(event), "raw": event}


@api_router.get("/events/{event_id}/graphic")
async def get_graphic(event_id: str, request: Request) -> Response:
    """The staff-side preview. Authenticated, so it works for an unpublished
    event — unlike the public route, which is behind the publish gate."""
    _user, client = await _actor(request)
    try:
        result = await service.get_event_graphic(client, event_id)
    except EspoError as exc:
        raise _crm_failure(exc, "load the event graphic") from exc
    if result is None:
        raise HTTPException(status_code=404, detail="This event has no graphic.")
    data, content_type = result
    return Response(
        content=data,
        media_type=content_type or "application/octet-stream",
        headers={"Cache-Control": "private, max-age=60"},
    )


# --- registrants -----------------------------------------------------------


@api_router.post("/events/{event_id}/registrants")
async def add_registrant(
    event_id: str, payload: RegistrantIn, request: Request
) -> dict[str, Any]:
    user, client = await _actor(request)
    try:
        registration = await service.add_registrant(
            client, event_id,
            first_name=payload.firstName, last_name=payload.lastName,
            email=payload.email, phone=payload.phone,
            source=cfg.SOURCE_WALK_IN if payload.walkIn else cfg.SOURCE_STAFF,
            status=cfg.REG_ATTENDED if payload.walkIn else cfg.REG_REGISTERED,
        )
    except service.EventError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except EspoError as exc:
        raise _crm_failure(exc, "add the registrant") from exc
    await record_action(
        client, app=APP_EVENTS, category=CAT_RECORD_EDIT,
        action="Walk-in Added" if payload.walkIn else "Registrant Added",
        parent_type=cfg.EVENT, parent_id=event_id,
        summary=f"Added {payload.firstName} {payload.lastName}".strip(),
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
    )
    return {"registration": registration}


async def _opportunity_on_attendance(request: Request, registration_id: str) -> None:
    """Prospect marketing § 6: an attended Prospect moves to Opportunity, under
    the org-wide client (best-effort; never fails the attendance save)."""
    factory = getattr(request.app.state, "events_client_factory", None)
    if factory is None:
        return
    try:
        from campaigns.attribution import opportunity_on_attendance
        await opportunity_on_attendance(factory(), registration_id)
    except Exception as exc:  # noqa: BLE001
        log.warning("opportunity on attendance failed for %s: %s", registration_id, exc)


@api_router.put("/registrations/{registration_id}/attendance")
async def set_attendance(
    registration_id: str, payload: AttendanceIn, request: Request
) -> dict[str, Any]:
    user, client = await _actor(request)
    try:
        registration = await service.set_attendance(
            client, registration_id, payload.status, minutes=payload.minutes
        )
    except service.EventError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except EspoError as exc:
        raise _crm_failure(exc, "save the attendance") from exc
    await _opportunity_on_attendance(request, registration_id)
    await record_action(
        client, app=APP_EVENTS, category=CAT_STATUS, action="Attendance Recorded",
        parent_type=cfg.REGISTRATION, parent_id=registration_id,
        summary=f"Marked {payload.status}",
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
    )
    return {"registration": registration}


@api_router.post("/registrations/{registration_id}/checkin")
async def check_in(registration_id: str, request: Request) -> dict[str, Any]:
    user, client = await _actor(request)
    try:
        registration = await service.check_in(client, registration_id)
    except EspoError as exc:
        raise _crm_failure(exc, "check the registrant in") from exc
    await _opportunity_on_attendance(request, registration_id)
    await record_action(
        client, app=APP_EVENTS, category=CAT_STATUS, action="Checked In",
        parent_type=cfg.REGISTRATION, parent_id=registration_id,
        summary="Checked in at the door",
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
    )
    return {"registration": registration}


@api_router.post("/registrations/{registration_id}/cancel")
async def cancel(registration_id: str, request: Request) -> dict[str, Any]:
    """Staff cancellation — frees the seat and promotes the waitlist, exactly
    like the registrant's own cancel link."""
    user, client = await _actor(request)
    settings = get_settings()
    try:
        result = await service.cancel_registration(
            client, registration_id, settings=settings
        )
    except EspoError as exc:
        raise _crm_failure(exc, "cancel the registration") from exc
    if not result.get("ok"):
        raise HTTPException(status_code=404, detail="That registration was not found.")
    await record_action(
        client, app=APP_EVENTS, category=CAT_STATUS, action="Registration Cancelled",
        parent_type=cfg.REGISTRATION, parent_id=registration_id,
        summary="Cancelled the registration",
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
    )
    return result


# --- presenters (Track F, F4) ----------------------------------------------
# Design: prds/events/CBM_Events_Presenters_Design.md § 6. Entries are records
# saved as they are edited, independent of the event form (the graphic's
# pattern, not the sponsors'), so each write has its own endpoint and its own
# action-history line. All run as the signed-in user (D1).


async def _staff_presenters(client, event_id: str) -> Optional[list[dict[str, Any]]]:
    settings = get_settings()
    if not settings.event_presenters_active or not await service.presenters_available(client):
        return None
    rows = await service.list_presenters(client, event_id)
    return [_staff_presenter(event_id, r) for r in rows]


def _staff_presenter(event_id: str, row: dict[str, Any]) -> dict[str, Any]:
    card = service.presenter_payload(
        row, photo_url=service.staff_photo_url(event_id, row), include_bio=True,
    )
    card["contactId"] = row.get("contactId") or ""
    card["displayOrder"] = row.get("displayOrder")
    return card


def _presenters_gate() -> None:
    if not get_settings().event_presenters_active:
        raise HTTPException(status_code=404, detail="Presenters are not switched on in this deployment.")


def _presenter_failure(exc: Exception, what: str) -> HTTPException:
    if isinstance(exc, service.PresenterNotFound):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, service.DuplicatePresenter):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, service.EventError):
        return HTTPException(status_code=400, detail=str(exc))
    if isinstance(exc, EspoError):
        return _crm_failure(exc, what)
    raise exc


@api_router.get("/presenters/search")
async def presenter_search(request: Request, q: str = "") -> dict[str, Any]:
    _presenters_gate()
    _, client = await _actor(request)
    try:
        rows = await service.search_presenter_contacts(client, q)
    except EspoError as exc:
        raise _crm_failure(exc, "search for a presenter") from exc
    return {"contacts": rows}


@api_router.get("/events/{event_id}/presenters")
async def list_presenters(event_id: str, request: Request) -> dict[str, Any]:
    _presenters_gate()
    _, client = await _actor(request)
    try:
        rows = await service.list_presenters(client, event_id)
    except EspoError as exc:
        raise _crm_failure(exc, "read the event's presenters") from exc
    return {"presenters": [_staff_presenter(event_id, r) for r in rows]}


@api_router.post("/events/{event_id}/presenters")
async def add_presenter(
    event_id: str, payload: PresenterAddIn, request: Request
) -> dict[str, Any]:
    _presenters_gate()
    user, client = await _actor(request)
    try:
        row = await service.add_presenter(
            client, event_id, contact_id=payload.contactId.strip(),
            new={"firstName": payload.firstName, "lastName": payload.lastName,
                 "email": payload.email, "title": payload.title,
                 "company": payload.company},
        )
    except Exception as exc:  # noqa: BLE001 — mapped below
        raise _presenter_failure(exc, "add the presenter") from exc
    await record_action(
        client, app=APP_EVENTS, category=CAT_RECORD_EDIT, action="Presenter Added",
        parent_type=cfg.EVENT, parent_id=event_id,
        summary=f"Added presenter {row.get('name') or ''}".strip(),
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
        details={"contactId": row.get("contactId"), "entryId": row.get("id")},
    )
    return {"presenter": _staff_presenter(event_id, row)}


@api_router.put("/events/{event_id}/presenters/order")
async def reorder_presenters(
    event_id: str, payload: PresenterOrderIn, request: Request
) -> dict[str, Any]:
    _presenters_gate()
    user, client = await _actor(request)
    try:
        rows = await service.reorder_presenters(client, event_id, payload.ids)
    except Exception as exc:  # noqa: BLE001
        raise _presenter_failure(exc, "reorder the presenters") from exc
    await record_action(
        client, app=APP_EVENTS, category=CAT_RECORD_EDIT, action="Presenters Reordered",
        parent_type=cfg.EVENT, parent_id=event_id,
        summary="Reordered the presenters",
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
    )
    return {"presenters": [_staff_presenter(event_id, r) for r in rows]}


@api_router.put("/events/{event_id}/presenters/{entry_id}")
async def update_presenter(
    event_id: str, entry_id: str, payload: PresenterIn, request: Request
) -> dict[str, Any]:
    _presenters_gate()
    user, client = await _actor(request)
    try:
        row = await service.update_presenter(client, event_id, entry_id, payload.changes)
    except Exception as exc:  # noqa: BLE001
        raise _presenter_failure(exc, "save the presenter") from exc
    await record_action(
        client, app=APP_EVENTS, category=CAT_RECORD_EDIT, action="Presenter Updated",
        parent_type=cfg.EVENT, parent_id=event_id,
        summary=f"Updated presenter {row.get('name') or ''}".strip(),
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
        details={"fields": sorted(k for k in payload.changes if k in cfg.PRESENTER_EDIT_FIELDS)},
    )
    return {"presenter": _staff_presenter(event_id, row)}


@api_router.delete("/events/{event_id}/presenters/{entry_id}")
async def remove_presenter(event_id: str, entry_id: str, request: Request) -> dict[str, Any]:
    _presenters_gate()
    user, client = await _actor(request)
    try:
        await service.remove_presenter(client, event_id, entry_id)
    except Exception as exc:  # noqa: BLE001
        raise _presenter_failure(exc, "remove the presenter") from exc
    await record_action(
        client, app=APP_EVENTS, category=CAT_RECORD_EDIT, action="Presenter Removed",
        parent_type=cfg.EVENT, parent_id=event_id,
        summary="Removed a presenter",
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
        details={"entryId": entry_id},
    )
    return {"ok": True}


@api_router.post("/events/{event_id}/presenters/{entry_id}/photo")
async def set_presenter_photo(
    event_id: str, entry_id: str, payload: GraphicIn, request: Request
) -> dict[str, Any]:
    _presenters_gate()
    user, client = await _actor(request)
    try:
        row = await service.set_presenter_photo(
            client, event_id, entry_id, filename=payload.filename,
            content_type=payload.contentType, data_base64=payload.dataBase64,
        )
    except Exception as exc:  # noqa: BLE001
        raise _presenter_failure(exc, "save the presenter photo") from exc
    await record_action(
        client, app=APP_EVENTS, category=CAT_RECORD_EDIT, action="Presenter Photo Set",
        parent_type=cfg.EVENT, parent_id=event_id,
        summary=f"Set the photo of presenter {row.get('name') or ''}".strip(),
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
    )
    return {"presenter": _staff_presenter(event_id, row)}


@api_router.delete("/events/{event_id}/presenters/{entry_id}/photo")
async def clear_presenter_photo(
    event_id: str, entry_id: str, request: Request
) -> dict[str, Any]:
    _presenters_gate()
    user, client = await _actor(request)
    try:
        row = await service.clear_presenter_photo(client, event_id, entry_id)
    except Exception as exc:  # noqa: BLE001
        raise _presenter_failure(exc, "remove the presenter photo") from exc
    await record_action(
        client, app=APP_EVENTS, category=CAT_RECORD_EDIT, action="Presenter Photo Cleared",
        parent_type=cfg.EVENT, parent_id=event_id,
        summary=f"Removed the photo of presenter {row.get('name') or ''}".strip(),
        actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
    )
    return {"presenter": _staff_presenter(event_id, row)}


@api_router.get("/events/{event_id}/presenters/{entry_id}/photo")
async def get_presenter_photo(event_id: str, entry_id: str, request: Request) -> Response:
    """The staff-side preview — authenticated, so it works for an unpublished
    event, like the graphic's."""
    _presenters_gate()
    _, client = await _actor(request)
    try:
        result = await service.get_presenter_photo(client, event_id, entry_id)
    except Exception as exc:  # noqa: BLE001
        raise _presenter_failure(exc, "load the presenter photo") from exc
    if result is None:
        raise HTTPException(status_code=404, detail="This presenter has no photo.")
    data, content_type = result
    return Response(
        content=data, media_type=content_type or "application/octet-stream",
        headers={"Cache-Control": "private, max-age=60"},
    )


# --- the event's Campaigns tab (build plan § 7e.9, ruling 97; M10) ---------------------


def _rollup_reader(settings):
    """The org-wide key: no team role reads registrations or every campaign's
    touches. The caller's own read of the event gates the tab first."""
    if settings.espo_dry_run or not settings.espo_api_key:
        raise HTTPException(status_code=503, detail="This deployment has no CRM credential for the campaign counts.")
    from core.espo import EspoClient
    return EspoClient(settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds)


async def _rollup_gate(request: Request, event_id: str):
    settings = get_settings()
    if not promote_mod.is_on(settings):
        raise HTTPException(status_code=404, detail=promote_mod.why_off(settings))
    _, client = await _actor(request)
    try:
        ev = await client.get(cfg.EVENT, event_id, select="id,name")
    except EspoError as exc:
        raise _crm_failure(exc, "read the event") from exc
    if not ev or not ev.get("id"):
        raise HTTPException(status_code=404, detail="Event not found.")
    return _rollup_reader(settings)


@api_router.get("/events/{event_id}/campaigns")
async def event_campaigns(event_id: str, request: Request) -> dict[str, Any]:
    api = await _rollup_gate(request, event_id)
    try:
        return await promote_mod.rollup(api, event_id)
    except EspoError as exc:
        raise _crm_failure(exc, "count the event's campaigns") from exc


@api_router.get("/events/{event_id}/campaigns/people")
async def event_campaign_people(event_id: str, campaign: str, measure: str, request: Request) -> dict[str, Any]:
    api = await _rollup_gate(request, event_id)
    try:
        return await promote_mod.people(api, event_id, campaign, measure)
    except CampaignError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except EspoError as exc:
        raise _crm_failure(exc, "read the people behind the count") from exc
