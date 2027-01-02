"""Google Calendar sync hook for session saves (all three domains).

Called by :func:`sessions.service.create_session` / ``update_session`` after the
CSession write: a **Scheduled** session gets a Google Calendar event with a
Google Meet conference on the signed-in manager's OWN calendar (delegated as
their ``cbmEmail``); the attendee contacts are invited (Google emails the
invitations); the Meet URL is written back to ``videoMeetingLink`` and the
event id to ``googleCalendarEventId`` so later edits patch the same event and
a Cancelled session cancels it. No NEW event is ever created for a session
whose start is already in the past (recorded after the fact) or whose status
is not Scheduled (e.g. Completed — the meeting already took place).

Attendee addressing (Doug's ruling 2026-07-20, v0.122.0): a CBM member on the
attendee list is invited at their ``cbmEmail`` ONLY — never their Contact
record's personal address (:func:`sessions.service.cbm_member_email_map`
classifies the record's members). Before this, the organizer's own Contact was
invited at their personal email, producing a self-invitation and a duplicate
event copy (the 2026-07-20 customer report).

Best-effort by design (the mentoradmin ``provision`` precedent): this module
NEVER raises — the session save must never fail because of Google. Every call
returns ``{"ok": bool, ...}`` which the router response carries as
``session["calendar"]`` and the frontend shows as a non-blocking notice.

Inert until ALL of: ``GCAL_EVENTS=true``, the shared Google service account is
configured (with the ``calendar.events`` scope authorized for domain-wide
delegation), and the CRM has the ``CSession.googleCalendarEventId`` field
(csession-calendar-field.md) — feature-detected per read, so the app deploys
safely ahead of the CRM build.
"""

from __future__ import annotations
from core.branding import abbr

import asyncio
import logging
import re
import unicodedata
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from core.gcalendar import (
    KIND_NOT_FOUND,
    KIND_REFUSED,
    CalendarClient,
    CalendarError,
    build_event_body,
    busy_intervals,
    event_times,
    failure_in_words,
    is_passing,
    meet_link,
)
from core.gmeet import MeetClient, meeting_code
from sessions.config import DomainConfig
from sessions import service
from sessions.service import (
    CAL_FIELD,
    INV_MESSAGE_FIELD,
    INV_NOT_INVITED,
    TRANSCRIBED_FIELD,
    INV_NOT_NOTIFIED,
    INV_NOT_SENT,
    INV_NOTE_FIELD,
    INV_SENT,
    INV_SENT_AT_FIELD,
    INV_SENT_BY_FIELD,
    INV_STATUS_FIELD,
    INVITE_SEND,
    INVITE_WITHOUT_INVITING,
    INVITE_WITHOUT_NOTIFYING,
    ORGANIZER_FIELD,
    OTHERS_ENTRY_MARK,
    SESSION,
    CalendarEntryRefused,
    SessionClient,
    cbm_member_email_map,
    resolve_user_mailbox,
)

log = logging.getLogger("cbm_intake.sessions.gcal")

# A save only touches the calendar when one of these (or the attendee set)
# changed — a notes-only edit on an old Scheduled session must not suddenly
# create an event and email invitations.
_RELEVANT = {"name", "dateStart", "dateEnd", "status"}

# A session recorded after the fact never gets a NEW event — inviting people
# to a meeting that already happened only confuses their calendars. The grace
# keeps a "starting right now" session (or minor clock skew) eligible.
_PAST_GRACE = timedelta(minutes=5)


