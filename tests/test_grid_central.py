"""Central services' grids and the chapter's My reports grids on the one shared
toolbar and filter panel (UI-STANDARDS.md UI-5, UI-22, UI-31;
prds/grid-standard-plan.md, rulings GS1 to GS11).

``GRIDS`` names each grid's part of its page and of its script, in the shape
of ``CONVERTED`` in ``tests/test_grid_toolbar.py``, where the coordinator adds
them; until then this file holds them to the same guard. It also names each
grid's declared filters, the count each reports, and the controls that are
gone."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.test_grid_toolbar import CONVERTED, _part

ROOT = Path(__file__).resolve().parent.parent
CENTRAL = ROOT / "central" / "frontend"
REPORTING = ROOT / "reporting" / "frontend"
PAGE = (CENTRAL / "index.html").read_text()
APP = (CENTRAL / "app.js").read_text()
REPORTS = (CENTRAL / "reports.js").read_text()
CSS = (CENTRAL / "styles.css").read_text()
MY_PAGE = (REPORTING / "index.html").read_text()
MY_APP = (REPORTING / "app.js").read_text()
MY_CSS = (REPORTING / "styles.css").read_text()

GRIDS = {
    "Central reports": {
        "html": ("central/frontend/index.html", '<section id="reportsView"', "<!-- One report (phase 4"),
        "js": ("central/frontend/reports.js", "// --- the grid's toolbar and filters", "// --- one report"),
    },
    "Central chapters": {
        "html": ("central/frontend/index.html", "<!-- The chapters (phase 1)", "<!-- One chapter. -->"),
        "js": ("central/frontend/app.js", "// --- the chapters grid", "// --- one chapter"),
    },
    "Central people": {
        "html": ("central/frontend/index.html", "<!-- The people list (phase 2)", "<!-- The central system's own history"),
        "js": ("central/frontend/app.js", "// --- the people grid", "// --- granting and removing roles"),
    },
    "Central history": {
        "html": ("central/frontend/index.html", "<!-- The central system's own history", "<!-- The chapters (phase 1)"),
        "js": ("central/frontend/app.js", "// --- the central system's own history", "// --- claiming the administrator role"),
    },
    "My reports": {
        "html": ("reporting/frontend/index.html", "<!-- My reports: every report the member filed", "<!-- Across the network"),
        "js": ("reporting/frontend/app.js", "/* --- the grids' toolbars and filters", "/* --- one of the member's own reports"),
    },
    "Across the network": {
        "html": ("reporting/frontend/index.html", "<!-- Across the network", "<!-- One of the member's own reports"),
        "js": ("reporting/frontend/app.js", "/* --- the grids' toolbars and filters", "/* --- one of the member's own reports"),
    },
}

DECLARED = re.compile(r'\{ key: "(\w+)", label: "([^"]+)", kind: "(\w+)"')


def _spec(name):
    return CONVERTED.get(name) or GRIDS[name]


def _declared(name):
    return DECLARED.findall(_part(_spec(name)["js"]))


# --- the guard, as tests/test_grid_toolbar.py holds every converted page to it ---------

@pytest.mark.parametrize("name", sorted(GRIDS))
def test_the_page_loads_the_shared_piece(name):
    page = (ROOT / _spec(name)["html"][0]).read_text()
    assert 'href="/shared/gridbar.css"' in page
    assert page.index('src="/shared/dropmenu.js"') < page.index('src="/shared/gridbar.js"') < page.index('src="/shared/grid.js"')


@pytest.mark.parametrize("name", sorted(GRIDS))
def test_the_grid_writes_no_filter_control_count_or_drop_down_of_its_own(name):
    html = _part(_spec(name)["html"])
    for banned in ("<select", "<details", 'type="search"', 'type="text"', 'type="date"', 'type="number"', "<datalist",
                   "Clear filters", "Reset filters", "More filters", "Previous", "Next ›", "▾", "aria-haspopup",
                   "cs__count", "cs__empty", "rr__empty"):
        assert banned not in html, f"{name}: the page has its own {banned}"
    js = _part(_spec(name)["js"])
    for banned in ("CBMGrid.filterChips(", "CBMGrid.multiFilter(", "CBMGrid.countText(", "CBMGrid.rowMatches(",
                   "CBMGrid.highlightRow(", "localStorage.setItem", '"Clear filters"', '"Clear search"', '"Clear sort"',
                   '"Reset columns"', '"Reset filters"', 'el("select"', 'createElement("select")', 'type = "checkbox"',
                   'type = "search"', 'type = "date"', "saveFilters(", "onFilters", "wireMenu(", "fillSelect("):
        assert banned not in js, f"{name}: the script writes its own {banned}"
    assert "toolbar: " in js


# --- Central services: Reports ----------------------------------------------------------

def test_central_reports_declares_six_labelled_filters():
    assert _declared("Central reports") == [
        ("kind", "Kind", "one"), ("status", "Status", "one"), ("chapter", "Chapter", "one"),
        ("priority", "Priority", "one"), ("owner", "Owner", "one"), ("target", "Target release", "one")]
    part = _part(_spec("Central reports")["js"])
    for text in ('host: $("reportsBar"), noun: "report|reports", filters: REPORT_FILTERS, actions: $("reportsActions")',
                 # Open and Closed stay choices of Status, beside each status by name.
                 '[{ value: "open", label: "Open" }, { value: "closed", label: "Closed" }]',
                 'return v === "open" ? !r.closed : v === "closed" ? !!r.closed : r.status === v;',
                 '{ value: "none", label: "No priority" }', '[{ value: "me", label: "Me" }, { value: "none", label: "No owner" }]',
                 '{ value: "missed", label: "Missed its target" }, { value: "outofturn", label: "Out of turn" }',
                 # "?chapter=<id>" opens a chapter's page, so the filter has another name in the address.
                 'address: "reportChapter"',
                 # the remembered filters are in place before the first rows are drawn
                 'Promise.all([CS.api("/reports"), ensureGrid().bar.ready])',
                 "if (!grid.bar.test(r)) return;", "var shown = grid.bar.prune(body);",
                 "grid.bar.drawn({ shown: shown, total: list.length, tbody: body });"):
        assert text in part, text


def test_central_reports_filters_in_the_browser_and_asks_the_server_for_nothing_new():
    """The central API's versioning rule (central/CLAUDE.md): the conversion
    changes nothing a chapter and the central system say to each other, and
    the page's own list request carries no filter."""
    assert 'CS.api("/reports")' in REPORTS
    assert "params()" not in REPORTS and "server: true" not in REPORTS
    assert "params()" not in MY_APP and "server: true" not in MY_APP
    assert 'api("/mine")' in MY_APP and 'api("/network")' in MY_APP


