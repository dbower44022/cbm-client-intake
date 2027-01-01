"""The home page's two analytics panels (Doug's rulings R1 to R10, 12-13-26).

My Analytics: the member's own figures, drawn by the engine from the "My
home page" dashboard, a location of its own with one dashboard. Chapter
Analytics: the engine's home page, seen by every member on the new home page.
"Where you're needed" is a Reminder. Where Analytics is off, the hand-written
At the chapter read stays.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

import analytics  # noqa: F401 — registers the metrics and the starter pages
from analytics import home
from analytics.registry import (
    HOME_SCOPE,
    PAGE_REGISTRY,
    SHAPE_ROWS,
    RecordRef,
    get_metric,
    get_page,
    metric_fits_scope,
)
from analytics.service import build_time_range, render_page
from analytics.store import MemoryAnalyticsStore
from core.config import get_settings
from core.espo import EspoError
from core.session_kinds import AMBASSADOR_SESSION_TYPE
from portal import needs
from tests.test_home_chapter import MENTOR_TEAM, OrgClient, _app, _eng, _sign_in
from tests.where_match import where_rows


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


NOW = datetime(2026, 6, 15, 12, 0, tzinfo=timezone.utc)


def _s(sid, eid, start, hours=1.0, status="Completed", kind=None):
    begin = datetime.strptime(start, "%Y-%m-%d")
    end = begin + timedelta(hours=hours)
    return {"id": sid, "engagementId": eid, "status": status, "sessionType": kind,
            "dateStart": begin.strftime("%Y-%m-%d 14:00:00"),
            "dateEnd": (end + timedelta(hours=14)).strftime("%Y-%m-%d %H:%M:%S")}


#: p1 owns e1 (Active) and e2 (Completed), and co-mentors e3 (Assigned). e9 is
#: someone else's.
OWNED = [{"id": "e1", "engagementStatus": "Active"}, {"id": "e2", "engagementStatus": "Completed"}]
CO = [{"id": "e3", "engagementStatus": "Assigned"}]
SESSIONS = [
    _s("s1", "e1", "2026-03-01", 1),
    _s("s2", "e1", "2025-03-01", 2),                                  # an earlier year
    _s("s3", "e3", "2026-04-01", 1.5),                                # co-mentored: counts
    _s("s4", "e1", "2026-05-01", 1, kind=AMBASSADOR_SESSION_TYPE),    # never mentoring
    _s("s5", "e2", "2026-05-02", 1, status="Scheduled"),              # not held
    _s("s6", "e9", "2026-05-03", 3),                                  # not this member's
    _s("s7", "e2", "2024-06-01", 1),
    _s("s8", "e2", "2025-08-01", 1),      # fiscal year from July: this year; calendar: last
]


class Crm:
    """The member's own token, with the CRM's where rules."""

    def __init__(self, sessions=SESSIONS, fail_sessions=False):
        self.sessions, self.fail_sessions = list(sessions), fail_sessions
        self.session_reads = 0
        self.related_reads = 0

    async def list(self, entity, *, where=None, max_size=50, offset=0, **kw):
        assert max_size <= 200
        if entity != "CSession":
            return {"total": 0, "list": []}
        self.session_reads += 1
        if self.fail_sessions:
            raise EspoError("CRM down")
        rows = where_rows(self.sessions, where)
        return {"total": len(rows), "list": rows[offset:offset + max_size]}

    async def list_related(self, entity, rid, link, **kw):
        assert entity == "CMentorProfile" and rid == "p1"
        self.related_reads += 1
        return {"list": OWNED if link == "engagements1" else CO}


async def _render(crm, *, fiscal=None, compare=None, now=NOW, shared=None, page=None):
    tr = build_time_range("ytd", now=now, fiscal_first_month=fiscal)
    body = await render_page(
        page or get_page(home.PAGE_KEY), user={"teams": [], "isAdmin": False}, settings=get_settings(),
        espo=crm, store=None, time_range=tr,
        record=RecordRef("CMentorProfile", "p1", "p1"), compare_mode=compare, shared=shared)
    return {p["key"]: p for p in body["panels"]}


def _values(panels):
    return {k: p["result"]["data"]["value"] for k, p in panels.items()}


# --- the location -----------------------------------------------------------------

def test_my_home_page_is_a_location_of_its_own_with_r3s_figures():
    page = get_page(home.PAGE_KEY)
    assert page.scope == HOME_SCOPE and page.scope != "CMentorProfile"
    assert [p.scope for p in PAGE_REGISTRY.values()].count(HOME_SCOPE) == 1
    assert [p.title for p in page.panels] == [
        "Current clients", "Clients this year", "Sessions held this year",
        "Hours mentored this year", "Total clients served", "Hours mentored, all time",
        "Clients with no session in the last 30 days"]
    # This year is the engine's year to date; last year's same period beside it.
    assert page.default_range == "ytd" and page.options == {"compare": "year"}
    # The mentor's record tab keeps its own dashboard (ruling R2).
    assert get_page("record-mentor").scope == "CMentorProfile"


def test_the_location_takes_its_own_metrics_and_a_mentor_records():
    assert metric_fits_scope(get_metric("my_current_clients").applies_to, HOME_SCOPE)
    assert metric_fits_scope(get_metric("mentor_active_clients").applies_to, HOME_SCOPE)
    assert not metric_fits_scope(get_metric("active_mentors").applies_to, HOME_SCOPE)
    assert not metric_fits_scope(get_metric("engagement_sessions_completed").applies_to, HOME_SCOPE)
    # The new figures may also sit on a mentor's record tab.
    assert metric_fits_scope(get_metric("my_sessions_held").applies_to, "CMentorProfile")


# --- each figure's rule -----------------------------------------------------------

@pytest.mark.asyncio
async def test_the_figures_count_owned_and_co_mentored_and_never_an_ambassador_contact():
    crm = Crm()
    v = _values(await _render(crm))
    # Calendar 2026 to 15 June: s1 (e1, 1 h) and s3 (co-mentored e3, 1.5 h).
    assert v["clients_year"] == 2 and v["sessions_year"] == 2 and v["hours_year"] == 2
    # All time: e1, e2, e3; s1 + s2 + s3 + s7 + s8 = 6.5 hours.
    assert v["clients_all"] == 3 and v["hours_all"] == 6
    # Active statuses only: e1 Active and e3 Assigned; e2 is Completed.
    assert v["current_clients"] == 2
    # One read of the member's sessions serves every panel.
    assert crm.session_reads == 1 and crm.related_reads == 2


@pytest.mark.asyncio
async def test_this_year_is_the_engines_fiscal_year():
    v = _values(await _render(Crm(), fiscal=7))
    # The fiscal year from July 2025: s8 (August 2025) joins s1 and s3.
    assert v["sessions_year"] == 3 and v["clients_year"] == 3 and v["hours_year"] == 4
    # The day before the fiscal year began is last year.
    crm = Crm(sessions=[_s("a", "e1", "2025-06-30"), _s("b", "e1", "2025-07-01")])
    v = _values(await _render(crm, fiscal=7))
    assert v["sessions_year"] == 1 and v["hours_all"] == 2


@pytest.mark.asyncio
async def test_last_years_same_period_comes_from_the_same_one_read():
    crm = Crm()
    panels = await _render(crm, fiscal=1, compare="year")
    cmp = panels["sessions_year"]["comparison"]
    # 1 January to 15 June 2025 held s2 only.
    assert cmp["available"] and cmp["summary"]["current"] == 2 and cmp["summary"]["earlier"] == 1
    assert panels["current_clients"]["comparison"]["available"] is False
    assert crm.session_reads == 1


def test_active_statuses_are_client_administrations():
    from assignments.service import ACTIVE_CLIENT_STATUSES

    assert home.active_statuses() == set(ACTIVE_CLIENT_STATUSES)
    assert "On-Hold" in home.active_statuses() and "Completed" not in home.active_statuses()


def test_clients_with_no_session_in_the_last_thirty_days():
    engagements = [{"id": "e1", "status": "Active"}, {"id": "e2", "status": "On-Hold"},
                   {"id": "e3", "status": "Completed"}, {"id": "e4", "status": "Assigned"}]
    sessions = [_s("a", "e1", "2026-06-01"), _s("b", "e2", "2026-04-01"), _s("c", "e3", "2026-01-01")]
    # e2 (last session in April) and e4 (none); e3 is not a current client.
    assert home.without_recent_session(engagements, sessions, NOW) == 2
    # A client the mentor got in the last 30 days is not a neglected one: by
    # the assignment date, else the day the engagement was created.
    new = [{"id": "n1", "status": "Assigned", "assigned": "2026-06-01"},            # 14 days ago
           {"id": "n2", "status": "Active", "assigned": "2026-05-20 09:00:00"},     # 26 days ago
           {"id": "o1", "status": "Active", "assigned": "2026-05-10"},              # 36 days ago
           {"id": "o2", "status": "Active", "assigned": None}]                      # no date: counted
    assert home.without_recent_session(new, [], NOW) == 2


@pytest.mark.asyncio
async def test_the_home_pages_own_engagement_read_is_used_when_handed_in():
    crm = Crm()
    seed = {home.SEED: {"p1": [{"id": "e1", "status": "Active"}]}}
    v = _values(await _render(crm, shared=seed))
    assert crm.related_reads == 0 and v["current_clients"] == 1 and v["clients_all"] == 1


@pytest.mark.asyncio
async def test_a_failing_read_is_an_unavailable_panel_never_an_error():
    panels = await _render(Crm(fail_sessions=True))
    assert all(p["result"]["error"] for p in panels.values())


def test_the_seed_names_no_profile_when_none_is_chosen():
    assert home.seed_from_records({"records": [], "profileFound": False}) is None
    assert home.seed_from_records({"records": [], "profileFound": True,
                                   "profileChoice": {"blocked": True, "chosenId": None}}) is None
    assert home.seed_from_records({"profileFound": True, "profileId": "p1", "records": [
        {"id": "e1", "status": "Active", "engagementAssignedDate": "2026-05-01", "createdAt": "2026-04-01 10:00:00"},
        {"id": "e2", "status": "Assigned", "engagementAssignedDate": None, "createdAt": "2026-04-02 10:00:00"},
    ]}) == ("p1", [{"id": "e1", "status": "Active", "assigned": "2026-05-01"},
                   {"id": "e2", "status": "Assigned", "assigned": "2026-04-02 10:00:00"}])


# --- the chapter's three figures (R5) ---------------------------------------------

@pytest.mark.asyncio
async def test_the_chapter_figures_are_the_hand_written_panels_rules():
    crm = Crm()
    page = get_page("system-overview")
    tr = build_time_range("ytd", now=NOW)
    body = await render_page(page, user={"teams": [], "isAdmin": True}, settings=get_settings(),
                             espo=crm, store=None, time_range=tr)
    v = {p["key"]: p["result"]["data"]["value"] for p in body["panels"]
         if p["key"].startswith("chapter_")}
    # 2026 to 15 June, every mentor: s1 (e1), s3 (e3), s6 (e9, 3 h); s4 is an
    # Ambassador Contact and s5 was not held.
    assert v == {"chapter_clients": 3, "chapter_sessions": 3, "chapter_hours": 6}
    assert crm.session_reads == 1
    for key in ("chapter_clients_served", "chapter_sessions_held", "chapter_hours_mentored"):
        spec = get_metric(key)
        assert spec.applies_to == ("system",) and spec.time_aware and spec.cache_mode == "cached"


def test_the_starter_home_page_shows_everyone_counts_and_charts_only():
    # Rulings R8 and R9: no waiting-work table, and the one table of
    # engagements by name is limited to the team that assigns mentors.
    page = get_page("system-overview")
    assert page.portal_dashboard and page.title == "Chapter Analytics"
    assert "attention_queue" not in [p.metric_key for p in page.panels]
    assert get_settings().assign_allowed_teams_list == ["Client Administration Team"]
    for p in page.panels:
        if get_metric(p.metric_key).shape == SHAPE_ROWS:
            assert p.visibility == ("Client Administration Team",), p.key


# --- the endpoints ------------------------------------------------------------------

PROFILE = {"id": "p1", "name": "Joe Mentor", "mentorStatus": "Active", "mentorType": "Mentor",
           "cbmEmail": "joe@example.org", "assignedUserId": "u1", "assignedUsersIds": ["u1"]}


class Member(Crm):
    """The member's token on the home page: Client Management's list too."""

    def __init__(self, profile=PROFILE, touches=None, **kw):
        super().__init__(**kw)
        self.profile, self.touches = profile, touches or {}
        self.calls = 0

    async def list(self, entity, **kw):
        self.calls += 1
        if entity == "CMentorProfile":
            return {"list": [self.profile] if self.profile else []}
        if entity == "COutreachTouch":
            cid = next(w["value"] for w in kw["where"] if w["attribute"] == "outreachCampaignId")
            return {"list": self.touches.get(cid, [])}
        return await super().list(entity, **kw)

    async def list_related(self, entity, rid, link, **kw):
        self.calls += 1
        if link == "engagements1":
            return {"list": [_eng("e1", "Active"), _eng("e2", "Completed")]}
        return {"list": [_eng("e3", "Assigned", mentor="p9")]}

    async def get(self, entity, rid, **kw):
        self.calls += 1
        if entity == "CMentorProfile":
            if not self.profile:
                raise EspoError("get failed: HTTP 404 Not Found")
            return dict(self.profile)
        return {"userName": "joe"}

    async def metadata(self, key):
        return None


class Org(OrgClient):
    """The organisation-wide key: sessions with the CRM's where rules."""

    async def list(self, entity, *, where=None, max_size=50, offset=0, **kw):
        if entity == "CSession":
            rows = where_rows(SESSIONS, where)
            return {"total": len(rows), "list": rows[offset:offset + max_size]}
        if entity == "CEngagement":
            rows = where_rows([{"id": "e7", "name": "Riverside Bakery", "engagementStatus": "Submitted",
                                "createdAt": "2026-06-01 10:00:00"}], where)
            return {"total": len(rows), "list": rows}
        return await super().list(entity, where=where, max_size=max_size, offset=offset, **kw)

    async def metadata(self, key):
        # A breakdown's grouping field is an option list (analytics/named.py, #133).
        if key == "entityDefs.CEngagement.fields.engagementStatus":
            return {"type": "enum"}
        return None