def _starts_in_past(date_start: Any) -> bool:
    """True when the CRM UTC stamp is more than the grace window in the past.
    Unparseable/missing values are NOT past (the caller already requires a
    dateStart before creating anything)."""
    try:
        start = datetime.strptime(str(date_start), "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return False
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    return start < now - _PAST_GRACE


async def sync_session_calendar(
    settings: Any,
    cfg: DomainConfig,
    client: SessionClient,
    user_id: str,
    session: dict[str, Any],
    changes: dict[str, Any],
    *,
    attendees_changed: bool,
    is_new: bool,
    parent_id: Optional[str] = None,
    calendar: Optional[CalendarClient] = None,
    invitation: Optional[str] = None,
    message: Optional[str] = None,
    before: Optional[dict[str, Any]] = None,
    actor_name: str = "",
    force: bool = False,
    transcribe: Optional[bool] = None,
) -> dict[str, Any]:
    """Reconcile the session's Google Calendar event with its saved state.

    Mutates ``session`` in place when it writes back (event id / Meet link) so
    the response reflects the final record without a re-read. ``calendar`` is a
    test-injection seam (any object with create/get/patch/delete_event).

    ``invitation``, ``message``, ``before``, ``actor_name``, ``force`` and
    ``transcribe`` (the member's transcript choice, ruling SI7; None = none
    made) belong to session invitations (#140) and are read only when the session
    carries ``invitationsEnabled`` (the switch on and the CRM's seven fields
    present, decided in :func:`sessions.service.get_session`); otherwise this
    function behaves exactly as before them. See :func:`_reconcile`.
    """
    if not getattr(settings, "gcal_events", False):
        return {"ok": False, "disabled": True}
    # An ambassador contact is a record of a meeting that happened, never a
    # calendar event (core/session_kinds.py).
    from core.session_kinds import is_ambassador

    if is_ambassador(session) or is_ambassador(changes):
        return {"ok": True, "skipped": True}
    try:
        from comms.service import get_service_account  # shared, process-cached

        sa_info = await get_service_account(settings)
        if sa_info is None:
            return {
                "ok": False, "disabled": True,
                "error": "no Google service account is configured",
            }
        if not session.get("googleCalendarEventIdFieldExists"):
            return {
                "ok": False, "disabled": True,
                "error": "the CRM has no googleCalendarEventId field yet",
            }
        if session.get("invitationsEnabled"):
            return await _sync_invitations(_Ctx(
                settings=settings, cfg=cfg, client=client, user_id=user_id,
                session=session, changes=changes, sa_info=sa_info,
                attendees_changed=attendees_changed, is_new=is_new,
                parent_id=parent_id, calendar=calendar, invitation=invitation,
                message=message, before=before, actor_name=actor_name, force=force,
                transcribe=transcribe,
            ))
        return await _sync(
            settings, cfg, client, user_id, session, changes,
            sa_info=sa_info, attendees_changed=attendees_changed,
            is_new=is_new, parent_id=parent_id, calendar=calendar,
        )
    except Exception as exc:  # noqa: BLE001 — never break the saved session
        log.warning("calendar sync failed for session %s: %s", session.get("id"), exc)
        # A recent error for the diagnosis agent (integrations plan § 6.6).
        from integrations.events import record_event

        await record_event(settings, "google_workspace", "calendar sync", f"{type(exc).__name__}: {exc}")
        return {"ok": False, "error": str(exc)}


async def _sync(
    settings: Any,
    cfg: DomainConfig,
    client: SessionClient,
    user_id: str,
    session: dict[str, Any],
    changes: dict[str, Any],
    *,
    sa_info: dict[str, Any],
    attendees_changed: bool,
    is_new: bool,
    parent_id: Optional[str],
    calendar: Optional[CalendarClient],
) -> dict[str, Any]:
    sid = session["id"]
    status = session.get("status") or ""
    event_id = session.get(CAL_FIELD) or ""
    relevant = is_new or bool(set(changes) & _RELEVANT) or attendees_changed

    if event_id and (status == "Cancelled" or (status == "Scheduled" and relevant)):
        # Google is about to be asked to change the event: never when it is
        # another person's (#178). A session with no event id reads nothing.
        others = await _others_entry_unmarked(
            settings, cfg, client, user_id, session, changes, sa_info=sa_info,
            is_new=is_new, parent_id=parent_id, calendar=calendar)
        if others is not None:
            return others

    if status == "Cancelled":
        if not event_id:
            return {"ok": True, "skipped": True}
        cal = calendar or await _client_for_user(settings, client, user_id, sa_info)
        if isinstance(cal, dict):  # the no-mailbox error result
            return cal
        await cal.delete_event(event_id)
        clear: dict[str, Any] = {CAL_FIELD: None}
        # Only a Meet link the hook generated is cleared — never a hand-typed
        # Zoom/other link the user put there themselves.
        if "meet.google.com" in (session.get("videoMeetingLink") or ""):
            clear["videoMeetingLink"] = None
        await client.update(SESSION, sid, clear)
        session.update(clear)
        return {"ok": True, "cancelled": True}

    if status != "Scheduled":
        # Doug's rule: only Scheduled sessions get events. Logging a Completed
        # past session never creates one, and a Completed session's existing
        # event is left as it happened.
        return {"ok": True, "skipped": True}

    if not event_id:
        if not (session.get("dateStart") and relevant):
            return {"ok": True, "skipped": True}
        if _starts_in_past(session.get("dateStart")):
            # Recorded after the fact (a past-dated Scheduled session): never
            # create an event or email invitations for a meeting that already
            # took place. An EXISTING event still patches/cancels as usual.
            return {"ok": True, "skipped": True, "past": True}
        cal = calendar or await _client_for_user(settings, client, user_id, sa_info)
        if isinstance(cal, dict):
            return cal
        return await _create(cfg, client, cal, session, parent_id,
                             user_id=user_id, settings=settings, sa_info=sa_info)

    if not relevant:
        return {"ok": True, "skipped": True}
    cal = calendar or await _client_for_user(settings, client, user_id, sa_info)
    if isinstance(cal, dict):
        return cal
    members = await _member_email_map(cfg, client, session, parent_id, user_id)
    start, end = event_times(session.get("dateStart"), session.get("dateEnd"))
    await cal.patch_event(event_id, {
        "summary": _summary(session),
        "start": start,
        "end": end,
        "attendees": [
            {"email": e} for e in _attendee_emails(
                session, cal.mailbox, members,
                await _former_contact_ids(cfg, client, session, parent_id))
        ],
    })
    return {"ok": True, "eventId": event_id, "updated": True}


#: The busy lookup never scans more than this window in one call (the picker
#: asks for one local day; the cap only bounds a misbehaving client).
_BUSY_WINDOW_MAX = timedelta(days=8)


async def calendar_busy(
    settings: Any,
    client: SessionClient,
    user_id: str,
    time_min: str,
    time_max: str,
    *,
    exclude_session_id: Optional[str] = None,
    calendar: Optional[CalendarClient] = None,
) -> dict[str, Any]:
    """Busy blocks on the signed-in manager's OWN calendar, for the session
    editor's time-picker conflict shading.

    ``time_min``/``time_max`` are CRM-style UTC stamps (``YYYY-MM-DD HH:MM:SS``).
    Read-only and best-effort by design: any failure — flag off, no service
    account, no CBM mailbox, a bad window, Google down — degrades to
    ``{"available": False, "busy": []}`` and the picker simply shows no
    shading. It NEVER blocks a save: a shaded slot stays selectable (the
    user deconflicts manually — Doug's ruling). ``exclude_session_id`` keeps
    the session's own event from reading as a conflict when editing."""
    empty = {"available": False, "busy": []}
    if not getattr(settings, "gcal_events", False):
        return empty
    try:
        lo = datetime.strptime(time_min, "%Y-%m-%d %H:%M:%S")
        hi = datetime.strptime(time_max, "%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        return empty
    if not (lo < hi <= lo + _BUSY_WINDOW_MAX):
        return empty
    try:
        from comms.service import get_service_account  # shared, process-cached

        sa_info = await get_service_account(settings)
        if sa_info is None:
            return empty
        cal = calendar
        if cal is None:
            got = await _client_for_user(settings, client, user_id, sa_info)
            if isinstance(got, dict):  # no CBM mailbox — no calendar to check
                return empty
            cal = got
        exclude_event: Optional[str] = None
        if exclude_session_id:
            try:
                rec = await client.get(SESSION, exclude_session_id, select=CAL_FIELD)
                exclude_event = rec.get(CAL_FIELD)
            except Exception:  # noqa: BLE001 — field missing/unreadable: shade anyway
                exclude_event = None
        fmt = "%Y-%m-%dT%H:%M:%SZ"
        events = await cal.list_events(lo.strftime(fmt), hi.strftime(fmt))
        return {
            "available": True,
            "busy": busy_intervals(events, exclude_event_id=exclude_event),
        }
    except Exception as exc:  # noqa: BLE001 — shading is decoration, never an error
        log.warning("calendar busy lookup failed for user %s: %s", user_id, exc)
        return empty


async def _client_for_user(
    settings: Any, client: SessionClient, user_id: str, sa_info: dict[str, Any]
) -> CalendarClient | dict[str, Any]:
    """A CalendarClient impersonating the signed-in user's own CBM mailbox, or
    the error result dict when they have none (the session still saves)."""
    mailbox = await resolve_user_mailbox(client, user_id)
    if not mailbox:
        return {
            "ok": False,
            "error": f"your profile has no {abbr()} email address, so no calendar event was created",
        }
    # An invented training address has no Google account, so delegation can
    # only fail with Google's raw "invalid_grant". Say so plainly instead, and
    # mark it ``disabled`` so the screen shows no failure and no retry advice
    # — a retry can never succeed (core/sandbox_addresses.py).
    return _client_for_mailbox(settings, mailbox, sa_info)


def _client_for_mailbox(
    settings: Any, mailbox: str, sa_info: dict[str, Any]
) -> CalendarClient | dict[str, Any]:
    """A NEW CalendarClient acting as ``mailbox`` (one per save: its retry
    budget is per client), or the result dict for an invented training
    address."""
    from core.sandbox_addresses import is_sandbox_address, sandbox_domain

    domain = sandbox_domain(settings)
    if is_sandbox_address(mailbox, domain):
        return {
            "ok": False,
            "disabled": True,
            "sandbox": True,
            "note": (f"{mailbox} is an invented training address (on {domain}), "
                     f"so no Google Calendar event is made for it"),
        }
    return CalendarClient(sa_info, mailbox, getattr(settings, "request_timeout_seconds", 20))


def _summary(session: dict[str, Any]) -> str:
    return session.get("name") or f"{abbr()} {session.get('sessionType') or 'Session'}"


async def _former_contact_ids(
    cfg: DomainConfig, client: SessionClient, session: dict[str, Any], parent_id: Optional[str],
) -> set[str]:
    """The record's former contacts (#136, CD10), who are never invited: a
    session may still list one as an attendee, as it did when they were
    active. Empty with ``CONTACT_DETAILS`` off, where nothing is read and
    nothing changes. Best-effort: the calendar sync never fails over this.

    The update path does not know the parent id, so it is read off the
    session record when missing (as :func:`_member_email_map` does)."""
    from core import contact_details

    if not contact_details.on():
        return set()
    pid = parent_id
    try:
        if not pid:
            rec = await client.get(SESSION, session["id"], select=cfg.session_parent_fk)
            pid = rec.get(cfg.session_parent_fk)
        if not pid:
            return set()
        from .service import contacts_system

        return await contact_details.former_on_record(
            cfg.parent_entity, pid, system=contacts_system())
    except Exception as exc:  # noqa: BLE001 — never break the calendar sync
        log.warning("former contacts not read for session %s: %s", session.get("id"), exc)
        return set()


def _attendee_emails(
    session: dict[str, Any],
    organizer: str,
    member_emails: Optional[dict[str, str]] = None,
    former: Optional[set[str]] = None,
) -> list[str]:
    """The attendee contacts' emails, deduped, without the organizer (Google
    adds the organizer implicitly) or blank addresses.

    ``member_emails`` (contact id -> CBM mailbox, from
    :func:`sessions.service.cbm_member_email_map`) substitutes each CBM
    member's mailbox for their Contact's personal address — Doug's ruling
    2026-07-20: CBM members are invited ONLY at ``@cbmentors.org``. A member
    with no mailbox is skipped, never invited personally; the acting
    organizer's own contact resolves to the organizer mailbox and drops out
    here (the fix for the self-invite duplicate-event report).

    ``former`` holds the ids of the record's former contacts: none of them
    is invited."""
    members = member_emails or {}
    seen: list[str] = []
    for d in session.get("attendeeDetails") or []:
        contact_id = str(d.get("id") or "")
        if former and contact_id in former:
            log.info("attendee %s is a former contact of the record — not invited", contact_id)
            continue
        if contact_id in members:
            email = members[contact_id]
            if not email:
                log.warning(
                    "attendee %s is a CBM member with no cbmEmail — not invited",
                    d.get("name") or contact_id,
                )
                continue
        else:
            email = (d.get("email") or "").strip().lower()
        if email and email != organizer and email not in seen:
            seen.append(email)
    return seen


async def _member_email_map(
    cfg: DomainConfig,
    client: SessionClient,
    session: dict[str, Any],
    parent_id: Optional[str],
    user_id: str,
) -> dict[str, str]:
    """Contact id -> CBM mailbox for the record's CBM members + the acting
    user, best-effort.

    The update path doesn't know the parent id, so it is read off the session
    record when missing (the acting user's own profile is still classified
    either way). An empty map only means no substitution happens (logged) —
    the calendar sync itself must never fail over this."""
    pid = parent_id
    if not pid:
        try:
            rec = await client.get(SESSION, session["id"], select=cfg.session_parent_fk)
            pid = rec.get(cfg.session_parent_fk)
        except Exception as exc:  # noqa: BLE001 — classification is best-effort
            log.warning(
                "member-email map: no parent readable for session %s: %s",
                session.get("id"), exc,
            )
    try:
        # ``attendees``: a chapter member who is not on the record is invited
        # at the chapter address too (#140, SI3; the one condition that holds
        # this behind the switch is service.chapter_address_for_every_member).
        return await cbm_member_email_map(
            client, cfg, pid, acting_user_id=user_id,
            attendees=session.get("attendeeDetails"))
    except Exception as exc:  # noqa: BLE001 — never break the calendar sync
        log.warning(
            "member-email map failed for %s %s — CBM members may be invited at "
            "their personal address this save: %s", cfg.parent_entity, pid, exc,
        )
    return {}


async def _create(
    cfg: DomainConfig,
    client: SessionClient,
    cal: CalendarClient,
    session: dict[str, Any],
    parent_id: Optional[str],
    *,
    user_id: str = "",
    settings: Any = None,
    sa_info: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    sid = session["id"]
    existing_link = (session.get("videoMeetingLink") or "").strip()
    wants_meet = not existing_link  # auto-fill only when blank (Doug's rule)

    # PII-minimal description: the parent record's name + provenance, no notes.
    parts = []
    if parent_id:
        try:
            parent = await client.get(cfg.parent_entity, parent_id, select="name")
            if parent.get("name"):
                parts.append(f"{cfg.parent_label}: {parent['name']}")
        except Exception as exc:  # noqa: BLE001 — description is nice-to-have
            log.warning("could not read parent name for calendar event: %s", exc)
    parts.append(f"Scheduled from {abbr()} {cfg.title}.")

    # Id-before-invite (P2, reliability review 2026-07-17): create the event
    # QUIETLY (no attendees, sendUpdates=none), persist its id to the CRM, and
    # only then patch the attendees in with sendUpdates=all. The old order
    # emailed invitations on create — a failed id write-back then left an
    # orphan event, and the next save created + re-emailed a second one (the
    # double-invite bomb).
    attendee_emails = _attendee_emails(
        session, cal.mailbox,
        await _member_email_map(cfg, client, session, parent_id, user_id),
        await _former_contact_ids(cfg, client, session, parent_id),
    )
    body = build_event_body(
        summary=_summary(session),
        description="\n".join(parts),
        date_start=session.get("dateStart"),
        date_end=session.get("dateEnd"),
        attendee_emails=[],
        request_id=f"cbm-{sid}-{uuid.uuid4().hex[:8]}" if wants_meet else None,
        external_link=existing_link or None,
    )
    event = await cal.create_event(body, send_updates="none")
    link = meet_link(event)
    if wants_meet and not link:
        # The Meet createRequest can resolve just after the create response;
        # one short retry, then give up (the event exists either way).
        await asyncio.sleep(1)
        try:
            link = meet_link(await cal.get_event(event["id"]))
        except CalendarError:
            pass
        if not link:
            log.warning("Meet link still pending for event %s (session %s)", event.get("id"), sid)

    write_back: dict[str, Any] = {CAL_FIELD: event["id"]}
    if wants_meet and link:
        write_back["videoMeetingLink"] = link
    try:
        await client.update(SESSION, sid, write_back)
    except Exception as exc:  # noqa: BLE001 — roll the uninvited event back
        log.warning(
            "event id write-back failed for session %s (event %s) — deleting "
            "the uninvited event: %s", sid, event.get("id"), exc,
        )
        try:
            # Nobody was invited, so no cancellation emails go out.
            await cal.delete_event(event["id"], send_updates="none")
        except Exception as exc2:  # noqa: BLE001
            log.warning("orphan event %s could not be deleted: %s", event.get("id"), exc2)
        return {
            "ok": False,
            "error": (
                "the calendar event could not be recorded on the session, so it "
                "was cancelled before any invitations went out — save again to retry"
            ),
        }
    session.update(write_back)
    result = {"ok": True, "eventId": event["id"], "meetLink": link}
    if attendee_emails:
        try:
            await cal.patch_event(
                event["id"],
                {"attendees": [{"email": e} for e in attendee_emails]},
                send_updates="all",
            )
        except Exception as exc:  # noqa: BLE001 — event + id are safe; invites aren't
            log.warning(
                "attendee invitations failed for event %s (session %s) after %d "
                "attempt(s), %d invitee(s) not invited: %s",
                event.get("id"), sid, getattr(exc, "attempts", 1),
                len(attendee_emails), exc,
            )
            result["inviteError"] = _invite_error(exc)
    # Auto-enable Meet transcription on the space we just generated (Doug's
    # ruling: every app-scheduled Meet is transcribed — no per-session opt-in).
    # Only generated Meet links: a hand-typed link isn't our space to configure.
    if (
        wants_meet and link and sa_info
        and getattr(settings, "meet_transcripts", False)
    ):
        result["transcription"] = await _enable_transcription(
            settings, sa_info, cal.mailbox, link
        )
    return result


def _invite_error(exc: BaseException) -> str:
    """What the member reads when the event was made but the invitees could
    not be added: what happened, the reason in words, and what to do next
    (UI-18). The page shows it after "Session saved. The calendar event was
    created."

    The next step depends on the reason: a passing one (Google busy, at fault
    or silent) is cured by waiting, and saving the session again then adds the
    invitees to the event that already exists; any other is repeated by the
    same save, so the member is told to check the invitees first."""
    if is_passing(exc):
        then = ("Wait a minute, then open the session and press Save session "
                "to send them.")
    elif getattr(exc, "kind", "") == KIND_REFUSED:
        then = ("Check the email address of each person invited, then open the "
                "session and press Save session to send them.")
    else:
        then = ("Open the session and press Save session to send them. If that "
                "fails as well, report it from Help.")
    return f"The invitations were not sent. {failure_in_words(exc)} {then}"


async def _enable_transcription(
    settings: Any, sa_info: dict[str, Any], mailbox: str, link: str, *, on: bool = True,
) -> dict[str, Any]:
    """Turn auto-transcription on (or, ``on=False``, off: #140, ruling SI7)
    for the Meet space behind ``link``, as the organizer. Best-effort: a
    failure only means the meeting's setting did not change (the retrieval
    job still picks up manually-started transcripts)."""
    code = meeting_code(link)
    if not code:
        return {"ok": False, "error": f"no Meet meeting code in {link!r}"}
    try:
        meet = MeetClient(
            sa_info, mailbox, getattr(settings, "request_timeout_seconds", 20)
        )
        space = await meet.get_space(code)
        if on:
            await meet.enable_auto_transcription(space["name"])
        else:
            await meet.disable_auto_transcription(space["name"])
        return {"ok": True, "enabled": on}
    except Exception as exc:  # noqa: BLE001 — never break the saved session
        log.warning("could not switch Meet transcription %s on %s: %s",
                    "on" if on else "off", code, exc)
        return {"ok": False, "error": str(exc)}


# =============================================================================
# Session invitations (#140, prds/140-session-invitations-plan.md, task 3)
# =============================================================================
#
# Everything below runs only for a session that carries ``invitationsEnabled``
# (the switch SESSION_INVITATIONS on AND the CRM's seven invitation fields
# present; decided in sessions.service.get_session). Nothing above this line
# changed behaviour for any other session.
#
# What differs from the path above:
#   * the session records who owns the calendar event (``calendarOrganizerId``)
#     and every later change or cancel is made as THAT member's mailbox;
#   * the invitation's state is kept on the session (Sent, Not invited, Not
#     sent, Not notified; when, by whom, the failure in words, the message);
#   * a session saved without an invitation stays uninvited;
#   * a save that changed neither the title, the time, the status, the
#     invitees nor the message makes no calendar request;
#   * the event's description is the member's message;
#   * every failure reaches the member in words and is stored.

#: The built-in message's line about the meeting link, left out of an update
#: to a meeting that has none (#180).
LINK_LINE = "Use the meeting link in this invitation to join."

#: The built-in standard message (ruling SI8), used when the setting
#: ``SESSION_INVITATION_MESSAGE`` is empty.
BUILT_IN_MESSAGE = (
    "{{member}} of {{chapter}} has scheduled this meeting with you.\n"
    "\n"
    f"{LINK_LINE}\n"
    "\n"
    "To change the time, or to add someone to the meeting, reply to "
    "{{member}} at {{member_email}}."
)

#: What a save did to the invitation (``calendar.action`` in the answer); the
#: router records one action-history entry per value.
ACTION_SENT = "sent"
ACTION_UPDATED = "updated"
ACTION_NOT_NOTIFIED = "notNotified"
ACTION_NOT_INVITED = "notInvited"
ACTION_CANCELLED = "cancelled"
ACTION_FAILED = "failed"
ACTION_TIED = "tied"                  # saved from an entry already there (#178)
ACTION_OTHERS_ENTRY = "othersEntry"   # saved; the entry is another person's

#: action -> (the action history's action type, the summary's opening words).
ACTION_WORDS: dict[str, tuple[str, str]] = {
    ACTION_SENT: ("Session Invitation Sent", "Session invitation sent"),
    ACTION_UPDATED: ("Session Invitation Updated", "Session invitation update sent"),
    ACTION_NOT_NOTIFIED: ("Session Saved Without Notifying",
                          "Session saved without notifying the invitees"),
    ACTION_NOT_INVITED: ("Session Saved Without Inviting",
                         "Session saved without an invitation"),
    ACTION_CANCELLED: ("Calendar Event Cancelled", "Session invitation cancelled"),
    ACTION_FAILED: ("Session Invitation Not Sent", "Session invitation not sent"),
    ACTION_TIED: ("Session Tied to Calendar Entry",
                  "Session tied to an entry already in Google Calendar, nothing sent"),
    ACTION_OTHERS_ENTRY: ("Session Changed, Calendar Entry Not Changed",
                          "Session changed; its calendar entry is another person's and was "
                          "not changed"),
}

#: ``invitationNote`` is a varchar of this length in the CRM.
_NOTE_MAX = 255
#: ``invitationSentBy`` is a varchar of this length in the CRM.
_SENT_BY_MAX = 150

# Why a ticked person is not invited (the preview's and the state's reasons).
REASON_FORMER = "a former contact"
REASON_NO_EMAIL = "no email address"
REASON_MEMBER_NO_EMAIL = "a chapter member with no chapter email address"
REASON_ORGANIZER = "the organizer: the event is on this person's own calendar"
REASON_UNREADABLE = "this contact could not be read"


@dataclass
class _Ctx:
    """One save's worth of what the invitation path needs."""

    settings: Any
    cfg: DomainConfig
    client: SessionClient
    user_id: str
    session: dict[str, Any]
    changes: dict[str, Any]
    sa_info: dict[str, Any]
    attendees_changed: bool
    is_new: bool
    parent_id: Optional[str]
    calendar: Optional[CalendarClient]
    invitation: Optional[str]
    message: Optional[str]
    before: Optional[dict[str, Any]]
    actor_name: str
    force: bool
    start: dict[str, Any] = field(default_factory=dict)   # the state as found
    identities: dict[str, dict[str, Any]] = field(default_factory=dict)
    state_error: bool = False
    parent_read: bool = False
    #: The member's transcript choice sent with the save (ruling SI7):
    #: True = Transcribe this meeting, False = Do not transcribe this
    #: meeting, None = no choice made (the stored one, else today's rule).
    transcribe: Optional[bool] = None
    #: The organizer's mailbox, once the path has opened their calendar.
    organizer_mailbox: str = ""

    async def parent(self) -> Optional[str]:
        """The record's id, read off the session once when the caller did
        not know it (the update path)."""
        if self.parent_id or self.parent_read:
            return self.parent_id
        self.parent_read = True
        try:
            rec = await self.client.get(
                SESSION, self.session["id"], select=self.cfg.session_parent_fk)
            self.parent_id = rec.get(self.cfg.session_parent_fk) or None
        except Exception as exc:  # noqa: BLE001 — best-effort
            log.warning("no parent readable for session %s: %s", self.session.get("id"), exc)
        return self.parent_id


def _now_stamp() -> str:
    """Now, in the CRM's UTC format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _note(text: str) -> str:
    """A sentence fitted to ``invitationNote`` (255 characters): white space
    collapsed, and a longer one cut at 254 characters and ended with "…". The
    whole sentence is still in the save's answer and in the log."""
    text = " ".join(str(text or "").split())
    return text if len(text) <= _NOTE_MAX else text[:_NOTE_MAX - 1].rstrip() + "…"


def _sentence(text: str) -> str:
    """``text`` as a sentence: first letter upper-case, ended with a stop."""
    text = " ".join(str(text or "").split())
    if not text:
        return ""
    text = text[0].upper() + text[1:]
    return text if text[-1] in ".!?" else text + "."


def _clean_message(message: Optional[str]) -> str:
    """The member's message as plain text with ``\\n`` line breaks."""
    return str(message or "").replace("\r\n", "\n").replace("\r", "\n").strip()


def _same_text(a: Any, b: Any) -> bool:
    """Whether two texts read the same. A CRM text does not read back byte
    for byte (line endings and trailing white space are normalised)."""
    def norm(v: Any) -> str:
        return "\n".join(line.rstrip() for line in _clean_message(v).split("\n"))

    return norm(a) == norm(b)


def standard_message(settings: Any, *, member: str, member_email: str,
                     has_link: bool = True) -> str:
    """The chapter's standard "Message to invitees" with its placeholders
    filled (rulings SI6, SI8): the setting ``SESSION_INVITATION_MESSAGE``,
    or :data:`BUILT_IN_MESSAGE` when the setting is empty.

    Placeholders: ``{{member}}`` the organizer's name, ``{{chapter}}`` (or
    ``{{org}}``) the chapter's name, ``{{member_email}}`` the organizer's
    chapter email address, ``{{abbr}}`` the chapter's acronym. In the setting
    the two characters ``\\n`` start a new line (System Settings takes one
    line). ``has_link`` False: the built-in text leaves out its line about the
    meeting link (#180); a chapter's own words are never cut."""
    text = str(getattr(settings, "session_invitation_message", "") or "").strip()
    text = text.replace("\\n", "\n") if text else (
        BUILT_IN_MESSAGE if has_link else BUILT_IN_MESSAGE.replace(f"{LINK_LINE}\n\n", ""))
    chapter = str(getattr(settings, "organization_name", "") or "").strip() or abbr()
    for token, value in (
        ("{{member_email}}", member_email or ""),
        ("{{member}}", member or f"A {abbr()} member"),
        ("{{chapter}}", chapter),
        ("{{org}}", chapter),
        ("{{abbr}}", abbr()),
    ):
        text = text.replace(token, value)
    return _clean_message(text)


def _classify(
    session: dict[str, Any],
    organizer: str,
    member_emails: Optional[dict[str, str]] = None,
    former: Optional[set[str]] = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The session's attendees as (invited, not invited), by the SAME rules
    as :func:`_attendee_emails` (a test holds the two together). Each invited
    row is ``{id, name, email, member}`` with the exact address used; each
    not-invited row is ``{id, name, reason, code}``."""
    members = member_emails or {}
    invited: list[dict[str, Any]] = []
    left: list[dict[str, Any]] = []
    seen: dict[str, str] = {}
    for d in session.get("attendeeDetails") or []:
        cid = str(d.get("id") or "")
        row = {"id": cid, "name": d.get("name") or ""}
        if d.get("unreadable"):
            left.append({**row, "reason": REASON_UNREADABLE, "code": "unreadable"})
            continue
        if former and cid in former:
            left.append({**row, "reason": REASON_FORMER, "code": "former"})
            continue
        is_member = cid in members
        if is_member:
            email = members[cid]
            if not email:
                left.append({**row, "reason": REASON_MEMBER_NO_EMAIL, "code": "memberNoEmail"})
                continue
        else:
            email = (d.get("email") or "").strip().lower()
        if not email:
            left.append({**row, "reason": REASON_NO_EMAIL, "code": "noEmail"})
        elif email == organizer:
            left.append({**row, "reason": REASON_ORGANIZER, "code": "organizer"})
        elif email in seen:
            left.append({**row, "code": "duplicate",
                         "reason": f"the same email address as {seen[email] or 'another invitee'}"})
        else:
            seen[email] = row["name"]
            invited.append({**row, "email": email, "member": is_member})
    return invited, left


async def _member_identity(client: Any, user_id: str) -> dict[str, Any]:
    """A member's chapter mailbox and name, from the mentor profile their
    sign-in is on (the rule of ``resolve_user_mailbox``)."""
    profile_id = await service.resolve_manager_profile(client, user_id)
    if not profile_id:
        return {"mailbox": None, "name": ""}
    profile = await client.get(service.MENTOR_PROFILE, profile_id, select="name,cbmEmail")
    return {
        "mailbox": (profile.get("cbmEmail") or "").strip().lower() or None,
        "name": (profile.get("name") or "").strip(),
    }


async def _identity(
    client: Any, user_id: str, *, acting_user_id: str, actor_name: str = "",
    cache: Optional[dict[str, dict[str, Any]]] = None,
) -> dict[str, Any]:
    """``{mailbox, name}`` of a member, best-effort. Read as the signed-in
    member first; another member's, where the signed-in member's role cannot
    read that profile, is read under the organization-wide key. Never raises."""
    if cache is not None and user_id in cache:
        return cache[user_id]
    ident: dict[str, Any] = {"mailbox": None, "name": ""}
    readers = [client]
    if user_id != acting_user_id:
        readers.append(service.contacts_system())
    for reader in readers:
        if reader is None or ident["mailbox"]:
            continue
        try:
            got = await _member_identity(reader, user_id)
            ident = {"mailbox": got["mailbox"] or ident["mailbox"],
                     "name": got["name"] or ident["name"]}
        except Exception as exc:  # noqa: BLE001 — best-effort
            log.warning("member %s not resolved: %s", user_id, exc)
    if user_id == acting_user_id and actor_name:
        ident["name"] = actor_name
    if not ident["name"]:
        for reader in readers:
            if reader is None:
                continue
            try:
                ident["name"] = ((await reader.get("User", user_id, select="name"))
                                 .get("name") or "").strip()
            except Exception:  # noqa: BLE001 — a name is nice to have
                continue
            if ident["name"]:
                break
    if cache is not None:
        cache[user_id] = ident
    return ident


def _organizer_candidates(session: dict[str, Any], user_id: str) -> tuple[list[str], bool]:
    """Whose calendar may hold the session's event: the stored organizer
    alone when there is one; otherwise ``assignedUserId`` (the member who
    made the session, the rule the transcript job uses) and then the member
    saving now, where today's code looked. ``(ids, stored)``."""
    stored = service.calendar_owner(session)
    if stored:
        return [stored], True
    out: list[str] = []
    for uid in (session.get("assignedUserId"), user_id):
        uid = str(uid or "").strip()
        if uid and uid not in out:
            out.append(uid)
    return out, False


async def _calendar_as(ctx: _Ctx, uid: str) -> CalendarClient | dict[str, Any]:
    """A new calendar client acting as member ``uid``'s mailbox, or a result
    dict saying why there is none."""
    if uid == ctx.user_id:
        return await _client_for_user(ctx.settings, ctx.client, uid, ctx.sa_info)
    ident = await _identity(ctx.client, uid, acting_user_id=ctx.user_id, cache=ctx.identities)
    if not ident["mailbox"]:
        who = ident["name"] or "another member"
        return {
            "ok": False, "organizerGone": True,
            "error": (f"the calendar event is on the calendar of {who}, who has no "
                      f"{abbr()} email address now, so it could not be changed. It "
                      f"was not moved to another calendar"),
        }
    return _client_for_mailbox(ctx.settings, ident["mailbox"], ctx.sa_info)


async def _organizer(ctx: _Ctx, event_id: str) -> tuple[CalendarClient | dict[str, Any], str]:
    """The calendar that holds the session's event, and its owner's user id.

    A stored organizer is used as it is. A session from before this feature
    has none: where both ``assignedUserId`` and the member saving have a
    mailbox, each calendar is asked for the event and the one that has it
    wins (one extra read, once: the organizer is then stored)."""
    candidates, stored = _organizer_candidates(ctx.session, ctx.user_id)
    if ctx.calendar is not None:  # the test seam
        return ctx.calendar, candidates[0]
    usable: list[tuple[str, CalendarClient]] = []
    problem: Optional[dict[str, Any]] = None
    for uid in candidates:
        got = await _calendar_as(ctx, uid)
        if isinstance(got, dict):
            problem = problem or got
        else:
            usable.append((uid, got))
    if not usable:
        return problem or {"ok": False, "error": "no calendar could be opened"}, candidates[0]
    if stored or len(usable) == 1:
        return usable[0][1], usable[0][0]
    for uid, cal in usable:
        try:
            event = await cal.get_event(event_id)
        except CalendarError as exc:
            if exc.kind == KIND_NOT_FOUND:
                continue
            return cal, uid  # the real request will report it
        if (event or {}).get("status") != "cancelled":
            return cal, uid
    return usable[0][1], usable[0][0]


async def _members_for(ctx: _Ctx, organizer_id: str) -> dict[str, str]:
    """Contact id -> chapter mailbox for the record's members, the member
    saving and the organizer (whose own Contact must resolve to the
    organizer's mailbox, so it is never invited to its own event)."""
    members = await _member_email_map(
        ctx.cfg, ctx.client, ctx.session, await ctx.parent(), ctx.user_id)
    if organizer_id and organizer_id != ctx.user_id:
        for reader in (ctx.client, service.contacts_system()):
            if reader is None:
                continue
            try:
                own = await cbm_member_email_map(
                    reader, ctx.cfg, None, acting_user_id=organizer_id)
            except Exception as exc:  # noqa: BLE001 — best-effort
                log.warning("organizer %s not classified: %s", organizer_id, exc)
                continue
            if own:
                members = {**own, **members}
                break
    return members


async def _store(ctx: _Ctx, values: dict[str, Any]) -> None:
    """Write the invitation's state to the session, as the member saving.
    Best-effort: a refused write is logged and reported as ``stateError`` in
    the answer, never raised."""
    session = ctx.session

    def same(a: Any, b: Any) -> bool:
        return (a in ("", None) and b in ("", None)) or a == b

    values = {k: v for k, v in values.items() if not same(session.get(k), v)}
    if values:
        try:
            await ctx.client.update(SESSION, session["id"], values)
        except Exception as exc:  # noqa: BLE001 — never break the saved session
            log.warning("invitation state not stored on session %s (%s): %s",
                        session.get("id"), ", ".join(sorted(values)), exc)
            ctx.state_error = True
        else:
            session.update(values)
    session["invitation"] = service.invitation_summary(session)


def _next_step(passing: bool) -> str:
    if passing:
        return "Wait a minute, then open the session and press Save session to try again."
    return ("Open the session and press Save session to try again. If that fails "
            "as well, report it from Help.")


async def _failed(
    ctx: _Ctx, exc: Optional[BaseException], *, stage: str, reason: str = "",
    ok: bool = False, extra: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """A failure put into words, stored on the session (``Not sent`` and the
    reason) and returned. ``stage`` says what failed: ``create`` (no event was
    made), ``invite`` (the event stands, nobody was invited), ``update``,
    ``cancel``, ``organizer`` (no calendar could be opened) or ``other``."""
    words = reason or failure_in_words(exc) if (reason or exc is not None) else (
        "The request failed for a reason the application did not expect.")
    passing = is_passing(exc) if exc is not None else False
    note = _note(words)
    was = ctx.start
    await _store(ctx, {INV_STATUS_FIELD: INV_NOT_SENT, INV_NOTE_FIELD: note})
    result: dict[str, Any] = {"ok": ok, "failed": stage, "reason": words, "passing": passing}
    if not ok:
        result["error"] = words if stage == "organizer" else f"{words} {_next_step(passing)}"
    if extra:
        result.update(extra)
    # One action-history entry per failure, not one per save that meets it again.
    if was.get("status") != INV_NOT_SENT or (was.get("note") or "") != note:
        result["action"] = ACTION_FAILED
    return result


async def _sync_invitations(ctx: _Ctx) -> dict[str, Any]:
    """The invitation path's outer shell: never raises, always answers with
    the invitation's state, and names the record for the action history."""
    ctx.start = dict(service.invitation_summary(ctx.session))
    try:
        result = await _reconcile(ctx)
        if not service.is_others_entry(ctx.session):  # their meeting, their setting (#178)
            await _follow_transcript_choice(ctx, result)
    except Exception as exc:  # noqa: BLE001 — never break the saved session
        log.warning("calendar sync failed for session %s: %s", ctx.session.get("id"), exc)
        from integrations.events import record_event

        await record_event(ctx.settings, "google_workspace", "calendar sync",
                           f"{type(exc).__name__}: {exc}")
        try:
            result = await _failed(ctx, exc, stage="other")
        except Exception as exc2:  # noqa: BLE001
            log.warning("invitation failure not recorded for session %s: %s",
                        ctx.session.get("id"), exc2)
            result = {"ok": False, "failed": "other", "reason": failure_in_words(exc),
                      "passing": is_passing(exc),
                      "error": f"{failure_in_words(exc)} {_next_step(is_passing(exc))}"}
    ctx.session["invitation"] = service.invitation_summary(ctx.session)
    result["invitation"] = dict(ctx.session["invitation"])
    if ctx.state_error:
        result["stateError"] = ("What happened to the invitation could not be recorded "
                                "on the session, so the session may show an older state.")
    if result.get("action"):
        result["parentId"] = await ctx.parent()
        result["fields"] = _field_changes(ctx)
    return result


def _field_changes(ctx: _Ctx) -> dict[str, dict[str, Any]]:
    """Old and new values for the action history (``details["fields"]``),
    each ``{"from", "to"}``, keyed by the words a reader sees."""
    out: dict[str, dict[str, Any]] = {}
    now = service.invitation_summary(ctx.session)

    def put(label: str, old: Any, new: Any) -> None:
        old = None if old in ("", None) else old
        new = None if new in ("", None) else new
        if old != new:
            out[label] = {"from": old, "to": new}

    put("Invitation status", ctx.start.get("status"), now.get("status"))
    put("Invitation note", ctx.start.get("note"), now.get("note"))
    put("Meeting transcribed", ctx.start.get("transcribed"), now.get("transcribed"))
    if not _same_text(ctx.start.get("message"), now.get("message")):
        put("Message to invitees", ctx.start.get("message"), now.get("message"))
    before = ctx.before
    if before is not None:
        for label, key in (("Title", "name"), ("Start", "dateStart"), ("End", "dateEnd"),
                           ("Status", "status")):
            put(label, before.get(key), ctx.session.get(key))
        old_names = sorted(n for n in before.get("attendeeNames") or [] if n)
        new_names = sorted(n for n in ctx.session.get("attendeeNames") or [] if n)
        if old_names != new_names:
            out["Attendees"] = {"from": old_names, "to": new_names}
    return out


# --- the transcript choice (#140, task 6; ruling SI7) ---------------------------
#
# Google opens a Meet transcript to every invitee in the host's organization
# (the plan's fact 40), so a chapter member invited to one session who is not
# on its record could read it in Google. The pop-up warns, and the member
# chooses; ``meetingTranscribed`` keeps the choice ("Yes", "No"; blank =
# today's rule, transcribed). Google's Meet interface switches automatic
# transcription off with ``autoTranscriptionGeneration = OFF``
# (``core.gmeet.MeetClient.disable_auto_transcription``).

TRANSCRIBE_YES = "Yes"
TRANSCRIBE_NO = "No"


def transcribed_choice(value: Any) -> Optional[bool]:
    """The stored ``meetingTranscribed`` as True, False or None (not set)."""
    if value == TRANSCRIBE_YES:
        return True
    if value == TRANSCRIBE_NO:
        return False
    return None


def _will_transcribe(ctx: _Ctx) -> bool:
    """Whether a Google Meet the application makes now is transcribed: the
    choice sent with the save, else the stored one, else today's rule (yes)."""
    choice = ctx.transcribe
    if choice is None:
        choice = transcribed_choice(ctx.start.get("transcribed"))
    return choice is not False


def _transcription_applies(settings: Any, link: str, has_event: bool) -> bool:
    """Whether the application sets transcription on this session's meeting:
    automatic transcripts are on for the chapter (``MEET_TRANSCRIPTS``) and
    the Google Meet is, or will be, the one the application generated (no
    link yet and no event, or a Google Meet link on the session's event)."""
    if not getattr(settings, "meet_transcripts", False):
        return False
    link = (link or "").strip()
    if not link:
        return not has_event
    return has_event and "meet.google.com" in link


async def _follow_transcript_choice(ctx: _Ctx, result: dict[str, Any]) -> None:
    """Keep the member's transcript choice on the session and, for a meeting
    that already existed, switch Google's automatic transcription to match.

    A meeting made by this save already followed the choice
    (:func:`_create_invited`). A switch that Google refuses leaves the stored
    choice as it was, because the meeting is not as chosen; the answer's
    ``transcription`` says so (``ok`` false, ``choice``, ``error``)."""
    want = ctx.transcribe
    if want is None:
        return
    session = ctx.session
    event_id = session.get(CAL_FIELD) or ""
    link = (session.get("videoMeetingLink") or "").strip()
    was_on = transcribed_choice(ctx.start.get("transcribed")) is not False
    made_now = bool(event_id) and not ctx.start.get("hasEvent")
    if "transcription" in result:
        result["transcription"] = dict(result["transcription"], choice=want)
    if (event_id and not made_now and want != was_on and ctx.sa_info
            and session.get("status") == "Scheduled"
            and _transcription_applies(ctx.settings, link, True)):
        mailbox = ctx.organizer_mailbox
        if not mailbox:
            cal, _uid = await _organizer(ctx, event_id)
            mailbox = "" if isinstance(cal, dict) else (getattr(cal, "mailbox", "") or "")
        if mailbox:
            switched = await _enable_transcription(
                ctx.settings, ctx.sa_info, mailbox, link, on=want)
        else:
            switched = {"ok": False, "error": "the organizer's calendar could not be opened"}
        result["transcription"] = dict(switched, choice=want)
        if not switched.get("ok"):
            log.warning("transcript choice %s not applied on session %s: %s",
                        "on" if want else "off", session.get("id"), switched.get("error"))
            return
    await _store(ctx, {TRANSCRIBED_FIELD: TRANSCRIBE_YES if want else TRANSCRIBE_NO})


async def _reconcile(ctx: _Ctx) -> dict[str, Any]:
    """Bring the session's calendar event into line with the save, following
    the member's choice.

    ``ctx.invitation`` is the choice sent with the save:

    * ``None`` (the page sent none): as before this feature, a relevant save
      creates or changes the event and Google emails the invitees; two
      things differ. A session whose state is *Not invited* gets no event,
      and a save that changed nothing the invitees see makes no request.
      A session whose state is *Not sent* is tried again at every save.
    * ``send``: the same, and also sends where the state is *Not invited* or
      *Not notified*.
    * ``withoutNotifying``: an existing event is changed and Google emails
      nobody; state *Not notified*. With no event it means ``withoutInviting``.
    * ``withoutInviting``: no event is made; state *Not invited*. With an
      event it means ``withoutNotifying`` (the event cannot be left behind
      the session).

    ``ctx.force`` (the Send endpoint) sends whatever changed.
    A cancel always tells the invitees, as before."""
    session = ctx.session
    sid = session["id"]
    status = session.get("status") or ""
    event_id = session.get(CAL_FIELD) or ""
    stored = ctx.start
    choice = ctx.invitation
    given = _clean_message(ctx.message) if ctx.message is not None else None
    message_changed = bool(given) and not _same_text(given, stored.get("message"))
    relevant = (ctx.is_new or bool(set(ctx.changes) & _RELEVANT)
                or ctx.attendees_changed or message_changed)
    quiet = choice in (INVITE_WITHOUT_NOTIFYING, INVITE_WITHOUT_INVITING)

    if ctx.force and status != "Scheduled":
        return {"ok": False, "refused": True,
                "error": ("Only a session whose status is Scheduled has an "
                          "invitation, so nothing was sent.")}

    if event_id and service.is_others_entry(session):
        return await _others_entry(ctx, event_id, relevant)

    if status == "Cancelled":
        if not event_id:
            return {"ok": True, "skipped": True}
        cal, _organizer_id = await _organizer(ctx, event_id)
        if isinstance(cal, dict):
            return cal if cal.get("sandbox") else await _problem(ctx, cal)
        try:
            await cal.delete_event(event_id)
        except Exception as exc:  # noqa: BLE001
            log.warning("calendar event %s (session %s) not cancelled: %s", event_id, sid, exc)
            return await _failed(ctx, exc, stage="cancel")
        # The cancellation went out: when and by whom are kept in the
        # sent fields, so the Invitation section can say "Cancelled … by …"
        # (#140, the repair round; who sent the invitation before is in the
        # session's History).
        clear: dict[str, Any] = {
            CAL_FIELD: None, ORGANIZER_FIELD: None,
            INV_STATUS_FIELD: None, INV_NOTE_FIELD: None,
            INV_SENT_AT_FIELD: _now_stamp(), INV_SENT_BY_FIELD: await _sender(ctx),
        }
        if "meet.google.com" in (session.get("videoMeetingLink") or ""):
            clear["videoMeetingLink"] = None
        await ctx.client.update(SESSION, sid, clear)
        session.update(clear)
        return {"ok": True, "cancelled": True, "action": ACTION_CANCELLED}

    if status != "Scheduled":
        return {"ok": True, "skipped": True}

    if not event_id:
        if quiet:
            values: dict[str, Any] = {INV_STATUS_FIELD: INV_NOT_INVITED, INV_NOTE_FIELD: None}
            if given:
                values[INV_MESSAGE_FIELD] = given
            await _store(ctx, values)
            out: dict[str, Any] = {"ok": True, "skipped": True, "declined": True}
            if stored.get("status") != INV_NOT_INVITED:
                out["action"] = ACTION_NOT_INVITED
            return out
        if stored.get("status") == INV_NOT_INVITED and choice != INVITE_SEND and not ctx.force:
            # Saved without an invitation: it stays uninvited until the member
            # sends one (the plan's fact 29).
            if message_changed:
                await _store(ctx, {INV_MESSAGE_FIELD: given})
            return {"ok": True, "skipped": True, "notInvited": True}
        wanted = (ctx.force or choice == INVITE_SEND or relevant
                  or stored.get("status") == INV_NOT_SENT)
        if not session.get("dateStart"):
            if ctx.force:
                return {"ok": False, "refused": True,
                        "error": "The session has no start time, so no invitation was sent."}
            return {"ok": True, "skipped": True}
        if not wanted:
            return {"ok": True, "skipped": True}
        if _starts_in_past(session.get("dateStart")):
            if ctx.force:
                return {"ok": False, "refused": True, "past": True,
                        "error": ("The session's start is in the past, so no "
                                  "invitation was sent.")}
            return {"ok": True, "skipped": True, "past": True}
        # A new event belongs to the member saving now.
        cal = ctx.calendar or await _client_for_user(
            ctx.settings, ctx.client, ctx.user_id, ctx.sa_info)
        if isinstance(cal, dict):
            return cal if cal.get("sandbox") else await _problem(ctx, cal)
        return await _create_invited(ctx, cal, given)

    # --- the session has an event ---
    if quiet:
        act, send = relevant, "none"
    else:
        act = (ctx.force or relevant or stored.get("status") == INV_NOT_SENT
               or (choice == INVITE_SEND and stored.get("status") == INV_NOT_NOTIFIED))
        send = "all"
    if not act:
        return {"ok": True, "skipped": True}
    cal, organizer_id = await _organizer(ctx, event_id)
    if isinstance(cal, dict):
        return cal if cal.get("sandbox") else await _problem(ctx, cal)
    ctx.organizer_mailbox = getattr(cal, "mailbox", "") or ""
    members = await _members_for(ctx, organizer_id)
    former = await _former_contact_ids(ctx.cfg, ctx.client, session, await ctx.parent())
    invited, left = _classify(session, cal.mailbox, members, former)
    start, end = event_times(session.get("dateStart"), session.get("dateEnd"))
    body: dict[str, Any] = {
        "summary": _summary(session),
        "start": start,
        "end": end,
        "attendees": [{"email": p["email"]} for p in invited],
    }
    text = None
    if given is not None:
        # The message was sent with the save: it becomes the description.
        # Sent empty, the chapter's standard message is used.
        text = given
        if not text:
            who = await _identity(ctx.client, organizer_id, acting_user_id=ctx.user_id,
                                  actor_name=ctx.actor_name, cache=ctx.identities)
            text = standard_message(ctx.settings, member=who["name"], member_email=cal.mailbox,
                                    has_link=bool((session.get("videoMeetingLink") or "").strip()))
        body["description"] = _description(text, session)
    try:
        await cal.patch_event(event_id, body, send_updates=send)
    except Exception as exc:  # noqa: BLE001
        log.warning(
            "calendar event %s (session %s) not changed on the calendar of %s after "
            "%d attempt(s): %s", event_id, sid, getattr(cal, "mailbox", "?"),
            getattr(exc, "attempts", 1), exc)
        return await _failed(ctx, exc, stage="update")
    values = {
        ORGANIZER_FIELD: organizer_id,
        INV_STATUS_FIELD: INV_SENT if send == "all" else INV_NOT_NOTIFIED,
        INV_SENT_AT_FIELD: _now_stamp(),
        INV_SENT_BY_FIELD: await _sender(ctx),
        INV_NOTE_FIELD: None,
    }
    if text is not None:
        values[INV_MESSAGE_FIELD] = text
    await _store(ctx, values)
    if send == "none":
        action = ACTION_NOT_NOTIFIED
    elif stored.get("status") in (INV_NOT_SENT, INV_NOT_INVITED):
        action = ACTION_SENT
    else:
        action = ACTION_UPDATED
    return {"ok": True, "eventId": event_id, "updated": True, "notified": send == "all",
            "action": action, "invited": invited, "notInvited": left}


async def _others_entry_unmarked(
    settings: Any, cfg: DomainConfig, client: SessionClient, user_id: str,
    session: dict[str, Any], changes: dict[str, Any], *, sa_info: dict[str, Any],
    is_new: bool, parent_id: Optional[str], calendar: Optional[CalendarClient],
) -> Optional[dict[str, Any]]:
    """The rule of :func:`_others_entry` where session invitations are not
    present (``SESSION_INVITATIONS`` off), so the session was read without
    :data:`ORGANIZER_FIELD`. That one field is read here, only for a session
    that holds an event id and only when its event is about to be changed.
    None = not another person's entry: the caller goes on as before.

    A read that fails changes nothing at Google: whose entry it is, is not
    known. Nothing is added to the action history, as for every save on this
    path."""
    fields = await client.metadata(f"entityDefs.{SESSION}.fields") or {}
    if ORGANIZER_FIELD not in fields:
        return None  # nothing can have been tied here
    try:
        rec = await client.get(SESSION, session["id"], select=ORGANIZER_FIELD)
    except Exception as exc:  # noqa: BLE001 — the session itself is saved
        log.warning("session %s: whose calendar entry it is was not read: %s",
                    session.get("id"), exc)
        return {"ok": False, "error": (
            "it could not be checked whose calendar the event is on, so the event was "
            "not changed — save again to retry")}
    if not service.is_others_entry(rec):
        return None
    ctx = _Ctx(
        settings=settings, cfg=cfg, client=client, user_id=user_id,
        session={**session, ORGANIZER_FIELD: rec[ORGANIZER_FIELD]}, changes=changes,
        sa_info=sa_info, attendees_changed=False, is_new=is_new, parent_id=parent_id,
        calendar=calendar, invitation=None, message=None, before=None, actor_name="",
        force=False)
    # The page sends the attendees with every save on this path, so they are
    # not taken as a change here: a save of the notes gives no notice.
    result = await _others_entry(
        ctx, session[CAL_FIELD], relevant=bool(set(changes) & _RELEVANT))
    result.pop("action", None)
    return result


async def _others_entry(ctx: _Ctx, event_id: str, relevant: bool) -> dict[str, Any]:
    """A save or a send of a session tied to an entry ANOTHER person organizes
    (#178, ruling CW3): Google is asked to change nothing, ever, and nothing
    is stored, so a cancelled session keeps the id and the entry raises no new
    Reminder. The entry is read, best-effort, only to say whose it is.

    ``notice`` says what the member should ask for. It is absent when the
    entry already stands as the session does: moved to the same time, or
    gone where the session is cancelled."""
    session, status = ctx.session, ctx.session.get("status") or ""
    cancelled = status == "Cancelled"
    if not ctx.force and (
            status not in ("Scheduled", "Cancelled") or not relevant
            or (cancelled and "status" not in ctx.changes)):
        return {"ok": True, "skipped": True, "othersEntry": True}
    entry: Optional[dict[str, Any]] = None
    gone = False
    cal, _uid = await _organizer(ctx, event_id)
    if not isinstance(cal, dict):
        try:
            entry = await cal.get_meeting(event_id)
            gone = entry["cancelled"]
        except CalendarError as exc:
            gone = exc.kind == KIND_NOT_FOUND
            log.info("session %s: another person's calendar entry not read: %s",
                     session.get("id"), exc)
    whose = "on another person's calendar"
    if entry:
        who = entry["organizer"]
        saver = await _identity(ctx.client, ctx.user_id, acting_user_id=ctx.user_id,
                                cache=ctx.identities)
        name = who["name"] or next(
            (d.get("name") for d in session.get("attendeeDetails") or []
             if (d.get("email") or "").strip().lower() == who["email"]), "") or who["email"]
        if who["email"] and who["email"] == saver["mailbox"]:
            whose = ""   # a co-mentor or co-manager who organizes it is saving
        elif name:
            whose = f"on {name}'s calendar"
    moved = bool(set(ctx.changes) & {"dateStart", "dateEnd"})
    verb = "cancel" if cancelled else "move" if moved else "change"
    result: dict[str, Any] = {"ok": True, "skipped": True, "othersEntry": True}
    if whose:
        notice = f"This meeting is {whose}. Ask them to {verb} it there."
    else:
        notice = f"This meeting is on your own Google Calendar. {verb.capitalize()} it there."
    if ctx.force:
        return {**result, "ok": False, "refused": True,
                "error": f"Nothing was sent. {notice}"}
    in_step = gone if cancelled else (
        set(ctx.changes) & _RELEVANT <= {"dateStart", "dateEnd"} and moved
        and not ctx.attendees_changed and entry is not None and not gone
        and entry["start"] == session.get("dateStart")
        and entry["end"] == session.get("dateEnd"))
    if not in_step:
        result["notice"] = notice
    result["action"] = ACTION_OTHERS_ENTRY
    return result


def _description(text: str, session: dict[str, Any]) -> str:
    """The event's description: the message, and for a hand-typed meeting
    link the same "Join:" line ``build_event_body`` adds on a create."""
    link = (session.get("videoMeetingLink") or "").strip()
    if link and "meet.google.com" not in link:
        return f"{text}\nJoin: {link}".strip()
    return text


async def _sender(ctx: _Ctx) -> str:
    """The name of the member saving, for ``invitationSentBy``."""
    who = await _identity(ctx.client, ctx.user_id, acting_user_id=ctx.user_id,
                          actor_name=ctx.actor_name, cache=ctx.identities)
    return (who["name"] or "")[:_SENT_BY_MAX]


async def _problem(ctx: _Ctx, problem: dict[str, Any]) -> dict[str, Any]:
    """No calendar could be opened (the member, or the organizer, has no
    chapter mailbox): said in words, stored, and returned in the shape the
    path above returns it."""
    words = _sentence(problem.get("error") or "no calendar could be opened")
    return await _failed(ctx, None, stage="organizer", reason=words,
                         extra={k: v for k, v in problem.items() if k not in ("ok", "error")})


async def _create_invited(ctx: _Ctx, cal: CalendarClient, given: Optional[str]) -> dict[str, Any]:
    """Make the session's event on the calendar of the member saving, record
    its id and its organizer, then invite. The order is the one above
    (id before invite), so a failure can never leave an invited event the
    session does not know."""
    session = ctx.session
    sid = session["id"]
    existing_link = (session.get("videoMeetingLink") or "").strip()
    wants_meet = not existing_link
    who = await _identity(ctx.client, ctx.user_id, acting_user_id=ctx.user_id,
                          actor_name=ctx.actor_name, cache=ctx.identities)
    text = given or standard_message(ctx.settings, member=who["name"], member_email=cal.mailbox)
    members = await _members_for(ctx, ctx.user_id)
    former = await _former_contact_ids(ctx.cfg, ctx.client, session, await ctx.parent())
    invited, left = _classify(session, cal.mailbox, members, former)
    body = build_event_body(
        summary=_summary(session),
        description=text,
        date_start=session.get("dateStart"),
        date_end=session.get("dateEnd"),
        attendee_emails=[],
        request_id=f"cbm-{sid}-{uuid.uuid4().hex[:8]}" if wants_meet else None,
        external_link=existing_link or None,
    )
    try:
        event = await cal.create_event(body, send_updates="none")
    except Exception as exc:  # noqa: BLE001
        log.warning("calendar event not made for session %s on the calendar of %s after "
                    "%d attempt(s): %s", sid, getattr(cal, "mailbox", "?"),
                    getattr(exc, "attempts", 1), exc)
        return await _failed(ctx, exc, stage="create")
    link = meet_link(event)
    if wants_meet and not link:
        await asyncio.sleep(1)
        try:
            link = meet_link(await cal.get_event(event["id"]))
        except CalendarError:
            pass
        if not link:
            log.warning("Meet link still pending for event %s (session %s)", event.get("id"), sid)

    write_back: dict[str, Any] = {CAL_FIELD: event["id"], ORGANIZER_FIELD: ctx.user_id}
    if wants_meet and link:
        write_back["videoMeetingLink"] = link
    try:
        await ctx.client.update(SESSION, sid, write_back)
    except Exception as exc:  # noqa: BLE001 — roll the uninvited event back
        log.warning("event id write-back failed for session %s (event %s) — deleting "
                    "the uninvited event: %s", sid, event.get("id"), exc)
        try:
            await cal.delete_event(event["id"], send_updates="none")
        except Exception as exc2:  # noqa: BLE001
            log.warning("orphan event %s could not be deleted: %s", event.get("id"), exc2)
        return await _failed(
            ctx, None, stage="create",
            reason=("The calendar event could not be recorded on the session, so it "
                    "was removed before anyone was invited."))
    session.update(write_back)
    result: dict[str, Any] = {"ok": True, "eventId": event["id"], "meetLink": link,
                              "invited": invited, "notInvited": left}
    invite_exc: Optional[BaseException] = None
    if invited:
        try:
            await cal.patch_event(
                event["id"], {"attendees": [{"email": p["email"]} for p in invited]},
                send_updates="all")
        except Exception as exc:  # noqa: BLE001 — event + id are safe; invites aren't
            log.warning(
                "attendee invitations failed for event %s (session %s) after %d "
                "attempt(s), %d invitee(s) not invited: %s",
                event.get("id"), sid, getattr(exc, "attempts", 1), len(invited), exc)
            invite_exc = exc
    if (wants_meet and link and ctx.sa_info
            and getattr(ctx.settings, "meet_transcripts", False)):
        if _will_transcribe(ctx):
            result["transcription"] = await _enable_transcription(
                ctx.settings, ctx.sa_info, cal.mailbox, link)
        else:
            # "Do not transcribe this meeting" (SI7): the switch-on is skipped.
            result["transcription"] = {"ok": True, "enabled": False, "skipped": True}
    if invite_exc is not None:
        await _store(ctx, {INV_MESSAGE_FIELD: text})
        failed = await _failed(ctx, invite_exc, stage="invite", ok=True)
        result.update(failed)
        result["inviteError"] = _invite_error(invite_exc)
        return result
    await _store(ctx, {
        INV_STATUS_FIELD: INV_SENT,
        INV_SENT_AT_FIELD: _now_stamp(),
        INV_SENT_BY_FIELD: await _sender(ctx),
        INV_NOTE_FIELD: None,
        INV_MESSAGE_FIELD: text,
    })
    result["action"] = ACTION_SENT
    return result


# --- the preview and the read of replies (read-only; nothing is recorded) -----

_PREVIEW_FIELDS = ("name", "dateStart", "dateEnd", "status", "videoMeetingLink", "sessionType")


def _when_words(stamp: Any, time_zone: str = "") -> str:
    """A CRM UTC stamp as "Wed, Dec 16, 2:00 PM" in ``time_zone`` (an IANA
    name the page sends); with none, or an unknown one, in UTC and marked."""
    try:
        when = datetime.strptime(str(stamp), "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return str(stamp or "no time")
    suffix = " UTC"
    if time_zone:
        try:
            from zoneinfo import ZoneInfo

            when = when.astimezone(ZoneInfo(time_zone))
            suffix = ""
        except Exception:  # noqa: BLE001 — an unknown zone name: say UTC
            pass
    return (f"{when:%a}, {when:%b} {when.day}, {when.hour % 12 or 12}:{when:%M} "
            f"{when:%p}{suffix}")


def _minutes(start: Any, end: Any) -> Optional[int]:
    try:
        a = datetime.strptime(str(start), "%Y-%m-%d %H:%M:%S")
        b = datetime.strptime(str(end), "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return None
    return int((b - a).total_seconds() // 60) if b > a else None


async def _calendar_ready(settings: Any, session: dict[str, Any]) -> tuple[Optional[dict], str]:
    """``(service account, "")`` when the calendar hook can act, else
    ``(None, why)``."""
    if not getattr(settings, "gcal_events", False):
        return None, "Google Calendar events are switched off on this system."
    try:
        from comms.service import get_service_account

        sa_info = await get_service_account(settings)
    except Exception as exc:  # noqa: BLE001
        log.warning("service account not read: %s", exc)
        sa_info = None
    if sa_info is None:
        return None, "No Google service account is set up on this system."
    if not session.get("googleCalendarEventIdFieldExists"):
        return None, "This system cannot record a calendar event on a session yet."
    return sa_info, ""


async def invitation_preview(
    settings: Any,
    cfg: DomainConfig,
    client: SessionClient,
    user_id: str,
    *,
    session_id: Optional[str] = None,
    parent_id: Optional[str] = None,
    changes: Optional[dict[str, Any]] = None,
    attendees: Optional[list[str]] = None,
    message: Optional[str] = None,
    actor_name: str = "",
    time_zone: str = "",
) -> dict[str, Any]:
    """What saving the session as the form now stands would send, for the
    "Send invitation" and "Send update" pop-ups (#140, SI5). Read-only: it
    writes nothing and records nothing, and asks Google nothing, but for a
    session tied to an entry the member typed and never updated since (#178):
    that entry is read, and what the update will replace is said.

    ``changes`` are the form's unsaved values, ``attendees`` its ticked
    contact ids (None = as stored), ``message`` the message box (None = as
    stored, or the standard message). ``{"enabled": False}`` where session
    invitations are not present."""
    changes = changes or {}
    if session_id:
        stored = await service.get_session(client, session_id)
        enabled = bool(stored.get("invitationsEnabled"))
    else:
        fields = await client.metadata(f"entityDefs.{SESSION}.fields")
        enabled = service.invitations_switch_on() and service.invitation_fields_present(fields)
        stored = {"googleCalendarEventIdFieldExists": CAL_FIELD in (fields or {})}
    if not enabled:
        return {"enabled": False}

    draft = dict(stored)
    for key in _PREVIEW_FIELDS:
        if key in changes:
            draft[key] = changes[key]
    if not session_id:
        draft.setdefault("status", "Scheduled")
    state = service.invitation_summary(stored)
    event_id = stored.get(CAL_FIELD) or ""

    # Who is ticked: the stored rows for people already on the session, a
    # read of the Contact (as the member) for anyone newly ticked.
    known = {str(d.get("id")): d for d in stored.get("attendeeDetails") or []}
    ids = [str(i) for i in attendees] if attendees is not None else list(known)
    details: list[dict[str, Any]] = []
    for cid in dict.fromkeys(ids):
        if cid in known:
            details.append(known[cid])
            continue
        try:
            c = await client.get(service.CONTACT, cid, select="name,emailAddress,cContactType")
            details.append(service._attendee_row({**c, "id": cid}))
        except Exception as exc:  # noqa: BLE001 — named, not invited
            log.warning("preview: contact %s not read: %s", cid, exc)
            details.append({"id": cid, "name": "", "unreadable": True})
    draft["attendeeDetails"] = details

    pid = parent_id
    if not pid and session_id:
        try:
            pid = (await client.get(SESSION, session_id, select=cfg.session_parent_fk)
                   ).get(cfg.session_parent_fk)
        except Exception as exc:  # noqa: BLE001
            log.warning("preview: no parent readable for session %s: %s", session_id, exc)

    # Whose calendar: the event's organizer when there is an event, else the
    # member saving (a new event is theirs).
    organizer_id = user_id
    if event_id:
        organizer_id = _organizer_candidates(stored, user_id)[0][0]
    cache: dict[str, dict[str, Any]] = {}
    who = await _identity(client, organizer_id, acting_user_id=user_id,
                          actor_name=actor_name, cache=cache)
    mailbox = who["mailbox"] or ""
    problem = ""
    others_entry = bool(event_id) and service.is_others_entry(stored)
    _sa, why = await _calendar_ready(settings, stored)
    if why:
        problem = why
    elif not mailbox:
        problem = (f"Your profile has no {abbr()} email address, so no calendar event "
                   f"can be made." if organizer_id == user_id else
                   f"The calendar event is on the calendar of {who['name'] or 'another member'}, "
                   f"who has no {abbr()} email address now, so it cannot be changed.")

    members: dict[str, str] = {}
    try:
        members = await cbm_member_email_map(client, cfg, pid, acting_user_id=user_id,
            attendees=details)
        if organizer_id != user_id:
            for reader in (client, service.contacts_system()):
                if reader is None:
                    continue
                own = await cbm_member_email_map(reader, cfg, None, acting_user_id=organizer_id)
                if own:
                    members = {**own, **members}
                    break
    except Exception as exc:  # noqa: BLE001 — as in the save: best-effort
        log.warning("preview: members not classified: %s", exc)
    former: set[str] = set()
    if pid:
        former = await _former_contact_ids(cfg, client, {"id": session_id or ""}, pid)
    invited, left = _classify(draft, mailbox, members, former)

    link = (draft.get("videoMeetingLink") or "").strip()
    # An event that is there gets no Meet link from an update, so with none on
    # the session the invitation holds none (#180).
    standard = standard_message(settings, member=who["name"], member_email=mailbox,
                                has_link=bool(link) or not event_id)
    if message is not None:
        text = _clean_message(message) or standard
    else:
        text = state.get("message") or standard

    # What changed, in words, one change per line (only against a saved session).
    words: list[str] = []
    items: list[dict[str, Any]] = []
    if session_id:
        if (draft.get("name") or "") != (stored.get("name") or ""):
            words.append(f"Title: {draft.get('name') or '(none)'}, was {stored.get('name') or '(none)'}")
            items.append({"what": "title", "from": stored.get("name"), "to": draft.get("name")})
        if (draft.get("dateStart") or "") != (stored.get("dateStart") or ""):
            words.append(f"Time: {_when_words(draft.get('dateStart'), time_zone)}, "
                         f"was {_when_words(stored.get('dateStart'), time_zone)}")
            items.append({"what": "time", "from": stored.get("dateStart"),
                          "to": draft.get("dateStart")})
        old_len = _minutes(stored.get("dateStart"), stored.get("dateEnd"))
        new_len = _minutes(draft.get("dateStart"), draft.get("dateEnd"))
        if old_len and new_len and old_len != new_len:
            words.append(f"Length: {new_len} minutes, was {old_len} minutes")
            items.append({"what": "length", "from": old_len, "to": new_len})
        if attendees is not None:
            names = {str(d.get("id")): (d.get("name") or "") for d in details}
            for cid in ids:
                if cid not in known:
                    words.append(f"Added: {names.get(cid) or 'a contact'}")
                    items.append({"what": "added", "id": cid, "name": names.get(cid)})
            for cid, d in known.items():
                if cid not in ids:
                    words.append(f"Removed: {d.get('name') or 'a contact'}")
                    items.append({"what": "removed", "id": cid, "name": d.get("name")})
        if message is not None and _clean_message(message) and not _same_text(
                message, state.get("message")):
            words.append("The message was changed")
            items.append({"what": "message"})

    status = draft.get("status") or ""
    past = _starts_in_past(draft.get("dateStart"))
    if others_entry or (problem and not event_id):
        kind = "none"  # another person's entry is never changed (#178)
    elif status == "Cancelled":
        kind = "cancel" if event_id else "none"
    elif status != "Scheduled":
        kind = "none"
    elif not event_id:
        kind = "invitation" if draft.get("dateStart") and not past else "none"
    else:
        kind = "update" if words or state.get("status") in (INV_NOT_SENT, INV_NOT_NOTIFIED) else "none"
    # A tied entry never updated from here still holds what the member typed
    # (#178, ruling CW3). ``kind`` is settled above, from the form alone, so a
    # save of the notes opens no pop-up.
    tied = (bool(event_id) and not others_entry and not state.get("status")
            and bool(state.get("organizerId")))
    if tied and mailbox and _sa is not None:
        gone = await _say_replaced(
            settings, _sa, mailbox, event_id, stored, draft, invited,
            _classify(stored, mailbox, members, former)[0], words, items, time_zone)
        problem = problem or gone
    transcript = await _transcript_question(
        settings, cfg, client, pid, invited, link=link, has_event=bool(event_id),
        current=state.get("transcribed"))
    return {
        "enabled": True,
        # "invitation" = the Send invitation pop-up applies; "update" = Send
        # update; "cancel" = the save cancels the event and tells the
        # invitees; "none" = the save makes no calendar request.
        "kind": kind,
        "status": state.get("status"),
        "hasEvent": bool(event_id),
        "past": past,
        "organizer": {"userId": organizer_id, "name": who["name"], "mailbox": mailbox or None,
                      "isYou": organizer_id == user_id},
        "problem": problem or None,
        "invited": invited,
        "notInvited": left,
        "title": _summary(draft),
        "dateStart": draft.get("dateStart"),
        "dateEnd": draft.get("dateEnd"),
        "meetingLink": link or None,
        "meetWillBeMade": not link and not event_id,
        "message": text,
        "standardMessage": standard,
        "changes": words,
        "changeItems": items,
        "transcript": transcript,
        **({"othersEntry": True} if others_entry else {}),
        **({"tied": True} if tied else {}),
    }


async def _say_replaced(
    settings: Any, sa_info: dict[str, Any], mailbox: str, event_id: str,
    stored: dict[str, Any], draft: dict[str, Any], invited: list[dict[str, Any]],
    known: list[dict[str, Any]], words: list[str], items: list[dict[str, Any]], time_zone: str,
) -> str:
    """Add to ``words`` and ``items``, in place, what an update will replace in
    a calendar entry the member typed (#178): its title, its time and length
    where they are not the session's, and each guest who will not be on it.
    A line that already says the same change of the form gives way. ``known``
    are the session's saved invitees, for a guest's name. Returns the problem
    in words when the entry is gone, else ""."""
    cal = _client_for_mailbox(settings, mailbox, sa_info)
    if isinstance(cal, dict):
        return ""
    unread = ("The entry in Google Calendar could not be read, so what this update "
              "replaces there is not listed")
    try:
        entry = await cal.get_meeting(event_id)
    except CalendarError as exc:
        if exc.kind == KIND_NOT_FOUND:
            return "This meeting is no longer in Google Calendar, so no update can be sent."
        log.info("preview: tied calendar entry not read: %s", exc)
        words.append(unread)
        items.append({"what": "unread"})
        return ""
    if entry["cancelled"]:
        return "This meeting is no longer in Google Calendar, so no update can be sent."

    def drop(what: str, cid: Optional[str] = None) -> None:
        for i in range(len(items) - 1, -1, -1):
            if items[i]["what"] == what and (cid is None or items[i].get("id") == cid):
                del items[i], words[i]

    title = _summary(draft)
    if entry["title"] != title:
        drop("title")
        words.append(f"Title in Google Calendar: '{entry['title'] or 'no title'}' becomes '{title}'")
        items.append({"what": "title", "from": entry["title"], "to": title})
    if entry["start"] and draft.get("dateStart"):
        if entry["start"] not in (draft["dateStart"], stored.get("dateStart")):
            drop("time")
        if entry["start"] != draft["dateStart"] and not any(i["what"] == "time" for i in items):
            words.append(f"Time in Google Calendar: {_when_words(entry['start'], time_zone)} "
                         f"becomes {_when_words(draft['dateStart'], time_zone)}")
            items.append({"what": "time", "from": entry["start"], "to": draft["dateStart"]})
        old, new = _minutes(entry["start"], entry["end"]), _minutes(
            draft["dateStart"], draft.get("dateEnd"))
        if old and new and old != new and not any(i["what"] == "length" for i in items):
            words.append(f"Length in Google Calendar: {old} minutes becomes {new} minutes")
            items.append({"what": "length", "from": old, "to": new})
    staying = {p["email"] for p in invited} | {mailbox}
    names = {p["email"]: p for p in known}
    for guest in entry["guests"]:
        if guest["email"] in staying:
            continue
        person = names.get(guest["email"]) or {}
        if person.get("id"):
            drop("removed", person["id"])
        name = person.get("name") or guest["name"]
        words.append("Guest removed: " + (f"{name}, {guest['email']}" if name else guest["email"]))
        items.append({"what": "removed", "id": person.get("id"), "name": name or guest["email"]})
    return ""


async def _transcript_question(
    settings: Any, cfg: DomainConfig, client: SessionClient, parent_id: Optional[str],
    invited: list[dict[str, Any]], *, link: str, has_event: bool, current: Any,
) -> dict[str, Any]:
    """The pop-up's transcript warning (#140, task 6; ruling SI7).

    ``people``: each invited chapter member who is not on the record (not
    one of its members, nor a contact of it), who could open the meeting's
    transcript in Google. ``warn``: true only when there is such a person
    AND the meeting would be transcribed (the application sets the meeting's
    transcription and the stored choice is not "No"). ``current``: the
    stored choice, "Yes", "No" or None. When the record's people cannot be
    read, every invited chapter member is named: a warning too many is safer
    than one missing."""
    applies = _transcription_applies(settings, link, has_event)
    choice = transcribed_choice(current)
    transcribed = applies and choice is not False
    people: list[dict[str, Any]] = []
    members = [p for p in invited if p.get("member")]
    if applies and members:
        on_record: set[str] = set()
        if parent_id:
            try:
                got = await service.record_people(cfg, client, parent_id)
                on_record = got["members"] | got["contacts"] | got["former"]
            except Exception as exc:  # noqa: BLE001 — warn about everyone
                log.warning("preview: the record's people not read for the transcript "
                            "warning: %s", exc)
        people = [{"id": p["id"], "name": p.get("name") or p["email"], "email": p["email"]}
                  for p in members if p["id"] not in on_record]
    return {
        "applies": applies,
        "transcribed": transcribed,
        "current": choice,
        "people": people,
        "warn": bool(people) and transcribed,
    }


async def invitation_state(
    settings: Any, cfg: DomainConfig, client: SessionClient, user_id: str, session_id: str,
) -> dict[str, Any]:
    """The saved session's "Invitation" section: the stored state, who is
    invited at which address, and each invitee's answer read from Google now.

    The answers are best-effort: when Google cannot be read (or there is no
    event) ``repliesRead`` is False, every ``answer`` is None, and there is no
    error: the page says "The answers could not be read just now." """
    session = await service.get_session(client, session_id)
    if not session.get("invitationsEnabled"):
        return {"enabled": False}
    state = service.invitation_summary(session)
    event_id = session.get(CAL_FIELD) or ""
    candidates, stored = _organizer_candidates(session, user_id)
    organizer_id = candidates[0] if event_id else (state.get("organizerId") or user_id)
    cache: dict[str, dict[str, Any]] = {}

    pid = None
    try:
        pid = (await client.get(SESSION, session_id, select=cfg.session_parent_fk)
               ).get(cfg.session_parent_fk)
    except Exception as exc:  # noqa: BLE001
        log.warning("invitation state: no parent readable for session %s: %s", session_id, exc)

    replies: Optional[dict[str, str]] = None
    sa_info, _why = await _calendar_ready(settings, session)
    if event_id and sa_info is not None:
        for uid in candidates:
            try:
                who = await _identity(client, uid, acting_user_id=user_id, cache=cache)
                if not who["mailbox"]:
                    continue
                cal = _client_for_mailbox(settings, who["mailbox"], sa_info)
                if isinstance(cal, dict):
                    continue
                replies = await cal.get_replies(event_id)
                organizer_id = uid
                break
            except Exception as exc:  # noqa: BLE001 — quiet by design
                log.info("invitation replies not read for session %s as %s: %s",
                         session_id, uid, exc)

    who = await _identity(client, organizer_id, acting_user_id=user_id, cache=cache)
    mailbox = who["mailbox"] or ""
    members: dict[str, str] = {}
    try:
        members = await cbm_member_email_map(client, cfg, pid, acting_user_id=user_id,
            attendees=session.get("attendeeDetails"))
        if organizer_id != user_id:
            for reader in (client, service.contacts_system()):
                if reader is None:
                    continue
                own = await cbm_member_email_map(reader, cfg, None, acting_user_id=organizer_id)
                if own:
                    members = {**own, **members}
                    break
    except Exception as exc:  # noqa: BLE001
        log.warning("invitation state: members not classified: %s", exc)
    former = await _former_contact_ids(cfg, client, session, pid) if pid else set()
    invited, left = _classify(session, mailbox, members, former)
    matched: set[str] = set()
    for p in invited:
        p["answer"] = (replies or {}).get(p["email"]) if replies is not None else None
        p["onEvent"] = (p["email"] in replies) if replies is not None else None
        matched.add(p["email"])
    others = [{"email": e, "answer": a} for e, a in (replies or {}).items()
              if e not in matched and e != mailbox]
    return {
        "enabled": True,
        **state,
        "organizer": {"userId": organizer_id, "name": who["name"], "mailbox": mailbox or None,
                      "isYou": organizer_id == user_id, "stored": stored},
        "invitees": invited,
        "notInvited": left,
        # On Google's event but not among the session's invitees now.
        "others": others,
        "repliesRead": replies is not None,
    }


# =============================================================================
# A session saved from an entry already in Google Calendar (#178, task 1)
# =============================================================================
#
# prds/178-calendar-meetings-without-a-session-plan.md, ruling CW3: the entry
# the member typed is kept and the session is tied to it. Everything here
# only READS Google, and only the signed-in member's own calendar. No entry's
# title and no guest's address is ever logged.

#: Google's event ids: letters, digits, "_" and "-". Anything else is no entry,
#: and must not reach the address of a request to Google.
_ENTRY_ID = re.compile(r"[A-Za-z0-9_-]{1,255}")  # 255: the CRM field's length

_ENTRY_GONE = "This meeting is no longer in your Google Calendar."
_ENTRY_TIED = "This meeting already has a session."
_ENTRY_ALL_DAY = "This entry in your Google Calendar has no start time, so it cannot be a session."
_ENTRY_REPEATING = ("This is a whole series of meetings in your Google Calendar. "
                    "A session is made from one date of it.")


async def read_entry(
    settings: Any, client: SessionClient, user_id: str, entry_id: str,
) -> tuple[dict[str, Any], str]:
    """One entry of the signed-in member's own calendar that a session can be
    tied to (``core.gcalendar.meeting``), and the member's mailbox, which
    comes from ``user_id`` alone. :class:`CalendarEntryRefused` otherwise."""
    entry_id = str(entry_id or "").strip()
    if not _ENTRY_ID.fullmatch(entry_id):
        raise CalendarEntryRefused("gone", _ENTRY_GONE)
    fields = await client.metadata(f"entityDefs.{SESSION}.fields") or {}
    if not service.invitation_fields_present(fields):
        raise CalendarEntryRefused(
            "unreadable", "This system cannot record a calendar entry on a session yet.")
    sa_info, why = await _calendar_ready(
        settings, {"googleCalendarEventIdFieldExists": CAL_FIELD in fields})
    if sa_info is None:
        raise CalendarEntryRefused("unreadable", why)
    cal = await _client_for_user(settings, client, user_id, sa_info)
    if isinstance(cal, dict):
        raise CalendarEntryRefused("unreadable", (
            "Your sign-in has no Google Calendar to read." if cal.get("sandbox") else
            f"Your profile has no {abbr()} email address, so your Google Calendar "
            f"cannot be read."))
    try:
        entry = await cal.get_meeting(entry_id)
    except CalendarError as exc:
        if exc.kind == KIND_NOT_FOUND:
            raise CalendarEntryRefused("gone", _ENTRY_GONE) from exc
        log.warning("calendar entry not read for user %s: %s", user_id, exc)
        raise CalendarEntryRefused("unreadable", failure_in_words(exc)) from exc
    if entry["cancelled"]:
        raise CalendarEntryRefused("gone", _ENTRY_GONE)
    if entry["repeats"]:
        raise CalendarEntryRefused("repeating", _ENTRY_REPEATING)
    if not entry["start"] or not entry["end"]:
        raise CalendarEntryRefused("allDay", _ENTRY_ALL_DAY)
    await _refuse_tied(entry_id)
    return entry, cal.mailbox


async def _refuse_tied(entry_id: str) -> None:
    """Refuse an entry any session already holds. Read under the
    organization-wide key, because a co-mentor's session may be hidden from
    the member; only the id comes back. When it cannot be read the entry is
    refused: a second session on one entry is worse than a wait."""
    system = service.contacts_system()
    try:
        if system is None:
            raise RuntimeError("no organization-wide client")
        data = await system.list(
            SESSION, where=[{"type": "equals", "attribute": CAL_FIELD, "value": entry_id}],
            select="id", max_size=1)
    except Exception as exc:  # noqa: BLE001 — said in words, nothing written
        log.warning("sessions holding a calendar entry not read: %s", exc)
        raise CalendarEntryRefused(
            "unreadable", "It could not be checked whether this meeting already has a "
                          "session.") from exc
    if data.get("list"):
        raise CalendarEntryRefused("tied", _ENTRY_TIED)


def _is_own(entry: dict[str, Any], mailbox: str) -> bool:
    who = entry["organizer"]
    return who["self"] or (bool(mailbox) and who["email"] == mailbox)


async def tie_values(
    settings: Any, client: SessionClient, user_id: str, entry_id: str,
) -> dict[str, str]:
    """What a new session stores to be tied to the entry: its id, and whose
    calendar holds it, marked when another person organizes it."""
    entry, mailbox = await read_entry(settings, client, user_id, entry_id)
    mark = "" if _is_own(entry, mailbox) else OTHERS_ENTRY_MARK
    return {CAL_FIELD: str(entry_id).strip(), ORGANIZER_FIELD: mark + user_id}


def tied_result(session: dict[str, Any], tie: dict[str, str]) -> dict[str, Any]:
    """The save's ``calendar`` answer for a tied session. A tie the CRM did
    not keep (a role's field rule drops a value and still answers 200) is
    said, because the next change would then make a second event."""
    if session.get("googleCalendarEventIdFieldExists") and any(
            session.get(k) != v for k, v in tie.items()):
        log.warning("session %s: the tie to its calendar entry was not stored", session.get("id"))
        return {"ok": False, "failed": "tie", "passing": False, "error": (
            "The session was saved, but its link to the meeting in your Google Calendar "
            "was not kept. Nothing was sent. Report it from Help before you change the "
            "session, because a change would send a second invitation.")}
    out: dict[str, Any] = {
        "ok": True, "tied": True, "eventId": tie[CAL_FIELD], "action": ACTION_TIED,
        "fields": {"Calendar entry": {"from": None, "to": "Already in Google Calendar"}},
    }
    if service.is_others_entry(tie):
        out["othersEntry"] = True
    if session.get("invitation") is not None:
        out["invitation"] = dict(session["invitation"])
    return out


def _words(text: Any) -> str:
    """Text as lower-case words with no accents or punctuation, one space
    before, between and after, so whole words can be looked for."""
    plain = unicodedata.normalize("NFKD", str(text or "")).casefold()
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    return " " + " ".join(re.findall(r"\w+", re.sub(r"['\u2019]", "", plain))) + " "


def name_in_title(name: str, title: str) -> bool:
    """Whether ``title`` holds ``name`` as whole words side by side, without
    regard to capitals, accents or punctuation (ruling CW2)."""
    wanted = _words(name)
    return bool(wanted.strip()) and wanted in _words(title)


def _place(entry: dict[str, Any]) -> str:
    """The place typed on the entry, without the link the session keeps in a
    field of its own (#180)."""
    place, link = entry["location"], entry["link"]
    if link and link in place:
        place = place.replace(link, "").replace("()", "").replace("<>", "").strip(" \t\r\n,;:-–|")
    return place


async def describe_entry(
    settings: Any, cfg: DomainConfig, client: SessionClient, user_id: str,
    parent_id: str, entry_id: str,
) -> dict[str, Any]:
    """An entry of the member's own calendar, for a new session's form on one
    record (#178). Reads only.

    ``attendees`` are the Contact ids to tick: the member, the guests who are
    active contacts of the record (at any address the CRM holds for them) and
    the guests who are its members at their chapter address; with no contact
    among the guests, the contacts whose first and last name the title holds.
    An organizer who is another person counts as a guest here.
    ``guests`` lists everyone invited but the member, each with the
    ``contactId`` it was matched to, or None."""
    from core import contact_details

    # The record is read first, as the member: that read is the gate.
    contacts = await service.record_contacts(
        cfg, client, parent_id, select="name,firstName,lastName,emailAddress")
    entry, mailbox = await read_entry(settings, client, user_id, entry_id)
    members = await cbm_member_email_map(client, cfg, parent_id, acting_user_id=user_id)
    by_email = {email: cid for cid, email in members.items() if email}
    addresses = {g["email"] for g in entry["guests"]}
    if not _is_own(entry, mailbox) and entry["organizer"]["email"]:
        # Whoever sent the invitation is at the meeting, though some programs
        # leave them out of the guest list (portal/calendar_meetings.py agrees).
        addresses.add(entry["organizer"]["email"])
    matched: list[str] = []

    def match(contact: dict[str, Any]) -> None:
        held = {str(contact.get("emailAddress") or "").strip().lower()} | {
            str((e or {}).get("emailAddress") or "").strip().lower()
            for e in contact.get("emailAddressData") or []}
        for address in held & addresses:
            by_email.setdefault(address, str(contact["id"]))
            if str(contact["id"]) not in matched:
                matched.append(str(contact["id"]))

    people = [c for c in contacts if str(c["id"]) not in members]
    for c in people:
        match(c)
    for c in people:
        # A list read gives the primary address only; the others cost a read
        # each, made only while a guest is still unknown.
        if str(c["id"]) in matched or addresses <= set(by_email):
            continue
        try:
            match({**await contact_details.read_lists(client, c["id"]), "id": c["id"]})
        except Exception as exc:  # noqa: BLE001 — the guest stays unticked
            log.warning("contact %s addresses not read: %s", c["id"], exc)
    matched_by = "guest" if matched else None
    if not matched:
        matched = [str(c["id"]) for c in people
                   if c.get("firstName") and c.get("lastName")
                   and name_in_title(f"{c['firstName']} {c['lastName']}", entry["title"])]
        matched_by = "title" if matched else None
    ticked = [cid for cid, email in members.items() if email == mailbox]
    ticked += [cid for cid, email in members.items() if email in addresses]
    own = _is_own(entry, mailbox)
    return {
        "entryId": str(entry_id).strip(),
        "title": entry["title"],
        "dateStart": entry["start"],
        "dateEnd": entry["end"],
        "minutes": _minutes(entry["start"], entry["end"]),
        "timeZone": entry["timeZone"],
        "meetingLink": entry["link"],
        "location": _place(entry),
        "othersEntry": not own,
        "organizer": {"name": entry["organizer"]["name"], "email": entry["organizer"]["email"],
                      "isYou": own},
        "matchedBy": matched_by,
        "attendees": list(dict.fromkeys(ticked + matched)),
        "guests": [{**g, "contactId": by_email.get(g["email"])} for g in entry["guests"]],
    }
