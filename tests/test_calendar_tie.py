"""A session tied to an entry already in the member's own Google Calendar
(#178, prds/178-calendar-meetings-without-a-session-plan.md, task 1).

The world is the one of tests/test_session_invitations.py: the real save
paths over a CRM kept in memory, and one Google calendar per mailbox.
"""

from __future__ import annotations

import logging

import pytest

from core import gcalendar
from core.config import get_settings
from core.gcalendar import KIND_BUSY, CalendarClient, CalendarError
from sessions import gcal, service
from sessions.config import MENTOR

from tests.test_session_invitations import (  # noqa: F401 — fixtures
    COREY, DANA, DOMAINS, END, IDS, META, MOVED, MOVED_END, NEW, SETTINGS, SEVEN, START, USERS,
    Crm, Google, _api, _Cal, _create, _update, _world, app,
)

ENTRY = "entry1_20270112T150000Z"
ZOOM = "https://zoom.us/j/123"
WRITES = {"create", "patch", "delete"}
ALL_ON = ("CALENDAR_REMINDERS", "GCAL_EVENTS", "SESSION_INVITATIONS", "HOME_V2",
          "HOME_REMINDER_RULES", "MEMBER_SETTINGS")


class Cal(_Cal):
    async def get_meeting(self, event_id):
        self.g.calls.append((self.mailbox, "meeting", event_id, None, None))
        self._maybe_fail("meeting")
        if event_id not in self._events():
            raise self._missing()
        return gcalendar.meeting(self._events()[event_id])


class Calendars(Google):
    def client(self, sa_info, mailbox, timeout=20):
        cal = Cal(self, mailbox)
        self.clients.append(cal)
        return cal

    def writes(self):
        return [c for c in self.calls if c[1] in WRITES]


class System:
    """The organization-wide key: who holds an entry's id, in any session."""

    def __init__(self, crm):
        self.crm, self.lists, self.fail = crm, [], None

    async def list(self, entity, *, where, select, max_size):
        self.lists.append((entity, where, select))
        if self.fail:
            raise self.fail
        (w,) = where
        return {"list": [{"id": rid} for (e, rid), r in self.crm.records.items()
                         if e == entity and r.get(w["attribute"]) == w["value"]][:max_size]}

    async def get(self, entity, record_id, select=None):
        return await self.crm.get(entity, record_id, select)

    async def list_related(self, *a, **kw):
        return await self.crm.list_related(*a, **kw)


@pytest.fixture
def google(monkeypatch):
    g = Calendars()
    monkeypatch.setattr(gcal, "CalendarClient", g.client)
    return g


@pytest.fixture
def tie_on(monkeypatch):
    for key in ALL_ON:
        monkeypatch.setenv(key, "true")
    get_settings.cache_clear()


def _world_for(cfg, monkeypatch):
    crm = Crm(cfg)
    system = System(crm)
    monkeypatch.setattr(service, "contacts_system", lambda: system)

    async def attendees_only(*a, **kw):   # what the reveal reads is not this test's
        return None

    monkeypatch.setattr(service, "reveal_attendees", attendees_only)
    return crm, system


def _event(own=True, **over):
    organizer = {"email": DANA, "self": True} if own else {
        "email": "ana@rivera.com", "displayName": "Ana Rivera"}
    return {**{
        "status": "confirmed", "summary": "Rivera Bakery", "location": f"Zoom {ZOOM}",
        "start": {"dateTime": START.replace(" ", "T") + "Z", "timeZone": "America/New_York"},
        "end": {"dateTime": END.replace(" ", "T") + "Z", "timeZone": "America/New_York"},
        "organizer": organizer,
        "attendees": [{"email": DANA, "self": True}, {"email": "Pat@X.com"},
                      {"email": "room@resource", "resource": True}],
    }, **over}


async def _tied(cfg, crm, google, own=True, **over):
    google.put(DANA, ENTRY, **_event(own, **over))
    session = await _create(cfg, crm, calendar_entry=ENTRY)
    google.calls.clear()
    return session["id"]


# --- the save -------------------------------------------------------------------


