"""Analytics' grids on the one shared toolbar and filter panel
(UI-STANDARDS.md UI-5, UI-31, UI-38; prds/grid-standard-plan.md, rulings GS1
to GS12).

The Manage view's metric library and pages list declare their filters; its
Suggestions list and a dashboard's tables (the ``rows`` result shape, the
ranked list and the two-field table) have no filter, so their toolbar is the
count and Options. On the home page a dashboard's table is a plain list
(ruling GS12). The Manage view keeps Doug's action rules
(``tests/test_analytics_manage_actions.py``).

The parts of the page and its scripts each grid owns are named here, in the
shape ``tests/test_grid_toolbar.py`` keeps in ``CONVERTED``; the guard that
runs over that list is repeated here for these three, so it holds before they
are added there."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.filter_several_pages import both, cut, marks
from tests.test_grid_toolbar import _part

ROOT = Path(__file__).resolve().parent.parent
FRONT = ROOT / "analytics" / "frontend"
PAGE = (FRONT / "index.html").read_text()
APP = (FRONT / "app.js").read_text()
AGENT = (FRONT / "agent.js").read_text()
CSS = (FRONT / "styles.css").read_text()
CHARTS = (ROOT / "frontend" / "shared" / "charts.js").read_text()

#: The entries for ``CONVERTED`` in tests/test_grid_toolbar.py.
GRIDS = {
    "Analytics metric library": {
        "html": ("analytics/frontend/index.html", '<div id="mPanelMetrics">', '<div id="mPanelPages"'),
        "js": ("analytics/frontend/app.js", "// --- the metric library's toolbar and filters", "// --- row actions: a button"),
    },
    "Analytics pages": {
        "html": ("analytics/frontend/index.html", '<div id="mPanelPages"', "<!-- Charts viewers asked an author to add"),
        "js": ("analytics/frontend/app.js", "// --- the pages list's toolbar and filters", "function resetPage(p) {"),
    },
    "Analytics suggestions": {
        "html": ("analytics/frontend/index.html", '<div id="mPanelSuggestions"', "<!-- The Analytics agent's chat pane"),
        "js": ("analytics/frontend/agent.js", "// --- the Manage view's Suggestions tab", "function boot(session) {"),
    },
}

DECLARED = re.compile(r'\{ key: "(\w+)", label: "([^"]+)", kind: "(\w+)"')


def _declared(name):
    return DECLARED.findall(_part(GRIDS[name]["js"]))


def test_the_page_loads_the_shared_piece():
    assert 'href="/shared/gridbar.css"' in PAGE
    assert PAGE.index('src="/shared/dropmenu.js"') < PAGE.index('src="/shared/gridbar.js"') < PAGE.index('src="/shared/grid.js"')
    assert PAGE.index('src="/shared/grid.js"') < PAGE.index('src="/shared/charts.js"')


@pytest.mark.parametrize("name", sorted(GRIDS))
def test_a_grid_writes_no_filter_control_or_footer_button_of_its_own(name):
    """The guard of tests/test_grid_toolbar.py, word for word."""
    html = _part(GRIDS[name]["html"])
    for banned in ("<select", "<details", 'type="search"', 'type="text"', 'type="date"', 'type="number"',
                   "<datalist", "Clear filters", "Reset filters", "More filters", "Previous", "Next ›"):
        assert banned not in html, f"{name}: the page has its own {banned}"
    js = _part(GRIDS[name]["js"])
    for banned in ("CBMGrid.filterChips(", "CBMGrid.multiFilter(", "CBMGrid.countText(", "CMList.", "localStorage.setItem",
                   '"Clear filters"', '"Clear search"', '"Clear sort"', '"Reset columns"', '"Reset filters"',
                   'el("select"', 'createElement("select")', 'type = "checkbox"', 'type = "search"', 'type = "date"',
                   "cbm-filter--on", "saveFilters(", "onFilters"):
        assert banned not in js, f"{name}: the script writes its own {banned}"
    assert "▾" not in html and "aria-haspopup" not in html


# --- the metric library ---------------------------------------------------------------

def test_the_metric_library_declares_its_five_filters():
    # Four take several values, marked with what they were; On a page is a
    # Yes or No question in other words and keeps one value (#139).
    assert _declared("Analytics metric library") == [
        ("entity", "Record type", "several"), ("applies", "Applies to", "several"), ("source", "Source", "several"),
        ("used", "On a page", "one"), ("shape", "Shape", "several")]
    part = _part(GRIDS["Analytics metric library"]["js"])
    assert [(m[0], m[2], m[3]) for m in marks(part)] == [
        ("entity", "one", ""), ("applies", "one", ""), ("source", "one", ""), ("used", "", "yes-no"), ("shape", "one", "")]
    for text in ('CBMGrid.enhance($("metricTable"), { key: "analytics.metrics"',
                 'host: $("metricBar"), noun: "metric|metrics", filters: METRIC_FILTERS, text: libraryText',
                 'actions: $("metricActions")', "onChange: drawMetrics",
                 # the choices come from the rows; a metric's every "applies to" is matched
                 "options: metricEntityChoices", "options: metricAppliesChoices", "options: metricShapeChoices",
                 'field: "applies"', "applies: m.applies_to || [\"system\"]",
                 "var rows = all.filter(function (r) { return !bar || bar.test(r); });",
                 "bar.drawn({ shown: rows.length, total: all.length, tbody: tb });",
                 # the remembered filters are in place before the first drawing
                 "await grid.bar.ready; grid.bar.refresh();"):
        assert text in part, text


def test_the_metric_library_lost_its_own_controls():
    panel = _part(GRIDS["Analytics metric library"]["html"])
    assert panel.index('id="metricBar"') < panel.index('id="metricActions"') < panel.index('id="metricTable"')
    assert 'id="newMetricBtn"' in panel and 'id="deletedBuiltinsBtn"' in panel
    for gone in ('id="metricFilter"', 'id="mfSearch"', 'id="mfEntity"', 'id="mfApplies"', 'id="mfSource"', 'id="mfUsed"',
                 'id="mfShape"', 'id="mfClear"', 'id="mfCount"', 'id="metricList"'):
        assert gone not in PAGE, gone
    for gone in ("MF_SELECTS", "applyMetricFilter", "clearMetricFilter", "fillMetricFilter", "function fillSelect",
                 "metricEmpty", "UI_LISTS", "uiOn()", "uiRestorer", "uiSetupList", "onSearchInput", "function fitGrid",
                 "CBMGrid.matches(", "cbm-ui-grids"):
        assert gone not in APP, gone
    assert "an__mfilter" not in CSS and ".an__mf " not in CSS and "is-set" not in CSS


def test_deleted_built_ins_open_from_the_toolbar_and_nothing_sits_below_the_grid():
    """Nothing sits below a grid (UI-5): the list of deleted built-ins is a
    pop-up opened from a button that is always there (UI-8, UI-10)."""
    for text in ('$("deletedBuiltinsBtn").onclick = openDeletedBuiltins;', "function openDeletedBuiltins() {",
                 "No built-in metric is deleted.", 'openModal("Deleted built-ins", list, []);',
                 "restoreBuiltin(m.key, m.name);"):
        assert text in APP, text
    part = _part(GRIDS["Analytics metric library"]["js"])
    assert "host.appendChild(" not in part and "insertBefore(" not in part
    assert "below the library" not in APP


# --- the pages list -------------------------------------------------------------------

def test_the_pages_list_declares_its_two_filters():
    assert _declared("Analytics pages") == [("scope", "Where it appears", "several"), ("source", "Source", "several")]
    part = _part(GRIDS["Analytics pages"]["js"])
    assert [(m[0], m[2]) for m in marks(part)] == [("scope", "one"), ("source", "one")]
    for text in ('CBMGrid.enhance($("pageTable"), { key: "analytics.pages"',
                 'host: $("pageBar"), noun: "page|pages", filters: PAGE_FILTERS, text: libraryText',
                 'actions: $("pageActions")', "onChange: drawPages", "options: pageScopeChoices", "options: SOURCE_CHOICES",
                 "bar.drawn({ shown: rows.length, total: all.length, tbody: tb });"):
        assert text in part, text
    panel = _part(GRIDS["Analytics pages"]["html"])
    assert panel.index('id="pageBar"') < panel.index('id="newPageBtn"') < panel.index('id="pageTable"')
    for gone in ('id="pageFilter"', 'id="pfSearch"', 'id="pfScope"', 'id="pfSource"', 'id="pfClear"', 'id="pfCount"',
                 'id="pageList"'):
        assert gone not in PAGE, gone
    for gone in ("PF_SELECTS", "applyPageFilter", "clearPageFilter", "fillPageFilter", "pageEmpty", "Tip: Edit a built-in page"):
        assert gone not in APP, gone


def test_the_manage_view_keeps_its_row_actions():
    """Doug's action rules stand: each row an Edit button and Other actions,
    every action a pop-up, messages through notice()."""
    for text in ('rowActions("Edit", function () { openMetricEditor(m); }', 'rowActions("Edit", function () { openPageEditor(p); }',
                 '"Other actions ▾"', "function confirmAction(", "function notice(msg) {"):
        assert text in APP, text
    assert "confirm(" not in APP.replace("confirmAction(", "") and "alert(" not in APP


# --- Suggestions ----------------------------------------------------------------------

def test_suggestions_has_the_count_and_options_and_no_filter():
    assert _declared("Analytics suggestions") == []
    part = _part(GRIDS["Analytics suggestions"]["js"])
    for text in ('CBMGrid.enhance($("suggestionTable"), { key: "analytics.suggestions"',
                 'host: $("suggestionBar"), noun: "suggestion|suggestions", search: false',
                 'empty: "No suggestions. When a viewer asks an author to add an agent chart, it is listed here."',
                 "grid.bar.drawn({ shown: rows.length, total: rows.length, tbody: tb });",
                 "CBMAnalytics.notice(e.message)"):
        assert text in part, text
    assert "filters:" not in part
    panel = _part(GRIDS["Analytics suggestions"]["html"])
    assert panel.index('id="suggestionBar"') < panel.index('id="suggestionTable"')
    assert 'id="suggestionList"' not in PAGE and "notice: notice," in APP


# --- a dashboard's tables -------------------------------------------------------------

TABLE_GRID = CHARTS[CHARTS.index("function tableGrid("):CHARTS.index("// --- stat ---")]


def test_every_dashboard_table_goes_through_one_piece():
    """The rows table, the ranked list and the two-field table each hand
    their table to tableGrid, which alone decides what the table becomes.
    None of the three calls the shared grid itself, so none can keep a
    status line below itself."""
    assert CHARTS.count("CBMGrid.enhance(") == 2, "only tableGrid makes a dashboard table a grid"
    assert TABLE_GRID.count("CBMGrid.enhance(") == 2
    for text in ('tableGrid(table, gridKey, panel, rows.length);',
                 'tableGrid(table, "analytics.rank." + ((panel && panel.key) || "preview"), panel, items.length, panel && panel.noun);',
                 'tableGrid(table, "analytics.matrix." + ((panel && panel.key) || "preview"), panel, rows.length);',
                 'renderTable(host, data, ctx, "analytics.rows." + (panel.key || "preview"), panel);',
                 'renderBreakdown(host, data, viz, { earlier: cmp && cmp.items, drill: drill, panel: panel });',
                 'renderRanked(host, items, data.format, drill, extra && extra.panel);',
                 'renderMatrix(host, data, viz, drill, panel);'):
        assert text in CHARTS, text
    assert "filters:" not in CHARTS
    # A dashboard's page-level controls are not grid filters and stay.
    for kept in ('id="rangeSelect"', 'id="compareSelect"', 'id="filterBar"', 'id="refreshBtn"'):
        assert kept in PAGE, kept


def test_a_table_is_a_grid_only_where_the_toolbars_script_is_loaded():
    """The home page loads the grid without gridbar.js; there a dashboard
    table is a plain list (ruling GS12). Everywhere else it is a grid on
    the standard: hosted by the panel's own menu, else under the toolbar."""
    for text in ("if (!window.CBMGrid || !window.CBMGridBar) return;",
                 "var hostMenu = panel && panel._hostMenu;",
                 "hostMenu.grid(window.CBMGrid.enhance(table, { key: key, toolbar: { hosted: true } }), count, noun);",
                 'noun = noun || "record|records";',
                 'toolbar: { noun: noun, search: false, address: false } });',
                 "if (grid && grid.bar) grid.bar.drawn({ shown: count, total: count });"):
        assert text in TABLE_GRID, text
    grid = (ROOT / "frontend" / "shared" / "grid.js").read_text()
    assert "var barOn = !!opts.toolbar && !hosted && !!root.CBMGridBar;" in grid
    assert "if (!barOn && !hosted) host.insertAdjacentElement(\"afterend\", status);" in grid
    home = (ROOT / "portal" / "frontend" / "index.html").read_text()
    assert "/shared/charts.js" in home and "/shared/grid.js" in home and "/shared/gridbar.js" not in home


