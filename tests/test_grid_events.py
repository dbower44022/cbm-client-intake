"""Event Administration's grids on the one shared toolbar and filter panel
(UI-STANDARDS.md UI-5, UI-22, UI-31; prds/grid-standard-plan.md, rulings GS1
to GS11).

Four grids: the events list (one filter, Show, with a starting view), an
event's Registrants (the search and Status), the attendee-to-client conversion
report (one filter, Period, a list of steps the server answers) and an
event's Campaigns (no filter). The History tab was converted with the shared
History panel; the Feedback tab is ``frontend/shared/feedback.js``'s.

``GRIDS`` holds each grid's part of the page and of the script, in the shape
of ``CONVERTED`` in ``tests/test_grid_toolbar.py``; the guard there is run
here over the same parts, so this file stands before those entries are added.
The filters' rules run under node against the real shared piece."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.filter_several_pages import both
from tests.test_grid_toolbar import SEVERAL, _page, _part, _pure

ROOT = Path(__file__).resolve().parent.parent
FRONT = ROOT / "events" / "frontend"
PAGE = (FRONT / "index.html").read_text()
APP = (FRONT / "app.js").read_text()
CSS = (FRONT / "styles.css").read_text()

GRIDS = {
    "Events list": {
        "html": ("events/frontend/index.html", '<section class="ev__panel" id="listPanel"', "<!-- ========================== REPORTS"),
        "js": ("events/frontend/app.js", "// --- the events list's toolbar and filter", "/* ---------- detail ---------- */"),
    },
    "Event conversions": {
        "html": ("events/frontend/index.html", '<section class="ev__panel" id="reportsPanel"', "<!-- =========================== DETAIL"),
        "js": ("events/frontend/app.js", "// --- the conversion grid's toolbar and filter", "/* ---------- presenters (Track F, F4)"),
    },
    "Event registrants": {
        "html": ("events/frontend/index.html", '<div class="ev__tabpanel" data-panel="registrants"', "<!-- Check-in is sized"),
        "js": ("events/frontend/app.js", "// --- the registrants' toolbar and filter", "/* The emails this registrant has received"),
    },
    "Event campaigns": {
        "html": ("events/frontend/index.html", '<div class="ev__tabpanel ev__campaigns"', "<!-- ============================ MODALS"),
        "js": ("events/frontend/app.js", "function campSortValue", "var MEASURE_WORDS"),
    },
}

DECLARED = re.compile(r'\{ key: "(\w+)", label: "([^"]+)", kind: "(\w+)"')


def _declared(name):
    return DECLARED.findall(_part(GRIDS[name]["js"]))


# --- the guard, as tests/test_grid_toolbar.py runs it over CONVERTED ------------------

def test_the_page_loads_the_shared_piece():
    assert 'href="/shared/gridbar.css"' in PAGE
    assert PAGE.index('src="/shared/dropmenu.js"') < PAGE.index('src="/shared/gridbar.js"') < PAGE.index('src="/shared/grid.js"')


@pytest.mark.parametrize("name", sorted(GRIDS))
def test_a_grid_writes_no_filter_control_or_footer_button_of_its_own(name):
    html = _part(GRIDS[name]["html"])
    for banned in ("<select", "<details", 'type="search"', 'type="text"', 'type="date"', 'type="number"',
                   "<datalist", "Clear filters", "Reset filters", "More filters", "Previous", "Next ›",
                   "▾", "aria-haspopup"):
        assert banned not in html, f"{name}: the page has its own {banned}"
    js = _part(GRIDS[name]["js"])
    for banned in ("CBMGrid.filterChips(", "CBMGrid.multiFilter(", "CBMGrid.countText(", "CMList.", "localStorage.setItem",
                   '"Clear filters"', '"Clear search"', '"Clear sort"', '"Reset columns"', '"Reset filters"',
                   'el("select"', 'createElement("select")', 'type = "checkbox"', 'type = "search"', 'type = "date"',
                   "cbm-filter--on", "saveFilters(", "onFilters"):
        assert banned not in js, f"{name}: the script writes its own {banned}"
    assert "toolbar: {" in js, f"{name}: no toolbar declared"


def test_the_old_controls_are_gone_from_the_page_the_script_and_the_stylesheet():
    for gone in ('id="searchBox"', 'id="scopeFilter"', 'id="listCount"', 'id="listEmpty"', 'id="regSearch"', 'id="regEmpty"',
                 'id="repFrom"', 'id="repTo"', 'id="repRun"', 'id="repStatus"', 'id="repConvEmpty"', 'id="campEmpty"',
                 "ev__controls", "ev__filter", "ev__search", "ev__count", "ev__empty"):
        assert gone not in PAGE, gone
    # Both versions of each grid are gone: the one behind UI_GRIDS and the one without.
    for gone in ("uiOn", "uiSetup", "uiChips", "uiSaveScope", "uiRememberedScope", "cbm-ui-grids", "state.scope", "state.search",
                 "scopeChosen", "statusAfter", "regCount", "repStatus", "CBMGrid.matches(", "CBMGrid.queryWords(",
                 "CBMGrid.highlightRow(", "function ensureGrids"):
        assert gone not in APP, gone
    for gone in (".ev__controls", ".ev__filter", ".ev__search", ".ev__count", ".ev__empty"):
        assert gone not in CSS, gone
    # The one search that stays is the Check-in roster's: a short list, not a grid (UI-31).
    assert PAGE.count('type="search"') == 1 and 'id="checkinSearch"' in PAGE


def test_every_grid_has_its_toolbar_above_it_and_its_own_actions_inside():
    for name, bar, actions, table, buttons in (
            ("Events list", "eventBar", "eventActions", "eventGrid", ("newEventBtn", "reportsBtn", "refreshBtn")),
            ("Event registrants", "regBar", "regActions", "regTable", ("addRegBtn",)),
            ("Event campaigns", "campBar", "campActions", "campTable", ("campRefreshBtn",))):
        html = _part(GRIDS[name]["html"])
        assert html.index(f'id="{bar}"') < html.index(f'id="{actions}"') < html.index(f'id="{table}"'), name
        block = html[html.index(f'id="{actions}"'):html.index(f'id="{table}"')]
        assert [b for b in buttons if f'id="{b}"' in block] == list(buttons), name
        assert f'host: $("{bar}")' in APP and f'actions: $("{actions}")' in APP, name
    conv = _part(GRIDS["Event conversions"]["html"])
    # The period drives the totals too, so its toolbar leads the panel.
    assert conv.index('id="convBar"') < conv.index('id="repTotals"') < conv.index('id="repConvTable"')
    assert 'host: $("convBar")' in APP
    # Nothing sits below a grid: no line of text follows any of the four tables.
    for table in ("eventGrid", "repConvTable", "regTable", "campTable"):
        after = PAGE[PAGE.index("</table>", PAGE.index(f'id="{table}"')):]
        assert re.match(r"</table>\s*</div>\s*(</div>|</section>|<section class=\"ev__people\")", after), table


# --- the events list ----------------------------------------------------------------

def test_the_events_list_declares_one_filter_show_with_a_starting_view():
    assert _declared("Events list") == [("show", "Show", "several")], "several values, marked with what it was (#139)"
    part = _part(GRIDS["Events list"]["js"])
    for text in ('kind: "several", was: "one", start: SHOW_START, options: SHOW_CHOICES', 'var SHOW_START = "published";',
                 'key: "events.list", sort: EVENT_SORT',
                 'toolbar: { host: $("eventBar"), noun: "event|events", filters: EVENT_FILTERS, text: eventText,',
                 'empty: "No events yet."',
                 "eventGrid.bar.drawn({ shown: rows.length, total: state.events.length, tbody: body });",
                 "await eventGrid.bar.ready;"):
        assert text in part, text
    # The choices, in the old list's order; All events is the list's "no filter" choice.
    assert re.findall(r'\{ value: "(\w+)", label: "([^"]+)" \}', part[:part.index("var EVENT_FILTERS")]) == [
        ("review", "Needs review"), ("published", "Shown or scheduled"), ("upcoming", "Upcoming"), ("past", "Past")]


def test_needs_review_takes_over_once_a_visit_and_is_never_written_to_the_memory():
    part = _part(GRIDS["Events list"]["js"])
    choose = part[part.index("  function chooseShow() {"):part.index("  function visibleEvents() {")]
    # Over the remembered choice, when an event waits; never again once chosen.
    assert choose.index("if (showSettled) return;") < choose.index('eventGrid.bar.visit("show", "review")')
    # Set for this visit only (bar.visit): bar.set would save the switch as the member's own choice.
    assert "eventGrid.bar.set(" not in part and "bar.model" not in choose
    assert 'if (state.events.some(needsReview)) eventGrid.bar.visit("show", "review");' in choose
    # A remembered Needs review, alone, with nothing to review opens on the starting view.
    assert 'var held = CBMGridBar.listOf(eventGrid.bar.get("show"));' in choose
    assert 'else if (held.length === 1 && held[0] === "review") eventGrid.bar.visit("show", SHOW_START);' in choose
    # An address that names Show wins (UI-31).
    assert 'if (new URLSearchParams(window.location.search).has("show")) return;' in choose
    assert "onChange: function () { showSettled = true; renderList(); }" in part
    # The choice's own text says how many events wait.
    assert 'var words = waiting ? "Needs review (" + waiting + ")" : "Needs review";' in part
    assert "if (SHOW_CHOICES[0].label !== words) { SHOW_CHOICES[0].label = words; eventGrid.bar.refresh(); }" in part


def _show_filters() -> str:
    part = _part(GRIDS["Events list"]["js"])
    return part[part.index("  var SHOW_START"):part.index("  // What the search reads")]


def test_the_show_filter_under_the_shared_model():
    got = _pure("function needsReview(e) { return !e.publishToWebsite && !!e.recordingUrl; }\n" + _show_filters() + r"""
