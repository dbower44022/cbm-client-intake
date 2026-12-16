"""sessions/gcal.py — the Google Calendar sync hook on session create/update.

Drives the real service.create_session / update_session with the Fake CRM
client; the Google side is a FakeCalendar injected by monkeypatching the
CalendarClient factory in sessions.gcal (so organizer resolution via
CMentorProfile.cbmEmail is exercised too)."""

from __future__ import annotations

import types
from datetime import datetime, timedelta, timezone

import pytest

import comms.service as comms_service
from sessions import gcal, service
from sessions.config import MENTOR

from tests.test_sessions import Fake

SETTINGS_ON = types.SimpleNamespace(gcal_events=True, request_timeout_seconds=5)
SETTINGS_OFF = types.SimpleNamespace(gcal_events=False)

# The feature-detected CRM field exists in these tests unless stated otherwise.
META = {"googleCalendarEventId": {"type": "varchar"}, "dateStart": {"required": True}}

MEET = "https://meet.google.com/abc-defg-hij"


@pytest.fixture(autouse=True)
def _service_account(monkeypatch):
    """comms.service.get_service_account returns a canned key (no DB/env)."""
    monkeypatch.setattr(comms_service, "_sa_info", {"client_email": "sa@x"})


class FakeCalendar:
    def __init__(self, create_result=None, fail=False, events=None):
        self.mailbox = "mgr@cbmentors.org"
        self.created, self.patched, self.deleted, self.gets, self.listed = [], [], [], [], []
        self.create_result = create_result or {"id": "ev1", "hangoutLink": MEET}
        self.fail = fail
        self.events = events or []  # list_events rows (the busy lookup)

    async def create_event(self, body, *, send_updates="all"):
        if self.fail:
            raise RuntimeError("google is down")
        self.created.append((body, send_updates))
        return dict(self.create_result)

    async def get_event(self, event_id):
        self.gets.append(event_id)
        return dict(self.create_result, id=event_id)

    async def patch_event(self, event_id, body, *, send_updates="all"):
        if self.fail:
            raise RuntimeError("google is down")
        self.patched.append((event_id, body, send_updates))
        return {"id": event_id}

    async def delete_event(self, event_id, *, send_updates="all"):
        self.deleted.append((event_id, send_updates))

    async def list_events(self, time_min, time_max):
        if self.fail:
            raise RuntimeError("google is down")
        self.listed.append((time_min, time_max))
        return list(self.events)


def _wire(monkeypatch, fake):
    """Route sessions.gcal's CalendarClient construction to the fake (capturing
    the impersonated mailbox it would have used)."""
    def factory(sa_info, mailbox, timeout=20):
        fake.mailbox = mailbox
        return fake
    monkeypatch.setattr(gcal, "CalendarClient", factory)


def _fake_crm(**kw):
    """A Fake CRM whose signed-in user u1 owns mentor profile mp1 with a CBM
    mailbox, one attendee contact, and the parent engagement E1."""
    fake = Fake(
        mentors=[{"id": "mp1", "assignedUserId": "u1"}],
        related={"sessionAttendees": kw.pop("attendee_rows", [
            {"id": "c1", "name": "Pat Koran", "emailAddress": "pat@x.com"},
            {"id": "c2", "name": "Mgr Self", "emailAddress": "MGR@cbmentors.org"},
            {"id": "c3", "name": "No Email"},
        ])},
        meta_fields=kw.pop("meta_fields", dict(META)),
        records=dict({
            ("CMentorProfile", "mp1"): {"cbmEmail": " Mgr@CBMentors.org "},
            ("CEngagement", "E1"): {"name": "Agape W8 Loss"},
        }, **kw.pop("records", {})),
        **kw,
    )
    return fake


# Dynamic stamps: a past dateStart never creates an event (the past guard),
# so the fixtures must stay in the future no matter when the suite runs.
def _stamp(days, hour, minute):
    d = datetime.now(timezone.utc).replace(
        hour=hour, minute=minute, second=0, microsecond=0
    ) + timedelta(days=days)
    return d.strftime("%Y-%m-%d %H:%M:%S")


def _iso(stamp):
    return stamp.replace(" ", "T") + "Z"


START, END = _stamp(7, 19, 30), _stamp(7, 20, 30)
MOVED = _stamp(8, 18, 0)
PAST_START, PAST_END = _stamp(-7, 19, 30), _stamp(-7, 20, 30)

NEW_CHANGES = {"name": "Kickoff", "dateStart": START, "dateEnd": END}


# --- create -------------------------------------------------------------------

