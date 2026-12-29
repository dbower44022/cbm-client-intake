"""Client, Partner and Funder Management's grids, and the shared Feedback
tab, on the one shared toolbar and filter panel (UI-STANDARDS.md UI-5, UI-31,
UI-38; prds/grid-standard-plan.md, rulings GS1 to GS11).

One script serves the three applications, so one declaration converts all
three; Partner and Funder Management never differ. This file names each
grid's declaration, the controls that are gone, and runs the guard of
``tests/test_grid_toolbar.py`` over the entries below, which the coordinator
adds to ``CONVERTED`` there."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests import test_grid_toolbar as toolbar

ROOT = Path(__file__).resolve().parent.parent
FRONT = ROOT / "sessions" / "frontend"
PAGE = (FRONT / "index.html").read_text()
APP = (FRONT / "app.js").read_text()
CSS = (FRONT / "styles.css").read_text()
FEEDBACK = (ROOT / "frontend" / "shared" / "feedback.js").read_text()

BLOCK = ("sessions/frontend/app.js", "// --- the grids' toolbars and filters (UI-31)",
         "// The record list's heading follows the domain's columns")

#: The entries for ``CONVERTED`` in tests/test_grid_toolbar.py.
SESSIONS_CONVERTED = {
    "Sessions record list": {
        "html": ("sessions/frontend/index.html", '<section id="listView"', "<!-- Detail of one record"),
        "js": BLOCK,
    },
    "Sessions record tabs": {
        "html": ("sessions/frontend/index.html", '<div class="sx__dpanel" data-dpanel="sessions"',
                 "<!-- Contributions: the funder ledger"),
        "js": BLOCK,
    },
    "Sessions funder tabs": {
        "html": ("sessions/frontend/index.html", '<div class="sx__dpanel" data-dpanel="contributions"',
                 "<!-- Communications: email inbox"),
        "js": BLOCK,
    },
    "Sessions communications and documents": {
        "html": ("sessions/frontend/index.html", '<div class="sx__dpanel" data-dpanel="communications"',
                 '<input type="file" id="docFile"'),
        "js": BLOCK,
    },
    "Feedback tab": {
        "html": ("sessions/frontend/index.html", '<div class="sx__dpanel" data-dpanel="feedback"',
                 "<!-- Evaluations (Business Evaluation"),
        "js": ("frontend/shared/feedback.js", "    function paint() {", "    function closeDialog()"),
    },
}

DECLARED = re.compile(r'\{ key: "(\w+)", label: "([^"]+)", kind: "(\w+)"')
BLOCK_JS = toolbar._part(BLOCK)


@pytest.mark.parametrize("name", sorted(SESSIONS_CONVERTED))
def test_the_guard_of_the_shared_toolbar_passes(name, monkeypatch):
    monkeypatch.setitem(toolbar.CONVERTED, name, SESSIONS_CONVERTED[name])
    toolbar.test_a_converted_page_loads_the_shared_piece(name)
    toolbar.test_a_converted_page_writes_no_filter_control_or_footer_button_of_its_own(name)


def _grid(table):
    """One grid's declaration, from its name to the next declaration."""
    start = BLOCK_JS.index('declareGrid("' + table + '"')
    end = BLOCK_JS.find("declareGrid(", start + 10)
    return BLOCK_JS[start:end if end > 0 else len(BLOCK_JS)]


# --- the record list -------------------------------------------------------------------

