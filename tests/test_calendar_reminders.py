"""The Calendar Reminder and its switch in My settings (#178, task 3;
prds/178-calendar-meetings-without-a-session-plan.md, rulings CW1 to CW5).

The real rules, reads and endpoints over one CRM and one Google calendar kept
in memory."""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from comms import crm as comms_crm
from core import gcalendar
from core.config import Settings, get_settings
from core.espo import EspoError
from core.gcalendar import KIND_BUSY, CalendarError
from portal import calendar_meetings as cm
from portal import needs, reminder_rules, reminder_store
from sessions import gcal, service
from tests.test_home_needs import _app, _sign_in
from tests.test_home_reminder_rules import MemoryStore
from tests.test_session_invitations import META

NOW = datetime.now(timezone.utc).replace(microsecond=0)
URL = "/api/portal/home/needs/calendar"
ON = {k: "true" for k in ("CALENDAR_REMINDERS", "GCAL_EVENTS", "SESSION_INVITATIONS", "HOME_V2",
                          "HOME_REMINDER_RULES", "MEMBER_SETTINGS")}
TEAMS = ("Mentor Team", "Partner Management Team", "Sponsor Management Team")
ME = "joe@chapter.example"
SECRET, STRANGER = "Root canal with Dr Quill", "quill@dentist.example"


def event(eid="e1", title="Monthly", days=3.0, guests=(), **over):
    start = NOW + timedelta(days=days)
    stamp = "%Y-%m-%dT%H:%M:%SZ"
    return {"id": eid, "status": "confirmed", "summary": title,
            "start": {"dateTime": start.strftime(stamp), "timeZone": "America/New_York"},
            "end": {"dateTime": (start + timedelta(hours=1)).strftime(stamp)},
            "organizer": {"email": ME, "self": True},
            "attendees": [{"email": ME, "self": True}, *({"email": g} for g in guests)], **over}


def entry(**kw):
    return gcalendar.meeting(event(**kw))


def crm_stamp(when):
    return when.strftime("%Y-%m-%d %H:%M:%S")


# --- which entries count -------------------------------------------------------------

UNTIL = NOW + timedelta(days=14)


def test_a_coming_timed_meeting_counts():
    assert cm.counts(entry(), NOW, UNTIL)


@pytest.mark.parametrize("over", [
    {"status": "cancelled"}, {"transparency": "transparent"},
    {"start": {"date": "2031-01-05"}, "end": {"date": "2031-01-06"}},
    {"attendees": [{"email": ME, "self": True, "responseStatus": "declined"}]},
    {"days": -0.02}, {"days": 14.1},
], ids=["cancelled", "free", "all-day", "declined", "started", "too far ahead"])
def test_what_does_not_count(over):
    assert not cm.counts(entry(**over), NOW, UNTIL)


# --- how an entry is matched ------------------------------------------------------------

def rec(what, rid, company, *people):
    slug = {"client": "mentorsessions", "partner": "partnersessions", "funder": "sponsorsessions"}[what]
    return cm.Record(slug, what, rid, company, company,
                     [cm.Person(f"{rid}-{n}", n, {}, set(a)) for n, a in people])


BAKERY = rec("client", "c1", "Rivera Bakery, LLC", ("Ana Rivera", {"ana@rivera.example", "ana@home.example"}))
CHAMBER = rec("partner", "p1", "Lakewood Chamber", ("Paul Nagy", {"paul@chamber.example"}))
BANK = rec("funder", "f1", "First Bank Inc.", ("Dev Shah", {"dev@bank.example"}), ("Ana Rivera", {"ana@rivera.example"}))
ALL = [BANK, CHAMBER, BAKERY]
INTERNAL = {"chapter.example"}


def found(**kw):
    by, places = cm.match(entry(**kw), ALL, INTERNAL)
    return by, [r.id for r in places]


def test_a_guest_at_any_address_matches_and_client_comes_first():
    assert found(guests=["ana@home.example"]) == ("guest", ["c1"])
    assert found(guests=["ANA@rivera.example"]) == ("guest", ["c1", "f1"])