@pytest.mark.parametrize("choice", [None, "send", "withoutInviting"])
@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_a_tied_save_makes_no_write_to_google(cfg, choice, tie_on, google, monkeypatch):
    crm, system = _world_for(cfg, monkeypatch)
    google.put(DANA, ENTRY, **_event())
    before = dict(google.calendars[DANA][ENTRY])
    session = await _create(cfg, crm, calendar_entry=ENTRY, invitation=choice,
                            meeting_transcribed=True)
    assert [(c[0], c[1], c[2]) for c in google.calls] == [(DANA, "meeting", ENTRY)]
    assert google.calendars == {DANA: {ENTRY: before}}
    # The id and the organizer are in the create itself, never a second write.
    (_entity, payload), = [c for c in crm.created if c[0] == "CSession"]
    assert payload["googleCalendarEventId"] == ENTRY and payload["calendarOrganizerId"] == "u1"
    assert not any(set(u[2]) & {"googleCalendarEventId", *SEVEN} for u in crm.updates)
    assert crm.state(session["id"])["invitationStatus"] is None
    cal = session["calendar"]
    assert cal["ok"] and cal["tied"] and cal["eventId"] == ENTRY and "othersEntry" not in cal
    assert cal["invitation"]["hasEvent"] is True and cal["invitation"]["status"] is None
    assert system.lists == [("CSession", [
        {"type": "equals", "attribute": "googleCalendarEventId", "value": ENTRY}], "id")]


@pytest.mark.parametrize("case,code", [
    ("absent", "gone"), ("another member's", "gone"), ("cancelled", "gone"),
    ("a bad id", "gone"), ("tied", "tied"), ("all day", "allDay"), ("a series", "repeating"),
    ("google busy", "unreadable"), ("the check fails", "unreadable"),
    ("no mailbox", "unreadable"),
])
async def test_an_entry_that_cannot_be_used_is_refused_and_nothing_is_saved(
        case, code, tie_on, google, monkeypatch):
    crm, system = _world_for(MENTOR, monkeypatch)
    entry = ENTRY
    if case == "another member's":
        google.put(COREY, ENTRY, **_event())
    elif case == "a bad id":
        entry = "../../calendars/other/events/x"
    elif case != "absent":
        google.put(DANA, ENTRY, **_event(**{
            "cancelled": {"status": "cancelled"},
            "all day": {"start": {"date": "2027-01-12"}, "end": {"date": "2027-01-13"}},
            "a series": {"recurrence": ["RRULE:FREQ=WEEKLY"]}}.get(case, {})))
    if case == "tied":
        # A co-mentor's session, which Dana's own reads would not show.
        crm.seed("hidden", googleCalendarEventId=ENTRY)
    if case == "google busy":
        google.fail["meeting"] = [CalendarError("HTTP 403", kind=KIND_BUSY, attempts=4)]
    if case == "the check fails":
        system.fail = RuntimeError("the CRM is down")
    if case == "no mailbox":
        crm.records[("CMentorProfile", "mp1")]["cbmEmail"] = ""
    with pytest.raises(service.CalendarEntryRefused) as refused:
        await _create(MENTOR, crm, calendar_entry=entry)
    assert refused.value.code == code and str(refused.value).endswith(".")
    assert crm.created == [] and crm.updates == [] and google.writes() == []
    if case == "a bad id":
        assert google.calls == []


@pytest.mark.parametrize("missing", ALL_ON)
async def test_with_any_switch_off_the_entry_id_is_ignored(missing, tie_on, google, monkeypatch):
    monkeypatch.setenv(missing, "false")
    get_settings.cache_clear()
    crm, _ = _world_for(MENTOR, monkeypatch)
    google.put(DANA, ENTRY, **_event())
    session = await _create(MENTOR, crm, calendar_entry=ENTRY)
    assert session["googleCalendarEventId"] == "ev1"      # an ordinary session
    assert not any(c[1] == "meeting" for c in google.calls)


async def test_a_tie_the_crm_did_not_keep_is_said(tie_on, google, monkeypatch):
    crm, _ = _world_for(MENTOR, monkeypatch)
    google.put(DANA, ENTRY, **_event())
    real = crm.create

    async def create(entity, payload):
        return await real(entity, {k: v for k, v in payload.items()
                                   if k != "googleCalendarEventId"})

    monkeypatch.setattr(crm, "create", create)
    cal = (await _create(MENTOR, crm, calendar_entry=ENTRY))["calendar"]
    assert cal["ok"] is False and cal["failed"] == "tie" and google.writes() == []