#: A stand-in page for charts.js: enough of a document to draw a table, and
#: a CBMGrid that only records what it was asked for.
CHARTS_PAGE = r"""
function Node(tag) { this.tagName = String(tag).toUpperCase(); this.children = []; this.attrs = {}; this.className = "";
  this.textContent = ""; this.style = {}; var self = this;
  this.classList = { add: function (c) { self.className = (self.className + " " + c).trim(); } }; }
Node.prototype.appendChild = function (c) { c.parentNode = this; this.children.push(c); return c; };
Node.prototype.removeChild = function (c) { this.children.splice(this.children.indexOf(c), 1); return c; };
Node.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); };
Node.prototype.getAttribute = function (k) { return k in this.attrs ? this.attrs[k] : null; };
Node.prototype.addEventListener = function () {};
Object.defineProperty(Node.prototype, "firstChild", { get: function () { return this.children[0] || null; } });
var document = { createElement: function (t) { return new Node(t); }, createElementNS: function (n, t) { return new Node(t); } };
var CALLS = [], DRAWN = [], HOSTED = [];
var window = { CBMGrid: { enhance: function (table, opts) { CALLS.push({ tag: table.tagName, key: opts.key, toolbar: opts.toolbar || null });
  return { bar: opts.toolbar && !opts.toolbar.hosted ? { drawn: function (d) { DRAWN.push(d); } } : null,
           choices: function () { return [{ label: "Clear sort" }, { label: "Reset columns" }]; } }; } } };
var PANELS = {
  rows: { key: "waiting", viz: "table", result: { shape: "rows", data: { columns: [{ key: "name", label: "Client" }, { key: "n", label: "Sessions", align: "right" }],
    rows: [{ name: "Riverside Bakery", n: 3 }, { name: "Lakewood Cycles", n: 9 }, { name: "Northside Print", n: 1 }] } } },
  rank: { key: "top", viz: "rank", result: { shape: "breakdown", data: { items: [{ label: "Priya", value: 4 }, { label: "Luis", value: 9 },
    { label: "Joe", value: 9 }, { label: "Dana", value: 1 }] } } },
  matrix: { key: "by", viz: "table", result: { shape: "matrix", data: { columns: ["Active", "Closed"],
    rows: [{ label: "Retail", values: [2, 5], total: 7 }, { label: "Food", values: [9, 0], total: 9 }] } } },
};
function draw(kind, menu, noun) {
  var host = new Node("div"), panel = JSON.parse(JSON.stringify(PANELS[kind]));
  if (noun) panel.noun = noun;
  if (menu) panel._hostMenu = { grid: function (g, n, noun) { var h = { n: n, choices: g.choices().map(function (c) { return c.label; }) };
    if (noun) h.noun = noun; HOSTED.push(h); } };
  window.CBMCharts.renderPanel(host, panel, {});
  var table = host.children.filter(function (c) { return c.tagName === "TABLE"; })[0];
  var body = table.children.filter(function (c) { return c.tagName === "TBODY"; })[0];
  var heads = table.children[0].children[0].children;
  return { children: host.children.map(function (c) { return c.tagName; }), cls: table.className,
           heads: heads.map(function (th) { return { text: th.textContent, tabindex: th.getAttribute("tabindex"), role: th.getAttribute("role") }; }),
           rows: body.children.map(function (tr) { return tr.children.map(function (td) { return td.textContent; }).join("|"); }) };
}
"""