def test_the_client_who_sent_the_invitation_matches():
    assert found(organizer={"email": "paul@chamber.example"}) == ("guest", ["p1"])


def test_a_guest_match_beats_a_title_match():
    assert found(title="Rivera Bakery", guests=["dev@bank.example"]) == ("guest", ["f1"])


def test_the_chapters_own_addresses_never_match():
    own = rec("client", "c9", "Nobody Ltd", ("Mia Member", {"mia@chapter.example"}))
    assert cm.match(entry(title="x", guests=["mia@chapter.example"]), [own], INTERNAL)[1] == []


@pytest.mark.parametrize("title,ids", [
    ("RIVERA-BAKERY: pricing", ["c1"]), ("Call with Ana Rivera", ["c1", "f1"]), ("Aná rivera", ["c1", "f1"]),
    ("Lunch, First Bank", ["f1"]), ("Call Ana", []), ("Rivera", []), ("Rivera Bakerys", []),
    ("Ana and Rivera", []), ("", []),
])
def test_titles(title, ids):
    assert found(title=title) == ("title", ids)


@pytest.mark.parametrize("name,words", [
    ("Rivera Bakery, LLC", "Rivera Bakery"), ("Rivera Bakery L.L.C.", "Rivera Bakery"), ("Acme Inc", "Acme"),
    ("Web.com Ltd.", "Web.com"), ("ABC Inc", ""), ("IBM", ""), ("", ""), ("Lincoln", "Lincoln"),
    ("Helpline", "Helpline"), ("Zinc", "Zinc"),
])
def test_company_names_without_their_ending(name, words):
    assert cm.company_words(name) == words


# --- the row --------------------------------------------------------------------------------

def one(by="guest", title="Rivera Bakery", eid="abc_20300112T150000Z", series="abc", days=3.0, what="client",
        places=(("mentorsessions", "c1"),), when="Tue, Jan 12, 10:00 AM"):
    start = NOW + timedelta(days=days)
    return cm.Match(eid, series, title, start, start + timedelta(hours=1), when, by, places, what, "Rivera Bakery")


def test_the_words_the_address_and_the_key():
    (row,) = cm.rows([one()], set(), {}, NOW)
    assert row["reason"] == "In your Google Calendar for Tue, Jan 12, 10:00 AM, with no session."
    assert (row["chip"], row["tone"], row["name"]) == ("Calendar", "navy", "Rivera Bakery")
    assert row["url"] == "/mentorsessions/record/c1?tab=sessions&fromCalendar=abc_20300112T150000Z"
    assert row["target"] == "cbm-rec-mentorsessions-c1"
    assert row["key"] == "calendar:abc"
    for what in ("client", "partner", "funder"):
        (row,) = cm.rows([one(by="title", what=what)], set(), {}, NOW)
        assert row["reason"] == (f"Is 'Rivera Bakery' in your Google Calendar, Tue, Jan 12, 10:00 AM, "
                                 f"a meeting with this {what}?")


def test_a_title_with_braces_is_only_text():
    (row,) = cm.rows([one(by="title", title="{when} {0}")], set(), {}, NOW)
    assert "'{when} {0}'" in row["reason"]


def test_a_series_shows_its_next_date_with_no_session():
    week = [one(eid=f"abc_{n}", days=n) for n in (9, 2, 16)]
    assert [r["url"][-5:] for r in cm.rows(week, set(), {}, NOW)] == ["abc_2"]
    assert [r["url"][-5:] for r in cm.rows(week, {"abc_2"}, {}, NOW)] == ["abc_9"]


def test_a_scheduled_session_at_that_time_on_any_record_it_fits():
    m = one(places=(("mentorsessions", "c1"), ("sponsorsessions", "f1")))
    half = timedelta(minutes=30)
    for place in m.places:
        assert cm.rows([m], set(), {place: [(m.start + half, m.end + half)]}, NOW) == []
    assert cm.rows([m], set(), {("mentorsessions", "c1"): [(m.end, m.end + half)]}, NOW)      # back to back
    assert cm.rows([m], set(), {("mentorsessions", "c2"): [(m.start, m.end)]}, NOW)