def _home(monkeypatch, member=None, org=None, teams=(MENTOR_TEAM,), store=None, **env):
    env = {"HOME_V2": "true", "ANALYTICS_ENABLED": "true", **env}
    app = _app(monkeypatch, **env)
    if hasattr(app.state, "analytics_store") or env.get("ANALYTICS_ENABLED") == "true":
        app.state.analytics_store = store
    member = member or Member()
    org = org if org is not None else Org()
    monkeypatch.setattr("analytics.router.client_for", lambda settings, u: member)
    monkeypatch.setattr("analytics.router._system_client", lambda settings: org)
    c = TestClient(app)
    c.__enter__()
    _sign_in(monkeypatch, c, member, org, teams)
    return c


def test_my_analytics_draws_the_members_own_dashboard(monkeypatch):
    member = Member()
    c = _home(monkeypatch, member=member)
    c.get("/api/portal/home/mentoring")          # Today's read, shared for 20 seconds
    before = member.calls
    r = c.get("/api/portal/home/mine?profile=p9&record=p9")   # nothing from the browser counts
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["available"] is True and body["heading"] == "My Analytics"
    assert body["page"]["scope"] == HOME_SCOPE and body["page"]["key"] == "my-home"
    panels = {p["key"]: p for p in body["panels"]}
    assert panels["current_clients"]["result"]["data"] == {
        "value": 2, "prior": None, "unit": "clients", "format": "number"}
    assert panels["clients_all"]["result"]["data"]["value"] == 3
    assert all(p["result"]["cached"] is False for p in body["panels"])
    # After Today's read: the profile's type and one read of the sessions.
    assert member.calls - before == 2


