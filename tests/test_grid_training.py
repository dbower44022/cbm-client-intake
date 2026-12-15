"""The Training center, the Training report and My training record on the one
shared toolbar and filter panel (UI-STANDARDS.md UI-5, UI-31;
prds/grid-standard-plan.md, rulings GS1 to GS11, § 6 Training).

This file names each grid's declared filters, the count each reports, the
controls that are gone, and the download that follows the Status filter. The
shared guard of ``tests/test_grid_toolbar.py`` is run here against each of
the three pages (``TRAINING``), so they are held to it whether or not they
are in ``CONVERTED`` yet."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

import pytest

from tests.filter_several_pages import both, cut, marks

from tests import test_grid_toolbar as shared
from tests.test_courses import MEMBERS, _report_client, store  # noqa: F401  (store is a fixture)

ROOT = Path(__file__).resolve().parent.parent
FRONT = ROOT / "courses" / "frontend"
CSS = (FRONT / "assets" / "styles.css").read_text()

#: The entries for ``CONVERTED`` in ``tests/test_grid_toolbar.py``.
TRAINING = {
    "Training center": {
        "html": ("courses/frontend/center.html", '<section id="listView"', "<!-- The page's own pop-up"),
        "js": ("courses/frontend/assets/center.js", "// --- the toolbar and filters (UI-31)", "// --- the preview pane"),
    },
    "Training report": {
        "html": ("courses/frontend/report.html", '<div id="reportBar">', '<section class="tr__help"'),
        "js": ("courses/frontend/assets/report.js", "// --- the grid's toolbar and filter (UI-31)", "// --- one person's answers"),
    },
    "My training record": {
        "html": ("courses/frontend/record.html", '<section id="recordView"', '<footer class="cbm-footer">'),
        "js": ("courses/frontend/assets/record.js", "function draw() {", "function download() {"),
    },
}

DECLARED = re.compile(r'\{ key: "(\w+)", label: "([^"]+)", kind: "(\w+)"')


def _html(name):
    return shared._part(TRAINING[name]["html"])


def _js(name):
    return shared._part(TRAINING[name]["js"])


def _whole(name, kind):
    return (ROOT / TRAINING[name][kind][0]).read_text()


@pytest.mark.parametrize("name", sorted(TRAINING))
def test_each_page_passes_the_shared_guard(name, monkeypatch):
    """The guard every converted page is held to: the shared piece is loaded,
    and the grid's part writes no filter control, count, Clear, footer button
    or drop-down of its own."""
    monkeypatch.setitem(shared.CONVERTED, name, TRAINING[name])
    shared.test_a_converted_page_loads_the_shared_piece(name)
    shared.test_a_converted_page_writes_no_filter_control_or_footer_button_of_its_own(name)


# --- the Training center ----------------------------------------------------------------

def test_the_training_center_declares_its_four_filters():
    # Each takes several values, marked with what it was (#139).
    assert DECLARED.findall(_js("Training center")) == [
        ("status", "Status", "several"), ("reminder", "Reminder", "several"),
        ("application", "Application", "several"), ("team", "Team", "several")]
    part = _js("Training center")
    assert [m[2] for m in marks(part[part.index("var CENTER_FILTERS"):part.index("function searchText")])] == ["one"] * 4
    for text in ('{ value: "not_started", label: "Not started" }, { value: "in_progress", label: "In progress" }',
                 '{ value: "completed", label: "Completed" }',
                 'test: function (c, value) { return CBMGridBar.listOf(value).indexOf(c.status.state) >= 0; }',
                 # None means no reminder at all; the others name the reminder.
                 'return CBMGridBar.listOf(value).some(function (v) { return v === "none" ? !c.reminder.key : c.reminder.key === v; });',
                 'options: appChoices, field: "applicationNames"', 'options: teamChoices, field: "teams"',
                 "var keep = data.courses.filter(function (c) { return grid.bar.test(c); });",
                 "grid.bar.drawn({ shown: keep.length, total: data.courses.length, tbody: tb });"):
        assert text in part, text
    js = _whole("Training center", "js")
    for text in ('host: $("centerBar"), noun: "course|courses", filters: CENTER_FILTERS, text: searchText',
                 'actions: $("centerActions"), address: addressFilters,',
                 'empty: "There is no training for the applications you use yet."',
                 "return grid.bar.ready.then(function () {"):
        assert text in js, text


def test_the_training_center_search_reads_every_column_the_grid_shows():
    part = _js("Training center")
    fn = part[part.index("function searchText("):part.index("function addressFilters(")]
    for column in ("c.title", "statusWords(c)", "c.reminder.words", "c.applicationNames", "c.teams",
                   "fmtLength(c.minutes)", "c.revision", "c.summary", '"Draft"', '"New"', '"Updated"'):
        assert column in fn, column


def test_the_address_names_the_application_and_nothing_else():
    """TCG1: ?app=<route> sets the Application filter alone for that visit;
    the server turns the route into the application's name. With no
    application in the address the member's remembered filters apply."""
    js = _whole("Training center", "js")
    assert 'api("/center?app=" + encodeURIComponent(appParam()))' in js
    assert "return data && data.appName ? { application: data.appName } : {};" in js
    # An application named by the address is a choice even with no course yet.
    assert "if (data.appName && names.indexOf(data.appName) < 0) names.push(data.appName);" in js
    assert "localStorage" not in js


