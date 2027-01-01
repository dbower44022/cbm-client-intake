"""The Training center (prds/training-center-plan.md phase 1, reworked by
prds/training-center-grid-plan.md phase 2): the switch and the setting,
``teams:``, ``summary:`` and the publish dates in the catalog, the flat list
(TCG2, § 5.4) with its reminder, application names and teams, the markers
(decision 4, TR4), ``GET /api/courses/center`` and its ``app``, the outline,
the page at /courses/ and the home page's menu entry."""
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


# --- the flat list (prds/training-center-grid-plan.md § 5.4) -------------------------------

def test_every_application_route_has_its_gate_and_its_name():
    """Every route ``_apps_for`` can give, and every route a course lists, is
    in the route-to-gate table and the route-to-name table, and each name is
    the title ``_apps_for`` gives (§ 5.4: user-facing names, never routes)."""
    from portal.router import ROUTE_TEAM_SETTINGS, ROUTE_TITLES, _apps_for

    s = Settings(_env_file=None, events_enabled=True, campaigns_enabled=True, gmail_sync=True,
                 analytics_enabled=True, activity_page=True, server_admin=True,
                 ambassador_program=True, chapter_news=True, setup_enabled=True, user_admin=True)
    titles: dict[str, str] = {}
    for a in _apps_for({"isAdmin": True}, s):
        titles.setdefault(a["url"].strip("/").split("/")[0], a["title"])
    assert set(titles) <= set(ROUTE_TEAM_SETTINGS), set(titles) - set(ROUTE_TEAM_SETTINGS)
    assert {r: ROUTE_TITLES.get(r) for r in titles} == titles
    # Some applications need a database to show, so read the rest from the
    # source: every tile ``_apps_for`` can add, first title per route.
    import inspect
    import re
    from portal import router as portal_router

    src = inspect.getsource(portal_router._apps_for)
    written: dict[str, str] = {}
    for title, route in re.findall(r'"title": "([^"]+)", "url": "/([a-z]+)/', src):
        written.setdefault(route, title)
    assert written == ROUTE_TITLES
    assert set(ROUTE_TITLES) == set(ROUTE_TEAM_SETTINGS)
    for course in discover(ROOT / "training").values():
        assert set(course.applications) <= set(ROUTE_TEAM_SETTINGS), course.id
    for attrs in ROUTE_TEAM_SETTINGS.values():
        for attr in attrs:
            assert isinstance(getattr(s, attr), list), attr


def test_the_grouping_is_retired():
    """TCG2: the team panels are gone, and with them their server half."""
    assert not hasattr(service, "groups") and not hasattr(service, "course_teams")


def _rows(tmp_path, user, *specs, completions=(), dismissals=(), **switches):
    for cid, apps, teams in specs:
        _course(tmp_path, cid=cid, apps=apps, teams=teams)
    s = Settings(_env_file=None, **switches)
    from unittest import mock
    with mock.patch.object(service, "courses", lambda _s: discover(tmp_path)):
        return service.center(user, s, {}, list(completions), list(dismissals),
                              date(2026, 12, 7))


def test_one_row_per_course_the_member_may_take_in_title_order(tmp_path):
    user = {"teams": ["Mentor Team", "Client Administration Team"]}
    rows = _rows(tmp_path, user, ("zeta", "assignments, mentorsessions", None),
                 ("alpha", "mentorsessions", "[Mentor Team]"),
                 ("closed", "partnersessions", None))
    assert [r["id"] for r in rows] == ["alpha", "zeta"]
    zeta = rows[1]
    assert zeta["applications"] == ["assignments", "mentorsessions"]
    assert zeta["applicationNames"] == ["Client Administration", "Client Management"]
    assert rows[0]["teams"] == ["Mentor Team"]
    assert zeta["summary"] == "A small course for the tests."
    assert "alsoFor" not in zeta and "team" not in zeta


def test_teams_are_shown_as_declared_and_never_grant_access(tmp_path):
    """The Teams column is ``teams:`` as written, even a team the member is
    not in; access still follows the applications (TR2)."""
    rows = _rows(tmp_path, {"teams": ["Mentor Team"]},
                 ("kept", "mentorsessions", "[Partner Management Team]"))
    assert [(r["id"], r["teams"]) for r in rows] == [("kept", ["Partner Management Team"])]
    assert _rows(tmp_path, {"teams": ["Partner Management Team"]},
                 ("closed", "mentorsessions", "[Partner Management Team]")) == []