def test_my_analytics_is_there_for_a_member_outside_the_analytics_team_only_as_their_own(monkeypatch):
    c = _home(monkeypatch, teams=("Marketing Admin Team",))
    assert c.get("/api/portal/home/mine").json()["available"] is True


@pytest.mark.parametrize("member, reason", [
    (Member(profile=None), "no-profile"),
    (Member(profile=dict(PROFILE, mentorType="Member")), "member"),
], ids=["no mentor profile", "typed Member"])
def test_a_member_with_no_mentoring_has_no_panel(monkeypatch, member, reason):
    c = _home(monkeypatch, member=member)
    r = c.get("/api/portal/home/mine")
    assert r.status_code == 200 and r.json() == {"available": False, "reason": reason}


def test_several_profiles_and_none_chosen_is_no_panel(monkeypatch):
    class Two(Member):
        async def list(self, entity, **kw):
            if entity == "CMentorProfile":
                return {"list": [dict(PROFILE, mentorStatus="Inactive", cbmEmail="a@example.org"),
                                 dict(PROFILE, id="p2", mentorStatus="Inactive", cbmEmail="b@example.org")]}
            return await super().list(entity, **kw)

    c = _home(monkeypatch, member=Two(), MANAGER_PROFILE_STRICT="true")
    assert c.get("/api/portal/home/mine").json() == {"available": False, "reason": "no-profile"}


