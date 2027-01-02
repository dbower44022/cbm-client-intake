"""Session invitations, the engine (#140, prds/140-session-invitations-plan.md,
task 3): the organizer, the stored state, the three ways to save, the message,
the preview, the read of replies, and the switch.

The real ``sessions.service`` save paths run against a CRM kept in memory
whose attendee relationship follows relate and unrelate; Google is one
calendar per mailbox, so a request sent as the wrong member is seen to miss.
Every rule is run in Client, Partner and Funder Management alike.
"""

from __future__ import annotations

import copy
import types
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

import comms.service as comms_service
from core import action_log, gcalendar
from core.config import get_settings
from core.gcalendar import KIND_BUSY, KIND_NOT_FOUND, KIND_REFUSED, CalendarError
from sessions import gcal, service
from sessions.config import MENTOR, PARTNER, SPONSOR

from tests.test_sessions import Fake

DOMAINS = [MENTOR, PARTNER, SPONSOR]
IDS = ["mentor", "partner", "funder"]
SETTINGS = types.SimpleNamespace(
    gcal_events=True, request_timeout_seconds=5,
    organization_name="Lakeside Business Mentors", session_invitation_message="")

SEVEN = {
    "calendarOrganizerId": {"type": "varchar"},
    "invitationStatus": {"type": "enum"},
    "invitationSentAt": {"type": "datetime"},
    "invitationSentBy": {"type": "varchar"},
    "invitationNote": {"type": "varchar"},
    "invitationMessage": {"type": "text"},
    "meetingTranscribed": {"type": "enum"},
}
META = {"googleCalendarEventId": {"type": "varchar"}, "dateStart": {"required": True}, **SEVEN}
MEET = "https://meet.google.com/abc-defg-hij"
DANA, COREY = "dana@chapter.org", "corey@chapter.org"


def _stamp(days, hour, minute=0):
    d = datetime.now(timezone.utc).replace(
        hour=hour, minute=minute, second=0, microsecond=0) + timedelta(days=days)
    return d.strftime("%Y-%m-%d %H:%M:%S")


START, END, MOVED, MOVED_END = _stamp(7, 19, 30), _stamp(7, 20, 30), _stamp(8, 18), _stamp(8, 19)
NEW = {"name": "Kickoff", "dateStart": START, "dateEnd": END}


class Crm(Fake):
    """The in-memory CRM, with the attendee relationship kept per session and
    every read's ``select`` remembered."""

    def __init__(self, cfg, meta=None):
        super().__init__(
            mentors=[{"id": "mp1", "assignedUserId": "u1"}, {"id": "mp2", "assignedUserId": "u2"}],
            meta_fields=dict(META if meta is None else meta),
            records={
                ("CMentorProfile", "mp1"): {"name": "Dana Mentor", "cbmEmail": " Dana@Chapter.org ",
                                            "contactRecordId": "cD"},
                ("CMentorProfile", "mp2"): {"name": "Corey Second", "cbmEmail": COREY,
                                            "contactRecordId": "cC"},
                (cfg.parent_entity, "R1"): {"name": "Agape Bakery",
                                            f"{cfg.parent_manager_link}Id": "mp1"},
                ("Contact", "c1"): {"name": "Pat Koran", "emailAddress": "pat@x.com"},
                ("Contact", "c2"): {"name": "Sam Jones", "emailAddress": "sam@y.org"},
                ("Contact", "c3"): {"name": "No Email"},
                ("Contact", "cD"): {"name": "Dana Mentor", "emailAddress": "dana.home@gmail.com"},
                ("Contact", "cC"): {"name": "Corey Second", "emailAddress": "corey.home@gmail.com"},
            },
        )
        self.cfg = cfg
        self.attendees = {}
        self.selects = []
        self.related[cfg.comanager_link] = [
            {"id": "mp2", "name": "Corey Second", "cbmEmail": COREY, "contactRecordId": "cC"}]

    async def get(self, entity, record_id, select=None):
        self.selects.append((entity, select or ""))
        return await super().get(entity, record_id, select)

    async def list_related(self, entity, record_id, link, **kw):
        if link == "sessionAttendees":
            return {"list": [dict(self.records.get(("Contact", c), {}), id=c)
                             for c in self.attendees.get(record_id, [])]}
        return await super().list_related(entity, record_id, link, **kw)

    async def relate(self, entity, record_id, link, related_id):
        await super().relate(entity, record_id, link, related_id)
        if link == "sessionAttendees":
            self.attendees.setdefault(record_id, [])
            if related_id not in self.attendees[record_id]:
                self.attendees[record_id].append(related_id)

    async def unrelate(self, entity, record_id, link, related_id):
        await super().unrelate(entity, record_id, link, related_id)
        if link == "sessionAttendees" and related_id in self.attendees.get(record_id, []):
            self.attendees[record_id].remove(related_id)

    def seed(self, sid="s1", attendees=("c1",), **fields):
        self.records[("CSession", sid)] = dict({
            "id": sid, "name": "Kickoff", "status": "Scheduled", "dateStart": START,
            "dateEnd": END, self.cfg.session_parent_fk: "R1"}, **fields)
        self.attendees[sid] = list(attendees)
        return sid

    def state(self, sid):
        rec = self.records[("CSession", sid)]
        return {k: rec.get(k) for k in SEVEN}

    def writes(self, sid, field):
        return [u[2][field] for u in self.updates
                if u[0] == "CSession" and u[1] == sid and field in u[2]]


class Google:
    """Google Calendar, one calendar per mailbox. A change or a read of an
    event on a calendar that does not hold it is refused as not found, which
    is what a request sent as the wrong member meets."""

    def __init__(self):
        self.calendars = {}     # mailbox -> {event id -> event}
        self.calls = []         # (mailbox, operation, event id, body, sendUpdates)
        self.fail = {}          # operation -> [exception, ...] raised first
        self.clients = []       # every client built, in order
        self._seq = 0

    def client(self, sa_info, mailbox, timeout=20):
        cal = _Cal(self, mailbox)
        self.clients.append(cal)
        return cal

    def ops(self, op=None):
        return [c for c in self.calls if op is None or c[1] == op]

    def put(self, mailbox, event_id, **event):
        self.calendars.setdefault(mailbox, {})[event_id] = dict(event, id=event_id)


class _Cal:
    def __init__(self, google, mailbox):
        self.g, self.mailbox = google, mailbox

    def _maybe_fail(self, op):
        queued = self.g.fail.get(op) or []
        if queued:
            raise queued.pop(0)

    def _events(self):
        return self.g.calendars.setdefault(self.mailbox, {})

    def _missing(self):
        return CalendarError("Calendar HTTP 404", kind=KIND_NOT_FOUND, status=404,
                             mailbox=self.mailbox)

    async def create_event(self, body, *, send_updates="all"):
        self.g.calls.append((self.mailbox, "create", None, body, send_updates))
        self._maybe_fail("create")
        self.g._seq += 1
        eid = f"ev{self.g._seq}"
        self._events()[eid] = dict(body, id=eid, hangoutLink=MEET)
        return dict(self._events()[eid])

    async def get_event(self, event_id):
        self.g.calls.append((self.mailbox, "get", event_id, None, None))
        if event_id not in self._events():
            raise self._missing()
        return dict(self._events()[event_id])

    async def get_replies(self, event_id):
        self.g.calls.append((self.mailbox, "replies", event_id, None, None))
        self._maybe_fail("replies")
        if event_id not in self._events():
            raise self._missing()
        return gcalendar.attendee_replies(self._events()[event_id])

    async def patch_event(self, event_id, body, *, send_updates="all"):
        self.g.calls.append((self.mailbox, "patch", event_id, body, send_updates))
        self._maybe_fail("patch")
        if event_id not in self._events():
            raise self._missing()
        self._events()[event_id].update(body)
        return dict(self._events()[event_id])

    async def delete_event(self, event_id, *, send_updates="all"):
        self.g.calls.append((self.mailbox, "delete", event_id, None, send_updates))
        self._maybe_fail("delete")
        self._events().pop(event_id, None)  # a missing event counts as done, as in the client


@pytest.fixture(autouse=True)
def _world(monkeypatch):
    monkeypatch.setattr(comms_service, "_sa_info", {"client_email": "sa@x"})

    async def _no_sleep(_):
        return None

    monkeypatch.setattr(gcal.asyncio, "sleep", _no_sleep)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def on(monkeypatch):
    """The switch SESSION_INVITATIONS on."""
    monkeypatch.setenv("SESSION_INVITATIONS", "true")
    get_settings.cache_clear()


@pytest.fixture
def google(monkeypatch):
    g = Google()
    monkeypatch.setattr(gcal, "CalendarClient", g.client)
    return g


def _busy(attempts=4):
    return CalendarError("Calendar PATCH HTTP 403 rateLimitExceeded", kind=KIND_BUSY,
                         status=403, reason="ratelimitexceeded", attempts=attempts,
                         mailbox=DANA)


async def _create(cfg, crm, attendees=("c1",), user="u1", name="Dana Mentor", **kw):
    return await service.create_session(
        cfg, crm, "R1", dict(NEW), list(attendees), owner_user_id=user,
        settings=SETTINGS, actor_name=name, **kw)


async def _update(cfg, crm, sid, changes, attendees=None, user="u1", name="Dana Mentor", **kw):
    return await service.update_session(
        cfg, crm, sid, changes, attendees, user_id=user, settings=SETTINGS,
        actor_name=name, **kw)


def _invited(google, mailbox, event_id):
    return [a["email"] for a in google.calendars[mailbox][event_id].get("attendees") or []]


# --- the organizer ------------------------------------------------------------


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_create_stores_the_organizer_and_the_state(cfg, on, google):
    crm = Crm(cfg)
    session = await _create(cfg, crm, attendees=("c1", "c3", "cD"))
    sid = session["id"]
    cal = session["calendar"]
    assert cal["ok"] is True and cal["eventId"] == "ev1" and cal["meetLink"] == MEET
    assert cal["action"] == gcal.ACTION_SENT and "inviteError" not in cal
    # The event is on the calendar of the member saving, who is its organizer.
    assert list(google.calendars) == [DANA]
    state = crm.state(sid)
    assert state["calendarOrganizerId"] == "u1"
    assert state["invitationStatus"] == "Sent"
    assert state["invitationSentBy"] == "Dana Mentor"
    datetime.strptime(state["invitationSentAt"], "%Y-%m-%d %H:%M:%S")  # the CRM's UTC format
    assert state["invitationNote"] is None
    # Created quietly, then invited: the member's own Contact and the contact
    # with no address are not invited.
    assert [(c[1], c[4]) for c in google.calls] == [("create", "none"), ("patch", "all")]
    assert _invited(google, DANA, "ev1") == ["pat@x.com"]
    assert [p["email"] for p in cal["invited"]] == ["pat@x.com"]
    assert {p["id"]: p["code"] for p in cal["notInvited"]} == {"c3": "noEmail", "cD": "organizer"}
    assert session["invitation"]["status"] == "Sent" and session["invitation"]["hasEvent"]
    assert cal["invitation"] == session["invitation"]


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_a_second_members_change_is_sent_as_the_organizers_mailbox(cfg, on, google):
    """A co-mentor or co-manager changes the time: the change goes to the
    organizer's calendar, as the organizer's mailbox, and the invitees are
    told. The second member's own calendar is never touched."""
    crm = Crm(cfg)
    sid = (await _create(cfg, crm, attendees=("c1", "cC")))["id"]
    google.calls.clear()
    session = await _update(cfg, crm, sid, {"dateStart": MOVED, "dateEnd": MOVED_END},
                            ["c1", "cC"], user="u2", name="Corey Second")
    cal = session["calendar"]
    assert cal["ok"] is True and cal["updated"] is True and cal["notified"] is True
    assert cal["action"] == gcal.ACTION_UPDATED
    (mailbox, op, event_id, body, send), = google.calls
    assert (mailbox, op, event_id, send) == (DANA, "patch", "ev1", "all")
    assert body["start"] == {"dateTime": MOVED.replace(" ", "T") + "Z"}
    # The second member is on the invitation at the chapter address; the
    # organizer is never invited to their own event.
    assert [a["email"] for a in body["attendees"]] == ["pat@x.com", COREY]
    assert COREY not in google.calendars
    state = crm.state(sid)
    assert state["calendarOrganizerId"] == "u1"          # the event did not move
    assert state["invitationSentBy"] == "Corey Second"   # who sent the update
    assert cal["fields"]["Start"] == {"from": START, "to": MOVED}
    assert "description" not in body                     # the message was not sent: untouched


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_a_second_members_cancel_deletes_the_organizers_event(cfg, on, google):
    crm = Crm(cfg)
    sid = (await _create(cfg, crm))["id"]
    google.calls.clear()
    session = await _update(cfg, crm, sid, {"status": "Cancelled"}, user="u2", name="Corey Second")
    assert session["calendar"]["ok"] is True and session["calendar"]["cancelled"] is True
    assert session["calendar"]["action"] == gcal.ACTION_CANCELLED
    assert google.calls == [(DANA, "delete", "ev1", None, "all")]   # the invitees are told
    assert google.calendars[DANA] == {}
    state = crm.state(sid)
    assert state["calendarOrganizerId"] is None and state["invitationStatus"] is None
    assert session["googleCalendarEventId"] is None and session["videoMeetingLink"] is None
    # When and by whom the cancellation went out (the repair round, 12-17-26).
    assert state["invitationSentBy"] == "Corey Second"
    datetime.strptime(state["invitationSentAt"], "%Y-%m-%d %H:%M:%S")


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_no_stored_organizer_falls_back_to_the_assigned_user_and_stores_it(cfg, on, google):
    """A session made before the feature: the event is on the calendar of the
    member who made the session (``assignedUserId``). A second member's change
    finds it there and the organizer is then stored."""
    crm = Crm(cfg)
    sid = crm.seed(googleCalendarEventId="ev9", assignedUserId="u1", videoMeetingLink=MEET)
    google.put(DANA, "ev9", summary="Kickoff")
    session = await _update(cfg, crm, sid, {"dateStart": MOVED}, user="u2", name="Corey Second")
    assert session["calendar"]["ok"] is True and session["calendar"]["updated"] is True
    patches = google.ops("patch")
    assert [(c[0], c[2], c[4]) for c in patches] == [(DANA, "ev9", "all")]
    assert crm.state(sid)["calendarOrganizerId"] == "u1"
    # Stored: the next change asks no calendar which one holds the event.
    google.calls.clear()
    await _update(cfg, crm, sid, {"name": "Renamed"}, user="u2", name="Corey Second")
    assert [(c[0], c[1]) for c in google.calls] == [(DANA, "patch")]


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_no_stored_organizer_and_the_event_on_the_savers_calendar(cfg, on, google):
    """The event was made by the member saving now, not by the assigned user
    (a session whose event was added later): the calendar that holds it wins."""
    crm = Crm(cfg)
    sid = crm.seed(googleCalendarEventId="ev9", assignedUserId="u1")
    google.put(COREY, "ev9", summary="Kickoff")
    session = await _update(cfg, crm, sid, {"dateStart": MOVED}, user="u2", name="Corey Second")
    assert session["calendar"]["ok"] is True
    assert [(c[0], c[1]) for c in google.calls] == [(DANA, "get"), (COREY, "get"), (COREY, "patch")]
    assert crm.state(sid)["calendarOrganizerId"] == "u2"


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_an_organizer_with_no_mailbox_is_named_and_the_event_is_not_moved(cfg, on, google):
    crm = Crm(cfg)
    sid = (await _create(cfg, crm))["id"]
    crm.records[("CMentorProfile", "mp1")]["cbmEmail"] = ""    # the organizer has left
    google.calls.clear()
    session = await _update(cfg, crm, sid, {"dateStart": MOVED}, user="u2", name="Corey Second")
    cal = session["calendar"]
    assert cal["ok"] is False and cal["failed"] == "organizer" and cal["organizerGone"] is True
    assert cal["error"] == (
        "The calendar event is on the calendar of Dana Mentor, who has no CBM email "
        "address now, so it could not be changed. It was not moved to another calendar.")
    assert google.calls == []                                   # nothing sent as anyone else
    state = crm.state(sid)
    assert state["invitationStatus"] == "Not sent" and state["invitationNote"] == cal["error"]
    assert state["calendarOrganizerId"] == "u1"


async def test_each_save_builds_a_new_calendar_client(on, google):
    """The retry's waiting time is counted per client, so no client outlives
    a save."""
    crm = Crm(MENTOR)
    sid = (await _create(MENTOR, crm))["id"]
    await _update(MENTOR, crm, sid, {"dateStart": MOVED})
    await _update(MENTOR, crm, sid, {"name": "Renamed"})
    assert len(google.clients) == 3 and len({id(c) for c in google.clients}) == 3