const rows = [
  { id: "shown-past", publishToWebsite: true, state: { key: "public" }, startsAtUtc: "2020-01-01T15:00:00Z" },
  { id: "shown-next", publishToWebsite: true, state: { key: "public" }, startsAtUtc: "2999-01-01T15:00:00Z" },
  { id: "hidden", publishToWebsite: false, state: { key: "hidden" }, startsAtUtc: "2020-02-01T15:00:00Z" },
  { id: "review", publishToWebsite: false, state: { key: "hidden" }, recordingUrl: "https://x", startsAtUtc: "2020-03-01T15:00:00Z" },
  { id: "undated", publishToWebsite: true, state: { key: "internal" } },
];
const m = B.model(EVENT_FILTERS);
const ids = () => rows.filter(r => m.passes(r)).map(r => r.id);
const out = { start: [m.get("show"), ids(), m.atStart(), m.hasStart(), m.names()] };
for (const v of ["review", "upcoming", "past"]) { m.set("show", v); out[v] = ids(); }
m.set("show", "nonsense"); out.junk = m.get("show");
m.showEverything(); out.everything = [m.get("show"), ids().length, m.names()];
m.set("show", "past"); m.search("x"); m.clear(); out.cleared = [m.get("show"), m.search(), m.atStart()];
out.memory = (m.set("show", "upcoming"), m.toMemory());
console.log(JSON.stringify(out));
""")
    assert got["start"] == ["published", ["shown-past", "shown-next", "undated"], True, True, ["Show"]]
    assert got["review"] == ["review"]
    assert got["upcoming"] == ["shown-next"]
    assert got["past"] == ["shown-past", "hidden", "review"]
    assert got["junk"] == "", "a value outside the list is never accepted"
    assert got["everything"] == ["", 5, []], "Show everything gives All events"
    assert got["cleared"] == ["published", "", True], "Clear returns to the starting view"
    assert got["memory"] == {"bar": 1, "values": {"show": "upcoming"}}


# --- registrants --------------------------------------------------------------------

def test_registrants_declare_the_search_and_one_filter_status():
    assert _declared("Event registrants") == [("status", "Status", "several")]
    part = _part(GRIDS["Event registrants"]["js"])
    for text in ('field: "attendanceStatus"', 'var REG_STATUSES = ["Registered", "Waitlisted", "Attended", "No-Show", "Cancelled"];',
                 'toolbar: { host: $("regBar"), noun: "registrant|registrants", filters: REG_FILTERS, text: registrantText,',
                 'address: false, empty: "Nobody has registered yet."', "regGrid.bar.ready.then(redraw);",
                 "return regGrid.bar.test(r);"):
        assert text in part, text
    assert "regGrid.bar.drawn({ shown: rows.length, total: (state.current.registrations || []).length, tbody: body });" in APP
    # The statuses are the application's own (events/config.py), in the order a registration moves through them.
    from events import config as cfg
    assert {cfg.REG_REGISTERED, cfg.REG_WAITLISTED, cfg.REG_ATTENDED, cfg.REG_NO_SHOW, cfg.REG_CANCELLED} == {
        "Registered", "Waitlisted", "Attended", "No-Show", "Cancelled"}


def test_the_status_filter_under_the_shared_model():
    part = _part(GRIDS["Event registrants"]["js"])
    filters = part[part.index("  var REG_STATUSES"):part.index("  function registrantText")]
    got = _pure("""