def test_an_administrator_sees_the_administrators_courses(tmp_path):
    rows = _rows(tmp_path, {"isAdmin": True, "teams": []}, ("users", "users", "[CRM administrators]"),
                 user_admin=True)
    assert [(r["id"], r["applicationNames"], r["teams"]) for r in rows] == [
        ("users", ["User Administration"], ["CRM administrators"])]


def _dismissal(cid, major):
    return {"course_id": cid, "major": major, "dismissed_at": datetime(2026, 11, 2, tzinfo=timezone.utc)}


def test_the_reminder_column_reads_due_due_again_off_or_blank(tmp_path):
    user = {"teams": ["Mentor Team"]}
    spec = ("small", "mentorsessions", None)
    one = lambda **kw: _rows(tmp_path, user, spec, **kw)[0]["reminder"]  # noqa: E731
    assert (one()["key"], one()["words"]) == ("due", "Due")
    old = [{"course_id": "small", "revision": "1.0", "completed_at": datetime(2026, 10, 2, tzinfo=timezone.utc)}]
    got = one(completions=old)
    assert (got["key"], got["words"], got["change"]) == ("again", "Due again", "Wording.")
    got = _rows(tmp_path, user, spec, dismissals=[_dismissal("small", 2)])[0]
    assert (got["reminder"]["key"], got["reminder"]["words"], got["dismissed"]) == ("off", "Off", True)
    now = [{"course_id": "small", "revision": "2.1", "completed_at": datetime(2026, 12, 6, tzinfo=timezone.utc)}]
    assert (one(completions=now)["key"], one(completions=now)["words"]) == ("", "")


def test_a_draft_is_never_due(tmp_path):
    _course(tmp_path, cid="draft", apps="mentorsessions", rev="0.3", log="")
    from unittest import mock
    with mock.patch.object(service, "courses", lambda _s: discover(tmp_path)):
        row = service.center({"teams": ["Mentor Team"]}, Settings(_env_file=None), {}, [], [],
                             date(2026, 12, 7))[0]
    assert row["reminder"]["key"] == "" and row["draft"] is True


# --- the outline -----------------------------------------------------------------------------

def test_change_rows_keep_the_course_order_with_the_day():
    md = COURSE_MD.format(rev="2.1") + LOG + "| x | y | z |\n"
    assert render.change_rows(md) == [
        {"revision": "2.1", "date": "12-05-26", "change": "Wording."},
        {"revision": "2.0", "date": "12-01-26", "change": "Section 2 is new."},
        {"revision": "1.0", "date": "10-01-26", "change": "First."}]
    assert render.change_rows("# T\n\nno log") == []


def test_the_outline_is_the_headings_and_the_change_log(tmp_path):
    c = load_course(_course(tmp_path))
    got = service.outline(c, Settings(_env_file=None))
    assert got["id"] == "small" and got["revision"] == "2.1"
    assert [s["title"] for s in got["sections"]] == [s["title"] for s in c.doc["sections"]
                                                     if not s["skip"]]
    steps = [st for s in got["sections"] for st in s["steps"]]
    assert steps == [i["label"] for i in c.items if i["kind"] == "step"]
    assert "Change log" not in [s["title"] for s in got["sections"]]
    assert [r["revision"] for r in got["changes"]] == ["2.1", "2.0", "1.0"]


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


def test_a_change_is_given_without_its_marks(tmp_path):
    """The bar at the top of a page and the Training center show it as text (#180)."""
    log = LOG.replace("Section 2 is new.", "The line *Showing it* and **Clear** are `new`.").replace("| 2.1 |", "| 1.9 |")
    c = load_course(_course(tmp_path, rev="2.0", log=log))
    old = [{"course_id": "small", "revision": "1.0", "completed_at": datetime(2026, 10, 2, tzinfo=timezone.utc)}]
    words = "The line Showing it and Clear are new."
    assert service.due(c, old, []) == {"due": True, "again": True, "change": words}
    assert service.markers(c, {"state": "not_started"}, old, 30, date(2026, 12, 7))["change"] == words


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


