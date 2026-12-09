"""The Training center, phase 1 (prds/training-center-plan.md): the switch and
the setting, ``teams:`` and the publish dates in the catalog, the grouping
(TC1, decisions 1 to 3), the markers (decision 4, TR4), ``GET
/api/courses/center``, the page at /courses/ and the home page's menu entry."""
from __future__ import annotations

import pathlib
from datetime import date, datetime, timezone

import pytest

from core.config import Settings, get_settings
from courses import render, service
from courses.catalog import discover, load_course
from tests.test_courses import AS, COURSE_MD, JOE, KITTY, _client, _write_course, store  # noqa: F401

ROOT = pathlib.Path(__file__).resolve().parent.parent

LOG = ("| 2.1 | 12-05-26 09:00 | a | Wording. |\n"
       "| 2.0 | 12-01-26 10:00 | a | Section 2 is new. |\n"
       "| 1.0 | 10-01-26 10:00 | a | First. |\n")


def _course(tmp_path, cid="small", rev="2.1", apps="assignments", teams=None, log=LOG):
    d = _write_course(tmp_path, cid=cid, rev=rev, apps=apps)
    md = d / "small.md"
    md.write_text(md.read_text() + log, encoding="utf-8")
    if teams is not None:
        y = d / "course.yaml"
        lines = [ln for ln in y.read_text().splitlines() if not ln.startswith("teams:")]
        y.write_text("\n".join(lines) + f"\nteams: {teams}\n", encoding="utf-8")
    return d


def _done(store, cid, rev, user="u-kitty"):
    store.done.append({"id": f"{cid}-{rev}", "user_id": user, "user_name": "", "course_id": cid,
                       "revision": rev, "answers": {},
                       "completed_at": datetime(2026, 11, 1, tzinfo=timezone.utc)})


# --- the settings ----------------------------------------------------------------------------

def test_the_switch_and_the_setting_default_and_are_on_the_settings_page():
    from core.settings_registry import SETTINGS

    s = Settings()
    assert s.training_center is False and s.training_new_days == 30
    keys = [x.key for x in SETTINGS]
    assert keys.index("training_center") == keys.index("training_courses") + 1
    assert keys.index("training_new_days") == keys.index("training_center") + 1
    fixture = (ROOT / "tests/fixtures/setup_payload_before_integrations.json").read_text()
    assert '"key": "training_center"' in fixture and '"key": "training_new_days"' in fixture


# --- the catalog -----------------------------------------------------------------------------

def test_published_dates_are_the_earliest_row_of_each_significant_revision():
    md = COURSE_MD.format(rev="2.1") + LOG + "| 3.0 | not a date | a | x |\n"
    assert render.published_dates(md) == {2: date(2026, 12, 1), 1: date(2026, 10, 1)}
    assert render.published_dates("# T\n\nno log") == {}


def test_teams_are_read_from_the_course_yaml(tmp_path):
    c = load_course(_course(tmp_path, teams="[Mentor Team, Mentor Team, Partner Management Team]"))
    assert c.teams == ("Mentor Team", "Partner Management Team")
    c = load_course(_course(tmp_path, cid="two", teams="Mentor Team, Ops Team"))
    assert c.teams == ("Mentor Team", "Ops Team")
    assert c.published[2] == date(2026, 12, 1)


def test_a_course_without_teams_or_summary_is_not_served(tmp_path, caplog):
    """TCG6 and TCG7: both lines are required; the log names the missing one."""
    caplog.set_level("WARNING", logger="cbm_intake.courses")
    for cid, line in (("noteams", "teams:"), ("nosummary", "summary:")):
        y = _course(tmp_path, cid=cid) / "course.yaml"
        y.write_text("".join(ln for ln in y.read_text().splitlines(keepends=True)
                             if not ln.startswith(line)), encoding="utf-8")
        assert load_course(y.parent) is None
        assert f"no '{line}' line" in caplog.text
    y = _course(tmp_path, cid="blank", teams="[]") / "course.yaml"
    assert load_course(y.parent) is None