async def test_create_scheduled_creates_event_and_stores_link(monkeypatch):
    crm, cal = _fake_crm(), FakeCalendar()
    _wire(monkeypatch, cal)
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), ["c1"], owner_user_id="u1", settings=SETTINGS_ON)
    assert session["calendar"] == {"ok": True, "eventId": "ev1", "meetLink": MEET}
    assert len(cal.created) == 1
    body, send = cal.created[0]
    assert body["summary"] == "Kickoff"
    assert "Agape W8 Loss" in body["description"]
    assert body["start"] == {"dateTime": _iso(START)}
    # Id-before-invite: the create is QUIET (no attendees, sendUpdates=none);
    # the invitations go out via a patch AFTER the event id is stored.
    assert send == "none"
    assert body["attendees"] == []
    # attendee emails: deduped, organizer (mgr@cbmentors.org) + blanks excluded
    assert cal.patched == [("ev1", {"attendees": [{"email": "pat@x.com"}]}, "all")]
    assert body["conferenceData"]["createRequest"]["conferenceSolutionKey"] == {"type": "hangoutsMeet"}
    assert cal.mailbox == "mgr@cbmentors.org"  # cbmEmail, trimmed + lowercased
    # eventId + Meet link written back to the CSession, and onto the response
    write_back = [u for u in crm.updates if u[2].get("googleCalendarEventId")]
    assert write_back and write_back[0][2]["videoMeetingLink"] == MEET
    assert session["videoMeetingLink"] == MEET
    assert session["googleCalendarEventId"] == "ev1"


async def test_create_flag_off_is_inert(monkeypatch):
    crm, cal = _fake_crm(), FakeCalendar()
    _wire(monkeypatch, cal)
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), owner_user_id="u1", settings=SETTINGS_OFF)
    assert session["calendar"] == {"ok": False, "disabled": True}
    assert cal.created == []


async def test_create_skip_calendar_user_declined(monkeypatch):
    """skip_calendar=True (the user chose 'Save without invite' in the pre-save
    prompt): the session saves, the hook is never called, and the response says
    the invite was declined."""
    crm, cal = _fake_crm(), FakeCalendar()
    _wire(monkeypatch, cal)
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), ["c1"],
        owner_user_id="u1", settings=SETTINGS_ON, skip_calendar=True)
    assert session["calendar"] == {"ok": True, "skipped": True, "declined": True}
    assert cal.created == []
    assert session["id"]  # the session itself still saved


async def test_create_no_settings_no_calendar_key(monkeypatch):
    """Direct service calls without settings (existing tests, non-router callers)
    skip the hook entirely — no 'calendar' key at all."""
    crm = _fake_crm()
    session = await service.create_session(MENTOR, crm, "E1", dict(NEW_CHANGES), owner_user_id="u1")
    assert "calendar" not in session


async def test_create_crm_field_missing_is_inert(monkeypatch):
    crm, cal = _fake_crm(meta_fields={}), FakeCalendar()
    _wire(monkeypatch, cal)
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), owner_user_id="u1", settings=SETTINGS_ON)
    assert session["calendar"]["disabled"] is True
    assert "googleCalendarEventId" in session["calendar"]["error"]
    assert cal.created == []


async def test_completed_session_never_creates_event(monkeypatch):
    crm, cal = _fake_crm(), FakeCalendar()
    _wire(monkeypatch, cal)
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES, status="Completed"),
        owner_user_id="u1", settings=SETTINGS_ON)
    assert session["calendar"] == {"ok": True, "skipped": True}
    assert cal.created == []


async def test_create_past_dated_scheduled_skips_event(monkeypatch):
    """A session recorded after the fact (past dateStart, still Scheduled)
    never creates an event or emails invitations — the meeting already
    happened."""
    crm, cal = _fake_crm(), FakeCalendar()
    _wire(monkeypatch, cal)
    session = await service.create_session(
        MENTOR, crm, "E1",
        dict(NEW_CHANGES, dateStart=PAST_START, dateEnd=PAST_END), ["c1"],
        owner_user_id="u1", settings=SETTINGS_ON)
    assert session["calendar"] == {"ok": True, "skipped": True, "past": True}
    assert cal.created == [] and cal.patched == []
    assert session["id"]  # the session itself still saved


async def test_update_backfill_never_creates_event_for_past_session(monkeypatch):
    """The missing-event backfill respects the past guard too — a relevant
    edit to an old Scheduled session must not invite anyone to a meeting
    that already took place."""
    crm, cal = _fake_crm(), FakeCalendar()
    _seed_session(crm, dateStart=PAST_START, dateEnd=PAST_END)  # no eventId
    _wire(monkeypatch, cal)
    session = await service.update_session(
        MENTOR, crm, "s1", {"name": "Renamed"},
        user_id="u1", settings=SETTINGS_ON)
    assert session["calendar"] == {"ok": True, "skipped": True, "past": True}
    assert cal.created == [] and cal.patched == []


async def test_hand_typed_link_no_meet_and_not_overwritten(monkeypatch):
    crm, cal = _fake_crm(), FakeCalendar()
    _wire(monkeypatch, cal)
    zoom = "https://zoom.us/j/123"
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES, videoMeetingLink=zoom),
        owner_user_id="u1", settings=SETTINGS_ON)
    body, _ = cal.created[0]
    assert "conferenceData" not in body
    assert body["location"] == zoom
    assert session["videoMeetingLink"] == zoom  # never replaced by a Meet link
    write_back = [u for u in crm.updates if u[2].get("googleCalendarEventId")]
    assert "videoMeetingLink" not in write_back[0][2]