def _charts(steps: str):
    from tests.test_grid_toolbar import _node
    return _node(CHARTS_PAGE + CHARTS + "\nvar out = null;\n" + steps + "\nconsole.log(JSON.stringify(out));")


def test_on_the_home_page_a_dashboard_table_is_a_plain_list_with_nothing_below():
    """Ruling GS12 (Doug, 12-15-26: "make home page tables plain lists").
    The home page loads grid.js and not gridbar.js. There none of the three
    kinds of table is made a grid: no heading sorts, no column resizes, and
    the table is the last thing in its panel's body: no status line, no
    Clear sort, no Reset columns. The rows stay in the metric's order."""
    out = _charts("""
      out = { rows: draw("rows"), rank: draw("rank"), matrix: draw("matrix"), calls: CALLS, drawn: DRAWN };
    """)
    assert out["calls"] == [] and out["drawn"] == [], "the shared grid was not asked for any home page dashboard table"
    for kind in ("rows", "rank", "matrix"):
        assert out[kind]["children"] == ["TABLE"], f"{kind}: nothing sits below the table"
        assert "cbm-grid" not in out[kind]["cls"]
        assert all(h["tabindex"] is None and h["role"] is None for h in out[kind]["heads"]), f"{kind}: a heading is not a control"
    assert out["rows"]["rows"] == ["Riverside Bakery|3", "Lakewood Cycles|9", "Northside Print|1"]
    assert out["rank"]["rows"] == ["1|Priya|4", "=2|Luis|9", "=2|Joe|9", "4|Dana|1"]
    assert out["matrix"]["rows"] == ["Retail|2|5|7", "Food|9|0|9"]
    # The home page still loads no toolbar script and draws no panel menu, and
    # My clients, which is not a dashboard table, keeps its hosted grid
    # (tests/test_grid_nofilter.py).
    page = (ROOT / "portal" / "frontend" / "index.html").read_text()
    assert "gridbar.js" not in page
    home = (ROOT / "portal" / "frontend" / "home.js").read_text()
    assert "panelMenu" not in home
    assert 'var grid = CBMGrid.enhance(table, { key: "home.clients", sort: [{ col: "client", dir: "asc" }],' in home