def test_a_blank_type_is_a_mentor_and_has_the_panel(monkeypatch):
    c = _home(monkeypatch, member=Member(profile=dict(PROFILE, mentorType=None)))
    assert c.get("/api/portal/home/mine").json()["available"] is True


def test_my_analytics_with_analytics_off_points_at_the_fallback(monkeypatch):
    c = _home(monkeypatch, ANALYTICS_ENABLED="false")
    assert c.get("/api/portal/home/mine").json() == {"available": False, "reason": "off"}
    # The hand-written read still gives the chapter's and the member's figures.
    data = c.get("/api/portal/home/chapter").json()
    assert data["chapter"]["sessions"] >= 1 and data["own"] is not None and data["asks"] is None


def test_my_analytics_is_not_there_while_the_new_home_page_is_off(monkeypatch):
    c = _home(monkeypatch, HOME_V2="false")
    assert c.get("/api/portal/home/mine").status_code == 404


def test_my_analytics_signed_out_is_refused(monkeypatch):
    with TestClient(_app(monkeypatch, HOME_V2="true", ANALYTICS_ENABLED="true")) as c:
        assert c.get("/api/portal/home/mine").status_code == 401


def test_a_crm_fault_is_an_unavailable_panel_or_no_panel_never_an_error_page(monkeypatch):
    c = _home(monkeypatch, member=Member(fail_sessions=True))
    body = c.get("/api/portal/home/mine").json()
    assert body["available"] is True
    assert all(p["result"]["error"] for p in body["panels"])

    class NoList(Member):
        async def list_related(self, *a, **kw):
            raise EspoError("CRM down")

    c = _home(monkeypatch, member=NoList())
    r = c.get("/api/portal/home/mine")
    assert r.status_code == 200 and r.json() == {"available": False, "reason": "error"}


# --- one dashboard for the location, enforced at save -------------------------------

ADMIN_TEAM = "Analytics Admin Team"


def _panel(metric, title="A"):
    return {"metric_key": metric, "title": title, "viz": "stat", "width": 3, "visibility": []}


def test_my_home_page_has_one_dashboard_enforced_at_save(monkeypatch):
    c = _home(monkeypatch, teams=(ADMIN_TEAM,), store=MemoryAnalyticsStore())
    second = {"title": "Another home", "scope": HOME_SCOPE, "panels": [_panel("my_current_clients")]}
    r = c.post("/analytics/api/admin/pages", json=second)
    assert r.status_code == 409 and "My home page already has a dashboard" in r.json()["detail"]
    # The starter is edited like any built-in: the stored copy overrides it.
    row = c.post(f"/analytics/api/admin/pages/customize/{home.PAGE_KEY}").json()["page"]
    assert row["scope"] == HOME_SCOPE and row["options"] == {"compare": "year"}
    edit = {"title": "My Analytics", "scope": HOME_SCOPE, "default_range": "ytd",
            "panels": [_panel("my_current_clients", "Clients now"),
                       _panel("mentor_active_clients", "Clients I lead")]}
    assert c.put(f"/analytics/api/admin/pages/{row['id']}", json=edit).status_code == 200
    body = c.get("/api/portal/home/mine").json()
    assert [p["title"] for p in body["panels"]] == ["Clients now", "Clients I lead"]
    # A metric of the whole chapter has no place on a member's own page.
    bad = dict(edit, panels=[_panel("active_mentors")])
    r = c.put(f"/analytics/api/admin/pages/{row['id']}", json=bad)
    assert r.status_code == 422 and "My home page" in r.json()["detail"]
    # The Manage view lists the location, and the page flagged for the home page.
    listed = c.get("/analytics/api/admin/pages").json()
    assert any(p["scope"] == HOME_SCOPE for p in listed["pages"])
    flagged = [p["key"] for p in listed["builtins"] if p["portal_dashboard"]]
    assert flagged == ["system-overview"]


