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
    for key, ask Google the same things, and never read or write an
    invitation field."""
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
    assert not any(f in select for _, select in crm.selects for f in SEVEN)
    assert crm.selects == base_crm.selects                 # not one read more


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