# --- the three ways to save ---------------------------------------------------


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
@pytest.mark.parametrize("how", ["skipCalendar", "withoutInviting", "withoutNotifying"])
async def test_without_inviting_is_remembered_and_stays_uninvited(cfg, how, on, google):
    """Saved without an invitation: no event, the state Not invited, and no
    later save invites anyone until the member sends one (fact 29)."""
    crm = Crm(cfg)
    kw = {"skip_calendar": True} if how == "skipCalendar" else {"invitation": how}
    session = await _create(cfg, crm, **kw)
    sid = session["id"]
    assert session["calendar"]["ok"] is True and session["calendar"]["declined"] is True
    assert session["calendar"]["action"] == gcal.ACTION_NOT_INVITED
    assert crm.state(sid)["invitationStatus"] == "Not invited"
    assert crm.state(sid)["calendarOrganizerId"] is None
    # A notes-only save, then a change of time, then a change of invitees:
    # each from the old page, which sends no choice.
    for changes, attendees in (({"sessionNotes": "<p>n</p>"}, ["c1"]),
                               ({"dateStart": MOVED}, ["c1"]),
                               ({}, ["c1", "c2"])):
        again = await _update(cfg, crm, sid, changes, attendees)
        assert again["calendar"]["ok"] is True and again["calendar"]["notInvited"] is True
        assert "action" not in again["calendar"]
    assert google.calls == [] and google.calendars == {}
    assert crm.state(sid)["invitationStatus"] == "Not invited"
    # The member sends it: now the event is made and the invitees are emailed.
    sent = await _update(cfg, crm, sid, {}, ["c1", "c2"], invitation="send")
    assert sent["calendar"]["action"] == gcal.ACTION_SENT
    assert [(c[1], c[4]) for c in google.calls] == [("create", "none"), ("patch", "all")]
    assert crm.state(sid)["invitationStatus"] == "Sent"
    assert crm.state(sid)["calendarOrganizerId"] == "u1"


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_a_save_that_changes_nothing_the_invitees_see_makes_no_calendar_request(
        cfg, on, google):
    """The form sends the attendee list, and may send a field with the value
    it already has, on every save. Neither is a change."""
    crm = Crm(cfg)
    sid = (await _create(cfg, crm, attendees=("c1", "c2")))["id"]
    google.calls.clear()
    writes = len(crm.updates)
    for changes, attendees in (
            ({"sessionNotes": "<p>notes</p>"}, ["c2", "c1"]),      # the same people
            ({"nextSteps": "<p>next</p>", "name": "Kickoff", "dateStart": START}, ["c1", "c2"]),
            ({"sessionNotes": "<p>more</p>"}, None)):
        session = await _update(cfg, crm, sid, changes, attendees)
        assert session["calendar"]["ok"] is True and session["calendar"]["skipped"] is True
        assert "action" not in session["calendar"]
    assert google.calls == [] and len(google.clients) == 1          # not even a client
    # Only the notes were written; the invitation's state was left alone.
    assert all(not (set(u[2]) & set(SEVEN)) for u in crm.updates[writes:])
    # A real change of invitees is one.
    session = await _update(cfg, crm, sid, {}, ["c1"])
    assert session["calendar"]["updated"] is True
    assert _invited(google, DANA, "ev1") == ["pat@x.com"]


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_without_notifying_changes_the_event_and_tells_nobody(cfg, on, google):
    crm = Crm(cfg)
    sid = (await _create(cfg, crm))["id"]
    google.calls.clear()
    session = await _update(cfg, crm, sid, {"dateStart": MOVED, "dateEnd": MOVED_END},
                            ["c1"], invitation="withoutNotifying")
    cal = session["calendar"]
    assert cal["ok"] is True and cal["updated"] is True and cal["notified"] is False
    assert cal["action"] == gcal.ACTION_NOT_NOTIFIED
    (mailbox, op, event_id, body, send), = google.calls
    assert (mailbox, op, event_id, send) == (DANA, "patch", "ev1", "none")
    state = crm.state(sid)
    assert state["invitationStatus"] == "Not notified" and state["invitationSentBy"] == "Dana Mentor"
    # A later notes-only save still tells nobody; "send" then tells everyone.
    google.calls.clear()
    assert (await _update(cfg, crm, sid, {"sessionNotes": "<p>n</p>"}, ["c1"]))["calendar"]["skipped"]
    assert google.calls == []
    sent = await _update(cfg, crm, sid, {}, ["c1"], invitation="send")
    assert [(c[1], c[4]) for c in google.calls] == [("patch", "all")]
    assert sent["calendar"]["action"] == gcal.ACTION_UPDATED
    assert crm.state(sid)["invitationStatus"] == "Sent"


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_the_default_with_no_choice_sends_as_before(cfg, on, google):
    """The old page sends no choice: a change of time on an invited session
    is sent to everyone, and a first save invites, exactly as before."""
    crm = Crm(cfg)
    sid = (await _create(cfg, crm))["id"]
    await _update(cfg, crm, sid, {"dateStart": MOVED}, ["c1"])
    assert [(c[1], c[4]) for c in google.calls] == [
        ("create", "none"), ("patch", "all"), ("patch", "all")]


async def test_an_unknown_choice_is_refused_before_anything_is_written(on, google):
    crm = Crm(MENTOR)
    with pytest.raises(service.SessionError):
        await _create(MENTOR, crm, invitation="sometimes")
    assert crm.created == []
    sid = crm.seed()
    with pytest.raises(service.SessionError):
        await _update(MENTOR, crm, sid, {"name": "X"}, invitation="sometimes")
    assert crm.updates == []


# --- failures: in words, and stored -------------------------------------------


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_a_failed_send_stores_not_sent_with_the_reason_in_words(cfg, on, google):
    """The event is made; adding the invitees is refused after several tries
    (Doug's first issue). The session says so, and the next save sends them."""
    crm = Crm(cfg)
    google.fail["patch"] = [_busy()]
    session = await _create(cfg, crm)
    sid, cal = session["id"], session["calendar"]
    assert cal["ok"] is True and cal["eventId"] == "ev1" and cal["failed"] == "invite"
    assert cal["reason"] == "Google was busy and refused the request after several tries."
    assert cal["passing"] is True and cal["action"] == gcal.ACTION_FAILED
    assert cal["inviteError"].startswith("The invitations were not sent. Google was busy")
    state = crm.state(sid)
    assert state["invitationStatus"] == "Not sent"
    assert state["invitationNote"] == "Google was busy and refused the request after several tries."
    assert state["calendarOrganizerId"] == "u1" and state["invitationSentAt"] is None
    for word in ("403", "rateLimitExceeded", "HTTP", "PATCH", "re-save"):
        assert word not in state["invitationNote"] and word not in cal["inviteError"]
    # The next save, of the notes alone, sends the invitation that is owed.
    again = await _update(cfg, crm, sid, {"sessionNotes": "<p>n</p>"}, ["c1"])
    assert again["calendar"]["ok"] is True and again["calendar"]["action"] == gcal.ACTION_SENT
    assert _invited(google, DANA, "ev1") == ["pat@x.com"]
    state = crm.state(sid)
    assert state["invitationStatus"] == "Sent" and state["invitationNote"] is None


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_a_failed_change_is_in_words_and_stored(cfg, on, google):
    """Left by task 1 as technical text: a change to an existing event that
    fails now reaches the member in words."""
    crm = Crm(cfg)
    sid = (await _create(cfg, crm))["id"]
    google.fail["patch"] = [CalendarError(
        "Calendar PATCH /calendars/primary/events/ev1 for dana: HTTP 400 {...}",
        kind=KIND_REFUSED, status=400, detail="Invalid attendee email.", mailbox=DANA)]
    session = await _update(cfg, crm, sid, {"dateStart": MOVED}, ["c1"])
    cal = session["calendar"]
    assert cal["ok"] is False and cal["failed"] == "update" and cal["passing"] is False
    assert cal["error"] == (
        "Google refused the request and gave this reason: Invalid attendee email. Open the "
        "session and press Save session to try again. If that fails as well, report it from Help.")
    for word in ("HTTP", "PATCH", "/calendars", "400"):
        assert word not in cal["error"]
    state = crm.state(sid)
    assert state["invitationStatus"] == "Not sent"
    assert state["invitationNote"] == (
        "Google refused the request and gave this reason: Invalid attendee email.")
    assert session["dateStart"] == MOVED                      # the save itself stands


async def test_a_failed_create_and_a_failed_write_back_are_in_words(on, google):
    crm = Crm(MENTOR)
    google.fail["create"] = [_busy()]
    session = await _create(MENTOR, crm)
    cal = session["calendar"]
    assert session["id"] and cal["ok"] is False and cal["failed"] == "create"
    assert cal["error"] == ("Google was busy and refused the request after several tries. Wait a "
                            "minute, then open the session and press Save session to try again.")
    assert crm.state(session["id"])["invitationStatus"] == "Not sent"
    assert not session.get("googleCalendarEventId")

    # The event's id cannot be recorded: the event is removed, nobody invited.
    crm2 = Crm(MENTOR)
    real = crm2.update

    async def refusing(entity, record_id, payload):
        if entity == "CSession" and "googleCalendarEventId" in payload:
            from core.espo import EspoError
            raise EspoError("update CSession failed: HTTP 500 down")
        return await real(entity, record_id, payload)

    crm2.update = refusing
    session = await _create(MENTOR, crm2)
    cal = session["calendar"]
    assert cal["ok"] is False and "save again to retry" not in cal["error"]
    assert cal["reason"] == ("The calendar event could not be recorded on the session, so it "
                             "was removed before anyone was invited.")
    assert google.ops("delete")[-1][4] == "none" and google.ops("patch") == []
    assert crm2.state(session["id"])["invitationStatus"] == "Not sent"


async def test_a_long_reason_is_cut_to_fit_the_note(on, google):
    """``invitationNote`` holds 255 characters; the whole sentence stays in
    the answer."""
    crm = Crm(MENTOR)
    sid = (await _create(MENTOR, crm))["id"]
    google.fail["patch"] = [CalendarError(
        "x", kind=KIND_REFUSED, status=400, detail="An address was refused. " * 30, mailbox=DANA)]
    session = await _update(MENTOR, crm, sid, {"dateStart": MOVED})
    note = crm.state(sid)["invitationNote"]
    assert len(note) == 255 and note.endswith("…")
    assert len(session["calendar"]["reason"]) > 255
    assert session["calendar"]["reason"].startswith(note[:-1])


async def test_a_failure_met_again_is_recorded_once(on, google):
    crm = Crm(MENTOR)
    sid = (await _create(MENTOR, crm))["id"]
    google.fail["patch"] = [_busy(), _busy()]
    first = await _update(MENTOR, crm, sid, {"dateStart": MOVED})
    second = await _update(MENTOR, crm, sid, {"sessionNotes": "<p>n</p>"})
    assert first["calendar"]["action"] == gcal.ACTION_FAILED
    assert second["calendar"]["ok"] is False and "action" not in second["calendar"]


async def test_a_state_the_crm_refuses_never_fails_the_save(on, google):
    crm = Crm(MENTOR)
    real = crm.update

    async def refusing(entity, record_id, payload):
        if entity == "CSession" and "invitationStatus" in payload:
            from core.espo import EspoError
            raise EspoError("update CSession failed: HTTP 403 forbidden")
        return await real(entity, record_id, payload)

    crm.update = refusing
    session = await _create(MENTOR, crm)
    assert session["calendar"]["ok"] is True and session["calendar"]["eventId"] == "ev1"
    assert "could not be recorded" in session["calendar"]["stateError"]


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_a_follow_up_session_carries_its_invitation_state(cfg, on, google):
    """The session booked from "Next session": declined invitations are
    stored as Not invited, and a failed one comes back in words."""
    crm = Crm(cfg)
    sid = crm.seed(status="Scheduled")
    nxt = _stamp(21, 15)
    session = await _update(cfg, crm, sid, {"status": "Completed", "nextSessionDateTime": nxt},
                            skip_follow_up_invite=True)
    fu = session["followUp"]
    assert fu["created"] is True and fu["calendar"]["declined"] is True
    assert fu["invitation"]["status"] == "Not invited"
    assert crm.state(fu["id"])["invitationStatus"] == "Not invited"

    crm = Crm(cfg)
    sid = crm.seed(status="Scheduled")
    crm.related[cfg.parent_contacts_link] = [{"id": "c1", "name": "Pat Koran"}]
    google.fail["patch"] = [_busy()]
    session = await _update(cfg, crm, sid, {"status": "Completed", "nextSessionDateTime": nxt})
    fu = session["followUp"]
    assert fu["created"] is True and fu["calendar"]["failed"] == "invite"
    assert fu["invitation"]["status"] == "Not sent"
    assert fu["invitation"]["note"] == (
        "Google was busy and refused the request after several tries.")
    assert fu["calendar"]["reason"] == fu["invitation"]["note"]
    assert fu["calendar"]["passing"] is True


# --- the message --------------------------------------------------------------


def test_the_standard_message_fills_its_placeholders_and_empty_gives_the_built_in_text():
    built_in = gcal.standard_message(SETTINGS, member="Dana Mentor", member_email=DANA)
    assert built_in == (
        "Dana Mentor of Lakeside Business Mentors has scheduled this meeting with you.\n"
        "\n"
        "Use the meeting link in this invitation to join.\n"
        "\n"
        "To change the time, or to add someone to the meeting, reply to Dana Mentor at "
        "dana@chapter.org.")
    own = types.SimpleNamespace(
        organization_name="Lakeside Business Mentors",
        session_invitation_message=r"Hello from {{member}} ({{member_email}}).\n\n{{chapter}} / {{org}}")
    assert gcal.standard_message(own, member="Dana Mentor", member_email=DANA) == (
        "Hello from Dana Mentor (dana@chapter.org).\n\n"
        "Lakeside Business Mentors / Lakeside Business Mentors")
    blank = types.SimpleNamespace(organization_name="Lakeside Business Mentors",
                                  session_invitation_message="   ")
    assert gcal.standard_message(blank, member="Dana Mentor", member_email=DANA) == built_in
    assert "{{" not in built_in


def test_the_built_in_message_speaks_of_a_link_only_where_there_is_one():
    without = gcal.standard_message(SETTINGS, member="Dana Mentor", member_email=DANA, has_link=False)
    assert "link" not in without and "\n\n\n" not in without
    assert without.startswith("Dana Mentor of") and without.endswith("dana@chapter.org.")
    # A chapter's own words are never cut.
    own = types.SimpleNamespace(organization_name="L", session_invitation_message=gcal.LINK_LINE)
    assert gcal.standard_message(own, member="D", member_email=DANA, has_link=False) == gcal.LINK_LINE


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_the_invitation_carries_the_members_message(cfg, on, google):
    crm = Crm(cfg)
    # No message sent: the standard one, which no longer names the record (SI8).
    session = await _create(cfg, crm)
    sid = session["id"]
    described = google.calendars[DANA]["ev1"]["description"]
    assert described.startswith("Dana Mentor of Lakeside Business Mentors has scheduled")
    assert "Agape Bakery" not in described and "Scheduled from" not in described
    assert crm.state(sid)["invitationMessage"] == described
    # The member's own words, with line breaks, become the description.
    mine = "Bring last year's figures.\n\nPark behind the building."
    session = await _update(cfg, crm, sid, {}, ["c1"], invitation_message=mine)
    assert session["calendar"]["updated"] is True              # the message alone is a change
    assert google.calendars[DANA]["ev1"]["description"] == mine
    assert crm.state(sid)["invitationMessage"] == mine
    assert session["calendar"]["fields"]["Message to invitees"]["to"] == mine
    # The same message again is no change.
    google.calls.clear()
    assert (await _update(cfg, crm, sid, {}, ["c1"], invitation_message=mine + "  \r\n")
            )["calendar"]["skipped"] is True
    assert google.calls == []

    crm2 = Crm(cfg)
    await _create(cfg, crm2, invitation_message="Our first meeting.")
    assert google.calendars[DANA]["ev2"]["description"] == "Our first meeting."


async def test_a_hand_typed_link_keeps_its_join_line_when_the_message_changes(on, google):
    crm = Crm(MENTOR)
    zoom = "https://zoom.us/j/123"
    session = await service.create_session(
        MENTOR, crm, "R1", dict(NEW, videoMeetingLink=zoom), ["c1"], owner_user_id="u1",
        settings=SETTINGS, actor_name="Dana Mentor", invitation_message="First.")
    assert google.calendars[DANA]["ev1"]["description"] == f"First.\nJoin: {zoom}"
    await _update(MENTOR, crm, session["id"], {}, ["c1"], invitation_message="Second.")
    assert google.calendars[DANA]["ev1"]["description"] == f"Second.\nJoin: {zoom}"


# --- who is invited ------------------------------------------------------------