def test_the_training_center_loses_its_own_filter_row_and_show_all():
    page = _whole("Training center", "html")
    for gone in ('id="fStatus"', 'id="fReminder"', 'id="fApp"', 'id="fTeam"', 'id="search"', 'id="searchClear"',
                 'id="chips"', 'id="shownText"', 'id="noneBox"', 'id="noneClearSearch"', 'id="noneClearFilters"',
                 "showAllBtn", "Show all my training", 'class="tcg__bar"', "tcc__field"):
        assert gone not in page, gone
    js = _whole("Training center", "js")
    for gone in ("showAllBtn", "function keeps(", "function recall(", "function remember(", "function activeFilters(",
                 "function clearFilters(", "function clearSearch(", "uiGrids", "statusAfter", "fStatus", "shownText"):
        assert gone not in js, gone
    for gone in (".tcg__bar ", ".tcc__field", ".tcg__search", ".tcc__shown", ".tcg__clear", ".tcg__none"):
        assert gone not in CSS, gone
    # The page's own actions are in the toolbar, with the preview's toggle.
    panel = _html("Training center")
    assert panel.index('id="centerBar"') < panel.index('id="centerActions"') < panel.index('id="grid"')
    actions = panel[panel.index('id="centerActions"'):panel.index('id="split"')]
    for kept in ('<span id="paneToggle"></span>', 'id="recordBtn">My training record</button>', 'id="reportLink"'):
        assert kept in actions, kept
    # A course's own buttons stay with the course (UI-38): Start and its menu.
    assert "acts.appendChild(otherActions(c));" in _js("Training center")


# --- the Training report ----------------------------------------------------------------

def test_the_training_report_declares_one_status_filter():
    part = _js("Training report")
    assert DECLARED.findall(part) == [("status", "Status", "several")]
    for text in ('{ value: "completed", label: "Completed" }, { value: "due_again", label: "Due again" }',
                 '{ value: "in_progress", label: "In progress" }, { value: "dismissed", label: "Dismissed" }',
                 '{ value: "not_started", label: "Not started" }', 'options: STATUS_CHOICES, field: "state"',
                 'host: $("reportBar"), noun: "person|people", filters: REPORT_FILTERS, text: personText',
                 'actions: $("reportActions"),', "empty: \"Nobody can open this course's applications yet.\"",
                 "var rows = people.filter(function (p) { return st.grid.bar.test(p); });",
                 "st.grid.bar.drawn({ shown: rows.length, total: people.length, tbody: body });"):
        assert text in part, text


def test_the_filter_holds_every_status_the_server_reports():
    from courses import service
    values = re.findall(r'\{ value: "(\w+)", label: "[^"]+" \}', _js("Training report"))
    assert tuple(values) == service.REPORT_STATES