async def test_meet_link_pending_retries_get_event(monkeypatch):
    crm = _fake_crm()
    cal = FakeCalendar(create_result={"id": "ev1"})  # no hangoutLink yet

    async def _later_get(event_id):
        cal.gets.append(event_id)
        return {"id": event_id, "hangoutLink": MEET}
    cal.get_event = _later_get

    async def _no_sleep(_):
        return None
    monkeypatch.setattr(gcal.asyncio, "sleep", _no_sleep)
    _wire(monkeypatch, cal)
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), owner_user_id="u1", settings=SETTINGS_ON)
    assert cal.gets == ["ev1"]
    assert session["calendar"]["meetLink"] == MEET


async def test_no_cbm_email_skips_with_message(monkeypatch):
    crm, cal = _fake_crm(), FakeCalendar()
    crm.records[("CMentorProfile", "mp1")] = {}  # no cbmEmail
    _wire(monkeypatch, cal)
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), owner_user_id="u1", settings=SETTINGS_ON)
    assert session["calendar"]["ok"] is False
    assert "CBM email" in session["calendar"]["error"]
    assert cal.created == []
    assert session["id"]  # the session itself saved


async def test_event_id_writeback_failure_deletes_uninvited_event(monkeypatch):
    """P2 id-before-invite: if the event id can't be stored on the session, the
    (quietly created, never-invited) event is deleted — no orphan, no
    double-invite on the next save."""
    from core.espo import EspoError

    crm, cal = _fake_crm(), FakeCalendar()
    _wire(monkeypatch, cal)
    orig_update = crm.update

    async def failing_update(entity, record_id, payload):
        if entity == "CSession" and "googleCalendarEventId" in payload:
            raise EspoError("update CSession failed: HTTP 500 down")
        return await orig_update(entity, record_id, payload)

    crm.update = failing_update
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), ["c1"], owner_user_id="u1", settings=SETTINGS_ON)
    assert session["id"]  # the session itself saved
    assert session["calendar"]["ok"] is False
    assert "before any invitations" in session["calendar"]["error"]
    # The rollback delete is QUIET (nobody was invited) and no invite patch ran.
    assert cal.deleted == [("ev1", "none")]
    assert cal.patched == []


async def test_invite_patch_failure_reports_invite_error(monkeypatch):
    """Event + stored id are safe; only the invitations failed — the save
    succeeds with an inviteError the UI shows: what happened, the reason in
    words and the next step, never "edit and re-save the session to retry"
    (#140, task 1)."""

    class PatchFail(FakeCalendar):
        async def patch_event(self, event_id, body, *, send_updates="all"):
            raise RuntimeError("quota exceeded")

    crm, cal = _fake_crm(), PatchFail()
    _wire(monkeypatch, cal)
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), ["c1"], owner_user_id="u1", settings=SETTINGS_ON)
    assert session["calendar"]["ok"] is True
    assert session["calendar"]["eventId"] == "ev1"
    said = session["calendar"]["inviteError"]
    assert said == (
        "The invitations were not sent. The request failed for a reason the "
        "application did not expect. Open the session and press Save session to "
        "send them. If that fails as well, report it from Help.")
    assert "re-save" not in said and "quota exceeded" not in said
    assert session["googleCalendarEventId"] == "ev1"  # the id still stored


async def test_calendar_failure_never_fails_save(monkeypatch):
    crm, cal = _fake_crm(), FakeCalendar(fail=True)
    _wire(monkeypatch, cal)
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), owner_user_id="u1", settings=SETTINGS_ON)
    assert session["id"]
    assert session["calendar"]["ok"] is False
    assert "google is down" in session["calendar"]["error"]


# --- update -------------------------------------------------------------------

def _seed_session(crm, **fields):
    crm.records[("CSession", "s1")] = dict({
        "id": "s1", "name": "Kickoff", "status": "Scheduled",
        "dateStart": START, "dateEnd": END,
    }, **fields)


async def test_update_time_change_patches_event(monkeypatch):
    crm, cal = _fake_crm(), FakeCalendar()
    _seed_session(crm, googleCalendarEventId="ev1", videoMeetingLink=MEET)
    _wire(monkeypatch, cal)
    session = await service.update_session(
        MENTOR, crm, "s1", {"dateStart": MOVED},
        user_id="u1", settings=SETTINGS_ON)
    assert session["calendar"] == {"ok": True, "eventId": "ev1", "updated": True}
    (event_id, body, _send), = cal.patched
    assert event_id == "ev1"
    assert body["start"] == {"dateTime": _iso(MOVED)}
    assert body["attendees"] == [{"email": "pat@x.com"}]
    assert cal.created == []


async def test_update_notes_only_no_calendar_call(monkeypatch):
    crm, cal = _fake_crm(), FakeCalendar()
    _seed_session(crm, googleCalendarEventId="ev1")
    _wire(monkeypatch, cal)
    session = await service.update_session(
        MENTOR, crm, "s1", {"sessionNotes": "<p>notes</p>"},
        user_id="u1", settings=SETTINGS_ON)
    assert session["calendar"] == {"ok": True, "skipped": True}
    assert cal.patched == [] and cal.created == []