def test_the_summary_is_read_and_branded(tmp_path, monkeypatch):
    from courses import service

    y = _course(tmp_path, cid="brand") / "course.yaml"
    y.write_text(y.read_text().replace("summary: A small course for the tests.",
                                       "summary: >\n  For {{abbr}} staff\n  of {{org}}."),
                 encoding="utf-8")
    c = load_course(y.parent)
    assert c.summary == "For {{abbr}} staff of {{org}}."
    monkeypatch.setenv("ORGANIZATION_NAME", "Lakeside Mentors")
    monkeypatch.setenv("ORGANIZATION_ABBREVIATION", "LBM")
    assert service.summary(c, Settings())["summary"] == "For LBM staff of Lakeside Mentors."


def test_center_and_record_are_not_course_ids(tmp_path):
    for cid in ("center", "record"):
        assert load_course(_write_course(tmp_path, cid=cid)) is None


# --- the grouping ----------------------------------------------------------------------------

def test_every_application_route_has_its_gate():
    """Every route ``_apps_for`` can give, and every route a course lists, is
    in the route-to-gate table (prompt item 3)."""
    from portal.router import ROUTE_TEAM_SETTINGS, _apps_for

    s = Settings(_env_file=None, events_enabled=True, campaigns_enabled=True, gmail_sync=True,
                 analytics_enabled=True, activity_page=True, server_admin=True,
                 ambassador_program=True, chapter_news=True, setup_enabled=True, user_admin=True)
    routes = {a["url"].strip("/").split("/")[0] for a in _apps_for({"isAdmin": True}, s)}
    assert routes <= set(ROUTE_TEAM_SETTINGS), routes - set(ROUTE_TEAM_SETTINGS)
    for course in discover(ROOT / "training").values():
        assert set(course.applications) <= set(ROUTE_TEAM_SETTINGS), course.id
    for attrs in ROUTE_TEAM_SETTINGS.values():
        for attr in attrs:
            assert isinstance(getattr(s, attr), list), attr


def _groups(tmp_path, user, *specs, **switches):
    for cid, apps, teams in specs:
        _course(tmp_path, cid=cid, apps=apps, teams=teams)
    courses = discover(tmp_path)
    s = Settings(_env_file=None, **switches)
    out = service.groups(user, s, courses.values(), service.routes_for(user, s))
    return [(g["team"], [(c.id, also) for c, also in g["courses"]]) for g in out]


def test_one_listing_per_course_under_the_first_of_the_members_teams(tmp_path):
    user = {"teams": ["Mentor Team", "Client Administration Team"]}
    got = _groups(tmp_path, user, ("both", "assignments, mentorsessions", None),
                  ("admin", "assignments", None), ("mentor", "mentorsessions", None))
    # The member's team order decides the group: Mentor Team first.
    assert got == [("Mentor Team", [("both", ["Client Administration Team"]), ("mentor", [])]),
                   ("Client Administration Team", [("admin", [])])]


def test_teams_replace_the_worked_out_group_for_a_member_in_one(tmp_path):
    user = {"teams": ["Mentor Team", "Client Administration Team"]}
    got = _groups(tmp_path, user, ("moved", "mentorsessions", "[Client Administration Team]"))
    assert got == [("Client Administration Team", [("moved", [])])]


def test_teams_naming_none_of_the_members_falls_back_and_never_hides(tmp_path):
    got = _groups(tmp_path, {"teams": ["Mentor Team"]},
                  ("kept", "mentorsessions", "[Partner Management Team]"))
    assert got == [("Mentor Team", [("kept", [])])]


def test_teams_never_grant_access(tmp_path):
    got = _groups(tmp_path, {"teams": ["Partner Management Team"]},
                  ("closed", "mentorsessions", "[Partner Management Team]"))
    assert got == []