def test_the_series_a_dismissal_covers():
    base = {"seriesId": "abc123", "id": "abc123_20300112T150000Z"}
    assert cm.series_of(base) == "abc123"
    assert cm.series_of({"seriesId": "", "id": "lone1"}) == "lone1"
    # "This and following" starts a new series named after the old one.
    assert cm.series_of({"seriesId": "abc123_R20300112T150000", "id": "x"}) == "abc123"
    long = cm.series_of({"seriesId": "a" * 900, "id": "x"})
    assert re.fullmatch(r"[0-9a-f]{64}", long)


def test_the_time_is_the_calendars_own():
    now = datetime(2027, 1, 1, tzinfo=timezone.utc)
    e = {"start": "2027-01-12 15:00:00", "timeZone": "America/Los_Angeles"}
    assert cm.when_words({**e, "startLocal": "2027-01-12T10:00:00-05:00"}, now) == "Tue, Jan 12, 10:00 AM"
    assert cm.when_words({**e, "startLocal": "2027-01-12T15:00:00Z"}, now) == "Tue, Jan 12, 7:00 AM"
    assert cm.when_words({**e, "startLocal": "2027-01-12T15:00:00Z", "timeZone": "No/Where"}, now).endswith("3:00 PM")
    assert cm.when_words({**e, "startLocal": "2028-01-04T09:05:00-05:00"}, now) == "Tue, Jan 4, 2028, 9:05 AM"


def test_it_ranks_after_question_and_before_new_the_soonest_first():
    def item(kind, age=0.0):
        return {"kind": kind, "tone": "navy", "age": age, "name": kind}
    later, sooner = cm.rows([one(series="b", days=9), one(series="a", days=1)], set(), {}, NOW)[::-1]
    rows = needs.ordered([item("new"), item("notes"), later, item("reportq"), sooner])
    assert [r["kind"] for r in rows] == ["notes", "reportq", "calendar", "calendar", "new"]
    assert rows[2]["key"] == "calendar:a"
    after = needs.ranked_before("calendar")
    assert "reportq" in after and "contact" in after and "new" not in after and "calendar" not in after


# --- the whole read, through the endpoint ------------------------------------------------------

class Crm:
    """The member's own reads, and the organization-wide key's."""

    def __init__(self):
        self.calls, self.sessions, self.fail, self.fields = [], [], set(), META
        self.clients = [{"id": "c1", "name": "Engagement 1", "engagementStatus": "Active",
                         "clientOrganizationName": "Rivera Bakery", "clientOrganizationId": "a1",
                         "mentorProfileId": "mp"}]
        self.partners = [{"id": "p1", "name": "Lakewood Chamber", "partnershipStatus": "Active",
                          "partnerCompanyName": "Lakewood Chamber of Commerce"}]
        self.funders = [{"id": "f1", "name": "Erie Fund", "sponsorCompanyName": "Erie Shore Foundation"}]
        self.contacts = {"c1": [self._c("k1", "Ana", "Rivera", "ana@rivera.example"),
                                self._c("k-me", "Joe", "Mentor", "joe@home.example")],
                         "p1": [self._c("k2", "Paul", "Nagy", "paul@chamber.example")],
                         "f1": [self._c("k3", "Dev", "Shah", "dev@fund.example")]}
        self.more = {"k1": ["ana@second.example"]}

    @staticmethod
    def _c(cid, first, last, email):
        return {"id": cid, "name": f"{first} {last}", "firstName": first, "lastName": last, "emailAddress": email}

    async def metadata(self, key):
        return self.fields if key == "entityDefs.CSession.fields" else {}

    async def metadata_enum_options(self, *a):
        return None

    async def get(self, entity, rid, select=None):
        self.calls.append(("get", entity, rid))
        if entity == "CMentorProfile":
            return {"id": rid, "cbmEmail": ME, "contactRecordId": "k-me"}
        if entity == "Contact":
            return {"id": rid, "emailAddressData": [{"emailAddress": a} for a in self.more.get(rid, [])]}
        return {"id": rid}

    async def list_related(self, entity, rid, link, **kw):
        self.calls.append(("related", entity, link))
        if link in self.fail:
            raise EspoError("HTTP 500: no")
        rows = {"engagements1": self.clients, "managedPartners": self.partners,
                "managedSponsors": self.funders}.get(link)
        if rows is None:
            rows = self.contacts.get(rid, []) if entity != "CMentorProfile" else []
        return {"list": [dict(r) for r in rows]}

    async def list(self, entity, where=(), select="", **kw):
        self.calls.append(("list", entity, where))
        if entity == "CMentorProfile":
            return {"list": [{"id": "mp", "name": "Joe Mentor", "assignedUserId": "u1"}]}
        if entity != "CSession":
            return {"list": []}
        if "sessions" in self.fail:
            raise EspoError("HTTP 500: no")
        tests = {"equals": lambda a, v: a == v, "in": lambda a, v: a in v, "after": lambda a, v: (a or "") > v,
                 "before": lambda a, v: (a or "9") < v, "isNotNull": lambda a, v: a is not None}
        return {"list": [s for s in self.sessions if all(
            tests[w["type"]](s.get(w["attribute"]), w.get("value")) for w in where)]}