async def test_update_attendee_change_patches_event(monkeypatch):
    crm, cal = _fake_crm(), FakeCalendar()
    _seed_session(crm, googleCalendarEventId="ev1")
    _wire(monkeypatch, cal)
    session = await service.update_session(
        MENTOR, crm, "s1", {}, attendees=["c1"], user_id="u1", settings=SETTINGS_ON)
    assert session["calendar"]["updated"] is True
    assert len(cal.patched) == 1


async def test_update_backfills_event_when_missing(monkeypatch):
    """A Scheduled session created while the flag was off gets its event on the
    next relevant edit."""
    crm, cal = _fake_crm(), FakeCalendar()
    _seed_session(crm)  # no eventId
    _wire(monkeypatch, cal)
    session = await service.update_session(
        MENTOR, crm, "s1", {"dateStart": MOVED},
        user_id="u1", settings=SETTINGS_ON)
    assert session["calendar"]["ok"] is True and session["calendar"]["eventId"] == "ev1"
    assert len(cal.created) == 1


# --- CBM member addressing (Doug's ruling 2026-07-20: cbmEmail ONLY) ----------

async def test_member_attendees_invited_at_cbm_email_only(monkeypatch):
    """A co-mentor on the attendee list is invited at their cbmEmail, never the
    personal address on their Contact; the acting organizer's own Contact
    resolves to the organizer mailbox and is excluded entirely (the
    self-invite duplicate-event fix, customer report 2026-07-20)."""
    crm, cal = _fake_crm(
        attendee_rows=[
            {"id": "c1", "name": "Pat Koran", "emailAddress": "pat@x.com"},
            {"id": "c8", "name": "Robert Cohen", "emailAddress": "rob@gmail.com"},
            {"id": "c9", "name": "Mgr Self", "emailAddress": "mgr.personal@gmail.com"},
        ],
    ), FakeCalendar()
    crm.records[("CEngagement", "E1")] = {
        "name": "Agape W8 Loss", "mentorProfileId": "mp1",
    }
    crm.records[("CMentorProfile", "mp1")] = {
        "cbmEmail": " Mgr@CBMentors.org ", "contactRecordId": "c9",
    }
    crm.related["additionalMentors"] = [
        {"id": "mpC", "name": "Robert Cohen",
         "cbmEmail": "Robert.Cohen@cbmentors.org", "contactRecordId": "c8"},
    ]
    _wire(monkeypatch, cal)
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), ["c1", "c8", "c9"],
        owner_user_id="u1", settings=SETTINGS_ON)
    assert session["calendar"]["ok"] is True
    (_eid, body, _send), = cal.patched
    assert body == {"attendees": [
        {"email": "pat@x.com"}, {"email": "robert.cohen@cbmentors.org"},
    ]}


async def test_member_without_cbm_email_never_invited_personally(monkeypatch):
    """A CBM member whose profile has no cbmEmail is skipped — the personal
    Contact address is never used as a fallback."""
    crm, cal = _fake_crm(
        attendee_rows=[
            {"id": "c1", "name": "Pat Koran", "emailAddress": "pat@x.com"},
            {"id": "c8", "name": "New Mentor", "emailAddress": "new@gmail.com"},
        ],
    ), FakeCalendar()
    crm.related["additionalMentors"] = [
        {"id": "mpC", "name": "New Mentor", "cbmEmail": "", "contactRecordId": "c8"},
    ]
    _wire(monkeypatch, cal)
    await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), ["c1", "c8"],
        owner_user_id="u1", settings=SETTINGS_ON)
    (_eid, body, _send), = cal.patched
    assert body == {"attendees": [{"email": "pat@x.com"}]}


async def test_acting_user_classified_even_when_not_record_manager(monkeypatch):
    """The acting organizer's own profile is always classified — if their
    Contact reached the record as a plain CLIENT contact (no mentorProfile /
    co-mentor link on the engagement), the self-invitation is still
    suppressed."""
    crm, cal = _fake_crm(
        attendee_rows=[
            {"id": "c1", "name": "Pat Koran", "emailAddress": "pat@x.com"},
            {"id": "c9", "name": "Mgr Self", "emailAddress": "mgr.personal@gmail.com"},
        ],
    ), FakeCalendar()
    # E1 keeps its default record (NO mentorProfileId); mp1 is only reachable
    # as the acting user's own profile (crm.mentors links it to u1).
    crm.records[("CMentorProfile", "mp1")] = {
        "cbmEmail": " Mgr@CBMentors.org ", "contactRecordId": "c9",
    }
    _wire(monkeypatch, cal)
    await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), ["c1", "c9"],
        owner_user_id="u1", settings=SETTINGS_ON)
    (_eid, body, _send), = cal.patched
    assert body == {"attendees": [{"email": "pat@x.com"}]}