def test_the_home_location_is_not_a_page_of_the_application_or_a_record_tab(monkeypatch):
    c = _home(monkeypatch, teams=(ADMIN_TEAM,), store=MemoryAnalyticsStore())
    assert home.PAGE_KEY not in [p["key"] for p in c.get("/analytics/api/pages").json()["pages"]]
    assert c.get(f"/analytics/api/pages/{home.PAGE_KEY}").status_code == 404
    tab = c.get("/analytics/api/record/CMentorProfile/p1").json()
    assert [p["key"] for p in tab["pages"]] == ["record-mentor"]


def test_the_manage_view_says_every_member_sees_the_home_page():
    from pathlib import Path

    js = (Path(__file__).resolve().parents[1] / "analytics/frontend/app.js").read_text()
    assert "Every signed-in member sees this dashboard on their home page" in js
    assert "Home page: Chapter Analytics, shown to every member" in js
    assert 'HOME_SCOPE = "MyHomePage"' in js and "Home page: My Analytics" in js


# --- Chapter Analytics: every member (R4), and nothing else opens --------------------

def test_every_member_sees_chapter_analytics_on_the_new_home_page(monkeypatch):
    # One session of this year: the panel reads "this year", whatever the year.
    this_year = dict(SESSIONS[0], id="this-year", status="Completed", sessionType=None,
                     dateStart=datetime.now(timezone.utc).strftime("%Y-01-01 00:00:00"))
    monkeypatch.setitem(globals(), "SESSIONS", [*SESSIONS, this_year])
    c = _home(monkeypatch)                       # a mentor, outside the Analytics team
    body = c.get("/analytics/api/portal").json()
    assert body["available"] is True and body["heading"] == "Chapter Analytics"
    assert body["canOpen"] is False
    panels = {p["key"]: p for p in body["panels"]}
    assert panels["chapter_sessions"]["result"]["data"]["value"] >= 1
    assert "active_mentors" in panels and "engagements_by_status" in panels
    # No list of records for a member who is not staff (ruling R9).
    assert not [p for p in body["panels"] if p["result"]["shape"] == SHAPE_ROWS]
    assert "Riverside Bakery" not in json.dumps(body)


def test_the_team_that_assigns_mentors_sees_the_unassigned_table(monkeypatch):
    c = _home(monkeypatch, teams=("Client Administration Team",))
    body = c.get("/analytics/api/portal").json()
    rows = [p for p in body["panels"] if p["result"]["shape"] == SHAPE_ROWS]
    assert [p["key"] for p in rows] == ["oldest_unassigned"] and body["canOpen"] is False
    assert "Riverside Bakery" in json.dumps(body)


def test_the_analytics_team_is_offered_the_way_in(monkeypatch):
    c = _home(monkeypatch, teams=(ADMIN_TEAM,))
    assert c.get("/analytics/api/portal").json()["canOpen"] is True


def _stored_home(c, panels, team_gate=()):
    row = c.post("/analytics/api/admin/pages/customize/system-overview").json()["page"]
    edit = {"title": "Chapter Analytics", "scope": "system", "portal_dashboard": True,
            "default_range": "ytd", "team_gate": list(team_gate), "panels": panels}
    assert c.put(f"/analytics/api/admin/pages/{row['id']}", json=edit).status_code == 200


def test_a_team_limited_panel_stays_limited_and_a_list_needs_its_own_teams(monkeypatch):
    store = MemoryAnalyticsStore()
    c = _home(monkeypatch, teams=(ADMIN_TEAM,), store=store)
    _stored_home(c, [
        _panel("chapter_sessions_held", "Sessions"),
        dict(_panel("active_mentors", "Mentors"), visibility=["Board Team"]),
        dict(_panel("oldest_unassigned_engagements", "Waiting"), viz="table"),   # a list, no teams
    ])

    def seen(teams):
        cc = _home(monkeypatch, teams=teams, store=store)
        return [p["title"] for p in cc.get("/analytics/api/portal").json()["panels"]]

    assert seen((MENTOR_TEAM,)) == ["Sessions"]
    assert seen((MENTOR_TEAM, "Board Team")) == ["Sessions", "Mentors"]
    # The Analytics team sees the page as it is in the application.
    assert seen((ADMIN_TEAM,)) == ["Sessions", "Waiting"]


def test_a_page_gate_set_by_its_author_still_narrows_the_home_page(monkeypatch):
    store = MemoryAnalyticsStore()
    c = _home(monkeypatch, teams=(ADMIN_TEAM,), store=store)
    _stored_home(c, [_panel("chapter_sessions_held", "Sessions")], team_gate=["Board Team"])
    assert _home(monkeypatch, store=store).get("/analytics/api/portal").json() == {"available": False}
    cc = _home(monkeypatch, teams=("Board Team",), store=store)
    assert cc.get("/analytics/api/portal").json()["available"] is True


def test_the_old_home_page_keeps_the_old_rule(monkeypatch):
    # HOME_V2 off: nothing changes; only a member who may view the page gets it.
    c = _home(monkeypatch, HOME_V2="false")
    assert c.get("/analytics/api/portal").json() == {"available": False}
    c = _home(monkeypatch, teams=(ADMIN_TEAM, "Client Administration Team"), HOME_V2="false")
    body = c.get("/analytics/api/portal").json()
    assert body["available"] is True
    assert any(p["result"]["shape"] == SHAPE_ROWS for p in body["panels"])