class Google:
    def __init__(self):
        self.events, self.asked, self.fail = [], [], None

    def client(self, sa_info, mailbox, timeout=20):
        google = self

        class Calendar:
            async def list_meetings(self, a, b):
                google.asked.append((mailbox, a, b))
                if google.fail:
                    raise google.fail
                return [gcalendar.meeting(e) for e in google.events]
        cal = Calendar()
        cal.mailbox = mailbox
        return cal


class Prefs:
    def __init__(self):
        self.values, self.broken = {}, False

    async def get_user_preference(self, uid, key):
        if self.broken:
            raise RuntimeError("database down")
        return self.values.get((uid, key))

    async def set_user_preference(self, uid, key, value):
        self.values[(uid, key)] = value


class World:
    def __init__(self, monkeypatch, teams=TEAMS, **env):
        self.crm, self.google, self.prefs, self.gone = Crm(), Google(), Prefs(), MemoryStore()
        monkeypatch.setattr(gcal, "CalendarClient", self.google.client)
        monkeypatch.setattr(service, "contacts_system", lambda: self.crm)

        async def account(settings):
            return {"client_email": "sa@example.com"}
        monkeypatch.setattr("comms.service.get_service_account", account)
        reminder_store.use(self.gone)
        self.c = TestClient(_app(monkeypatch, **{**ON, **env}))
        self.c.app.state.submission_store = self.prefs
        _sign_in(monkeypatch, self.c, self.crm, teams)
        monkeypatch.setattr("mysettings.router.refresh_membership", lambda s, u: _same(u))

    def read(self, fresh=True):
        if fresh:
            cm.forget()
            self.c.app.state.__dict__.pop("home_shared_reads", None)
        r = self.c.get(URL)
        assert r.status_code == 200, r.text
        return r.json()

    def rows(self, **kw):
        out = self.read(**kw)
        assert out["unavailable"] == []
        return [(r["url"].split("?")[0], r["reason"].split(" ")[0]) for r in out["items"]]


async def _same(user):
    return user


@pytest.fixture(autouse=True)
def _clean():
    get_settings.cache_clear()
    cm.forget()
    comms_crm.reset_address_cache()
    yield
    reminder_store.use(None)
    cm.forget()
    comms_crm.reset_address_cache()
    get_settings.cache_clear()


@pytest.fixture
def world(monkeypatch):
    return World(monkeypatch)