var state = { current: { registrations: [
  { id: 1, attendanceStatus: "Registered" }, { id: 2, attendanceStatus: "Attended" },
  { id: 3, attendanceStatus: "On Hold" }, { id: 4, attendanceStatus: null }] } };
""" + filters + r"""
const m = B.model(REG_FILTERS), rows = state.current.registrations;
const ids = () => rows.filter(r => m.passes(r)).map(r => r.id);
const out = { choices: B.optionsOf(REG_FILTERS[0]).map(o => o.value), none: ids(), hasStart: m.hasStart() };
m.set("status", ["Attended", "On Hold"]); out.two = ids(); out.names = m.names();
m.clear(); out.cleared = ids();
console.log(JSON.stringify(out));
""")
    # A status only this event's registrations hold is offered after the known five.
    assert got["choices"] == ["Registered", "Waitlisted", "Attended", "No-Show", "Cancelled", "On Hold"]
    assert got["none"] == [1, 2, 3, 4] and got["hasStart"] is False, "no box ticked means no filter"
    assert got["two"] == [2, 3] and got["names"] == ["Status"]
    assert got["cleared"] == [1, 2, 3, 4]


# --- attendee-to-client conversion ----------------------------------------------------

def test_the_conversion_report_declares_a_period_of_steps_the_server_answers():
    assert _declared("Event conversions") == [("period", "Period", "steps")]
    part = _part(GRIDS["Event conversions"]["js"])
    assert re.findall(r'\{ value: "(\w+)", label: "([^"]+)" \}', part[:part.index("var CONV_FILTERS")]) == [
        ("30", "Last 30 days"), ("90", "Last 90 days"), ("12m", "Last 12 months"), ("year", "This year"),
        ("lastyear", "Last year")]
    for text in ('kind: "steps", start: PERIOD_START, options: PERIODS', 'var PERIOD_START = "12m";',
                 "param: function (value) { return periodRange(value); }",
                 'toolbar: { host: $("convBar"), noun: "conversion|conversions", filters: CONV_FILTERS, text: conversionText,',
                 # A search narrows the rows already here; only a new period asks the server.
                 'if (info && info.why === "search") drawConversions(); else runReports();',
                 "var range = convGrid.bar.params();",
                 'api("/reports/program" + qs)', 'api("/reports/conversion" + qs)',
                 "if (asked !== reportRun) return;",
                 "var all = convGrid.bar.get(\"period\") ? null : convRows.length;"):
        assert text in part, text


def test_the_period_steps_as_the_server_s_start_and_end():
    part = _part(GRIDS["Event conversions"]["js"])
    code = part[part.index("  var PERIOD_START"):part.index("  function conversionText")]
    got = _pure(code + r"""