def test_the_new_endpoints_open_nothing_else(monkeypatch):
    """No widening: a member outside the Analytics team still cannot open the
    application, its pages, a refresh, a drill-down, a download or Manage."""
    c = _home(monkeypatch, store=MemoryAnalyticsStore(), ANALYTICS_UPGRADE="true")
    assert c.get("/analytics/api/portal").json()["available"] is True
    assert c.get("/api/portal/home/mine").json()["available"] is True
    click = {"page": "system-overview", "panel": "engagements_by_status", "item": {}}
    mine = {"page": home.PAGE_KEY, "panel": "current_clients", "item": {}}
    refused = [
        c.get("/analytics/api/session"),
        c.get("/analytics/api/pages"),
        c.get("/analytics/api/pages/system-overview"),
        c.get(f"/analytics/api/pages/{home.PAGE_KEY}"),
        c.post("/analytics/api/pages/system-overview/refresh"),
        c.post("/analytics/api/drill", json=click),
        c.post("/analytics/api/drill", json=mine),
        c.post("/analytics/api/export/panel", json=click),
        c.post("/analytics/api/export/drill", json=click),
        c.get("/analytics/api/admin/pages"),
        c.get("/analytics/api/admin/metrics"),
        c.post(f"/analytics/api/admin/pages/customize/{home.PAGE_KEY}"),
    ]
    assert [r.status_code for r in refused] == [403] * len(refused)
    # My Analytics cannot be opened for someone else's profile as a record tab
    # of the home location, by anyone.
    record = dict(mine, record={"entity": HOME_SCOPE, "id": "p1"})
    assert c.post("/analytics/api/drill", json=record).status_code == 404
    assert c.get(f"/analytics/api/record/{HOME_SCOPE}/p1").status_code == 404
    from portal.router import _apps_for

    user = {"teams": [MENTOR_TEAM], "isAdmin": False, "userName": "joe"}
    assert not any(a["url"] == "/analytics/" for a in _apps_for(user, get_settings()))


# --- Reminders: "Where you're needed" (R6) ------------------------------------------

def test_call_campaigns_are_reminders_between_the_members_rows_and_the_staff_queues():
    from portal import chapter

    asks = [chapter.ask_row({"name": "Fall follow-up calls"}, 3), chapter.ask_row({"name": "Spring"}, 7)]
    rows = needs.call_items(asks)
    assert rows[0] == {"kind": "calls", "tone": "navy", "chip": "Calls",
                       "name": "Fall follow-up calls", "reason": "3 calls to make",
                       "url": "/campaigns/#calls", "target": "cbm-campaigns", "age": 3.0, "key": "calls:"}
    staff = needs.staff_items([{"count": 2, "label": "Submissions", "url": "/ops/"}])
    new = needs.new_items([{"id": "e1", "name": "Acme", "status": "Pending Acceptance"}], NOW)
    ordered = needs.ordered(staff + rows + new)
    assert [r["kind"] for r in ordered] == ["new", "calls", "calls", "staff"]
    assert [r["name"] for r in ordered[1:3]] == ["Spring", "Fall follow-up calls"]


def test_the_reminders_answer_carries_the_call_campaigns(monkeypatch):
    org = Org(campaigns=[
        {"id": "c1", "name": "Fall follow-up calls", "teamsNames": {"t1": MENTOR_TEAM}},
        {"id": "c2", "name": "Staff only calls", "teamsNames": {"t2": "Marketing Admin Team"}},
        {"id": "c3", "name": "Nothing left", "teamsNames": {"t1": MENTOR_TEAM}},
    ])
    member = Member(touches={"c1": [{"touchStatus": "Planned"}] * 3,
                             "c2": [{"touchStatus": "Planned"}], "c3": []})
    c = _home(monkeypatch, member=member, org=org, CAMPAIGNS_ENABLED="true", CAMPAIGNS_CALLS="true")
    data = c.get("/api/portal/home/needs").json()
    calls = [i for i in data["items"] if i["kind"] == "calls"]
    assert [(i["name"], i["reason"], i["url"], i["target"]) for i in calls] == [
        ("Fall follow-up calls", "3 calls to make", "/campaigns/#calls", "cbm-campaigns")]
    assert "calls" not in data["unavailable"]
    # The old panel no longer answers them.
    assert c.get("/api/portal/home/chapter").json()["asks"] is None


def test_without_call_campaigns_reminders_have_no_calls(monkeypatch):
    c = _home(monkeypatch)
    assert not [i for i in c.get("/api/portal/home/needs").json()["items"] if i["kind"] == "calls"]


def test_a_member_who_only_makes_calls_has_the_reminders_panel(monkeypatch):
    from portal.router import _home_sections

    monkeypatch.setenv("HOME_V2", "true")
    get_settings.cache_clear()
    user = {"teams": ["Volunteers"], "isAdmin": False}
    assert "needs" not in _home_sections(user, get_settings())
    monkeypatch.setattr(type(get_settings()), "campaigns_active", property(lambda s: True))
    monkeypatch.setenv("CAMPAIGNS_CALLS", "true")
    get_settings.cache_clear()
    assert "needs" in _home_sections(user, get_settings())