def test_the_strip_of_counts_is_gone_and_the_course_choice_stays_above_the_toolbar():
    page = _whole("Training report", "html")
    # GS8: no strip of clickable counts. The Course choice changes what the
    # grid is, so it is not a filter and stays where it was.
    for gone in ('id="counts"', "tr__counts", 'id="noneText"'):
        assert gone not in page, gone
    assert page.index('<select id="coursePick">') < page.index('id="reportBar"') < page.index('id="grid"')
    assert 'id="downloadBtn">Download</button>' in _html("Training report")
    js = _whole("Training report", "js")
    for gone in ("drawCounts", "tr__count", "st.filter", '$("counts")', "noneText"):
        assert gone not in js, gone
    assert ".tr__count" not in CSS
    assert '$("coursePick").addEventListener("change", function () { loadCourse(this.value); });' in js
    assert "return st.grid.bar.ready.then(function () { return loadCourse(pick.value); });" in js


def test_the_download_sends_the_statuses_the_filter_shows():
    js = _whole("Training report", "js")
    assert 'return st.grid.bar.active().indexOf("status") >= 0 ? st.grid.bar.get("status") : [];' in js
    assert 'chosen.map(function (s) { return "&state=" + encodeURIComponent(s); }).join("")' in js
    assert "The search does not narrow the file." in js


def test_the_download_takes_several_statuses(monkeypatch, tmp_path, store):  # noqa: F811
    run = asyncio.run
    c = _report_client(monkeypatch, tmp_path)
    run(store.complete("u-ann", "Ann Root", "small", "1.0", {}))

    def names(query):
        r = c.get("/api/courses/report/download?course=small" + query)
        assert r.status_code == 200
        return [line.split(",")[0] for line in r.text.splitlines()[1:]]

    everyone = names("")
    assert "Ann Root" in everyone and len(everyone) > 1
    assert names("&state=completed") == ["Ann Root"]
    assert sorted(names("&state=completed&state=not_started")) == sorted(everyone)
    assert "Ann Root" not in names("&state=not_started")
    # An empty value is no filter, as it always was.
    assert names("&state=") == everyone


def test_the_report_still_leaves_out_the_training_sign_ins(monkeypatch, tmp_path, store):  # noqa: F811
    """The conversion is in the browser: who is listed stays the server's rule."""
    from courses import service
    assert service.left_out({"userName": "kitty.t@bma.test"}, frozenset(), "bma.test") is True
    assert service.left_out({"userName": "kitty"}, frozenset(), "bma.test") is False
    c = _report_client(monkeypatch, tmp_path)
    listed = [p["name"] for p in c.get("/api/courses/report/people?course=small").json()["people"]]
    assert listed == ["Ann Root", "Joe Mentor", "Kitty Cat"]


# --- My training record -----------------------------------------------------------------

def test_my_training_record_has_the_toolbar_with_no_filter_and_no_search():
    part = _js("My training record")
    assert DECLARED.findall(part) == [] and "filters:" not in part
    for text in ('host: $("recordBar"), noun: "completion|completions", search: false,',
                 'actions: $("recordActions"),',
                 "st.grid.bar.drawn({ shown: rows.length, total: rows.length });",
                 'key: "courses.record", sort: [{ col: "completed", dir: "desc" }],'):
        assert text in part, text
    assert "You have not completed a course yet." in part
    page = _whole("My training record", "html")
    for gone in ('id="countText"', "trc__count", 'id="noneText"'):
        assert gone not in page and gone not in _whole("My training record", "js"), gone
    panel = _html("My training record")
    assert panel.index('id="recordBar"') < panel.index('id="recordActions"') < panel.index('id="grid"')
    assert 'id="printBtn">Print</button>' in panel and 'id="downloadBtn">Download CSV</button>' in panel


def test_the_toolbar_is_left_out_of_the_printed_record():
    page = _whole("My training record", "html")
    assert '<div id="recordBar" class="trc__noprint"></div>' in page
    assert '<p class="tr__msg trc__noprint" id="barMsg" role="status"></p>' in page
    block = CSS[CSS.index("@media print"):]
    assert ".trc__noprint" in block