async def test_update_patch_substitutes_member_emails(monkeypatch):
    """The update path has no parent id in hand — the hook reads it off the
    session record and still classifies CBM members on the re-patch."""
    crm, cal = _fake_crm(
        attendee_rows=[
            {"id": "c1", "name": "Pat Koran", "emailAddress": "pat@x.com"},
            {"id": "c9", "name": "Mgr Self", "emailAddress": "mgr.personal@gmail.com"},
        ],
    ), FakeCalendar()
    crm.records[("CEngagement", "E1")] = {
        "name": "Agape W8 Loss", "mentorProfileId": "mp1",
    }
    crm.records[("CMentorProfile", "mp1")] = {
        "cbmEmail": " Mgr@CBMentors.org ", "contactRecordId": "c9",
    }
    _seed_session(crm, googleCalendarEventId="ev1", engagementId="E1")
    _wire(monkeypatch, cal)
    await service.update_session(
        MENTOR, crm, "s1", {"dateStart": MOVED},
        user_id="u1", settings=SETTINGS_ON)
    (_eid, body, _send), = cal.patched
    # Without the substitution, mgr.personal@gmail.com would be re-invited here.
    assert body["attendees"] == [{"email": "pat@x.com"}]


# --- cancel -------------------------------------------------------------------

async def test_cancel_deletes_event_and_clears_meet_link(monkeypatch):
    crm, cal = _fake_crm(), FakeCalendar()
    _seed_session(crm, googleCalendarEventId="ev1", videoMeetingLink=MEET)
    _wire(monkeypatch, cal)
    session = await service.update_session(
        MENTOR, crm, "s1", {"status": "Cancelled"}, user_id="u1", settings=SETTINGS_ON)
    assert session["calendar"] == {"ok": True, "cancelled": True}
    assert cal.deleted == [("ev1", "all")]  # real cancellation emails attendees
    assert session["googleCalendarEventId"] is None
    assert session["videoMeetingLink"] is None


async def test_cancel_keeps_hand_typed_link(monkeypatch):
    crm, cal = _fake_crm(), FakeCalendar()
    zoom = "https://zoom.us/j/123"
    _seed_session(crm, googleCalendarEventId="ev1", videoMeetingLink=zoom)
    _wire(monkeypatch, cal)
    session = await service.update_session(
        MENTOR, crm, "s1", {"status": "Cancelled"}, user_id="u1", settings=SETTINGS_ON)
    assert cal.deleted == [("ev1", "all")]
    assert session["videoMeetingLink"] == zoom
    assert session["googleCalendarEventId"] is None


async def test_cancel_without_event_skips(monkeypatch):
    crm, cal = _fake_crm(), FakeCalendar()
    _seed_session(crm)
    _wire(monkeypatch, cal)
    session = await service.update_session(
        MENTOR, crm, "s1", {"status": "Cancelled"}, user_id="u1", settings=SETTINGS_ON)
    assert session["calendar"] == {"ok": True, "skipped": True}
    assert cal.deleted == []


# --- Meet auto-transcription (MEET_TRANSCRIPTS) -------------------------------

SETTINGS_TRANSCRIPTS = types.SimpleNamespace(
    gcal_events=True, meet_transcripts=True, request_timeout_seconds=5)


class FakeMeet:
    def __init__(self, fail=False):
        self.enabled, self.fail = [], fail

    async def get_space(self, code):
        if self.fail:
            raise RuntimeError("meet api down")
        return {"name": "spaces/xyz123", "meetingCode": code}

    async def enable_auto_transcription(self, space_name):
        self.enabled.append(space_name)


def _wire_meet(monkeypatch, fake):
    monkeypatch.setattr(gcal, "MeetClient", lambda sa, mailbox, timeout=20: fake)


async def test_create_enables_meet_transcription(monkeypatch):
    crm, cal, meet = _fake_crm(), FakeCalendar(), FakeMeet()
    _wire(monkeypatch, cal)
    _wire_meet(monkeypatch, meet)
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES),
        owner_user_id="u1", settings=SETTINGS_TRANSCRIPTS)
    assert session["calendar"]["transcription"] == {"ok": True, "enabled": True}
    assert meet.enabled == ["spaces/xyz123"]


async def test_transcription_flag_off_no_meet_call(monkeypatch):
    crm, cal, meet = _fake_crm(), FakeCalendar(), FakeMeet()
    _wire(monkeypatch, cal)
    _wire_meet(monkeypatch, meet)
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES),
        owner_user_id="u1", settings=SETTINGS_ON)
    assert "transcription" not in session["calendar"]
    assert meet.enabled == []


async def test_transcription_failure_never_fails_event(monkeypatch):
    """Best-effort: a Meet API failure means the meeting simply isn't
    auto-transcribed — the event + link write-back stand."""
    crm, cal, meet = _fake_crm(), FakeCalendar(), FakeMeet(fail=True)
    _wire(monkeypatch, cal)
    _wire_meet(monkeypatch, meet)
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES),
        owner_user_id="u1", settings=SETTINGS_TRANSCRIPTS)
    assert session["calendar"]["ok"] is True
    assert session["calendar"]["eventId"] == "ev1"
    assert session["calendar"]["transcription"]["ok"] is False
    assert "meet api down" in session["calendar"]["transcription"]["error"]