# --- a later change ---------------------------------------------------------------


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_a_later_change_patches_the_same_entry(cfg, tie_on, google, monkeypatch):
    crm, _ = _world_for(cfg, monkeypatch)
    sid = await _tied(cfg, crm, google)
    await _update(cfg, crm, sid, {"sessionNotes": "<p>n</p>"}, ["c1"])
    assert google.calls == []                             # nothing the guests see changed
    session = await _update(cfg, crm, sid, {"dateStart": MOVED, "dateEnd": MOVED_END}, ["c1"],
                            user="u2", name="Corey Second")
    (call,) = google.calls
    assert (call[0], call[1], call[2], call[4]) == (DANA, "patch", ENTRY, "all")
    assert session["calendar"]["ok"] and crm.state(sid)["invitationStatus"] == "Sent"
    await _update(cfg, crm, sid, {"status": "Cancelled"})
    assert google.calls[-1][:3] == (DANA, "delete", ENTRY)
    assert crm.records[("CSession", sid)]["googleCalendarEventId"] is None


@pytest.mark.parametrize("reminders", ["true", "false"])
@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_another_persons_entry_is_never_changed(cfg, reminders, tie_on, google, monkeypatch):
    crm, _ = _world_for(cfg, monkeypatch)
    sid = await _tied(cfg, crm, google, own=False)
    monkeypatch.setenv("CALENDAR_REMINDERS", reminders)   # the rule follows the stored state
    get_settings.cache_clear()
    before = dict(google.calendars[DANA][ENTRY])
    state = crm.state(sid)
    assert state["calendarOrganizerId"] == "other:u1" and state["invitationStatus"] is None

    moved = (await _update(cfg, crm, sid, {"dateStart": MOVED, "dateEnd": MOVED_END}, ["c1"],
                           invitation="send", meeting_transcribed=True))
    assert moved["dateStart"] == MOVED                    # the session itself is saved
    assert moved["calendar"]["notice"] == (
        "This meeting is on Ana Rivera's calendar. Ask them to move it there.")
    assert moved["calendar"]["othersEntry"] is True
    assert moved["calendar"]["fields"]["Start"] == {"from": START, "to": MOVED}
    assert moved["invitation"]["organizerId"] == "u1" and moved["invitation"]["othersEntry"]
    renamed = await _update(cfg, crm, sid, {"name": "Review"}, ["c1", "c2"])
    assert renamed["calendar"]["notice"].endswith("Ask them to change it there.")
    notes = await _update(cfg, crm, sid, {"sessionNotes": "<p>n</p>"}, ["c1", "c2"])
    assert "notice" not in notes["calendar"] and "action" not in notes["calendar"]
    sent = await service.send_invitation(cfg, crm, sid, user_id="u1", settings=SETTINGS)
    assert sent["calendar"]["ok"] is False and "Nothing was sent." in sent["calendar"]["error"]
    preview = await gcal.invitation_preview(
        SETTINGS, cfg, crm, "u1", session_id=sid, changes={"status": "Cancelled"})
    assert preview["kind"] == "none" and preview["othersEntry"] is True

    # Google not answering changes the words, never the rule.
    google.fail["meeting"] = [CalendarError("no answer", kind=gcalendar.KIND_UNREACHABLE)]
    gone = await _update(cfg, crm, sid, {"status": "Cancelled"})
    assert gone["calendar"]["notice"] == (
        "This meeting is on another person's calendar. Ask them to cancel it there.")
    # The id stays, so the entry does not raise a new Reminder.
    assert crm.records[("CSession", sid)]["googleCalendarEventId"] == ENTRY
    assert {**crm.state(sid)} == state
    assert google.writes() == [] and google.calendars[DANA][ENTRY] == before
    with pytest.raises(service.CalendarEntryRefused):
        monkeypatch.setenv("CALENDAR_REMINDERS", "true")
        get_settings.cache_clear()
        await _create(cfg, crm, calendar_entry=ENTRY)


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_another_persons_entry_is_safe_with_session_invitations_off(
        cfg, tie_on, google, monkeypatch):
    crm, _ = _world_for(cfg, monkeypatch)
    sid = await _tied(cfg, crm, google, own=False)
    monkeypatch.setenv("SESSION_INVITATIONS", "false")
    get_settings.cache_clear()
    before = dict(google.calendars[DANA][ENTRY])
    notes = await _update(cfg, crm, sid, {"sessionNotes": "<p>n</p>"}, ["c1"])
    assert "notice" not in notes["calendar"]
    moved = await _update(cfg, crm, sid, {"dateStart": MOVED}, ["c1"], user="u2")
    assert moved["dateStart"] == MOVED and moved["calendar"]["notice"] == (
        "This meeting is on Ana Rivera's calendar. Ask them to move it there.")
    real = crm.get

    async def refused(entity, record_id, select=None):
        if select == "calendarOrganizerId":
            raise RuntimeError("the CRM is down")
        return await real(entity, record_id, select)

    monkeypatch.setattr(crm, "get", refused)      # not known whose: nothing is changed
    assert (await _update(cfg, crm, sid, {"dateStart": START}))["calendar"]["ok"] is False
    monkeypatch.setattr(crm, "get", real)
    gone = await _update(cfg, crm, sid, {"status": "Cancelled"})
    assert "cancel it there" in gone["calendar"]["notice"]
    assert crm.records[("CSession", sid)]["googleCalendarEventId"] == ENTRY
    assert google.writes() == [] and google.calendars[DANA][ENTRY] == before