def test_the_invited_list_follows_the_same_rules_as_the_address_list():
    session = {"attendeeDetails": [
        {"id": "a", "name": "A", "email": " Pat@X.com "},
        {"id": "b", "name": "B", "email": "pat@x.com"},          # the same address
        {"id": "c", "name": "C", "email": ""},
        {"id": "d", "name": "D", "email": "d.home@gmail.com"},   # a member
        {"id": "e", "name": "E", "email": "e.home@gmail.com"},   # a member with no mailbox
        {"id": "f", "name": "F", "email": "f@x.com"},            # a former contact
        {"id": "g", "name": "G", "email": "org@chapter.org"},    # the organizer
        {"id": "h", "name": "H", "email": "h@x.com"},
    ]}
    members, former = {"d": "d@chapter.org", "e": ""}, {"f"}
    invited, left = gcal._classify(session, "org@chapter.org", members, former)
    assert [p["email"] for p in invited] == gcal._attendee_emails(
        session, "org@chapter.org", members, former)
    assert [p["email"] for p in invited] == ["pat@x.com", "d@chapter.org", "h@x.com"]
    assert [p["member"] for p in invited] == [False, True, False]
    assert {p["id"]: p["code"] for p in left} == {
        "b": "duplicate", "c": "noEmail", "e": "memberNoEmail", "f": "former", "g": "organizer"}
    assert {p["id"]: p["reason"] for p in left} == {
        "b": "the same email address as A", "c": "no email address",
        "e": "a chapter member with no chapter email address", "f": "a former contact",
        "g": "the organizer: the event is on this person's own calendar"}


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_a_former_contact_is_not_invited(cfg, on, google, monkeypatch):
    async def former(cfg_, client, session, parent_id):
        return {"c2"}

    monkeypatch.setattr(gcal, "_former_contact_ids", former)
    crm = Crm(cfg)
    session = await _create(cfg, crm, attendees=("c1", "c2"))
    assert _invited(google, DANA, "ev1") == ["pat@x.com"]
    assert [(p["id"], p["code"]) for p in session["calendar"]["notInvited"]] == [("c2", "former")]


# --- the preview ---------------------------------------------------------------


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_the_preview_of_a_new_session(cfg, on, google):
    crm = Crm(cfg)
    out = await gcal.invitation_preview(
        SETTINGS, cfg, crm, "u1", parent_id="R1", changes=dict(NEW),
        attendees=["c1", "c3", "cD", "cC", "gone"], actor_name="Dana Mentor")
    assert out["enabled"] is True and out["kind"] == "invitation" and out["hasEvent"] is False
    assert out["organizer"] == {"userId": "u1", "name": "Dana Mentor", "mailbox": DANA, "isYou": True}
    assert [(p["name"], p["email"], p["member"]) for p in out["invited"]] == [
        ("Pat Koran", "pat@x.com", False), ("Corey Second", COREY, True)]
    assert [(p["id"], p["reason"]) for p in out["notInvited"]] == [
        ("c3", "no email address"),
        ("cD", "the organizer: the event is on this person's own calendar"),
        ("gone", "no email address")]
    assert out["title"] == "Kickoff" and out["dateStart"] == START
    assert out["meetingLink"] is None and out["meetWillBeMade"] is True
    assert out["message"] == out["standardMessage"]
    assert out["message"].startswith("Dana Mentor of Lakeside Business Mentors")
    assert out["changes"] == [] and out["problem"] is None
    assert google.calls == [] and crm.updates == [] and crm.created == []   # reads only


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_the_preview_of_a_change_says_what_changed_in_words(cfg, on, google):
    crm = Crm(cfg)
    sid = (await _create(cfg, crm, attendees=("c1", "c2")))["id"]
    google.calls.clear()
    writes = len(crm.updates)
    moved, moved_end = "2031-12-16 19:00:00", "2031-12-16 20:30:00"
    crm.records[("CSession", sid)].update(dateStart="2031-12-15 15:00:00",
                                          dateEnd="2031-12-15 16:00:00")
    out = await gcal.invitation_preview(
        SETTINGS, cfg, crm, "u2", session_id=sid,
        changes={"dateStart": moved, "dateEnd": moved_end, "name": "Review"},
        attendees=["c1", "cC"], message="New words.", actor_name="Corey Second",
        time_zone="America/New_York")
    assert out["kind"] == "update" and out["hasEvent"] is True and out["status"] == "Sent"
    assert out["changes"] == [
        "Title: Review, was Kickoff",
        "Time: Tue, Dec 16, 2:00 PM, was Mon, Dec 15, 10:00 AM",
        "Length: 90 minutes, was 60 minutes",
        "Added: Corey Second",
        "Removed: Sam Jones",
        "The message was changed",
    ]
    assert [i["what"] for i in out["changeItems"]] == [
        "title", "time", "length", "added", "removed", "message"]
    # The invitation still comes from the organizer's calendar, not the previewer's.
    assert out["organizer"] == {"userId": "u1", "name": "Dana Mentor", "mailbox": DANA,
                                "isYou": False}
    assert [p["email"] for p in out["invited"]] == ["pat@x.com", COREY]
    assert out["message"] == "New words."
    assert google.calls == [] and len(crm.updates) == writes

    # Nothing changed: the save would make no calendar request.
    same = await gcal.invitation_preview(SETTINGS, cfg, crm, "u1", session_id=sid,
                                         changes={"sessionNotes": "<p>n</p>"},
                                         attendees=["c2", "c1"])
    assert same["kind"] == "none" and same["changes"] == []
    # With no time zone the words say UTC rather than guess.
    utc = await gcal.invitation_preview(SETTINGS, cfg, crm, "u1", session_id=sid,
                                        changes={"dateStart": moved})
    assert utc["changes"][0] == "Time: Tue, Dec 16, 7:00 PM UTC, was Mon, Dec 15, 3:00 PM UTC"


async def test_the_preview_where_the_feature_is_absent(google, monkeypatch):
    crm = Crm(MENTOR)                                   # the switch is off
    assert await gcal.invitation_preview(SETTINGS, MENTOR, crm, "u1", parent_id="R1") == {
        "enabled": False}
    monkeypatch.setenv("SESSION_INVITATIONS", "true")
    get_settings.cache_clear()
    six = {k: v for k, v in META.items() if k != "meetingTranscribed"}
    crm = Crm(MENTOR, meta=six)
    sid = crm.seed()
    assert await gcal.invitation_preview(SETTINGS, MENTOR, crm, "u1", session_id=sid) == {
        "enabled": False}
    assert await gcal.invitation_state(SETTINGS, MENTOR, crm, "u1", sid) == {"enabled": False}


# --- replies -------------------------------------------------------------------


def test_replies_map_to_the_four_words():
    event = {"attendees": [
        {"email": "A@x.com", "responseStatus": "accepted"},
        {"email": "b@x.com", "responseStatus": "declined"},
        {"email": "c@x.com", "responseStatus": "tentative"},
        {"email": "d@x.com", "responseStatus": "needsAction"},
        {"email": "e@x.com"},
        {"email": "org@chapter.org", "responseStatus": "accepted", "organizer": True},
        {"responseStatus": "accepted"},
    ]}
    assert gcalendar.attendee_replies(event) == {
        "a@x.com": "Accepted", "b@x.com": "Declined", "c@x.com": "Maybe",
        "d@x.com": "No answer yet", "e@x.com": "No answer yet"}
    assert gcalendar.attendee_replies({}) == {}
    assert set(gcalendar.REPLY_WORDS.values()) == {"Accepted", "Declined", "Maybe", "No answer yet"}


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_the_invitation_state_reads_the_replies_as_the_organizer(cfg, on, google):
    crm = Crm(cfg)
    sid = (await _create(cfg, crm, attendees=("c1", "c2", "c3")))["id"]
    google.calendars[DANA]["ev1"]["attendees"] = [
        {"email": "pat@x.com", "responseStatus": "accepted"},
        {"email": "sam@y.org", "responseStatus": "tentative"},
        {"email": "guest@z.com", "responseStatus": "declined"},
        {"email": DANA, "organizer": True, "responseStatus": "accepted"},
    ]
    google.calls.clear()
    writes = len(crm.updates)
    out = await gcal.invitation_state(SETTINGS, cfg, crm, "u2", sid)   # read by the second member
    assert out["enabled"] is True and out["status"] == "Sent" and out["sentBy"] == "Dana Mentor"
    assert out["repliesRead"] is True and out["hasEvent"] is True
    assert google.calls == [(DANA, "replies", "ev1", None, None)]
    assert [(p["name"], p["email"], p["answer"]) for p in out["invitees"]] == [
        ("Pat Koran", "pat@x.com", "Accepted"), ("Sam Jones", "sam@y.org", "Maybe")]
    assert [(p["id"], p["reason"]) for p in out["notInvited"]] == [("c3", "no email address")]
    assert out["others"] == [{"email": "guest@z.com", "answer": "Declined"}]
    assert out["organizer"]["mailbox"] == DANA and out["organizer"]["isYou"] is False
    assert len(crm.updates) == writes                                   # reads only


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_a_calendar_failure_returns_no_replies_and_no_error(cfg, on, google):
    crm = Crm(cfg)
    sid = (await _create(cfg, crm))["id"]
    google.fail["replies"] = [_busy()]
    out = await gcal.invitation_state(SETTINGS, cfg, crm, "u1", sid)
    assert out["enabled"] is True and out["repliesRead"] is False
    assert "error" not in out and out["status"] == "Sent"
    assert [(p["email"], p["answer"]) for p in out["invitees"]] == [("pat@x.com", None)]
    # A session with no event asks Google nothing.
    google.calls.clear()
    none = await gcal.invitation_state(SETTINGS, cfg, crm, "u1", crm.seed("s2"))
    assert none["repliesRead"] is False and none["hasEvent"] is False and google.calls == []


async def test_get_replies_asks_google_for_the_attendees_only(monkeypatch):
    import httpx

    seen = []

    def handler(request):
        seen.append((request.method, request.url.path, dict(request.url.params)))
        return httpx.Response(200, json={"id": "ev1", "attendees": [
            {"email": "pat@x.com", "responseStatus": "accepted"}]})

    real = httpx.AsyncClient
    monkeypatch.setattr(gcalendar.httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(handler), **kw))

    async def token(self, scope=None):
        return "tok"

    monkeypatch.setattr(gcalendar.CalendarClient, "_token", token)
    client = gcalendar.CalendarClient({"client_email": "sa@x"}, DANA)
    assert await client.get_replies("ev1") == {"pat@x.com": "Accepted"}
    assert seen == [("GET", "/calendar/v3/calendars/primary/events/ev1",
                     {"fields": "id,status,attendees(email,responseStatus,organizer,self)"})]


# --- send now -------------------------------------------------------------------


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_send_makes_the_invitation_of_an_uninvited_session(cfg, on, google):
    crm = Crm(cfg)
    sid = (await _create(cfg, crm, invitation="withoutInviting"))["id"]
    session = await service.send_invitation(cfg, crm, sid, user_id="u1", settings=SETTINGS,
                                            actor_name="Dana Mentor")
    assert session["calendar"]["ok"] is True and session["calendar"]["action"] == gcal.ACTION_SENT
    assert _invited(google, DANA, "ev1") == ["pat@x.com"]
    assert session["invitation"]["status"] == "Sent"
    # Send again, by the second member, with nothing changed: everyone is emailed,
    # as the organizer.
    google.calls.clear()
    again = await service.send_invitation(cfg, crm, sid, user_id="u2", settings=SETTINGS,
                                          actor_name="Corey Second", message="Reminder.")
    assert [(c[0], c[1], c[4]) for c in google.calls] == [(DANA, "patch", "all")]
    assert again["calendar"]["action"] == gcal.ACTION_UPDATED
    assert google.calendars[DANA]["ev1"]["description"] == "Reminder."


async def test_send_refuses_in_words_what_cannot_have_an_invitation(on, google):
    crm = Crm(MENTOR)
    done = crm.seed("s1", status="Completed")
    out = await service.send_invitation(MENTOR, crm, done, user_id="u1", settings=SETTINGS)
    assert out["calendar"]["ok"] is False and out["calendar"]["error"] == (
        "Only a session whose status is Scheduled has an invitation, so nothing was sent.")
    old = crm.seed("s2", dateStart=_stamp(-7, 10), dateEnd=_stamp(-7, 11))
    out = await service.send_invitation(MENTOR, crm, old, user_id="u1", settings=SETTINGS)
    assert out["calendar"]["error"] == (
        "The session's start is in the past, so no invitation was sent.")
    assert google.calls == []
    off = types.SimpleNamespace(gcal_events=False)
    out = await service.send_invitation(MENTOR, crm, crm.seed("s3"), user_id="u1", settings=off)
    assert out["calendar"]["ok"] is False and "switched off" in out["calendar"]["error"]


# --- switch off, or the fields absent: exactly as before -------------------------


async def _story(cfg, crm, google):
    """A create, a change by a second member, a notes-only save, a save
    without an invitation followed by a change, and a cancel. Returns every
    answer and everything asked of Google."""
    out = []
    first = await service.create_session(
        cfg, crm, "R1", dict(NEW), ["c1", "cD"], owner_user_id="u1", settings=SETTINGS)
    out.append(first)
    sid = first["id"]
    out.append(await service.update_session(
        cfg, crm, sid, {"dateStart": MOVED}, ["c1", "cD"], user_id="u2", settings=SETTINGS))
    out.append(await service.update_session(
        cfg, crm, sid, {"sessionNotes": "<p>n</p>"}, ["c1", "cD"], user_id="u1",
        settings=SETTINGS))
    quiet = await service.create_session(
        cfg, crm, "R1", dict(NEW, name="Quiet"), ["c1"], owner_user_id="u1", settings=SETTINGS,
        skip_calendar=True)
    out.append(quiet)
    out.append(await service.update_session(
        cfg, crm, quiet["id"], {"sessionNotes": "<p>n</p>"}, ["c1"], user_id="u1",
        settings=SETTINGS))
    out.append(await service.update_session(
        cfg, crm, sid, {"status": "Cancelled"}, user_id="u1", settings=SETTINGS))
    return out, list(google.calls), copy.deepcopy(google.calendars)


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
@pytest.mark.parametrize("case", ["switch off, fields present", "switch on, fields absent",
                                  "switch on, six of seven fields"])
async def test_switch_off_or_fields_absent_is_exactly_as_before(cfg, case, google, monkeypatch):
    """The baseline is the switch off on a CRM with none of the fields, which
    is the code path of v0.491.0. Each case must give the same answers, key
    for key, ask Google the same things, and never write an invitation field.

    One read is allowed, and only for a session that already holds a calendar
    event id whose event is about to be changed: ``calendarOrganizerId``. That
    field marks an entry ANOTHER person organizes (#178), which must never be
    changed or cancelled, and a session tied while the switch was on is still
    tied after it goes off. A session with no event id costs not one read
    more, and neither does a CRM without the field."""
    plain = {k: v for k, v in META.items() if k not in SEVEN}
    base_crm = Crm(cfg, meta=plain)
    base, base_calls, base_cals = await _story(cfg, base_crm, google)
    # What v0.491.0 does, stated: a second member's change goes to that
    # member's own calendar and misses; the uninvited session is invited by
    # its next save; the description names the record.
    assert base[1]["calendar"]["ok"] is False and "404" in base[1]["calendar"]["error"]
    assert base[4]["calendar"]["eventId"] and base[3]["calendar"] == {
        "ok": True, "skipped": True, "declined": True}
    assert "Agape Bakery" in base_calls[0][3]["description"]
    assert base[2]["calendar"]["updated"] is True          # attendees sent = a change

    google.calls.clear()
    google.calendars.clear()
    google._seq = 0
    if case != "switch off, fields present":
        monkeypatch.setenv("SESSION_INVITATIONS", "true")
        get_settings.cache_clear()
    meta = {"switch off, fields present": dict(META), "switch on, fields absent": plain,
            "switch on, six of seven fields":
                {k: v for k, v in META.items() if k != "invitationMessage"}}[case]
    crm = Crm(cfg, meta=meta)
    got, calls, cals = await _story(cfg, crm, google)

    def strip(event_body):  # the Meet request id is random
        return {k: v for k, v in (event_body or {}).items() if k != "conferenceData"}

    assert got == base
    assert [(c[0], c[1], c[2], strip(c[3]), c[4]) for c in calls] == [
        (c[0], c[1], c[2], strip(c[3]), c[4]) for c in base_calls]
    assert {m: {e: strip(v) for e, v in evs.items()} for m, evs in cals.items()} == {
        m: {e: strip(v) for e, v in evs.items()} for m, evs in base_cals.items()}
    assert crm.updates == base_crm.updates and crm.created == base_crm.created
    for answer in got:
        assert "invitation" not in answer and "invitationsEnabled" not in answer
        assert not (set(answer["calendar"]) & {"action", "invitation", "fields", "reason"})
    assert not any(set(u[2]) & set(SEVEN) for u in crm.updates)
    whose = ("CSession", "calendarOrganizerId")
    # Of the story's six saves three change an event that exists: the second
    # member's change, the save that sends the attendees, and the cancel. The
    # two creates and the save of the session with no event read nothing more.
    assert crm.selects.count(whose) == (3 if "calendarOrganizerId" in meta else 0)
    rest = [s for s in crm.selects if s != whose]
    assert not any(f in select for _, select in rest for f in SEVEN)
    assert rest == base_crm.selects                        # and not one read more


async def test_the_switch_is_read_on_every_request(google, monkeypatch):
    crm = Crm(MENTOR)
    sid = crm.seed()
    assert "invitationsEnabled" not in await service.get_session(crm, sid)
    monkeypatch.setenv("SESSION_INVITATIONS", "true")
    get_settings.cache_clear()
    session = await service.get_session(crm, sid)
    assert session["invitationsEnabled"] is True
    assert session["invitation"] == {
        "status": None, "sentAt": None, "sentBy": None, "note": None, "message": None,
        "organizerId": None, "transcribed": None, "hasEvent": False}