def test_an_administrator_in_no_gate_team_sees_the_first_team_of_each_setting(tmp_path):
    got = _groups(tmp_path, {"isAdmin": True, "teams": []},
                  ("both", "assignments, mentorsessions", None), ("users", "users", None),
                  user_admin=True)
    assert got == [("Client Administration Team", [("both", ["Mentor Team"])]),
                   ("CRM administrators", [("users", [])])]


# --- the markers -----------------------------------------------------------------------------

def _markers(tmp_path, completions, rev="2.1", today=date(2026, 12, 7), days=30,
             state="not_started", log=LOG):
    c = load_course(_course(tmp_path, rev=rev, log=log))
    return service.markers(c, {"state": state}, completions, days, today)


def test_new_is_counted_from_the_first_row_of_the_significant_revision(tmp_path):
    assert _markers(tmp_path, [])["new"] is True                       # 6 days after 12-01
    assert _markers(tmp_path, [], today=date(2026, 12, 31))["new"] is False   # 30 days after
    assert _markers(tmp_path, [], days=0)["new"] is False
    assert _markers(tmp_path, [], state="in_progress")["new"] is False


def test_updated_is_due_again_after_an_earlier_completion_with_its_change(tmp_path):
    old = [{"course_id": "small", "revision": "1.0",
            "completed_at": datetime(2026, 10, 2, tzinfo=timezone.utc)}]
    m = _markers(tmp_path, old)
    assert m["updated"] is True and m["new"] is False and m["change"] == "Wording."
    now = old + [{"course_id": "small", "revision": "2.0",
                  "completed_at": datetime(2026, 12, 2, tzinfo=timezone.utc)}]
    assert _markers(tmp_path, now, state="completed")["updated"] is False


def test_a_draft_is_marked_and_never_updated(tmp_path):
    old = [{"course_id": "small", "revision": "0.1",
            "completed_at": datetime(2026, 10, 2, tzinfo=timezone.utc)}]
    m = _markers(tmp_path, old, rev="0.4", log="| 0.1 | 10-01-26 10:00 | a | x |\n")
    assert m["draft"] is True and m["updated"] is False


# --- the endpoint and the page ---------------------------------------------------------------

def _center_client(monkeypatch, tmp_path, user, on=True, courses=None):
    monkeypatch.setenv("TRAINING_CENTER", "true" if on else "false")
    return _client(monkeypatch, tmp_path, user=user, courses=courses)


def test_the_center_is_off_with_its_switch_and_the_list_is_unchanged(monkeypatch, tmp_path, store):
    c = _center_client(monkeypatch, tmp_path, KITTY, on=False)
    assert c.get("/api/courses/center").status_code == 404
    page = c.get("/courses/")
    assert page.status_code == 200 and "/courses/assets/list.js" in page.text
    assert c.get("/api/courses/mine").status_code == 200


def test_the_center_needs_training_courses_too(monkeypatch, tmp_path, store):
    monkeypatch.setenv("TRAINING_CENTER", "true")
    c = _client(monkeypatch, tmp_path, on=False, user=KITTY)
    assert c.get("/api/courses/center").status_code == 404
    assert c.get("/courses/").status_code == 404


def test_the_center_is_signed_in_only(monkeypatch, tmp_path, store):
    monkeypatch.setenv("TRAINING_CENTER", "true")
    assert _client(monkeypatch, tmp_path).get("/api/courses/center").status_code == 401