def test_a_panel_with_no_menu_gives_each_kind_of_table_the_toolbar():
    """Where gridbar.js is loaded and the panel has no Other actions of its
    own: the count and Options above the table, no filter, no search."""
    out = _charts("""
      window.CBMGridBar = {};
      var a = draw("rows"), b = draw("rank"), c = draw("matrix");
      out = { calls: CALLS, drawn: DRAWN, hosted: HOSTED, children: [a.children, b.children, c.children] };
    """)
    bar = {"noun": "record|records", "search": False, "address": False}
    assert out["calls"] == [{"tag": "TABLE", "key": "analytics.rows.waiting", "toolbar": bar},
                            {"tag": "TABLE", "key": "analytics.rank.top", "toolbar": bar},
                            {"tag": "TABLE", "key": "analytics.matrix.by", "toolbar": bar}]
    assert out["drawn"] == [{"shown": 3, "total": 3}, {"shown": 4, "total": 4}, {"shown": 2, "total": 2}]
    assert out["hosted"] == [] and out["children"] == [["TABLE"]] * 3, "charts.js puts nothing below the table"


def test_a_panel_with_its_own_menu_hosts_each_kind_of_table():
    """GS10: one drop-down, never two. A panel that has its own Other
    actions (CBMDrill.panelMenu: the Analytics application and a record's
    Analytics tab) hosts the table's grid, whichever of the three kinds it
    is: no toolbar row and no drop-down; its menu ends with a ruled line,
    Clear sort and Reset columns, and the count follows its title."""
    out = _charts("""
      window.CBMGridBar = {};
      draw("rows", true); draw("rank", true); draw("matrix", true);
      out = { calls: CALLS, drawn: DRAWN, hosted: HOSTED };
    """)
    assert [c["toolbar"] for c in out["calls"]] == [{"hosted": True}] * 3
    assert [c["key"] for c in out["calls"]] == ["analytics.rows.waiting", "analytics.rank.top", "analytics.matrix.by"]
    assert out["drawn"] == []
    assert out["hosted"] == [{"n": n, "choices": ["Clear sort", "Reset columns"], "noun": "record|records"} for n in (3, 4, 2)]
    menu = _drill("function panelMenu(", "// --- a record tab's filters")
    for text in ('var count = el("span", "and__panelcount"); count.hidden = true;',
                 'title.insertAdjacentElement("afterend", count)',
                 "return items.concat([{ line: true }], grid.choices().map(function (c) {",
                 'return { label: c.label, run: c.run, group: "Grid" };',
                 "panel._hostMenu = {",
                 'var w = String(noun || "record|records").split("|");',
                 'count.textContent = n === 1 ? "1 " + w[0] : Number(n).toLocaleString() + " " + (w[1] || w[0] + "s");'):
        assert text in menu, text
    # The menu is filled each time it opens, with the ruled line and the
    # Grid group a screen reader hears (UI-34).
    actions = _drill("function actionsMenu(", "function itemWords(")
    for text in ("if (ul.hidden) fill();", 'sep.setAttribute("role", "separator");',
                 'gul.setAttribute("role", "group"); gul.setAttribute("aria-label", it.group);'):
        assert text in actions, text
    # Every host draws the menu before the panel's chart, so the table finds it.
    hosts = {"analytics/frontend/app.js": ("CBMDrill.panelMenu(art.", "CBMCharts.renderPanel(body, panel,"),
             "sessions/frontend/app.js": ("CBMDrill.panelMenu(head2,", "CBMCharts.renderPanel(bodyEl, p, { pages"),
             "mentoradmin/frontend/app.js": ("CBMDrill.panelMenu(head,", "CBMCharts.renderPanel(bodyEl, p,"),
             "directory/frontend/record.js": ("CBMDrill.panelMenu(head,", "CBMCharts.renderPanel(bodyEl, p,")}
    for path, (first, second) in hosts.items():
        text = (ROOT / path).read_text()
        assert text.index(first) < text.index(second), path