async def test_null_and_empty_read_alike_as_no_state(on, google):
    crm = Crm(MENTOR)
    sid = crm.seed(invitationStatus="", invitationNote="", calendarOrganizerId="",
                   meetingTranscribed="", invitationMessage="")
    summary = (await service.get_session(crm, sid))["invitation"]
    assert all(summary[k] is None for k in
               ("status", "note", "organizerId", "transcribed", "message"))
    # An empty status is not "Not invited": a change of time makes the event.
    session = await _update(MENTOR, crm, sid, {"dateStart": MOVED})
    assert session["calendar"]["eventId"] == "ev1"


def test_the_settings_are_registered_placed_and_in_the_fixture():
    import json
    from pathlib import Path

    from core.settings_areas import AREAS
    from core.settings_registry import INTEGRATION_TAGS, SETTINGS as REGISTRY

    get_settings.cache_clear()
    assert get_settings().session_invitations is False
    assert get_settings().session_invitation_message == ""
    specs = {s.key: s for s in REGISTRY}
    assert specs["session_invitations"].kind == "bool" and not specs["session_invitations"].restart
    assert specs["session_invitation_message"].kind == "text"
    for key in ("session_invitations", "session_invitation_message"):
        assert specs[key].component == "web"
        assert INTEGRATION_TAGS[key] == ("google_workspace", "calendar")
        assert key in repr(AREAS)
    fixture = json.loads(
        (Path(__file__).parent / "fixtures/setup_payload_before_integrations.json").read_text())
    keys = [s["key"] for g in fixture["groups"] for s in g["settings"]]
    assert keys.count("session_invitations") == 1
    assert keys.count("session_invitation_message") == 1


# --- the router: the save's new fields, the three endpoints, the action history --

SLUG = {"CEngagement": "mentorsessions", "CPartnerProfile": "partnersessions",
        "CSponsorProfile": "sponsorsessions"}
USERS = {
    "u1": {"userId": "u1", "userName": "dana", "name": "Dana Mentor", "isAdmin": True,
           "token": "t", "teams": [], "roles": []},
    "u2": {"userId": "u2", "userName": "corey", "name": "Corey Second", "isAdmin": True,
           "token": "t", "teams": [], "roles": []},
}


@pytest.fixture
def app(monkeypatch, google):
    """The application over the in-memory CRM, signed in as Dana; ``w.user``
    switches the sign-in, ``w.recorded`` holds every ``record_action``."""
    from forms.info_request import SPEC
    from main import create_app

    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    monkeypatch.setenv("GCAL_EVENTS", "true")
    monkeypatch.setenv("ORGANIZATION_NAME", "Lakeside Business Mentors")
    get_settings.cache_clear()

    class World:
        pass

    w = World()
    w.user, w.recorded, w.logged, w.crms = USERS["u1"], [], [], {}

    def crm_for(cfg):
        return w.crms.setdefault(cfg.parent_entity, Crm(cfg))

    w.crm_for = crm_for
    monkeypatch.setattr("sessions.router.current_user", lambda request, key=None: w.user)
    monkeypatch.setattr("sessions.router.client_for", lambda settings, u: w.crm)

    async def record_action(user_client, **kw):
        w.recorded.append(kw)

    async def log_action(**kw):
        w.logged.append(kw)
        return True

    monkeypatch.setattr(action_log, "record_action", record_action)
    monkeypatch.setattr(action_log, "log_action", log_action)
    with TestClient(create_app([SPEC])) as client:
        w.http = client
        yield w
    get_settings.cache_clear()


def _api(w, cfg):
    w.crm = w.crm_for(cfg)
    return f"/{SLUG[cfg.parent_entity]}/api"


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
def test_the_endpoints_answer_not_found_while_the_switch_is_off(cfg, app):
    api = _api(app, cfg)
    sid = app.crm.seed()
    assert app.http.post(f"{api}/sessions/invitation/preview", json={"sessionId": sid}
                         ).status_code == 404
    assert app.http.get(f"{api}/sessions/{sid}/invitation").status_code == 404
    assert app.http.post(f"{api}/sessions/{sid}/invitation/send", json={}).status_code == 404
    # The session's own read is untouched by the new address beside it.
    assert app.http.get(f"{api}/sessions/{sid}").json()["name"] == "Kickoff"
    assert app.recorded == []


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
def test_the_save_takes_the_choice_and_records_the_member_who_made_it(cfg, app, on, google):
    api = _api(app, cfg)
    made = app.http.post(f"{api}/records/R1/sessions", json={
        "changes": NEW, "attendees": ["c1"], "invitationMessage": "See you there."}).json()
    sid = made["id"]
    assert made["calendar"]["action"] == "sent" and made["invitation"]["status"] == "Sent"
    assert google.calendars[DANA]["ev1"]["description"] == "See you there."
    (sent,) = app.recorded
    assert sent["action"] == "Session Invitation Sent" and sent["actor_name"] == "Dana Mentor"
    assert (sent["parent_type"], sent["parent_id"]) == (cfg.parent_entity, "R1")
    assert sent["details"]["fields"]["Invitation status"] == {"from": None, "to": "Sent"}
    assert sent["details"]["sessionId"] == sid and sent["outcome"] == "Success"

    # The second member moves it without notifying: recorded as that member,
    # though the request went out as the organizer's mailbox.
    app.user = USERS["u2"]
    app.recorded.clear()
    moved = app.http.put(f"{api}/sessions/{sid}", json={
        "changes": {"dateStart": MOVED}, "attendees": ["c1"],
        "invitation": "withoutNotifying"}).json()
    assert moved["calendar"]["notified"] is False
    assert google.calls[-1][0] == DANA and google.calls[-1][4] == "none"
    (rec,) = app.recorded
    assert rec["action"] == "Session Saved Without Notifying"
    assert rec["actor_id"] == "u2" and rec["actor_name"] == "Corey Second"
    assert rec["parent_id"] == "R1"
    assert rec["details"]["fields"]["Invitation status"] == {"from": "Sent", "to": "Not notified"}
    assert rec["details"]["fields"]["Start"] == {"from": START, "to": MOVED}
    assert rec["details"]["organizerId"] == "u1"

    # A notes-only save records no invitation action at all.
    app.recorded.clear()
    app.http.put(f"{api}/sessions/{sid}", json={
        "changes": {"sessionNotes": "<p>n</p>"}, "attendees": ["c1"]})
    assert app.recorded == []
    # An unknown choice is a readable 400.
    bad = app.http.put(f"{api}/sessions/{sid}", json={"changes": {}, "invitation": "maybe"})
    assert bad.status_code == 400 and "not understood" in bad.json()["detail"]


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
def test_the_three_endpoints(cfg, app, on, google):
    api = _api(app, cfg)
    quiet = app.http.post(f"{api}/records/R1/sessions", json={
        "changes": NEW, "attendees": ["c1"], "skipCalendar": True}).json()
    sid = quiet["id"]
    assert quiet["invitation"]["status"] == "Not invited"
    assert [r["action"] for r in app.recorded] == ["Session Saved Without Inviting"]
    app.recorded.clear()

    preview = app.http.post(f"{api}/sessions/invitation/preview", json={
        "sessionId": sid, "changes": {}, "attendees": ["c1", "c2"]}).json()
    assert preview["kind"] == "invitation" and preview["status"] == "Not invited"
    assert [p["email"] for p in preview["invited"]] == ["pat@x.com", "sam@y.org"]
    new = app.http.post(f"{api}/sessions/invitation/preview", json={
        "parentId": "R1", "changes": NEW, "attendees": ["c1"]}).json()
    assert new["kind"] == "invitation" and new["organizer"]["mailbox"] == DANA

    state = app.http.get(f"{api}/sessions/{sid}/invitation").json()
    assert state["status"] == "Not invited" and state["repliesRead"] is False
    assert app.recorded == [] and google.calls == []          # the reads record nothing

    sent = app.http.post(f"{api}/sessions/{sid}/invitation/send",
                         json={"invitationMessage": "Now."}).json()
    assert sent["calendar"]["action"] == "sent" and sent["invitation"]["status"] == "Sent"
    assert google.calendars[DANA]["ev1"]["description"] == "Now."
    (rec,) = app.recorded
    assert rec["action"] == "Session Invitation Sent" and rec["parent_id"] == "R1"
    assert rec["details"]["fields"]["Invitation status"] == {"from": "Not invited", "to": "Sent"}

    google.calendars[DANA]["ev1"]["attendees"][0]["responseStatus"] = "accepted"
    state = app.http.get(f"{api}/sessions/{sid}/invitation").json()
    assert state["repliesRead"] is True and state["invitees"][0]["answer"] == "Accepted"

    # A failure at Google is an answer in words, recorded as a failure.
    app.recorded.clear()
    google.fail["patch"] = [_busy()]
    failed = app.http.post(f"{api}/sessions/{sid}/invitation/send", json={})
    assert failed.status_code == 200 and failed.json()["calendar"]["ok"] is False
    assert failed.json()["invitation"]["status"] == "Not sent"
    (rec,) = app.recorded
    assert rec["action"] == "Session Invitation Not Sent" and rec["outcome"] == "Failure"
    assert rec["details"]["reason"] == (
        "Google was busy and refused the request after several tries.")


# --- outside invitees (#140, task 4; rulings SI2, SI3, SI4) -----------------------
# A person invited to ONE session who is not a contact of the record: found by
# email address or made from the short form, linked to the session and to
# nothing else, readable by the record's partner or funder managers, and given
# no access. A chapter member is invited at the chapter email address whether
# on the record or not.

import json  # noqa: E402

from core.espo import EspoError  # noqa: E402
from sessions import details, manager_access, outside_invitees  # noqa: E402

MORGAN = "morgan@chapter.org"
VERA = {"firstName": "Vera", "lastName": "Vendor", "emailAddress": "vera@vendor.com"}
NEWBIE = {"firstName": "Nia", "lastName": "Newcomer", "emailAddress": "nia@new.example",
          "phoneNumber": "(216) 555-0142"}


class Outside(Crm):
    """The CRM with people who are not on the record: Vera Vendor (a Contact
    another member made), Morgan Member (a chapter member with a chapter
    email address) and Noel Nomail (a chapter member with none). Contacts are
    found by any stored attribute, and a created Contact gets its name."""

    def __init__(self, cfg, meta=None):
        super().__init__(cfg, meta)
        self.records[("CMentorProfile", "mp1")]["assignedUserId"] = "u1"
        self.records[("CMentorProfile", "mp2")]["assignedUserId"] = "u2"
        self.records.update({
            ("CMentorProfile", "mp3"): {"name": "Morgan Member", "cbmEmail": " Morgan@Chapter.org",
                                        "contactRecordId": "cM", "assignedUserId": "u3"},
            ("CMentorProfile", "mp4"): {"name": "Noel Nomail", "cbmEmail": "",
                                        "contactRecordId": "cN", "assignedUserId": "u4"},
            ("Contact", "c9"): {"name": "Vera Vendor", "firstName": "Vera", "lastName": "Vendor",
                                "emailAddress": "vera@vendor.com", "accountName": "Vendor Co",
                                "accountId": "a9", "assignedUsersIds": ["u9"],
                                "teamsIds": ["t-else"]},
            ("Contact", "cM"): {"name": "Morgan Member", "emailAddress": "morgan.home@gmail.com",
                                "cContactType": ["Mentor"]},
            ("Contact", "cN"): {"name": "Noel Nomail", "emailAddress": "noel.home@gmail.com",
                                "cContactType": ["Member"]},
            ("Account", "a9"): {"name": "Vendor Co"},
        })
        if cfg.create_spec:
            team = getattr(get_settings(), cfg.create_spec.team_name_attr)
            self.records[("Team", "tDomain")] = {"name": team}
        self.mentors = [
            {"id": pid, **self.records[("CMentorProfile", pid)]}
            for pid in ("mp1", "mp2", "mp3", "mp4")]
        self.related[cfg.parent_contacts_link] = [
            {"id": "c1", "name": "Pat Koran"}, {"id": "c2", "name": "Sam Jones"}]

    async def find_one(self, entity, attribute, value, select="id"):
        for (ent, rid), rec in self.records.items():
            if ent == entity and str(rec.get(attribute) or "").lower() == str(value).lower():
                return dict(rec, id=rid)
        return None

    async def list(self, entity, **kw):
        where = kw.get("where") or []
        if entity in ("Account", "Contact") and where:
            row = await self.find_one(entity, where[0]["attribute"], where[0]["value"])
            self.list_calls.append((entity, kw))
            return {"list": [row] if row else []}
        return await super().list(entity, **kw)

    async def create(self, entity, payload):
        made = await super().create(entity, payload)
        if entity == "Contact":
            self.records[(entity, made["id"])]["name"] = (
                f"{payload.get('firstName', '')} {payload.get('lastName', '')}".strip())
        return made

    def made(self, entity=None):
        return [p for e, p in self.created if entity is None or e == entity]

    def written(self):
        """Everything written, as text, to look for a name that must be absent."""
        return json.dumps([self.created, self.updates, self.relates])


class As:
    """The CRM as a partner or funder manager whose role reads Contacts at
    *own*: an attendee whose Contact does not carry the member is not in the
    member's read of a session, and cannot be read by id."""

    def __init__(self, crm, user_id):
        self._crm, self._uid = crm, user_id

    def __getattr__(self, name):
        return getattr(self._crm, name)

    def _mine(self, contact_id):
        return self._uid in (self._crm.records.get(("Contact", contact_id), {})
                             .get("assignedUsersIds") or [])

    async def list_related(self, entity, record_id, link, **kw):
        data = await self._crm.list_related(entity, record_id, link, **kw)
        if link == "sessionAttendees":
            return {"list": [c for c in data["list"] if self._mine(c["id"])]}
        return data


@pytest.fixture
def system(monkeypatch):
    """The organization-wide key reads the CRM the test names (``box.crm``)."""
    box = types.SimpleNamespace(crm=None)
    monkeypatch.setattr(details, "detail_system", lambda: box.crm)
    return box


def _profile_reads(crm):
    """How often every mentor profile was read for the chapter-address rule."""
    return len([c for c in crm.list_calls if c[0] == "CMentorProfile"
                and c[1].get("select") == service._MEMBER_PROFILE_SELECT])


async def _person(cfg, crm, values, mode, user="u1"):
    return await outside_invitees.find_or_make(
        cfg, crm, crm, "R1", dict(values), mode=mode, user_id=user)


def test_the_three_values_ruling_si4_requires():
    assert [k for k, _ in outside_invitees.REQUIRED] == ["firstName", "lastName", "emailAddress"]
    for missing, words in (("firstName", "first name"), ("lastName", "last name"),
                           ("emailAddress", "email address")):
        with pytest.raises(service.SessionError) as exc:
            outside_invitees.check({**VERA, missing: "  "}, "find")
        assert str(exc.value) == f"To invite someone else, give their {words}."
    with pytest.raises(service.SessionError) as exc:
        outside_invitees.check({}, "create")
    assert str(exc.value) == (
        "To invite someone else, give their first name, last name and email address.")
    with pytest.raises(service.SessionError) as exc:
        outside_invitees.check({**VERA, "emailAddress": "vera at vendor"}, "find")
    assert "is not an email address" in str(exc.value)
    with pytest.raises(service.SessionError) as exc:
        outside_invitees.check(VERA, "guess")
    assert "find, add, create" in str(exc.value)
    # The phone and the company are optional.
    assert outside_invitees.check(VERA, "create") == ("Vera", "Vendor", "vera@vendor.com")


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_a_refused_request_reads_and_writes_nothing(cfg):
    crm = Outside(cfg)
    crm.selects.clear()
    with pytest.raises(service.SessionError):
        await _person(cfg, crm, {**VERA, "lastName": ""}, "create")
    assert crm.selects == [] and crm.list_calls == [] and crm.written() == "[[], [], []]"


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_a_known_address_is_reused_and_never_overwritten(cfg):
    crm = Outside(cfg)
    before = copy.deepcopy(crm.records[("Contact", "c9")])
    typed = {"firstName": "V.", "lastName": "Other", "emailAddress": " VERA@vendor.com ",
             "phoneNumber": "216-555-0199", "newCompanyName": "Some New Company"}
    look = await _person(cfg, crm, typed, "find")
    assert look["found"] is True and look["created"] is False and look["added"] is False
    assert look["contact"] == {
        "id": "c9", "name": "Vera Vendor", "email": "vera@vendor.com",
        "companyName": "Vendor Co", "companyId": "a9", "kind": "outside", "former": False,
        "chapterMember": False, "chapterEmail": None, "inviteAt": "vera@vendor.com",
        "canInvite": True, "reason": None, "message": None}
    assert crm.written() == "[[], [], []]"          # a look writes nothing

    for mode in ("add", "create"):
        got = await _person(cfg, crm, typed, mode)
        assert got["found"] is True and got["created"] is False and got["added"] is True
        assert got["contact"]["id"] == "c9" and got["contact"]["name"] == "Vera Vendor"
    assert crm.made() == []                          # no Contact, no company, no lead
    after = crm.records[("Contact", "c9")]
    assert {k: v for k, v in after.items() if k != "assignedUsersIds"} == {
        k: v for k, v in before.items() if k != "assignedUsersIds"}
    assert crm.relates == []                         # linked to nothing here


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_an_unknown_address_makes_one_contact_with_no_lead_and_no_lead_source(cfg):
    crm = Outside(cfg)
    for mode in ("find", "add"):                     # neither makes anything
        got = await _person(cfg, crm, NEWBIE, mode)
        assert got == {"found": False, "created": False, "added": False, "contact": None,
                       "message": None, "phoneDropped": False, "access": None}
    assert crm.written() == "[[], [], []]"

    got = await _person(cfg, crm, {**NEWBIE, "accountId": "a9"}, "create")
    assert got["found"] is False and got["created"] is True and got["added"] is True
    (payload,) = crm.made("Contact")
    assert crm.made() == [payload]                   # one Contact and nothing else: no lead
    stamps = {"assignedUserId": "u1", "assignedUsersIds": ["u1"]}
    if cfg.create_spec:                              # partners and funders: the domain's team
        stamps["teamsIds"] = ["tDomain"]
    assert payload == {"firstName": "Nia", "lastName": "Newcomer",
                       "emailAddress": "nia@new.example", "phoneNumber": "+12165550142",
                       "accountId": "a9", **stamps}
    assert not [k for k in payload if "lead" in k.lower() or "source" in k.lower()]
    assert "cContactType" not in payload
    new_id = got["contact"]["id"]
    assert got["contact"]["name"] == "Nia Newcomer" and got["contact"]["kind"] == "outside"
    assert got["contact"]["inviteAt"] == "nia@new.example" and got["contact"]["canInvite"]

    # A second call with the same address makes nothing, whatever is typed.
    again = await _person(cfg, crm, {**NEWBIE, "firstName": "N."}, "create")
    assert again["found"] is True and again["created"] is False and again["added"] is True
    assert again["contact"]["id"] == new_id and len(crm.made()) == 1