def test_the_center_lists_one_flat_list_with_statuses_markers_and_dismissals(
        monkeypatch, tmp_path, store):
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
    assert body["newDays"] == 30 and body["app"] == "" and body["appName"] == ""
    assert "groups" not in body
    rows = {r["id"]: r for r in body["courses"]}
    assert list(rows) == ["mentors", "small"]
    assert rows["small"]["applicationNames"] == ["Client Administration", "Client Management"]
    assert rows["small"]["updated"] is True and rows["small"]["change"] == "Wording."
    assert rows["small"]["reminder"]["words"] == "Due again"
    assert rows["small"]["dismissed"] is False
    assert rows["mentors"]["dismissed"] is True and rows["mentors"]["status"]["state"] == "not_started"
    assert rows["mentors"]["reminder"]["words"] == "Off"
    assert rows["mentors"]["minutes"] == 20 and rows["mentors"]["url"] == "/courses/mentors"
    # Remind me again from the center is the existing endpoint.
    assert c.post("/api/courses/mentors/remind").json()["removed"] == 1
    rows = {r["id"]: r for r in c.get("/api/courses/center").json()["courses"]}
    assert rows["mentors"]["dismissed"] is False and rows["mentors"]["reminder"]["words"] == "Due"


def test_the_center_echoes_app_with_its_name_and_never_narrows(monkeypatch, tmp_path, store):
    """TCG1: ``app`` is the page's starting filter, never a filter here."""
    _course(tmp_path, cid="small", apps="assignments")
    _course(tmp_path, cid="mentors", apps="mentorsessions")
    user = {**JOE, "userId": "u-kitty", "teams": ["Mentor Team", "Client Administration Team"]}
    c = _center_client(monkeypatch, tmp_path, user, courses=discover(tmp_path))
    body = c.get("/api/courses/center?app=mentorsessions").json()
    assert (body["app"], body["appName"]) == ("mentorsessions", "Client Management")
    assert [r["id"] for r in body["courses"]] == ["mentors", "small"]
    assert c.get("/api/courses/center?app=/events/").json()["appName"] == "Event Administration"
    body = c.get("/api/courses/center?app=nonsense").json()
    assert (body["app"], body["appName"]) == ("", "")


def test_the_outline_endpoint_follows_the_course_gate(monkeypatch, tmp_path, store):
    _course(tmp_path, cid="small", apps="mentorsessions")
    _course(tmp_path, cid="other", apps="partnersessions")
    user = {**JOE, "userId": "u-kitty", "teams": ["Mentor Team"]}
    c = _center_client(monkeypatch, tmp_path, user, courses=discover(tmp_path))
    got = c.get("/api/courses/small/outline")
    assert got.status_code == 200
    body = got.json()
    assert body["id"] == "small" and body["sections"] and body["changes"][0]["revision"] == "2.1"
    # A course the member may not take (403, open item 119) and an unknown one
    # (404): the course page's answer either way.
    for cid, code in (("other", 403), ("nope", 404)):
        r = c.get(f"/api/courses/{cid}/outline")
        assert r.status_code == code and r.json()["detail"] == c.get(f"/api/courses/{cid}").json()["detail"]
    off = _center_client(monkeypatch, tmp_path, user, on=False, courses=discover(tmp_path))
    assert off.get("/api/courses/small/outline").status_code == 404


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
    # The signed-in corner every application carries (Doug, 12-08-26).
    assert 'Signed in as <strong id="whoName">' in html and 'id="logoutBtn">Sign out<' in html
    js = (ROOT / "courses/frontend/assets/center.js").read_text()
    assert '"/api/portal/logout"' in js


# --- the grid page (prds/training-center-grid-plan.md phase 3) -------------------------------

def _page():
    html = (ROOT / "courses/frontend/center.html").read_text()
    js = (ROOT / "courses/frontend/assets/center.js").read_text()
    return html, js


def test_the_grid_has_the_columns_of_tcg3_in_order_with_the_buttons_last():
    import re

    html, _ = _page()
    heads = re.findall(r'<th data-col="([a-z]+)"', html)
    assert heads == ["course", "status", "reminder", "apps", "teams", "length", "revision",
                     "last", "marker", "about", "acts"]
    labels = re.findall(r'<th data-col="[a-z]+"[^>]*>([^<]+)</th>', html)
    assert labels == ["Course", "Status", "Reminder", "Applications", "Teams", "Length",
                      "Revision", "Last completed", "Marker", "About"]
    assert '<th data-col="acts" data-kind="actions" data-sortable="false"' in html