async def test_no_notice_where_the_other_person_already_did_it(tie_on, google, monkeypatch):
    crm, _ = _world_for(MENTOR, monkeypatch)
    sid = await _tied(MENTOR, crm, google, own=False)
    google.calendars[DANA][ENTRY].update(
        start={"dateTime": MOVED.replace(" ", "T") + "Z"},
        end={"dateTime": MOVED_END.replace(" ", "T") + "Z"})
    cal = (await _update(MENTOR, crm, sid, {"dateStart": MOVED, "dateEnd": MOVED_END}))["calendar"]
    assert "notice" not in cal and cal["action"] == gcal.ACTION_OTHERS_ENTRY
    google.calendars[DANA].clear()
    cal = (await _update(MENTOR, crm, sid, {"status": "Cancelled"}))["calendar"]
    assert "notice" not in cal and google.writes() == []


async def test_a_co_mentor_who_organizes_the_entry_is_told_it_is_theirs(
        tie_on, google, monkeypatch):
    crm, _ = _world_for(MENTOR, monkeypatch)
    sid = await _tied(MENTOR, crm, google, own=False, organizer={"email": COREY})
    cal = (await _update(MENTOR, crm, sid, {"dateStart": MOVED}, user="u2",
                         name="Corey Second"))["calendar"]
    assert cal["notice"] == "This meeting is on your own Google Calendar. Move it there."
    assert google.writes() == []


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_a_session_not_tied_is_as_before(cfg, tie_on, monkeypatch):
    """The same story with CALENDAR_REMINDERS on and off: the same answers,
    the same requests to Google and the same writes, and no entry is read."""
    async def story():
        google = Calendars()
        monkeypatch.setattr(gcal, "CalendarClient", google.client)
        crm, system = _world_for(cfg, monkeypatch)
        out = [await _create(cfg, crm, attendees=("c1", "cD"))]
        sid = out[0]["id"]
        crm.seed("old", googleCalendarEventId="ev9", assignedUserId="u1")   # before #140
        google.put(DANA, "ev9", summary="Kickoff")
        for s, changes in ((sid, {"dateStart": MOVED}), (sid, {"sessionNotes": "<p>n</p>"}),
                           ("old", {"name": "Moved"}), (sid, {"status": "Cancelled"}),
                           ("old", {"status": "Cancelled"})):
            out.append(await _update(cfg, crm, s, changes, user="u2", name="Corey Second"))
        assert system.lists == []
        return out, google.calls, crm.created, crm.updates, crm.selects

    def strip(value):   # the clock and the Meet request id
        if isinstance(value, dict):
            return {k: strip(v) for k, v in value.items()
                    if k not in ("invitationSentAt", "sentAt", "conferenceData")}
        return [strip(v) for v in value] if isinstance(value, (list, tuple)) else value

    monkeypatch.setattr(gcal, "_now_stamp", lambda: "2026-12-31 00:00:00")
    on = await story()
    monkeypatch.setenv("CALENDAR_REMINDERS", "false")
    get_settings.cache_clear()
    off = await story()
    assert strip(on) == strip(off)
    assert [c[1] for c in on[1]] == ["create", "patch", "patch", "get", "patch", "delete", "delete"]
    assert not any("othersEntry" in str(a) for a in on[0])