async def test_a_company_confirmed_by_name_is_found_or_made_and_a_bad_phone_is_dropped():
    crm = Outside(PARTNER)
    got = await _person(PARTNER, crm, {
        **NEWBIE, "phoneNumber": "12", "newCompanyName": "vendor co"}, "create")
    assert got["created"] is True and got["phoneDropped"] is True
    (payload,) = crm.made("Contact")
    assert payload["accountId"] == "a9" and "phoneNumber" not in payload   # the known company
    assert crm.made("Account") == []
    got = await _person(PARTNER, crm, {
        "firstName": "Omar", "lastName": "Other", "emailAddress": "omar@else.example",
        "newCompanyName": "Brand New LLC"}, "create")
    assert crm.made("Account") == [{"name": "Brand New LLC"}]
    assert crm.made("Contact")[1]["accountId"] == got["contact"]["companyId"]


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_someone_already_on_the_record_is_not_an_outside_invitee(cfg):
    crm = Outside(cfg)
    got = await _person(cfg, crm, {"firstName": "Pat", "lastName": "Koran",
                                   "emailAddress": "pat@x.com"}, "add")
    assert got["found"] is True and got["added"] is False
    assert got["contact"]["kind"] == "contact"
    assert got["message"] == ("Pat Koran is already a contact of this record. "
                              "Tick them in the list of people to invite.")
    # The record's co-mentor or co-manager, by the personal address on the Contact.
    got = await _person(cfg, crm, {"firstName": "Corey", "lastName": "Second",
                                   "emailAddress": "corey.home@gmail.com"}, "add")
    assert got["added"] is False and got["contact"]["kind"] == "member"
    assert crm.written() == "[[], [], []]"


@pytest.mark.parametrize("cfg", [PARTNER, SPONSOR], ids=["partner", "funder"])
async def test_the_managers_are_merged_onto_the_contact_and_nobody_is_removed(cfg):
    crm = Outside(cfg)
    got = await _person(cfg, crm, VERA, "add")
    # The record's manager (u1) and co-manager (u2) can now read the Contact;
    # the member who had it (u9) and its team are untouched.
    assert crm.records[("Contact", "c9")]["assignedUsersIds"] == ["u9", "u1", "u2"]
    assert crm.records[("Contact", "c9")]["teamsIds"] == ["t-else"]
    assert crm.updates == [("Contact", "c9", {"assignedUsersIds": ["u9", "u1", "u2"]})]
    assert got["access"]["granted"] == [
        {"contactId": "c9", "name": "Vera Vendor", "users": ["Dana Mentor", "Corey Second"]}]
    assert got["access"]["fields"] == {"Assigned users of Vera Vendor": {
        "from": ["u9"], "to": ["u9", "u1", "u2"]}}
    assert got["access"]["errors"] == []
    # Again: nothing more to write.
    crm.updates.clear()
    await _person(cfg, crm, VERA, "add")
    assert crm.updates == []
    # A new Contact carries its creator from the create, then the other manager.
    made = await _person(cfg, crm, NEWBIE, "create", user="u2")
    new_id = made["contact"]["id"]
    assert crm.records[("Contact", new_id)]["assignedUsersIds"] == ["u2", "u1"]
    assert crm.records[("Contact", new_id)]["teamsIds"] == ["tDomain"]


async def test_a_mentor_needs_no_merge_and_partner_and_funder_give_identical_results():
    crm = Outside(MENTOR)
    got = await _person(MENTOR, crm, VERA, "add")
    assert got["added"] is True and got["access"] is None and crm.updates == []
    assert await manager_access.grant_outside_invitees(MENTOR, "R1", ["c9"], client=crm) is None

    def story(cfg):
        async def run():
            crm = Outside(cfg)
            out = [await _person(cfg, crm, VERA, "find"), await _person(cfg, crm, VERA, "add"),
                   await _person(cfg, crm, NEWBIE, "create"),
                   await _person(cfg, crm, {**VERA, "emailAddress": MORGAN}, "find")]
            return out, crm.created, crm.updates, crm.relates
        return run()

    partner, funder = await story(PARTNER), await story(SPONSOR)
    assert partner == funder


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_the_contact_is_linked_to_the_session_only_and_the_invitee_gains_no_access(
        cfg, on, google, system):
    """Ruling SI3: an invitation gives no access, to a chapter member either.
    Morgan (sign-in u3) is invited as an outsider; Nia is a new Contact."""
    system.crm = crm = Outside(cfg)
    nia = (await _person(cfg, crm, NEWBIE, "create"))["contact"]["id"]
    morgan = await _person(cfg, crm, {
        "firstName": "Morgan", "lastName": "Member", "emailAddress": "morgan.home@gmail.com"},
        "add")
    assert morgan["added"] is True and morgan["contact"]["id"] == "cM"
    crm.updates.clear()
    crm.relates.clear()
    session = await _create(cfg, crm, attendees=("c1", nia, "cM"))
    sid = session["id"]
    # Linked to the session by the attendee relationship, and to nothing else.
    assert crm.relates == [("CSession", sid, "sessionAttendees", c) for c in ("c1", nia, "cM")]
    assert not [r for r in crm.relates if r[2] == cfg.parent_contacts_link]
    assert crm.attendees[sid] == ["c1", nia, "cM"]
    # Nothing is written on the record, and the session's people are the
    # member who made it (and, for an engagement, its mentors): never the invitee.
    assert not [u for u in crm.updates if u[0] == cfg.parent_entity]
    (made,) = [p for e, p in crm.created if e == "CSession"]
    assert "u3" not in (made.get("assignedUsersIds") or []) and made["assignedUserId"] == "u1"
    assert not [e for e, _ in crm.created if e in ("User", "Team", "CMentorProfile")]
    # Morgan's sign-in appears in nothing that was written, anywhere.
    assert '"u3"' not in crm.written()
    # A later save changes none of that.
    await _update(cfg, crm, sid, {"sessionNotes": "<p>n</p>"}, ["c1", nia, "cM"])
    assert '"u3"' not in crm.written()
    assert not [u for u in crm.updates if u[0] == cfg.parent_entity]


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_an_outside_chapter_member_is_invited_at_the_chapter_address(cfg, on, google):
    crm = Outside(cfg)
    session = await _create(cfg, crm, attendees=("c1", "cM", "cN", "c9"))
    cal = session["calendar"]
    assert _invited(google, DANA, "ev1") == ["pat@x.com", MORGAN, "vera@vendor.com"]
    assert "morgan.home@gmail.com" not in json.dumps(google.calls)
    assert "noel.home@gmail.com" not in json.dumps(google.calls)
    assert {p["id"]: (p["email"], p["member"]) for p in cal["invited"]} == {
        "c1": ("pat@x.com", False), "cM": (MORGAN, True), "c9": ("vera@vendor.com", False)}
    # The member with no chapter email address is reported, not invited.
    assert cal["notInvited"] == [{
        "id": "cN", "name": "Noel Nomail", "code": "memberNoEmail",
        "reason": "a chapter member with no chapter email address"}]
    # The preview and the saved state say the same.
    preview = await gcal.invitation_preview(
        SETTINGS, cfg, crm, "u1", parent_id="R1", changes=NEW,
        attendees=["c1", "cM", "cN"], actor_name="Dana Mentor")
    assert [p["email"] for p in preview["invited"]] == ["pat@x.com", MORGAN]
    assert [p["code"] for p in preview["notInvited"]] == ["memberNoEmail"]
    state = await gcal.invitation_state(SETTINGS, cfg, crm, "u1", session["id"])
    assert [p["email"] for p in state["invitees"]] == ["pat@x.com", MORGAN, "vera@vendor.com"]


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_a_chapter_member_is_found_and_one_with_no_chapter_address_is_refused(
        cfg, monkeypatch):
    crm = Outside(cfg)
    look = await _person(cfg, crm, {"firstName": "Morgan", "lastName": "Member",
                                    "emailAddress": "morgan.home@gmail.com"}, "find")
    person = look["contact"]
    assert (person["id"], person["chapterMember"], person["chapterEmail"]) == ("cM", True, MORGAN)
    assert person["inviteAt"] == MORGAN and person["canInvite"] is True
    assert look["message"] == ("Morgan Member is a chapter member, not on this record. "
                               f"The invitation goes to {MORGAN}.")

    look = await _person(cfg, crm, {"firstName": "Noel", "lastName": "Nomail",
                                    "emailAddress": "noel.home@gmail.com"}, "find")
    assert look["contact"]["chapterMember"] is True and look["contact"]["canInvite"] is False
    assert look["contact"]["inviteAt"] is None
    assert look["contact"]["reason"] == "a chapter member with no chapter email address"
    for mode in ("add", "create"):
        with pytest.raises(outside_invitees.NotInvitable) as exc:
            await _person(cfg, crm, {"firstName": "Noel", "lastName": "Nomail",
                                     "emailAddress": "noel.home@gmail.com"}, mode)
        assert str(exc.value) == (
            "Noel Nomail is a chapter member with no chapter email address, so they cannot "
            "be invited. A chapter member is never invited at a personal address.")
    assert crm.written() == "[[], [], []]"

    # The chapter email address is on the mentor profile, not on the Contact:
    # typing it finds the member's own Contact and makes no second one.
    monkeypatch.setenv("COMMS_INTERNAL_DOMAINS", "chapter.org")
    get_settings.cache_clear()
    got = await _person(cfg, crm, {"firstName": "Morgan", "lastName": "Member",
                                   "emailAddress": "Morgan@chapter.org"}, "create")
    assert got["found"] is True and got["created"] is False and got["contact"]["id"] == "cM"
    assert got["contact"]["inviteAt"] == MORGAN and crm.made() == []


V0493_ADDRESSES = ["pat@x.com", "morgan.home@gmail.com", "noel.home@gmail.com"]


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_with_the_switch_off_the_addresses_and_the_reads_are_those_of_v0_493_0(
        cfg, google):
    """Held behind the switch pending Doug's ruling (12-16-26): with
    ``SESSION_INVITATIONS`` off a chapter member who is not on the record is
    invited exactly as at v0.493.0, at the address on the Contact, and no
    mentor profile is read for the chapter-address rule. The session's answer
    is the one of v0.493.0: no row carries ``memberContact``."""
    assert service.chapter_address_for_every_member() is False
    crm = Outside(cfg)
    session = await _create(cfg, crm, attendees=("c1", "cM", "cN"))
    assert "invitationsEnabled" not in session
    assert _invited(google, DANA, "ev1") == V0493_ADDRESSES
    assert _profile_reads(crm) == 0
    assert all(set(d) == {"id", "name", "email", "phone", "companyName", "companyId"}
               for d in session["attendeeDetails"])
    # A later save that changes the time invites the same people at the same addresses.
    google.calls.clear()
    await _update(cfg, crm, session["id"], {"dateStart": MOVED, "dateEnd": MOVED_END},
                  ["c1", "cM", "cN"])
    assert [a["email"] for a in google.ops("patch")[-1][3]["attendees"]] == V0493_ADDRESSES
    assert _profile_reads(crm) == 0
    # The member map itself is the one of v0.493.0, attendees given or not.
    with_rows = await service.cbm_member_email_map(
        crm, cfg, "R1", acting_user_id="u1", attendees=session["attendeeDetails"])
    assert with_rows == await service.cbm_member_email_map(crm, cfg, "R1", acting_user_id="u1")
    assert set(with_rows) == {"cD", "cC"} and _profile_reads(crm) == 0


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_the_chapter_address_rule_is_one_condition(cfg, google, monkeypatch):
    """``service.chapter_address_for_every_member`` is the only thing to
    move. It follows the switch; made to answer True with the switch still
    off, the rule applies on a system where nothing else of the feature is
    present; made to answer False with the switch on, the addresses are the
    old ones."""
    assert not service.invitations_switch_on()
    monkeypatch.setattr(service, "chapter_address_for_every_member", lambda: True)
    crm = Outside(cfg)
    session = await _create(cfg, crm, attendees=("c1", "cM", "cN"))
    assert "invitationsEnabled" not in session            # the switch is still off
    assert _invited(google, DANA, "ev1") == ["pat@x.com", MORGAN]
    assert _profile_reads(crm) == 1

    monkeypatch.setenv("SESSION_INVITATIONS", "true")
    get_settings.cache_clear()
    monkeypatch.setattr(service, "chapter_address_for_every_member", lambda: False)
    google.calendars.clear()
    crm = Outside(cfg)
    session = await _create(cfg, crm, attendees=("c1", "cM", "cN"))
    assert session["invitationsEnabled"] is True
    (event,) = google.calendars[DANA].values()
    assert [a["email"] for a in event["attendees"]] == V0493_ADDRESSES
    assert _profile_reads(crm) == 0


async def test_the_condition_follows_the_switch(monkeypatch):
    assert service.chapter_address_for_every_member() is False
    monkeypatch.setenv("SESSION_INVITATIONS", "true")
    get_settings.cache_clear()
    assert service.chapter_address_for_every_member() is True


async def test_the_member_profiles_are_read_only_when_an_attendee_needs_them(on, google):
    crm = Outside(PARTNER)
    await _create(PARTNER, crm, attendees=("c1", "c9"))
    assert _profile_reads(crm) == 0
    await _create(PARTNER, crm, attendees=("c1", "cM"))
    assert _profile_reads(crm) == 1