def test_a_ranked_lists_count_names_what_it_ranks():
    """Doug's ruling 129 (d), 12-17-26: "Name what is counted ('8 mentors')".
    A ranked list's count takes the panel's noun, which the server gives a
    ranking whose record type it knows; the toolbar and the panel's own
    menu say it alike. With no noun, and on every other kind of table, the
    count says "records"."""
    out = _charts("""
      window.CBMGridBar = {};
      draw("rank", false, "mentor|mentors"); draw("rank", false); draw("rows", false, "mentor|mentors");
      draw("rank", true, "mentor|mentors"); draw("rank", true);
      out = { calls: CALLS.map(function (c) { return c.toolbar; }), hosted: HOSTED };
    """)
    assert [c.get("noun") for c in out["calls"][:3]] == ["mentor|mentors", "record|records", "record|records"]
    assert [h.get("noun") for h in out["hosted"]] == ["mentor|mentors", "record|records"]
    # The panel's own menu writes the count from the noun.
    from tests.test_grid_toolbar import _node
    menu = _drill("function panelMenu(", "// --- a record tab's filters")
    grid_fn = menu[menu.index("grid: function (g, n, noun) {"):menu.index("count.hidden = false;")]
    said = _node("var count = {}, grid = null;\nvar f = function (g, n, noun) {" + grid_fn.split("{", 1)[1]
                 + "return count.textContent; };\nconsole.log(JSON.stringify([f(null, 8, 'mentor|mentors'), f(null, 1, 'mentor|mentors'),"
                 " f(null, 1200, 'company|companies'), f(null, 6)]));")
    assert said == ["8 mentors", "1 mentor", "1,200 companies", "6 records"]