def test_the_center_lists_groups_statuses_markers_and_dismissals(monkeypatch, tmp_path, store):
    _course(tmp_path, cid="small", apps="assignments, mentorsessions")
    _course(tmp_path, cid="mentors", apps="mentorsessions")
    _course(tmp_path, cid="other", apps="partnersessions")
    user = {**JOE, "userId": "u-kitty", "teams": ["Mentor Team", "Client Administration Team"]}
    c = _center_client(monkeypatch, tmp_path, user, courses=discover(tmp_path))
    _done(store, "small", "1.0")
    c.post("/api/courses/mentors/dismiss", json=AS)
    page = c.get("/courses/")
    assert page.status_code == 200 and "/courses/assets/center.js" in page.text
    body = c.get("/api/courses/center").json()
    assert body["user"]["id"] == "u-kitty" and body["reportAllowed"] is False
    assert body["newDays"] == 30
    assert [g["team"] for g in body["groups"]] == ["Mentor Team"]
    rows = {r["id"]: r for r in body["groups"][0]["courses"]}
    assert list(rows) == ["mentors", "small"] or set(rows) == {"mentors", "small"}
    assert rows["small"]["alsoFor"] == ["Client Administration Team"]
    assert rows["small"]["updated"] is True and rows["small"]["change"] == "Wording."
    assert rows["small"]["dismissed"] is False
    assert rows["mentors"]["dismissed"] is True and rows["mentors"]["status"]["state"] == "not_started"
    assert rows["mentors"]["minutes"] == 20 and rows["mentors"]["url"] == "/courses/mentors"
    # Remind me again from the center is the existing endpoint.
    assert c.post("/api/courses/mentors/remind").json()["removed"] == 1
    rows = {r["id"]: r for r in c.get("/api/courses/center").json()["groups"][0]["courses"]}
    assert rows["mentors"]["dismissed"] is False


def test_the_report_link_follows_the_report_gate(monkeypatch, tmp_path, store):
    mary = {**KITTY, "teams": ["Client Administration Team", "Mentor Administration Team"]}
    body = _center_client(monkeypatch, tmp_path, mary).get("/api/courses/center").json()
    assert body["reportAllowed"] is True


def test_the_center_page_follows_the_conventions():
    html = (ROOT / "courses/frontend/center.html").read_text()
    scripts = [line.strip() for line in html.splitlines() if "<script src=" in line]
    assert scripts[:2] == ['<script src="/shared/busy.js"></script>',
                           '<script src="/shared/textsize.js"></script>']
    assert '<meta name="cbm-org" content="{{org}}" />' in html
    assert '<link rel="stylesheet" href="/shared/panel.css" />' in html
    for opt in ("Available", "Completed", "All"):
        assert f">{opt}</option>" in html
    # The signed-in corner every application carries (Doug, 12-08-26).
    assert 'Signed in as <strong id="whoName">' in html and 'id="logoutBtn">Sign out<' in html
    js = (ROOT / "courses/frontend/assets/center.js").read_text()
    assert '"/api/portal/logout"' in js
    assert ".innerHTML" not in js and "confirm(" not in js and "alert(" not in js
    assert ".disabled" not in js
    assert '"/remind"' in js and 'api("/center")' in js
    for word in ("Start", "Continue", "Open", "Remind me again", "Reminder off", "Also for: "):
        assert word in js


# --- the home page's menu entry --------------------------------------------------------------

@pytest.mark.parametrize("courses_on, center_on, shown", [
    (True, True, True), (True, False, False), (False, True, False)])
def test_the_menu_entry_needs_both_switches(monkeypatch, courses_on, center_on, shown):
    from portal import router as portal_router

    monkeypatch.setattr(portal_router, "_home_payload_v1", lambda *a, **k: {})
    monkeypatch.setenv("HOME_V2", "true")
    monkeypatch.setenv("TRAINING_COURSES", str(courses_on).lower())
    monkeypatch.setenv("TRAINING_CENTER", str(center_on).lower())
    get_settings.cache_clear()
    try:
        payload = portal_router._home_payload(JOE, None, get_settings())
    finally:
        get_settings.cache_clear()
    assert payload["home"]["trainingCenter"] is shown


def test_the_menu_entry_sits_above_my_settings():
    js = (ROOT / "portal/frontend/home.js").read_text()
    assert js.index('"Training center"') < js.index('"My settings"')
    assert "data.home.trainingCenter" in js and 'tc.href = "/courses/"' in js