# --- no API answer carries the organisation token (R10) ------------------------------

@pytest.mark.asyncio
async def test_the_waiting_work_table_names_the_organisation(monkeypatch):
    from analytics.computed import _attention_queue
    from analytics.registry import MetricContext

    monkeypatch.setenv("ORGANIZATION_NAME", "Lakeside Business Mentors")
    get_settings.cache_clear()

    class Sub:
        async def list_open_review(self, *, limit=25):
            return [{"id": "s1", "form_slug": "info-email", "status": "held_review",
                     "email": "sender@example.com", "received_at": NOW}]

    ctx = MetricContext(settings=get_settings(), espo=None, submission_store=Sub())
    result = await _attention_queue.compute(ctx)
    text = json.dumps(result.data, ensure_ascii=False)
    assert "{{" not in text
    assert "Email to Lakeside Business Mentors — sender@example.com" in text


def test_no_home_page_answer_carries_a_raw_token(monkeypatch):
    from core import attention

    org = Org(campaigns=[{"id": "c1", "name": "Calls", "teamsNames": {"t1": MENTOR_TEAM}}])
    c = _home(monkeypatch, org=org, member=Member(touches={"c1": [{"touchStatus": "Planned"}]}),
              teams=(MENTOR_TEAM, ADMIN_TEAM, "Marketing Admin Team", "Client Administration Team"),
              CAMPAIGNS_ENABLED="true", CAMPAIGNS_CALLS="true")
    for path in ("/api/portal/home/needs", "/api/portal/home/mine", "/api/portal/home/chapter",
                 "/api/portal/attention", "/analytics/api/portal", "/analytics/api/pages",
                 "/analytics/api/pages/system-overview", "/analytics/api/record/CMentorProfile/p1"):
        r = c.get(path)
        assert r.status_code == 200, (path, r.text)
        assert "{{" not in r.text, path
    # The words the Reminders' staff rows and the waiting-work table are made from.
    words = json.dumps([vars(t) for t in attention.CRM_TYPES], default=str)
    assert "{{" not in words + attention.OPS_LABEL + attention.OPS_ROW_LABEL


# --- the page (phase 2): home.js run under node, real menus and reads ----------------

from tests.test_home_header_options import CM as _CM  # noqa: E402
from tests.test_home_header_options import HOME_JS, _data, _page, _settings_panel  # noqa: E402

CHARTS = """
  // The stand-in document's style has no setProperty; a browser's has.
  var plainElement = document.createElement;
  document.createElement = function (t) {
    var n = plainElement(t); n.style.setProperty = function (k, v) { n.style[k] = v; }; return n; };
  window.CBMCharts = { renderPanel: function (host, p) {
    host.textContent = String(p.result.data.value) + (p.comparison ? " was " + p.comparison.summary.earlier : ""); } };
"""
MINE = {"available": True, "heading": "My Analytics", "panels": [
    {"key": "current_clients", "title": "Current clients", "viz": "stat", "width": 3,
     "result": {"shape": "scalar", "data": {"value": 7}, "cached": False, "error": None}},
    {"key": "sessions_year", "title": "Sessions held this year", "viz": "stat", "width": 3,
     "result": {"shape": "scalar", "data": {"value": 41}, "cached": False, "error": None},
     "comparison": {"available": True, "summary": {"current": 41, "earlier": 36}}},
]}
READ_MINE = """
  var sec = frame("mine");
  function shown() { return { title: sec.querySelector(".cbm-panel__title").textContent, hidden: sec.hidden,
    panels: sec._body.querySelectorAll("article").map(function (a) {
      return a.children[0].children[0].textContent + ": " + a.children[1].textContent; }),
    grid: sec._body.querySelectorAll("div.an__grid").length,
    note: sec._body.querySelectorAll("p.cbm-panel__note").map(function (p) { return p.textContent; }),
    line: sec._line.hidden ? null : sec._line.textContent,
    menu: options("mine").words }; }
"""


def test_my_analytics_draws_the_engines_panels_with_one_options_menu():
    out = _page(_data([_CM], ["today", "mine"]), READ_MINE + "out = shown();",
                answers={"/api/portal/home/mine": MINE}, setup=CHARTS)
    assert out["title"] == "My Analytics" and out["hidden"] is False and out["grid"] == 1
    assert out["panels"] == ["Current clients: 7", "Sessions held this year: 41 was 36"]
    # One Options menu, and nothing that opens the application, a list of
    # records, a download or a refresh.
    assert out["menu"] == ["Collapse", "Hide"] and out["note"] == [] and out["line"] is None


@pytest.mark.parametrize("answer", [
    {"available": False, "reason": "member"}, {"available": False, "reason": "no-profile"},
    {"available": False, "reason": "no-dashboard"}, {"available": False, "reason": "off"},
    {"available": True, "panels": []},
], ids=["member", "no-profile", "no-dashboard", "off", "no panels"])
def test_a_member_with_no_figures_of_their_own_has_no_my_analytics_panel(answer):
    out = _page(_data([_CM], ["today", "mine"]), READ_MINE + "out = shown();",
                answers={"/api/portal/home/mine": answer}, setup=CHARTS)
    assert out["hidden"] is True and out["panels"] == [] and out["note"] == []