def test_the_server_names_a_rankings_noun_from_the_record_type_it_ranks():
    """analytics.builder.ranked_noun: the last link's record type, read from
    the CRM's metadata as the link's whole definition (never a scalar key),
    through one link or two; None for anything else, so the page says
    "records". The page render puts it on a ranked list's panel."""
    import asyncio

    from analytics.builder import ranked_noun

    class Espo:
        def __init__(self):
            self.asked = []

        async def metadata(self, key):
            self.asked.append(key)
            return {"entityDefs.CEngagement.links.mentorProfile": {"type": "belongsTo", "entity": "CMentorProfile"},
                    "entityDefs.CEngagement.links.account": {"type": "belongsTo", "entity": "Account"},
                    "entityDefs.CSession.links.room": {"type": "belongsTo", "entity": "CRoom"}}.get(key)

    def rank(entity, by, via=None):
        agg = {"kind": "rank", "by": by}
        if via:
            agg["via_entity"] = via
        return {"entity": entity, "definition": {"aggregation": agg}}

    espo = Espo()
    run = lambda row, e=espo: asyncio.run(ranked_noun(row, e))
    assert run(rank("CEngagement", ["mentorProfile"])) == "mentor|mentors"
    assert run(rank("CSession", ["engagement", "mentorProfile"], "CEngagement")) == "mentor|mentors"
    assert run(rank("CEngagement", ["account"])) == "company|companies"
    assert "entityDefs.CEngagement.links.mentorProfile" in espo.asked
    assert all(not k.endswith(".entity") for k in espo.asked), "never a scalar metadata key"
    # Unknown: a record type with no noun, a link the CRM does not describe,
    # two links without the record type between, a metric that is no
    # ranking, no metric row, and a CRM that fails.
    assert run(rank("CSession", ["room"])) is None
    assert run(rank("CEngagement", ["nothing"])) is None
    assert run(rank("CSession", ["engagement", "mentorProfile"])) is None
    assert run({"entity": "CEngagement", "definition": {"aggregation": {"kind": "group_by", "field": "x"}}}) is None
    assert run(None) is None

    class Broken:
        async def metadata(self, key):
            raise RuntimeError("down")

    assert run(rank("CEngagement", ["mentorProfile"]), Broken()) is None
    service = (ROOT / "analytics" / "service.py").read_text()
    for text in ('if panel.viz == "rank":', "noun = await ranked_noun(spec.drill_row(), espo)", 'out["noun"] = noun'):
        assert text in service, text