# --- filters that take several values (#139, task 2; FILTER_SEVERAL) ----------------------
#
# The Training center's own declarations on the shared toolbar's model, the
# setting off and on. Before #139 Status and Reminder compared the whole list
# of ticked values with one text and hid every course.

def _center_filters() -> str:
    return """
var data = { appName: "Client Management", courses: [
  { id: "a", status: { state: "not_started" }, reminder: { key: "due" },   applicationNames: ["Client Management"], teams: ["Mentor Team"] },
  { id: "b", status: { state: "in_progress" }, reminder: { key: "" },      applicationNames: ["Client Management", "My Email"], teams: ["Mentor Team", "Staff"] },
  { id: "c", status: { state: "completed" },   reminder: { key: "again" }, applicationNames: ["Analytics"], teams: ["Staff"] },
  { id: "d", status: { state: "completed" },   reminder: { key: "off" },   applicationNames: [], teams: [] },
] };
""" + cut("courses/frontend/assets/center.js", "  function union(key)", "  // What the search reads of a course")


CENTER_SINGLE = {
    "status": {"not_started": ["a"], "in_progress": ["b"], "completed": ["c", "d"]},
    "reminder": {"due": ["a"], "again": ["c"], "off": ["d"], "none": ["b"]},
    "application": {"Client Management": ["a", "b"], "My Email": ["b"], "Analytics": ["c"]},
    "team": {"Mentor Team": ["a", "b"], "Staff": ["b", "c"]},
}

CENTER_STEPS = """
const single = %s;
out = { single: {} };
for (const key of Object.keys(single)) out.single[key] = each(CENTER_FILTERS, key, Object.keys(single[key]), data.courses);
// An application's Training button: the address names one application (addressFilters).
const visit = B.model(CENTER_FILTERS);
visit.fromMemory({ bar: 1, values: { status: MANY ? ["completed"] : "completed", team: "Staff" } });
const took = visit.fromAddress({ application: data.appName });
out.button = [took, visit.get("application"), visit.get("status"), visit.get("team"), shown(visit, data.courses), visit.names()];
if (MANY) {
  const two = (key, values) => shown(pick(CENTER_FILTERS, key, values), data.courses);
  out.two = { status: two("status", ["not_started", "completed"]), reminder: two("reminder", ["due", "none"]),
              application: two("application", ["My Email", "Analytics"]), team: two("team", ["Mentor Team", "Staff"]) };
}
"""


def _center():
    import json
    return both(_center_filters(), CENTER_STEPS % json.dumps(CENTER_SINGLE))


def test_the_training_center_takes_one_value_as_before_with_the_setting_off():
    off, on = _center()
    assert off["single"] == CENTER_SINGLE, "off: each choice shows the courses it showed at v0.486.0"
    assert on["single"] == CENTER_SINGLE, "on: one ticked value shows what the one choice showed"
    assert "two" not in off


def test_the_training_center_status_shows_a_course_in_any_ticked_state():
    """Hid every course before: `c.status.state === ["not_started", "completed"]`."""
    assert _center()[1]["two"]["status"] == ["a", "c", "d"]


def test_the_training_center_reminder_passes_a_reminder_or_none():
    """Hid every course before. Due with None: a group ("no reminder") and a value."""
    assert _center()[1]["two"]["reminder"] == ["a", "b"]


def test_the_training_center_application_and_team_show_any_ticked_value():
    two = _center()[1]["two"]
    assert two["application"] == ["b", "c"]
    assert two["team"] == ["a", "b", "c"]


def test_a_training_button_still_opens_the_center_on_one_application():
    """UI-31: ?app=<route> sets the Application filter alone for the visit;
    the remembered filters are set aside. One application, in both states."""
    off, on = _center()
    assert off["button"] == [True, "Client Management", "", "", ["a", "b"], ["Application"]]
    assert on["button"] == [True, ["Client Management"], [], [], ["a", "b"], ["Application"]]
    js = (ROOT / "courses/frontend/assets/center.js").read_text()
    assert "return data && data.appName ? { application: data.appName } : {};" in js, "one value, never a list"
    assert 'a.href = "/courses/?app=" + encodeURIComponent(route);' in (ROOT / "frontend/shared/training.js").read_text()