def test_central_reports_loses_its_own_lists_search_and_empty_box():
    panel = _part(_spec("Central reports")["html"])
    assert panel.index('id="reportsAlerts"') < panel.index('id="reportsBar"') < panel.index('id="viewReportBtn"') \
        < panel.index('id="reportsGrid"')
    for gone in ('id="reportsFilters"', 'id="fKind"', 'id="fStatus"', 'id="fChapter"', 'id="fPriority"', 'id="fOwner"',
                 'id="fTarget"', 'id="reportsClear"', 'id="reportsSearch"', 'id="reportsSearchClear"', 'id="reportsEmpty"'):
        assert gone not in PAGE, gone
    for gone in ("fillFilters", "activeFilters", "drawClearButton", "drawEmpty", "function passes(", "reportsSearch",
                 '": All"', "Nothing is filtered"):
        assert gone not in REPORTS, gone
    assert "cs__filters" not in CSS and "cs__count" not in CSS
    # A press with no row chosen still says why (UI-8).
    assert 'CS.message("Choose a report", "Choose a report in the list first: click its row.")' in REPORTS


# --- Central services: Chapters, People, History -----------------------------------------

def test_chapters_has_the_count_its_buttons_and_one_other_actions_menu():
    assert _declared("Central chapters") == []
    part = _part(_spec("Central chapters")["js"])
    for text in ('host: $("chaptersBar"), noun: "chapter|chapters", search: false, actions: $("chaptersActions")',
                 'menu: { label: "Other Actions", items: function () {',
                 'return [{ label: "Edit", run: function () { var c = chosen(); if (c) openEdit(c); } }].concat(chapterItems(chosen));',
                 "grid.bar.drawn({ shown: rows.length, total: rows.length, tbody: body });"):
        assert text in part, text
    panel = _part(_spec("Central chapters")["html"])
    assert panel.index('id="chaptersBar"') < panel.index('id="addBtn"') < panel.index('id="viewBtn"') < panel.index('id="grid"')
    for gone in ('id="count"', 'id="empty"', 'id="listMenuBtn"', 'id="listMenu"'):
        assert gone not in PAGE, gone
    assert "listMenuBtn" not in APP


def test_people_has_the_count_a_search_and_one_other_actions_menu():
    assert _declared("Central people") == []
    part = _part(_spec("Central people")["js"])
    for text in ('host: $("peopleBar"), noun: "person|people", actions: $("peopleActions"), onChange: drawPeople',
                 'menu: { label: "Other Actions", items: function () {',
                 '{ label: "Remove a role", run: function () { var p = chosenPerson(); if (p) askRemove(p); } }',
                 '{ label: "Hand over their reports", run: function () { var p = chosenPerson(); if (p) askHandOver(p); } }',
                 "var shown = peopleGrid.bar.prune(body);",
                 "peopleGrid.bar.drawn({ shown: shown, total: rows.length, tbody: body });"):
        assert text in part, text
    panel = _part(_spec("Central people")["html"])
    assert panel.index('id="peopleBar"') < panel.index('id="grantBtn"') < panel.index('id="peopleGrid"')
    for gone in ('id="peopleCount"', 'id="peopleEmpty"', 'id="peopleMenuBtn"', 'id="peopleMenu"'):
        assert gone not in PAGE, gone
    assert "peopleMenuBtn" not in APP