def test_only_the_home_page_draws_dashboards_without_the_toolbars_script():
    """Every page that loads charts.js and grid.js also loads gridbar.js,
    but the home page. A page added without it would show plain tables,
    which ruling GS12 gives only to the home page: decide before adding."""
    without = []
    for path in sorted(ROOT.glob("*/frontend/**/*.html")):
        text = path.read_text()
        if "/shared/charts.js" in text and "/shared/gridbar.js" not in text:
            without.append(str(path.relative_to(ROOT)))
    assert without == ["portal/frontend/index.html"]


# --- the drill-down pop-up ------------------------------------------------------------

DRILL = (ROOT / "frontend" / "shared" / "analytics-drill.js").read_text()


def _drill(start, end):
    return DRILL[DRILL.index(start):DRILL.index(end)]


def test_the_drill_down_has_the_toolbar_and_scrolls_where_the_script_is_loaded():
    part = _drill("// --- the drill-down's list on the grid standard", "// --- a page without the toolbar's script")
    for text in ("var barOn = !!(window.CBMGrid && window.CBMGridBar && first.rows.length);",
                 'window.CBMGrid.enhance(table, { key: "analytics.drill." + first.entity,',
                 'toolbar: { noun: "record|records", search: false, address: false,',
                 # GS10: one drop-down; Export to Excel is its record action
                 'menu: { label: "Other Actions", items: function () { return [{ label: "Export to Excel", run: exportRows }]; } }',
                 # UI-22: the count is of the whole list, and further rows load on scrolling
                 "grid.bar.drawn({ shown: whole != null ? whole : tbody.rows.length, total: whole });",
                 "loader = window.CBMGridBar.scrollLoad(table, async function () {",
                 "req.offset = next;", "return next != null;"):
        assert text in part, text
    for gone in ("Show more", "and__more", "actionsMenu(", "filters:", "saveFilters", "localStorage"):
        assert gone not in part, gone
    # A list still loading for an earlier figure stops when another opens.
    assert "if (loader) { loader.done(); loader = null; }" in DRILL


def test_the_drill_down_is_as_it_was_where_the_script_is_not_loaded():
    """The home page and Server Administration load the grid without
    gridbar.js: Show more and the header's Other actions stay."""
    part = _drill("// --- a page without the toolbar's script", "  function handler(base) {")
    for text in ('window.CBMGrid.enhance(table, { key: "analytics.drill." + first.entity });',
                 'el("button", "cbm-button cbm-button--secondary and__more", "Show more")',
                 'more.textContent = "Every record is shown"',
                 'actionsMenu(acts, [{ label: "Export to Excel", run: exportRows }]);'):
        assert text in part, text
    assert "toolbar:" not in part and "scrollLoad" not in part


def test_escape_closes_the_drop_down_before_the_pop_up():
    for text in ('menuWasOpen = !!dlg.querySelector(".cbm-drop__menu:not([hidden])");',
                 'dlg.addEventListener("cancel", function (ev) { if (menuWasOpen) { ev.preventDefault(); menuWasOpen = false; } });'):
        assert text in DRILL, text


def test_the_drill_down_answer_carries_the_whole_lists_size():
    from analytics import drill
    import inspect
    src = inspect.getsource(drill)
    assert '"total": self.total' in src and '"nextOffset": self.next_offset' in src
    assert drill.PAGE_SIZE <= 200, "a batch is never above the CRM's own limit"


# --- filters that take several values (#139, task 2; FILTER_SEVERAL) ----------------------
#
# The metric library's and the pages list's own declarations on the shared
# toolbar's model, the setting off and on. All are compared by `field`.