def test_the_record_list_declares_status_manager_and_mail():
    part = _grid("recordsTable")
    assert DECLARED.findall(part) == [("status", "Status", "several"), ("manager", "Manager", "one"),
                                      ("mail", "Mail", "one")]
    for text in ('host: "recordsBar", actions: "recordsActions", noun: gridNoun(), search: true',
                 "options: function () { return gridStatuses(records, config && config.statusKey); }",
                 "when: function () { return !!(config && config.statusKey); }",
                 # One choice only: it keeps one value, and says why (#139).
                 'kind: "one", why: "one-choice", options: [{ value: "unread", label: "Unread only" }]',
                 "when: function () { return anyUnread; }"):
        assert text in part, text
    # One noun per application, and one memory per application.
    for text in ('"partner|partners"', '"funder|funders"', '"engagement|engagements"', 'key: SLUG + "." + spec.key'):
        assert text in BLOCK_JS, text
    # The rows that pass the filters are drawn; the search reads what the grid shows.
    for text in ('records.filter(function (r) { return gridTest("recordsTable", r); })',
                 'gridDrawn("recordsTable", records.length);', "b.prune(body)",
                 'var bar = gridBar("recordsTable");\n    if (bar) bar.refresh();'):
        assert text in APP, text


def test_the_record_list_has_no_control_of_its_own():
    part = toolbar._part(SESSIONS_CONVERTED["Sessions record list"]["html"])
    assert part.index('id="recordsBar"') < part.index('id="recordsActions"') < part.index('id="recordsTable"')
    assert 'id="refreshBtn"' in part and 'id="addRecordBtn"' in part
    for gone in ('id="search"', 'id="statusFilter"', 'id="statusFilterWrap"', 'id="unreadOnly"', 'id="unreadFilterWrap"',
                 'id="count"', 'id="emptyState"', "sx__filters"):
        assert gone not in PAGE, gone
    for gone in ("uiListSetup", "uiListSync", "uiListChips", "uiListEmpty", "uiStatusBox", "refreshStatusFilter",
                 "statusFilter", "unreadOnly", "function matches(r)", '"Showing "'):
        assert gone not in APP, gone
    for gone in (".sx__filters", ".sx__statusfilter", ".sx__unreadfilter", ".sx__count"):
        assert gone not in CSS, gone


# --- on a record --------------------------------------------------------------------------

@pytest.mark.parametrize("table,noun", [
    ("sessionsTable", "session|sessions"), ("inboxTable", "conversation|conversations"),
    ("evlTable", "evaluation|evaluations"), ("evlItemsTable", "action item|action items"),
    ("docsTable", "document|documents"), ("speTable", "event|events"), ("speAttTable", "company|companies"),
    ("spcTable", "campaign|campaigns"), ("ctbTable", "contribution|contributions"), ("grtTable", "grant|grants"),
    ("ctbPeriodTable", "period|periods"), ("grtDelivTable", "deliverable|deliverables"),
])
def test_a_grid_with_no_filter_has_the_count_and_options(table, noun):
    part = _grid(table)
    assert 'noun: "' + noun + '"' in part
    assert "filters:" not in part and "search: true" not in part
    assert 'gridDrawn("' + table + '"' in APP


def test_referred_clients_declare_status_and_a_search():
    part = _grid("rclTable")
    assert DECLARED.findall(part) == [("status", "Status", "several")]
    assert 'field: "status"' in part and "search: true" in part
    assert 'options: function () { return gridStatuses(rcl.rows, "status"); }' in part
    assert 'rcl.rows.filter(function (r) { return gridTest("rclTable", r); })' in APP
    assert 'gridDrawn("rclTable", rcl.rows.length);' in APP
    for gone in ('id="rclStatus"', 'id="rclSearch"', 'id="rclCount"', 'id="noRcl"', "rcl__bar"):
        assert gone not in PAGE and gone not in APP, gone
    assert "refreshRclStatusFilter" not in APP and ".rcl__" not in CSS


def test_a_clients_events_have_a_search_and_no_filter():
    part = _grid("evtTable")
    assert "search: true" in part and "filters:" not in part
    assert 'gridDrawn("evtTable", evt.rows.length);' in APP
    for gone in ('id="evtSearch"', 'id="evtCount"', 'id="noEvt"', "evt__bar"):
        assert gone not in PAGE and gone not in APP, gone
    assert ".evt__" not in CSS