async def test_hand_typed_link_never_configures_transcription(monkeypatch):
    crm, cal, meet = _fake_crm(), FakeCalendar(), FakeMeet()
    _wire(monkeypatch, cal)
    _wire_meet(monkeypatch, meet)
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES, videoMeetingLink="https://zoom.us/j/123"),
        owner_user_id="u1", settings=SETTINGS_TRANSCRIPTS)
    assert "transcription" not in session["calendar"]
    assert meet.enabled == []


# --- calendar_busy (the time picker's conflict shading) -------------------------

BUSY_EVENTS = [
    {"id": "evA", "summary": "Board call",
     "start": {"dateTime": "2026-07-23T13:00:00Z"},
     "end": {"dateTime": "2026-07-23T14:00:00Z"}},
    {"id": "ev-own", "summary": "This session",
     "start": {"dateTime": "2026-07-23T15:00:00Z"},
     "end": {"dateTime": "2026-07-23T16:00:00Z"}},
]
WINDOW = ("2026-07-23 04:00:00", "2026-07-24 04:00:00")


async def test_busy_flag_off_degrades(monkeypatch):
    crm, cal = _fake_crm(), FakeCalendar(events=BUSY_EVENTS)
    _wire(monkeypatch, cal)
    out = await gcal.calendar_busy(SETTINGS_OFF, crm, "u1", *WINDOW)
    assert out == {"available": False, "busy": []}
    assert cal.listed == []


async def test_busy_happy_path_resolves_mailbox_and_converts(monkeypatch):
    crm, cal = _fake_crm(), FakeCalendar(events=BUSY_EVENTS)
    _wire(monkeypatch, cal)
    out = await gcal.calendar_busy(SETTINGS_ON, crm, "u1", *WINDOW)
    assert out["available"] is True
    assert out["busy"] == [
        {"start": "2026-07-23 13:00:00", "end": "2026-07-23 14:00:00", "summary": "Board call"},
        {"start": "2026-07-23 15:00:00", "end": "2026-07-23 16:00:00", "summary": "This session"},
    ]
    assert cal.mailbox == "mgr@cbmentors.org"  # own cbmEmail, via _client_for_user
    assert cal.listed == [("2026-07-23T04:00:00Z", "2026-07-24T04:00:00Z")]


async def test_busy_excludes_the_edited_sessions_own_event(monkeypatch):
    crm = _fake_crm()
    crm.records[("CSession", "S1")] = {"googleCalendarEventId": "ev-own"}
    cal = FakeCalendar(events=BUSY_EVENTS)
    _wire(monkeypatch, cal)
    out = await gcal.calendar_busy(
        SETTINGS_ON, crm, "u1", *WINDOW, exclude_session_id="S1")
    assert [b["summary"] for b in out["busy"]] == ["Board call"]


async def test_busy_bad_window_degrades_without_google(monkeypatch):
    crm, cal = _fake_crm(), FakeCalendar(events=BUSY_EVENTS)
    _wire(monkeypatch, cal)
    for lo, hi in [
        ("not a stamp", WINDOW[1]),                       # unparseable
        (WINDOW[1], WINDOW[0]),                           # reversed
        ("2026-07-01 00:00:00", "2026-08-01 00:00:00"),   # wider than the cap
    ]:
        out = await gcal.calendar_busy(SETTINGS_ON, crm, "u1", lo, hi)
        assert out == {"available": False, "busy": []}
    assert cal.listed == []


async def test_busy_google_failure_degrades(monkeypatch):
    crm, cal = _fake_crm(), FakeCalendar(fail=True)
    _wire(monkeypatch, cal)
    out = await gcal.calendar_busy(SETTINGS_ON, crm, "u1", *WINDOW)
    assert out == {"available": False, "busy": []}


async def test_busy_no_cbm_mailbox_degrades(monkeypatch):
    crm = _fake_crm()
    crm.records[("CMentorProfile", "mp1")] = {"cbmEmail": ""}
    cal = FakeCalendar(events=BUSY_EVENTS)
    _wire(monkeypatch, cal)
    out = await gcal.calendar_busy(SETTINGS_ON, crm, "u1", *WINDOW)
    assert out == {"available": False, "busy": []}
    assert cal.listed == []


# --- invented training addresses (core/sandbox_addresses.py) ---------------

SETTINGS_SANDBOX = types.SimpleNamespace(
    gcal_events=True, request_timeout_seconds=5, sandbox_address_domain="bma.test")


def _sandbox_crm():
    crm = _fake_crm()
    crm.records[("CMentorProfile", "mp1")] = {"cbmEmail": "joe.mentor@bma.test"}
    return crm


async def test_sandbox_mailbox_makes_no_event_and_says_so(monkeypatch):
    """Google has no account for an invented training address, so the hook
    never calls it: a plain note, marked disabled (no failure, no retry advice)."""
    crm, cal = _sandbox_crm(), FakeCalendar()
    _wire(monkeypatch, cal)
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), owner_user_id="u1", settings=SETTINGS_SANDBOX)
    out = session["calendar"]
    assert out["ok"] is False and out["disabled"] is True and out["sandbox"] is True
    assert "joe.mentor@bma.test is an invented training address (on bma.test)" in out["note"]
    assert "error" not in out
    assert cal.created == []


