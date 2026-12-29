"""The one toolbar and filter panel of every grid (UI-STANDARDS.md UI-5, UI-31,
UI-38; prds/grid-standard-plan.md, rulings GS1 to GS12, and
prds/137-filter-consistency-plan.md, rulings FC1 to FC5 of 12-15-26: the two
forms of a panel and "Not set", on every system with no setting).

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
function choose(key, value) { var b = box(key, value); b.checked = true; b.fire("change"); }   // a round button
function chosen(key) { var b = group(key).querySelectorAll("input").filter(function (i) { return i.type === "radio" && i.checked; })[0]; return b ? b.value : null; }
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
  { key: "when", label: "Date", kind: "steps", dates: true, field: "day",
    param: function (v, range) { return { from: range.from }; } },
  { key: "zip", label: "ZIP code", kind: "typed", field: "zip", param: "zip" },
  { key: "batch", label: "Batch", kind: "one", param: "batch",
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
    # The script goes in on standard input: with the two forms (#137) the
    # shared files together passed the longest single argument Linux allows.
    res = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=30, env=env)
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
    { key: "batch", label: "Batch", kind: "several", field: "batch", param: "batch" },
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
        return g.getAttribute("data-filter") + ":" + (g.querySelectorAll("input").some(function (i) { return i.type === "checkbox"; }) ? "ticks"
          : g.querySelectorAll("input").some(function (i) { return i.type === "radio"; }) ? "round" : "typed"); });
      out = { kids: kids, left: left.slice(0, 2), label: label(), kinds: kinds,
              lists: document.querySelectorAll("select").length,
              foot: byClass("cbm-bar__panelbtns")[0].children.map(function (b) { return b.textContent; }),
              status: byClass("cbm-grid__status").length, panelAfterBar: host.children.indexOf(grid.bar.panel) === host.children.indexOf(barHost) + 1,
              expanded: press("Filter")[0].getAttribute("aria-expanded") };
    """)
    assert out["kids"] == ["cbm-bar__left", "cbm-bar__search", "cbm-bar__actions", "cbm-bar__options"]
    assert out["left"] == ["Filter", "Clear"]
    assert out["label"] == "Filtered by: Status · 4 of 5 items", "the starting view shows from the first moment"
    assert out["kinds"] == ["status:ticks", "team:round", "when:round", "zip:typed", "batch:round"]
    assert out["lists"] == 0, "no drop-down list is drawn in a panel"
    assert out["foot"] == ["Clear", "Show everything", "Close"]
    assert out["status"] == 0, "nothing sits below a grid that has the toolbar"
    assert out["panelAfterBar"] and out["expanded"] == "true"


#: A filter's declaration in a page script: an object that names its key, its
#: label and its kind on one line (the form every page script writes).
SPEC_START = re.compile(r"\{\s*key:\s*[^,{}\n]+,\s*label:\s*[^{}\n]*?\bkind:")
#: What a declaration may never say (#137): how the filter looks.
LOOKS = (("wide", re.compile(r"\bwide\s*:")), ("any", re.compile(r"\bany\s*:")), ("many", re.compile(r"\bmany\s*:")),
         ('kind: "long"', re.compile(r"""\bkind\s*:[^,\n]*["']long["']""")))


def _page_scripts():
    """Every script the application serves that a page could declare a filter
    in; the shared toolbar itself and vendored code are left out."""
    out = []
    for path in sorted(ROOT.glob("**/frontend/**/*.js")):
        rel = path.relative_to(ROOT).as_posix()
        if any(part in rel for part in (".venv/", "node_modules/", "/vendor/")) or path.name.endswith(".min.js"):
            continue
        if path == BAR_JS:
            continue
        out.append(path)
    return out


def _declarations(text: str):
    """Each filter declaration in a script: from its opening brace to the
    brace that closes it."""
    for m in SPEC_START.finditer(text):
        depth, at = 0, m.start()
        for at in range(m.start(), min(len(text), m.start() + 6000)):
            if text[at] == "{":
                depth += 1
            elif text[at] == "}":
                depth -= 1
                if depth == 0:
                    break
        yield text[m.start():at + 1]


def test_no_page_script_declares_how_a_filter_looks():
    """The guard of #137 (UI-31: the shared toolbar chooses the form; a page
    never does). A page declares what a filter is, several values, one value,
    steps or typed, and never `kind: "long"`, `wide`, `any` or `many`."""
    scripts = _page_scripts()
    assert len(scripts) > 40, "the page scripts were not found"
    found, seen = [], 0
    for path in scripts:
        text = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(ROOT).as_posix()
        if LOOKS[3][1].search(text):
            found.append(f'{rel}: kind: "long"')
        if "LONG_LIST" in text:
            found.append(f"{rel}: LONG_LIST")
        for spec in _declarations(text):
            seen += 1
            for name, pattern in LOOKS:
                if pattern.search(spec):
                    found.append(f"{rel}: {name} in {spec[:70]!r}")
    assert seen > 80, f"only {seen} filter declarations were read: the guard no longer finds them"
    assert found == [], "a page script declares a look:\n" + "\n".join(found)