def test_the_grid_uses_the_shared_grid_and_divider():
    html, js = _page()
    for ref in ('/shared/grid.js"', '/shared/splitpane.js"', '/shared/grid.css"', '/shared/splitpane.css"'):
        assert ref in html
    assert html.index("/shared/grid.js") < html.index("/courses/assets/center.js")
    assert 'CBMGrid.enhance($("grid")' in js and 'key: "courses.center"' in js
    assert 'CBMSplit.attach($("gridBox"), $("pane")' in js
    # The starting sort: Team, then Status, then Course (TCG5, § 5.2).
    assert ('sort: [{ col: "teams", dir: "asc" }, { col: "status", dir: "asc" }, '
            '{ col: "course", dir: "asc" }]') in js


def test_the_toolbar_is_the_shared_one_with_four_declared_filters():
    """The grid standard (UI-31, prds/grid-standard-plan.md): the page
    declares Status, Reminder, Application and Team to the shared toolbar and
    writes no filter, search or Show all of its own. The detail is in
    tests/test_grid_training.py."""
    html, js = _page()
    for ref in ('/shared/gridbar.css"', '/shared/dropmenu.js"', '/shared/gridbar.js"'):
        assert ref in html
    assert '<div id="centerBar"></div>' in html and "<select" not in html
    assert "showAllBtn" not in html and 'id="search"' not in html
    assert 'id="recordBtn">My training record</button>' in html
    for key, label in (("status", "Status"), ("reminder", "Reminder"), ("application", "Application"),
                       ("team", "Team")):
        assert f'{{ key: "{key}", label: "{label}", kind: "several", was: "one"' in js
    # The search reads every column the grid shows (UI-31).
    fn = js[js.index("function searchText("):js.index("function addressFilters(")]
    for part in ("c.title", "statusWords(c)", "c.reminder.words", "c.applicationNames", "c.teams",
                 "fmtLength(c.minutes)", "c.revision", "c.summary"):
        assert part in fn


def test_the_filters_are_remembered_and_the_address_overrides_them_for_one_visit():
    """UI-31 and § 5.1 as revised 12-12-26: the shared toolbar remembers the
    member's filters on the server; ?app= sets Application alone for that
    visit; the search is never remembered."""
    _, js = _page()
    assert 'api("/center?app=" + encodeURIComponent(appParam()))' in js
    assert "return data && data.appName ? { application: data.appName } : {};" in js
    assert "address: addressFilters," in js
    # The memory is the shared piece's: the page keeps none of its own.
    assert "saveFilters(" not in js and "onFilters" not in js and "localStorage" not in js


def test_the_rows_read_the_flat_list_and_the_pane_reads_the_outline():
    _, js = _page()
    assert "data.courses" in js and "data.groups" not in js and "alsoFor" not in js
    assert '"/outline"' in js
    for words in ("What it covers", "Changes", "Your history", "Choose a course"):
        assert words in js or words in _page()[0]


def test_other_actions_always_holds_its_three_items():
    """UI-8: never hidden; an item that cannot act says why in a pop-up."""
    _, js = _page()
    fn = js[js.index("function otherActions("):js.index("function restartPopup(")]
    for label in ('"Restart"', '"History"', '"Remind me again"'):
        assert label in fn
    assert "if (c.status.state" not in fn and "if (c.dismissed)" not in fn
    assert "nothing to restart" in js and "it has no history" in js
    assert "nothing to turn back on" in js


def test_the_pages_own_pop_up_has_no_corner_close_and_no_outside_close():
    """UI-18, kept by the page's own pop-up while UI_POPUPS is off."""
    html, js = _page()
    box = html[html.index('id="popup"'):html.index("</div>\n    </div>", html.index('id="popup"'))]
    assert "×" not in box and "aria-label=\"Close\"" not in box
    assert "popupBackdrop" not in html and "popupBackdrop" not in js
    assert "CBMDialog.open(" in js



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


def test_the_filter_labels_are_the_shared_panels_own():
    """Doug, 12-12-26: the filter labels read much larger than the page. The
    filters are in the shared panel now, which sets its own label size; the
    page styles no filter label."""
    css = (ROOT / "courses/frontend/assets/styles.css").read_text()
    assert ".tcg__bar " not in css and ".tcc__field" not in css
    bar = (ROOT / "frontend/shared/gridbar.css").read_text()
    assert ".cbm-bar__flabel { display: block; margin: 0 0 2px; padding: 0; font-size: 13px;" in bar