async def test_sandbox_domain_empty_changes_nothing(monkeypatch):
    crm, cal = _sandbox_crm(), FakeCalendar()
    _wire(monkeypatch, cal)
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), owner_user_id="u1", settings=SETTINGS_ON)
    assert session["calendar"]["ok"] is True
    assert len(cal.created) == 1 and cal.mailbox == "joe.mentor@bma.test"


async def test_sandbox_mailbox_busy_lookup_degrades_quietly(monkeypatch):
    crm, cal = _sandbox_crm(), FakeCalendar(events=BUSY_EVENTS)
    _wire(monkeypatch, cal)
    out = await gcal.calendar_busy(SETTINGS_SANDBOX, crm, "u1", *WINDOW)
    assert out == {"available": False, "busy": []}
    assert cal.listed == []


# --- retry when Google says "wait and repeat" (#140, task 1) -------------------
#
# These run the REAL core.gcalendar.CalendarClient against a small stand-in for
# Google (an httpx transport), so the retry in ``_request`` is what is proven,
# not a fake of it. Nothing leaves the process.

RATE_LIMIT = {"error": {
    "code": 403, "message": "Rate Limit Exceeded",
    "errors": [{"domain": "usageLimits", "reason": "rateLimitExceeded",
                "message": "Rate Limit Exceeded"}],
}}


class FakeGoogle:
    """Google Calendar's events interface, in memory. ``plan`` maps a method
    to the answers it gives before it starts working: each entry is
    ``(status, body, headers)``. A refused request changes nothing, as with
    the real service; ``events`` holds what actually exists afterwards."""

    def __init__(self, plan=None):
        self.plan = {m: list(a) for m, a in (plan or {}).items()}
        self.events = {}      # event id -> the event resource
        self.requests = []    # (method, path, sendUpdates)

    def handler(self, request):
        import json as _json

        import httpx

        method, path = request.method, request.url.path
        self.requests.append((method, path, request.url.params.get("sendUpdates")))
        queued = self.plan.get(method) or []
        if queued:
            status, body, headers = queued.pop(0)
            return httpx.Response(status, json=body, headers=headers or {})
        body = _json.loads(request.content) if request.content else {}
        if method == "POST":
            eid = f"ev{len(self.events) + 1}"
            self.events[eid] = dict(body, id=eid, hangoutLink=MEET)
            return httpx.Response(200, json=self.events[eid])
        eid = path.rsplit("/", 1)[-1]
        if eid not in self.events:
            return httpx.Response(404, json={"error": {
                "code": 404, "message": "Not Found",
                "errors": [{"domain": "global", "reason": "notFound"}]}})
        if method == "PATCH":
            self.events[eid].update(body)
        elif method == "DELETE":
            del self.events[eid]
            return httpx.Response(204)
        return httpx.Response(200, json=self.events[eid])

    def count(self, method):
        return sum(1 for m, _, _ in self.requests if m == method)


def _wire_google(monkeypatch, google, attempts=None):
    """The real CalendarClient, its token canned, its HTTP sent to ``google``,
    its waits recorded and not slept. Returns the list of waits."""
    import httpx

    from core import gcalendar
    from core.config import get_settings

    real = httpx.AsyncClient

    def client(**kw):
        return real(transport=httpx.MockTransport(google.handler), **kw)

    async def token(self, scope=None):
        return "tok"

    waits = []

    async def sleep(seconds):
        waits.append(seconds)

    monkeypatch.setattr(gcalendar.httpx, "AsyncClient", client)
    monkeypatch.setattr(gcalendar.CalendarClient, "_token", token)
    monkeypatch.setattr(gcalendar, "_sleep", sleep)
    monkeypatch.setattr(gcalendar, "_jitter", lambda: 0.0)
    if attempts is not None:
        monkeypatch.setenv("GCAL_RETRY_ATTEMPTS", str(attempts))
    get_settings.cache_clear()
    monkeypatch.setattr(gcal.asyncio, "sleep", sleep)  # the Meet-link pause
    return waits


@pytest.fixture
def _fresh_settings():
    from core.config import get_settings

    yield
    get_settings.cache_clear()


async def test_rate_limit_then_success_sends_the_invitations(monkeypatch, _fresh_settings):
    """Doug's first issue: the request that adds the invitees is refused with
    403 rateLimitExceeded. The application tries again and the member sees no
    failure at all."""
    google = FakeGoogle({"PATCH": [(403, RATE_LIMIT, None)]})
    waits = _wire_google(monkeypatch, google)
    crm = _fake_crm()
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), ["c1"], owner_user_id="u1", settings=SETTINGS_ON)
    cal = session["calendar"]
    assert cal["ok"] is True and "inviteError" not in cal
    assert google.count("POST") == 1 and google.count("PATCH") == 2
    assert waits == [0.5]
    assert google.events["ev1"]["attendees"] == [{"email": "pat@x.com"}]
    assert google.requests[-1] == ("PATCH", "/calendar/v3/calendars/primary/events/ev1", "all")


