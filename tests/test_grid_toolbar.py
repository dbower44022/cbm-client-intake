"""The one toolbar and filter panel of every grid (UI-STANDARDS.md UI-5, UI-31,
UI-38; prds/grid-standard-plan.md, rulings GS1 to GS9 of 12-14-26).

The shared piece, ``frontend/shared/gridbar.js``, is run under node: its pure
part directly, and the toolbar itself against a small stand-in for the
browser's document, through the real ``CBMGrid.enhance``. The three converted
pages are checked by reading their files, and a guard fails when a converted
page writes a filter control or a footer button of its own.

A page converted later is added to ``CONVERTED`` below."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.test_home_header_options import DOM

ROOT = Path(__file__).resolve().parent.parent
SHARED = ROOT / "frontend" / "shared"
BAR_JS = SHARED / "gridbar.js"
BAR_CSS = SHARED / "gridbar.css"
GRID_JS = SHARED / "grid.js"
DROP_JS = SHARED / "dropmenu.js"

#: What the stand-in document lacks for a table and a toolbar.
MORE_DOM = r"""
Node.prototype.insertAdjacentElement = function (where, c) {
  var p = this.parentNode, at = p.children.indexOf(this);
  if (c.parentNode) c.parentNode.removeChild(c);
  at = p.children.indexOf(this);
  c.parentNode = p; p.children.splice(where === "afterend" ? at + 1 : at, 0, c); return c;
};
Node.prototype.hasAttribute = function (k) { return k in this.attrs; };
Node.prototype.removeAttribute = function (k) { delete this.attrs[k]; };
Node.prototype.remove = function () { if (this.parentNode) this.parentNode.removeChild(this); };
Node.prototype.normalize = function () {};
Node.prototype.getBoundingClientRect = function () { return { width: 100, height: 20, top: 0, left: 0, bottom: 20, right: 100 }; };
Node.prototype.getClientRects = function () { return [1]; };
Object.defineProperty(Node.prototype, "parentElement", { get: function () { return this.parentNode; } });
Object.defineProperty(Node.prototype, "isConnected", { get: function () { return document.contains(this); } });
Object.defineProperty(Node.prototype, "tHead", { get: function () { return this.children.filter(function (c) { return c.tagName === "THEAD"; })[0] || null; } });
Object.defineProperty(Node.prototype, "tBodies", { get: function () { return this.children.filter(function (c) { return c.tagName === "TBODY"; }); } });
Object.defineProperty(Node.prototype, "rows", { get: function () { return this.children.filter(function (c) { return c.tagName === "TR"; }); } });
Object.defineProperty(Node.prototype, "cells", { get: function () { return this.children.filter(function (c) { return c.tagName === "TD" || c.tagName === "TH"; }); } });
document.createTreeWalker = function () { return { nextNode: function () { return false; } }; };
document.head = document.documentElement = document.appendChild(new Node("head"));
function tag(name, cls, text) { var n = new Node(name); if (cls) n.className = cls; if (text) n._text = text; return n; }