def test_a_client_a_partner_and_a_funder(world):
    world.google.events = [
        event("e3", "Annual review", 9, ["dev@fund.example"]), event("e1", "Monthly", 2, ["ana@rivera.example"]),
        event("e2", "Lakewood Chamber of Commerce lunch", 5), event("e9", SECRET, 1, [STRANGER])]
    out = world.read()
    assert [(r["name"], r["url"].split("?")[0]) for r in out["items"]] == [
        ("Rivera Bakery", "/mentorsessions/record/c1"), ("Lakewood Chamber", "/partnersessions/record/p1"),
        ("Erie Fund", "/sponsorsessions/record/f1")]
    assert out["items"][1]["reason"].endswith("a meeting with this partner?")
    assert all(r["dismissUrl"] == needs.DISMISS_URL for r in out["items"])
    assert world.google.asked[0][0] == ME      # the sign-in's own mailbox


def test_fourteen_days_or_the_administrators_number(monkeypatch):
    def asked(w):
        w.read()
        _, a, b = w.google.asked[-1]
        return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).days
    assert asked(World(monkeypatch)) == 14
    text, _ = reminder_rules.change_type("", "calendar", True, "5")
    w = World(monkeypatch, HOME_REMINDER_SETTINGS=text)
    assert asked(w) == 5
    w.google.events = [event(days=6, guests=["ana@rivera.example"])]
    assert w.rows() == []


def test_a_second_address_and_the_members_own_contact(world):
    world.google.events = [event("e1", guests=["ana@second.example"])]
    assert world.rows() == [("/mentorsessions/record/c1", "In")]
    world.google.events = [event("e1", "Joe Mentor and friends", guests=["joe@home.example"])]
    assert world.rows() == []


@pytest.mark.parametrize("field,value,shown", [
    ("engagementStatus", "Completed", False), ("engagementStatus", "Active", True)])
def test_the_email_syncs_statuses_for_clients(world, field, value, shown):
    world.crm.clients[0][field] = value
    world.google.events = [event(guests=["ana@rivera.example"])]
    assert bool(world.rows()) is shown


def test_the_email_syncs_statuses_for_partners(world):
    world.google.events = [event(guests=["paul@chamber.example"])]
    assert world.rows()
    world.crm.partners[0]["partnershipStatus"] = Settings().comms_partner_excluded_statuses_list[0]
    assert world.rows() == []


def test_an_entry_tied_to_any_session_is_left_out(world):
    world.google.events = [event("e1", guests=["ana@rivera.example"]), event("e2", days=4, guests=["ana@rivera.example"])]
    world.crm.sessions = [
        {"id": "s1", "status": "Scheduled", "dateStart": crm_stamp(NOW + timedelta(days=3)), "googleCalendarEventId": "e1"},
        # cancelled, and moved far away: the entry is still tied
        {"id": "s2", "status": "Cancelled", "dateStart": crm_stamp(NOW + timedelta(days=90)), "googleCalendarEventId": "e2"}]
    assert world.rows() == []


def test_contacts_are_read_only_when_an_entry_has_no_session(world):
    world.google.events = [event("e1", guests=["ana@rivera.example"])]
    world.crm.sessions = [{"id": "s1", "dateStart": crm_stamp(NOW + timedelta(days=3)), "googleCalendarEventId": "e1"}]
    assert world.rows() == []
    assert not [c for c in world.crm.calls if c[0] == "related"]


def test_a_session_already_at_that_time(world):
    world.google.events = [event("e1", guests=["paul@chamber.example"])]
    at = {"status": "Scheduled", "dateStart": crm_stamp(NOW + timedelta(days=3, minutes=30)), "partnerSessionId": "p1"}
    world.crm.sessions = [at]
    assert world.rows() == []
    for change in ({"status": "Cancelled"}, {"sessionType": "Ambassador Contact"}, {"partnerSessionId": "p2"}):
        world.crm.sessions = [{**at, **change}]
        assert world.rows(), change


def test_kept_for_ten_minutes_and_a_saved_session_ends_the_row_at_once(world, monkeypatch):
    world.google.events = [event("e1", guests=["ana@rivera.example"])]
    assert world.rows() and world.rows(fresh=False)
    assert len(world.google.asked) == 1
    world.crm.sessions = [{"id": "s1", "dateStart": crm_stamp(NOW), "googleCalendarEventId": "e1"}]
    assert world.rows(fresh=False) == []
    world.crm.sessions = []
    clock = cm.time.monotonic
    monkeypatch.setattr(cm.time, "monotonic", lambda: clock() + cm.KEEP_SECONDS)
    world.rows(fresh=False)
    assert len(world.google.asked) == 2


