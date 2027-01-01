"""The new home page, phase 3: Needs you (HOME_V2; prds/home-page-plan.md
§ 4.2 and § 8; Doug's eight answers at the phase's first stop, 11-18-26).

Each kind's rule on its own, then the endpoint: co-mentored engagements
included, the sort, ruling 3 (no waiting-clients row for a mentor), the
threshold setting, a kind that fails on its own, the switch off, and My
Email's link that opens one conversation."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from core.espo import EspoError
from forms import info_request, volunteer
from portal import needs

ROOT = Path(__file__).resolve().parents[1]
MENTOR_TEAM = "Mentor Team"
NOW = datetime(2026, 11, 18, 15, 0, tzinfo=timezone.utc)   # a Wednesday


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _ago(days: float, now: datetime = NOW) -> str:
    return (now - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")


def _client(cid, status, last=None, assigned=None):
    return {"id": cid, "name": f"Company {cid}", "status": status,
            "lastContact": last, "assignedDate": assigned}


# --- the rules, one kind at a time -----------------------------------------------

def test_no_contact_lists_past_the_threshold_with_the_day_count():
    rows = needs.no_contact_items([
        _client("a", "Active", last=_ago(30)),
        _client("b", "Active", last=_ago(10)),
        _client("c", "Assigned", last=None, assigned=_ago(25)),
        _client("d", "Pending Acceptance", last=_ago(22)),
    ], NOW, 21)
    by = {r["name"]: r for r in rows}
    assert set(by) == {"Company a", "Company c", "Company d"}
    assert by["Company a"]["chip"] == "30 days" and by["Company a"]["tone"] == "red"
    assert by["Company a"]["reason"] == "No contact for 30 days"
    assert by["Company c"]["reason"] == "No contact since assigned 25 days ago"
    assert by["Company a"]["url"] == "/mentorsessions/record/a"
    assert by["Company a"]["target"] == "cbm-rec-mentorsessions-a"


def test_no_contact_never_lists_on_hold_and_zero_switches_it_off():
    on_hold = [_client("a", "On-Hold", last=_ago(90))]
    assert needs.no_contact_items(on_hold, NOW, 21) == []
    active = [_client("a", "Active", last=_ago(90))]
    assert needs.no_contact_items(active, NOW, 0) == []
    # Neither a last contact nor an assignment: nothing to count from.
    assert needs.no_contact_items([_client("a", "Active")], NOW, 21) == []


def test_new_lists_pending_acceptance_and_the_last_seven_days():
    rows = needs.new_items([
        _client("a", "Pending Acceptance", assigned=_ago(40)),
        _client("b", "Assigned", assigned=_ago(3)),
        _client("c", "Active", assigned=_ago(9)),
        _client("d", "On-Hold", assigned=_ago(1)),
    ], NOW)
    by = {r["name"]: r for r in rows}
    assert set(by) == {"Company a", "Company b"}
    assert by["Company a"]["reason"] == "Assigned to you, waiting for you to accept"
    assert by["Company b"]["chip"] == "New" and by["Company b"]["tone"] == "navy"


def _session(sid, eid, days, notes="", steps="", summary=""):
    return {"id": sid, "engagementId": eid, "status": "Completed", "name": f"Session {sid}",
            "dateStart": _ago(days), "sessionNotes": notes, "nextSteps": steps,
            "sessionAiSummary": summary}


NAMES = {"e1": "Company e1", "e5": "Company e5"}


def test_notes_lists_a_completed_session_with_neither_notes_nor_next_steps():
    rows = needs.session_items([
        _session("s1", "e1", 2),                                # listed
        _session("s2", "e1", 3, notes="<p>Talked cash flow</p>"),
        _session("s3", "e1", 3, steps="<p>Send the P&amp;L</p>"),
        _session("s4", "e1", 3, notes="<p>&nbsp;</p><br>"),      # empty rich text: listed
        _session("s5", "e1", 45),                               # older than 30 days
        _session("s6", "zz", 2),                                # not the member's
    ], NAMES, NOW, summary_field="sessionAiSummary")
    assert [r["key"] for r in rows] == ["notes:s1", "notes:s4"]
    assert all(r["kind"] == "notes" and r["tone"] == "amber" for r in rows)
    # The date and what is missing, never the session's title (#166).
    held = (NOW - timedelta(days=2)).strftime("%b %-d")
    assert rows[0]["reason"] == f"Session of {held}: no notes yet"
    assert rows[0]["url"] == "/mentorsessions/record/e1?tab=sessions"


def test_summary_lists_a_summary_with_empty_session_notes_for_fourteen_days():
    rows = needs.session_items([
        # The note taker filled next steps; the mentor has written nothing.
        _session("s1", "e1", 2, steps="<ul><li>x</li></ul>", summary="<p>Summary</p>"),
        _session("s2", "e1", 2, notes="<p>Mine</p>", summary="<p>Summary</p>"),
        _session("s3", "e5", 20, summary="<p>Summary</p>"),       # past 14 days
    ], NAMES, NOW, summary_field="sessionAiSummary")
    assert [(r["kind"], r["name"]) for r in rows] == [("summary", "Company e1")]
    assert rows[0]["chip"] == "Summary"


def test_without_the_summary_field_a_session_is_judged_on_notes_alone():
    rows = needs.session_items([_session("s1", "e1", 2, summary="<p>ignored</p>")],
                               NAMES, NOW, summary_field=None)
    assert [r["kind"] for r in rows] == ["notes"]


def test_email_reuses_my_emails_flag_after_one_working_day():
    conv = lambda cid, at, waiting=True: {  # noqa: E731
        "id": cid, "subject": f"Re: {cid}", "awaitingReply": waiting, "lastMessageAt": at,
        "records": [{"name": "Engagement e1", "id": "e1", "entity": "CEngagement", "slug": "mentorsessions"}]}
    rows = needs.email_items([
        conv("c1", _ago(2)),                         # Monday: listed on Wednesday
        conv("c2", _ago(0.2)),                       # today: not yet
        conv("c3", _ago(5), waiting=False),          # the member replied last
    ], NOW)
    # The record's Communications tab with the conversation open (option C).
    assert [r["url"] for r in rows] == [
        "/mentorsessions/record/e1?tab=communications&conversation=c1"]
    assert rows[0]["target"] == "cbm-rec-mentorsessions-e1"
    assert rows[0]["reason"] == "Waiting for your reply: Re: c1"
    # A Friday message waits over the weekend: not listed on Sunday.
    sunday = datetime(2026, 11, 22, 12, 0, tzinfo=timezone.utc)
    friday = (sunday - timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S")
    assert needs.email_items([conv("c4", friday)], sunday) == []
    assert len(needs.email_items([conv("c4", friday)], sunday + timedelta(days=1))) == 1


def test_an_email_on_several_records_opens_the_engagement_and_none_opens_my_email():
    partner = {"name": "Alliance", "id": "p1", "entity": "CPartnerProfile",
               "slug": "partnersessions"}
    engagement = {"name": "Engagement e1", "id": "e1", "entity": "CEngagement",
                  "slug": "mentorsessions"}
    link = needs.conversation_link("c9", [partner, engagement])
    assert link["url"] == "/mentorsessions/record/e1?tab=communications&conversation=c9"
    link = needs.conversation_link("c9", [partner])
    assert link == {"url": "/partnersessions/record/p1?tab=communications&conversation=c9",
                    "target": "cbm-rec-partnersessions-p1"}
    assert needs.conversation_link("c9", [])["url"] == "/myemail/?conversation=c9"


def test_staff_rows_come_from_the_attention_counts():
    rows = needs.staff_items([
        {"url": "/assignments/", "count": 3, "label": "Clients awaiting mentor assignment"},
        {"url": "/ops/", "count": 0, "label": "Open submissions"},
    ])
    assert len(rows) == 1
    assert rows[0]["tone"] == "purple" and rows[0]["chip"] == "Staff"
    assert rows[0]["target"] == "cbm-assignments" and rows[0]["reason"] == "3 waiting"


def test_the_order_is_by_kind_then_age_and_only_a_red_first_row_is_urgent():
    items = (needs.staff_items([{"url": "/ops/", "count": 9, "label": "Open submissions"}])
             + needs.new_items([_client("n", "Pending Acceptance")], NOW)
             + needs.no_contact_items([_client("a", "Active", last=_ago(25)),
                                       _client("b", "Active", last=_ago(40))], NOW, 21)
             + needs.session_items([_session("s1", "e1", 2)], NAMES, NOW,
                                   summary_field=None))
    rows = needs.ordered(items)
    assert [r["kind"] for r in rows] == ["nocontact", "nocontact", "notes", "new", "staff"]
    assert rows[0]["name"] == "Company b"           # the older silence first
    assert [r["urgent"] for r in rows] == [True, False, False, False, False]
    # A first row that is not red is not tinted.
    calm = needs.ordered(needs.new_items([_client("n", "Pending Acceptance")], NOW))
    assert calm[0]["urgent"] is False


# --- the endpoint ------------------------------------------------------------------

def _stamp(delta: timedelta) -> str:
    return (datetime.now(timezone.utc) + delta).strftime("%Y-%m-%d %H:%M:%S")


def _eng(eid, status, mentor="p1", **extra):
    row = {"id": eid, "name": f"Engagement {eid}", "engagementStatus": status,
           "clientOrganizationName": f"Company {eid}", "clientOrganizationId": f"a-{eid}",
           "engagementClientName": f"Client {eid}", "lastContactDate": _stamp(timedelta(days=-2)),
           "mentorProfileId": mentor, "createdAt": "2026-10-01 00:00:00",
           "engagementAssignedDate": _stamp(timedelta(days=-60))}
    row.update(extra)
    return row


PROFILE = [{"id": "p1", "name": "Joe Mentor", "mentorStatus": "Active",
            "cbmEmail": "joe@example.org", "assignedUserId": "u1", "assignedUsersIds": ["u1"]}]


class FakeClient:
    """Answers the reads the two home page endpoints make."""

    def __init__(self, owned, comentored, completed, *, fail_sessions=False, fail_all=False,
                 summary_field=True):
        self.owned, self.comentored, self.completed = owned, comentored, completed
        self.fail_sessions, self.fail_all = fail_sessions, fail_all
        self.summary_field = summary_field
        self.calls: list[str] = []

    async def list(self, entity, **kw):
        self.calls.append(f"list {entity}")
        if self.fail_all:
            raise EspoError("CRM down")
        if entity == "CMentorProfile":
            return {"list": PROFILE}
        if entity == "CSession":
            completed = any(w.get("value") == "Completed" for w in kw.get("where") or [])
            if completed and self.fail_sessions:
                raise EspoError("sessions refused")
            return {"list": self.completed if completed else []}
        if entity == "CEngagement":
            return {"list": [], "total": 4}
        return {"list": [], "total": 0}

    async def list_related(self, entity, rid, link, **kw):
        self.calls.append(f"related {link}")
        if self.fail_all:
            raise EspoError("CRM down")
        return {"list": self.owned if link == "engagements1" else self.comentored}

    async def get(self, entity, rid, **kw):
        return {"userName": "joe"}

    async def metadata(self, key):
        if key == "entityDefs.CSession.fields" and self.summary_field:
            return {"sessionAiSummary": {"type": "wysiwyg"}}
        return None


def _standard(**kw):
    owned = [
        _eng("e1", "Active", lastContactDate=_stamp(timedelta(days=-30))),
        _eng("e2", "Pending Acceptance"),
        _eng("e4", "On-Hold", lastContactDate=_stamp(timedelta(days=-90))),
    ]
    comentored = [_eng("e5", "Assigned", mentor="p9", lastContactDate=None,
                       engagementAssignedDate=_stamp(timedelta(days=-25)))]
    completed = [
        {"id": "s1", "engagementId": "e5", "status": "Completed", "name": "Kick-off",
         "dateStart": _stamp(timedelta(days=-3)), "sessionNotes": "", "nextSteps": ""},
        {"id": "s9", "engagementId": "zz", "status": "Completed", "name": "Not mine",
         "dateStart": _stamp(timedelta(days=-3)), "sessionNotes": "", "nextSteps": ""},
    ]
    return FakeClient(owned, comentored, completed, **kw)


def _app(monkeypatch, **env):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    return create_app([info_request.SPEC, volunteer.SPEC])


def _sign_in(monkeypatch, c, client, teams=(MENTOR_TEAM,)):
    user = {"userId": "u1", "userName": "joe", "name": "Joe Mentor", "token": "tok",
            "isAdmin": False, "teams": list(teams), "roles": []}

    async def fake_auth(settings, username, password, *, gate=True, **kwargs):
        return user

    async def fake_refresh(settings, session_user):
        return dict(session_user)

    monkeypatch.setattr("portal.router.authenticate", fake_auth)
    monkeypatch.setattr("portal.router.refresh_membership", fake_refresh)
    monkeypatch.setattr("portal.router.client_for", lambda settings, u: client)
    c.post("/api/portal/login", json={"username": "joe", "password": "x"})


def _needs(monkeypatch, client, teams=(MENTOR_TEAM,), **env):
    with TestClient(_app(monkeypatch, HOME_V2="true", **env)) as c:
        _sign_in(monkeypatch, c, client, teams)
        r = c.get("/api/portal/home/needs")
    assert r.status_code == 200, r.text
    return r.json()


def test_off_the_endpoint_is_not_there(monkeypatch):
    with TestClient(_app(monkeypatch)) as c:
        _sign_in(monkeypatch, c, _standard())
        assert c.get("/api/portal/home/needs").status_code == 404


def test_signed_out_is_refused(monkeypatch):
    with TestClient(_app(monkeypatch, HOME_V2="true")) as c:
        assert c.get("/api/portal/home/needs").status_code == 401


def test_a_mentor_sees_owned_and_co_mentored_rows_sorted(monkeypatch):
    data = _needs(monkeypatch, _standard())
    got = [(i["kind"], i["name"]) for i in data["items"]]
    assert got == [
        ("nocontact", "Company e1"),        # 30 days, owned
        ("nocontact", "Company e5"),        # 25 days since assigned, co-mentored
        ("notes", "Company e5"),            # the co-mentored session; "zz" is not theirs
        ("new", "Company e2"),              # Pending Acceptance
    ]
    assert data["items"][0]["urgent"] is True
    # On-Hold e4 is silent for 90 days and still not listed (answer 6).
    assert "Company e4" not in str(data)
    assert data["unavailable"] == []


def test_ruling_3_a_mentor_never_gets_the_waiting_clients_row(monkeypatch):
    data = _needs(monkeypatch, _standard())
    assert not [i for i in data["items"] if i["kind"] == "staff"]


def test_client_administration_staff_get_it_beside_their_mentoring_rows(monkeypatch):
    data = _needs(monkeypatch, _standard(),
                  teams=(MENTOR_TEAM, "Client Administration Team"))
    staff = [i for i in data["items"] if i["kind"] == "staff"]
    assert [(s["name"], s["reason"]) for s in staff] == [
        ("Clients awaiting mentor assignment", "4 waiting")]
    assert data["items"][-1]["kind"] == "staff"      # after every mentoring row


def test_a_staff_member_alone_gets_staff_rows_only(monkeypatch):
    client = _standard()
    data = _needs(monkeypatch, client, teams=("Client Administration Team",))
    assert {i["kind"] for i in data["items"]} == {"staff"}
    assert "related engagements1" not in client.calls


def test_the_threshold_is_a_setting_read_per_request(monkeypatch):
    from core.settings_registry import SETTINGS

    spec = next(s for s in SETTINGS if s.key == "home_no_contact_days")
    assert spec.kind == "int" and spec.unit == "days"
    assert get_settings().home_no_contact_days == 21
    data = _needs(monkeypatch, _standard(), HOME_NO_CONTACT_DAYS="40")
    assert not [i for i in data["items"] if i["kind"] == "nocontact"]
    data = _needs(monkeypatch, _standard(), HOME_NO_CONTACT_DAYS="1")
    names = {i["name"] for i in data["items"] if i["kind"] == "nocontact"}
    assert names == {"Company e1", "Company e2", "Company e5"}


def test_a_kind_that_fails_is_left_out_and_named(monkeypatch):
    data = _needs(monkeypatch, _standard(fail_sessions=True))
    assert data["unavailable"] == ["sessions"]
    assert {i["kind"] for i in data["items"]} == {"nocontact", "new"}


def test_a_failing_crm_never_fails_the_endpoint(monkeypatch):
    data = _needs(monkeypatch, _standard(fail_all=True),
                  teams=(MENTOR_TEAM, "Client Administration Team"))
    assert data["items"] == []
    assert "clients" in data["unavailable"]


def test_the_two_reads_share_one_engagement_read(monkeypatch):
    client = _standard()
    with TestClient(_app(monkeypatch, HOME_V2="true")) as c:
        _sign_in(monkeypatch, c, client)
        assert c.get("/api/portal/home/mentoring").status_code == 200
        assert c.get("/api/portal/home/needs").status_code == 200
    assert client.calls.count("related engagements1") == 1


def test_a_member_coming_back_gets_a_fresh_read_and_the_next_one_shares_it(monkeypatch):
    """Report 17B69304 (#169): a decline made seconds after the page opened."""
    client = _standard()
    with TestClient(_app(monkeypatch, HOME_V2="true")) as c:
        _sign_in(monkeypatch, c, client)
        assert c.get("/api/portal/home/mentoring").status_code == 200
        assert c.get("/api/portal/home/mentoring?fresh=1").status_code == 200
        assert client.calls.count("related engagements1") == 2
        assert c.get("/api/portal/home/needs").status_code == 200
    assert client.calls.count("related engagements1") == 2


def test_email_rows_and_the_unread_count_come_from_one_inbox_run(monkeypatch):
    runs = []

    async def fake_inbox(settings, client, store, user):
        runs.append(1)
        return {"profileFound": True, "conversations": [
            {"id": "c1", "subject": "Pricing", "awaitingReply": True, "unread": True,
             "lastMessageAt": _stamp(timedelta(days=-4)),
             "records": [{"name": "Engagement e1", "id": "e1", "entity": "CEngagement", "slug": "mentorsessions"}]},
            {"id": "c2", "subject": "Thanks", "awaitingReply": False, "unread": True,
             "lastMessageAt": _stamp(timedelta(days=-1)), "records": []},
        ]}

    monkeypatch.setattr("myemail.service.build_inbox", fake_inbox)
    monkeypatch.setattr("comms.service.get_store", lambda settings: object())
    data = _needs(monkeypatch, _standard(), GMAIL_SYNC="true")
    email = [i for i in data["items"] if i["kind"] == "email"]
    assert [e["url"] for e in email] == [
        "/mentorsessions/record/e1?tab=communications&conversation=c1"]
    assert data["unreadTotal"] == 2
    assert runs == [1]


def test_without_the_email_integration_there_are_no_email_rows(monkeypatch):
    data = _needs(monkeypatch, _standard())
    assert data["unreadTotal"] is None
    assert not [i for i in data["items"] if i["kind"] == "email"]


# --- the pages -----------------------------------------------------------------------

def test_the_page_fills_needs_you_and_the_greeting():
    js = (ROOT / "portal/frontend/home.js").read_text()
    assert "/api/portal/home/needs" in js
    assert "CBMBusy.loading(body, read)" in js
    # The panel is called Reminders (Doug, 12-02-26), and so is the count.
    assert 'title: "Reminders"' in js
    assert '" reminders"' in js and '" reminder"' in js
    assert "Needs you" not in js.split("// ---", 1)[1].replace("(was Needs you;", "")
    assert "cbm-row--urgent" in js and "cbm-kind-chip cbm-tone--" in js
    # The counts move off the bar while Needs you holds them, and come back
    # when its read fails.
    app = (ROOT / "portal/frontend/app.js").read_text()
    v2 = app[app.index("function renderHomeV2"):app.index("function renderHome(")]
    assert "badgesFallback" in v2 and "badge: badgeTile" in v2
    assert "badgesFallback()" in js


def test_the_record_page_opens_a_linked_conversation_once():
    js = (ROOT / "sessions/frontend/app.js").read_text()
    assert "openLinkedConversation(wantTab);" in js
    assert 'get("conversation")' in js and "linkedConversationDone = true" in js


def test_my_emails_reply_there_button_opens_the_conversation_on_the_record():
    js = (ROOT / "myemail/frontend/app.js").read_text()
    assert '"?tab=communications&conversation=" + encodeURIComponent(row.id)' in js
    assert '"cbm-rec-" + rec.slug + "-" + rec.id' in js


def test_a_click_anywhere_on_a_needs_you_row_opens_it_once():
    js = (ROOT / "portal/frontend/home.js").read_text()
    row = js[js.index("function needRow"):js.index("function fillNeeds")]
    assert 'li.addEventListener("click"' in row
    assert row.count("now - lastOpen < 800") == 2       # the row and the name share one guard


def test_my_emails_record_name_is_a_label_so_the_row_opens_the_email():
    js = (ROOT / "myemail/frontend/app.js").read_text()
    rows = js[js.index("visible.forEach(function (r) {"):js.index("var c2 = ")]
    assert 'createElement("a")' not in rows and 'createElement("span")' in rows


def test_my_email_opens_one_conversation_from_a_link():
    js = (ROOT / "myemail/frontend/app.js").read_text()
    assert 'URLSearchParams(location.search).get("conversation")' in js
    assert "openLinkedConversation();" in js
    # Signing in on the way keeps the link.
    assert '"/myemail/" + location.search' in js


# --- training phase 3: the Course kind (TR6, prds/training-app-plan.md § 5.3) ------------

def test_course_rows_are_worded_and_open_the_course_page():
    rows = needs.course_items([
        {"id": "small", "title": "A small course", "minutes": 20, "revision": "1.0",
         "url": "/courses/small", "reminder": {"due": True, "again": False, "change": ""}},
        {"id": "big", "title": "A big course", "minutes": 0, "revision": "2.0",
         "url": "/courses/big", "reminder": {"due": True, "again": True, "change": "Step 1.2 rewritten."}},
    ])
    by = {r["name"]: r for r in rows}
    small = by["Course due: A small course"]
    assert (small["kind"], small["tone"], small["chip"]) == ("course", "green", "Course")
    assert small["reason"] == "About 20 minutes"
    assert (small["url"], small["target"]) == ("/courses/small", "cbm-course-small")
    assert by["Course due: A big course"]["reason"] == "Due again, revision 2.0: Step 1.2 rewritten."


def test_course_rows_come_after_every_mentoring_and_staff_row():
    course = needs.course_items([{"id": "c", "title": "T", "minutes": 5, "revision": "1.0",
                                  "url": "/courses/c", "reminder": {"due": True}}])
    staff = needs.staff_items([{"label": "Queue", "count": 9, "url": "/ops/"}])
    new = needs.new_items([_client("a", "Pending Acceptance")], NOW)
    got = [r["kind"] for r in needs.ordered(course + staff + new)]
    assert got == ["new", "staff", "course"]


def _courses_on(monkeypatch, tmp_path, apps="mentorsessions"):
    from courses import service as course_service
    from courses import store as store_mod
    from courses.catalog import discover
    from tests.courses_fakes import MemoryCourseStore
    from tests.test_courses import _write_course

    _write_course(tmp_path, cid="small", apps=apps)
    _write_course(tmp_path, cid="other", apps="assignments")
    found = discover(tmp_path)
    monkeypatch.setattr(course_service, "catalog", lambda: found)
    store = MemoryCourseStore()
    store_mod.use(store)
    return store


def test_a_due_course_is_a_row_and_dismissing_clears_it(monkeypatch, tmp_path):
    import asyncio

    from courses import store as store_mod

    store = _courses_on(monkeypatch, tmp_path)
    try:
        data = _needs(monkeypatch, _standard(), TRAINING_COURSES="true")
        course = [i for i in data["items"] if i["kind"] == "course"]
        # Only the course of an application Joe can open (Client Management).
        assert [c["name"] for c in course] == ["Course due: A small course"]
        assert data["items"][-1]["kind"] == "course"

        asyncio.run(store.dismiss("u1", "small", 1))
        data = _needs(monkeypatch, _standard(), TRAINING_COURSES="true")
        assert not [i for i in data["items"] if i["kind"] == "course"]
    finally:
        store_mod.use(None)


def test_a_completed_course_is_not_a_row(monkeypatch, tmp_path):
    import asyncio

    from courses import store as store_mod

    store = _courses_on(monkeypatch, tmp_path)
    try:
        asyncio.run(store.complete("u1", "Joe Mentor", "small", "1.0", {}))
        data = _needs(monkeypatch, _standard(), TRAINING_COURSES="true")
        assert not [i for i in data["items"] if i["kind"] == "course"]
    finally:
        store_mod.use(None)


def test_with_training_off_there_are_no_course_rows(monkeypatch, tmp_path):
    from courses import store as store_mod

    _courses_on(monkeypatch, tmp_path)
    try:
        data = _needs(monkeypatch, _standard(), TRAINING_COURSES="false")
        assert not [i for i in data["items"] if i["kind"] == "course"]
    finally:
        store_mod.use(None)


def test_no_script_looks_for_a_panel_title_by_the_old_label_class():
    """v0.370.0 moved panel titles from .cbm-label to .cbm-panel__title, and
    one querySelector(".cbm-label") left behind found nothing, threw, and
    stopped every home page panel loading (v0.370.1). A title is found by
    its own class."""
    for path in ("portal/frontend/home.js", "portal/frontend/app.js", "news/frontend/app.js"):
        js = (ROOT / path).read_text()
        assert 'querySelector(".cbm-label")' not in js, path
    js = (ROOT / "portal/frontend/home.js").read_text()
    assert 'frames.news.querySelector(".cbm-panel__title")' in js


def test_the_page_is_two_columns_with_today_first_on_a_narrow_screen():
    """Doug's option A, 12-02-26 (plan § 4.1): the work in a main column,
    My Events (was Today) and Chapter Events (was Upcoming events) in a side
    column; on a narrow screen the columns stack with My Events first. The
    public pages left the side column for the header bar (Doug, 12-13-26).
    Reminders shows its count, and is one column (Doug, 12-23-26, #166)."""
    js = (ROOT / "portal/frontend/home.js").read_text()
    css = (ROOT / "portal/frontend/home.css").read_text()
    for key, col in (("news", "main"), ("today", "today"), ("needs", "main"),
                     ("clients", "main"), ("chapter", "main"), ("events", "rail"),
                     ("analytics", "main")):
        assert f'{{ key: "{key}", title: ' in js
        line = js[js.index(f'{{ key: "{key}", title: '):].split("\n", 1)[0]
        assert f'col: "{col}"' in line, key
    assert '{ key: "pages"' not in js
    assert "home2__pair" not in js and "home2__pair" not in css
    assert 'grid-template-areas: "main today" "main rail";' in css
    assert 'grid-template-areas: "today" "main" "rail";' in css
    assert "home2__needs--two" not in js + css and "home2__needscount" in js


def test_the_bar_folds_the_marketing_applications_into_one_menu():
    """Doug, 12-02-26: the marketing applications sit under one "Marketing"
    menu, sorted by title, when the member has two or more (Analytics joined
    them 12-13-26; the rule itself is run in test_home_header_options.py);
    Log an activity left the greeting row for the member's menu (Doug,
    12-13-26); the dashboard's own Analytics heading is left out of the
    panel; and the events list's fold button honours its hidden attribute."""
    js = (ROOT / "portal/frontend/home.js").read_text()
    css = (ROOT / "portal/frontend/home.css").read_text()
    styles = (ROOT / "portal/frontend/styles.css").read_text()
    for url in ("/ambassador/review/", "/news/", "/events/",
                "/campaigns/", "/ops/", "/analytics/"):
        assert f'"{url}"' in js[js.index("MARKETING_URLS = "):js.index("var SYSADMIN_URLS")]
    assert '{ title: "Marketing", id: "home2Marketing", urls: MARKETING_URLS, last: false }' in js
    assert "x.title.localeCompare(y.title)" in js and "mine.length < 2" in js
    assert "home2__ambassador" not in js and "home2__ambassador" not in css
    assert '#analyticsSection > .portal__anahead { display: none; }' in css
    assert ".portal__fold[hidden] { display: none; }" in styles


def test_the_bar_stays_on_one_row():
    """Doug, option B, 12-02-26: the applications that do not fit move into a
    More menu at the end of the row, re-measured on resize and on a new text
    size; the member's own things (CRM, documentation, text size, Sign out)
    sit in one menu under their name."""
    js = (ROOT / "portal/frontend/home.js").read_text()
    css = (ROOT / "portal/frontend/home.css").read_text()
    assert 'dropShell("More", "home2More")' in js
    assert "new ResizeObserver(function () { state.fitNav(); })" in js
    assert "setTimeout(function () { if (state.fitNav) state.fitNav(); }, 0);" in js
    assert "state.barObserver.disconnect()" in js
    assert 'dropShell(data.user.name || data.user.userName, "home2Account")' in js
    assert "flex: 1 1 0;" in css
    # The bar itself never wraps: its row of applications does the fitting.
    assert re.search(r"\.home2__bar \{[^}]*flex-wrap: nowrap;", css)


def test_directories_is_locked_and_client_management_moves_last():
    """Doug, 12-03-26: Directories stays at the end of the row after More and
    never moves under it; Client Management is first, so it moves last."""
    js = (ROOT / "portal/frontend/home.js").read_text()
    fit = js.index("state.fitNav = items.length ? priorityNav(nav, items, all.wrap)")
    assert js.index("nav.appendChild(directoriesMenu(dirs))") > fit
    # Directories is never one of the entries More may take; it is named as
    # a group only in the narrow window's Applications drop-down.
    assert js.count('group: "Directories"') == 1
    assert 'listInto(menu, { group: "Directories", entries: dirs }, all.shut)' in js
    assert 'indexOf("/mentorsessions/")' in js and "apps.unshift(apps.splice(cmAt, 1)[0])" in js


# --- Overdue (HOME_OVERDUE_SESSIONS; Doug's four answers, 12-07-26) -----------------

def _sched(sid, rid, start_days, *, minutes=None, name=None, kind=None):
    start = NOW - timedelta(days=start_days)
    s = {"id": sid, "recordId": rid, "status": "Scheduled", "name": name or f"Session {sid}",
         "dateStart": start.strftime("%Y-%m-%d %H:%M:%S"), "dateEnd": None}
    if minutes is not None:
        s["dateEnd"] = (start + timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M:%S")
    if kind:
        s["sessionType"] = kind
    return s


RECORDS = {"e1": {"name": "Company e1", "slug": "mentorsessions"},
           "p1": {"name": "Alliance", "slug": "partnersessions"},
           "f1": {"name": "Foundation", "slug": "sponsorsessions"}}


def test_overdue_starts_once_the_end_time_has_passed():
    hour = 1 / 24
    rows = needs.overdue_items([
        _sched("s1", "e1", 2 * hour, minutes=60),     # ended an hour ago: listed
        _sched("s2", "e1", 0.5 * hour, minutes=60),   # still under way: not yet
        _sched("s3", "e1", 0.5 * hour),               # no end, 30 minutes in: not yet
        _sched("s4", "e1", 2 * hour),                 # no end, 2 hours ago: listed
    ], RECORDS, NOW)
    assert [r["key"].split(":")[1] for r in rows] == ["s1", "s4"]
    assert all(r["kind"] == "overdue" and r["tone"] == "amber" and r["chip"] == "Overdue"
               for r in rows)
    held = (NOW - timedelta(hours=2)).strftime("%b %-d")
    assert rows[0]["reason"] == f"Session of {held}: still marked Scheduled"


def test_overdue_has_no_look_back_limit_and_names_an_earlier_year():
    rows = needs.overdue_items([_sched("s1", "e1", 400, minutes=60)], RECORDS, NOW)
    assert len(rows) == 1
    held = (NOW - timedelta(days=400)).strftime("%b %-d, 2025")
    assert rows[0]["reason"] == f"Session of {held}: still marked Scheduled"
    rows = needs.overdue_items([_sched("s2", "e1", 40, minutes=60)], RECORDS, NOW)
    assert "2026" not in rows[0]["reason"]          # this year: month and day only


def test_an_overdue_session_more_than_90_days_old_shows_its_year():
    """#167: also in the current year, so a wrong year is easy to see."""
    def reason(days):
        [row] = needs.overdue_items([_sched("s1", "e1", days, minutes=60)], RECORDS, NOW)
        return row["reason"]
    day = lambda n, form: (NOW - timedelta(days=n)).strftime(form)  # noqa: E731
    assert reason(91) == f"Session of {day(91, '%b %-d, 2026')}: still marked Scheduled"
    assert reason(90) == f"Session of {day(90, '%b %-d')}: still marked Scheduled"
    assert reason(318) == "Session of Jan 4, 2026: still marked Scheduled"
    # The other rows that name a session's day keep the year rule of #166.
    [notes] = needs.session_items([_session("s1", "e1", 120)], NAMES, NOW,
                                  summary_field=None, notes_days=365)
    assert "2026" not in notes["reason"]


def test_overdue_opens_each_applications_sessions_tab():
    rows = needs.overdue_items([_sched("a", "e1", 3), _sched("b", "p1", 3),
                                _sched("c", "f1", 3)], RECORDS, NOW)
    assert {(r["name"], r["url"], r["target"]) for r in rows} == {
        ("Company e1", "/mentorsessions/record/e1?tab=sessions", "cbm-rec-mentorsessions-e1"),
        ("Alliance", "/partnersessions/record/p1?tab=sessions", "cbm-rec-partnersessions-p1"),
        ("Foundation", "/sponsorsessions/record/f1?tab=sessions", "cbm-rec-sponsorsessions-f1"),
    }


def test_overdue_leaves_out_other_statuses_ambassadors_and_other_records():
    done = {**_sched("s1", "e1", 3), "status": "Completed"}
    amb = _sched("s2", "e1", 3, kind="Ambassador Contact")
    other = _sched("s3", "zz", 3)
    assert needs.overdue_items([done, amb, other], RECORDS, NOW) == []


def test_overdue_ranks_after_no_contact_and_before_notes():
    items = (needs.session_items([_session("n1", "e1", 2)], NAMES, NOW, summary_field=None)
             + needs.overdue_items([_sched("o1", "e1", 3)], RECORDS, NOW)
             + needs.no_contact_items([_client("a", "Active", last=_ago(25))], NOW, 21))
    assert [r["kind"] for r in needs.ordered(items)] == ["nocontact", "overdue", "notes"]


class OverdueClient(FakeClient):
    """Adds the Overdue reads: Scheduled sessions per application, and the
    partner and funder records the profile manages and co-manages."""

    def __init__(self, scheduled, *, managed=None, fail_partner=False, no_comanaged=False,
                 **kw):
        super().__init__(*_standard_rows(), **kw)
        self.scheduled = scheduled
        self.managed = managed or {}
        self.fail_partner, self.no_comanaged = fail_partner, no_comanaged
        self.wheres: list[list[dict]] = []

    async def list(self, entity, **kw):
        if entity == "CSession" and any(w.get("value") == "Scheduled"
                                        for w in kw.get("where") or []):
            self.calls.append("list CSession scheduled")
            self.wheres.append(kw["where"])
            ids = next(w["value"] for w in kw["where"] if w["type"] == "in")
            fk = next(w["attribute"] for w in kw["where"] if w["type"] == "in")
            if fk == "partnerSessionId" and self.fail_partner:
                raise EspoError("partner sessions refused")
            return {"list": [s for s in self.scheduled if s.get(fk) in ids]}
        return await super().list(entity, **kw)

    async def list_related(self, entity, rid, link, **kw):
        if link in ("managedPartners", "comanagedPartners", "managedSponsors",
                    "comanagedSponsors"):
            self.calls.append(f"related {link}")
            if self.no_comanaged and link.startswith("comanaged"):
                raise EspoError("no such link")
            return {"list": self.managed.get(link, [])}
        return await super().list_related(entity, rid, link, **kw)


def _standard_rows():
    base = _standard()
    return base.owned, base.comentored, base.completed


def _past(days, fk, rid, sid, kind=None):
    s = {"id": sid, "status": "Scheduled", "name": f"Meeting {sid}", fk: rid,
         "dateStart": _stamp(timedelta(days=-days)), "dateEnd": None}
    if kind:
        s["sessionType"] = kind
    return s


SCHEDULED = [
    _past(3, "engagementId", "e4", "s1"),          # On-Hold engagement: still listed
    _past(2, "engagementId", "e5", "s2"),          # co-mentored
    _past(4, "partnerSessionId", "p1", "s3"),
    _past(5, "partnerSessionId", "p2", "s4"),      # co-managed partner
    _past(6, "sponsorProfileId", "f1", "s5"),
    _past(1, "partnerSessionId", "p9", "s6"),      # a partner the member does not manage
]
MANAGED = {"managedPartners": [{"id": "p1", "name": "Alliance"}],
           "comanagedPartners": [{"id": "p2", "name": "Chamber"}],
           "managedSponsors": [{"id": "f1", "name": "Foundation"}]}
ALL_TEAMS = (MENTOR_TEAM, "Partner Management Team", "Sponsor Management Team")


def _said(days):
    """The reason of a session that started this many days ago (#166)."""
    return needs.overdue_items([_past(days, "recordId", "r", "s")], {"r": {"name": "R", "slug": "x"}},
                               datetime.now(timezone.utc))[0]["reason"]


def _overdue_rows(data):
    return [(i["name"], i["reason"]) for i in data["items"]
            if i["kind"] == "overdue"]


def test_off_no_overdue_rows_and_no_read(monkeypatch):
    client = OverdueClient(SCHEDULED, managed=MANAGED)
    data = _needs(monkeypatch, client, teams=ALL_TEAMS)
    assert _overdue_rows(data) == []
    assert "list CSession scheduled" not in client.calls


def test_on_every_application_the_member_manages_oldest_first(monkeypatch):
    client = OverdueClient(SCHEDULED, managed=MANAGED)
    data = _needs(monkeypatch, client, teams=ALL_TEAMS, HOME_OVERDUE_SESSIONS="true")
    assert _overdue_rows(data) == [
        ("Foundation", _said(6)),
        ("Chamber", _said(5)),
        ("Alliance", _said(4)),
        ("Company e4", _said(3)),
        ("Company e5", _said(2)),
    ]
    assert data["unavailable"] == []
    # Each read is limited to the member's own records and to Scheduled
    # sessions that have started.
    for where in client.wheres:
        assert {"type": "equals", "attribute": "status", "value": "Scheduled"} in where
        assert any(w["type"] == "before" and w["attribute"] == "dateStart" for w in where)


def test_each_application_only_for_its_own_team(monkeypatch):
    client = OverdueClient(SCHEDULED, managed=MANAGED)
    data = _needs(monkeypatch, client, teams=("Partner Management Team",),
                  HOME_OVERDUE_SESSIONS="true")
    assert _overdue_rows(data) == [("Chamber", _said(5)), ("Alliance", _said(4))]
    assert "related managedSponsors" not in client.calls
    assert "related engagements1" not in client.calls


def test_a_crm_without_the_co_managed_link_still_lists_the_managed(monkeypatch):
    client = OverdueClient(SCHEDULED, managed=MANAGED, no_comanaged=True)
    data = _needs(monkeypatch, client, teams=("Partner Management Team",),
                  HOME_OVERDUE_SESSIONS="true")
    assert _overdue_rows(data) == [("Alliance", _said(4))]
    assert data["unavailable"] == []


def test_one_failing_application_is_named_and_the_others_still_list(monkeypatch):
    client = OverdueClient(SCHEDULED, managed=MANAGED, fail_partner=True)
    data = _needs(monkeypatch, client, teams=ALL_TEAMS, HOME_OVERDUE_SESSIONS="true")
    assert data["unavailable"] == ["overdue-partnersessions"]
    assert {n for n, _ in _overdue_rows(data)} == {"Foundation", "Company e4", "Company e5"}


def test_the_switch_is_on_system_settings():
    from core.settings_registry import SETTINGS

    spec = next(s for s in SETTINGS if s.key == "home_overdue_sessions")
    assert spec.kind == "bool" and not spec.restart
    assert get_settings().home_overdue_sessions is False


# --- the row limit per kind (Doug's option C, 12-07-26; #109) -------------------

_LIMIT_HARNESS = r"""
function E(tag) {
  this.tag = tag; this.className = ""; this.textContent = ""; this.children = [];
  this.hidden = false; this.attrs = {}; this.parent = null; this.on = {};
}
E.prototype.appendChild = function (c) { c.parent = this; this.children.push(c); return c; };
E.prototype.insertBefore = function (c, ref) {
  c.parent = this; var i = ref ? this.children.indexOf(ref) : -1;
  if (i < 0) this.children.push(c); else this.children.splice(i, 0, c); return c;
};
Object.defineProperty(E.prototype, "nextSibling", { get: function () {
  var s = this.parent.children; return s[s.indexOf(this) + 1] || null; } });
E.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); };
E.prototype.getAttribute = function (k) { return k in this.attrs ? this.attrs[k] : null; };
E.prototype.addEventListener = function (t, f) { this.on[t] = f; };
E.prototype.click = function () { this.on.click({ target: this }); };
E.prototype.closest = function () { return null; };
E.prototype.querySelector = function () { return null; };
function el(tag, cls, text) { var e = new E(tag); if (cls) e.className = cls;
  if (text !== undefined && text !== null) e.textContent = text; return e; }
function clearBody(b) { b.children = []; }
function note(b, t) { b.appendChild(el("p", "", t)); }
var state = { hooks: { openWindow: function () {} } };
"""


def _run_fill_needs(items):
    """Run home.js's own needRow / needMore / fillNeeds under node with a
    small stand-in for the page, and return what the panel shows."""
    import json
    import shutil
    import subprocess
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    js = (ROOT / "portal/frontend/home.js").read_text()
    code = js[js.index("  function needRow(it)"):js.index("  function loadNeeds(")]
    script = _LIMIT_HARNESS + code + r"""
var body = el("div");
var n = fillNeeds(body, { items: ITEMS });
function show(ul) { return ul.children.map(function (li) {
  if (li.className.indexOf("home2__more") >= 0) return "[" + li.children[0].children[0].textContent + "]";
  return (li.hidden ? "-" : "+") + li.children[1].children[0].textContent; }); }
var out = { count: n, lists: body.children.map(show) };
var more = body.children[0].children.filter(function (li) {
  return li.className.indexOf("home2__more") >= 0; });
if (more.length) {
  var b = more[0].children[0];
  out.button = { tag: b.tag, cls: b.className, type: b.type, arrow: b.children[1].className };
  b.click(); out.opened = show(body.children[0]); out.openWord = b.children[0].textContent;
  b.click(); out.closed = show(body.children[0]); out.closeWord = b.children[0].textContent;
}
console.log(JSON.stringify(out));
""".replace("ITEMS", json.dumps(items))
    res = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


def _it(kind, name):
    return {"kind": kind, "tone": "amber", "chip": kind, "name": name, "reason": "r",
            "url": "/x", "target": None}


def test_each_kind_shows_three_rows_then_a_button_for_the_rest():
    """Eight overdue rows become three and "Show 5 more overdue sessions";
    pressed, all eight show and it reads "Show fewer overdue sessions"; pressed again, back
    to three. A kind of three or fewer has no button. The count is full."""
    items = ([_it("nocontact", f"N{i}") for i in range(2)]
             + [_it("overdue", f"O{i}") for i in range(8)]
             + [_it("notes", f"T{i}") for i in range(4)])
    out = _run_fill_needs(items)
    assert out["count"] == 14
    assert out["lists"] == [["+N0", "+N1", "+O0", "+O1", "+O2", "-O3", "-O4", "-O5", "-O6",
                             "-O7", "[Show 5 more overdue sessions]", "+T0", "+T1", "+T2",
                             "-T3", "[Show 1 more session without notes]"]]
    assert out["button"] == {"tag": "button", "cls": "home2__morebtn", "type": "button",
                             "arrow": "home2__morearrow"}
    assert out["openWord"] == "Show fewer overdue sessions"
    assert out["opened"][2:11] == ["+O0", "+O1", "+O2", "+O3", "+O4", "+O5", "+O6", "+O7",
                                   "[Show fewer overdue sessions]"]
    assert out["opened"][-2] == "-T3"                  # only that kind opens
    assert out["closed"] == out["lists"][0]
    assert out["closeWord"] == "Show 5 more overdue sessions"


def test_staff_and_course_rows_are_never_limited():
    items = [_it("staff", f"S{i}") for i in range(5)] + [_it("course", "C0")]
    out = _run_fill_needs(items)
    assert out["lists"] == [["+S0", "+S1", "+S2", "+S3", "+S4", "+C0"]]
    assert "button" not in out


def test_the_limit_words_every_limited_kind_and_hidden_rows_really_hide():
    js = (ROOT / "portal/frontend/home.js").read_text()
    css = (ROOT / "portal/frontend/home.css").read_text()
    assert "var NEED_LIMIT = 3;" in js
    for kind in ("nocontact", "contact", "partner", "funder", "overdue", "notes", "email", "summary", "new", "reportq", "report",
                 "declined", "feedback", "calendar", "review", "reviewed", "wording"):
        assert kind in js[js.index("var NEED_MORE_WORDS"):js.index("function needMore")]
    assert set(needs.RANK) == {"nocontact", "contact", "partner", "funder", "overdue", "notes", "email", "summary", "new",
                               "staff", "course", "reportq", "report",  # report kinds: central services phase 5
                               # Call campaigns (ruling R6, 12-13-26): limited like the
                               # others; the page's own words for the kind ("call
                               # campaigns") come with the page change, phase 2.
                               "calls",
                               # A declined assignment waiting for staff (ruling D6, 12-13-26).
                               "declined",
                               # A client's answer the mentor has not opened (ruling FS7, 12-14-26).
                               "feedback",
                               # A calendar meeting with no session (#178).
                               "calendar",
                               # A draft email template to review, and one's own once decided (#179).
                               "review", "reviewed", "wording"}
    # .cbm-row is display:flex, which beats a bare [hidden] attribute.
    assert ".home2__need[hidden] { display: none; }" in css
    assert "localStorage" not in js[js.index("function needMore"):js.index("function fillNeeds")]