async def test_four_rate_limit_refusals_give_the_reason_in_words(monkeypatch, _fresh_settings):
    google = FakeGoogle({"PATCH": [(403, RATE_LIMIT, None)] * 4})
    waits = _wire_google(monkeypatch, google)
    crm = _fake_crm()
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), ["c1"], owner_user_id="u1", settings=SETTINGS_ON)
    cal = session["calendar"]
    assert cal["ok"] is True and cal["eventId"] == "ev1"     # the save and the event stand
    assert cal["inviteError"] == (
        "The invitations were not sent. Google was busy and refused the request "
        "after several tries. Wait a minute, then open the session and press Save "
        "session to send them.")
    for word in ("re-save", "403", "rateLimitExceeded", "HTTP", "PATCH"):
        assert word not in cal["inviteError"]
    assert google.count("PATCH") == 4 and waits == [0.5, 1.0, 2.0]
    assert "attendees" not in google.events["ev1"] or not google.events["ev1"]["attendees"]


async def test_a_create_retried_after_a_rate_limit_makes_one_event(monkeypatch, _fresh_settings):
    """A rate-limit refusal means Google did nothing, so repeating the create
    cannot make a second event: two create requests, one of them answered,
    one event in existence, and its id on the session."""
    google = FakeGoogle({"POST": [(403, RATE_LIMIT, None)]})
    waits = _wire_google(monkeypatch, google)
    crm = _fake_crm()
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), ["c1"], owner_user_id="u1", settings=SETTINGS_ON)
    assert google.count("POST") == 2 and waits == [0.5]
    assert list(google.events) == ["ev1"]
    assert session["googleCalendarEventId"] == "ev1"
    assert session["calendar"]["ok"] is True and "inviteError" not in session["calendar"]


async def test_a_create_that_meets_a_fault_at_google_is_not_repeated(monkeypatch, _fresh_settings):
    """A 5xx does not say whether Google made the event before failing, so the
    create is sent once only; the save itself still succeeds."""
    google = FakeGoogle({"POST": [(503, {"error": {"code": 503, "message": "Backend Error",
                                                    "errors": [{"reason": "backendError"}]}}, None)]})
    waits = _wire_google(monkeypatch, google)
    crm = _fake_crm()
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), ["c1"], owner_user_id="u1", settings=SETTINGS_ON)
    assert session["id"] and session["calendar"]["ok"] is False
    assert google.count("POST") == 1 and waits == [] and google.events == {}
    assert not session.get("googleCalendarEventId")


async def test_one_attempt_setting_restores_the_single_try(monkeypatch, _fresh_settings):
    google = FakeGoogle({"PATCH": [(403, RATE_LIMIT, None)]})
    waits = _wire_google(monkeypatch, google, attempts=1)
    crm = _fake_crm()
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), ["c1"], owner_user_id="u1", settings=SETTINGS_ON)
    assert google.count("PATCH") == 1 and waits == []
    assert session["calendar"]["inviteError"] == (
        "The invitations were not sent. Google was busy and refused the request. "
        "Wait a minute, then open the session and press Save session to send them.")


async def test_a_refused_invitee_is_not_retried_and_says_what_google_said(monkeypatch, _fresh_settings):
    refused = {"error": {"code": 400, "message": "Invalid attendee email.",
                         "errors": [{"domain": "global", "reason": "invalid"}]}}
    google = FakeGoogle({"PATCH": [(400, refused, None)]})
    waits = _wire_google(monkeypatch, google)
    crm = _fake_crm()
    session = await service.create_session(
        MENTOR, crm, "E1", dict(NEW_CHANGES), ["c1"], owner_user_id="u1", settings=SETTINGS_ON)
    assert google.count("PATCH") == 1 and waits == []
    assert session["calendar"]["inviteError"] == (
        "The invitations were not sent. Google refused the request and gave this "
        "reason: Invalid attendee email. Check the email address of each person "
        "invited, then open the session and press Save session to send them.")


async def test_retry_never_fails_the_save_on_an_update(monkeypatch, _fresh_settings):
    """The patch of an existing event is refused four times: the session is
    saved, and the calendar result says it failed (the convention that a
    best-effort side effect never fails the save)."""
    google = FakeGoogle({"PATCH": [(429, RATE_LIMIT, None)] * 4})
    google.events["ev9"] = {"id": "ev9"}
    waits = _wire_google(monkeypatch, google)
    crm = _fake_crm()
    _seed_session(crm, googleCalendarEventId="ev9")
    session = await service.update_session(
        MENTOR, crm, "s1", {"dateStart": MOVED}, user_id="u1", settings=SETTINGS_ON)
    assert session["dateStart"] == MOVED
    assert session["calendar"]["ok"] is False
    assert google.count("PATCH") == 4 and waits == [0.5, 1.0, 2.0]