def test_what_is_kept_is_dropped_by_the_clock(monkeypatch):
    monkeypatch.setattr(cm, "KEEP_SECONDS", 0.01)

    async def go():
        cm._keep(("u1", 14), [one()])
        assert cm._kept
        await asyncio.sleep(0.05)
        assert not cm._kept
    asyncio.run(go())


# --- privacy -----------------------------------------------------------------------------------

@pytest.mark.parametrize("how", ["off", "unreadable", "no database", "not understood"])
def test_off_or_unreadable_asks_google_nothing(world, how):
    world.google.events = [event(guests=["ana@rivera.example"])]
    if how == "off":
        r = world.c.put("/api/portal/preferences/calendar.reminders", json={"value": {"on": False}})
        assert r.status_code == 200
    elif how == "unreadable":
        world.prefs.broken = True
    elif how == "no database":
        world.c.app.state.submission_store = None
    else:
        world.prefs.values[("u1", cm.PREFERENCE)] = "maybe"
    before = len(world.crm.calls)
    assert world.read()["items"] == []
    assert world.google.asked == [] and len(world.crm.calls) == before


def test_switching_off_forgets_what_was_kept_and_on_brings_it_back(world):
    world.google.events = [event(guests=["ana@rivera.example"])]
    assert world.rows() and cm._kept
    world.prefs.values[("u1", cm.PREFERENCE)] = {"on": False}
    assert world.rows(fresh=False) == [] and not cm._kept
    world.prefs.values[("u1", cm.PREFERENCE)] = {"on": True}
    assert world.rows(fresh=False)


def _everything(world, caplog):
    said = "\n".join(r.getMessage() + str(r.exc_info or "") for r in caplog.records)
    return said, repr((world.crm.calls, cm._kept, world.prefs.values, world.gone.rows, vars(world.c.app.state)))


def test_an_entry_that_matches_nobody_is_neither_stored_logged_nor_sent(world, caplog):
    world.google.events = [event("secretid77", SECRET, 1, [STRANGER]),
                           event("e1", "Quarter talk", 2, ["ana@rivera.example"])]
    with caplog.at_level(logging.DEBUG):
        assert len(world.rows()) == 1
    said, held = _everything(world, caplog)
    for private in ("secretid77", SECRET, "Quill", STRANGER):
        assert private not in said and private not in held
    # Of an entry that did match, the log has nothing either.
    for private in ("Quarter talk", "ana@rivera.example"):
        assert private not in said
    assert "calendar meetings: 2 entries read, 2 with no session, 1 matched" in said


def test_a_failure_logs_its_kind_and_nothing_else(world, caplog):
    world.google.fail = CalendarError(f"busy {SECRET}", kind=KIND_BUSY)
    with caplog.at_level(logging.DEBUG):
        out = world.read()
    assert out["items"] == [] and out["unavailable"] == ["calendar"]
    assert SECRET not in _everything(world, caplog)[0]
    assert "CalendarError busy" in caplog.text
    world.google.fail = None
    assert world.read(fresh=False)["unavailable"] == []     # a failure is never kept


def test_a_dismissal_keeps_the_series_alone_and_is_final(world, caplog):
    week = [event(f"abc_{n}", "Rivera Bakery", n, recurringEventId="abc") for n in (2, 9)]
    world.google.events = week
    (row,) = world.read()["items"]
    with caplog.at_level(logging.DEBUG):
        assert world.c.post(row["dismissUrl"], json={"key": row["dismiss"]}).status_code == 200
    assert world.gone.rows == {("u1", "calendar:abc"): None}
    assert "abc" not in caplog.text and "Rivera" not in caplog.text
    assert world.rows() == []
    world.google.events = week[1:]      # the next week
    assert world.rows() == []