def test_documents_keep_include_archived_as_an_item_of_options():
    part = _grid("docsTable")
    for text in ('host: "docsBar"', 'actions: "docPickBtn"',
                 '{ label: "Include archived", ticked: docArchived,',
                 "run: function () { docArchived = !docArchived; if (docsOn() && currentDetail) loadDocuments(); }"):
        assert text in part, text
    assert 'function docListQuery() { return docArchived ? "?includeArchived=true" : ""; }' in APP
    for gone in ("docIncludeArchived", "docArchivedToggle", "sx__doc-archtoggle", "Loading documents"):
        assert gone not in PAGE and gone not in APP and gone not in CSS, gone
    assert PAGE.index('id="docsBar"') < PAGE.index('id="docsTable"')


def test_attendance_keeps_show_names_as_an_item_of_options():
    part = _grid("speAttTable")
    for text in ('actions: ["speAttCopy", "speAttCsv", "speAttClose"]',
                 '{ label: "Show names", ticked: attNames, run: function () { attNames = !attNames; paintAtt(); } }'):
        assert text in part, text
    # The names stay out of the grid, the copied text and the download until it is chosen.
    assert 'if (attNames) cols.push({ key: "names", label: "People" });' in APP and "var names = attNames;" in APP
    for gone in ("speAttNames", "att__names", "speAttEmpty"):
        assert gone not in PAGE and gone not in APP and gone not in CSS, gone


def test_the_pages_own_buttons_ride_in_the_toolbar():
    assert 'actions: ["addEmailsBtn", "composeBtn"]' in _grid("inboxTable")
    assert 'actions: "speAttAll"' in _grid("speTable")


def test_a_table_built_at_each_paint_has_the_toolbar_too():
    for text in ('gridFresh(table, "contacts." + (isClient ? "client" : "cbm"), "contact|contacts", "No contacts on file.");',
                 'gridFresh(table, "attendees", "attendee|attendees");',
                 'toolbar: { noun: noun, search: false, empty: empty }'):
        assert text in APP, text
    # The card's head no longer carries a count of its own.
    assert 'cardHeadEl(contactsCfg().label || "Client Contacts");' in APP


def test_no_grid_keeps_an_empty_line_or_a_plain_grid_of_its_own():
    for gone in ("noSessions", "noEvl", "noEvlItems", "noSpe", "noSpc", "noCtb", "noGrt", "noGrtDeliv"):
        assert 'id="' + gone + '"' not in PAGE and '$("' + gone + '")' not in APP, gone
    # Every grid goes through the declarations: none is enhanced without a toolbar.
    assert APP.count("CBMGrid.enhance(") == 2
    assert not re.search(r'fitGrid\("\w+", ', APP)
    for table in re.findall(r'declareGrid\("(\w+)"', BLOCK_JS):
        assert "bar:" in _grid(table), table


def test_a_grid_is_enhanced_when_first_used_and_steps_aside_while_it_waits():
    for text in ("if (sharedGrids[id]) return sharedGrids[id];", "function gridWait(id) {", "function gridOff(id) {",
                 "if (g.bar && spec.repaint && (spec.bar.filters || []).length) g.bar.ready.then("):
        assert text in BLOCK_JS, text


# --- the Feedback tab (three hosts, one drawing) ----------------------------------------

def test_the_feedback_answers_have_the_count_and_options():
    for text in ('toolbar: { host: bar, noun: "response|responses", search: false, empty: "No feedback yet." }',
                 "grid.bar.drawn({ shown: rows.length, total: rows.length, tbody: tbody })",
                 'function paintSummary() { sumEl.textContent = opts.figures ? summaryText(rows, true) : ""; }'):
        assert text in FEEDBACK, text
    assert 'el("p", "fb__empty", "No feedback yet.")' not in FEEDBACK
    # Every host of the panel loads the shared piece.
    for page in ("sessions/frontend/index.html", "mentoradmin/frontend/index.html", "events/frontend/index.html"):
        html = (ROOT / page).read_text()
        assert "/shared/gridbar.css" in html and "/shared/dropmenu.js" in html and "/shared/gridbar.js" in html, page