def test_history_has_the_count_a_search_and_options():
    assert _declared("Central history") == []
    part = _part(_spec("Central history")["js"])
    for text in ('host: $("historyBar"), noun: "entry|entries", onChange: function () { drawHistory(); }',
                 "var shown = historyGrid.bar.prune(body);",
                 "historyGrid.bar.drawn({ shown: shown, total: rows.length, tbody: body });"):
        assert text in part, text
    # No menu of its own, so the shared piece gives it Options (GS10).
    assert "menu:" not in part
    panel = _part(_spec("Central history")["html"])
    assert panel.index('id="historyBar"') < panel.index('id="historyGrid"')
    for gone in ('id="historyCount"', 'id="historyEmpty"'):
        assert gone not in PAGE, gone


def test_a_record_page_keeps_its_own_other_actions():
    """A chapter's page and a report's page are records, not grids: their
    Other Actions menus stay the page's own."""
    for kept in ('id="chMenuBtn"', 'id="rpMenuBtn"'):
        assert kept in PAGE, kept
    assert 'wireMenu($("chMenuBtn"), $("chMenu")' in APP and 'CS.wireMenu($("rpMenuBtn"), $("rpMenu"), menuItems);' in REPORTS


# --- the chapter's side: My reports and Across the network -------------------------------

def test_my_reports_and_across_the_network_declare_their_filters():
    part = _part(_spec("My reports")["js"])
    mine = part[part.index("var MINE_FILTERS"):part.index("var NETWORK_FILTERS")]
    network = part[part.index("var NETWORK_FILTERS"):part.index("var specs")]
    assert DECLARED.findall(mine) == [("kind", "Kind", "one"), ("status", "Status", "one")]
    assert DECLARED.findall(network) == [("kind", "Kind", "one"), ("status", "Status", "one"), ("follow", "Following", "one")]
    for text in ("when: canFollow",                      # only where the central system offers following
                 'filters: which === "mine" ? MINE_FILTERS : NETWORK_FILTERS',
                 'host: $(which + "Bar"), noun: "report|reports", actions: $(which + "Actions")',
                 'grids[which] = CBMGrid.enhance($(which + "Grid"), { key: "reporting." + which, toolbar: specs[which] });',
                 'function drawMine() { gridOf("mine").bar.ready.then(paintMine); }',
                 'function drawNetwork() { gridOf("network").bar.ready.then(paintNetwork); }',
                 "var shown = g.bar.prune(body);", "g.bar.drawn({ shown: shown, total: total, tbody: body });",
                 # what an empty list says follows whether the central system answered (CS20)
                 "specs[which].empty = emptyText;",
                 '"Your reports cannot be shown while central services are unavailable."'):
        assert text in part, text


def test_my_reports_loses_its_own_lists_search_and_empty_boxes():
    for name, bar, button, grid in (("My reports", "mineBar", "viewMineBtn", "mineGrid"),
                                    ("Across the network", "networkBar", "viewNetworkBtn", "networkGrid")):
        panel = _part(_spec(name)["html"])
        assert panel.index(f'id="{bar}"') < panel.index(f'id="{button}"') < panel.index(f'id="{grid}"')
    for gone in ('id="mKind"', 'id="mStatus"', 'id="nKind"', 'id="nStatus"', 'id="nFollow"', 'id="mineClear"',
                 'id="networkClear"', 'id="mineSearch"', 'id="networkSearch"', 'id="mineSearchClear"',
                 'id="networkSearchClear"', 'id="mineEmpty"', 'id="networkEmpty"'):
        assert gone not in MY_PAGE, gone
    for gone in ("wireBar", "clearButton", "clearFilters", "function matches(", "function words(", "function active(",
                 '": All"', "Nothing is filtered"):
        assert gone not in MY_APP, gone
    assert "is-filtered" not in MY_CSS and "rr__empty" not in MY_CSS and "rr__bar" not in MY_CSS
    # The two tabs switch what the page shows; they are not filters and stay.
    assert 'id="tabMine"' in MY_PAGE and 'id="tabNetwork"' in MY_PAGE


def test_the_local_copy_serves_every_converted_grid():
    script = (ROOT / "scripts/dev/grid_central_preview.py").read_text()
    for text in ("/central/api/reports", "/central/api/chapters", "/central/api/people", "/central/api/history",
                 "/reporting/api/mine", "/reporting/api/network", "/api/portal/preferences/{key}"):
        assert text in script, text