def test_a_member_outside_the_mentor_team_never_has_the_frame_drawn():
    out = _page(_data([_CM], ["today", "analytics"]), 'out = { mine: frame("mine") === null };',
                answers={"/api/portal/home/mine": MINE}, setup=CHARTS)
    assert out == {"mine": True}


@pytest.mark.parametrize("answer", [{"available": False, "reason": "error"}, {"__fail": True}],
                         ids=["the CRM could not be read", "the server did not answer"])
def test_a_failed_read_keeps_the_panel_says_so_and_offers_try_again(answer):
    out = _page(_data([_CM], ["today", "mine"]), READ_MINE + """
      out = { first: shown() };
      ANSWERS["/api/portal/home/mine"] = """ + json.dumps(MINE) + """;
      var again = sec._body.querySelectorAll("button")[0];
      out.button = again.textContent + " " + again.className;
      again.click(); await settle();
      out.second = shown();
    """, answers={"/api/portal/home/mine": answer}, setup=CHARTS)
    assert out["first"]["hidden"] is False and out["first"]["panels"] == []
    assert out["first"]["note"] == ["This panel could not load. Try again"]
    # A failure keeps its full panel (UI-38), never the one-line empty state.
    assert out["first"]["line"] is None
    assert out["button"] == "Try again cbm-action--second home2__rowact home2__again"
    assert out["second"]["panels"][0] == "Current clients: 7" and out["second"]["note"] == []


def test_chapter_analytics_offers_open_analytics_only_to_a_member_who_can_open_it():
    steps = """
      CBMHome.dashboard(%s);
      out = { title: frame("analytics").querySelector(".cbm-panel__title").textContent,
              menu: options("analytics").words };
    """
    data = _data([_CM], ["today", "analytics"])
    member = _page(data, steps % '{ available: true, canOpen: false, panels: [{}] }')
    assert member == {"title": "Chapter Analytics", "menu": ["Collapse", "Hide"]}
    team = _page(data, steps % '{ available: true, canOpen: true, panels: [{}] }')
    assert team["menu"] == ["Open Analytics", "Collapse", "Hide"]
    # The page hands the read's answer over, and draws with no drill-down.
    app = (HOME_JS.parent / "app.js").read_text()
    assert "CBMHome.dashboard(body)" in app
    js = HOME_JS.read_text()
    assert "onDrill" not in js and "/analytics/api/drill" not in js and "/export/" not in js
    assert "refresh" not in js.lower().replace("no drill-down,\n  // download or refresh", "")


def test_the_fallback_panel_draws_the_figures_without_where_youre_needed():
    out = _page(_data([_CM], ["today", "chapter"]), """
      var sec = frame("chapter");
      out = { title: sec.querySelector(".cbm-panel__title").textContent, mine: frame("mine") === null,
              text: sec._body.textContent, lists: sec._body.querySelectorAll("ul").length };
    """, answers={"/api/portal/home/chapter": {
        "year": 2026, "chapter": {"clients": 184, "sessions": 1260, "hours": 1433},
        "own": {"clients": 7, "sessions": 41, "hours": 52},
        "asks": [{"name": "Spring calls", "reason": "38 calls to make", "url": "/campaigns/#calls",
                  "target": "cbm-campaigns"}], "unavailable": []}})
    assert out["title"] == "At the chapter" and out["mine"] is True
    assert "Clients served in 2026" in out["text"] and "yours 7" in out["text"]
    assert out["lists"] == 0 and "Spring calls" not in out["text"]


def test_the_calls_reminders_have_their_own_words_for_the_row_limit():
    rows = [{"kind": "calls", "tone": "navy", "chip": "Calls", "name": f"Campaign {n}",
             "reason": f"{9 - n} calls to make", "url": "/campaigns/#calls", "target": "cbm-campaigns",
             "urgent": False} for n in range(5)]
    out = _page(_data([_CM], ["today", "needs"]), """
      var sec = frame("needs");
      out = sec._body.querySelectorAll("button").map(function (b) { return b.textContent; });
    """, answers={"/api/portal/home/needs": {"items": rows, "unreadTotal": None, "unavailable": []}})
    assert "Show 2 more call campaigns" in out


def test_my_settings_lists_my_analytics_only_for_a_member_who_has_it():
    keys = ["today", "mine", "analytics"]
    portal = {"/analytics/api/portal": {"available": True, "canOpen": False, "panels": [{}]}}
    has = _settings_panel(keys, {**portal, "/api/portal/home/mine": MINE}, "out = rows();")
    assert has == ["[x] My Events", "[x] My Analytics", "[x] Chapter Analytics"]
    for answer in ({"available": False, "reason": "member"}, {"available": False, "reason": "no-profile"}):
        none = _settings_panel(keys, {**portal, "/api/portal/home/mine": answer}, "out = rows();")
        assert none == ["[x] My Events", "[x] Chapter Analytics"]
    # A read that failed keeps the panel listed, as the home page keeps it.
    kept = _settings_panel(keys, {**portal, "/api/portal/home/mine": {"available": False, "reason": "error"}},
                           "out = rows();")
    assert "[x] My Analytics" in kept
    # A member outside the mentor team is never told of the panel.
    assert _settings_panel(["today", "analytics"], portal, "out = rows();") == [
        "[x] My Events", "[x] Chapter Analytics"]