const today = new Date(2026, 11, 14, 9, 30);   // 14 December 2026, local
const out = {};
for (const step of ["30", "90", "12m", "year", "lastyear", ""]) out[step || "all"] = periodRange(step, today);
const m = B.model(CONV_FILTERS);
out.start = [m.get("period"), m.hasStart(), Object.keys(m.params()).sort()];
m.showEverything(); out.everything = [m.get("period"), m.params()];
console.log(JSON.stringify(out));
""")
    assert got["30"] == {"start": "2026-11-14", "end": "2026-12-14"}
    assert got["90"] == {"start": "2026-09-15", "end": "2026-12-14"}
    # The opening period is the twelve months the old From and To boxes opened on.
    assert got["12m"] == {"start": "2025-12-14", "end": "2026-12-14"}
    # A period that runs to the present ends today: an event still to come is never "held".
    assert got["year"] == {"start": "2026-01-01", "end": "2026-12-14"}
    assert got["lastyear"] == {"start": "2025-01-01", "end": "2025-12-31"}
    assert got["all"] == {"end": "2026-12-14"}
    assert got["start"] == ["12m", True, ["end", "start"]]
    assert got["everything"] == ["", {}], "All time sends no start; the page still ends it today"
    assert "if (!range.end) range = periodRange(\"\");" in part


def test_the_server_reads_the_period_the_page_sends():
    from events.reporting import _in_period
    assert _in_period("2026-12-14 15:00:00", "2026-11-14", "2026-12-14")
    assert not _in_period("2026-12-15 15:00:00", "2026-11-14", "2026-12-14")
    assert _in_period("2019-03-01 15:00:00", "", "2026-12-14") and not _in_period("2027-01-01 15:00:00", "", "2026-12-14")
    router = (ROOT / "events" / "router.py").read_text()
    assert router.count('request: Request, start: str = "", end: str = ""') == 2


# --- an event's Campaigns -------------------------------------------------------------

def test_an_events_campaigns_have_the_count_refresh_and_options_and_no_filter():
    assert _declared("Event campaigns") == []
    part = _part(GRIDS["Event campaigns"]["js"])
    for text in ('toolbar: { host: $("campBar"), noun: "campaign|campaigns", search: false, address: false,',
                 'actions: $("campActions"),', "No campaign promotes this event yet.",
                 "campGrid.bar.drawn({ shown: rows.length, total: rows.length, tbody: tb });"):
        assert text in part, text
    assert "filters:" not in part


# --- what is left alone ---------------------------------------------------------------

def test_the_history_and_feedback_tabs_are_left_to_their_shared_panels():
    assert 'key: "events.history"' in APP and "CBMHistory.mount($(\"eventHistory\")" in APP
    assert 'key: "events.feedback"' in APP and "CBMFeedback.mount($(\"eventFeedback\")" in APP


def test_the_local_copy_serves_the_real_page_with_canned_answers():
    script = (ROOT / "scripts" / "dev" / "grid_events_preview.py").read_text()
    for text in ('FILES / "events/frontend/index.html"', '"/events/api/reports/conversion"', '"/api/portal/preferences/{key}"',
                 "Nothing here reaches a live system."):
        assert text in script, text


# --- Show takes several values (#139, task 2; FILTER_SEVERAL) -------------------------------

SHOW_ROWS = r"""
function needsReview(e) { return !e.publishToWebsite && !!e.recordingUrl; }
const rows = [
  { id: "shown-past", publishToWebsite: true, state: { key: "public" }, startsAtUtc: "2020-01-01T15:00:00Z" },
  { id: "shown-next", publishToWebsite: true, state: { key: "public" }, startsAtUtc: "2999-01-01T15:00:00Z" },
  { id: "hidden", publishToWebsite: false, state: { key: "hidden" }, startsAtUtc: "2020-02-01T15:00:00Z" },
  { id: "review", publishToWebsite: false, state: { key: "hidden" }, recordingUrl: "https://x", startsAtUtc: "2020-03-01T15:00:00Z" },
  { id: "undated", publishToWebsite: true, state: { key: "internal" } },
  { id: "hidden-next", publishToWebsite: false, state: { key: "hidden" }, startsAtUtc: "2999-02-01T15:00:00Z" },
];
"""

SHOW_SINGLE = {"review": ["review"], "published": ["shown-past", "shown-next", "undated"],
               "upcoming": ["shown-next", "hidden-next"], "past": ["shown-past", "hidden", "review"]}


def _show():
    return both(SHOW_ROWS + _show_filters(), """