def test_the_two_lists_agree_for_an_outside_chapter_member():
    session = {"attendeeDetails": [
        {"id": "c1", "name": "Pat", "email": "pat@x.com"},
        {"id": "cM", "name": "Morgan", "email": "morgan.home@gmail.com", "memberContact": True},
        {"id": "cN", "name": "Noel", "email": "noel.home@gmail.com", "memberContact": True},
    ]}
    members = {"cM": MORGAN, "cN": ""}
    invited, left = gcal._classify(session, DANA, members, set())
    assert [p["email"] for p in invited] == gcal._attendee_emails(session, DANA, members, set())
    assert [p["email"] for p in invited] == ["pat@x.com", MORGAN]
    assert [p["code"] for p in left] == ["memberNoEmail"]


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_a_save_listing_the_outside_invitee_keeps_them_and_one_omitting_them_unlinks_them(
        cfg, on, google):
    crm = Outside(cfg)
    sid = (await _create(cfg, crm, attendees=("c1", "c9")))["id"]
    assert _invited(google, DANA, "ev1") == ["pat@x.com", "vera@vendor.com"]
    crm.relates.clear()
    google.calls.clear()
    kept = await _update(cfg, crm, sid, {"sessionNotes": "<p>n</p>"}, ["c1", "c9"])
    assert kept["attendees"] == ["c1", "c9"] and crm.unrelates == [] and crm.relates == []
    assert google.calls == []                        # nothing the invitees see changed
    moved = await _update(cfg, crm, sid, {"dateStart": MOVED, "dateEnd": MOVED_END},
                          ["c1", "c9"])
    assert moved["attendees"] == ["c1", "c9"]
    assert [a["email"] for a in google.ops("patch")[-1][3]["attendees"]] == [
        "pat@x.com", "vera@vendor.com"]

    dropped = await _update(cfg, crm, sid, {}, ["c1"])
    assert dropped["attendees"] == ["c1"]
    assert crm.unrelates == [("CSession", sid, "sessionAttendees", "c9")]
    assert [a["email"] for a in google.ops("patch")[-1][3]["attendees"]] == ["pat@x.com"]
    # Unlinked from this session only: the Contact itself is untouched.
    assert crm.records[("Contact", "c9")]["emailAddress"] == "vera@vendor.com"


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_a_follow_up_session_does_not_carry_an_outside_invitee(cfg, on, google):
    crm = Outside(cfg)
    sid = crm.seed(attendees=("c1", "c9", "cM"))
    session = await _update(cfg, crm, sid, {
        "status": "Completed", "nextSessionDateTime": _stamp(21, 15)}, ["c1", "c9", "cM"])
    follow = session["followUp"]
    assert follow["created"] is True
    people = crm.attendees[follow["id"]]
    assert "c9" not in people and "cM" not in people
    assert set(people) == {"c1", "c2", "cD", "cC"}   # the record's contacts and members
    assert "vera@vendor.com" not in [p["email"] for p in follow["calendar"]["invited"]]


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_the_attendees_are_marked_for_the_form(cfg, on, google):
    crm = Outside(cfg)
    sid = crm.seed(attendees=("c1", "cC", "c9", "cM", "cN"))
    session = await service.mark_attendees(
        cfg, crm, await service.get_session(crm, sid), user_id="u1")
    rows = {d["id"]: d for d in session["attendeeDetails"]}
    assert {i: (d["kind"], d["chapterMember"]) for i, d in rows.items()} == {
        "c1": ("contact", False), "cC": ("member", True), "c9": ("outside", False),
        "cM": ("outside", True), "cN": ("outside", True)}
    assert rows["cM"]["chapterEmail"] == MORGAN and rows["cN"]["chapterEmail"] == ""
    assert rows["cC"]["chapterEmail"] == COREY and "chapterEmail" not in rows["c9"]
    assert not any(d["former"] for d in rows.values())
    assert session["outsideInvitees"] == ["c9", "cM", "cN"]


async def test_with_the_switch_off_the_attendees_are_not_marked_and_nothing_is_revealed(
        google, system):
    system.crm = crm = Outside(PARTNER)
    sid = crm.seed(attendees=("c1", "c9"))
    crm.list_calls.clear()
    session = await service.mark_attendees(
        PARTNER, crm, await service.get_session(crm, sid), user_id="u1")
    assert all(set(d) == {"id", "name", "email", "phone", "companyName", "companyId"}
               for d in session["attendeeDetails"])
    assert "outsideInvitees" not in session
    assert await service.reveal_attendees(PARTNER, As(crm, "u2"), sid) is None
    assert crm.updates == [] and crm.list_calls == []


@pytest.mark.parametrize("cfg", [PARTNER, SPONSOR], ids=["partner", "funder"])
async def test_a_co_managers_save_never_drops_an_attendee_they_could_not_read(
        cfg, on, google, system):
    """Vera carries the manager (u1) only. The co-manager's (u2) read of the
    session would miss her, and a save from that read would take her off the
    invitation. The managers are merged onto her Contact first."""
    system.crm = crm = Outside(cfg)
    crm.records[("Contact", "c9")]["assignedUsersIds"] = ["u9", "u1"]
    for cid in ("c1", "c2", "cD", "cC"):
        crm.records[("Contact", cid)]["assignedUsersIds"] = ["u1", "u2"]
    sid = (await _create(cfg, crm, attendees=("c1", "c9")))["id"]
    corey = As(crm, "u2")
    assert [c["id"] for c in (await corey.list_related("CSession", sid, "sessionAttendees"))["list"]
            ] == ["c1"]
    crm.updates.clear()
    google.calls.clear()
    moved = await _update(cfg, corey, sid, {"dateStart": MOVED, "dateEnd": MOVED_END},
                          user="u2", name="Corey Second")
    assert crm.records[("Contact", "c9")]["assignedUsersIds"] == ["u9", "u1", "u2"]
    assert moved["attendees"] == ["c1", "c9"]
    assert [a["email"] for a in google.ops("patch")[-1][3]["attendees"]] == [
        "pat@x.com", "vera@vendor.com"]
    # Nothing is hidden now: the next read writes nothing.
    crm.updates.clear()
    assert await service.reveal_attendees(cfg, corey, sid) is None
    assert not [u for u in crm.updates if u[0] == "Contact"]


async def test_a_member_who_cannot_read_the_session_reveals_nothing(on, google, system):
    system.crm = crm = Outside(PARTNER)
    sid = crm.seed(attendees=("c1", "c9"))

    class Stranger(As):
        async def get(self, entity, record_id, select=None):
            if entity == "CSession":
                raise EspoError("403 forbidden")
            return await self._crm.get(entity, record_id, select)

    assert await service.reveal_attendees(PARTNER, Stranger(crm, "u7"), sid) is None
    assert crm.updates == []


async def test_a_mentor_reveals_nothing_and_a_failed_merge_never_fails_the_caller(
        on, google, system):
    system.crm = crm = Outside(MENTOR)
    sid = crm.seed(attendees=("c1", "c9"))
    assert await service.reveal_attendees(MENTOR, As(crm, "u2"), sid) is None
    assert crm.updates == []

    crm = Outside(PARTNER)

    async def refuse(entity, record_id, payload):
        raise EspoError("403 forbidden")

    crm.update = refuse
    result = await manager_access.grant_outside_invitees(PARTNER, "R1", ["c9"], client=crm)
    assert result["granted"] == [] and "Contact c9" in result["errors"][0]


# --- outside invitees: the endpoint ---------------------------------------------


@pytest.fixture
def outside_app(app, system):
    """The application over :class:`Outside`, the organization-wide key
    reading the same CRM."""
    def crm_for(cfg):
        crm = app.crms.setdefault(cfg.parent_entity, Outside(cfg))
        system.crm = crm
        return crm

    app.crm_for = crm_for
    return app


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
def test_the_outside_invitee_endpoint_answers_not_found_while_the_switch_is_off(
        cfg, outside_app):
    api = _api(outside_app, cfg)
    for mode in ("find", "add", "create"):
        got = outside_app.http.post(f"{api}/records/R1/outside-invitees",
                                    json={**NEWBIE, "mode": mode})
        assert got.status_code == 404 and got.json() == {"detail": "Not found"}
    assert outside_app.crm.written() == "[[], [], []]" and outside_app.recorded == []
    # The session's read carries no mark, as before.
    sid = outside_app.crm.seed(attendees=("c1", "c9"))
    read = outside_app.http.get(f"{api}/sessions/{sid}").json()
    assert "outsideInvitees" not in read and "kind" not in read["attendeeDetails"][0]


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
def test_the_outside_invitee_endpoint(cfg, outside_app, on, google):
    app = outside_app
    api = _api(app, cfg)
    url = f"{api}/records/R1/outside-invitees"
    # A missing value is refused in words; nothing is written or recorded.
    bad = app.http.post(url, json={"firstName": "Nia", "emailAddress": "nia@new.example"})
    assert bad.status_code == 400
    assert bad.json()["detail"] == "To invite someone else, give their last name."
    # The default is a look: an unknown address is not found and nothing is made.
    look = app.http.post(url, json=NEWBIE)
    assert look.status_code == 200 and look.json()["found"] is False
    assert app.crm.written() == "[[], [], []]" and app.recorded == []

    made = app.http.post(url, json={**NEWBIE, "mode": "create"}).json()
    assert made["created"] is True and made["added"] is True
    new_id = made["contact"]["id"]
    (rec,) = app.recorded
    assert rec["action"] == "Outside Invitee Added" and rec["category"] == "Session"
    assert (rec["parent_type"], rec["parent_id"]) == (cfg.parent_entity, "R1")
    assert rec["actor_id"] == "u1" and rec["actor_name"] == "Dana Mentor"
    assert rec["summary"] == ("Outside invitee added for a session: Nia Newcomer "
                              "(a new contact). Not a contact of this record.")
    assert rec["details"]["contactId"] == new_id and rec["details"]["created"] is True
    assert rec["details"]["invitedAt"] == "nia@new.example"
    if cfg.create_spec:      # the other manager was merged on: old and new values
        assert rec["details"]["fields"] == {"Assigned users of Nia Newcomer": {
            "from": ["u1"], "to": ["u1", "u2"]}}
    else:
        assert rec["details"]["fields"] == {}

    # A known Contact: found, added, recorded as known; a look records nothing.
    app.recorded.clear()
    assert app.http.post(url, json=VERA).json()["contact"]["id"] == "c9"
    assert app.recorded == []
    added = app.http.post(url, json={**VERA, "mode": "add"}).json()
    assert added["added"] is True and added["created"] is False
    assert "a contact already known" in app.recorded[0]["summary"]
    # A chapter member with no chapter email address: refused in words.
    refused = app.http.post(url, json={"firstName": "Noel", "lastName": "Nomail",
                                       "emailAddress": "noel.home@gmail.com", "mode": "add"})
    assert refused.status_code == 409 and "cannot be invited" in refused.json()["detail"]
    assert len(app.recorded) == 1

    # The session is saved with the outside invitees; its read marks them.
    session = app.http.post(f"{api}/records/R1/sessions", json={
        "changes": NEW, "attendees": ["c1", new_id, "c9"]}).json()
    assert session["outsideInvitees"] == [new_id, "c9"]
    read = app.http.get(f"{api}/sessions/{session['id']}").json()
    assert {d["id"]: d["kind"] for d in read["attendeeDetails"]} == {
        "c1": "contact", new_id: "outside", "c9": "outside"}
    assert _invited(google, DANA, "ev1") == ["pat@x.com", "nia@new.example", "vera@vendor.com"]
    saved = app.http.put(f"{api}/sessions/{session['id']}", json={
        "changes": {}, "attendees": ["c1", "c9"]}).json()
    assert saved["outsideInvitees"] == ["c9"]


def test_the_outside_invitee_endpoint_is_identical_for_partners_and_funders(
        outside_app, on, google):
    def story(cfg):
        api = _api(outside_app, cfg)
        url = f"{api}/records/R1/outside-invitees"
        outside_app.recorded.clear()
        out = [outside_app.http.post(url, json=body).json() for body in (
            NEWBIE, {**NEWBIE, "mode": "create"}, {**VERA, "mode": "add"},
            {**VERA, "emailAddress": "morgan.home@gmail.com"}, {"mode": "add"})]
        recorded = [{k: v for k, v in r.items() if k not in ("app", "parent_type")}
                    for r in outside_app.recorded]
        return out, recorded

    assert story(PARTNER) == story(SPONSOR)


# --- the pop-ups (#140, task 5): the page script ------------------------------
# The page's own functions, taken out of sessions/frontend/app.js and run under
# node, as the grid tests do; the rest is read from the source.

import re  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
APP_JS = (ROOT / "sessions" / "frontend" / "app.js").read_text()
PAGE = (ROOT / "sessions" / "frontend" / "index.html").read_text()
BLOCK = APP_JS[APP_JS.index("// === Session invitations: the pop-ups (#140, task 5"):
               APP_JS.index("  // --- attendees ---\n  // The record's CBM contacts")]
PURE = ["pad2", "parseNaive", "invAskFor", "invSaveFields", "invWhen", "invDay", "invWhenRange",
        "invPopupModel", "invSectionState", "invOutcomeWords", "_invSentence", "invMissing",
        "invPersonLines", "invAnswerClass", "invButtonWords", "invTranscriptModel"]