// A page: an empty element for the toolbar, a table with two headings.
var barHost = host.appendChild(tag("div"));
var table = host.appendChild(tag("table"));
var thead = table.appendChild(tag("thead")), headRow = thead.appendChild(tag("tr"));
["name", "status"].forEach(function (c) { var th = headRow.appendChild(tag("th", "", c)); th.setAttribute("data-col", c); });
var tbody = table.appendChild(tag("tbody"));
function wait(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
function byClass(c) { return document.querySelectorAll("." + c); }
function label() { return byClass("cbm-bar__label")[0].textContent; }
function group(key) { return byClass("cbm-bar__group").filter(function (g) { return g.getAttribute("data-filter") === key; })[0]; }
function box(key, value) { return group(key).querySelectorAll("input").filter(function (i) { return i.value === value; })[0]; }
function tick(key, value, on) { var b = box(key, value); b.checked = on; b.fire("change"); }
function choose(key, value) { var s = group(key).querySelectorAll("select")[0]; s.value = value; s.fire("change"); }
function press(text) { return document.querySelectorAll("button").filter(function (b) { return b.textContent === text; }); }
var ROWS = [
  { name: "Alpha", status: "Draft", zip: "44107", day: "2026-12-10", team: "Mentor Team" },
  { name: "Beta", status: "Published", zip: "44107", day: "2026-06-01", team: "Mentor Team" },
  { name: "Gamma", status: "Published", zip: "44113", day: "2026-12-12", team: "Staff" },
  { name: "Delta", status: "Withdrawn", zip: "44120", day: "2025-01-05", team: "Staff" },
  { name: "José", status: "Expired", zip: "44120", day: "2026-11-30", team: "Staff" },
];
var CHANGES = [];
var FILTERS = [
  { key: "status", label: "Status", kind: "several", options: ["Draft", "Published", "Expired", "Withdrawn"],
    start: ["Draft", "Published", "Expired"], field: "status", param: "status" },
  { key: "team", label: "Audience", kind: "one", options: ["Mentor Team", "Staff"], field: "team", param: "team" },
  { key: "when", label: "Date", kind: "steps", dates: true, any: "Any time", field: "day",
    param: function (v, range) { return { from: range.from }; } },
  { key: "zip", label: "ZIP code", kind: "typed", field: "zip", param: "zip" },
  { key: "batch", label: "Batch", kind: "long", many: false, param: "batch",
    load: function () { return Promise.resolve(["Spring", "Summer", "Autumn"]); } },
];
function mount(extra) {
  var t = { host: barHost, noun: "item|items", filters: FILTERS, text: function (r) { return r.name + " " + r.status; },
            onChange: function (view, info) { CHANGES.push(info.why); draw(); } };
  Object.keys(extra || {}).forEach(function (k) { t[k] = extra[k]; });
  var grid = CBMGrid.enhance(table, { key: "test.grid", toolbar: t });
  function draw() {
    var shown = ROWS.filter(function (r) { return grid.bar.test(r); });
    grid.bar.drawn({ shown: shown.length, total: ROWS.length });
    return shown.map(function (r) { return r.name; });
  }
  grid.draw = draw;
  return grid;
}
"""


def _node(script: str, env: dict | None = None):
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    res = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, env=env)
    assert res.returncode == 0, res.stderr[-3000:]
    return json.loads(res.stdout.strip().splitlines()[-1])


def _pure(script: str):
    return _node(f"require({json.dumps(str(BAR_JS))});\nconst B = globalThis.CBMGridBar;\n{script}",
                 env={"TZ": "America/New_York", "PATH": "/usr/bin:/bin:/usr/local/bin"})


def _page(steps: str, body_class: str = "", answers: dict | None = None, before: str = ""):
    """Mount the toolbar on a table and run ``steps`` (JavaScript whose last
    statement sets ``out``)."""
    script = (DOM + MORE_DOM + "ANSWERS = " + json.dumps(answers or {}) + ";\n"
              + "document.body.className = " + json.dumps(body_class) + ";\n" + before + "\n"
              + DROP_JS.read_text() + "\n" + BAR_JS.read_text() + "\n" + GRID_JS.read_text()
              + "\n(async function () { var out = null;\n" + steps
              + "\nconsole.log(JSON.stringify(out)); process.exit(0); })();")
    return _node(script)


# --- the label and the count (GS4) ---------------------------------------------------

def test_the_label_names_what_is_filtered_and_never_the_values():
    out = _pure("""
      const L = (o) => B.countLine(Object.assign({ noun: "item|items" }, o));
      console.log(JSON.stringify([
        L({ shown: 184, total: 184, names: [] }),
        L({ shown: 12, total: 184, names: ["Status", "Audience"] }),
        L({ shown: 12, total: 184, names: ["Status", "Audience", "Date"] }),
        L({ shown: 12, total: 184, names: ["Status", "Audience", "Date", "ZIP code", "Batch"] }),
        L({ shown: 184, total: 184, names: ["Status"] }),
        L({ shown: 12, total: 184, names: [], searching: true }),
        L({ shown: 3, total: 184, names: ["Status"], searching: true }),
        L({ shown: 1, total: 1, names: [] }),
        L({ shown: 37, total: null, names: ["Status"] }),
        L({ shown: 1200, total: 4500, names: ["Status"] }),
        L({ shown: 0, total: 0, names: [] }),
      ]));
    """)
    assert out == [
        "184 items",
        "Filtered by: Status, Audience · 12 of 184 items",
        "Filtered by: Status, Audience, Date · 12 of 184 items",
        "Filtered by: Status, Audience, Date and 2 more · 12 of 184 items",
        "184 items",                                  # nothing hidden: no "Filtered by"
        "12 of 184 items, filtered",                  # a search alone, in UI-31's words
        "Filtered by: Status · 3 of 184 items",
        "1 item",
        "Filtered by: Status · 37 items",             # the whole list's size not known yet
        "Filtered by: Status · 1,200 of 4,500 items",
        "",
    ]


# --- the model: kinds, the starting view, Clear, Show everything ---------------------

MODEL = """
  const filters = [
    { key: "status", label: "Status", kind: "several", options: ["A", "B", "C"], start: ["A", "B"], field: "s", param: "status" },
    { key: "yes", label: "Replied", kind: "one", options: [{ value: "1", label: "Yes" }], param: "replied" },
    { key: "fit", label: "Fit at least", kind: "steps", options: ["50", "70"], param: "minFit",
      test: (row, v) => row.fit >= Number(v) },
    { key: "when", label: "Arrived", kind: "steps", dates: true, field: "day",
      param: (v, range) => ({ arrivedFrom: range.from }) },
    { key: "zip", label: "ZIP code", kind: "typed", field: "zip", param: "place" },
    { key: "batch", label: "Batch", kind: "long", field: "batch", param: "batch" },
  ];
  const m = B.model(filters, new Date(2026, 11, 14));
"""


def test_a_grid_may_open_narrowed_and_clear_returns_there():
    out = _pure(MODEL + """
      const start = [m.values().status, m.atStart(), m.hasStart(), m.names()];
      m.set("status", ["C"]); m.set("zip", " 44107 "); m.search("smith");
      const changed = [m.atStart(), m.names()];
      m.clear();
      const cleared = [m.values().status, m.values().zip, m.search(), m.atStart()];
      m.showEverything();
      const all = [m.values().status, m.names(), m.atStart()];
      m.set("status", []);                     // nothing ticked is also everything
      const none = [m.names(), m.passes({ s: "C" })];
      console.log(JSON.stringify({ start, changed, cleared, all, none }));
    """)
    assert out["start"] == [["A", "B"], True, True, ["Status"]]
    assert out["changed"] == [False, ["Status", "ZIP code"]]
    assert out["cleared"] == [["A", "B"], "", "", True]
    assert out["all"] == [["A", "B", "C"], [], False], "Show everything ticks every box of a filter that opens narrowed"
    assert out["none"] == [[], True]


def test_each_kind_filters_in_the_browser_and_becomes_parameters_for_the_server():
    out = _pure(MODEL + """
      const rows = [
        { s: "A", fit: 80, day: "2026-12-10", zip: "44107", batch: "Spring" },
        { s: "B", fit: 40, day: "2026-10-01", zip: "44113", batch: "Summer" },
        { s: "C", fit: 75, day: "2026-12-13 15:00:00", zip: "44107", batch: "Spring" },
      ];
      const pass = () => rows.filter(r => m.passes(r)).length;
      const steps = [];
      m.showEverything(); steps.push(pass());
      m.set("status", ["A", "C"]); steps.push(pass());
      m.set("fit", "70"); steps.push(pass());
      m.set("when", "30"); steps.push(pass());
      m.set("zip", "441"); steps.push(pass());
      m.set("batch", ["Spring"]); steps.push(pass());
      const params = m.params();
      m.set("fit", "65");            // not one of the steps: refused
      m.set("when", "9999-x");       // not a date step: refused
      m.set("yes", ["1"]);           // a single choice takes one value
      console.log(JSON.stringify({ steps, params, after: m.values(),
        search: [m.test(rows[0], "José Ramírez"), (m.search("jose rami"), m.test(rows[0], "José Ramírez")),
                 (m.search("jose smith"), m.test(rows[0], "José Ramírez"))] }));
    """)
    assert out["steps"] == [3, 2, 2, 2, 2, 2]
    assert out["params"] == {"status": ["A", "C"], "minFit": "70", "arrivedFrom": "2026-11-14",
                             "place": "441", "batch": ["Spring"]}
    assert out["after"]["fit"] == "" and out["after"]["when"] == "" and out["after"]["yes"] == "1"
    assert out["search"] == [True, True, False], "the search is forgiving, and every word must match"


def test_a_date_step_is_a_range_of_days_never_two_typed_dates():
    out = _pure("""
      const d = new Date(2026, 11, 14);
      console.log(JSON.stringify([B.dateRange("7", d), B.dateRange("90", d), B.dateRange("year", d),
        B.dateRange("soon", d), B.DATE_STEPS.map(s => s.label)]));
    """)
    assert out[0] == {"from": "2026-12-07", "to": "2026-12-14"}
    assert out[1]["from"] == "2026-09-15" and out[2] == {"from": "2026-01-01", "to": "2026-12-31"}
    assert out[3] is None
    assert out[4] == ["Last 7 days", "Last 30 days", "Last 90 days", "This year"]


def test_the_memory_keeps_the_filters_and_an_old_stored_shape_does_no_harm():
    out = _pure(MODEL + """
      m.set("status", ["C"]); m.set("zip", "44107"); m.search("smith");
      const kept = m.toMemory();
      const fresh = B.model(filters, new Date(2026, 11, 14));
      const took = fresh.fromMemory(JSON.parse(JSON.stringify(kept)));
      const old = B.model(filters, new Date(2026, 11, 14));
      const olds = [old.fromMemory({ statuses: ["C"] }), old.fromMemory({ status: "C", arrived: "30" }),
                    old.fromMemory(null), old.fromMemory({ bar: 1, values: { status: "gone", zip: { a: 1 }, extra: 1 } })];
      console.log(JSON.stringify({ kept, took, values: fresh.values(), search: fresh.search(), olds, oldValues: old.values() }));
    """)
    assert out["kept"] == {"bar": 1, "values": {"status": ["C"], "yes": "", "fit": "", "when": "", "zip": "44107", "batch": []}}
    assert out["took"] is True and out["values"]["status"] == ["C"] and out["values"]["zip"] == "44107"
    assert out["search"] == "", "every visit starts with an empty search"
    assert out["olds"] == [False, False, False, True]
    assert out["oldValues"]["status"] == [] and out["oldValues"]["zip"] == "", "a value the list does not hold is dropped"


def test_the_address_replaces_the_remembered_filters_for_the_visit():
    out = _pure(MODEL + """
      m.fromMemory({ bar: 1, values: { status: ["C"], zip: "44107" } });
      const took = m.fromAddress(B.addressValues("?status=A,C&zip=44113&other=1"));
      const values = m.values();
      const none = B.model(filters).fromAddress(B.addressValues("?other=1"));
      console.log(JSON.stringify({ took, values, none, repeated: B.addressValues("?status=A&status=B") }));
    """)
    assert out["took"] is True and out["none"] is False
    assert out["values"]["status"] == ["A", "C"] and out["values"]["zip"] == "44113"
    assert out["repeated"] == {"status": ["A", "B"]}


# --- the toolbar itself, through CBMGrid.enhance ---------------------------------------

def test_the_declaration_draws_one_toolbar_in_one_order_and_nothing_below_the_grid():
    out = _page("""
      var grid = mount();
      await grid.bar.ready; grid.draw();
      var kids = barHost.children.map(function (c) { return c.className.split(" ").pop(); });
      var left = byClass("cbm-bar__left")[0].children.map(function (c) { return c.textContent || c.className; });
      press("Filter")[0].click();
      await wait(20);
      var kinds = byClass("cbm-bar__group").map(function (g) {
        return g.getAttribute("data-filter") + ":" + (g.querySelectorAll("select").length ? "list"
          : g.querySelectorAll("input").some(function (i) { return i.type === "checkbox"; }) ? "ticks"
          : g.querySelectorAll("input").some(function (i) { return i.type === "radio"; }) ? "long-one" : "typed"); });
      out = { kids: kids, left: left.slice(0, 2), label: label(), kinds: kinds,
              narrow: group("batch").querySelectorAll("input").filter(function (i) { return i.type === "search"; }).length,
              foot: byClass("cbm-bar__panelbtns")[0].children.map(function (b) { return b.textContent; }),
              status: byClass("cbm-grid__status").length, panelAfterBar: host.children.indexOf(grid.bar.panel) === host.children.indexOf(barHost) + 1,
              expanded: press("Filter")[0].getAttribute("aria-expanded") };
    """)
    assert out["kids"] == ["cbm-bar__left", "cbm-bar__search", "cbm-bar__actions", "cbm-bar__options"]
    assert out["left"] == ["Filter", "Clear"]
    assert out["label"] == "Filtered by: Status · 4 of 5 items", "the starting view shows from the first moment"
    assert out["kinds"] == ["status:ticks", "team:list", "when:list", "zip:typed", "batch:long-one"]
    assert out["narrow"] == 1, "a long list has a box that narrows it"
    assert out["foot"] == ["Clear", "Show everything", "Close"]
    assert out["status"] == 0, "nothing sits below a grid that has the toolbar"
    assert out["panelAfterBar"] and out["expanded"] == "true"


def test_a_short_tick_box_filter_may_ask_for_the_wide_layout():
    """``wide: true`` (added 12-14-26 for Submission Admin's queue): a filter
    of eight boxes or fewer takes a row of its own, in columns, as a longer
    one does by itself. Without it nothing changes."""
    out = _page("""
      var filters = [
        { key: "a", label: "Intake", kind: "several", options: ["One", "Two", "Three"], wide: true, field: "status" },
        { key: "b", label: "Plain", kind: "several", options: ["One", "Two", "Three"], field: "status" },
      ];
      var grid = CBMGrid.enhance(table, { key: "test.wide", toolbar: { host: barHost, filters: filters } });
      await grid.bar.ready;
      press("Filter")[0].click();
      await wait(20);
      out = ["a", "b"].map(function (k) { return [group(k).className.indexOf("cbm-bar__group--wide") >= 0,
        byClass("cbm-bar__ticks--wide").some(function (l) { return group(k).contains(l); })]; });
    """)
    assert out == [[True, True], [False, False]]


def test_choices_apply_at_once_and_clear_and_show_everything_work():
    out = _page("""
      var grid = mount();
      await grid.bar.ready; grid.draw();
      press("Filter")[0].click();
      tick("status", "Draft", false);
      var one = [label(), CHANGES.slice()];
      choose("team", "Staff"); choose("when", "30");
      var z = group("zip").querySelectorAll("input")[0]; z.value = "441"; z.fire("change");
      var four = label();
      press("Clear")[0].click();
      var cleared = label();
      press("Clear")[0].click();                 // already at the starting view: silent
      var told = TOLD.map(function (t) { return t.text; }), again = [label(), CHANGES.length];
      press("Clear")[0].click();
      again.push(CHANGES.length);
      press("Show everything")[0].click();
      var all = [label(), group("status").querySelectorAll("input").filter(function (i) { return i.checked; }).length];
      tick("status", "Draft", false); tick("status", "Published", false); tick("status", "Expired", false); tick("status", "Withdrawn", false);
      var none = label();
      out = { one: one, four: four, cleared: cleared, told: told, again: again, all: all, none: none };
    """)
    assert out["one"] == ["Filtered by: Status · 3 of 5 items", ["filter"]], "no Apply button: the grid follows each choice"
    assert out["four"].startswith("Filtered by: Status, Audience, Date and 1 more · ")
    assert out["cleared"] == "Filtered by: Status · 4 of 5 items"
    assert out["told"] == [], "Clear never shows a message, also at the starting view (GS11)"
    assert out["again"][0] == "Filtered by: Status · 4 of 5 items" and out["again"][1] == out["again"][2]
    assert out["all"] == ["5 items", 4]
    assert out["none"] == "5 items", "no box ticked means no filter"


def test_the_search_is_said_in_the_count_and_nothing_found_offers_the_way_out():
    out = _page("""
      var grid = mount({ search: { pause: 5 } });
      await grid.bar.ready; grid.draw();
      var s = byClass("cbm-bar__searchbox")[0];
      grid.bar.showEverything();
      s.value = "jose"; s.fire("input"); await wait(30);
      var found = label();
      s.value = "zzz"; s.fire("input"); await wait(30);
      var none = byClass("cbm-bar__none")[0];
      var words = [none.hidden, none.textContent];
      tick; grid.bar.clear();
      s.value = "zzz"; s.fire("input"); await wait(30);
      var withFilter = byClass("cbm-bar__none")[0].textContent;
      press("Clear search")[0].click();
      out = { found: found, words: words, withFilter: withFilter, after: [label(), s.value],
              clears: byClass("cbm-bar__search")[0].children.map(function (c) { return c.getAttribute("aria-label"); }) };
    """)
    assert out["found"] == "1 of 5 items, filtered"
    assert out["words"] == [False, "No items match “zzz”.Clear search"]
    assert out["withFilter"] == "No items match “zzz” with the filter Status.Clear searchShow everything"
    assert out["after"] == ["Filtered by: Status · 4 of 5 items", ""]
    assert out["clears"] == ["Search every column", "Clear the search"]


def test_a_server_filtered_grid_gets_its_parameters_and_its_count_from_the_server():
    out = _page("""
      var asked = [];
      var grid = CBMGrid.enhance(table, { key: "test.server", toolbar: {
        host: barHost, noun: "lead|leads", server: true, filters: FILTERS, search: { pause: 5 },
        onChange: function () { asked.push(JSON.stringify(grid.bar.params()) + " q=" + grid.bar.view().search);
          grid.bar.drawn({ shown: 37, total: 412 }); } } });
      await grid.bar.ready;
      grid.bar.drawn({ shown: 400, total: 412 });
      var start = [label(), JSON.stringify(grid.bar.params())];
      press("Filter")[0].click();
      await wait(20);
      tick("batch", "Summer", true); choose("team", "Staff");
      var soon = asked.length;                 // choices are gathered for a moment, then asked once
      await wait(320);
      var s = byClass("cbm-bar__searchbox")[0]; s.value = "garcia"; s.fire("input"); await wait(40);
      out = { start: start, soon: soon, asked: asked, label: label() };
    """)
    assert out["start"] == ["Filtered by: Status · 400 of 412 leads", '{"status":["Draft","Published","Expired"]}']
    assert out["soon"] == 0 and len(out["asked"]) == 2
    assert out["asked"][0] == '{"status":["Draft","Published","Expired"],"team":"Staff","batch":"Summer"} q='
    assert out["asked"][1].endswith(" q=garcia")
    assert out["label"] == "Filtered by: Status, Audience, Batch · 37 of 412 leads"


def test_the_members_memory_works_whatever_the_ui_switch_says():
    """GS9: a grid on the toolbar saves and restores on the server with the
    UI_GRIDS switch off; a grid without the toolbar still waits for it."""
    remembered = {"/api/portal/preferences/grid.test.grid": {"value": {
        "sort": [{"col": "status", "dir": "desc"}], "widths": {},
        "filters": {"bar": 1, "values": {"status": ["Withdrawn"], "team": "Staff"}}}}}
    out = _page("""
      var grid = mount();
      await grid.bar.ready; grid.draw();
      var restored = [label(), grid.keys()];
      press("Filter")[0].click();
      choose("team", "");
      await wait(900);
      var plain = host.appendChild(tag("table")); plain.appendChild(tag("thead")).appendChild(tag("tr")).appendChild(tag("th", "", "x"));
      plain.appendChild(tag("tbody"));
      var asksBefore = PUTS.length;
      var legacy = CBMGrid.enhance(plain, { key: "test.legacy", sort: [{ col: "0", dir: "asc" }] });
      legacy.setSort([{ col: "0", dir: "desc" }]);
      await wait(900);
      out = { restored: restored, puts: PUTS.slice(0, asksBefore), legacyPuts: PUTS.length - asksBefore,
              uiGrids: document.body.classList.contains("cbm-ui-grids") };
    """, answers=remembered)
    assert out["uiGrids"] is False
    assert out["restored"] == ["Filtered by: Status, Audience · 1 of 5 items", [{"col": "status", "dir": "desc"}]]
    assert len(out["puts"]) == 1 and out["puts"][0]["url"] == "/api/portal/preferences/grid.test.grid"
    saved = out["puts"][0]["body"]["value"]
    assert saved["filters"] == {"bar": 1, "values": {"status": ["Withdrawn"], "team": "", "when": "", "zip": "", "batch": ""}}
    assert saved["sort"] == [{"col": "status", "dir": "desc"}], "the sort is kept with the filters"
    assert out["legacyPuts"] == 0, "an unconverted grid is unchanged: no server memory with the switch off"


def test_the_address_wins_over_the_memory_for_that_visit():
    remembered = {"/api/portal/preferences/grid.test.grid": {"value": {
        "filters": {"bar": 1, "values": {"status": ["Withdrawn"], "team": "Staff"}}}}}
    out = _page("""
      var grid = mount();
      await grid.bar.ready; grid.draw();
      out = { label: label(), values: grid.bar.view().filters, puts: PUTS.length };
    """, answers=remembered, before='window.location = { search: "?status=Draft&zip=44107" };')
    assert out["values"]["status"] == ["Draft"] and out["values"]["zip"] == "44107"
    assert out["values"]["team"] == "", "a filter the address does not name is at its start, not the remembered value"
    assert out["label"] == "Filtered by: Status, ZIP code · 1 of 5 items"
    assert out["puts"] == 0, "arriving by an address does not rewrite the memory"


def test_a_page_may_set_a_filter_for_this_visit_without_remembering_it():
    """bar.visit: shown now, the remembered value kept in every save until the
    member changes that filter themselves (GS9's address rule, from script).
    Event Administration opens on Needs review this way."""
    remembered = {"/api/portal/preferences/grid.test.grid": {"value": {
        "filters": {"bar": 1, "values": {"status": ["Withdrawn"], "team": "Staff"}}}}}
    out = _page("""
      var grid = mount();
      await grid.bar.ready;
      grid.bar.visit("team", "Mentor Team");
      var shown = grid.draw();
      var first = { label: label(), team: grid.bar.get("team"), puts: PUTS.length, changes: CHANGES.length };
      press("Filter")[0].click();
      var panelTeam = group("team").querySelectorAll("select")[0].value;
      tick("status", "Draft", true);              // another filter: saved, the visit's is not
      await wait(900);
      var other = PUTS.length ? PUTS[PUTS.length - 1].body.value.filters.values : null;
      choose("team", "Mentor Team");              // the member's own choice: now remembered
      await wait(900);
      var mine = PUTS[PUTS.length - 1].body.value.filters.values.team;
      out = { shown: shown, first: first, panelTeam: panelTeam, other: other, mine: mine };
    """, answers=remembered)
    assert out["first"]["team"] == "Mentor Team" and out["shown"] == []
    assert out["first"]["label"] == "Filtered by: Status, Audience · 0 of 5 items"
    assert out["first"]["puts"] == 0 and out["first"]["changes"] == 0, "nothing saved, and the page draws for itself"
    assert out["panelTeam"] == "Mentor Team", "the panel shows the value for the visit"
    assert out["other"]["status"] == ["Withdrawn", "Draft"]
    assert out["other"]["team"] == "Staff", "a save of another change keeps the remembered value"
    assert out["mine"] == "Mentor Team"


def test_a_filter_set_for_the_visit_before_the_memory_arrives_still_wins_and_is_not_kept():
    remembered = {"/api/portal/preferences/grid.test.grid": {"value": {
        "filters": {"bar": 1, "values": {"team": "Staff"}}}}}
    out = _page("""
      var grid = mount();
      grid.bar.visit("team", "Mentor Team");      // before the memory is read
      grid.bar.visit("nosuch", "x");              // an unknown filter does nothing
      await grid.bar.ready;
      var team = grid.bar.get("team");
      press("Clear")[0].click();                  // Clear: the member's own choice
      await wait(900);
      out = { team: team, afterClear: grid.bar.get("team"),
              saved: PUTS.length ? PUTS[PUTS.length - 1].body.value.filters.values.team : null };
    """, answers=remembered)
    assert out["team"] == "Mentor Team"
    assert out["afterClear"] == "" and out["saved"] == "", "Clear returns to the start and remembers it"


def test_a_grid_that_never_calls_visit_saves_as_before():
    out = _page("""
      var grid = mount();
      await grid.bar.ready; grid.draw();
      press("Filter")[0].click();
      choose("team", "Staff");
      await wait(900);
      out = PUTS[PUTS.length - 1].body.value.filters;
    """)
    assert out == {"bar": 1, "values": {"status": ["Draft", "Published", "Expired"], "team": "Staff",
                                        "when": "", "zip": "", "batch": ""}}


def test_options_holds_clear_sort_reset_columns_and_the_pages_own_choices():
    out = _page("""
      var archived = false;
      var grid = mount({ options: function () { return [
        { label: "Include archived", ticked: archived, run: function () { archived = !archived; } }]; } });
      await grid.bar.ready; grid.draw();
      var btn = byClass("cbm-bar__options")[0].children[0], menu = byClass("cbm-bar__options")[0].children[1];
      function items() { if (menu.hidden) btn.click(); return menu.querySelectorAll("button").map(function (b) {
        return (b.getAttribute("aria-checked") === "true" ? "[x] " : "") + b.textContent.replace("✓", ""); }); }
      function pick(word) { if (menu.hidden) btn.click(); menu.querySelectorAll("button").filter(function (b) { return b.textContent.replace("✓", "") === word; })[0].click(); }
      var first = items();
      pick("Include archived");
      var second = items();
      pick("Clear sort"); pick("Reset columns");
      var told = TOLD.map(function (t) { return t.title + ": " + t.text; });
      grid.setSort([{ col: "name", dir: "asc" }]);
      pick("Clear sort");
      out = { first: first, second: second, told: told, toldAfter: TOLD.length, keys: grid.keys(),
              role: menu.querySelectorAll("button")[0].getAttribute("role"), group: menu.children[0].getAttribute("aria-label"), haspopup: btn.getAttribute("aria-haspopup") };
    """)
    assert out["first"] == ["Include archived", "Clear sort", "Reset columns"]
    assert out["second"][0] == "[x] Include archived", "a choice that is on shows a tick, as on a home page panel"
    assert out["told"] == [], "Clear sort and Reset columns act silently with nothing to change (GS11)"
    assert out["toldAfter"] == 0 and out["keys"] == []
    assert out["role"] == "menuitemcheckbox" and out["haspopup"] == "menu"
    assert out["group"] == "Grid", "the group has a spoken name and no visible heading"


def test_a_page_with_other_actions_gets_the_grids_choices_in_it_and_no_options():
    """GS10: one drop-down at the right end, never two. The page declares its
    Other Actions; the shared piece adds the grid's group under a ruled line."""
    out = _page("""
      var ran = [], archived = true;
      var grid = mount({
        menu: { label: "Other Actions", id: "actionsBtn", items: function () { return [
          { label: "View", run: function (btn) { ran.push("view:" + btn.id); } },
          { label: "Withdraw…", danger: true, run: function () {} },
          { label: "Send me a test digest", line: true, run: function () {} }]; } },
        options: function () { return [{ label: "Include archived", ticked: archived, run: function () {} }]; } });
      await grid.bar.ready; grid.draw();
      var kids = barHost.children.map(function (c) { return c.className.split(" ").pop(); });
      var wrap = byClass("cbm-bar__other")[0], btn = wrap.children[0], menu = wrap.children[1];
      btn.click();
      function words(n) { return n.children.map(function (c) {
        return c.getAttribute("role") === "separator" ? "---"
          : c.getAttribute("role") === "group" ? "(" + c.getAttribute("aria-label") + ": " + words(c).join(", ") + ")"
          : (c.getAttribute("aria-checked") === "true" ? "[x] " : "") + c.textContent.replace("✓", ""); }); }
      var list = words(menu);
      menu.children[0].click();
      btn.click();
      var g = menu.children.filter(function (c) { return c.getAttribute("role") === "group"; })[0];
      g.children.filter(function (b) { return b.textContent === "Reset columns"; })[0].click();
      out = { kids: kids, text: btn.textContent, id: btn.id, list: list, ran: ran, options: byClass("cbm-bar__options").length,
              drops: barHost.querySelectorAll("button").filter(function (b) { return b.getAttribute("aria-haspopup") === "menu"; }).length,
              told: TOLD.map(function (t) { return t.text; }) };
    """)
    assert out["kids"] == ["cbm-bar__left", "cbm-bar__search", "cbm-bar__actions", "cbm-bar__other"]
    assert out["text"] == "Other Actions▾" and out["id"] == "actionsBtn"
    assert out["list"] == ["View", "Withdraw…", "---", "Send me a test digest", "---",
                           "(Grid: [x] Include archived, Clear sort, Reset columns)"]
    assert out["ran"] == ["view:actionsBtn"]
    assert out["options"] == 0 and out["drops"] == 1, "one drop-down at the right end, never two"
    assert out["told"] == [], "a reset with nothing to change says nothing (GS11)"


def test_a_grid_with_no_filter_has_the_toolbar_without_filter_and_clear():
    out = _page("""
      var grid = CBMGrid.enhance(table, { key: "test.plain", toolbar: { host: barHost, noun: "server|servers", search: false } });
      await grid.bar.ready;
      grid.bar.drawn({ shown: 3, total: 3 });
      out = { buttons: barHost.querySelectorAll("button").map(function (b) { return b.textContent; }), label: label(),
              search: byClass("cbm-bar__search").length };
    """)
    assert out == {"buttons": ["Options▾"], "label": "3 servers", "search": 0}


def test_a_filter_with_nothing_to_choose_is_not_offered_and_never_opens_an_empty_panel():
    """Funder Management, 12-14-26: every funder's status was blank and no
    record had unread mail, so Filter opened a panel with nothing in it. A
    filter whose choices follow the rows and come out empty is not offered;
    with no filter left the toolbar is that of a grid with no filter (no
    Filter, no Clear); both come back when a row gives a choice. A
    remembered value keeps its filter offered, so it can be unticked."""
    out = _page("""
      var rows = [{ name: "A", status: "" }, { name: "B", status: "" }], unread = false;
      var filters = [
        { key: "status", label: "Status", kind: "several", field: "status",
          options: function () { return rows.map(function (r) { return r.status; }).filter(Boolean); } },
        { key: "mail", label: "Mail", kind: "one", any: "All", options: [{ value: "unread", label: "Unread only" }],
          when: function () { return unread; }, test: function () { return true; } },
      ];
      var grid = CBMGrid.enhance(table, { key: "test.empty", toolbar: { host: barHost, noun: "funder|funders", filters: filters } });
      await grid.bar.ready;
      grid.bar.drawn({ shown: 2, total: 2 });
      function seen() { return [press("Filter")[0].hidden, press("Clear")[0].hidden]; }
      var blank = seen();
      grid.bar.open();
      var opened = !grid.bar.panel.hidden;
      press("Filter")[0].click();
      var clicked = !grid.bar.panel.hidden;
      rows[1].status = "Active";
      grid.bar.drawn({ shown: 2, total: 2 });
      var some = seen();
      press("Filter")[0].click();
      var groupsShown = byClass("cbm-bar__group").map(function (g) { return g.getAttribute("data-filter"); });
      tick("status", "Active", true);
      rows[1].status = "";                       // the last status goes: the remembered tick stays offered
      grid.bar.drawn({ shown: 0, total: 2 });
      var kept = [seen(), !grid.bar.panel.hidden];
      tick("status", "Active", false);
      var gone = [seen(), grid.bar.panel.hidden];
      unread = true; grid.bar.refresh();
      var mail = seen();
      out = { blank: blank, opened: opened, clicked: clicked, some: some, groups: groupsShown, kept: kept, gone: gone, mail: mail };
    """)
    assert out["blank"] == [True, True], "no filter has a choice: no Filter and no Clear"
    assert out["opened"] is False and out["clicked"] is False, "the panel never opens empty"
    assert out["some"] == [False, False], "a row with a status brings Filter and Clear back"
    assert out["groups"] == ["status"], "Mail is not offered while no record has unread mail"
    assert out["kept"] == [[False, False], True], "a remembered tick keeps its filter, so it can be unticked"
    assert out["gone"] == [[True, True], True], "once unticked, nothing is left to choose and the panel closes"
    assert out["mail"] == [False, False], "a filter offered later brings Filter back"


def test_an_unconverted_grid_keeps_its_footer_and_is_untouched():
    """The toolbar is opt-in: without ``opts.toolbar`` the status line with
    Clear sort and Reset columns is still drawn below the grid."""
    out = _page("""
      var grid = CBMGrid.enhance(table, { key: "test.old", sort: [{ col: "name", dir: "asc" }] });
      var status = byClass("cbm-grid__status");
      out = { status: status.length, below: host.children.indexOf(status[0]) === host.children.indexOf(table) + 1,
              links: status[0].querySelectorAll("button").map(function (b) { return b.textContent; }),
              bar: grid.bar, toolbar: byClass("cbm-bar__left").length };
    """)
    assert out["status"] == 1 and out["below"]
    assert out["links"] == ["Clear selection", "Clear sort", "Reset columns"]
    assert out["bar"] is None and out["toolbar"] == 0


def test_the_drop_down_is_one_piece_shared_with_the_home_page():
    home = (ROOT / "portal/frontend/home.js").read_text()
    assert "window.CBMDropMenu.shell(title, id, fill, DROP_CLASSES)" in home
    assert "window.CBMDropMenu.item(d, label, run, ticked)" in home
    assert 'menu.setAttribute("role", "menu")' not in home, "the home page keeps no copy of the drop-down"
    portal = (ROOT / "portal/frontend/index.html").read_text()
    assert portal.index('src="/shared/dropmenu.js"') < portal.index('src="/portal/home.js"')
    bar = BAR_JS.read_text()
    assert 'Drop.shell("Options"' in bar and 'Drop.item(d, "Clear sort"' in bar and 'Drop.group(options, "Grid")' in bar


def test_the_toolbar_looks_the_same_with_the_switches_on_or_off():
    css = BAR_CSS.read_text()
    assert "cbm-ui-look" not in css and "cbm-ui-grids" not in css, "its look never waits for a switch"
    assert "max-width: 699px" in css and ".cbm-bar__filters { grid-template-columns: 1fr; }" in css
    assert not re.search(r"\.cbm-bar[\w-]*\s*\{[^}]*max-width:\s*\d", css), "no width cap (UI-4)"
    assert "outline: 2px solid" in css
    js = BAR_JS.read_text()
    assert "disabled" not in js and "alert(" not in js and "confirm(" not in js



def test_the_drop_down_keeps_to_the_right_end_when_the_toolbar_wraps():
    """A wrapped toolbar (any window narrower than the toolbar, and always
    below 700 pixels) put the drop-down at the left of its own line, and its
    list, which opens leftward, left the window (#129, measured at -38 to -83
    pixels). The drop-down keeps to the right end; the page's actions take the
    room left on their line, so at a wide window nothing moves."""
    css = BAR_CSS.read_text()
    rule = lambda sel: re.search(re.escape(sel) + r"\s*\{([^}]*)\}", css).group(1)
    assert "margin-left: auto" in rule(".cbm-bar > .cbm-drop"), "the drop-down keeps to the right end"
    assert ".cbm-drop__menu--right { left: auto; right: 0; }" in css, "its list opens leftward from the right end"
    actions = rule(".cbm-bar__actions")
    assert "flex: 1 1 auto" in actions and "justify-content: flex-end" in actions
    assert "margin-left: auto" not in actions, "two automatic margins on one line would split the room between them"
    narrow = css[css.index("@media (max-width: 699px)"):]
    assert ".cbm-bar__actions { flex: 1 1 100%; justify-content: flex-start; }" in narrow, (
        "in a narrow window the page's buttons stay at the left of their own line, as before")


# --- the three converted pages ----------------------------------------------------------

#: Every page on the toolbar: its HTML and script, and the part of each that
#: belongs to the converted grid (start marker, end marker).
CONVERTED = {
    "Chapter News": {
        "html": ("news/frontend/index.html", '<div id="gridView"', '<div id="workView"'),
        "js": ("news/frontend/app.js", "// --- the grid (stop 1", "// --- the Actions menu"),
    },
    "Leads": {
        "html": ("campaigns/frontend/index.html", '<section class="cm__panel" id="prospectsPanel"', "<!-- ============================ REVIEW"),
        "js": ("campaigns/frontend/app.js", "// --- the Leads list's toolbar and filters", "// --- the Review queue's toolbar and filters"),
    },
    # Marketing Management, the rest (tests/test_grid_marketing.py has each one's own test).
    "Review": {
        "html": ("campaigns/frontend/index.html", '<section class="cm__panel" id="reviewPanel"', "<!-- =========================== IMPORTS"),
        "js": ("campaigns/frontend/app.js", "// --- the Review queue's toolbar and filters", "function tickCell(px, p)"),
    },
    "Campaigns": {
        "html": ("campaigns/frontend/index.html", '<section class="cm__panel" id="campaignsPanel"', "<!-- ============================ LEADS"),
        "js": ("campaigns/frontend/app.js", "// --- the Campaigns list's toolbar and filters", "// --- new / edit campaign"),
    },
    "Calls": {
        "html": ("campaigns/frontend/index.html", '<div id="cl_classicWrap">', '<section class="cm__card" id="cl_briefs"'),
        "js": ("campaigns/frontend/calls.js", "// --- the call list's toolbar and filter", "function recordRow(r) {"),
    },
    "Lists": {
        "html": ("campaigns/frontend/index.html", '<div id="lv_index">', '<div id="lv_edit" hidden>'),
        "js": ("campaigns/frontend/listview.js", "// --- the list of lists' toolbar and filters", "// --- Edit list's members: its toolbar"),
    },
    "Edit list members": {
        "html": ("campaigns/frontend/index.html", '<section class="cm__card" id="lv_eMembers"', '<div class="lv__side">'),
        "js": ("campaigns/frontend/listview.js", "// --- Edit list's members: its toolbar", "window.CBMListView ="),
    },
    "List members": {
        "html": ("campaigns/frontend/list-members.html", '<div class="lm__barbox">', '<dialog class="lm__dialog"'),
        "js": ("campaigns/frontend/list-members.js", "// --- the members' toolbar and filters", "function recordLink(m) {"),
    },
    "Imports": {
        "html": ("campaigns/frontend/index.html", '<section class="cm__panel" id="importsPanel"', "<!-- ========================== RECORD PAGE"),
        "js": ("campaigns/frontend/app.js", "function drawImports() {", "function openImport() {"),
    },
    "Import tool": {
        "html": ("campaigns/frontend/index.html", '<div class="cm__importtool" id="im_tool">', "<!-- ========================== RECORD PAGE"),
        "js": ("campaigns/frontend/imports.js", "async function load() {", "function showLeads(batchName) {"),
    },
    "Campaign links": {
        "html": ("campaigns/frontend/index.html", '<div class="cm__tabpanel" data-panel="links"', '<div class="cm__tabpanel" data-panel="analytics"'),
        "js": ("campaigns/frontend/app.js", "function renderLinks() {", "function openLinkModal(existing) {"),
    },
    "Campaign recipients": {
        "html": ("campaigns/frontend/index.html", '<div class="cm__tabpanel" data-panel="recipients"', '<div class="cm__tabpanel" data-panel="responses"'),
        "js": ("campaigns/frontend/app.js", "// --- the Recipients tab (lists only)", '$("rcExportBtn").addEventListener'),
    },
    "Campaign responses and touches": {
        "html": ("campaigns/frontend/index.html", '<div class="cm__tabpanel" data-panel="responses"', "<!-- (the Analytics tab panel is inside"),
        "js": ("campaigns/frontend/app.js", "function renderResponses() {", "// --- tabs on the record page"),
    },
    "Engagements": {
        "html": ("assignments/frontend/index.html", '<section class="assign__dash" id="dashView"', "<!-- Mentor review popup -->"),
        "js": ("assignments/frontend/app.js", "// --- the engagement list's toolbar and filter", "// --- row selection (click)"),
    },
    "Submission queue": {
        "html": ("ops/frontend/index.html", '<section class="ops__dash" id="dashView"', "<!-- Other correspondence (Phase 3)"),
        "js": ("ops/frontend/app.js", "// --- the queue's toolbar and filters", "  function buildRow(r) {"),
    },
    "Other correspondence": {
        "html": ("ops/frontend/index.html", '<section class="ops__corr" id="corrView"', "<!-- Correspondence thread reader"),
        "js": ("ops/frontend/app.js", "// Other correspondence has no filter", "  async function openCorrThread(t) {"),
    },
    "System Settings": {
        "html": ("setup/frontend/index.html", '<div class="su__panel" id="tab-settings">', '<details class="su__showall"'),
        "js": ("setup/frontend/app.js", "/* ---------- the Settings tab: one toolbar, one table", "  // Confirm-or-revert. This banner"),
    },
    "All settings": {
        "html": ("setup/frontend/index.html", '<div id="otherBar">', "<!-- Integrations: one sub-tab"),
        "js": ("setup/frontend/app.js", "  // What the search reads of a setting that is not curated", "  function renderSettings() {"),
    },
    "Environment diff": {
        "html": ("setup/frontend/index.html", '<div class="su__panel" id="tab-diff"', "<!-- Operations -->"),
        "js": ("setup/frontend/app.js", "// --- environment diff", "// --- operations"),
    },
    "Recent runs": {
        "html": ("setup/frontend/index.html", '<h2 class="su__h2">Recent runs</h2>', "<!-- History -->"),
        "js": ("setup/frontend/app.js", "  // The run history: no filter and no search.", "  function resultBlock(result) {"),
    },
    "Settings history": {
        "html": ("setup/frontend/index.html", '<div class="su__panel" id="tab-history"', "<!-- The setup dialog"),
        "js": ("setup/frontend/app.js", "// --- history ---", "// --- tabs + boot"),
    },
    # The Workspace Directories, User Administration, the email templates and
    # My Email (tests/test_grid_directories.py names their declared filters).
    "Directories": {
        "html": ("directory/frontend/index.html", '<section id="mainView"', '<footer class="cbm-footer">'),
        "js": ("directory/frontend/app.js", "// ---- grid ---", "// ---- preview pane"),
    },
    "Directory record tables": {
        "html": ("directory/frontend/record.html", '<div class="cr__panel" data-crpanel="events"', "<!-- Analytics: this contact"),
        "js": ("directory/frontend/record.js", "// ---- the shared grid", "var senderMailbox;"),
    },
    "User accounts": {
        "html": ("users/frontend/index.html", '<section id="listView"', '<section id="userView"'),
        "js": ("users/frontend/app.js", "// --- the list's toolbar and filters", "// --- one account"),
    },
    "Logins and their Contacts": {
        "html": ("users/frontend/contact-links.html", '<section id="mainView"', '<footer class="cbm-footer">'),
        "js": ("users/frontend/contact-links.js", "// --- the grid's toolbar and filter", "function load() {"),
    },
    "Email templates": {
        "html": ("frontend/shared/template-editor.html", '<section id="listView"', '<section id="editView"'),
        "js": ("frontend/shared/template-editor.js", "// --- the list's toolbar and filters", "function drawCategories(c)"),
    },
    "My Email": {
        "html": ("myemail/frontend/index.html", '<section id="inboxView"', '<footer class="cbm-footer">'),
        "js": ("myemail/frontend/app.js", "// --- the inbox's toolbar and filter", "function buildRow(r)"),
    },
    # The History panel, the activity page, Mentor Administration and Available
    # Mentors (tests/test_grid_history_group.py holds their own tests).
    "Activity page": {
        "html": ("activity/frontend/index.html", '<section id="pageView"', "<footer"),
        "js": ("activity/frontend/app.js", "// --- the filters the server answers", "async function boot()"),
    },
    "History panel": {
        "html": ("activity/frontend/index.html", '<section id="pageView"', "<footer"),
        "js": ("frontend/shared/history.js", "function mount(panel, opts)", "root.CBMHistory ="),
    },
    "Mentor roster": {
        "html": ("mentoradmin/frontend/index.html", '<section class="ma__list" id="listView"', "<!-- Detail / edit -->"),
        "js": ("mentoradmin/frontend/app.js", "// --- the roster's toolbar and filters", "function cell(content, cls)"),
    },
    "Login faults": {
        "html": ("mentoradmin/frontend/index.html", '<section class="ma__faults" id="faultsView"', "<!-- Email Setup"),
        "js": ("mentoradmin/frontend/app.js", "// --- login faults", "function renderAck(cell, f)"),
    },
    "Available Mentors": {
        "html": ("assignments/frontend/index.html", '<div class="modal" id="mentorModal"', "<!-- Mentor detail popup"),
        "js": ("assignments/frontend/app.js", "// --- Available Mentors' toolbar and filters", "function renderMentorRows(rows)"),
    },
    # Analytics' Manage view (tests/test_grid_analytics.py).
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
    # A dashboard's ranked list and two-field table, drawn by the shared
    # charts script on every page that shows a dashboard
    # (tests/test_grid_analytics.py). On the home page, which does not load
    # the toolbar's script, they are plain lists (ruling GS12).
    "Analytics dashboard ranked list": {
        "html": ("analytics/frontend/index.html", '<div class="an__grid" id="panelGrid">', "<!-- Manage (Phase B authoring)"),
        "js": ("frontend/shared/charts.js", "// --- ranked list", "// --- funnel (AU8)"),
    },
    "Analytics dashboard two-field table": {
        "html": ("analytics/frontend/index.html", '<div class="an__grid" id="panelGrid">', "<!-- Manage (Phase B authoring)"),
        "js": ("frontend/shared/charts.js", "// --- grouping by two fields", "function renderBreakdown("),
    },
    # The Training center, the Training report and My training record
    # (tests/test_grid_training.py).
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
    # Central services and the chapter's own reports (tests/test_grid_central.py).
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
    # Event Administration (tests/test_grid_events.py).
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
    # The grids with no filter: Server Administration and the Ambassador
    # Program (tests/test_grid_nofilter.py). My clients, on the home page, is
    # hosted by its panel's Options menu and draws no toolbar (UI-38).
    "Servers": {
        "html": ("servers/frontend/index.html", '<section id="listView"', "<!-- One server (plan phase 6b)"),
        "js": ("servers/frontend/app.js", "// --- the list of servers: its toolbar", "  function choose(id) {"),
    },
    "Server actions": {
        "html": ("servers/frontend/index.html", '<div id="tab-actions"', '<div id="tab-logs"'),
        "js": ("servers/frontend/app.js", "// --- a server's actions: the toolbar", "// --- Logs and security"),
    },
    "Ambassador activity": {
        "html": ("ambassador/frontend/index.html", '<section id="mineView"', '<div class="am__dialog" id="editDialog"'),
        "js": ("ambassador/frontend/app.js", "// --- My activity: its toolbar", "  function openCorrection(r) {"),
    },
    "Ambassador review": {
        "html": ("ambassador/frontend/review/index.html", '<section id="listView"', '<section id="detailView"'),
        "js": ("ambassador/frontend/review/review.js", "// --- the review list: its toolbar", "  function addFact(dl, label, value) {"),
    },
    # Client, Partner and Funder Management and the Feedback tab
    # (tests/test_grid_sessions.py).
    "Sessions record list": {
        "html": ("sessions/frontend/index.html", '<section id="listView"', "<!-- Detail of one record"),
        "js": ("sessions/frontend/app.js", "// --- the grids' toolbars and filters (UI-31)",
                 "// The record list's heading follows the domain's columns"),
    },
    "Sessions record tabs": {
        "html": ("sessions/frontend/index.html", '<div class="sx__dpanel" data-dpanel="sessions"',
                 "<!-- Contributions: the funder ledger"),
        "js": ("sessions/frontend/app.js", "// --- the grids' toolbars and filters (UI-31)",
                 "// The record list's heading follows the domain's columns"),
    },
    "Sessions funder tabs": {
        "html": ("sessions/frontend/index.html", '<div class="sx__dpanel" data-dpanel="contributions"',
                 "<!-- Communications: email inbox"),
        "js": ("sessions/frontend/app.js", "// --- the grids' toolbars and filters (UI-31)",
                 "// The record list's heading follows the domain's columns"),
    },
    "Sessions communications and documents": {
        "html": ("sessions/frontend/index.html", '<div class="sx__dpanel" data-dpanel="communications"',
                 '<input type="file" id="docFile"'),
        "js": ("sessions/frontend/app.js", "// --- the grids' toolbars and filters (UI-31)",
                 "// The record list's heading follows the domain's columns"),
    },
    "Feedback tab": {
        "html": ("sessions/frontend/index.html", '<div class="sx__dpanel" data-dpanel="feedback"',
                 "<!-- Evaluations (Business Evaluation"),
        "js": ("frontend/shared/feedback.js", "    function paint() {", "    function closeDialog()"),
    },
}


def _part(spec):
    path, start, end = spec
    text = (ROOT / path).read_text()
    return text[text.index(start):text.index(end)]


@pytest.mark.parametrize("name", sorted(CONVERTED))
def test_a_converted_page_loads_the_shared_piece(name):
    page = (ROOT / CONVERTED[name]["html"][0]).read_text()
    assert 'href="/shared/gridbar.css"' in page
    assert page.index('src="/shared/dropmenu.js"') < page.index('src="/shared/gridbar.js"') < page.index('src="/shared/grid.js"')


@pytest.mark.parametrize("name", sorted(CONVERTED))
def test_a_converted_page_writes_no_filter_control_or_footer_button_of_its_own(name):
    """The guard (UI-31: a page declares its filters; it never writes its
    own). The grid's part of the page holds no list, typed box, date box,
    search box or fold; its script builds no control and names no Clear,
    Reset or count of its own."""
    html = _part(CONVERTED[name]["html"])
    for banned in ("<select", "<details", 'type="search"', 'type="text"', 'type="date"', 'type="number"',
                   "<datalist", "Clear filters", "Reset filters", "More filters", "Previous", "Next ›"):
        assert banned not in html, f"{name}: the page has its own {banned}"
    js = _part(CONVERTED[name]["js"])
    for banned in ("CBMGrid.filterChips(", "CBMGrid.multiFilter(", "CBMGrid.countText(", "CMList.", "localStorage.setItem",
                   '"Clear filters"', '"Clear search"', '"Clear sort"', '"Reset columns"', '"Reset filters"',
                   'el("select"', 'createElement("select")', 'type = "checkbox"', 'type = "search"', 'type = "date"',
                   "cbm-filter--on", "saveFilters(", "onFilters"):
        assert banned not in js, f"{name}: the script writes its own {banned}"
    assert "toolbar" in (ROOT / CONVERTED[name]["js"][0]).read_text()
    # GS10: at most one drop-down at the toolbar's right end, drawn by the
    # shared piece. The grid's part of the page draws none of its own, and a
    # page that declares Other Actions (toolbar.menu) never also gets Options.
    assert "▾" not in html and "aria-haspopup" not in html, f"{name}: the page draws its own drop-down beside the toolbar"
    bar = BAR_JS.read_text()
    assert bar.count("host.appendChild(options.wrap);") == 2 and "} else if (Drop) {" in bar


def test_chapter_news_declares_its_filters():
    js = (ROOT / "news/frontend/app.js").read_text()
    for text in ('key: "status", label: "Status", kind: "several", options: SHOWN_STATUSES',
                 'start: ["Draft", "Scheduled", "Published", "Expired"]',
                 'key: "importance", label: "Importance", kind: "several"',
                 'key: "audience", label: "Audience", kind: "several"',
                 'key: "published", label: "Publish date", kind: "steps", dates: true',
                 'host: $("newsBar"), noun: "item|items", filters: NEWS_FILTERS',
                 "state.grid.bar.ready.then(loadList)", "bar.drawn({ shown: rows.length, total: state.items.length, tbody: tbody })",
                 'window.localStorage.removeItem("cbm.news.filters")'):
        assert text in js, text
    for gone in ("FILTER_KEY", "drawChips", "drawFilterPanel", "Reset filters", "localStorage.getItem", "listCount"):
        assert gone not in js, gone
    html = (ROOT / "news/frontend/index.html").read_text()
    assert 'menu: { label: "Other Actions", id: "actionsBtn", items: gridActions }' in js
    for gone in ('id="filterBtn"', 'id="filterChips"', 'id="filterPanel"', 'id="search"', 'id="listCount"',
                 'id="actionsBtn"', 'id="actionsMenu"'):
        assert gone not in html, gone
    css = (ROOT / "news/frontend/styles.css").read_text()
    assert "nw__chip" not in css and "nw__filterpanel" not in css


def test_leads_declares_its_filters_and_sends_them_to_the_server():
    js = (ROOT / "campaigns/frontend/app.js").read_text()
    declared = re.findall(r'\{ key: "(\w+)", label: "([^"]+)", kind: "(\w+)"', _part(CONVERTED["Leads"]["js"]))
    assert declared == [
        ("assigned", "Assigned to", "one"), ("level", "Level", "one"),
        ("replied", "Replied, not yet converted", "one"), ("status", "Lead status", "one"),
        ("exit", "Stopped because", "one"), ("source", "Lead Source", "one"), ("batch", "Batch", "long"),
        ("place", "ZIP or city", "typed"), ("arrived", "Arrived", "steps"), ("camp", "In a campaign", "long"),
        ("gate", "Service area", "one"), ("fit", "Fit at least", "steps")]
    # Each filter names the query parameter the server already reads.
    for param in ('param: "assigned"', 'param: "level"', 'param: "replied"', 'param: "status"', 'param: "exit"',
                  'param: "source"', 'param: "batch"', 'param: "place"', 'param: "inCampaign"', 'param: "gate"',
                  'param: "minFit"', "return { arrivedFrom: range.from };"):
        assert param in js, param
    for text in ('if (px === "pf") out = leadsQuery();', "toolbar: leadsToolbar()", "server: true, filters: LEAD_FILTERS",
                 "CBMGridBar.scrollLoad($(g.table), loadMoreLeads)", "bar.drawn({ shown: g.total, total: leadsAllTotal",
                 "if (g.grid && g.grid.bar) await g.grid.bar.ready;", "g.grid.bar.fromAddress(leadsAddress(params))"):
        assert text in js, text
    # The count chips, the More filters fold, the pager and the switch are gone (GS8, GS2, UI-22).
    for gone in ("COUNT_CHIPS", "loadCounts", "MORE_FILTERS", "leadsUi", "pf_counts", "pf_more", "pf_clear",
                 "pf_prev", "prospectsEmpty", "leadsSelect("):
        assert gone not in js, gone
    html = (ROOT / "campaigns/frontend/index.html").read_text()
    for gone in ('id="pf_counts"', 'id="pf_filters"', 'id="pf_pager"', 'id="pf_more"', 'id="pf_q"', 'id="pf_level"'):
        assert gone not in html, gone
    # Review was converted after the pilot (tests/test_grid_marketing.py).
    assert 'id="rf_filters"' not in html and 'id="rf_prev"' not in html


def test_engagements_open_on_three_statuses_and_ask_the_server():
    js = (ROOT / "assignments/frontend/app.js").read_text()
    for text in ('return [{ key: "status", label: "Status", kind: "several", options: allStatuses, start: startStatuses }];',
                 "return (chosen.length ? chosen : allStatuses)", '.map(function (s) { return "status=" + encodeURIComponent(s); })',
                 "allStatuses = user.engagementStatuses || [];", "startStatuses = user.defaultStatuses || [];",
                 'host: $("engBar"), noun: "engagement|engagements", filters: engFilters(), text: engHaystack',
                 'if (info.why === "search") repaintEngagements(); else reloadEngagements();',
                 'total: typeof engAllTotal === "number" ? engAllTotal : null'):
        assert text in js, text
    for gone in ("selectedStatuses", "buildStatusFilter", "Select at least one status", "uiChips", "uiCount", "engSearch",
                 "statusSummary"):
        assert gone not in js, gone
    html = (ROOT / "assignments/frontend/index.html").read_text()
    for gone in ('id="statusFilter"', 'id="engSearch"', 'id="emptyState"'):
        assert gone not in html, gone
    assert 'id="mentorStatusFilter"' not in html, "Available Mentors is converted too (tests/test_grid_history_group.py)"
    router = (ROOT / "assignments/router.py").read_text()
    assert '"engagementStatuses": list(service.ENGAGEMENT_STATUSES)' in router
    assert '"defaultStatuses": list(service.DEFAULT_FILTER_STATUSES)' in router


def test_the_submission_queue_declares_its_filters_and_opens_on_the_open_work():
    """Three tick-box filters, each with a visible label; the queue opens on
    every response status but Closed (GS5); no strip of counts (GS8)."""
    js = (ROOT / "ops/frontend/app.js").read_text()
    declared = re.findall(r'\{ key: "(\w+)", label: "([^"]+)", kind: "(\w+)"', _part(CONVERTED["Submission queue"]["js"]))
    assert declared == [("intake", "Intake status", "several"), ("response", "Response status", "several"),
                        ("form", "Form", "several")]
    for text in ('options: RESPONSE_CHOICES, start: OPEN_RESPONSES',
                 'var OPEN_RESPONSES = RESPONSE_LABELS.filter(function (l) { return l !== "Closed"; }).concat([NO_REPLY]);',
                 '{ value: NO_REPLY, label: "No conversation" }',
                 'host: $("queueBar"), noun: "submission|submissions", filters: QUEUE_FILTERS, text: queueText',
                 'actions: $("queueActions")', "await subGrid.bar.ready;",
                 "bar.drawn({ shown: list.length, total: rows.length, tbody: body })",
                 'host: $("corrBar"), noun: "thread|threads", actions: $("corrActions")',
                 "corrGrid.bar.drawn({ shown: kept, total: corrThreads.length, tbody: body })"):
        assert text in js, text
    for gone in ("countChip", "renderCounts", "countsCache", "applyFilter", "clearFilters", "uiOn", "uiSetup", "uiSave",
                 "syncFilterSelects", "bindFilter", "fillSelect", "rowMatches", "corrUiSetup", "corrQuery", "state.response"):
        assert gone not in js, gone
    html = (ROOT / "ops/frontend/index.html").read_text()
    for gone in ('id="intakeFilter"', 'id="responseFilter"', 'id="formFilter"', 'id="counts"', 'id="searchBox"',
                 'id="emptyState"', 'id="corrEmpty"'):
        assert gone not in html, gone
    css = (ROOT / "ops/frontend/styles.css").read_text()
    for gone in ("count-chip", "ops__counts", "ops__search", "ui-summary", "chip-open"):
        assert gone not in css, gone
    # The machine words never reach a filter's choices (ops/CLAUDE.md).
    part = _part(CONVERTED["Submission queue"]["js"])
    assert "STATUSES" not in part and "needs_attention" not in part and "pending" not in part


def test_the_queue_starting_view_is_everything_but_closed():
    js = (ROOT / "ops/frontend/app.js").read_text()

    def var(name):
        m = re.search(rf"  var {name} = .*?;\n", js, re.S)
        assert m, name
        return m.group(0)

    out = _pure(var("RESPONSE_LABELS") + var("NO_REPLY") + var("RESPONSE_CHOICES") + var("OPEN_RESPONSES") + """
      const f = [{ key: "response", label: "Response status", kind: "several", options: RESPONSE_CHOICES, start: OPEN_RESPONSES,
                   test: (r, chosen) => chosen.indexOf(r.label) >= 0 }];
      const m = B.model(f);
      const rows = [{ label: "Closed" }, { label: "Reply owed" }, { label: "\u2014" }, { label: "New" }];
      const start = rows.filter(r => m.passes(r)).map(r => r.label);
      m.showEverything();
      console.log(JSON.stringify({ start, names: m.names(), all: rows.filter(r => m.passes(r)).length,
                                   choices: B.optionsOf(f[0]).map(o => o.label) }));
    """)
    assert out["start"] == ["Reply owed", "\u2014", "New"], "open: everything that is not Closed"
    assert out["names"] == [] and out["all"] == 4
    assert out["choices"][-2:] == ["No conversation", "Closed"] and len(out["choices"]) == 9


def test_system_settings_is_one_table_under_one_toolbar():
    js = (ROOT / "setup/frontend/app.js").read_text()
    part = _part(CONVERTED["System Settings"]["js"])
    declared = re.findall(r'\{ key: "(\w+)", label: "([^"]+)", kind: "(\w+)"', part)
    assert declared == [("overridden", "Overridden", "one"), ("overrideKind", "Kind of override", "several"),
                        ("restart", "Needs a restart", "one"), ("component", "Read by", "one"),
                        ("readonly", "Read-only", "one")]
    for text in ('key: "setup.settings", fixedSort: true',
                 'host: $("settingsBar"), noun: "setting|settings", filters: SETTINGS_FILTERS, text: settingText',
                 'search: { placeholder: "Search settings" }', 'actions: $("settingsActions")',
                 "bar.drawn({ shown: counts.shown, total: counts.total, tbody: $(\"settingsRows\") })",
                 'var ALL_AREAS = "All areas";',
                 "if (area && !areaMatches(area) && areas.some(areaMatches)) state.area = ALL_AREAS;",
                 "The search and the filters cover every area.",
                 'key: "setup.allSettings"', 'host: $("otherBar"), noun: "setting|settings", text: otherText'):
        assert text in js, text
    for gone in ("filterBox", "onlyOverridden", "searchWords", "rowMatches", "Nothing matches", "areaSection"):
        assert gone not in js, gone
    html = (ROOT / "setup/frontend/index.html").read_text()
    for gone in ('id="filterBox"', 'id="onlyOverridden"', "Filter settings", "Only overridden", 'id="historyKey"',
                 'id="historyBtn"'):
        assert gone not in html, gone
    # One table for the whole Settings tab: every group is a heading row in it.
    settings = _part(CONVERTED["System Settings"]["html"])
    assert settings.count("<table") == 1, "one table, however many groups of settings"
    assert 'id="settingsTable"' in settings and 'data-cbm-norow><td colspan="3">' in js


def test_the_settings_filters_and_the_all_areas_count_work():
    js = (ROOT / "setup/frontend/app.js").read_text()
    start = js.index("  var YES_NO = ")
    block = js[start:js.index("  var SOURCE_WORDS", start)]
    out = _pure(block + """
      const m = B.model(SETTINGS_FILTERS);
      const rows = [
        { key: "a", overridden: true, override: { temporary: true }, restart: false, component: "web", editable: true },
        { key: "b", overridden: true, override: { scoped: true }, restart: true, component: "worker", editable: true },
        { key: "c", overridden: false, restart: true, component: "both", editable: false },
      ];
      const keys = () => rows.filter(r => m.passes(r)).map(r => r.key).join("");
      const got = [keys()];
      m.set("overridden", "yes"); got.push(keys());
      m.set("overrideKind", ["temporary"]); got.push(keys() + ":" + m.names().join("+"));
      m.clear(); m.set("restart", "yes"); got.push(keys());
      m.clear(); m.set("component", "worker"); got.push(keys());
      m.clear(); m.set("readonly", "yes"); got.push(keys());
      m.clear(); m.set("overridden", "no"); got.push(keys());
      console.log(JSON.stringify(got));
    """)
    assert out == ["abc", "ab", "a:Overridden+Kind of override", "bc", "b", "c", "c"]


def test_the_other_setup_grids_have_the_toolbar_and_the_history_asks_the_server():
    js = (ROOT / "setup/frontend/app.js").read_text()
    for text in ('diffGrid = window.CBMGrid.enhance($("diffTable"), { key: "setup.diff", toolbar: DIFF_BAR });',
                 'noun: "difference|differences"',
                 'key: "setup.runs", fixedSort: true', 'noun: "recent run|recent runs", search: false',
                 'key: "setup.history", fixedSort: true',
                 'host: $("historyBar"), noun: "change|changes", server: true, filters: HISTORY_FILTERS',
                 '{ key: "setting", label: "Setting", kind: "long", many: false, options: settingChoices, param: "key" }',
                 '{ key: "when", label: "When", kind: "steps", dates: true, any: "Any time"',
                 'return { since: new Date(range.from + "T00:00:00").toISOString() };',
                 'window.CBMGridBar.scrollLoad($("historyTable"), moreHistory)',
                 "historyGrid.bar.drawn({ shown: historySeen.total, total: historySeen.all"):
        assert text in js, text
    assert "limit=200" not in js, "the history is no longer cut off at 200 rows"


def test_the_session_names_the_statuses_and_the_starting_three():
    from assignments import service
    assert service.DEFAULT_FILTER_STATUSES == ["Submitted", "Assignment Declined", "Assignment Dormant"]
    assert set(service.DEFAULT_FILTER_STATUSES) <= set(service.ENGAGEMENT_STATUSES)
    assert len(service.ENGAGEMENT_STATUSES) == 12


def test_the_rule_book_states_the_standard_and_only_what_is_built():
    rules = (ROOT / "UI-STANDARDS.md").read_text()
    ui31 = rules[rules.index("### UI-31"):rules.index("### UI-32")]
    for text in ("Filtered by: Status, Audience", "and 2 more", "Show everything", "a page declares its filters; it never writes its own",
                 "prds/grid-standard-plan.md", "Chapter News", "Leads", "Client Administration"):
        assert text in ui31, text
    assert "marked where it is" not in ui31 and "Filters are drop-down lists, one per filter" not in ui31
    ui5 = rules[rules.index("### UI-5"):rules.index("### UI-6")]
    assert "nothing sits below" in ui5.lower()
    plan = (ROOT / "prds/grid-standard-plan.md").read_text()
    for n in range(1, 13):
        assert f"GS{n}" in plan