const open = B.model(EVENT_FILTERS);
out = { start: [open.get("show"), shown(open, rows), open.hasStart(), open.atStart()],
        single: each(EVENT_FILTERS, "show", ["review", "published", "upcoming", "past"], rows) };
if (MANY) {
  const two = (values) => shown(pick(EVENT_FILTERS, "show", values), rows);
  out.two = { reviewPast: two(["review", "past"]), reviewUpcoming: two(["review", "upcoming"]),
              shownUpcoming: two(["published", "upcoming"]) };
  const m = B.model(EVENT_FILTERS); m.showEverything(); out.everything = [m.get("show"), shown(m, rows).length, m.names()];
  m.clear(); out.cleared = [m.get("show"), m.atStart()];
}
""")


def test_show_takes_one_value_as_before_with_the_setting_off():
    off, on = _show()
    assert off["start"] == ["published", SHOW_SINGLE["published"], True, True]
    assert on["start"] == [["published"], SHOW_SINGLE["published"], True, True], "opens with Shown or scheduled ticked"
    assert off["single"] == SHOW_SINGLE, "off: each choice shows the events it showed at v0.486.0"
    assert on["single"] == SHOW_SINGLE, "on: one ticked choice shows what the one choice showed"


def test_show_passes_an_event_that_fits_any_ticked_choice():
    """Showed every event before, so the filter did nothing: no `show === …`
    matched a list, and the test fell through to `return true`. Needs review
    with Past is the plan's pair."""
    two = _show()[1]["two"]
    assert two["reviewPast"] == ["shown-past", "hidden", "review"]
    assert two["reviewUpcoming"] == ["shown-next", "review", "hidden-next"]
    assert two["shownUpcoming"] == ["shown-past", "shown-next", "undated", "hidden-next"]