def test_the_guard_reads_a_declaration_and_only_a_declaration():
    """The guard catches each look in a declaration, on one line or several,
    and leaves alone the same words outside one (a dialog's `wide: true`)."""
    bad = """
      var F = [
        { key: "a", label: "A", kind: "several", options: X, wide: true, field: "a" },
        { key: "b", label: "B", kind: "one", any: "All", param: "b" },
        { key: "c", label: "C", kind: "long", many: false,
          load: function () { return api("/x").then(function (r) { return r.list; }); } },
        { key: "d", label: "D", kind: "steps", dates: true,
          any: "Any time", start: "7" },
        { key: "e", label: "E", kind: big ? "long" : "several", options: X },
      ];
      openDialog(form, "Save", { wide: true });
      var rule = spec.editableWhen ? { any: spec.editableWhen } : null;
    """
    specs = list(_declarations(bad))
    assert len(specs) == 5
    hits = [[name for name, pattern in LOOKS if pattern.search(spec)] for spec in specs]
    assert hits == [["wide"], ["any"], ["many", 'kind: "long"'], ["any"], ['kind: "long"']]
    good = '{ key: "a", label: "A", kind: "one", options: [{ value: "any", label: "Anything" }], param: "many" }'
    assert [name for name, pattern in LOOKS if pattern.search(good)] == []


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
      var panelTeam = chosen("team");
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
    remembered value keeps its filter offered, so it can be unticked. The
    Status here refuses "Not set" (notSet: false), so the rule is seen alone;
    with "Not set" the same list offers Status (the tests of FC4, below)."""
    out = _page("""
      var rows = [{ name: "A", status: "" }, { name: "B", status: "" }], unread = false;
      var filters = [
        { key: "status", label: "Status", kind: "several", field: "status", notSet: false,
          options: function () { return rows.map(function (r) { return r.status; }).filter(Boolean); } },
        { key: "mail", label: "Mail", kind: "one", options: [{ value: "unread", label: "Unread only" }],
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
    # Resources (#158; tests/test_resources_app.py names each one's filters).
    "Resources": {
        "html": ("resources/frontend/index.html", '<section id="catalogueView"', '<section id="mineView"'),
        "js": ("resources/frontend/app.js", "// --- one grid", "// --- my suggestions"),
    },
    "Resources, my suggestions": {
        "html": ("resources/frontend/index.html", '<section id="mineView"', '<section id="committeeView"'),
        "js": ("resources/frontend/app.js", "// --- my suggestions", "function suggest() {"),
    },
    "Resources, the committee": {
        "html": ("resources/frontend/index.html", '<section id="ownPart"', '<section id="pageView"'),
        "js": ("resources/frontend/committee.js", "// --- the grids", "function answerFlag(id) {"),
    },
    "Central resources, submissions": {
        "html": ("central/frontend/index.html", '<div id="resSubmissionsPart"', '<div id="resLibraryPart"'),
        "js": ("central/frontend/resources.js", "// --- the grids (UI-31", "// --- the parts"),
    },
    "Central resources, the network's": {
        "html": ("central/frontend/index.html", '<div id="resLibraryPart"', '<div id="resFlagsPart"'),
        "js": ("central/frontend/resources.js", "// --- the grids (UI-31", "// --- the parts"),
    },
    "Central resources, flags": {
        "html": ("central/frontend/index.html", '<div id="resFlagsPart"', '<div id="resCategoriesPart"'),
        "js": ("central/frontend/resources.js", "// --- the grids (UI-31", "// --- the parts"),
    },
    "Central resources, categories": {
        "html": ("central/frontend/index.html", '<div id="resCategoriesPart"', '<div id="resLimitsPart"'),
        "js": ("central/frontend/resources.js", "// --- the grids (UI-31", "// --- the parts"),
    },
    "Central resources, limits": {
        "html": ("central/frontend/index.html", '<div id="resLimitsPart"', '<div id="resPage"'),
        "js": ("central/frontend/resources.js", "// --- the grids (UI-31", "// --- the parts"),
    },
    # What a client opened; the member's own, in Mentor Administration, is the same grid.
    "Resources, what was opened": {
        "html": ("sessions/frontend/index.html", '<div class="sx__dpanel" data-dpanel="resources"', "<!-- Evaluations (Business Evaluation"),
        "js": ("resources/frontend/links.js", "// --- what was opened", "// --- the links"),
    },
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
    "Old lists": {
        "html": ("campaigns/frontend/index.html", '<section class="cm__panel ls__index">', '<section class="cm__panel ls__detail"'),
        "js": ("campaigns/frontend/lists.js", "// --- the list of lists' toolbar and filters (the old screens", "function staticLists("),
    },
    "Old list used by": {
        "html": ("campaigns/frontend/index.html", '<section class="cm__card" id="ls_usedCard"', '<section class="cm__card" id="ls_versionsCard"'),
        "js": ("campaigns/frontend/lists.js", "// --- used by: its toolbar", "// --- a static list: Add people"),
    },
    "Old list members": {
        "html": ("campaigns/frontend/index.html", '<section class="cm__card" id="ls_membersCard"', "<!-- ============================ CALLS"),
        "js": ("campaigns/frontend/lists.js", "// --- members: their toolbar", "function exportMembers() {"),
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
    "Central courses": {
        "html": ("central/frontend/index.html", "<!-- The Courses tab", '<div id="courseEdit"'),
        "js": ("central/frontend/courses.js", "// --- the list", "// --- one course: the editor"),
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
        ("assigned", "Assigned to", "several"), ("level", "Level", "several"),
        ("replied", "Replied, not yet converted", "one"), ("status", "Lead status", "several"),
        ("exit", "Stopped because", "several"), ("source", "Lead Source", "several"), ("batch", "Batch", "several"),
        ("place", "ZIP or city", "typed"), ("arrived", "Arrived", "steps"), ("camp", "In a campaign", "several"),
        ("gate", "Service area", "several"), ("fit", "Fit at least", "steps")]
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
                        ("restart", "Needs a restart", "one"), ("component", "Read by", "several"),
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
                 '{ key: "setting", label: "Setting", kind: "several", was: "one", options: settingChoices, param: "key" }',
                 '{ key: "when", label: "When", kind: "steps", dates: true,',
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
    # #137: the two forms replace GS6's five kinds of control.
    for text in ("**A panel has one of two forms, and never a mixture**", "rulings FC1 to FC5",
                 "`prds/137-filter-consistency-plan.md`", "The shared toolbar chooses the form by counting; a page never does.",
                 "**The open form,** where the filters together offer 30 choices or fewer and no one filter offers more than 15",
                 "More than 8 choices run down two columns.", "**The closed form,** for every other grid",
                 "A list of more than 12 choices has a small box that narrows it as the member types.",
                 "**A typed box** only for a value no list could hold",
                 '**"Any" is the one name for no filter,** on every grid.',
                 '**"Not set" finds the records with no value.**',
                 "**A filter with nothing to choose is not offered,** and returns when it has a choice.",
                 "This is a recorded exception to UI-8.",
                 "test_no_page_script_declares_how_a_filter_looks"):
        assert text in ui31, text
    assert "One kind of control for each kind of question" not in ui31
    assert "a single-choice list, where only one value makes sense" not in ui31
    assert "FILTER_FORMS" not in rules, "the rule holds on every system: no switch is named"
    ui5 = rules[rules.index("### UI-5"):rules.index("### UI-6")]
    assert "nothing sits below" in ui5.lower()
    plan = (ROOT / "prds/grid-standard-plan.md").read_text()
    for n in range(1, 13):
        assert f"GS{n}" in plan
    assert "**GS6. Replaced by rulings FC1 to FC5**" in plan
    recipe = plan[plan.index("## 5. The recipe"):plan.index("## 6. The grids")]
    for gone in ('kind: "long"', "wide: true", "many: false", " any: "):
        assert gone not in recipe, gone


# --- the two forms of the panel (#137, rulings FC1 to FC5) -------------------------------

#: The body class the FILTER_FORMS switch put on a staff page until it was
#: removed (#137, task 3). Nothing reads it now.
OLD_SWITCH_CLASS = "cbm-filter-forms"

#: Helpers for a panel drawn in one of the two forms.
FORMS_JS = r"""
function inputs(key) { return group(key).querySelectorAll("input"); }
function types(key) { return inputs(key).map(function (i) { return i.type; }).filter(function (t, n, a) { return a.indexOf(t) === n; }); }
function rowsOf(key) { return group(key).querySelectorAll("label").filter(function (l) { return l.classList.contains("cbm-bar__tick"); }); }
function texts(key) { return rowsOf(key).map(function (l) { return l.textContent; }); }
function on(key) { return inputs(key).filter(function (i) { return i.checked; }).map(function (i) { return i.value; }); }
function boxOf(key) { return group(key).querySelectorAll("button").filter(function (b) { return b.classList.contains("cbm-bar__box"); })[0]; }
function words(key) { return byClass("cbm-bar__boxwords").filter(function (w) { return group(key).contains(w); })[0].textContent; }
function dropOf(key) { return byClass("cbm-bar__drop").filter(function (d) { return group(key).contains(d); })[0]; }
function formNow(grid) { var c = grid.bar.panel.className; return c.indexOf("cbm-bar__panel--open") >= 0 ? "open" : c.indexOf("cbm-bar__panel--closed") >= 0 ? "closed" : "none"; }
function list(n, word) { var out = []; for (var i = 1; i <= n; i++) out.push((word || "Choice") + " " + i); return out; }
function pick(key, value) { var b = box(key, value); b.checked = true; b.fire("change"); b.fire("click"); }
function openPanel(filters, key) {
  var grid = CBMGrid.enhance(table, { key: key || "test.forms", toolbar: { host: barHost, noun: "item|items", filters: filters } });
  return grid.bar.ready.then(function () { grid.bar.drawn({ shown: 5, total: 5 }); press("Filter")[0].click(); return wait(20); }).then(function () { return grid; });
}
var CLOSED = [
  { key: "status", label: "Status", kind: "several", options: ["Draft", "Published", "Expired", "Withdrawn"], field: "status" },
  { key: "team", label: "Audience", kind: "one", options: ["Mentor Team", "Staff"], field: "team" },
  { key: "twelve", label: "Twelve", kind: "several", options: list(12), field: "x" },
  { key: "person", label: "Person", kind: "several", options: list(16, "Person"), field: "y" },
  { key: "zip", label: "ZIP code", kind: "typed", field: "zip" },
];
"""


def _forms(steps: str, answers: dict | None = None, more: str = "", body_class: str = ""):
    return _page(steps, body_class=body_class, answers=answers, before=FORMS_JS + more)


def test_the_switch_is_gone_and_every_system_has_the_two_forms():
    """#137, task 3: FILTER_FORMS is removed. No setting, no body class, no
    line on the System Settings page; the shared toolbar reads no switch, and
    the server reads "Not set" with none."""
    from core import branding, grid_filters, settings_areas, settings_registry
    from core.config import Settings

    assert "filter_forms" not in Settings.model_fields
    staff = '<html><head><script src="/shared/textsize.js"></script></head><body><p>x</p></body></html>'
    assert OLD_SWITCH_CLASS not in branding.render_page(staff, Settings(_env_file=None))
    assert "filter_forms" not in branding.brand_key(Settings(_env_file=None))
    assert [s for s in settings_registry.SETTINGS if s.key == "filter_forms"] == []
    for module in (branding, settings_areas, settings_registry, grid_filters):
        assert "filter_forms" not in Path(module.__file__).read_text(), module.__name__
    assert "filter_forms" not in (ROOT / "core/config.py").read_text()
    assert '"key": "filter_forms"' not in (ROOT / "tests/fixtures/setup_payload_before_integrations.json").read_text()
    assert not hasattr(grid_filters, "on"), "the server reads Not set with no switch"
    for path in (BAR_JS, BAR_CSS):
        text = path.read_text()
        assert OLD_SWITCH_CLASS not in text and "FILTER_FORMS" not in text, path.name


def test_the_old_drawing_is_gone_and_a_stale_body_class_changes_nothing():
    """The panel has no drawing but the two forms: no drop-down list, no
    scrolling tick list, no row of tick boxes across the panel. It is drawn
    in a form with no body class, and exactly the same on a page that still
    carries the old switch's class (a cached page from before the release)."""
    js, css = BAR_JS.read_text(), BAR_CSS.read_text()
    for gone in ('el("select"', "cbm-bar__select", "cbm-bar__ticks", "cbm-bar__group--wide", "f.wide", "f.any", "f.many",
                 '"long"', "formsOn", "_forms"):
        assert gone not in js, gone
    for gone in ("cbm-bar__select", "cbm-bar__ticks", "cbm-bar__group--wide"):
        assert gone not in css, gone
    steps = """
      var grid = await openPanel(SET, "test.old");
      out = { form: formNow(grid), selects: document.querySelectorAll("select").length,
              types: SET.map(function (f) { return types(f.key); }), boxes: byClass("cbm-bar__box").length,
              texts: SET.map(function (f) { return f.kind === "typed" ? null : texts(f.key); }) };
    """
    for filters, form in (("FILTERS", "open"), ("CLOSED", "closed")):
        plain = _forms(steps, more=f"var SET = {filters};")
        stale = _forms(steps, more=f"var SET = {filters};", body_class=OLD_SWITCH_CLASS)
        assert plain["form"] == form and plain["selects"] == 0
        assert stale == plain, "the old switch's class is read by nothing"


def test_the_rule_counts_thirty_in_all_and_fifteen_in_one():
    """FC2, at its edges. "Any" is not counted, a typed box is not counted,
    and a value a filter holds outside its list is a choice it shows."""
    out = _pure("""
      function f(key, n, more) { var o = []; for (var i = 1; i <= n; i++) o.push("v" + i);
        var s = { key: key, label: key, kind: "several", options: o }; Object.keys(more || {}).forEach(function (k) { s[k] = more[k]; }); return s; }
      var typed = { key: "t", label: "ZIP", kind: "typed" };
      console.log(JSON.stringify({
        numbers: B.FORM,
        thirty: B.formOf([f("a", 15), f("b", 15)], {}),
        thirtyOne: B.formOf([f("a", 15), f("b", 15), f("c", 1)], {}),
        fifteen: B.formOf([f("a", 15)], {}),
        sixteen: B.formOf([f("a", 16)], {}),
        anyNotCounted: [B.formOf([f("a", 15, { kind: "one" })], {}), B.formOf([f("a", 15, { kind: "one" }), f("b", 15, { kind: "steps" })], {}),
                        B.choicesOf(f("a", 3, { kind: "one" }), "").length],
        typedNotCounted: B.formOf([f("a", 15), f("b", 15), typed], { t: "44107" }),
        heldOutside: B.formOf([f("a", 15, { options: function () { return this_; } })], { a: ["gone"] }),
        dates: B.choicesOf({ key: "d", kind: "steps", dates: true }, "").length,
        none: B.formOf([], {}),
      }));
      """.replace("this_", '["v1","v2","v3","v4","v5","v6","v7","v8","v9","v10","v11","v12","v13","v14","v15"]'))
    assert out["numbers"]["total"] == 30 and out["numbers"]["one"] == 15
    assert out["numbers"]["columns"] == 8 and out["numbers"]["narrow"] == 12
    assert out["thirty"] == "open" and out["thirtyOne"] == "closed"
    assert out["fifteen"] == "open" and out["sixteen"] == "closed"
    assert out["anyNotCounted"] == ["open", "open", 3], '"Any" is not a choice that is counted'
    assert out["typedNotCounted"] == "open", "a typed box is not counted"
    assert out["heldOutside"] == "closed", "a remembered value the list no longer holds is shown, so it is counted"
    assert out["dates"] == 4 and out["none"] == "open"


def test_a_filter_left_out_is_not_counted():
    """FC5 with FC2: a filter with nothing to choose is not in the panel and
    not in the count; when it gains a choice it is counted from the next opening."""
    out = _forms("""
      var extra = [];
      var grid = await openPanel([
        { key: "a", label: "A", kind: "several", options: list(15), field: "a" },
        { key: "b", label: "B", kind: "several", options: list(15), field: "b" },
        { key: "c", label: "C", kind: "several", options: function () { return extra; }, field: "c" },
        { key: "zip", label: "ZIP code", kind: "typed", field: "zip" },
      ]);
      var first = [formNow(grid), byClass("cbm-bar__group").map(function (g) { return g.getAttribute("data-filter"); })];
      extra = ["One"];
      grid.bar.refresh();
      var stays = formNow(grid);                 // counted when the panel opens, not under the member's hand
      press("Close")[0].click(); press("Filter")[0].click();
      out = { first: first, stays: stays, reopened: formNow(grid) };
    """)
    assert out["first"] == ["open", ["a", "b", "zip"]]
    assert out["stays"] == "open" and out["reopened"] == "closed"


def test_each_kind_is_tick_boxes_or_round_buttons_and_any_is_the_one_name():
    """FC3 and the plan's "What the declaration becomes": several is tick
    boxes; one and steps are round buttons with "Any" first; typed is the
    typed box. No drop-down list, no scrolling list and no narrowing box in an
    open panel. A look written into a declaration is read by nothing: the
    guard above keeps the page scripts free of them."""
    out = _forms("""
      var filters = FILTERS.concat([{ key: "areas", label: "Areas", kind: "several", options: ["North", "South"], field: "x" },
                                    { key: "mail", label: "Mail", kind: "one", any: "All", wide: true, options: ["Unread"], field: "m" }]);
      var grid = await openPanel(filters, "test.kinds");
      await wait(20);
      out = { form: formNow(grid),
              types: filters.map(function (f) { return [f.key, types(f.key)]; }),
              texts: { team: texts("team"), when: texts("when"), batch: texts("batch"), mail: texts("mail"), status: texts("status") },
              selects: document.querySelectorAll("select").length,
              scroll: byClass("cbm-bar__choices--scroll").length,
              narrow: byClass("cbm-bar__narrow").length, boxes: byClass("cbm-bar__box").length,
              tags: ["status", "team", "zip"].map(function (k) { return group(k).tagName; }) };
    """)
    assert out["form"] == "open"
    assert dict(out["types"]) == {"status": ["checkbox"], "team": ["radio"], "when": ["radio"], "zip": ["text"],
                                  "batch": ["radio"], "areas": ["checkbox"], "mail": ["radio"]}
    assert out["texts"]["team"] == ["Any", "Mentor Team", "Staff"]
    assert out["texts"]["when"] == ["Any", "Last 7 days", "Last 30 days", "Last 90 days", "This year"], 'never "Any time"'
    assert out["texts"]["batch"] == ["Any", "Spring", "Summer", "Autumn"]
    assert out["texts"]["mail"] == ["Any", "Unread"], 'never "All", whatever a declaration says'
    assert out["texts"]["status"] == ["Draft", "Published", "Expired", "Withdrawn"], "tick boxes have no Any"
    assert out["selects"] == 0 and out["scroll"] == 0 and out["narrow"] == 0 and out["boxes"] == 0
    assert out["tags"] == ["FIELDSET", "FIELDSET", "LABEL"]


def test_an_open_filter_runs_down_two_columns_above_eight_choices():
    out = _forms("""
      var grid = await openPanel([
        { key: "eight", label: "Eight", kind: "several", options: list(8), field: "a" },
        { key: "nine", label: "Nine", kind: "several", options: list(9), field: "b" },
        { key: "ten", label: "Ten", kind: "one", options: list(10), field: "c" },
      ]);
      function two(key) { var l = byClass("cbm-bar__choices").filter(function (c) { return group(key).contains(c); })[0];
        return [l.classList.contains("cbm-bar__choices--two"), l.style.gridTemplateRows || ""]; }
      out = { form: formNow(grid), eight: two("eight"), nine: two("nine"), ten: two("ten") };
    """)
    assert out["form"] == "open"
    assert out["eight"] == [False, ""]
    assert out["nine"] == [True, "repeat(5, auto)"], "nine choices: five down, then four"
    assert out["ten"] == [True, "repeat(6, auto)"], '"Any" and ten choices: six down, then five'
    css = BAR_CSS.read_text()
    assert ".cbm-bar__choices--two { display: grid; grid-auto-flow: column;" in css, "the choices run down, never across"


def test_a_closed_box_says_what_is_chosen_in_words():
    """The closed form: "Any", then the values in words while they fit, then
    "3 chosen". One value is always said in words."""
    pure = _pure("""
      var fits = function (t) { return t.length <= 12; };
      console.log(JSON.stringify([B.boxWords([], fits), B.boxWords(["Active"], fits), B.boxWords(["A very long single value"], fits),
        B.boxWords(["New", "Replied"], fits), B.boxWords(["New", "Replied", "Stopped"], fits),
        B.boxWords(["Draft", "Published"]), B.boxWords(["Draft", "Published", "Expired"])]));
    """)
    assert pure == ["Any", "Active", "A very long single value", "New, Replied", "3 chosen", "Draft, Published", "3 chosen"]
    out = _forms("""
      var grid = await openPanel(CLOSED, "test.words");
      var seen = [formNow(grid), words("status"), words("team"), words("person")];
      boxOf("status").click();
      tick("status", "Draft", true); seen.push(words("status"));
      tick("status", "Published", true); seen.push(words("status"));
      tick("status", "Expired", true); seen.push(words("status"));
      var marked = [group("status").classList.contains("is-on"), group("team").classList.contains("is-on")];
      boxOf("team").click();
      pick("team", "Staff"); seen.push(words("team"));
      out = { seen: seen, marked: marked, title: boxOf("status").getAttribute("title"), spoken: boxOf("status").getAttribute("aria-label"),
              typed: inputs("zip").map(function (i) { return i.type; }), selects: document.querySelectorAll("select").length,
              active: grid.bar.active() };
    """)
    assert out["seen"] == ["closed", "Any", "Any", "Any", "Draft", "Draft, Published", "3 chosen", "Staff"]
    assert out["marked"] == [True, False], "a filter that is on keeps the navy bar and bold label"
    assert out["title"] == "Draft, Published, Expired" and out["spoken"] == "Status: Draft, Published, Expired"
    assert out["typed"] == ["text"], "a typed box appears in either form"
    assert out["selects"] == 0
    assert out["active"] == ["status", "team"], "the label names the same filters as before"


def test_a_closed_list_opens_under_its_box_one_at_a_time():
    """Pressing a box opens the same tick boxes or round buttons; a
    several-value list stays open while the member ticks, a one-value list
    closes on the choice; one list open at a time; a press outside or Escape
    closes the list, and a second Escape closes the panel."""
    out = _forms("""
      var grid = await openPanel(CLOSED, "test.lists");
      function shown() { return ["status", "team", "twelve", "person"].filter(function (k) { return !dropOf(k).hidden; }); }
      var steps = [shown().slice()];
      boxOf("status").click(); steps.push(shown().slice());
      var expanded = boxOf("status").getAttribute("aria-expanded");
      tick("status", "Draft", true); box("status", "Draft").fire("click"); steps.push(shown().slice());   // stays open
      boxOf("team").click(); steps.push(shown().slice());                                                  // one at a time
      var radios = [types("team"), texts("team")];
      pick("team", "Staff"); steps.push(shown().slice());                                                  // closes on the choice
      var back = document.activeElement === boxOf("team");
      boxOf("person").click(); host.fire("click"); steps.push(shown().slice());                            // a press outside
      boxOf("person").click();
      boxOf("person").fire("keydown", { key: "Escape" });
      var afterOne = [shown().slice(), grid.bar.panel.hidden, document.activeElement === boxOf("person")];
      boxOf("person").fire("keydown", { key: "Escape" });
      var afterTwo = [grid.bar.panel.hidden, document.activeElement === press("Filter")[0]];
      out = { steps: steps, expanded: expanded, radios: radios, back: back, afterOne: afterOne, afterTwo: afterTwo,
              values: grid.bar.view().filters };
    """)
    assert out["steps"] == [[], ["status"], ["status"], ["team"], [], []]
    assert out["expanded"] == "true"
    assert out["radios"] == [["radio"], ["Any", "Mentor Team", "Staff"]]
    assert out["back"] is True, "after a one-value choice the keyboard is back on the box"
    assert out["afterOne"] == [[], False, True], "the first Escape closes the list and leaves the panel open"
    assert out["afterTwo"] == [True, True], "the second Escape closes the panel, the keyboard back on Filter"
    assert out["values"]["status"] == ["Draft"] and out["values"]["team"] == "Staff"


def test_a_closed_list_has_the_narrowing_box_above_twelve_choices():
    out = _forms("""
      var grid = await openPanel(CLOSED, "test.narrow");
      function narrow(key) { return dropOf(key).querySelectorAll("input").filter(function (i) { return i.type === "search"; }); }
      function scrolls(key) { return byClass("cbm-bar__choices--scroll").some(function (l) { return dropOf(key).contains(l); }); }
      var twelve = [narrow("twelve").length, scrolls("twelve")], sixteen = [narrow("person").length, scrolls("person")];
      boxOf("person").click();
      var focused = document.activeElement === narrow("person")[0];
      tick("person", "Person 3", true);
      var n = narrow("person")[0]; n.value = "person 1"; n.fire("input");
      var left = rowsOf("person").filter(function (l) { return !l.hidden; }).map(function (l) { return l.textContent; });
      out = { twelve: twelve, sixteen: sixteen, focused: focused, placeholder: n.placeholder, left: left };
    """)
    assert out["twelve"] == [0, False], "twelve choices: neither the box nor a scrolling list"
    assert out["sixteen"] == [1, True] and out["placeholder"] == "Type to narrow this list"
    assert out["focused"] is True
    assert out["left"] == ["Person 1", "Person 3", "Person 10", "Person 11", "Person 12", "Person 13", "Person 14",
                           "Person 15", "Person 16"], "the list narrows as the member types; a ticked choice stays"


#: A member's memory as the drawing before #137 wrote it, one value per kind
#: that drawing had: tick boxes (a list), a drop-down list (one text), a list
#: of steps (one text), a typed box (text), a long list of one choice (one
#: text, `batch`) and a long list of several (a list, `person`).
REMEMBERED = {"/api/portal/preferences/grid.test.grid": {"value": {
    "sort": [{"col": "status", "dir": "desc"}], "widths": {},
    "filters": {"bar": 1, "values": {"status": ["Withdrawn", "Draft"], "team": "Staff", "when": "30",
                                     "zip": "441", "batch": "Summer"}}}}}
REMEMBERED_LONG = json.loads(json.dumps(REMEMBERED))
REMEMBERED_LONG["/api/portal/preferences/grid.test.grid"]["value"]["filters"]["values"]["person"] = ["Person 12", "Person 3"]


def test_a_remembered_filter_shows_unchanged_in_either_form():
    """The plan's "What a member's remembered filters do": keys and values are
    unchanged, so a memory stored under the drawing before #137, with a value
    of every kind that drawing had, loads whole in the open form and in the
    closed form, gives the same view, and opening the panel writes nothing
    different to the memory. A further choice is saved in the same shape."""
    steps = """
      var filters = FILTERS.concat(typeof MORE === "undefined" ? [] : MORE);
      var grid = CBMGrid.enhance(table, { key: "test.grid", toolbar: { host: barHost, noun: "item|items", filters: filters } });
      await grid.bar.ready;
      var shown = ROWS.filter(function (r) { return grid.bar.test(r); }).map(function (r) { return r.name; });
      grid.bar.drawn({ shown: shown.length, total: ROWS.length });
      press("Filter")[0].click();
      await wait(20);
      var view = grid.bar.view().filters, line = label(), names = grid.bar.active(), params = grid.bar.params();
      await wait(900);
      var puts = PUTS.map(function (p) { return p.body.value.filters; });
      out = { view: view, line: line, names: names, params: params, shown: shown, puts: puts, form: formNow(grid),
              marked: byClass("cbm-bar__group").filter(function (g) { return g.classList.contains("is-on"); })
                        .map(function (g) { return g.getAttribute("data-filter"); }),
              zip: inputs("zip").filter(function (i) { return i.type === "text"; })[0].value };
      out.on = { status: on("status"), team: on("team"), when: on("when"), batch: on("batch") };
      if (out.form === "closed") { out.words = ["status", "team", "when", "batch", "person"].map(words); out.person = on("person"); }
      if (out.form === "closed") boxOf("status").click();
      tick("status", "Published", true);                    // a further choice is saved in the same shape
      await wait(900);
      out.saved = PUTS[PUTS.length - 1].body.value;
    """
    opened = _forms(steps, answers=REMEMBERED)
    closed = _forms(steps, answers=REMEMBERED_LONG, more="""
      var MORE = [{ key: "person", label: "Person", kind: "several", options: list(16, "Person"), field: "y" }];""")
    assert (opened["form"], closed["form"]) == ("open", "closed")
    stored = REMEMBERED["/api/portal/preferences/grid.test.grid"]["value"]["filters"]["values"]
    for run in (opened, closed):
        assert {k: v for k, v in run["view"].items() if k != "person"} == stored, "every stored value is loaded as it was stored"
        assert run["names"][:5] == ["status", "team", "when", "zip", "batch"] and run["marked"] == run["names"]
        assert run["shown"] == [] and run["zip"] == "441"
        assert run["params"]["status"] == ["Withdrawn", "Draft"] and run["params"]["team"] == "Staff"
        assert run["params"]["zip"] == "441" and run["params"]["batch"] == "Summer" and re.fullmatch(r"\d{4}-\d\d-\d\d", run["params"]["from"])
        assert run["on"] == {"status": ["Draft", "Withdrawn"], "team": ["Staff"], "when": ["30"], "batch": ["Summer"]}
        saved = run["saved"]["filters"]
        assert saved["bar"] == 1 and saved["values"]["status"] == ["Withdrawn", "Draft", "Published"]
        assert {k: saved["values"][k] for k in ("team", "when", "zip", "batch")} == {
            "team": "Staff", "when": "30", "zip": "441", "batch": "Summer"}, "the stored keys and values are as before"
        assert run["saved"]["sort"] == [{"col": "status", "dir": "desc"}]
    assert opened["line"] == "Filtered by: Status, Audience, Date and 2 more · 0 of 5 items"
    assert all(p["values"] == stored for p in opened["puts"]), "opening the panel never rewrites a stored value"
    assert closed["view"]["person"] == ["Person 12", "Person 3"], "a long list's several values load as stored"
    assert closed["person"] == ["Person 3", "Person 12"] and closed["saved"]["filters"]["values"]["person"] == ["Person 12", "Person 3"]
    assert closed["words"] == ["Draft, Withdrawn", "Staff", "Last 30 days", "Summer", "Person 3, Person 12"]


def test_a_value_stored_by_the_old_drawing_loads_under_the_new_declaration():
    """The model alone, for each page script task 3 changed: a filter once
    declared `long` (several values), `long` with `many: false` (one value),
    `one` with its own word for "Any", and `several` with `wide` keeps its
    key, so what the member stored comes back exactly; and a stored value of
    the wrong shape does no harm."""
    out = _pure("""
      const filters = [
        { key: "industry", label: "Industry experience", kind: "several", field: "industry" },      // was long
        { key: "person", label: "Person", kind: "one", param: "person" },                            // was long, many: false
        { key: "show", label: "Show", kind: "one", options: ["unread", "awaiting"], field: "show" },  // was one, any: "All conversations"
        { key: "form", label: "Form", kind: "several", options: ["client", "partner"], field: "form" }, // was several, wide
        { key: "when", label: "When", kind: "steps", dates: true, field: "day" },                     // was steps, any: "Any time"
      ];
      const stored = { bar: 1, values: { industry: ["Retail", "Food"], person: "u-17", show: "awaiting", form: ["partner"], when: "90" } };
      const m = B.model(filters, new Date(2026, 11, 15));
      const took = m.fromMemory(JSON.parse(JSON.stringify(stored)));
      const back = m.toMemory();
      const odd = B.model(filters.map(f => Object.assign({}, f)));
      odd.fromMemory({ bar: 1, values: { industry: "Retail", person: ["u-17", "u-18"], show: "gone", form: "partner", when: ["30"] } });
      console.log(JSON.stringify({ took, back, same: JSON.stringify(back) === JSON.stringify(stored), names: m.names(), odd: odd.values() }));
    """)
    assert out["took"] is True and out["same"] is True, "the memory comes back exactly as it was stored"
    assert out["names"] == ["Industry experience", "Person", "Show", "Form", "When"]
    assert out["odd"] == {"industry": ["Retail"], "person": "u-17", "show": "", "form": ["partner"], "when": "30"}, (
        "a single text for a several-value filter becomes a list of one, a list for a one-value filter its first value, "
        "and a value a fixed list does not hold is dropped")


def test_the_two_forms_keep_the_ui_rules():
    """UI-6: every colour a token (tests/test_ui_tokens.py reads the whole
    file). UI-8: nothing greyed out. UI-34: a focus ring on the box. UI-35: in
    a narrow window the open form's filters stack. UI-4: no width cap."""
    css = BAR_CSS.read_text()
    forms = css[css.index("the two forms of the panel"):css.index(".cbm-bar__panelfoot {")]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b(?![^(]*\))", re.sub(r"var\([^()]*(\([^()]*\))?[^()]*\)", "", forms)), (
        "a colour outside a token")
    assert ".cbm-bar__box:focus-visible { outline: 2px solid" in forms
    assert "max-width" not in forms
    assert "height: var(--cbm-button-height, 36px)" in forms, "a box is 36 pixels high, as a button is"
    narrow = css[css.index("@media (max-width: 699px)"):]
    assert ".cbm-bar__panel--open .cbm-bar__filters { flex-direction: column;" in narrow
    js = BAR_JS.read_text()
    assert "disabled" not in js
    assert 'narrow.placeholder = "Type to narrow this list"' in js


# --- "Not set": the records with no value (#137, ruling FC4) -----------------------------

#: The reserved value of the "Not set" choice, as the server knows it.
NOT_SET = "__cbm_not_set__"

BLANKS = """
  const NS = B.NOT_SET;
  const filters = [
    { key: "status", label: "Status", kind: "several", options: () => ["Active", "Paused"], field: "status" },
    { key: "type", label: "Type", kind: "one", options: ["Mentor", "Member"], field: "type" },
    { key: "areas", label: "Areas", kind: "several", options: ["North", "South"], field: "areas" },
    { key: "when", label: "Date", kind: "steps", dates: true, field: "day" },
    { key: "zip", label: "ZIP code", kind: "typed", field: "zip" },
  ];
  const rows = [
    { name: "Ada", status: "Active", type: "Mentor", areas: ["North"], day: "2026-12-10", zip: "44107" },
    { name: "Ben", status: "", type: "Member", areas: [], day: "", zip: "" },
    { name: "Cy", status: null, type: "Mentor", areas: ["South"], day: "2026-12-11", zip: "44113" },
    { name: "Di", status: "Paused", type: "Mentor", areas: [""], day: "2026-12-12", zip: "44113" },
  ];
  const draw = (m, list) => { const shown = (list || rows).filter(r => m.passes(r)).map(r => r.name); m.swept((list || rows).length); return shown; };
  const values = (f, v) => B.choicesOf(f, v).map(o => o.value);
  const labels = (f, v) => B.choicesOf(f, v).map(o => o.label);
"""


def test_the_reserved_value_is_one_text_in_the_browser_and_on_the_server():
    from core import grid_filters
    assert grid_filters.NOT_SET == NOT_SET
    assert _pure("console.log(JSON.stringify(B.NOT_SET));") == NOT_SET
    assert NOT_SET != "Not set" and "\x00" not in NOT_SET, "it is kept in the member's memory as any other value"


def test_not_set_is_offered_only_while_a_row_is_blank_and_is_last():
    """FC4, the automatic case: a filter the browser tests by `field` offers
    "Not set" from the drawing after a tested row was blank, last in its
    list, and loses it at the drawing after no row is. A date step and a
    typed box never offer it."""
    out = _pure(BLANKS + """
      const m = B.model(filters, new Date(2026, 11, 14));
      const [status, type, areas, when] = filters;
      const before = [values(status, []), values(type, "")];
      const all = draw(m);
      const offered = { status: labels(status, []), type: labels(type, ""), areas: labels(areas, []),
                        when: values(when, "").indexOf(NS), options: B.optionsOf(status).map(o => o.value) };
      const full = rows.map(r => Object.assign({}, r, { status: r.status || "Active", areas: ["North"] }));
      draw(m, full);
      const gone = { status: values(status, []), type: values(type, ""), areas: values(areas, []) };
      draw(m);                                   // a blank row is back
      const back = values(status, []);
      m.swept(4);                                // a drawing with no row tested: the answer stands
      const stands = values(status, []);
      m.swept(0);                                // an empty list has no blank record
      const empty = values(status, []);
      console.log(JSON.stringify({ before, all, offered, gone, back, stands, empty }));
    """)
    assert out["before"] == [["Active", "Paused"], ["Mentor", "Member"]], "not before a row was seen"
    assert out["all"] == ["Ada", "Ben", "Cy", "Di"]
    assert out["offered"]["status"] == ["Active", "Paused", "Not set"], "last in its list"
    assert out["offered"]["type"] == ["Mentor", "Member"], "no row has a blank type"
    assert out["offered"]["areas"] == ["North", "South", "Not set"], "an empty list is blank, and a list holding one blank"
    assert out["offered"]["when"] == -1 and out["offered"]["options"] == ["Active", "Paused", NOT_SET]
    assert out["gone"] == {"status": ["Active", "Paused"], "type": ["Mentor", "Member"], "areas": ["North", "South"]}
    assert out["back"] == ["Active", "Paused", NOT_SET] and out["stands"] == out["back"]
    assert out["empty"] == ["Active", "Paused"]


def test_not_set_finds_the_blank_records_alone_or_beside_other_values():
    out = _pure(BLANKS + """
      const m = B.model(filters, new Date(2026, 11, 14));
      draw(m);
      const steps = [];
      m.set("status", [NS]); steps.push(draw(m));
      m.set("status", [NS, "Paused"]); steps.push(draw(m));
      m.set("status", ["Active", "Paused"]); steps.push(draw(m));      // every real value, not the blank ones
      const narrowed = m.names();
      m.set("status", ["Active", "Paused", NS]); steps.push(draw(m)); // every box ticked is no filter
      // Where every choice is known (a fixed list), every box ticked is no filter.
      const fixed = B.model([{ key: "status", label: "Status", kind: "several", options: ["Active", "Paused"], field: "status" }], null);
      draw(fixed); fixed.set("status", ["Active", "Paused"]);
      const realOnly = fixed.names();
      fixed.set("status", ["Active", "Paused", NS]);
      const everything = fixed.names();
      fixed.showEverything();
      m.set("status", []); m.set("areas", [NS]); steps.push(draw(m));
      m.set("areas", []);
      // A one-value filter (round buttons) takes it too, where a row is blank.
      const one = B.model([{ key: "type", label: "Type", kind: "one", options: ["Mentor"], field: "type" }], null);
      const people = [{ name: "Ada", type: "Mentor" }, { name: "Ben", type: "" }];
      draw(one, people); one.set("type", NS);
      steps.push(draw(one, people));
      console.log(JSON.stringify({ steps, narrowed, realOnly, everything, oneOn: one.names() }));
    """)
    assert out["steps"] == [["Ben", "Cy"], ["Ben", "Cy", "Di"], ["Ada", "Di"], ["Ada", "Ben", "Cy", "Di"], ["Ben", "Di"], ["Ben"]]
    assert out["narrowed"] == ["Status"], 'with "Not set" offered, every real value ticked still hides the blank records'
    assert out["realOnly"] == ["Status"] and out["everything"] == [] and out["oneOn"] == ["Type"]


def test_not_set_counts_toward_the_rule_of_thirty_and_fifteen():
    """FC2 with FC4: "Not set" is a choice the panel shows, so it is counted."""
    out = _pure("""
      function f(key, n) { var o = []; for (var i = 1; i <= n; i++) o.push("v" + i);
        return { key: key, label: key, kind: "several", options: o, field: key }; }
      function run(list, row) { var m = B.model(list, null); m.passes(row); m.swept(1); return B.formOf(list, m.values()); }
      console.log(JSON.stringify({
        fifteen: run([f("a", 15)], { a: "v1" }), fifteenAndBlank: run([f("a", 15)], { a: "" }),
        thirty: run([f("a", 14), f("b", 15)], { a: "", b: "v1" }), thirtyOne: run([f("a", 15), f("b", 14)], { a: "v1", b: "" }) && run([f("a", 14), f("b", 15), f("c", 1)], { a: "", b: "v1", c: "v1" }),
        choices: (function () { var x = f("a", 3), m = B.model([x], null); m.passes({ a: null }); m.swept(1); return B.choicesOf(x, []).length; })(),
      }));
    """)
    assert out["fifteen"] == "open" and out["fifteenAndBlank"] == "closed", "fifteen choices and Not set are sixteen"
    assert out["thirty"] == "open" and out["thirtyOne"] == "closed"
    assert out["choices"] == 4


def test_not_set_is_remembered_and_restored_and_an_older_memory_is_unchanged():
    """The member's "Not set" choice is kept as the one reserved value and
    comes back, also while no record is blank (so it can be turned off) and
    also on a filter whose choices are a fixed list. A memory from before the
    change gives the same view as before."""
    out = _pure(BLANKS + """
      const m = B.model(filters, new Date(2026, 11, 14));
      draw(m); m.set("status", [NS, "Paused"]); m.set("type", NS);
      const kept = JSON.parse(JSON.stringify(m.toMemory()));
      const fresh = B.model(filters.map(f => Object.assign({}, f)), new Date(2026, 11, 14));
      const took = fresh.fromMemory(kept);
      const restored = fresh.values();
      const held = { status: labels(fresh.filter("status"), restored.status), type: labels(fresh.filter("type"), restored.type),
                     on: fresh.names(), params: (fresh.filter("status").param = "status", fresh.params()) };
      const old = B.model(filters.map(f => Object.assign({}, f)), new Date(2026, 11, 14));
      old.fromMemory({ bar: 1, values: { status: ["Paused"], type: "Member", when: "30", zip: "441" } });
      const before = B.model(filters.map(f => Object.assign({}, f)), new Date(2026, 11, 14));
      before.fromMemory({ bar: 1, values: { status: ["Paused"], type: "Member", when: "30", zip: "441" } });
      const address = B.model(filters.map(f => Object.assign({}, f)), null);
      address.fromAddress({ status: NS + ",Active", when: NS, zip: "x" });
      console.log(JSON.stringify({ kept, took, restored, held, old: old.values(), before: before.values(), address: address.values() }));
    """)
    assert out["kept"]["values"]["status"] == [NOT_SET, "Paused"] and out["kept"]["values"]["type"] == NOT_SET
    assert out["took"] is True and out["restored"]["status"] == [NOT_SET, "Paused"] and out["restored"]["type"] == NOT_SET
    assert out["held"]["status"] == ["Active", "Paused", "Not set"], "held, so shown, and still last, with no row drawn yet"
    assert out["held"]["type"] == ["Mentor", "Member", "Not set"], "a fixed list keeps it too"
    assert out["held"]["on"] == ["Status", "Type"]
    assert out["held"]["params"] == {"status": [NOT_SET, "Paused"]}, "a server-filtered grid is sent the reserved value"
    assert out["old"] == out["before"] == {"status": ["Paused"], "type": "Member", "areas": [], "when": "30", "zip": "441"}
    assert out["address"]["status"] == [NOT_SET, "Active"] and out["address"]["when"] == "", "never on a date step"


def test_not_set_never_collides_with_a_real_value_named_not_set():
    """A real choice named "Not set" has the value "Not set"; the reserved
    value is another text. Both can be offered, told apart in words, and each
    finds its own records."""
    out = _pure("""
      const NS = B.NOT_SET;
      const f = { key: "status", label: "Status", kind: "several", options: ["Active", "Not set"], field: "status" };
      const m = B.model([f], null);
      const rows = [{ n: 1, status: "Active" }, { n: 2, status: "Not set" }, { n: 3, status: "" }];
      const draw = () => { const s = rows.filter(r => m.passes(r)).map(r => r.n); m.swept(rows.length); return s; };
      draw();
      const choices = B.choicesOf(f, []);
      m.set("status", ["Not set"]); const real = draw();
      m.set("status", [NS]); const blank = draw();
      m.set("status", ["Not set", NS]); const both = draw();
      const kept = m.toMemory().values.status;
      console.log(JSON.stringify({ choices, real, blank, both, kept, differ: NS !== "Not set" }));
    """)
    assert out["differ"] is True
    assert out["choices"] == [{"value": "Active", "label": "Active"}, {"value": "Not set", "label": "Not set"},
                              {"value": NOT_SET, "label": "Not set (blank)"}]
    assert out["real"] == [2] and out["blank"] == [3] and out["both"] == [2, 3]
    assert out["kept"] == ["Not set", NOT_SET]


def test_a_filter_with_its_own_test_or_the_servers_answer_offers_not_set_by_declaration():
    out = _pure("""
      const NS = B.NOT_SET;
      let some = false;
      const filters = [
        { key: "type", label: "Type", kind: "one", options: ["Mentor"], notSet: () => some,
          test: (row, v) => v === NS ? !row.types.length : row.types.indexOf(v) >= 0 },
        { key: "source", label: "Lead Source", kind: "one", options: ["Import"], param: "source" },
        { key: "yesno", label: "Accepting", kind: "one", options: ["yes", "no"], field: "accepting", notSet: false },
        { key: "fit", label: "Fit at least", kind: "steps", options: ["50"], param: "minFit" },
      ];
      const m = B.model(filters, null);
      const rows = [{ types: ["Mentor"], accepting: null }, { types: [], accepting: "yes" }];
      const v = (k) => B.choicesOf(m.filter(k), m.get(k)).map(o => o.value);
      rows.forEach(r => m.passes(r)); m.swept(2);
      const first = { type: v("type"), source: v("source"), yesno: v("yesno") };
      some = true;
      const told = [m.setBlank("source", true), m.setBlank("source", true), m.setBlank("nothing", true)];
      m.set("type", NS); m.set("source", NS); m.set("yesno", NS); m.set("fit", NS);
      const shown = rows.filter(r => m.passes(r)).length;
      console.log(JSON.stringify({ first, told, after: { type: v("type"), source: v("source") }, shown, params: m.params(), values: m.values() }));
    """)
    assert out["first"] == {"type": ["Mentor"], "source": ["Import"], "yesno": ["yes", "no"]}
    assert out["told"] == [True, False, False]
    assert out["after"] == {"type": ["Mentor", NOT_SET], "source": ["Import", NOT_SET]}
    assert out["shown"] == 1, "the page's own test receives the reserved value"
    assert out["params"] == {"source": NOT_SET}
    assert out["values"]["yesno"] == "" and out["values"]["fit"] == "", "a filter that refuses it, and a list of steps, never hold it"


def test_not_set_needs_no_setting_on_the_page():
    """With no switch (#137, task 3): on a page with no body class the page's
    question to the server is asked with the reserved value, a remembered
    "Not set" is kept and sent, and the choice is drawn last."""
    steps = """
      var asked = [];
      var grid = CBMGrid.enhance(table, { key: "test.grid", toolbar: { host: barHost, noun: "item|items", server: true, filters: [
        { key: "status", label: "Status", kind: "several", options: ["Draft", "Published"], param: "status" }] } });
      await grid.bar.ready;
      var some = await grid.bar.askNotSet("status", function (value) { asked.push(value); return Promise.resolve(3); });
      grid.bar.drawn({ shown: 5, total: 5 });
      press("Filter")[0].click();
      await wait(20);
      out = { asked: asked, some: some, view: grid.bar.view().filters, params: grid.bar.params(), body: document.body.className,
              texts: group("status").querySelectorAll("label").map(function (l) { return l.textContent; }) };
    """
    remembered = {"/api/portal/preferences/grid.test.grid": {"value": {"filters": {"bar": 1, "values": {"status": [NOT_SET, "Draft"]}}}}}
    on = _forms(steps, answers=remembered)
    assert on["body"] == ""
    assert on["asked"] == [NOT_SET] and on["some"] is True, "the page's own list read is asked with the reserved value"
    assert on["view"] == {"status": [NOT_SET, "Draft"]} and on["params"] == {"status": [NOT_SET, "Draft"]}
    assert on["texts"] == ["Draft", "Published", "Not set"]


def test_the_panel_shows_not_set_in_both_forms_while_a_row_is_blank():
    """On the page: the choice is drawn last in the open form and in the
    closed form's list, the grid follows it at once, the box says it in
    words, it leaves the panel when no row is blank, and the member's
    remembered choice is back on the next visit."""
    steps = """
      var people = [{ name: "Ada", status: "Draft", x: "Choice 1" }, { name: "Ben", status: "", x: "Choice 2" },
                    { name: "Cy", status: null, x: "Choice 3" }];
      var filters = [{ key: "status", label: "Status", kind: "several", options: ["Draft", "Published"], field: "status" }]
        .concat(typeof MORE === "undefined" ? [] : MORE);
      var grid = CBMGrid.enhance(table, { key: "test.grid", toolbar: { host: barHost, noun: "person|people", filters: filters,
        onChange: function () { draw(); } } });
      function draw() { var s = people.filter(function (r) { return grid.bar.test(r); });
        grid.bar.drawn({ shown: s.length, total: people.length }); return s.map(function (r) { return r.name; }); }
      await grid.bar.ready;
      var first = draw();
      press("Filter")[0].click();
      await wait(20);
      var form = formNow(grid), offered = texts("status"), was = on("status");
      if (form === "closed") boxOf("status").click();
      tick("status", NOT_SET, true);
      var shown = draw(), line = label(), said = form === "closed" ? words("status") : null;
      await wait(900);
      var saved = PUTS.length ? PUTS[PUTS.length - 1].body.value.filters.values.status : null;
      tick("status", NOT_SET, false);
      people[1].status = "Published"; people[2].status = "Draft";
      draw();
      out = { first: first, form: form, offered: offered, was: was, shown: shown, line: line, said: said, saved: saved,
              gone: texts("status") };
    """
    opened = _forms("var NOT_SET = " + json.dumps(NOT_SET) + ";" + steps)
    assert opened["form"] == "open" and opened["offered"] == ["Draft", "Published", "Not set"]
    assert opened["shown"] == ["Ben", "Cy"] and opened["line"] == "Filtered by: Status · 2 of 3 people"
    assert opened["saved"] == [NOT_SET] and opened["gone"] == ["Draft", "Published"], "no row is blank: the choice is gone"
    more = "var NOT_SET = " + json.dumps(NOT_SET) + '; var MORE = [{ key: "x", label: "X", kind: "several", options: list(16), field: "x" }];'
    closed = _forms(steps, more=more)
    assert closed["form"] == "closed" and closed["offered"] == ["Draft", "Published", "Not set"]
    assert closed["shown"] == ["Ben", "Cy"] and closed["said"] == "Not set" and closed["gone"] == ["Draft", "Published"]
    remembered = {"/api/portal/preferences/grid.test.grid": {"value": {"filters": {"bar": 1, "values": {"status": [NOT_SET]}}}}}
    back = _forms("var NOT_SET = " + json.dumps(NOT_SET) + ";" + steps, answers=remembered)
    assert back["first"] == ["Ben", "Cy"] and back["was"] == [NOT_SET], "the remembered choice is restored and ticked"


# --- "Not set" as a filter's only choice (#137, FC4 with FC5; fault of 12-15-26) ---------
#
# Funder Management on the Association's system, v0.484.0: six
# funders, every Funder status blank, and no Filter button. The shared toolbar
# was right: a filter it watches by `field` is offered with "Not set" alone.
# The record list declared Status with a test of its own, which the toolbar
# does not watch, and declared nothing about blanks, so "Not set" was never
# offered there at all and the filter was left out as having nothing to choose.

#: A list whose filters follow its rows: Status takes several values, Kind one.
ONLY_BLANK = """
  var rows = [1, 2, 3, 4, 5, 6].map(function (n) { return { name: "F" + n, status: "", kind: "" }; });
  function held(key) { return rows.map(function (r) { return r[key]; }).filter(function (v, n, a) { return v && a.indexOf(v) === n; }); }
  var filters = [
    { key: "status", label: "Status", kind: "several", field: "status", options: function () { return held("status"); } },
    { key: "kind", label: "Kind", kind: "one", field: "kind", options: function () { return held("kind"); } },
  ];
  var grid = CBMGrid.enhance(table, { key: "test.grid", toolbar: { host: barHost, noun: "funder|funders", filters: filters,
    onChange: function () { draw(); } } });
  function draw() { var s = rows.filter(function (r) { return grid.bar.test(r); });
    grid.bar.drawn({ shown: s.length, total: rows.length }); return s.map(function (r) { return r.name; }); }
  function bar() { return [press("Filter")[0].hidden, press("Clear")[0].hidden]; }
  function offered() { return byClass("cbm-bar__group").map(function (g) { return g.getAttribute("data-filter"); }); }
  // The panel reads the rows' choices when it opens.
  function reopen() { grid.bar.close(); grid.bar.open(); }
"""


def test_a_filter_whose_only_choice_is_not_set_is_offered():
    """FC4 where FC5 used to win: every row is blank, so the rows give no
    choice, and "Not set" is the one choice. The filter is offered with it
    (tick boxes: "Not set"; round buttons: "Any" and "Not set"), Filter and
    Clear are present, and choosing it shows the blank rows."""
    out = _forms("var NOT_SET = " + json.dumps(NOT_SET) + ";" + ONLY_BLANK + """
      await grid.bar.ready;
      var first = draw(), seen = bar();
      press("Filter")[0].click();
      await wait(20);
      var open = !grid.bar.panel.hidden, form = formNow(grid), status = texts("status"), kind = texts("kind");
      tick("status", NOT_SET, true);
      var all = draw(), marked = press("Filter")[0].classList.contains("is-on");
      rows[2].status = "Active";                    // one funder gains a status
      var five = draw(), line = label();
      reopen();
      var some = texts("status");
      tick("status", NOT_SET, false);
      pick("kind", NOT_SET);
      var byKind = draw(), kindOn = grid.bar.view().filters.kind;
      press("Clear")[0].click();
      out = { first: first.length, seen: seen, open: open, form: form, status: status, kind: kind, all: all.length, marked: marked,
              five: five, line: line, some: some, byKind: byKind.length, kindOn: kindOn, cleared: grid.bar.view().filters };
    """)
    assert out["first"] == 6 and out["seen"] == [False, False], "Filter and Clear are present"
    assert out["open"] is True and out["form"] == "open"
    assert out["status"] == ["Not set"] and out["kind"] == ["Any", "Not set"]
    assert out["all"] == 6 and out["marked"] is True, "every row is blank, so Not set shows them all, and Filter is marked"
    assert out["five"] == ["F1", "F2", "F4", "F5", "F6"] and out["line"] == "Filtered by: Status · 5 of 6 funders"
    assert out["some"] == ["Active", "Not set"], "a real choice comes first, Not set stays last"
    assert out["byKind"] == 6 and out["kindOn"] == NOT_SET
    assert out["cleared"] == {"status": [], "kind": ""}


def test_a_filter_with_nothing_to_choose_is_still_left_out_beside_not_set():
    """FC5 holds beside FC4. A filter is left out while it has no real choice
    and no blank row: an empty list, or rows that all hold a value its list
    does not give."""
    steps = "var NOT_SET = " + json.dumps(NOT_SET) + ";" + ONLY_BLANK + """
      await grid.bar.ready;
      draw();
      var blank = bar();
      press("Filter")[0].click(); grid.bar.open();
      await wait(20);
      var opened = !grid.bar.panel.hidden;
      var buttons = barHost.querySelectorAll("button").filter(function (b) { return !b.hidden; }).map(function (b) { return b.textContent; });
      var kept = rows; rows = [];
      draw();                                         // an empty list: no choice, no blank row
      var empty = [bar(), grid.bar.panel.hidden];
      rows = kept; draw();
      var back = bar();
      held = function () { return []; };              // the list gives no choice, and no row is blank
      rows.forEach(function (r) { r.status = "Active"; r.kind = "Gold"; });
      draw();
      var full = bar();
      out = { blank: blank, opened: opened, buttons: buttons, empty: empty, back: back, full: full, label: label() };
    """
    on_ = _forms(steps)
    assert on_["blank"] == [False, False] and on_["opened"] is True
    assert on_["empty"] == [[True, True], True], "an empty list has no blank record: no Filter, and the panel closes"
    assert on_["back"] == [False, False]
    assert on_["full"] == [True, True], "no real choice and no blank row: left out"
    assert on_["label"] == "6 funders"


def test_not_set_alone_is_counted_and_a_remembered_one_is_restored():
    """FC2 counts a filter's "Not set" also when it is the filter's only
    choice. A remembered "Not set" on such a filter is ticked on the next
    visit, and stays offered once no row is blank, so it can be turned off."""
    pure = _pure("""
      function f(key, n) { var o = []; for (var i = 1; i <= n; i++) o.push("v" + i);
        return { key: key, label: key, kind: "several", options: o, field: key }; }
      function run(list, row) { var m = B.model(list, null); m.passes(row); m.swept(1);
        return [B.formOf(list, m.values()), list.map(function (x) { return B.choicesOf(x, []).length; })]; }
      console.log(JSON.stringify({
        alone: run([f("a", 0)], { a: "" }),
        thirty: run([f("a", 15), f("b", 14), f("c", 0)], { a: "v1", b: "v1", c: "" }),
        thirtyOne: run([f("a", 15), f("b", 15), f("c", 0)], { a: "v1", b: "v1", c: null }),
        refused: (function () { var x = f("a", 0); x.notSet = false; var m = B.model([x], null); m.passes({ a: "" }); m.swept(1); return B.choicesOf(x, []).length; })(),
      }));
    """)
    assert pure["alone"] == ["open", [1]]
    assert pure["thirty"] == ["open", [15, 14, 1]] and pure["thirtyOne"] == ["closed", [15, 15, 1]]
    assert pure["refused"] == 0, "a filter that refuses Not set has nothing to choose"
    remembered = {"/api/portal/preferences/grid.test.grid": {"value": {"filters": {"bar": 1, "values": {"status": [NOT_SET]}}}}}
    steps = "var NOT_SET = " + json.dumps(NOT_SET) + ";" + ONLY_BLANK + """
      rows[0].status = "Active";
      await grid.bar.ready;
      var first = draw();
      press("Filter")[0].click();
      await wait(20);
      var ticked = on("status"), line = label();
      rows.forEach(function (r) { r.status = "Active"; });   // no row is blank any more
      var none = draw();
      reopen();
      var kept = [bar(), offered(), texts("status"), on("status")];
      tick("status", NOT_SET, false);
      var after = draw().length;
      reopen();
      out = { first: first, ticked: ticked, line: line, none: none, kept: kept, after: after, texts: texts("status") };
    """
    back = _forms(steps, answers=remembered)
    assert back["first"] == ["F2", "F3", "F4", "F5", "F6"] and back["ticked"] == [NOT_SET]
    assert back["line"] == "Filtered by: Status · 5 of 6 funders"
    assert back["none"] == [] and back["kept"] == [[False, False], ["status", "kind"], ["Active", "Not set"], [NOT_SET]]
    assert back["after"] == 6 and back["texts"] == ["Active"], "turned off, and gone with the last blank row"


def test_a_server_filtered_grid_offers_a_filter_whose_only_choice_is_not_set():
    """The Workspace Directories' case: the server gives a filter no choice
    (no record holds a value) and answers that some records are blank
    (askNotSet). The filter is offered with "Not set" alone and the server
    is sent the reserved value; when the server finds no blank record, the
    filter is left out again (FC5)."""
    steps = "var NOT_SET = " + json.dumps(NOT_SET) + """;
      var blanks = 3, asked = 0;
      var grid = CBMGrid.enhance(table, { key: "test.server", toolbar: { host: barHost, noun: "mentor|mentors", server: true, filters: [
        { key: "type", label: "Mentor type", kind: "one", param: "type", load: function () { return Promise.resolve([]); } },
        { key: "areas", label: "Areas", kind: "several", param: "areas", options: [] }] } });
      function bar() { return [press("Filter")[0].hidden, press("Clear")[0].hidden]; }
      function ask() { return grid.bar.askNotSet("type", function () { asked++; return Promise.resolve(blanks); }); }
      await grid.bar.ready; await wait(20);
      grid.bar.drawn({ shown: 5, total: 5 });
      var before = bar();
      var some = await ask();
      var after = bar();
      press("Filter")[0].click();
      await wait(20);
      var groups = byClass("cbm-bar__group").map(function (g) { return g.getAttribute("data-filter"); });
      var open = !grid.bar.panel.hidden, choices = open ? texts("type") : null;
      if (open) pick("type", NOT_SET);
      var params = grid.bar.params();
      if (open) pick("type", "");
      blanks = 0; await ask();
      out = { before: before, some: some, after: after, groups: groups, choices: choices, params: params, asked: asked,
              gone: [bar(), grid.bar.panel.hidden] };
    """
    on_ = _forms(steps)
    assert on_["before"] == [True, True], "no choice from the server and no answer about blanks yet"
    assert on_["some"] is True and on_["after"] == [False, False]
    assert on_["groups"] == ["type"], "the filter with no choice and no blank record is still left out"
    assert on_["choices"] == ["Any", "Not set"] and on_["params"] == {"type": NOT_SET}
    assert on_["gone"] == [[True, True], True], "no blank record any more: left out, and the panel closes"
    assert on_["asked"] == 2


#: The record list's declaration, as Client, Partner and Funder Management run it.
SESSIONS_JS = ROOT / "sessions" / "frontend" / "app.js"


def _record_list(steps: str, answers: dict | None = None):
    """Run ``steps`` against the record list's own filter declarations, cut
    from ``sessions/frontend/app.js`` and mounted on the shared toolbar."""
    js = SESSIONS_JS.read_text()
    block = js[js.index("  // The statuses the rows hold"):js.index("  // On a record. None of these has a filter")]
    assert 'declareGrid("recordsTable"' in block
    before = FORMS_JS + """
      var GRIDS = {}, records = [], config = null, anyUnread = false, recordUnread = {}, mineState = "";
      function declareGrid(id, spec) { GRIDS[id] = spec; }
      function gridNoun() { return "funder|funders"; }
      function renderTable() { draw(); }
    """ + block + """
      var grid = null;
      function mountList() {
        var spec = GRIDS.recordsTable.bar;
        grid = CBMGrid.enhance(table, { key: "sponsorsessions.records", toolbar: { host: barHost, noun: spec.noun,
          filters: spec.filters, onChange: function () { draw(); } } });
        return grid.bar.ready;
      }
      function draw() { var s = records.filter(function (r) { return grid.bar.test(r); });
        grid.bar.drawn({ shown: s.length, total: records.length }); return s.map(function (r) { return r.name; }); }
      function bar() { return [press("Filter")[0].hidden, press("Clear")[0].hidden]; }
      function offered() { return byClass("cbm-bar__group").map(function (g) { return g.getAttribute("data-filter"); }); }
      function reopen() { grid.bar.close(); grid.bar.open(); }
      function funders(statuses) { return statuses.map(function (s, n) { return { id: "f" + n, name: "F" + (n + 1), funderStatus: s }; }); }
    """
    return _page("var NOT_SET = " + json.dumps(NOT_SET) + ";" + steps, answers=answers, before=before)


def test_the_record_list_offers_status_with_not_set_while_every_status_is_blank():
    """The fault itself, on the page's own declaration: six funders, every
    Funder status blank. Status is offered with "Not set", which shows them;
    Mail is offered only while a record has unread mail and never gains "Not
    set"; before the page knows its status field, nothing fails."""
    out = _record_list("""
      await mountList();
      records = funders(["", "", null, "", undefined, ""]);
      var early = draw().length;                       // the configuration has not arrived
      config = { statusKey: "funderStatus" };
      var first = draw(), seen = bar();
      press("Filter")[0].click();
      await wait(20);
      var groups = offered(), status = texts("status");
      tick("status", NOT_SET, true);
      var blank = draw();
      records[1].funderStatus = "Active"; records[4].funderStatus = "Lapsed";
      var four = draw(), line = label();
      reopen();
      var some = texts("status");
      tick("status", NOT_SET, false); tick("status", "Active", true);
      var active = draw();
      tick("status", "Active", false);
      anyUnread = true; recordUnread = { f0: { unread: 2 } }; grid.bar.refresh();
      draw();
      var withMail = offered(), mail = texts("mail");
      pick("mail", "unread");
      var unread = draw();
      records.forEach(function (r) { r.funderStatus = "Active"; });
      pick("mail", ""); draw();
      reopen();
      out = { early: early, first: first.length, seen: seen, groups: groups, status: status, blank: blank.length, four: four,
              line: line, some: some, active: active, withMail: withMail, mail: mail, unread: unread,
              full: [texts("status"), texts("mail")] };
    """)
    assert out["early"] == 6 and out["first"] == 6
    assert out["seen"] == [False, False], "Filter and Clear are present"
    assert out["groups"] == ["status"] and out["status"] == ["Not set"]
    assert out["blank"] == 6
    assert out["four"] == ["F1", "F3", "F4", "F6"] and out["line"] == "Filtered by: Status · 4 of 6 funders"
    assert out["some"] == ["Active", "Lapsed", "Not set"] and out["active"] == ["F2"]
    assert out["withMail"] == ["status", "mail"] and out["mail"] == ["Any", "Unread only"], "Mail never gains Not set"
    assert out["unread"] == ["F1"]
    assert out["full"] == [["Active"], ["Any", "Unread only"]], "no blank status: Not set is gone, and Mail still has none"


def test_the_record_list_declares_status_by_field_and_filters_as_it_did():
    """Status is watched by the toolbar (declared by `field`); with statuses
    in the rows it offers them, "Not set" last while a row is blank, and a
    ticked status shows the rows it always showed."""
    out = _record_list("""
      await mountList();
      config = { statusKey: "funderStatus" };
      records = funders(["", "Active", "", "", "Lapsed", ""]);
      draw();
      press("Filter")[0].click();
      await wait(20);
      var choices = texts("status");
      tick("status", "Lapsed", true);
      out = { choices: choices, lapsed: draw(), form: formNow(grid) };
    """)
    assert out["choices"] == ["Active", "Lapsed", "Not set"]
    assert out["lapsed"] == ["F5"] and out["form"] == "open"
    part = SESSIONS_JS.read_text()
    part = part[part.index('declareGrid("recordsTable"'):part.index('declareGrid("sessionsTable"')]
    assert "field: function (r) { return r[config && config.statusKey]; }" in part
    assert part.count("test: function") == 2, "Manager (#154) and Mail have tests of their own; Status is watched by the toolbar"


def test_every_domain_tells_the_page_which_column_is_its_status():
    """The live cause, 12-15-26 (v0.484.1 on the Association's system): Funder
    Management's session said ``statusKey: null`` although its list has a
    Funder status column, so the page never offered the Status filter and
    "Not set" could not appear. The six live funders came as
    ``status: null``. Each domain whose list has a status column names it,
    and the page's own declaration, given that key and rows of that shape,
    offers Status with "Not set"."""
    from sessions import config as domains

    for cfg in (domains.MENTOR, domains.PARTNER, domains.SPONSOR):
        assert "status" in [c.key for c in cfg.list_columns], cfg.slug
        assert cfg.list_status_key == "status", cfg.slug + " names its status column"
    out = _record_list("""
      await mountList();
      config = { statusKey: STATUS_KEY };
      records = [1, 2, 3, 4, 5, 6].map(function (n) { return { id: "f" + n, name: "F" + n, status: null }; });
      var shown = draw().length, seen = bar();
      press("Filter")[0].click();
      await wait(20);
      out = { shown: shown, seen: seen, open: !grid.bar.panel.hidden, status: grid.bar.panel.hidden ? null : texts("status") };
    """.replace("STATUS_KEY", json.dumps(domains.SPONSOR.list_status_key)))
    assert out == {"shown": 6, "seen": [False, False], "open": True, "status": ["Not set"]}


# --- filters that take several values (#139, rulings FM1 to FM4; FILTER_SEVERAL) ---------
#
# Task 1 of prds/139-filter-multi-select-plan.md: the setting, the mark
# `was: "one"`, and the two helpers. No page declares the mark yet, so with the
# setting on or off every grid is as it was at v0.485.0.

#: The body class the FILTER_SEVERAL setting puts on a staff page.
SEVERAL = "cbm-filter-several"

#: The setting on, for the pure part under node: the stand-in body has the class.
SEVERAL_ON = 'globalThis.document = { body: { classList: { contains: (c) => c === "cbm-filter-several" } } };\n'

#: Filters as tasks 2 to 6 will declare them: marked ones the browser applies
#: by `field` and by the page's own test, a marked one the server applies, and
#: beside them filters with no mark, which the setting must never touch.
MARKED_JS = r"""
var SEEN = [];
function marked() { return [
  { key: "kind", label: "Kind", kind: "several", was: "one", options: ["Draft", "Published", "Expired", "Withdrawn"], field: "status", param: "kind" },
  { key: "show", label: "Show", kind: "several", was: "one", start: "mentors", param: "show",
    options: [{ value: "mentors", label: "Mentor Team" }, { value: "staff", label: "Staff" }, { value: "recent", label: "This December" }],
    test: function (row, value) {
      SEEN.push(JSON.parse(JSON.stringify(value)));
      return CBMGridBar.listOf(value).some(function (v) {
        return v === "recent" ? row.day >= "2026-12-01" : row.team === (v === "mentors" ? "Mentor Team" : "Staff");
      });
    } },
  { key: "batch", label: "Batch", kind: "several", was: "one", param: "batch", options: function () { return ["Spring, 2026", "Summer"]; } },
  { key: "status", label: "Status", kind: "several", options: ["Draft", "Published", "Expired", "Withdrawn"], field: "status", param: "status" },
  { key: "team", label: "Audience", kind: "one", why: "yes-no", options: ["Mentor Team", "Staff"], field: "team", param: "team" },
]; }
function mountMarked(key) {
  var grid = CBMGrid.enhance(table, { key: key || "test.grid", toolbar: { host: barHost, noun: "item|items", filters: marked(),
    onChange: function () { grid.draw(); } } });
  grid.draw = function () {
    var shown = ROWS.filter(function (r) { return grid.bar.test(r); });
    grid.bar.drawn({ shown: shown.length, total: ROWS.length });
    return shown.map(function (r) { return r.name; });
  };
  return grid;
}
"""


def _several(steps: str, on: bool, answers: dict | None = None, before: str = ""):
    """A toolbar with marked filters, the setting on or off."""
    return _page(steps, body_class=SEVERAL if on else "", answers=answers, before=FORMS_JS + MARKED_JS + before)


def test_the_setting_puts_one_class_on_a_staff_page_and_nothing_else():
    """FILTER_SEVERAL reaches the page as FILTER_FORMS did: a body class the
    shared toolbar reads. Off by default; off, the page is untouched; no file
    is added; read per request, so a cached page is drawn again when it changes."""
    from core import branding, settings_areas, settings_registry
    from core.config import Settings

    staff = '<html><head><script src="/shared/textsize.js"></script></head><body><p>x</p></body></html>'
    public = "<html><head></head><body><p>x</p></body></html>"
    assert Settings(_env_file=None).filter_several is False, "off by default"
    off = branding.render_page(staff, Settings(_env_file=None))
    on = branding.render_page(staff, Settings(_env_file=None, filter_several=True))
    assert SEVERAL not in off
    assert f'<body class="{SEVERAL}">' in on
    assert on.replace(f' class="{SEVERAL}"', "") == off, "the class is the only difference: no script, no stylesheet"
    assert SEVERAL not in branding.render_page(public, Settings(_env_file=None, filter_several=True)), "never a public page"
    assert branding.brand_key(Settings(_env_file=None)) != branding.brand_key(Settings(_env_file=None, filter_several=True)), (
        "a cached page is drawn again when the setting changes")
    assert branding.FILTER_SEVERAL_CLASS == SEVERAL
    spec = [s for s in settings_registry.SETTINGS if s.key == "filter_several"]
    assert len(spec) == 1 and spec[0].kind == "bool" and spec[0].group == settings_registry.GROUP_FEATURES
    assert spec[0].restart is False, "read per request"
    assert "filter_several" in Path(settings_areas.__file__).read_text()
    fixture = json.loads((ROOT / "tests/fixtures/setup_payload_before_integrations.json").read_text())
    rows = [r for g in _walk(fixture) for r in [g] if isinstance(g, dict) and g.get("key") == "filter_several"]
    assert len(rows) == 1 and rows[0]["help"] == spec[0].help and rows[0]["label"] == spec[0].label
    js = BAR_JS.read_text()
    assert f'SEVERAL_CLASS = "{SEVERAL}"' in js and "classList.contains(SEVERAL_CLASS)" in js
    assert _pure("console.log(JSON.stringify(B.SEVERAL_CLASS));") == SEVERAL


def _walk(node):
    """Every dict and list inside a JSON value."""
    yield node
    for child in (node.values() if isinstance(node, dict) else node if isinstance(node, list) else ()):
        yield from _walk(child)


def test_a_marked_filter_is_round_buttons_with_the_setting_off_and_tick_boxes_with_it_on():
    """The plan's first check. Off, a filter marked `was: "one"` is in every
    way a one-value filter: round buttons with "Any" first, one text. On, it
    is tick boxes with no "Any", and a list. A filter with no mark is the same
    in both states. The closed form follows the same rule."""
    steps = """
      var grid = mountMarked();
      await grid.bar.ready; grid.draw();
      press("Filter")[0].click();
      await wait(20);
      out = { form: formNow(grid),
              types: { kind: types("kind"), show: types("show"), batch: types("batch"), status: types("status"), team: types("team") },
              texts: { kind: texts("kind"), show: texts("show"), batch: texts("batch") },
              on: { kind: on("kind"), show: on("show") }, view: grid.bar.view().filters, label: label() };
    """
    off, on = _several(steps, on=False), _several(steps, on=True)
    assert off["form"] == on["form"] == "open"
    assert off["types"] == {"kind": ["radio"], "show": ["radio"], "batch": ["radio"], "status": ["checkbox"], "team": ["radio"]}
    assert on["types"] == {"kind": ["checkbox"], "show": ["checkbox"], "batch": ["checkbox"], "status": ["checkbox"], "team": ["radio"]}
    assert off["texts"]["kind"] == ["Any", "Draft", "Published", "Expired", "Withdrawn"]
    assert on["texts"]["kind"] == ["Draft", "Published", "Expired", "Withdrawn"], 'tick boxes have no "Any"'
    assert off["texts"]["batch"] == ["Any", "Spring, 2026", "Summer"] and on["texts"]["batch"] == ["Spring, 2026", "Summer"]
    assert off["view"] == {"kind": "", "show": "mentors", "batch": "", "status": [], "team": ""}
    assert on["view"] == {"kind": [], "show": ["mentors"], "batch": [], "status": [], "team": ""}
    assert off["on"] == {"kind": [""], "show": ["mentors"]}, 'off: "Any" is on, and the starting round button'
    assert on["on"] == {"kind": [], "show": ["mentors"]}, "on: nothing ticked, and the starting value as one ticked box"
    assert off["label"] == on["label"] == "Filtered by: Show · 2 of 5 items", "the grid opens narrowed the same in both states"
    closed = """
      var filters = marked().concat([{ key: "person", label: "Person", kind: "several", was: "one", options: list(16, "Person"), field: "y" }]);
      var grid = await openPanel(filters, "test.closed");
      boxOf("person").click();
      out = { form: formNow(grid), person: types("person"), kind: types("kind"), status: types("status"), words: words("show") };
    """
    assert _several(closed, on=False) == {"form": "closed", "person": ["search", "radio"], "kind": ["radio"],
                                         "status": ["checkbox"], "words": "Mentor Team"}
    assert _several(closed, on=True) == {"form": "closed", "person": ["search", "checkbox"], "kind": ["checkbox"],
                                        "status": ["checkbox"], "words": "Mentor Team"}


def test_a_remembered_single_text_is_one_ticked_box_and_a_remembered_list_is_its_first_value_when_off():
    """The plan's "Remembered filters": no conversion. A single text stored
    while the filter took one value arrives, with the setting on, as one
    ticked box. A list stored with the setting on arrives, with it off (the
    setting switched back), as its first value. Each shape loads unchanged in
    its own state, and loading never rewrites what was stored."""
    def remembered(values):
        return {"/api/portal/preferences/grid.test.grid": {"value": {"sort": [], "widths": {}, "filters": {"bar": 1, "values": values}}}}
    steps = """
      var grid = mountMarked();
      await grid.bar.ready;
      var shown = grid.draw();
      press("Filter")[0].click();
      await wait(900);
      out = { view: grid.bar.view().filters, on: { kind: on("kind"), show: on("show"), batch: on("batch"), status: on("status"), team: on("team") },
              types: types("kind"), shown: shown, params: grid.bar.params(), active: grid.bar.active(),
              puts: PUTS.map(function (p) { return p.body.value.filters.values; }) };
    """
    text = {"kind": "Published", "show": "staff", "batch": "Spring, 2026", "status": ["Draft"], "team": "Staff"}
    lists = {"kind": ["Published", "Draft"], "show": ["staff", "recent"], "batch": ["Spring, 2026", "Summer"], "status": ["Draft"], "team": "Staff"}

    text_off = _several(steps, on=False, answers=remembered(text))
    assert text_off["view"] == text, "a single text, the setting off: exactly as stored"
    assert text_off["on"] == {"kind": ["Published"], "show": ["staff"], "batch": ["Spring, 2026"], "status": ["Draft"], "team": ["Staff"]}
    assert text_off["types"] == ["radio"]

    text_on = _several(steps, on=True, answers=remembered(text))
    assert text_on["view"] == {"kind": ["Published"], "show": ["staff"], "batch": ["Spring, 2026"], "status": ["Draft"], "team": "Staff"}, (
        "a single text, the setting on: a list of that one text; a value holding a comma stays whole")
    assert text_on["on"] == text_off["on"] and text_on["types"] == ["checkbox"], "one ticked box for each"
    assert text_on["shown"] == text_off["shown"], "the same rows either way"
    assert text_on["active"] == text_off["active"] == ["kind", "show", "batch", "status", "team"]

    lists_on = _several(steps, on=True, answers=remembered(lists))
    assert lists_on["view"] == lists, "a list, the setting on: exactly as stored"
    assert lists_on["on"]["kind"] == ["Draft", "Published"] and lists_on["on"]["show"] == ["staff", "recent"]
    assert lists_on["params"] == {"kind": ["Published", "Draft"], "show": ["staff", "recent"], "batch": ["Spring, 2026", "Summer"],
                                  "status": ["Draft"], "team": "Staff"}

    lists_off = _several(steps, on=False, answers=remembered(lists))
    assert lists_off["view"] == {"kind": "Published", "show": "staff", "batch": "Spring, 2026", "status": ["Draft"], "team": "Staff"}, (
        "a list, the setting off: its first value")
    assert lists_off["on"]["kind"] == ["Published"] and lists_off["types"] == ["radio"]
    assert lists_off["params"]["kind"] == "Published" and lists_off["params"]["batch"] == "Spring, 2026"

    for run, stored in ((text_off, text), (text_on, text), (lists_on, lists), (lists_off, lists)):
        assert all(put == stored for put in run["puts"]), (
            "loading never rewrites a stored value: what the grid saves for itself carries the filters exactly as stored")
        assert run["view"]["status"] == ["Draft"] and run["view"]["team"] == "Staff", "a filter with no mark is untouched"


def test_a_marked_filter_saves_one_text_when_off_and_a_list_when_on():
    steps = """
      var grid = mountMarked();
      await grid.bar.ready; grid.draw();
      press("Filter")[0].click();
      if (MANY) { tick("kind", "Draft", true); tick("kind", "Expired", true); } else choose("kind", "Draft");
      await wait(900);
      out = PUTS[PUTS.length - 1].body.value.filters;
    """
    assert _several(steps, on=False, before="var MANY = false;") == {
        "bar": 1, "values": {"kind": "Draft", "show": "mentors", "batch": "", "status": [], "team": ""}}, "off: the shape of v0.485.0"
    assert _several(steps, on=True, before="var MANY = true;") == {
        "bar": 1, "values": {"kind": ["Draft", "Expired"], "show": ["mentors"], "batch": [], "status": [], "team": ""}}


def test_a_starting_value_written_as_one_text_starts_as_one_ticked_box():
    """The plan's check, with Clear and Show everything: a grid that opens
    narrowed still does, Clear returns there, Show everything removes it."""
    def run(on):
        return _pure((SEVERAL_ON if on else "") + """
          const f = () => [{ key: "show", label: "Show", kind: "several", was: "one", start: "shown",
                             options: ["review", "shown", "upcoming", "past"], field: "show" },
                           { key: "one", label: "One", kind: "several", was: "one", start: ["shown"], options: ["review", "shown"], field: "show" }];
          const m = B.model(f());
          const start = [m.get("show"), m.get("one"), m.atStart(), m.hasStart(), m.names()];
          m.set("show", MANY ? ["review", "past"] : "review");
          const changed = [m.get("show"), m.atStart()];
          m.clear();
          const cleared = [m.get("show"), m.atStart()];
          m.showEverything();
          const all = [m.get("show"), m.names(), m.passes({ show: "past" })];
          console.log(JSON.stringify({ start, changed, cleared, all }));
        """.replace("MANY", "true" if on else "false"))
    off, on = run(False), run(True)
    assert off["start"] == ["shown", "shown", True, True, ["Show", "One"]]
    assert on["start"] == [["shown"], ["shown"], True, True, ["Show", "One"]], "one text, or a list of one: one ticked box"
    assert off["changed"] == ["review", False] and on["changed"] == [["review", "past"], False]
    assert off["cleared"] == ["shown", True] and on["cleared"] == [["shown"], True]
    assert off["all"] == ["", [], True]
    assert on["all"] == [["review", "shown", "upcoming", "past"], [], True], "Show everything ticks every box, which is no filter"


def test_a_pages_own_test_receives_one_text_when_off_and_the_whole_list_when_on():
    """The plan's "A page's own test": off, the test is handed one text; on,
    the whole list of ticked values, once for each row. A test written with
    CBMGridBar.listOf passes a row that fits any ticked choice, a group and a
    value together included, and is right in both states. A filter the
    browser applies by `field` needs the mark alone."""
    steps = """
      var grid = mountMarked();
      await grid.bar.ready;
      grid.bar.set("show", "staff", true);
      SEEN.length = 0;
      var one = grid.draw(), seenOne = SEEN.slice(0, 1), calls = SEEN.length;
      var two = null, seenTwo = null;
      if (MANY) { grid.bar.set("show", ["mentors", "recent"], true); SEEN.length = 0; two = grid.draw(); seenTwo = SEEN.slice(0, 1); }
      grid.bar.set("show", MANY ? [] : "", true);
      grid.bar.set("kind", MANY ? ["Draft", "Withdrawn"] : "Draft", true);
      var byField = grid.draw();
      grid.bar.set("kind", MANY ? ["Published"] : "Published", true);
      out = { one: one, seenOne: seenOne, calls: calls, two: two, seenTwo: seenTwo, byField: byField, single: grid.draw(),
              get: grid.bar.get("kind"), params: grid.bar.params() };
    """
    off = _several(steps, on=False, before="var MANY = false;")
    on = _several(steps, on=True, before="var MANY = true;")
    assert off["seenOne"] == ["staff"], "off: one text"
    assert on["seenOne"] == [["staff"]], "on: a list, also for one ticked value"
    assert off["calls"] == on["calls"] == 5, "once for each row, never once for each value"
    assert off["one"] == on["one"] == ["Gamma", "Delta", "José"], "one ticked value shows what the one value showed"
    assert on["seenTwo"] == [["mentors", "recent"]]
    assert on["two"] == ["Alpha", "Beta", "Gamma"], "a row that fits any ticked choice: the Mentor Team, or this December"
    assert off["byField"] == ["Alpha"] and on["byField"] == ["Alpha", "Delta"], "by field: any of the ticked values"
    assert off["single"] == on["single"] == ["Beta", "Gamma"]
    assert (off["get"], on["get"]) == ("Published", ["Published"])
    assert (off["params"], on["params"]) == ({"kind": "Published"}, {"kind": ["Published"]})


def test_the_list_helper_takes_one_text_or_a_list():
    out = _pure("""
      console.log(JSON.stringify([B.listOf("Fixed"), B.listOf(["open", "Fixed"]), B.listOf(""), B.listOf(null), B.listOf(undefined),
        B.listOf([]), B.listOf(["a", "", null, "b"]), B.listOf(7), B.listOf("Spring, 2026"), B.listOf(B.NOT_SET), B.listOf({ a: 1 })]));
    """)
    assert out == [["Fixed"], ["open", "Fixed"], [], [], [], [], ["a", "b"], ["7"], ["Spring, 2026"], ["__cbm_not_set__"], []]


def test_the_request_helper_repeats_a_parameter_and_keeps_a_comma_whole():
    """The plan's "To a server": several values travel as a repeated
    parameter, the form User Administration's Type already uses, never joined
    by commas. One text travels as it always did, so a server sees the same
    request with the setting off."""
    out = _pure("""
      const q = (...a) => B.query(...a).toString();
      const repeated = q({ kind: ["Problem", "Idea"], batch: ["Spring, 2026", "Summer"], status: "Active" });
      console.log(JSON.stringify({
        repeated,
        back: B.addressValues("?" + repeated),
        one: q({ kind: "Problem" }), listOfOne: q({ kind: ["Problem"] }),
        blanks: q({ a: "", b: null, c: undefined, d: [], e: ["", null, "x"], f: 0, g: false }),
        more: q({ kind: ["A", "B"] }, { q: "smith jones", offset: 200 }, null, { kind: "C" }),
        isParams: B.query({}) instanceof URLSearchParams,
        accident: new URLSearchParams({ batch: ["Spring, 2026", "Summer"] }).toString(),
        notSet: q({ type: ["Mentor", B.NOT_SET] }),
      }));
    """)
    assert out["repeated"] == "kind=Problem&kind=Idea&batch=Spring%2C+2026&batch=Summer&status=Active"
    assert out["back"] == {"kind": ["Problem", "Idea"], "batch": ["Spring, 2026", "Summer"], "status": "Active"}, (
        "a server, or the page's own address, reads each value back whole")
    assert out["one"] == out["listOfOne"] == "kind=Problem", "one ticked value is the request one value always was"
    assert out["blanks"] == "e=x&f=0&g=false", "null, undefined and empty text are left out"
    assert out["more"] == "kind=A&kind=B&q=smith+jones&offset=200&kind=C"
    assert out["isParams"] is True
    assert out["accident"] == "batch=Spring%2C+2026%2CSummer", "what a page sent by accident before: two batches run into one text"
    assert out["notSet"] == "type=Mentor&type=__cbm_not_set__"
    page = _several("""
      var grid = mountMarked();
      await grid.bar.ready;
      grid.bar.set("kind", ["Draft", "Expired"], true); grid.bar.set("batch", "Spring, 2026", true); grid.bar.set("status", ["Draft"], true);
      grid.bar.set("show", [], true);
      out = { query: grid.bar.query({ q: grid.bar.view().search, offset: 0, limit: 200 }).toString(),
              same: grid.bar.query().toString() === CBMGridBar.query(grid.bar.params()).toString() };
    """, on=True)
    assert page["query"] == "kind=Draft&kind=Expired&batch=Spring%2C+2026&status=Draft&offset=0&limit=200"
    assert page["same"] is True
    off = _several("""
      var grid = mountMarked();
      await grid.bar.ready;
      grid.bar.set("kind", "Draft", true); grid.bar.set("batch", "Spring, 2026", true); grid.bar.set("show", "", true);
      out = grid.bar.query({ offset: 0 }).toString();
    """, on=False)
    assert off == "kind=Draft&batch=Spring%2C+2026&offset=0", "the setting off: the request of v0.485.0"


def test_an_address_with_a_repeated_name_is_read_as_a_list():
    """A page's address: a repeated name is a list (on), its first value
    (off). One text for a marked filter is ONE value, never split at commas,
    so a link to a batch named "Spring, 2026" still works in both states. A
    several-value filter with no mark still splits at commas, as before."""
    def run(on, address):
        return _pure((SEVERAL_ON if on else "") + """
          const m = B.model([
            { key: "kind", label: "Kind", kind: "several", was: "one", options: ["Problem", "Idea", "Praise"], field: "kind" },
            { key: "batch", label: "Batch", kind: "several", was: "one", param: "batch" },
            { key: "app", label: "Application", kind: "several", was: "one", address: "app", field: "app" },
            { key: "status", label: "Status", kind: "several", options: ["A", "B", "C"], field: "s" },
          ]);
          const addr = B.addressValues(ADDRESS);
          console.log(JSON.stringify({ addr, took: m.fromAddress(addr), values: m.values() }));
        """.replace("ADDRESS", json.dumps(address)))
    repeated = "?kind=Problem&kind=Idea&batch=Spring%2C+2026&batch=Summer&status=A&status=C"
    on = run(True, repeated)
    assert on["addr"]["kind"] == ["Problem", "Idea"] and on["took"] is True
    assert on["values"] == {"kind": ["Problem", "Idea"], "batch": ["Spring, 2026", "Summer"], "app": [], "status": ["A", "C"]}
    assert run(False, repeated)["values"] == {"kind": "Problem", "batch": "Spring, 2026", "app": "", "status": ["A", "C"]}, (
        "the setting off: the first value")
    single = "?kind=Idea&batch=Spring%2C+2026&app=Client+Management&status=A,C"
    assert run(True, single)["values"] == {"kind": ["Idea"], "batch": ["Spring, 2026"], "app": ["Client Management"], "status": ["A", "C"]}, (
        "a link that carries one value: one ticked box, the comma kept; a filter with no mark splits as before")
    assert run(False, single)["values"] == {"kind": "Idea", "batch": "Spring, 2026", "app": "Client Management", "status": ["A", "C"]}
    # Through the page: the address wins over the memory, in the right shape.
    remembered = {"/api/portal/preferences/grid.test.grid": {"value": {"filters": {"bar": 1, "values": {"kind": "Draft", "batch": "Summer"}}}}}
    page = _several("""
      var grid = mountMarked();
      await grid.bar.ready;
      out = { values: grid.bar.view().filters, puts: PUTS.length };
    """, on=True, answers=remembered, before='window.location = { search: "?kind=Draft&kind=Expired&batch=Spring%2C+2026" };')
    assert page["values"]["kind"] == ["Draft", "Expired"] and page["values"]["batch"] == ["Spring, 2026"]
    assert page["values"]["show"] == ["mentors"], "a filter the address does not name is at its start"
    assert page["puts"] == 0


def test_not_set_and_a_visit_follow_the_marked_filters_shape():
    """"Not set" (FC4) is one more box and joins the same "any of these";
    bar.visit, which Event Administration uses for Needs review, sets one
    value in either state and is still not remembered."""
    steps = """
      var grid = mountMarked();
      await grid.bar.ready;
      ROWS.push({ name: "Blank", status: "", team: "Staff", day: "2026-01-01" });
      grid.bar.set("show", MANY ? [] : "", true);
      grid.draw(); grid.draw();
      grid.bar.set("kind", MANY ? ["Draft", CBMGridBar.NOT_SET] : CBMGridBar.NOT_SET, true);
      var blank = grid.draw();
      grid.bar.set("kind", MANY ? [] : "", true);
      grid.bar.visit("show", "staff");
      var visit = grid.bar.get("show"), shown = grid.draw();
      press("Filter")[0].click();
      tick("status", "Draft", true);
      await wait(900);
      out = { blank: blank, visit: visit, shown: shown, texts: texts("kind"),
              saved: PUTS[PUTS.length - 1].body.value.filters.values.show };
    """
    off = _several(steps, on=False, before="var MANY = false;")
    on = _several(steps, on=True, before="var MANY = true;")
    assert off["blank"] == ["Blank"] and on["blank"] == ["Alpha", "Blank"]
    assert off["texts"][-1] == on["texts"][-1] == "Not set"
    assert (off["visit"], on["visit"]) == ("staff", ["staff"])
    assert off["shown"] == on["shown"] == ["Gamma", "Delta", "José", "Blank"]
    assert (off["saved"], on["saved"]) == ("", []), "the visit's value is not the remembered one"


def test_a_grid_with_no_marked_filter_is_the_same_with_the_setting_on_or_off():
    """No page declares the mark yet (tasks 2 to 6 add them), so the setting
    changes nothing on any grid: the panel, the values, the parameters, the
    label, the address, the memory read and the memory written are identical."""
    remembered = {"/api/portal/preferences/grid.test.grid": {"value": {"sort": [], "widths": {}, "filters": {"bar": 1, "values": {
        "status": ["Withdrawn", "Draft"], "team": "Staff", "when": "30", "zip": "441", "batch": "Summer"}}}}}
    steps = """
      var grid = mount();
      await grid.bar.ready;
      var first = { shown: grid.draw(), view: grid.bar.view().filters, params: grid.bar.params(), label: label() };
      press("Filter")[0].click();
      await wait(20);
      var panel = { form: formNow(grid), types: FILTERS.map(function (f) { return [f.key, types(f.key)]; }),
                    texts: FILTERS.filter(function (f) { return f.kind !== "typed"; }).map(function (f) { return [f.key, texts(f.key), on(f.key)]; }) };
      tick("status", "Published", true); choose("team", "Mentor Team"); choose("batch", "Spring");
      await wait(900);
      var after = { shown: grid.draw(), view: grid.bar.view().filters, params: grid.bar.params(), label: label(),
                    query: grid.bar.query().toString(), saved: PUTS[PUTS.length - 1].body.value.filters };
      press("Clear")[0].click();
      var cleared = { view: grid.bar.view().filters, label: label() };
      press("Show everything")[0].click();
      out = { first: first, panel: panel, after: after, cleared: cleared, all: { view: grid.bar.view().filters, label: label() },
              address: (function () { var m = CBMGridBar.model(FILTERS.map(function (f) { return Object.assign({}, f); }));
                         m.fromAddress(CBMGridBar.addressValues("?status=Draft,Expired&team=Staff&batch=Autumn")); return m.values(); })() };
    """
    off = _page(steps, answers=remembered, before=FORMS_JS)
    on = _page(steps, body_class=SEVERAL, answers=remembered, before=FORMS_JS)
    assert on == off
    assert off["first"]["view"] == {"status": ["Withdrawn", "Draft"], "team": "Staff", "when": "30", "zip": "441", "batch": "Summer"}
    assert dict(off["panel"]["types"])["team"] == ["radio"] and dict(off["panel"]["types"])["status"] == ["checkbox"]
    assert off["address"]["status"] == ["Draft", "Expired"] and off["address"]["team"] == "Staff"


def test_the_header_documents_the_mark_and_the_two_helpers():
    """Tasks 2, 3, 4 and 6 are built from the plan and this file's header
    alone, so the header names the mark, both helpers, what a page test
    receives in each state, and a worked example of each kind. The comment
    that said the toolbar sends a repeated parameter is corrected."""
    js = BAR_JS.read_text()
    head = js[:js.index("(function (root) {")]
    for text in ('was: "one"', "FILTER_SEVERAL", "cbm-filter-several", "CBMGridBar.listOf(value)", "CBMGridBar.query(params, more…)",
                 "bar.query(more…)", "setting off: one text", "setting on: the list of ticked values",
                 "WORKED EXAMPLE, a filter the browser applies", "WORKED EXAMPLE, a filter the server applies",
                 "THE MEMORY AND THE ADDRESS", "never joined by commas", "yes-no | steps | one-choice",
                 "prds/139-filter-multi-select-plan.md"):
        assert text in head, text
    assert "sent as a repeated parameter" not in js, "the toolbar sends nothing"
    assert "The toolbar sends\n       * nothing itself: the page builds its request with CBMGridBar.query" in js
    # The header's own examples are true.
    out = _pure("""
      console.log(JSON.stringify([
        B.query({ kind: ["Problem", "Idea"], batch: "Spring, 2026", q: "" }).toString(),
        B.query({ category: "News" }, { q: "", offset: 0, limit: 200 }).toString(),
        B.query({ category: ["News", "Events, 2027"] }, { q: "", offset: 0, limit: 200 }).toString(),
      ]));
    """)
    assert out == ["kind=Problem&kind=Idea&batch=Spring%2C+2026", "category=News&offset=0&limit=200",
                   "category=News&category=Events%2C+2027&offset=0&limit=200"]
    for line in out:
        assert line in head, line
