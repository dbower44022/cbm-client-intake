"""My Events' one read, ``GET /api/portal/home/myevents`` (Doug's ruling I,
12-13-26; ``portal/myevents.py``)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from core.config import get_settings
from core.espo import EspoError
from portal import myevents

UTC = timezone.utc
JOE = {"userId": "u-joe", "userName": "joe", "name": "Joe Mentor", "isAdmin": False,
       "teams": ["Mentor Team"], "token": "t"}
# A member in Cleveland opens the page on 12-13-26: local midnight is 05:00 UTC.
LO = datetime(2026, 12, 13, 5, 0, tzinfo=UTC)
HI = LO + timedelta(days=7)


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _s(sid, start, status="Scheduled", kind="Video", link=""):
    return {"id": sid, "dateStart": start, "status": status, "name": f"Session {sid}",
            "sessionType": kind, "videoMeetingLink": link}


def _row(rid, company, sessions):
    return {"id": rid, "company": company, "upcomingSessions": sessions}


# --- the window -------------------------------------------------------------------------

def test_the_window_is_the_pages_own_local_midnights():
    lo, hi = myevents.window("2026-12-13 05:00:00", "2026-12-20 05:00:00")
    assert (lo, hi) == (LO, HI)
    # An ISO stamp with its zone reads the same.
    assert myevents.window("2026-12-13T00:00:00-05:00", "2026-12-20T00:00:00-05:00") == (LO, HI)


def test_the_window_is_never_wider_than_eight_days_and_has_a_default():
    lo, hi = myevents.window("2026-12-13 05:00:00", "2027-06-01 00:00:00")
    assert hi - lo == myevents.MAX_WINDOW
    now = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)
    for start, end in ((None, None), ("nonsense", "2026-12-20 05:00:00"),
                       ("2026-12-20 05:00:00", "2026-12-13 05:00:00")):
        lo, hi = myevents.window(start, end, now)
        # From 36 hours ago, which is "today" in every time zone.
        assert lo == now - timedelta(hours=36) and hi > now + timedelta(days=7)


def test_sessions_are_cut_at_local_midnight_exactly():
    rows = [_row("e1", "Riverside Bakery", [
        _s("before", "2026-12-13 04:59:59"),       # 11:59 PM yesterday, local
        _s("first", "2026-12-13 05:00:00"),        # midnight today
        _s("last", "2026-12-20 04:59:59"),         # 11:59 PM on the seventh day
        _s("after", "2026-12-20 05:00:00"),        # midnight on the eighth
    ])]
    out = myevents.coming_sessions({"records": rows}, "client", "mentorsessions", LO, HI)
    assert [s["id"] for s in out] == ["first", "last"]
    assert out[0] == {"id": "first", "kind": "client", "with": "Riverside Bakery", "name": "Session first",
                      "sessionType": "Video", "dateStart": "2026-12-13 05:00:00", "videoMeetingLink": "",
                      "url": "/mentorsessions/record/e1?tab=sessions",
                      "target": "cbm-rec-mentorsessions-e1"}


def test_sessions_that_are_not_coming_and_ambassador_contacts_are_left_out():
    rows = [_row("p1", "County Library", [
        _s("ok", "2026-12-14 15:00:00", link="https://meet.example.com/a"),
        _s("cancelled", "2026-12-14 16:00:00", status="Cancelled"),
        _s("completed", "2026-12-14 17:00:00", status="Completed"),
        _s("noshow", "2026-12-14 18:00:00", status="No Show"),
        _s("ambassador", "2026-12-14 19:00:00", kind="Ambassador Contact"),
    ])]
    out = myevents.coming_sessions({"records": rows}, "partner", "partnersessions", LO, HI)
    assert [(s["id"], s["kind"], s["videoMeetingLink"]) for s in out] == [
        ("ok", "partner", "https://meet.example.com/a")]
    assert out[0]["url"] == "/partnersessions/record/p1?tab=sessions"


def test_registered_events_keep_only_the_members_live_registrations_in_the_window():
    entries = [
        {"id": "a", "topic": "Round table", "startsAtUtc": "2026-12-15T17:00:00+00:00",
         "myRegistration": {"id": "r1", "status": "Registered"}},
        {"id": "b", "topic": "Annual meeting", "startsAtUtc": "2026-12-16T22:00:00+00:00",
         "myRegistration": {"id": "r2", "status": "Waitlisted"}},
        # Not registered (or a cancelled registration, which the rail reads as none).
        {"id": "c", "topic": "Workshop", "startsAtUtc": "2026-12-16T22:00:00+00:00", "myRegistration": None},
        # Registered, but after the seven days.
        {"id": "d", "topic": "Later", "startsAtUtc": "2026-12-20T05:00:00+00:00",
         "myRegistration": {"id": "r4", "status": "Registered"}},
    ]
    out = myevents.registered_events(entries, LO, HI)
    assert out == [
        {"id": "a", "title": "Round table", "startsAtUtc": "2026-12-15T17:00:00+00:00",
         "status": "Registered", "url": "/portal/events/a", "target": "cbm-event-a"},
        {"id": "b", "title": "Annual meeting", "startsAtUtc": "2026-12-16T22:00:00+00:00",
         "status": "Waitlisted", "url": "/portal/events/b", "target": "cbm-event-b"},
    ]


def test_a_cancelled_registration_is_no_registration():
    from events import config as cfg
    from events.member import registration_summary

    assert registration_summary({"id": "r", "attendanceStatus": cfg.REG_CANCELLED}) is None
    assert registration_summary({"id": "r", "attendanceStatus": cfg.REG_WAITLISTED}) == {
        "id": "r", "status": "Waitlisted"}


# --- the endpoint -----------------------------------------------------------------------

class Crm:
    """The events client: counts its calls, and can fail the registration read."""

    def __init__(self, events, registrations, fail=False):
        self.events, self.registrations, self.fail, self.calls = events, registrations, fail, []

    async def list(self, entity, **kw):
        self.calls.append(entity)
        assert kw.get("max_size", 200) <= 200
        if entity == "CEventRegistration":
            if self.fail:
                raise EspoError(500, "the CRM is down")
            return {"list": self.registrations}
        return {"list": []}


def _request(crm, memo=None):
    state = SimpleNamespace(events_client_factory=lambda: crm)
    if memo is not None:
        state.__dict__.update(memo)
    return SimpleNamespace(app=SimpleNamespace(state=state), session={}, scope={})


def _wire(monkeypatch, crm, *, user=JOE, lists=None, calendar=True, visible=None):
    """The member's lists, the rail's own selection, and the settings."""
    monkeypatch.setenv("HOME_V2", "true")
    get_settings.cache_clear()
    settings = get_settings()
    monkeypatch.setattr(type(settings), "portal_calendar_active", property(lambda s: calendar))
    monkeypatch.setattr(myevents, "current_user", lambda request: user)
    asked = []

    async def records(request, s, u):
        asked.append("mentorsessions")
        return (lists or {}).get("mentorsessions", {"records": []})

    async def list_records(cfg, client, u):
        asked.append(cfg.slug)
        result = (lists or {}).get(cfg.slug, {"records": []})
        if isinstance(result, Exception):
            raise result
        return result

    async def portal_calendar(client, u):
        # events/service.portal_calendar with events/visibility.py: only the
        # events this member may see are ever returned.
        return [e for e in crm.events if visible is None or e["id"] in visible]

    async def email(client, u):
        return "joe@example.com"

    monkeypatch.setattr("portal.router._member_records", records)
    monkeypatch.setattr("sessions.service.list_records", list_records)
    monkeypatch.setattr("events.service.portal_calendar", portal_calendar)
    monkeypatch.setattr("events.member._member_email", email)
    monkeypatch.setattr(myevents, "client_for", lambda s, u: object())
    return asked


def _event(eid, name, start):
    return {"id": eid, "name": name, "dateStart": start, "audience": "Internal"}


def _call(crm, memo=None, start="2026-12-13 05:00:00", end="2026-12-20 05:00:00"):
    return asyncio.run(myevents.home_myevents(_request(crm, memo), start, end))


def test_one_read_answers_sessions_and_registered_events(monkeypatch):
    crm = Crm([_event("a", "Round table", "2026-12-15 17:00:00"),
               _event("hidden", "Board only", "2026-12-15 18:00:00")],
              [{"id": "r1", "eventId": "a", "attendanceStatus": "Registered"},
               {"id": "r2", "eventId": "hidden", "attendanceStatus": "Registered"}])
    lists = {"mentorsessions": {"records": [_row("e1", "Riverside Bakery", [_s("s1", "2026-12-14 15:00:00")])]}}
    asked = _wire(monkeypatch, crm, lists=lists, visible={"a"})
    out = _call(crm)
    assert out["from"] == "2026-12-13 05:00:00" and out["to"] == "2026-12-20 05:00:00"
    assert [(s["kind"], s["with"]) for s in out["sessions"]] == [("client", "Riverside Bakery")]
    # An event this member may not see is simply absent, registered or not.
    assert [(e["id"], e["title"], e["status"]) for e in out["events"]] == [("a", "Round table", "Registered")]
    assert out["unavailable"] == []
    # A mentor outside the partner and funder teams costs no partner or funder read.
    assert asked == ["mentorsessions"]
    # The registration read: one list call, under the events client.
    assert crm.calls == ["CEventRegistration"]


def test_partner_and_funder_managers_get_their_meetings_by_one_code_path(monkeypatch):
    user = {**JOE, "teams": ["Partner Management Team", "Sponsor Management Team"]}
    crm = Crm([], [])
    lists = {"partnersessions": {"records": [_row("p1", "County Library", [_s("s2", "2026-12-14 14:00:00")])]},
             "sponsorsessions": {"records": [_row("f1", "First Harbor Bank", [_s("s3", "2026-12-14 13:00:00")])]}}
    asked = _wire(monkeypatch, crm, user=user, lists=lists)
    out = _call(crm)
    assert sorted(asked) == ["partnersessions", "sponsorsessions"]      # no client read: not a mentor
    # In time order across the kinds.
    assert [(s["kind"], s["with"], s["url"]) for s in out["sessions"]] == [
        ("funder", "First Harbor Bank", "/sponsorsessions/record/f1?tab=sessions"),
        ("partner", "County Library", "/partnersessions/record/p1?tab=sessions")]


def test_a_registration_read_that_fails_still_shows_the_sessions(monkeypatch):
    crm = Crm([_event("a", "Round table", "2026-12-15 17:00:00")], [], fail=True)
    lists = {"mentorsessions": {"records": [_row("e1", "Riverside Bakery", [_s("s1", "2026-12-14 15:00:00")])]}}
    _wire(monkeypatch, crm, lists=lists)
    out = _call(crm)
    assert len(out["sessions"]) == 1 and out["events"] == []
    assert out["unavailable"] == ["events"]


def test_a_session_list_that_fails_still_shows_the_rest(monkeypatch):
    user = {**JOE, "teams": ["Mentor Team", "Partner Management Team"]}
    crm = Crm([_event("a", "Round table", "2026-12-15 17:00:00")],
              [{"id": "r1", "eventId": "a", "attendanceStatus": "Waitlisted"}])
    lists = {"mentorsessions": {"records": [_row("e1", "Riverside Bakery", [_s("s1", "2026-12-14 15:00:00")])]},
             "partnersessions": EspoError(403, "forbidden")}
    _wire(monkeypatch, crm, user=user, lists=lists)
    out = _call(crm)
    assert [s["kind"] for s in out["sessions"]] == ["client"]
    assert [e["status"] for e in out["events"]] == ["Waitlisted"]
    assert out["unavailable"] == ["sessions"]


def test_with_the_events_list_off_there_are_sessions_only_and_no_error(monkeypatch):
    crm = Crm([_event("a", "Round table", "2026-12-15 17:00:00")],
              [{"id": "r1", "eventId": "a", "attendanceStatus": "Registered"}])
    _wire(monkeypatch, crm, calendar=False)
    out = _call(crm)
    assert out["events"] == [] and out["unavailable"] == [] and crm.calls == []


def test_the_reads_are_shared_for_a_short_time_per_sign_in(monkeypatch):
    user = {**JOE, "teams": ["Partner Management Team"]}
    crm = Crm([_event("a", "Round table", "2026-12-15 17:00:00")],
              [{"id": "r1", "eventId": "a", "attendanceStatus": "Registered"}])
    asked = _wire(monkeypatch, crm, user=user)
    memo: dict = {}

    async def twice():
        request = _request(crm, memo)
        await myevents.home_myevents(request, None, None)
        await myevents.home_myevents(request, None, None)

    asyncio.run(twice())
    assert asked == ["partnersessions"] and crm.calls == ["CEventRegistration"]
    assert myevents.SHARED_READ_SECONDS == 20


def test_it_is_gated_by_sign_in_and_by_the_home_page_switch(monkeypatch):
    crm = Crm([], [])
    _wire(monkeypatch, crm, user=None)
    with pytest.raises(HTTPException) as refused:
        _call(crm)
    assert refused.value.status_code == 401
    monkeypatch.setenv("HOME_V2", "false")
    get_settings.cache_clear()
    with pytest.raises(HTTPException) as off:
        _call(crm)
    assert off.value.status_code == 404


def test_the_route_is_registered_on_the_portal_router():
    from portal.router import router

    paths = {r.path: r for r in router.routes}
    assert "/api/portal/home/myevents" in paths
    assert paths["/api/portal/home/myevents"].endpoint is myevents.home_myevents


def test_the_module_goes_through_session_kinds_and_never_reads_events_itself():
    src = (__import__("pathlib").Path(myevents.__file__)).read_text()
    assert "session_kinds.mentoring_only" in src
    # What the member may see is the events package's decision.
    assert "service.portal_calendar(client, user)" in src and "client.list(" not in src