def test_dismissals_that_cannot_be_read_show_everything(world):
    world.google.events = [event(guests=["ana@rivera.example"])]
    world.gone.broken = True
    out = world.read()
    assert len(out["items"]) == 1 and out["dismissalsUnread"] is True


# --- what cannot be read -----------------------------------------------------------------------

def test_one_application_fails_on_its_own(world):
    world.google.events = [event("e1", guests=["ana@rivera.example"]), event("e2", days=4, guests=["paul@chamber.example"])]
    world.crm.fail = {"managedPartners"}
    out = world.read()
    assert [r["name"] for r in out["items"]] == ["Rivera Bakery"] and out["unavailable"] == ["calendar"]
    assert not cm._kept
    world.crm.fail = {"sessions"}
    out = world.read()
    assert out["items"] == [] and out["unavailable"] == ["calendar"]      # never a row that may have a session


def test_an_invented_training_address_and_a_crm_without_the_fields_are_quiet(world, monkeypatch):
    monkeypatch.setattr(gcal, "_client_for_mailbox", lambda *a: {"ok": False, "sandbox": True})
    assert world.rows() == []
    world.crm.fields = {}
    assert world.rows() == [] and world.google.asked == []


# --- where it is on -----------------------------------------------------------------------------

@pytest.mark.parametrize("missing", sorted(ON))
def test_it_needs_every_switch(monkeypatch, missing):
    w = World(monkeypatch, **{missing: "false"})
    assert w.c.get(URL).status_code == 404
    home = w.c.get("/api/portal/session").json().get("home") or {}
    assert "calendarReminders" not in home
    assert "calendar" not in {t["key"] for t in reminder_rules.screen(get_settings())["types"]}
    r = w.c.get("/mysettings/api/me")
    assert r.status_code == 404 if missing == "MEMBER_SETTINGS" else r.json()["sections"].get("calendarDays") is None
    assert w.google.asked == []


def test_on_the_page_my_settings_and_the_reminders_tab_know(world):
    assert world.c.get("/api/portal/session").json()["home"]["calendarReminders"] is True
    assert world.c.get("/mysettings/api/me").json()["sections"]["calendarDays"] == 14
    (t,) = [t for t in reminder_rules.screen(get_settings())["types"] if t["key"] == "calendar"]
    assert (t["label"], t["on"], t["days"]) == ("Calendar", True, 14)


def test_the_type_off_or_a_member_of_no_team_opens_no_calendar(monkeypatch):
    text, _ = reminder_rules.change_type("", "calendar", False, "14")
    for env in ({"HOME_REMINDER_SETTINGS": text},
                {"teams": ("Marketing Admin Team",), "HOME_REMINDER_SETTINGS": ""}):
        w = World(monkeypatch, **env)
        assert w.read()["items"] == [] and w.google.asked == []
        assert w.c.get("/mysettings/api/me").json()["sections"].get("calendarDays") is None


def test_each_application_is_read_only_for_its_own_team(monkeypatch):
    w = World(monkeypatch, teams=("Partner Management Team",))
    w.google.events = [event("e1", guests=["ana@rivera.example"]), event("e2", days=4, guests=["paul@chamber.example"])]
    assert w.rows() == [("/partnersessions/record/p1", "In")]


def test_signed_out_is_refused(world):
    world.c.cookies.clear()
    assert world.c.get(URL).status_code == 401


def test_the_reminders_read_never_asks_google(world):
    world.google.events = [event(guests=["ana@rivera.example"])]
    out = world.c.get("/api/portal/home/needs").json()
    assert world.google.asked == [] and "calendar" not in {i["kind"] for i in out["items"]}


def test_system_settings_names_what_is_missing():
    from setup.readiness import FEATURES, _requirement_rows

    (feature,) = [f for f in FEATURES if f.key == "calendar_reminders"]
    rows = _requirement_rows(feature, Settings(gcal_events=True, home_v2=False))
    by = {r["label"]: (r["ok"], r["detail"]) for r in rows}
    assert by["Google Calendar events (gcal_events)"] == (True, "on")
    assert by["New home page (home_v2)"] == (False, "off: switch it on first")
    assert by["DATABASE_URL"][0] is False