def _library_filters() -> str:
    return """
var NO_ENTITY = "(none)", NO_ENTITY_LABEL = "No record type", HOME_SCOPE = "My home page", HOME_SCOPE_LABEL = "My home page";
var SOURCE_CHOICES = [{ value: "builtin", label: "Built-in" }, { value: "custom", label: "Custom" }, { value: "override", label: "Changed built-in" }];
var SHAPE_LABELS = { scalar: "Number", series: "Trend", breakdown: "Breakdown", rows: "List" };
var state = { recordTypes: [{ entity: "CEngagement", label: "Engagement" }, { entity: "CSession", label: "Session" }],
  metricRows: [
    { id: "m1", entity: "CEngagement", applies: ["system"], source: "builtin", used: "yes", shape: "scalar" },
    { id: "m2", entity: "CSession", applies: ["system", "CMentorProfile"], source: "custom", used: "no", shape: "series" },
    { id: "m3", entity: "(none)", applies: ["CMentorProfile"], source: "builtin", used: "yes", shape: "rows" },
    { id: "m4", entity: "CSession", applies: ["My home page"], source: "override", used: "no", shape: "scalar" }],
  pageRows: [
    { id: "p1", scope: "system", source: "builtin" }, { id: "p2", scope: "CMentorProfile", source: "custom" },
    { id: "p3", scope: "My home page", source: "builtin" }, { id: "p4", scope: "CEngagement", source: "override" }] };
""" + cut("analytics/frontend/app.js", "  var SHAPE_ORDER", "  // What the search reads of a row") \
        + cut("analytics/frontend/app.js", "  function whereText(scope)", "  function pageGridOn()")


LIBRARY_SINGLE = {
    "entity": {"CEngagement": ["m1"], "CSession": ["m2", "m4"], "(none)": ["m3"]},
    "applies": {"system": ["m1", "m2"], "CMentorProfile": ["m2", "m3"], "My home page": ["m4"]},
    "source": {"builtin": ["m1", "m3"], "custom": ["m2"], "override": ["m4"]},
    "shape": {"scalar": ["m1", "m4"], "series": ["m2"], "rows": ["m3"]},
}
PAGES_SINGLE = {
    "scope": {"system": ["p1"], "CMentorProfile": ["p2"], "My home page": ["p3"], "CEngagement": ["p4"]},
    "source": {"builtin": ["p1", "p3"], "custom": ["p2"], "override": ["p4"]},
}

LIBRARY_STEPS = """
const single = %s, pages = %s;
out = { single: {}, pages: {}, used: {} };
for (const key of Object.keys(single)) out.single[key] = each(METRIC_FILTERS, key, Object.keys(single[key]), state.metricRows);
for (const key of Object.keys(pages)) out.pages[key] = each(PAGE_FILTERS, key, Object.keys(pages[key]), state.pageRows);
for (const v of ["yes", "no"]) { const m = pick(METRIC_FILTERS, "used", v); out.used[v] = [m.get("used"), shown(m, state.metricRows)]; }
if (MANY) {
  const two = (filters, rows, key, values) => shown(pick(filters, key, values), rows);
  out.two = { entity: two(METRIC_FILTERS, state.metricRows, "entity", ["CEngagement", "(none)"]),
              applies: two(METRIC_FILTERS, state.metricRows, "applies", ["CMentorProfile", "My home page"]),
              source: two(METRIC_FILTERS, state.metricRows, "source", ["custom", "override"]),
              shape: two(METRIC_FILTERS, state.metricRows, "shape", ["series", "rows"]),
              scope: two(PAGE_FILTERS, state.pageRows, "scope", ["system", "CEngagement"]),
              pageSource: two(PAGE_FILTERS, state.pageRows, "source", ["builtin", "override"]) };
}
"""


def _library():
    import json
    return both(_library_filters(), LIBRARY_STEPS % (json.dumps(LIBRARY_SINGLE), json.dumps(PAGES_SINGLE)))


def test_the_metric_library_and_pages_take_one_value_as_before_with_the_setting_off():
    off, on = _library()
    for got in (off, on):
        assert got["single"] == LIBRARY_SINGLE and got["pages"] == PAGES_SINGLE
        # On a page keeps one value in both states.
        assert got["used"] == {"yes": ["yes", ["m1", "m3"]], "no": ["no", ["m2", "m4"]]}
    assert "two" not in off


def test_the_metric_library_shows_a_metric_of_any_ticked_value():
    two = _library()[1]["two"]
    assert two["entity"] == ["m1", "m3"]
    assert two["applies"] == ["m2", "m3", "m4"], "a metric's every 'applies to' is matched"
    assert two["source"] == ["m2", "m4"]
    assert two["shape"] == ["m2", "m3"]


def test_the_pages_list_shows_a_page_of_any_ticked_value():
    two = _library()[1]["two"]
    assert two["scope"] == ["p1", "p4"]
    assert two["pageSource"] == ["p1", "p3", "p4"]