# --- the entry described for the form -------------------------------------------------


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_the_entry_is_described_for_the_form(cfg, tie_on, google, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    crm, _ = _world_for(cfg, monkeypatch)
    crm.related[service_link(cfg)] = [
        {"id": "c1", "name": "Pat Koran", "emailAddress": "other@x.com"},
        {"id": "c2", "name": "Sam Jones", "emailAddress": "sam@y.org"}]
    # Pat's invited address is a second one, which a list read does not give.
    crm.records[("Contact", "c1")]["emailAddressData"] = [{"emailAddress": "pat@x.com"}]
    google.put(DANA, ENTRY, **_event(attendees=[
        {"email": DANA, "self": True}, {"email": "pat@x.com"}, {"email": COREY},
        {"email": "stranger@z.com", "displayName": "A Stranger"}]))
    got = await gcal.describe_entry(SETTINGS, cfg, crm, "u1", "R1", ENTRY)
    assert (got["title"], got["dateStart"], got["dateEnd"], got["minutes"]) == (
        "Rivera Bakery", START, END, 60)
    assert got["meetingLink"] == ZOOM and got["timeZone"] == "America/New_York"
    assert got["attendees"] == ["cD", "cC", "c1"] and got["matchedBy"] == "guest"
    assert got["guests"] == [
        {"email": "pat@x.com", "name": "", "contactId": "c1"},
        {"email": COREY, "name": "", "contactId": "cC"},
        {"email": "stranger@z.com", "name": "A Stranger", "contactId": None}]
    assert got["othersEntry"] is False and got["organizer"]["isYou"] is True
    assert crm.created == [] and crm.updates == [] and google.writes() == []
    for private in ("Rivera Bakery", "stranger@z.com", "pat@x.com"):
        assert private not in caplog.text


def service_link(cfg):
    return cfg.parent_contacts_link


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_an_organizer_the_guest_list_leaves_out_is_ticked(cfg, tie_on, google, monkeypatch):
    crm, _ = _world_for(cfg, monkeypatch)
    crm.related[service_link(cfg)] = [
        {"id": "c1", "name": "Ana Rivera", "emailAddress": "ana@rivera.com"},
        {"id": "c2", "name": "Sam Jones", "firstName": "Sam", "lastName": "Jones", "emailAddress": "sam@y.org"}]
    google.put(DANA, ENTRY, **_event(own=False, summary="Call Sam Jones", attendees=[{"email": DANA, "self": True}]))
    got = await gcal.describe_entry(SETTINGS, cfg, crm, "u1", "R1", ENTRY)
    assert got["attendees"] == ["cD", "c1"] and got["matchedBy"] == "guest"     # a guest before the title
    assert got["guests"] == []
    # A co-mentor who sent it is ticked as a member.
    google.put(DANA, ENTRY, **_event(own=False, organizer={"email": COREY}, attendees=[]))
    got = await gcal.describe_entry(SETTINGS, cfg, crm, "u1", "R1", ENTRY)
    assert got["attendees"] == ["cD", "cC"]


async def test_with_no_guest_the_contact_named_in_the_title_is_ticked(
        tie_on, google, monkeypatch):
    crm, _ = _world_for(MENTOR, monkeypatch)
    crm.related[service_link(MENTOR)] = [
        {"id": "c1", "name": "José O'Neil", "firstName": "José", "lastName": "O'Neil"},
        {"id": "c2", "name": "Sam Jones", "firstName": "Sam", "lastName": "Jones"}]
    for title, ticked, by in (("Call: JOSE ONEIL!", ["cD", "c1"], "title"),
                              ("Call Sam", ["cD"], None), ("Sam Jonestown", ["cD"], None)):
        google.put(DANA, ENTRY, **_event(own=False, summary=title, attendees=[], location=""))
        got = await gcal.describe_entry(SETTINGS, MENTOR, crm, "u1", "R1", ENTRY)
        assert (got["attendees"], got["matchedBy"], got["meetingLink"]) == (ticked, by, "")
        assert got["othersEntry"] is True and got["organizer"]["name"] == "Ana Rivera"


# --- the preview: what an update will replace (task 2) ---------------------------------


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
async def test_the_preview_says_what_an_update_replaces(cfg, tie_on, google, monkeypatch):
    crm, _ = _world_for(cfg, monkeypatch)
    sid = await _tied(cfg, crm, google, attendees=[
        {"email": DANA, "self": True}, {"email": "pat@x.com"}, {"email": "stranger@z.com"}])

    async def ask(changes=None, attendees=None):
        return await gcal.invitation_preview(
            SETTINGS, cfg, crm, "u1", session_id=sid, changes=changes, attendees=attendees)

    # The session is "Kickoff" and the entry "Rivera Bakery": said, but a save
    # of the notes still opens no pop-up.
    p = await ask()
    assert p["tied"] is True and p["kind"] == "none"
    assert p["changes"] == ["Title in Google Calendar: 'Rivera Bakery' becomes 'Kickoff'",
                            "Guest removed: stranger@z.com"]
    p = await ask({"name": "Review", "dateStart": MOVED, "dateEnd": MOVED_END}, [])
    assert p["kind"] == "update" and [c["what"] for c in p["changeItems"]] == [
        "time", "title", "removed", "removed"]          # the form's own title and person: said once
    assert p["changes"][1:] == ["Title in Google Calendar: 'Rivera Bakery' becomes 'Review'",
                                "Guest removed: Pat Koran, pat@x.com",
                                "Guest removed: stranger@z.com"]
    # The first save moved the session and not the entry.
    crm.records[("CSession", sid)].update(dateStart=MOVED, dateEnd=END.replace(END[:10], MOVED[:10]))
    assert any(c.startswith("Time in Google Calendar: ") for c in (await ask())["changes"])
    # Google not answering is said; an entry that is gone stops the update.
    google.fail["meeting"] = [CalendarError("busy", kind=KIND_BUSY)]
    assert "could not be read" in (await ask({"name": "X"}))["changes"][-1]
    entry = google.calendars[DANA].pop(ENTRY)
    assert "no longer in Google Calendar" in (await ask({"name": "X"}))["problem"]
    google.calendars[DANA][ENTRY] = entry
    # Once an update was sent the session is as any other, and Google is asked nothing.
    crm.records[("CSession", sid)]["invitationStatus"] = "Sent"
    google.calls.clear()
    p = await ask({"name": "Review"})
    assert p["changes"] == ["Title: Review, was Kickoff"] and "tied" not in p
    assert google.calls == []
    # Nor is a session made before #140, which has no organizer stored.
    crm.seed("old", googleCalendarEventId=ENTRY, assignedUserId="u1")
    assert "tied" not in await gcal.invitation_preview(SETTINGS, cfg, crm, "u1", session_id="old")
    assert google.calls == []


@pytest.mark.parametrize("typed, place", [
    ("Lakewood Library, 15425 Detroit Ave", "Lakewood Library, 15425 Detroit Ave"),
    (ZOOM, ""), (f"Room 4 (rear); {ZOOM}", "Room 4 (rear)"), ("", "")])
async def test_the_entrys_place_is_read_without_its_link(typed, place, tie_on, google, monkeypatch):
    crm, _ = _world_for(MENTOR, monkeypatch)
    google.put(DANA, ENTRY, **_event(location=typed))
    assert (await gcal.describe_entry(SETTINGS, MENTOR, crm, "u1", "R1", ENTRY))["location"] == place


async def test_an_update_to_a_meeting_with_no_link_does_not_speak_of_one(tie_on, google, monkeypatch):
    """#180: the pop-up read "Meeting link: None" over a message that said to use it."""
    cfg = DOMAINS[0]
    crm, _ = _world_for(cfg, monkeypatch)
    sid = await _tied(cfg, crm, google, location="Lakewood Library")
    ask = {"client": crm, "user_id": "u1", "session_id": sid}
    crm.records[("CSession", sid)]["videoMeetingLink"] = None
    p = await gcal.invitation_preview(SETTINGS, cfg, **ask)
    assert p["meetingLink"] is None and "meeting link" not in p["message"]
    p = await gcal.invitation_preview(SETTINGS, cfg, **ask, changes={"videoMeetingLink": ZOOM})
    assert p["meetingLink"] == ZOOM and gcal.LINK_LINE in p["message"]
    # The save sent with the message box emptied uses the same words.
    crm.records[("CSession", sid)]["videoMeetingLink"] = None
    await _update(cfg, crm, sid, {"name": "Review"}, ["c1"], invitation="send", invitation_message="")
    assert "meeting link" not in google.calendars[DANA][ENTRY]["description"]


# --- the endpoint and the save, through the router ------------------------------------


@pytest.mark.parametrize("cfg", DOMAINS, ids=IDS)
def test_the_endpoint_and_the_save(cfg, app, tie_on, google, monkeypatch):  # noqa: F811
    api = _api(app, cfg)
    monkeypatch.setattr(service, "contacts_system", lambda: System(app.crm))
    google.put(DANA, ENTRY, **_event())
    url = f"{api}/records/R1/calendarentry/{ENTRY}"
    # The mailbox is the sign-in's: a mailbox or member named in the request is nothing.
    got = app.http.get(url, params={"mailbox": COREY, "userId": "u2"})
    assert got.status_code == 200 and got.json()["entryId"] == ENTRY
    assert {c[0] for c in google.calls} == {DANA}
    app.user = USERS["u2"]
    refused = app.http.get(url)
    assert refused.status_code == 409 and refused.json()["detail"] == {
        "calendarEntry": "gone", "message": "This meeting is no longer in your Google Calendar."}
    body = {"changes": NEW, "attendees": ["c1"], "calendarEntryId": ENTRY, "mailbox": DANA}
    assert app.http.post(f"{api}/records/R1/sessions", json=body).status_code == 409
    assert app.crm.created == []

    app.user = USERS["u1"]
    made = app.http.post(f"{api}/records/R1/sessions", json=body)
    assert made.status_code == 200 and made.json()["calendar"]["tied"] is True
    assert google.writes() == []
    (rec,) = app.recorded
    assert rec["action"] == "Session Tied to Calendar Entry" and rec["actor_id"] == "u1"
    assert rec["details"]["fields"] == {
        "Calendar entry": {"from": None, "to": "Already in Google Calendar"}}
    again = app.http.post(f"{api}/records/R1/sessions", json=body)
    assert again.status_code == 409 and again.json()["detail"]["calendarEntry"] == "tied"

    monkeypatch.setenv("CALENDAR_REMINDERS", "false")
    get_settings.cache_clear()
    assert app.http.get(url).status_code == 404


# --- the reads of Google ----------------------------------------------------------------


async def test_the_reads_ask_for_what_is_needed_and_change_nothing(monkeypatch):
    asked = []

    async def request(self, method, path, *, params=None, **kw):
        asked.append((method, path, params))
        return {"items": [_event(id="a", recurringEventId="ser")]} if path.endswith(
            "events") else _event(id="a")

    monkeypatch.setattr(CalendarClient, "_request", request)
    client = CalendarClient({}, DANA)
    (listed,) = await client.list_meetings("2027-01-01T00:00:00Z", "2027-01-15T00:00:00Z")
    one = await client.get_meeting("a")
    assert {m for m, _, _ in asked} == {"GET"}
    assert listed["seriesId"] == "ser" and listed["guests"] == [{"email": "pat@x.com", "name": ""}]
    assert one["start"] == START and one["organizer"]["self"] is True
    for word in ("organizer", "location", "attendees(email"):
        assert all(word in p["fields"] for _, _, p in asked)
    # The time picker's read learns nothing new.
    asked.clear()
    await client.list_events("2027-01-01T00:00:00Z", "2027-01-02T00:00:00Z")
    assert asked[0][2]["fields"] == (
        "items(id,status,transparency,summary,start,end,"
        "attendees(self,responseStatus)),nextPageToken")


def test_a_malformed_or_ownerless_event_is_read_safely():
    got = gcalendar.meeting({"start": {"dateTime": "nonsense"}, "attendees": [None, {}]})
    assert got["start"] is None and got["guests"] == [] and got["organizer"]["self"] is False
    assert gcalendar.meeting({})["allDay"] is False


def test_the_switch_is_off_registered_and_names_what_it_needs():
    from core.settings_registry import INTEGRATION_TAGS, SETTINGS as REGISTRY
    from setup.readiness import FEATURES

    get_settings.cache_clear()
    assert get_settings().calendar_reminders is False
    spec = next(s for s in REGISTRY if s.key == "calendar_reminders")
    assert spec.kind == "bool" and not spec.restart
    assert INTEGRATION_TAGS["calendar_reminders"] == ("google_workspace", "calendar")
    feature = next(f for f in FEATURES if f.flag == "calendar_reminders")
    assert feature.requires == service.CALENDAR_TIE_NEEDS
    assert {f for _, f in feature.crm_fields} == {
        service.CAL_FIELD, *service.INVITATION_FIELDS}
    assert set(META) >= {service.CAL_FIELD}