def test_show_everything_and_clear_still_work_with_several_values():
    on = _show()[1]
    assert on["everything"] == [["review", "published", "upcoming", "past"], 6, []], "every box ticked: no filter (UI-31)"
    assert on["cleared"] == [["published"], True], "Clear returns to Shown or scheduled"


def _visit(on: bool, events: str, remembered):
    """The page's own chooseShow against the real toolbar."""
    part = _part(GRIDS["Events list"]["js"])
    choose = part[part.index("  function chooseShow() {"):part.index("  function visibleEvents() {")]
    before = ("window.location = { search: '', pathname: '/events/' };\n"
              "function needsReview(e) { return !e.publishToWebsite && !!e.recordingUrl; }\n"
              "var state = { events: " + events + " }, eventGrid = null, showSettled = false;\n"
              + _show_filters() + choose)
    answers = {}
    if remembered is not None:
        answers["/api/portal/preferences/grid.events.list"] = {"value": {"filters": {"bar": 1, "values": {"show": remembered}}}}
    return _page("""
      eventGrid = CBMGrid.enhance(table, { key: "events.list", toolbar: { host: barHost, noun: "event|events",
        filters: EVENT_FILTERS, onChange: function () {} } });
      await eventGrid.bar.ready;
      var before = eventGrid.bar.get("show");
      chooseShow();
      var after = eventGrid.bar.get("show");
      chooseShow();                                    // once a visit
      await wait(900);
      out = { before: before, after: after, again: eventGrid.bar.get("show"),
              saved: PUTS.filter(function (p) { return p.body && p.body.value && p.body.value.filters; })
                .map(function (p) { return p.body.value.filters.values.show; }) };
    """, body_class=SEVERAL if on else "", answers=answers, before=before)


WAITING = '[{ id: 1, publishToWebsite: false, recordingUrl: "https://x" }, { id: 2, publishToWebsite: true }]'
NONE_WAITING = '[{ id: 2, publishToWebsite: true }]'


def test_the_visit_still_shows_needs_review_alone_and_is_never_saved():
    """Event Administration turns Show to Needs review ALONE for the visit
    while an event waits, over whatever the member had ticked, and the switch
    is not written to the member's memory."""
    off = _visit(False, WAITING, "past")
    on = _visit(True, WAITING, ["past", "upcoming"])
    assert (off["before"], off["after"], off["again"]) == ("past", "review", "review")
    assert (on["before"], on["after"], on["again"]) == (["past", "upcoming"], ["review"], ["review"])
    assert off["saved"] == [] and on["saved"] == [], "the visit is never saved"


def test_a_remembered_needs_review_alone_with_nothing_to_review_opens_on_the_starting_view():
    off = _visit(False, NONE_WAITING, "review")
    on = _visit(True, NONE_WAITING, ["review"])
    old = _visit(True, NONE_WAITING, "review")          # a choice remembered before the change
    assert off["after"] == "published" and on["after"] == ["published"] and old["after"] == ["published"]
    assert off["saved"] == on["saved"] == []
    # With another choice ticked beside it the list is not empty for that reason: left as the member set it.
    beside = _visit(True, NONE_WAITING, ["review", "past"])
    assert beside["after"] == ["review", "past"]