def _js_function(src: str, name: str) -> str:
    start = src.index("function " + name + "(")
    depth = 0
    for j in range(src.index("{", start), len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[start:j + 1]
    raise AssertionError("unbalanced " + name)


def _code(js: str) -> str:
    """The script without its comments."""
    js = re.sub(r"/\*.*?\*/", "", js, flags=re.S)
    return "\n".join(line.split("//")[0] if "://" not in line else line for line in js.splitlines())


@pytest.fixture(scope="module")
def page_js(tmp_path_factory):
    """``run(expr)``: the page's pure functions evaluated under node (in New
    York's time), one JavaScript expression per call, its value as JSON."""
    node = shutil.which("node")
    if not node:
        pytest.skip("no node runtime")
    folder = tmp_path_factory.mktemp("invjs")
    choices = re.search(r"var INV_CHOICES = \[[^\]]*\];", APP_JS).group(0)
    (folder / "fns.js").write_text(choices + "\n" + "\n".join(_js_function(APP_JS, n) for n in PURE))
    (folder / "harness.js").write_text(
        'const fs = require("fs"), vm = require("vm"); const s = {}; vm.createContext(s);\n'
        'vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), s);\n'
        'const exprs = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));\n'
        "console.log(JSON.stringify(exprs.map((e) => vm.runInContext(e, s))));\n")

    def run(*exprs: str):
        (folder / "exprs.json").write_text(json.dumps(list(exprs)))
        out = subprocess.run([node, str(folder / "harness.js"), str(folder / "fns.js"), str(folder / "exprs.json")],
                             capture_output=True, text=True, timeout=60,
                             env={"TZ": "America/New_York", "PATH": "/usr/bin:/bin"})
        assert out.returncode == 0, out.stderr
        values = json.loads(out.stdout)
        return values[0] if len(exprs) == 1 else values
    return run


PREVIEW = {
    "enabled": True, "kind": "invitation", "status": None, "hasEvent": False,
    "organizer": {"userId": "u1", "name": "Dana Mentor", "mailbox": "dana@chapter.org", "isYou": True},
    "problem": None,
    "invited": [{"id": "c1", "name": "Pat Owner", "email": "pat@x.com", "member": False},
                {"id": "c9", "name": "Vera Lane", "email": "vera@chapter.org", "member": True}],
    "notInvited": [{"id": "c4", "name": "Kim Park", "reason": "no email address", "code": "noEmail"}],
    "title": "Kickoff", "dateStart": "2026-12-23 19:30:00", "dateEnd": "2026-12-23 20:30:00",
    "meetingLink": None, "meetWillBeMade": True, "message": "Hello.\n\nJoin us.",
    "changes": [], "changeItems": [],
}


def test_the_pop_up_opens_on_a_new_session_and_on_a_change_and_never_on_notes(page_js):
    p = json.dumps(PREVIEW)
    upd = json.dumps({**PREVIEW, "kind": "update", "hasEvent": True, "status": "Sent",
                      "changes": ["Time: Wed, Dec 23, 3:00 PM, was Tue, Dec 22, 2:30 PM"]})
    notes = json.dumps({**PREVIEW, "kind": "none", "hasEvent": True, "status": "Sent"})
    behind = json.dumps({**PREVIEW, "kind": "update", "hasEvent": True, "status": "Not notified", "changes": []})
    uninvited = json.dumps({**PREVIEW, "status": "Not invited"})
    assert page_js(
        f"invAskFor({p}, true)", f"invAskFor({p}, false)", f"invAskFor({upd}, false)",
        f"invAskFor({notes}, false)", f"invAskFor({behind}, false)", f"invAskFor({uninvited}, false)",
        f"invAskFor({uninvited}, true)", "invAskFor({enabled: false}, true)", "invAskFor(null, true)",
    ) == ["invitation", "invitation", "update", None, None, None, "invitation", None, None]
    # The page asks the server first, and only where invitations are on.
    save = _js_function(APP_JS, "saveSession")
    hook = save.index("if (calendarDecision === undefined && inv.on && config && config.gcalEnabled) {")
    assert hook < save.index('show($("gcalModal"));')
    assert "invBeforeSave(isNew);\n      return;" in save
    before = _js_function(APP_JS, "invBeforeSave")
    assert 'invPreviewRequest(isNew ? null : currentSession.id, true)' in before
    assert 'if (!ask) { saveSession("asked"); return; }' in before


def test_each_button_sends_the_matching_choice(page_js):
    p = json.dumps(PREVIEW)
    upd = json.dumps({**PREVIEW, "kind": "update", "changes": ["Added: Vera Lane"]})
    first, second, section = page_js(
        f"invPopupModel({p}, 'invitation', {{}}).buttons", f"invPopupModel({upd}, 'update', {{}}).buttons",
        f"invPopupModel({upd}, 'update', {{section: true}}).buttons")
    assert [(b["label"], b["choice"], bool(b.get("main"))) for b in first] == [
        ("Send invitation", "send", True), ("Save without inviting", "withoutInviting", False)]
    assert [(b["label"], b["choice"], bool(b.get("main"))) for b in second] == [
        ("Send update", "send", True), ("Save without notifying", "withoutNotifying", False)]
    # From the saved session's Invitation section there is nothing to save.
    assert [b["label"] for b in section] == ["Send update"]
    # What the save carries for each choice; nothing at all while switched off.
    assert page_js(
        "invSaveFields(true, 'send', 'Hello.', 'Hello.')",
        "invSaveFields(true, 'withoutInviting', 'Hello.', 'Hello.')",
        "invSaveFields(true, 'withoutNotifying', 'Changed.', 'Hello.')",
        "invSaveFields(true, 'asked', 'Hello.', 'Hello.')",
        "invSaveFields(true, 'asked', 'Changed.', 'Hello.')",
        "invSaveFields(false, 'send', 'Changed.', 'Hello.')",
    ) == [{"invitation": "send", "invitationMessage": "Hello."}, {"invitation": "withoutInviting"},
          {"invitation": "withoutNotifying", "invitationMessage": "Changed."}, {},
          {"invitationMessage": "Changed."}, {}]
    for verb in ("PUT", "POST"):
        assert APP_JS.count("}, invSaveFields(inv.on, calendarDecision, $(\"invMessage\").value, inv.baseline, inv.transcribe)))") == 2, verb
    # The pressed button hands its choice and the pop-up's message to the save.
    popup = _js_function(APP_JS, "invOpenPopup")
    assert "await opts.choose(b.choice, drawn.message.value, transcribe)" in popup
    assert '$("invMessage").value = message;\n        return await saveSession(choice);' in BLOCK


def test_cancel_saves_nothing_and_brings_the_editor_back():
    code = _code(BLOCK)
    in_editor = _js_function(BLOCK, "invHostInEditor")
    # Cancel only closes: it calls neither the save nor a send.
    assert "function cancel() { host.close(); }" in in_editor
    assert 'c.addEventListener("click", cancel);' in in_editor
    assert "panel.remove(); view.hidden = false;" in in_editor
    own = _js_function(BLOCK, "invHostOwn")
    assert 'c.addEventListener("click", function () { host.close(); });' in own
    # Escape and the editor's own Cancel go through the same way back.
    assert "if (inv.cancelInEditor) { inv.cancelInEditor(); return; }" in _js_function(APP_JS, "leaveEditor")
    for name in ("invHostInEditor", "invHostOwn", "invHost"):
        assert "saveSession" not in _js_function(code, name) and "/invitation/send" not in _js_function(code, name)


def test_its_lists_are_one_person_per_line_with_the_address(page_js):
    model = page_js(f"invPopupModel({json.dumps(PREVIEW)}, 'invitation', {{outside: ['c9']}})")
    assert model["invited"] == [
        {"name": "Pat Owner", "email": "pat@x.com", "mark": ""},
        {"name": "Vera Lane", "email": "vera@chapter.org", "mark": "chapter member, not on this record"}]
    assert model["notInvited"] == [{"name": "Kim Park", "reason": "no email address"}]
    assert model["from"] == "The invitation comes from your calendar (dana@chapter.org)."
    assert model["facts"] == [["Title", "Kickoff"], ["Date and time", "Wed, Dec 23, 2:30 PM to 3:30 PM"],
                              ["Meeting link", "A Google Meet link will be made."]]
    body = _js_function(BLOCK, "invPopupBody")
    # One <li> per person, the address beside the name.
    assert 'var ul = document.createElement("ul"); ul.className = "sx__inv-lines"' in body
    assert "rows.forEach(function (r) {\n        var li = document.createElement(\"li\");" in body
    assert 'a.className = "sx__inv-addr"; a.textContent = r.email;' in body
    others = _js_function(BLOCK, "invRenderOthers")
    assert 'addr.textContent = o.inviteAt || o.email || "no email address";' in others


def test_an_update_promises_only_what_the_live_tests_saw(page_js):
    """Task 3's live tests, 12-17-26: a change of time resets every reply; a
    removed guest is sent a cancellation; changes go out from the organizer's
    calendar. Nothing is promised about a mailbox outside Google."""
    upd = {**PREVIEW, "kind": "update", "hasEvent": True, "status": "Sent",
           "organizer": {"userId": "u2", "name": "Mia Membertest", "mailbox": "mia@chapter.org", "isYou": False},
           "changes": ["Time: Wed, Dec 23, 3:00 PM, was Tue, Dec 22, 2:30 PM", "Removed: Kim Park"],
           "changeItems": [{"what": "time"}, {"what": "removed", "id": "c4"}]}
    model = page_js(f"invPopupModel({json.dumps(upd)}, 'update', {{}})")
    assert model["title"] == "Send update"
    assert model["changes"] == upd["changes"]
    assert model["from"] == ("The update comes from Mia Membertest's calendar (mia@chapter.org). "
                             "The event is on that calendar, so every change goes out from it.")
    assert model["notes"] == ["A change of time sets every invitee's answer back to No answer yet.",
                              "Google sends each person removed a cancellation."]
    assert model["cost"] == ("Save without notifying sends no email. The invitees are not told of this "
                             "change until you send an update.")
    assert model["layout"] == "Google lays out the rest of the invitation around this message."
    words = " ".join(re.findall(r'"([^"]*)"', _code(BLOCK))).lower()
    for unseen in ("outlook", "icloud", "another calendar", "other calendar", "re-save", "edit and re-save"):
        assert unseen not in words, unseen


def test_no_button_is_ever_disabled_and_a_press_that_cannot_act_says_why(page_js):
    code = _code(BLOCK)
    # No button is ever greyed out (cal.disabled is the calendar answer's word).
    assert not re.search(r"\.disabled\s*=|setAttribute\(\"disabled\"|\bdisabled\s*:", code)
    assert code.count("disabled") == code.count("cal.disabled")
    new_markup = PAGE[PAGE.index('<div class="sx__inv-others" id="invOthers" hidden>'):]
    new_markup = new_markup[:new_markup.index("</section>")]
    assert "disabled" not in new_markup
    # A second press while the first is on its way says so.
    assert 'if (btn.getAttribute("data-inv-busy")) { host.say("Still sending…"); return; }' in code
    assert 'notice("viewNotice", "Still sending…", "warn")' in code
    # Add to this session for someone who cannot be invited says why.
    assert 'if (!c.canInvite) { h.say(c.message || "This person cannot be invited."); return; }' in code
    # The section's Send invitation on a session that cannot have one says why.
    assert '"This session starts in the past, so no invitation can be sent."' in code


def test_the_section_shows_each_of_its_four_states(page_js):
    sent, none, uninvited, failed, behind, old = page_js(
        "invSectionState({status: 'Sent', sentAt: '2026-12-16 19:05:00', sentBy: 'Dana Mentor', hasEvent: true})",
        "invSectionState({})",
        "invSectionState({status: 'Not invited'})",
        "invSectionState({status: 'Not sent', note: 'Google was busy and refused the request after several tries.'})",
        "invSectionState({status: 'Not notified', sentAt: '2026-12-16 19:05:00', hasEvent: true})",
        "invSectionState({hasEvent: true})",
    )
    assert sent == {"kind": "sent", "button": None, "line": "Invitation sent Wed, Dec 16, 2:05 PM by Dana Mentor"}
    assert none == uninvited == {"kind": "none", "button": "Send invitation", "line": "No invitation was sent."}
    assert failed == {"kind": "notSent", "button": "Send again", "line":
                      "The invitation was not sent: Google was busy and refused the request after several tries."}
    assert behind == {"kind": "notNotified", "button": "Send update", "line":
                      "Saved without notifying on Wed, Dec 16: the invitees have not been told of the last change."}
    assert old["kind"] == "sent" and old["line"] == "Invitation sent"
    # The answers, as coloured words; a calendar that cannot be read says so.
    assert page_js("['Accepted', 'Declined', 'Maybe', 'No answer yet', null].map(invAnswerClass)") == [
        "is-yes", "is-no", "is-maybe", "is-none", "is-none"]
    answers = _js_function(BLOCK, "invDrawAnswers")
    assert '"The answers could not be read. Open the session again in a minute."' in answers
    assert 'line.textContent = state.line + ", from " + (org.isYou ? "your calendar" : org.name + "\'s calendar") + ".";' in answers
    assert "emailComposeLink(p.email)" in answers          # UI-14
    # Only where invitations are present; the view adds it after the attendees.
    section = _js_function(BLOCK, "invSection")
    assert section.startswith("function invSection(s) {\n    if (!s.invitationsEnabled) return null;")
    assert "var invZone = invSection(s);" in _js_function(APP_JS, "renderSessionView")


def test_the_messages_after_a_save_use_the_sections_words(page_js):
    cases = page_js(
        "invOutcomeWords({ok: true, action: 'sent', invitation: {}}, 'Session saved.')",
        "invOutcomeWords({ok: true, action: 'updated', invitation: {}}, 'Session saved.')",
        "invOutcomeWords({ok: true, action: 'notNotified', invitation: {}}, 'Session saved.')",
        "invOutcomeWords({ok: true, action: 'notInvited', invitation: {}}, 'Session saved.')",
        "invOutcomeWords({ok: true, skipped: true, invitation: {}}, 'Session saved.')",
        "invOutcomeWords({ok: false, failed: 'invite', passing: true, invitation: {},"
        " reason: 'Google was busy and refused the request after several tries.'}, 'Session saved.')",
        "invOutcomeWords({ok: true, action: 'sent', invitation: {}}, '')",
        "invOutcomeWords({ok: true, meetLink: 'x'}, 'Session saved.')",
    )
    assert [c and c["text"] for c in cases] == [
        "Session saved. The invitation was sent.",
        "Session saved. The update was sent to the invitees.",
        "Session saved without notifying the invitees.",
        "Session saved. No invitation was sent.",
        "Session saved.",
        "Session saved, but the invitation was not sent. Google was busy and refused the request after "
        "several tries. Wait a minute, then open the session and press Send again.",
        "The invitation was sent.",
        None,
    ]
    assert cases[5]["error"] is True
    save = _js_function(APP_JS, "saveSession")
    assert 'var invWords = invOutcomeWords(cal, "Session saved.");' in save
    assert "if (invWords) {\n        msg = invWords.text;" in save


def test_invite_someone_else_checks_its_three_fields_on_the_press(page_js):
    assert page_js(
        "invMissing({})", "invMissing({firstName: 'Pat'})", "invMissing({firstName: 'Pat', lastName: 'Lee'})",
        "invMissing({firstName: 'Pat', lastName: 'Lee', emailAddress: 'pat'})",
        "invMissing({firstName: ' Pat ', lastName: 'Lee', emailAddress: 'pat@x.com'})",
    ) == ["Enter the first name, the last name and the email address.",
          "Enter the last name and the email address.", "Enter the email address.",
          '"pat" is not an email address. Check it and try again.', ""]
    pop = _js_function(BLOCK, "invOpenInviteOther")
    assert 'var missing = invMissing(values());\n          if (missing) { h.say(missing); return; }' in pop
    for label in ('invField("First name", "text", true)', 'invField("Last name", "text", true)',
                  'invField("Email address", "email", true)', 'invField("Phone", "tel", false)'):
        assert label in pop
    # The three steps: look up, then add a known person or make a new one.
    for words in ('"Add to this session"', '"Create and add to this session"', '"Look up"',
                  'send("find")', 'send("add")', 'send("create", extra)'):
        assert words in pop
    # The short form and the person found take turns; a flex box would beat
    # the hidden attribute, so the stylesheet keeps hidden hidden.
    css = (ROOT / "sessions" / "frontend" / "styles.css").read_text()
    assert ".sx__inv-found[hidden], .sx__inv-short[hidden] { display: none; }" in css
    # A company is never made silently: a name never picked asks first.
    assert "qaddCompanyIntent(typed, company.list)" in pop
    assert "is not a company we know. To create it as a new company, press" in pop


def test_a_match_shows_the_name_the_company_and_whether_a_chapter_member(page_js):
    outsider = {"id": "x1", "name": "Pat Lee", "companyName": "Lee Design Studio", "kind": "outside",
                "former": False, "chapterMember": False, "inviteAt": "pat@vendor.example", "canInvite": True}
    member = {**outsider, "name": "Dana Whitfield", "companyName": None, "chapterMember": True,
              "inviteAt": "dana@chapter.org"}
    refused = {**member, "canInvite": False, "inviteAt": None,
               "message": "Omar Haddad is a chapter member with no chapter email address, so they cannot be invited."}
    on_record = {**outsider, "kind": "contact"}
    assert page_js(*[f"invPersonLines({json.dumps(c)})" for c in (outsider, member, refused, on_record)]) == [
        ["Pat Lee, Lee Design Studio", "Not a chapter member. The invitation goes to pat@vendor.example."],
        ["Dana Whitfield", "Chapter member, not on this record. The invitation goes to dana@chapter.org."],
        ["Dana Whitfield", refused["message"]],
        ["Pat Lee, Lee Design Studio",
         "Already a contact of this record. Add to this session ticks them in the list."],
    ]


def test_switched_off_the_editor_and_its_dialog_are_todays():
    # Today's dialog, word for word.
    assert ('<h3 class="sx__confirm-title" id="gcalTitle">Create a calendar invite?</h3>' in PAGE
            and '<button type="button" class="cbm-button" id="gcalCreate">Create &amp; send invite</button>' in PAGE
            and 'id="gcalSkip">Save without invite</button>' in PAGE
            and 'id="gcalCancel">Keep editing</button>' in PAGE)
    save = _js_function(APP_JS, "saveSession")
    assert ("if (isNew && calendarDecision === undefined && config && config.gcalEnabled\n"
            "        && (editorFieldValue(\"status\") || \"Scheduled\") === \"Scheduled\"\n"
            "        && editorFieldValue(\"dateStart\")\n"
            "        && !startsInPast(editorFieldValue(\"dateStart\"))) {\n"
            "      show($(\"gcalModal\"));") in save
    # The new parts start hidden, and only an answer that says enabled shows them.
    assert '<div class="sx__inv-others" id="invOthers" hidden>' in PAGE
    assert '<div class="sx__inv-msgbox" id="invMessageBox" hidden>' in PAGE
    start = _js_function(BLOCK, "invEditorStart")
    assert "if (saved && !currentSession.invitationsEnabled) return;" in start
    assert "if (token !== inv.token || !p || !p.enabled) return;\n      inv.on = true;" in start
    assert start.index("inv.on = true;") < start.index('$("invMessageBox").hidden = false;')
    # A saved session's others invited show at once, and only where the
    # session itself says invitations are on (the repair round, 12-17-26).
    assert (start.index("if (saved && !currentSession.invitationsEnabled) return;")
            < start.index('$("invOthers").hidden = false;'))
    reset = _js_function(BLOCK, "invEditorReset")
    assert "inv.on = false;" in reset and '$("invOthers").hidden = true; $("invMessageBox").hidden = true;' in reset
    # Off, every other hook is a no-op.
    assert "if (inv.on) invRenderOthers();" in _js_function(APP_JS, "renderAttendees")
    assert 'if (inv.on && $("invMessage").value !== inv.baseline) return true;' in _js_function(
        APP_JS, "editorHasUnsavedChanges")


def test_one_code_path_for_client_partner_and_funder_management():
    code = _code(BLOCK)
    for word in ("SLUG", "mentorsessions", "partnersessions", "sponsorsessions", "config.domain", "parentEntity"):
        assert word not in code, word


# --- the repair round of task 5 (the live check at the Association, 12-17-26) ---


def test_after_a_send_the_button_names_the_outcome_in_short_words(page_js):
    """Doug's ruling 12-17-26: the pressed button says what happened, never a
    bare "Done"; every failure stays in its pop-up."""
    assert page_js(
        "invButtonWords({ok: true, action: 'sent', invitation: {}})",
        "invButtonWords({ok: true, action: 'updated', invitation: {}})",
        "invButtonWords({ok: true, action: 'notNotified', invitation: {}})",
        "invButtonWords({ok: true, action: 'notInvited', invitation: {}})",
        "invButtonWords({ok: true, skipped: true, declined: true, invitation: {}}, 'withoutInviting')",
        "invButtonWords({ok: true, action: 'cancelled', invitation: {}})",
        "invButtonWords({ok: true, skipped: true, invitation: {}}, 'asked')",
        "invButtonWords({ok: false, failed: 'create', action: 'failed', invitation: {}}, 'send')",
        "invButtonWords({ok: true, action: 'sent', invitation: {}, stateError: 'x'})",
        "invButtonWords({ok: true, meetLink: 'x'})",
        "invButtonWords(null, 'send')",
    ) == ["Invitation sent", "Update sent", "Saved, not sent", "Saved, not sent", "Saved, not sent",
          "Cancellation sent", None, None, None, None, None]
    # The words reach the button; a success shows on a button the member can
    # see, the region's own lasting button when the pressed one has gone.
    note = _js_function(APP_JS, "notice")
    assert note.startswith("function notice(elId, text, kind, words) {")
    assert 'var target = uiVisible(uiPressed) ? uiPressed : $(NOTICE_STANDIN[elId] || "");' in note
    assert 'window.CBMDialog.done(target, words || (short.length <= 22 ? short : "Done"));' in note
    assert 'detailNotice: "newSessionBtn", viewNotice: "viewEditBtn"' in APP_JS
    assert "invButtonWords(cal, calendarDecision) || undefined" in _js_function(APP_JS, "saveSession")
    assert 'invButtonWords(out && out.calendar, "send") || undefined' in _js_function(BLOCK, "invSendNow")


def test_a_cancelled_session_says_when_and_by_whom_the_cancellation_went(page_js):
    done, failed, never, notsent = page_js(
        "invSectionState({sentAt: '2026-12-17 20:10:00', sentBy: 'Mia Membertest'}, true)",
        "invSectionState({status: 'Not sent', note: 'Google was busy', hasEvent: true}, true)",
        "invSectionState({}, true)",
        "invSectionState({status: 'Not sent', note: 'x'}, true)",
    )
    assert done == {"kind": "cancelled", "button": None, "line":
                    "Cancelled Thu, Dec 17, 3:10 PM by Mia Membertest. The invitees were sent a cancellation."}
    assert failed == {"kind": "cancelNotSent", "button": None, "line":
                      "The cancellation was not sent: Google was busy. Open the session and press Save session to try again."}
    assert never is None and notsent is None
    section = _js_function(BLOCK, "invSection")
    assert 'var cancelled = statusClass(s.status) === "cancelled";' in section
    assert "var state = invSectionState(st, cancelled);\n    if (!state) return null;" in section
    # A cancelled session's attendees no longer read Invited, and an empty
    # facts box is not drawn.
    assert 'if (scls === "cancelled") return "Cancelled";' in _js_function(APP_JS, "attendeeStatusLabel")
    assert "if (grid.children.length) hcard.appendChild(grid);" in _js_function(APP_JS, "renderSessionView")


def test_a_save_before_the_editor_has_loaded_keeps_the_others_invited():
    """The others invited are drawn from the saved session at once, before the
    server's answer; a save pressed before that answer waits for it, says so
    in the pop-up's foot and never disables a button (UI-8)."""
    start = _js_function(BLOCK, "invEditorStart")
    assert start.index("invRenderOthers();") < start.index("invPreviewRequest(")
    assert '.filter(function (d) { return d.kind === "outside"; })' in start
    assert "inv.ready = ready;" in start
    save = _js_function(APP_JS, "saveSession")
    wait = save.index("if (calendarDecision === undefined && inv.ready) {")
    assert wait < save.index("if (calendarDecision === undefined && inv.on && config && config.gcalEnabled) {")
    assert "if (await invWaitForStart()) saveSession(calendarDecision, followUpDecision);" in save
    waiting = _js_function(BLOCK, "invWaitForStart")
    assert "The session is still loading. The save goes ahead as soon as it has loaded." in waiting
    assert "Still loading. The save goes ahead as soon as the session has loaded." in waiting
    assert ".disabled" not in _code(waiting)
    # The others invited are what the save lists, so they stay on the session.
    assert '#outsideAttendees .sx__attendee:checked' in _js_function(APP_JS, "chosenAttendees")
    # Invite someone else, pressed before the answer, says why it cannot act.
    other = _js_function(BLOCK, "invOpenInviteOther")
    assert "The invitation is still loading. Try again in a moment." in other


def test_escape_on_an_open_list_closes_only_the_list():
    """Chrome passes the Escape that closes a list's choices to the pop-up as
    a Cancel; the editor spends it on the list. Otherwise Escape is Cancel,
    which asks first when something changed (leaveEditor)."""
    assert "onCloseRequest: function () { if (!uiSelectEscape()) leaveEditor(); }," in APP_JS
    esc = _js_function(APP_JS, "uiSelectEscape")
    assert "uiOpenList = null;" in esc and "document.activeElement === t" in esc
    assert '["mousedown", "keydown", "change", "input", "blur"].forEach' in APP_JS
    assert 'uiEditorDlg.ask("You have unsaved changes. Save them before going back?"' in _js_function(APP_JS, "leaveEditor")



# --- the transcript choice (#140, task 6; ruling SI7) ----------------------------
# Google opens a Meet transcript to every invitee in the host's organization
# (the plan's fact 40). Where a chapter member who is not on the record is
# invited and the meeting would be transcribed, the pop-up warns and the
# member chooses; the choice is kept as meetingTranscribed ("Yes", "No") and
# followed: no switch-on at create, or Google's autoTranscriptionGeneration
# switched OFF (or ON) on a meeting that exists.

SETTINGS_T = types.SimpleNamespace(**vars(SETTINGS), meet_transcripts=True)


class Meet:
    """Google Meet: every switch of a space's automatic transcription, as
    (mailbox, "on" or "off", space). ``fail`` makes the next switch refused."""

    def __init__(self):
        self.calls, self.fail = [], None

    def client(self, sa_info, mailbox, timeout=20):
        meet = self

        class _M:
            async def get_space(self, code):
                return {"name": f"spaces/{code}", "meetingCode": code}

            async def enable_auto_transcription(self, space):
                meet._switch(mailbox, "on", space)

            async def disable_auto_transcription(self, space):
                meet._switch(mailbox, "off", space)
        return _M()

    def _switch(self, mailbox, how, space):
        if self.fail:
            exc, self.fail = self.fail, None
            raise exc
        self.calls.append((mailbox, how, space))


@pytest.fixture
def meet(monkeypatch):
    m = Meet()
    monkeypatch.setattr(gcal, "MeetClient", m.client)
    return m


SPACE = "spaces/abc-defg-hij"


async def _create_t(cfg, crm, attendees=("c1",), **kw):
    return await service.create_session(
        cfg, crm, "R1", dict(NEW), list(attendees), owner_user_id="u1",
        settings=SETTINGS_T, actor_name="Dana Mentor", **kw)


async def _update_t(cfg, crm, sid, changes, attendees=None, **kw):
    return await service.update_session(
        cfg, crm, sid, changes, attendees, user_id="u1", settings=SETTINGS_T,
        actor_name="Dana Mentor", **kw)


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_the_warning_names_only_a_chapter_member_off_the_record_when_transcribed(
        cfg, on, google):
    crm = Outside(cfg)

    async def preview(settings=SETTINGS_T, **kw):
        return (await gcal.invitation_preview(
            settings, cfg, crm, "u1", actor_name="Dana Mentor", **kw))["transcript"]

    # Morgan is a chapter member off the record; Corey is on it (the co-mentor
    # or co-manager); Pat and Vera are not chapter members.
    got = await preview(parent_id="R1", changes=dict(NEW), attendees=["c1", "cM", "cC", "c9"])
    assert got == {"applies": True, "transcribed": True, "current": None, "warn": True,
                   "people": [{"id": "cM", "name": "Morgan Member", "email": MORGAN}]}
    # A co-mentor or co-manager draws no warning.
    got = await preview(parent_id="R1", changes=dict(NEW), attendees=["c1", "cC", "c9"])
    assert got["people"] == [] and got["warn"] is False
    # Automatic transcripts switched off for the chapter: nothing would be transcribed.
    got = await preview(settings=SETTINGS, parent_id="R1", changes=dict(NEW), attendees=["cM"])
    assert got["applies"] is False and got["warn"] is False and got["people"] == []
    # A hand-typed meeting link is not the application's meeting to transcribe.
    got = await preview(parent_id="R1", changes=dict(NEW, videoMeetingLink="https://zoom.us/j/1"),
                        attendees=["cM"])
    assert got["applies"] is False and got["warn"] is False
    # A meeting already set not to be transcribed: no warning.
    sid = crm.seed(attendees=("c1",), googleCalendarEventId="ev9", calendarOrganizerId="u1",
                   videoMeetingLink=MEET, invitationStatus="Sent", meetingTranscribed="No")
    got = await preview(session_id=sid, attendees=["c1", "cM"])
    assert got["current"] is False and got["transcribed"] is False and got["warn"] is False
    assert [p["id"] for p in got["people"]] == ["cM"]
    # Chosen "Yes" before: a member added later is warned about again.
    crm.records[("CSession", sid)]["meetingTranscribed"] = "Yes"
    got = await preview(session_id=sid, attendees=["c1", "cM"])
    assert got["current"] is True and got["warn"] is True
    assert google.calls == []                                    # the preview asks Google nothing


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_do_not_transcribe_skips_the_switch_on_at_create_and_is_stored(cfg, on, google, meet):
    crm = Outside(cfg)
    session = await _create_t(cfg, crm, attendees=("c1", "cM"), invitation="send",
                              meeting_transcribed=False)
    cal = session["calendar"]
    assert cal["action"] == gcal.ACTION_SENT
    assert cal["transcription"] == {"ok": True, "enabled": False, "skipped": True, "choice": False}
    assert meet.calls == []
    assert crm.state(session["id"])["meetingTranscribed"] == "No"
    assert session["invitation"]["transcribed"] == "No"
    assert cal["fields"]["Meeting transcribed"] == {"from": None, "to": "No"}


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_transcribe_switches_on_at_create_and_is_stored(cfg, on, google, meet):
    crm = Outside(cfg)
    session = await _create_t(cfg, crm, attendees=("c1", "cM"), invitation="send",
                              meeting_transcribed=True)
    assert session["calendar"]["transcription"] == {"ok": True, "enabled": True, "choice": True}
    assert meet.calls == [(DANA, "on", SPACE)]
    assert crm.state(session["id"])["meetingTranscribed"] == "Yes"
    # No choice made (nobody to warn about): transcribed as today, nothing stored.
    crm2 = Outside(cfg)
    meet.calls.clear()
    other = await _create_t(cfg, crm2, attendees=("c1",), invitation="send")
    assert meet.calls == [(DANA, "on", SPACE)]
    assert crm2.state(other["id"])["meetingTranscribed"] is None


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_a_choice_made_after_the_meeting_exists_switches_it_as_the_organizer(
        cfg, on, google, meet):
    """A chapter member added later: "Do not transcribe" switches the
    meeting's automatic transcription OFF, as the organizer's mailbox, even
    when a second member saves; "Transcribe" switches it back ON."""
    crm = Outside(cfg)
    sid = (await _create_t(cfg, crm, attendees=("c1",), invitation="send"))["id"]
    meet.calls.clear()
    session = await service.update_session(
        cfg, crm, sid, {}, ["c1", "cM"], user_id="u2", settings=SETTINGS_T,
        actor_name="Corey Second", invitation="send", meeting_transcribed=False)
    assert meet.calls == [(DANA, "off", SPACE)]
    assert session["calendar"]["transcription"] == {"ok": True, "enabled": False, "choice": False}
    assert crm.state(sid)["meetingTranscribed"] == "No"
    assert MORGAN in _invited(google, DANA, "ev1")
    # The same choice again asks Google nothing.
    meet.calls.clear()
    await _update_t(cfg, crm, sid, {"sessionNotes": "<p>n</p>"}, ["c1", "cM"],
                    meeting_transcribed=False)
    assert meet.calls == []
    # Changing it back switches it on.
    await _update_t(cfg, crm, sid, {}, ["c1", "cM"], invitation="send", meeting_transcribed=True)
    assert meet.calls == [(DANA, "on", SPACE)]
    assert crm.state(sid)["meetingTranscribed"] == "Yes"


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_a_switch_google_refuses_leaves_the_stored_choice(cfg, on, google, meet):
    crm = Outside(cfg)
    sid = (await _create_t(cfg, crm, attendees=("c1",), invitation="send"))["id"]
    meet.fail = RuntimeError("Meet PATCH HTTP 403")
    session = await _update_t(cfg, crm, sid, {}, ["c1", "cM"], invitation="send",
                              meeting_transcribed=False)
    tr = session["calendar"]["transcription"]
    assert tr["ok"] is False and tr["choice"] is False and "403" in tr["error"]
    assert crm.state(sid)["meetingTranscribed"] is None     # the meeting is not as chosen
    assert session["calendar"]["ok"] is True                # the save and the update stand


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_send_invitation_carries_the_choice(cfg, on, google, meet):
    crm = Outside(cfg)
    sid = (await _create_t(cfg, crm, attendees=("c1", "cM"), invitation="withoutInviting",
                           meeting_transcribed=False))["id"]
    assert crm.state(sid)["meetingTranscribed"] == "No" and google.ops("create") == []
    session = await service.send_invitation(cfg, crm, sid, user_id="u1", settings=SETTINGS_T,
                                            actor_name="Dana Mentor", meeting_transcribed=False)
    assert session["calendar"]["action"] == gcal.ACTION_SENT
    assert meet.calls == []                          # made, and never switched on


async def test_switch_off_every_generated_meet_is_transcribed_as_today(google, meet):
    """SESSION_INVITATIONS off: a transcript choice sent anyway is ignored,
    the generated Google Meet is transcribed, and nothing is stored."""
    for cfg in DOMAINS:
        crm = Outside(cfg)
        meet.calls.clear()
        session = await _create_t(cfg, crm, attendees=("c1", "cM"), meeting_transcribed=False)
        assert session["calendar"]["transcription"] == {"ok": True, "enabled": True}
        assert meet.calls == [(DANA, "on", SPACE)]
        assert crm.state(session["id"])["meetingTranscribed"] is None
        assert "transcript" not in await gcal.invitation_preview(
            SETTINGS_T, cfg, crm, "u1", parent_id="R1", changes=dict(NEW), attendees=["cM"])


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
def test_the_save_and_the_send_carry_the_choice(cfg, on, app, monkeypatch):
    api = _api(app, cfg)
    sid = app.crm.seed(attendees=("c1",))
    seen = []

    async def spy(*a, **kw):
        seen.append(kw.get("meeting_transcribed"))
        return {"id": sid, "calendar": {}}

    monkeypatch.setattr(service, "update_session", spy)
    monkeypatch.setattr(service, "send_invitation", spy)
    assert app.http.put(f"{api}/sessions/{sid}", json={
        "changes": {}, "meetingTranscribed": False}).status_code == 200
    assert app.http.put(f"{api}/sessions/{sid}", json={"changes": {}}).status_code == 200
    assert app.http.post(f"{api}/sessions/{sid}/invitation/send", json={
        "meetingTranscribed": True}).status_code == 200
    assert seen == [False, None, True]


def test_the_pop_up_warns_by_name_and_offers_the_two_choices(page_js):
    one = {**PREVIEW, "transcript": {"applies": True, "transcribed": True, "current": None, "warn": True,
                                     "people": [{"id": "c9", "name": "Vera Lane", "email": "vera@chapter.org"}]}}
    two = {**one, "transcript": {**one["transcript"], "people": [
        {"id": "c9", "name": "Vera Lane", "email": "vera@chapter.org"},
        {"id": "c8", "name": "Ola Park", "email": "ola@chapter.org"}], "current": True}}
    quiet = {**one, "transcript": {**one["transcript"], "warn": False}}
    a, b, c, d = page_js(
        f"invPopupModel({json.dumps(one)}, 'invitation', {{outside: ['c9']}}).transcript",
        f"invPopupModel({json.dumps(two)}, 'update', {{}}).transcript",
        f"invPopupModel({json.dumps(quiet)}, 'invitation', {{}}).transcript",
        f"invPopupModel({json.dumps(PREVIEW)}, 'invitation', {{}}).transcript")
    assert a["warning"] == (
        "Vera Lane is a chapter member who is not on this record. Google lets every invitee from "
        "the chapter open the meeting's transcript, so Vera Lane will be able to open this "
        "meeting's transcript in Google.")
    assert [x["label"] for x in a["choices"]] == ["Transcribe this meeting", "Do not transcribe this meeting"]
    assert [x["value"] for x in a["choices"]] == [True, False]
    assert a["selected"] is None and a["people"] == []
    assert b["people"] == ["Vera Lane", "Ola Park"] and b["selected"] is True   # one per line (UI-16)
    assert c is None and d is None
    # The choice rides with the save only when one was made.
    assert page_js(
        "invSaveFields(true, 'send', 'Hello.', 'Hello.', false)",
        "invSaveFields(true, 'send', 'Hello.', 'Hello.', true)",
        "invSaveFields(true, 'send', 'Hello.', 'Hello.', null)",
        "invSaveFields(false, 'send', 'Hello.', 'Hello.', false)",
    ) == [{"invitation": "send", "invitationMessage": "Hello.", "meetingTranscribed": False},
          {"invitation": "send", "invitationMessage": "Hello.", "meetingTranscribed": True},
          {"invitation": "send", "invitationMessage": "Hello."}, {}]
    # No button is disabled: a press with no choice says what to do, in the
    # pop-up's foot; Save without inviting makes no meeting and needs none.
    popup = _code(_js_function(APP_JS, "invOpenPopup"))
    assert 'if (drawn.transcript && transcribe === null && b.choice !== "withoutInviting") {' in popup
    assert "h.say(model.transcript.missing);" in popup and ".disabled" not in popup
    assert a["missing"] == "Choose Transcribe this meeting or Do not transcribe this meeting first."
    body = _code(_js_function(BLOCK, "invPopupBody"))
    assert 'r.type = "radio"' in body and ".disabled" not in body
    # The section's Send carries it too.
    assert "body.meetingTranscribed = transcribe;" in _js_function(BLOCK, "invSendNow")


def test_a_refused_switch_is_said_after_the_save(page_js):
    cal = {"ok": True, "action": "updated", "invitation": {"status": "Sent"},
           "transcription": {"ok": False, "choice": False, "error": "HTTP 403"}}
    out = page_js(f"invOutcomeWords({json.dumps(cal)}, 'Session saved.')")
    assert out["text"] == (
        "Session saved. The update was sent to the invitees. Google did not accept the change, so the "
        "meeting is still set to be transcribed. Open the session and save it again to try once more.")
    assert out["error"] is True
