"""The grid standard (UI-31, prds/grid-standard-plan.md) on the shared History
panel, the activity page, Mentor Administration's grids and Client
Administration's Available Mentors.

The History panel and the activity page are run under node against the
stand-in document of ``tests/test_grid_toolbar.py``, through the real
``CBMGrid.enhance`` and ``CBMGridBar``; the other pages are checked by reading
their files. The guard that fails when a converted page writes a control of
its own is ``tests/test_grid_toolbar.py``'s, which lists these pages."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.filter_several_pages import both, cut
from tests.test_grid_toolbar import BAR_JS, DROP_JS, GRID_JS, MORE_DOM
from tests.test_home_header_options import DOM

ROOT = Path(__file__).resolve().parent.parent
HISTORY_JS = ROOT / "frontend" / "shared" / "history.js"
CSVSAFE_JS = ROOT / "frontend" / "shared" / "csvsafe.js"
ACTIVITY_JS = ROOT / "activity" / "frontend" / "app.js"
MA = (ROOT / "mentoradmin" / "frontend" / "app.js").read_text()
MA_HTML = (ROOT / "mentoradmin" / "frontend" / "index.html").read_text()
ASSIGN = (ROOT / "assignments" / "frontend" / "app.js").read_text()
ASSIGN_HTML = (ROOT / "assignments" / "frontend" / "index.html").read_text()

LINES = [
    {"at": "2026-12-12T15:00:00Z", "who": "Jane Staff", "job": None, "where": "Mentor Administration",
     "what": "Saved the record: Mentor Status", "kind": "Record Edit", "valuesRecorded": True,
     "changes": [{"field": "Mentor Status", "from": "Provisional", "hasFrom": True, "to": "Active"}], "record": "Mentor Profile: Ana Diaz"},
    {"at": "2026-10-01T15:00:00Z", "who": "System", "job": "nightly clean-up", "where": "The application",
     "what": "Assigned the login", "kind": "Assignment", "changes": [], "record": "Contact: Ana Diaz"},
    {"at": "2025-03-05T15:00:00Z", "who": "Marcus Bell", "job": None, "where": "In the CRM directly",
     "what": "Created the record", "kind": "Created", "changes": [], "record": "Company: Diaz Bakery"},
]

#: Records every address asked for, and answers the changes endpoint whatever its query.
SPY = """
var ASKED = [];
(function () {
  var inner = window.fetch;
  window.fetch = function (url, opts) {
    if (!opts || !opts.method) ASKED.push(url);
    if (String(url).indexOf("/activity/api/changes?") === 0) url = "/activity/api/changes";
    return inner(url, opts);
  };
})();
var FIXED_NOW = new Date(2026, 11, 14, 12, 0, 0).getTime();
(function () { var Real = Date;
  function Fixed(a, b, c, d, e, f, g) {
    if (!(this instanceof Fixed)) return new Real(FIXED_NOW).toString();
    switch (arguments.length) {
      case 0: return new Real(FIXED_NOW);
      case 1: return new Real(a);
      default: return new Real(a, b, c || 1, d || 0, e || 0, f || 0, g || 0);
    }
  }
  Fixed.prototype = Real.prototype; Fixed.now = function () { return FIXED_NOW; };
  Fixed.parse = Real.parse; Fixed.UTC = Real.UTC; globalThis.Date = Fixed; })();
"""


def _node(script: str, env: dict | None = None):
    """Run ``script`` under node, given on its standard input: these pages
    are longer than one command-line argument may be."""
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    res = subprocess.run(["node"], input=script, capture_output=True, text=True, timeout=60, env=env)
    assert res.returncode == 0, res.stderr[-3000:]
    return json.loads(res.stdout.strip().splitlines()[-1])


def _page(steps: str, answers: dict | None = None, extra: str = "", address: str = ""):
    before = SPY + (f"window.location = {{ search: {json.dumps(address)}, pathname: '/x/' }};\n" if address else "")
    script = (DOM + MORE_DOM + "ANSWERS = " + json.dumps(answers or {}) + ";\n" + before
              + DROP_JS.read_text() + "\n" + BAR_JS.read_text() + "\n" + GRID_JS.read_text() + "\n"
              + CSVSAFE_JS.read_text() + "\n" + HISTORY_JS.read_text() + "\n" + extra
              + "\n(async function () { var out = null;\n" + steps
              + "\nconsole.log(JSON.stringify(out)); process.exit(0); })();")
    return _node(script, env={"TZ": "America/New_York", "PATH": "/usr/bin:/bin:/usr/local/bin"})


# --- the History panel's pure helpers ---------------------------------------------------

def test_a_step_is_a_range_of_local_days_and_csv_is_safe():
    out = _node(f"require({json.dumps(str(CSVSAFE_JS))});\nrequire({json.dumps(str(HISTORY_JS))});\nconst H = globalThis.CBMHistory;\n" + """
      const today = new Date(2026, 11, 14, 9, 0, 0);
      const lines = [
        {at:"2026-11-06T12:00:00Z", who:"Jane", job:null, where:"Mentor Administration", what:"Saved", kind:"Record Edit",
         changes:[{field:"Mentor Status", from:"A", to:"B"}]},
        {at:"2026-10-01T12:00:00Z", who:"System", job:"nightly clean-up", where:"The application", what:"=cmd", kind:"Assignment", changes:[]},
        {at:"2025-06-01T12:00:00Z", who:"Jane", job:null, where:"x", what:"old", kind:"Created", changes:[]},
      ];
      console.log(JSON.stringify({
        steps: H.WHEN_STEPS.map((s) => s.label),
        seven: H.stepRange("7", today), year: H.stepRange("year", today), last: H.stepRange("lastyear", today),
        none: H.stepRange("", today),
        in90: lines.map((l) => H.inStep(l, "90", today)), inLast: lines.map((l) => H.inStep(l, "lastyear", today)),
        inAny: lines.map((l) => H.inStep(l, "", today)),
        stamps: [H.utcStamp("2026-12-07", false), H.utcStamp("2026-12-14", true)],
        who: H.personOf(lines[1]), csv: H.toCsv(lines), text: H.lineText(lines[0]),
      }));
    """, env={"TZ": "America/New_York", "PATH": "/usr/bin:/bin:/usr/local/bin"})
    assert out["steps"] == ["Last 7 days", "Last 30 days", "Last 90 days", "This year", "Last year"]
    assert out["seven"] == {"from": "2026-12-07", "to": "2026-12-14"}
    assert out["year"] == {"from": "2026-01-01", "to": "2026-12-31"}
    assert out["last"] == {"from": "2025-01-01", "to": "2025-12-31"}
    assert out["none"] is None
    assert out["in90"] == [True, True, False] and out["inLast"] == [False, False, True] and out["inAny"] == [True] * 3
    # Local days sent as the CRM's UTC stamps: New York is five hours behind in December.
    assert out["stamps"] == ["2026-12-07 05:00:00", "2026-12-15 05:00:00"]
    assert out["who"] == "System — nightly clean-up"
    rows = out["csv"].strip().split("\r\n")
    assert rows[0].startswith("When (UTC),Who,Where,Record,What")
    assert rows[1].endswith("Mentor Status,A,B")
    assert ",'=cmd," in rows[2], "a formula is defused"
    assert "Mentor Status" in out["text"] and "Jane" in out["text"], "the search reads the fields a line opens to show"


# --- a record's History: filtered in the browser ----------------------------------------

def test_a_records_history_declares_when_person_and_kind_and_remembers_them():
    out = _page("""
      var box = host.appendChild(tag("div"));
      var h = CBMHistory.mount(box, { key: "mentoradmin.history", emptyText: "No changes recorded for this mentor yet." });
      await h.load("/hist", true); await wait(30);
      var first = label();
      press("Filter")[0].click();
      var groups = byClass("cbm-bar__group").map(function (g) {
        return g.getAttribute("data-filter") + ":" + g.querySelectorAll(".cbm-bar__flabel")[0].textContent + ":" + g.tagName; });
      var people = group("who").querySelectorAll("label").map(function (o) { return o.textContent; });
      var whens = group("when").querySelectorAll("label").map(function (o) { return o.textContent; });
      var kinds = group("kind").querySelectorAll("input").map(function (i) { return i.value; });
      choose("who", "System — nightly clean-up");
      var byWho = [label(), h.filtered().length];
      choose("who", ""); choose("when", "lastyear");
      var byWhen = [label(), h.filtered().map(function (l) { return l.kind; })];
      choose("when", ""); tick("kind", "Created", true); tick("kind", "Assignment", true);
      var byKind = label();
      press("Clear")[0].click();
      var cleared = label();
      await wait(900);
      out = { first: first, groups: groups, people: people, whens: whens, kinds: kinds, byWho: byWho, byWhen: byWhen,
              byKind: byKind, cleared: cleared, asked: ASKED.filter(function (u) { return u === "/hist"; }).length,
              puts: PUTS.map(function (p) { return p.url; }), saved: Object.keys(PUTS[PUTS.length - 1].body.value.filters.values),
              buttons: box.querySelectorAll("button").map(function (b) { return b.textContent; }),
              dates: box.querySelectorAll("input").filter(function (i) { return i.type === "date"; }).length,
              kids: byClass("cbm-bar")[0].children.map(function (c) { return c.className.split(" ").pop(); }) };
    """, answers={"/hist": {"lines": LINES, "actionHistory": True, "crmNotes": True}})
    assert out["first"] == "3 changes"
    assert out["groups"] == ["when:When:FIELDSET", "who:Person:FIELDSET", "kind:Kind of change:FIELDSET"]
    assert out["people"] == ["Any", "Jane Staff", "Marcus Bell", "System — nightly clean-up"], '"Any" on every grid (#137)'
    assert out["whens"] == ["Any", "Last 7 days", "Last 30 days", "Last 90 days", "This year", "Last year"]
    assert out["kinds"] == ["Assignment", "Created", "Record Edit"]
    assert out["byWho"] == ["Filtered by: Person · 1 of 3 changes", 1]
    assert out["byWhen"] == ["Filtered by: When · 1 of 3 changes", ["Created"]]
    assert out["byKind"] == "Filtered by: Kind of change · 2 of 3 changes"
    assert out["cleared"] == "3 changes"
    assert out["asked"] == 1, "a record's filters never ask the server again"
    assert set(out["puts"]) == {"/api/portal/preferences/grid.mentoradmin.history"}, "remembered per host, by its key"
    assert out["saved"] == ["when", "who", "kind"]
    assert out["dates"] == 0, "no typed date box"
    assert "Clear filters" not in out["buttons"]
    assert out["kids"] == ["cbm-bar__left", "cbm-bar__search", "cbm-bar__actions", "cbm-bar__options"]


def test_a_records_history_searches_and_says_nothing_found_in_the_standards_words():
    out = _page("""
      var box = host.appendChild(tag("div"));
      var h = CBMHistory.mount(box, { key: "events.history", emptyText: "No changes recorded for this event yet." });
      await h.load("/hist", true); await wait(30);
      var s = byClass("cbm-bar__searchbox")[0]; s.value = "bakery created"; s.fire("input"); await wait(300);
      var found = [label(), h.filtered().length];
      s.value = "zzz"; s.fire("input"); await wait(300);
      var none = byClass("cbm-bar__none")[0];
      var nothing = [none.hidden, none.textContent];
      s.value = ""; s.fire("input"); await wait(300);
      await h.load("/empty", true); await wait(30);
      out = { found: found, nothing: nothing, empty: [byClass("cbm-bar__none")[0].hidden, byClass("cbm-bar__nonetext")[0].textContent] };
    """, answers={"/hist": {"lines": LINES}, "/empty": {"lines": []}})
    assert out["found"] == ["1 of 3 changes, filtered", 1]
    assert out["nothing"][0] is False and "No changes match “zzz”." in out["nothing"][1] and "Clear search" in out["nothing"][1]
    assert out["empty"][1] == "No changes recorded for this event yet."


def test_a_record_pages_address_never_sets_the_history_filters():
    out = _page("""
      var box = host.appendChild(tag("div"));
      var h = CBMHistory.mount(box, { key: "assignments.history" });
      await h.load("/hist", true); await wait(30);
      out = { label: label(), values: h.bar.view().filters };
    """, answers={"/hist": {"lines": LINES}}, address="?kind=Created&who=Jane%20Staff")
    assert out["label"] == "3 changes" and out["values"] == {"when": "", "who": "", "kind": []}


# --- the activity page: one toolbar, answered by the server ---------------------------------

ACTIVITY_PAGE = """
["results", "whoName", "pageView", "msgView", "msgText", "logoutBtn"].forEach(function (id) {
  var n = host.appendChild(tag(id === "logoutBtn" ? "button" : "div")); n.setAttribute("id", id); });
""" + ACTIVITY_JS.read_text()

ACTIVITY_ANSWERS = {
    "/activity/api/session": {"userName": "pat", "name": "Pat Rivera", "isAdmin": True},
    "/activity/api/people": {"people": [{"id": "__system__", "name": "System (the application's own jobs)", "active": True},
                                        {"id": "6a2b8368418e43c77", "name": "Jane Staff", "active": True},
                                        {"id": "6a2b8368418e43c78", "name": "Marcus Bell", "active": False}]},
    "/activity/api/changes": {"lines": LINES[:2], "actionHistory": True, "crmNotes": True, "truncated": True},
}


def _changes(asked):
    return [u for u in asked if u.startswith("/activity/api/changes?")]


def test_the_activity_page_opens_on_the_last_seven_days_for_everyone():
    out = _page("""
      await wait(120);
      press("Filter")[0].click();
      out = { asked: ASKED, label: label(),
              groups: byClass("cbm-bar__group").map(function (g) { return g.getAttribute("data-filter") + ":" + g.querySelectorAll(".cbm-bar__flabel")[0].textContent; }),
              people: group("person").querySelectorAll("label").map(function (l) { return l.textContent; }),
              period: chosen("period"),
              bars: byClass("cbm-bar").length, panels: byClass("cbm-bar__panel").length,
              buttons: byClass("cbm-bar")[0].querySelectorAll("button").map(function (b) { return b.textContent; }),
              foot: byClass("cbm-bar__panelfoot")[0].querySelectorAll("button").map(function (b) { return b.textContent; }),
              notice: byClass("cbm-hist__notice").map(function (n) { return n.textContent; }),
              heads: document.getElementById("results").querySelectorAll("th").map(function (t) { return t.textContent; }) };
    """, answers=ACTIVITY_ANSWERS, extra=ACTIVITY_PAGE)
    asked = _changes(out["asked"])
    assert asked == ["/activity/api/changes?since=2026-12-07%2005%3A00%3A00&until=2026-12-15%2005%3A00%3A00"], \
        "the starting view is the last 7 days, for everyone, with no button pressed"
    assert out["label"] == "Filtered by: Period · 2 changes", "the whole list is never known; the label names the filter"
    assert out["groups"] == ["person:Person", "period:Period", "kind:Kind of change"]
    assert out["people"] == ["Any", "System (the application's own jobs)", "Jane Staff", "Marcus Bell (no longer active)"]
    assert out["period"] == "7"
    assert out["bars"] == 1 and out["panels"] == 1, "one toolbar and one panel"
    assert out["buttons"] == ["Filter", "Clear", "Clear", "Export CSV", "Options▾"]
    assert out["foot"] == ["Clear", "Show everything", "Close"], "a starting view offers Show everything"
    assert out["notice"] == ["Only the most recent changes are listed. Choose a shorter period to see older ones."]
    assert out["heads"] == ["When", "Who", "Where", "Record", "What", "Kind"]


def test_the_activity_pages_filters_drive_the_server_and_kind_does_not():
    out = _page("""
      await wait(120);
      press("Filter")[0].click();
      var n = function () { return ASKED.filter(function (u) { return u.indexOf("/activity/api/changes?") === 0; }).length; };
      var radio = group("person").querySelectorAll("input").filter(function (i) { return i.value === "6a2b8368418e43c77"; })[0];
      radio.checked = true; radio.fire("change"); await wait(400);
      var afterPerson = [n(), label()];
      choose("period", ""); await wait(400);
      var personOnly = [n(), label()];
      tick("kind", "Assignment", true); await wait(400);
      var afterKind = [n(), label()];
      press("Show everything")[0].click(); await wait(400);
      var none = byClass("cbm-bar__none")[0];
      var idle = [n(), none.hidden, none.textContent, label()];
      press("Show the last 7 days")[0].click(); await wait(400);
      out = { asked: ASKED, afterPerson: afterPerson, personOnly: personOnly, afterKind: afterKind, idle: idle,
              back: [n(), label()] };
    """, answers=ACTIVITY_ANSWERS, extra=ACTIVITY_PAGE)
    asked = _changes(out["asked"])
    assert out["afterPerson"] == [2, "Filtered by: Person, Period · 2 changes"]
    assert asked[1] == ("/activity/api/changes?person=6a2b8368418e43c77&since=2026-12-07%2005%3A00%3A00"
                        "&until=2026-12-15%2005%3A00%3A00")
    assert asked[2] == "/activity/api/changes?person=6a2b8368418e43c77", "a person alone is enough for the server"
    assert out["personOnly"] == [3, "Filtered by: Person · 2 changes"]
    assert out["afterKind"] == [3, "Filtered by: Person, Kind of change · 1 change"], "Kind of change reads the lines already here"
    # No person and no period: the server would refuse, so it is never asked, and the page says what to do.
    assert out["idle"][0] == 3 and out["idle"][1] is False
    assert "Choose a person or a period." in out["idle"][2] and "Show the last 7 days" in out["idle"][2]
    assert out["back"] == [4, "Filtered by: Period · 2 changes"]


def test_the_activity_page_takes_filters_from_its_address():
    out = _page("""
      await wait(120);
      out = { asked: ASKED.filter(function (u) { return u.indexOf("/activity/api/changes?") === 0; }), label: label() };
    """, answers=ACTIVITY_ANSWERS, extra=ACTIVITY_PAGE, address="?period=30&kind=Assignment")
    assert out["asked"] == ["/activity/api/changes?since=2026-11-14%2005%3A00%3A00&until=2026-12-15%2005%3A00%3A00"]
    assert out["label"] == "Filtered by: Period, Kind of change · 1 change"


def test_the_activity_page_has_one_toolbar_and_no_form():
    html = (ROOT / "activity" / "frontend" / "index.html").read_text()
    for gone in ('id="askForm"', 'id="askPerson"', 'id="askFrom"', 'id="askTo"', "Show changes", 'type="date"', "<select",
                 'id="notice"'):
        assert gone not in html, gone
    js = ACTIVITY_JS.read_text()
    for text in ('{ key: "person", label: "Person", kind: "several", was: "one", param: "person"',
                 '{ key: "period", label: "Period", kind: "steps", dates: true, options: CBMHistory.WHEN_STEPS',
                 'start: STARTING_PERIOD', 'var STARTING_PERIOD = "7";',
                 "if (!people.length && !(params.since && params.until)) return null;",
                 'exportBtn.className = "cbm-bar__btn"', 'exportBtn.textContent = "Export CSV"',
                 'key: "activity", withRecord: true, actions: exportBtn'):
        assert text in js, text
    for gone in ("askForm", "askPerson", "extraControls", "function ask(", "cbm-hist__export"):
        assert gone not in js, gone
    css = (ROOT / "activity" / "frontend" / "styles.css").read_text()
    assert ".ac__ask" not in css and ".ac__f" not in css


def test_the_history_panel_writes_no_control_of_its_own():
    js = HISTORY_JS.read_text()
    for gone in ("cbm-hist__filters", "cbm-hist__clear", "cbm-hist__count", "fillSelect", "filterLines", 'type = "date"',
                 "Clear filters", "No change matches these filters", "extraControls"):
        assert gone not in js, gone
    for text in ('{ key: "when", label: "When", kind: "steps", dates: true, options: WHEN_STEPS,',
                 '{ key: "who", label: "Person", kind: "several", was: "one",',
                 '{ key: "kind", label: "Kind of change", kind: "several"',
                 'key: opts.key || "history", sort: [{ col: "when", dir: "desc" }]',
                 "address: server ? undefined : false"):
        assert text in js, text
    css = (ROOT / "frontend" / "shared" / "history.css").read_text()
    for gone in (".cbm-hist__filters", ".cbm-hist__f ", ".cbm-hist__clear", ".cbm-hist__export", ".cbm-hist__count"):
        assert gone not in css, gone


def test_every_history_host_loads_the_shared_toolbar_and_keeps_its_own_key():
    for rel in ("mentoradmin/frontend/index.html", "assignments/frontend/index.html", "sessions/frontend/index.html",
                "events/frontend/index.html", "activity/frontend/index.html"):
        page = (ROOT / rel).read_text()
        assert 'href="/shared/gridbar.css"' in page, rel
        assert (page.index('src="/shared/dropmenu.js"') < page.index('src="/shared/gridbar.js"')
                < page.index('src="/shared/grid.js"') < page.index('src="/shared/history.js"')), rel
    assert 'CBMHistory.mount(hpanel, { key: "mentoradmin.history"' in MA
    assert 'CBMHistory.mount($("modalHistory"), { key: "assignments.history"' in ASSIGN
    assert 'key: (config && config.domain || "sessions") + ".history"' in (ROOT / "sessions/frontend/app.js").read_text()
    assert 'key: "events.history"' in (ROOT / "events/frontend/app.js").read_text()


# --- Mentor Administration ------------------------------------------------------------------

def test_the_roster_declares_status_record_and_type():
    declared = re.findall(r'\{ key: "(\w+)", label: "([^"]+)", kind: "(\w+)", field: "(\w+)"', MA)
    declared += re.findall(r'\{ key: "(\w+)", label: "([^"]+)", kind: "(\w+)", was: "one", field: "(\w+)"', MA)
    # Record and Type take several values, marked with what they were (#139).
    assert declared == [("status", "Status", "several", "status"), ("record", "Record", "several", "recordStatus"),
                        ("type", "Type", "several", "mentorType")]
    for text in ('host: $("rosterBar"), noun: "mentor|mentors", filters: rosterFilters(), text: rosterText',
                 'actions: $("rosterActions"), empty: "No mentors yet."',
                 "var rows = mentors.filter(function (m) { return !bar || bar.test(m); });",
                 "bar.drawn({ shown: rows.length, total: mentors.length, tbody: tb })",
                 "if (rosterGrid && rosterGrid.bar) await rosterGrid.bar.ready;",
                 "withOptions(mentorTypeOptions, distinct(function (m) { return [m.mentorType]; }))",
                 '"Client counts are unavailable: your account cannot read engagements."'):
        assert text in MA, text
    for gone in ("uiOn", "uiSetup", "uiChips", "uiAfterRows", "uiEmpty", "UI_FILTERS", "fillSelect", "haystack(",
                 'filter.q', "filter.status", '$("count")', '$("emptyState")', "Showing "):
        assert gone not in MA, gone
    for gone in ('id="search"', 'id="statusFilter"', 'id="recordFilter"', 'id="typeFilter"', 'id="count"', 'id="emptyState"',
                 "ma__controls"):
        assert gone not in MA_HTML, gone
    assert MA_HTML.index('id="rosterBar"') < MA_HTML.index('id="rosterActions"') < MA_HTML.index('id="mentorTable"')
    actions = MA_HTML[MA_HTML.index('id="rosterActions"'):MA_HTML.index('id="listNotice"')]
    assert [b for b in ("faultsBtn", "verifyBtn", "setupBtn", "refreshBtn") if f'id="{b}"' in actions] == \
        ["faultsBtn", "verifyBtn", "setupBtn", "refreshBtn"], "the roster's own actions are in its toolbar"
    assert 'id="logoutBtn"' not in actions and 'id="logoutBtn"' in MA_HTML[:MA_HTML.index('id="msgView"')], \
        "who is signed in and Sign out are in the page's corner, as in Client Administration"


def test_login_faults_have_an_acknowledged_filter():
    for text in ('host: $("faultsBar"), noun: "fault|faults", actions: $("faultsActions"), empty: "No open login faults."',
                 'filters: [{ key: "acknowledged", label: "Acknowledged", kind: "one", why: "yes-no",',
                 'options: [{ value: "yes", label: "Yes" }, { value: "no", label: "No" }]',
                 "test: function (f, value) { return !!f.acknowledged === (value === \"yes\"); }",
                 "bar.drawn({ shown: shown.length, total: faults.length, tbody: body })"):
        assert text in MA, text
    assert 'id="faultsEmpty"' not in MA_HTML and "faultsEmpty" not in MA
    assert MA_HTML.index('id="faultsBar"') < MA_HTML.index('id="faultsActions"') < MA_HTML.index('id="faultsTable"')


def test_login_faults_open_on_the_unacknowledged_faults():
    """Doug's ruling 129 (c), 12-17-26: "Open Login faults on unacknowledged
    faults". The list opens narrowed (GS5), declared to the shared toolbar
    with a starting value: Clear returns there, the label shows while the
    acknowledged faults are hidden, and Show everything shows them too."""
    from tests.test_grid_toolbar import _pure
    start = MA.index('filters: [{ key: "acknowledged"')
    decl = MA[start + len("filters: "):MA.index("}],\n        text:", start) + 2]
    assert 'start: "no"' in decl
    out = _pure("const filters = " + decl + """;
      const m = B.model(filters, new Date(2026, 11, 17));
      const rows = [{ id: 1, acknowledged: null }, { id: 2, acknowledged: { by: "Jane", note: "Known" } }];
      const shown = () => rows.filter(r => m.passes(r)).map(r => r.id);
      const opened = [m.values().acknowledged, m.atStart(), m.hasStart(), m.names(), shown()];
      m.set("acknowledged", "yes"); const yes = shown();
      m.clear(); const cleared = [m.values().acknowledged, shown()];
      m.showEverything(); const all = [m.names(), shown()];
      console.log(JSON.stringify({ opened, yes, cleared, all }));
    """)
    assert out["opened"] == ["no", True, True, ["Acknowledged"], [1]]
    assert out["yes"] == [2]
    assert out["cleared"] == ["no", [1]]
    assert out["all"] == [[], [1, 2]]


def test_documents_keep_include_archived_as_an_item_of_options():
    for text in ('host: head, noun: "document|documents", search: false, actions: pick',
                 '{ label: "Include archived", ticked: mdocArchived,',
                 "run: function () { mdocArchived = !mdocArchived; loadMentorDocs(); }",
                 'function mdocListQuery() { return mdocArchived ? "?includeArchived=true" : ""; }',
                 "grid.bar.drawn({ shown: rows.length, total: rows.length, tbody: body })"):
        assert text in MA, text
    for gone in ("mdocIncludeArchived", "ma__doc-archtoggle", "mdocEmpty", "Loading documents"):
        assert gone not in MA, gone
    css = (ROOT / "mentoradmin" / "frontend" / "styles.css").read_text()
    for gone in (".ma__doc-archtoggle", ".ma__doc-head", ".ma__controls", ".ma__search", ".ma__count"):
        assert gone not in css, gone


def test_the_status_check_and_the_ambassador_tab_take_the_toolbar_without_a_filter():
    for text in ('CBMGrid.enhance(table, { key: "mentoradmin.verify",',
                 'toolbar: { host: vbar, noun: "mentor|mentors", empty: "No mentor was checked.", onChange: function () { drawVerify(); } }',
                 "vgrid.bar.drawn({ shown: vgrid.bar.prune(tbody), total: rows.length, tbody: tbody })",
                 'CBMGrid.enhance(table, { key: "mentoradmin.ambassador",',
                 'toolbar: { host: abar, noun: "activity|activities",',
                 'empty: "This mentor has not logged an ambassador activity yet."',
                 "agrid.bar.drawn({ shown: agrid.bar.prune(tbody), total: d.rows.length, tbody: tbody })"):
        assert text in MA, text
    # Every grid of the page is on the toolbar; none keeps a status line below itself.
    plain = [c for c in re.findall(r"CBMGrid\.enhance\([^\n]*", MA) if "toolbar" not in c and not c.rstrip().endswith(",")]
    assert plain == [], plain


def test_the_feedback_tab_is_untouched():
    assert 'feedbackPanel = CBMFeedback.mount($("maFeedback"), {' in MA and 'key: "mentoradmin.feedback",' in MA


# --- Client Administration's Available Mentors ---------------------------------------------

def test_available_mentors_declares_five_filters_and_opens_on_active():
    part = ASSIGN[ASSIGN.index("// --- Available Mentors' toolbar and filters"):ASSIGN.index("function renderMentorRows(rows)")]
    declared = re.findall(r'\{ key: "(\w+)", label: "([^"]+)", kind: "(\w+)"', part)
    assert declared == [("status", "Status", "several"), ("type", "Type", "several"), ("capacity", "Has capacity", "one"),
                        ("industry", "Industry experience", "several"), ("expertise", "Area of expertise", "several")]
    # Type is declared by `field`, so the toolbar offers "Not set" while a mentor has no type (#137, FC4).
    # It takes several values, marked with what it was; Has capacity is a Yes or No question (#139).
    assert '{ key: "type", label: "Type", kind: "several", was: "one", field: mentorTypes },' in part
    assert '{ key: "capacity", label: "Has capacity", kind: "one", why: "yes-no",' in part
    for text in ('var MENTOR_START_STATUS = ["Active"];', 'field: "status", start: MENTOR_START_STATUS',
                 "test: function (m, value) { return mentorHasCapacity(m) === (value === \"yes\"); }",
                 'host: $("mentorBar"), noun: "mentor|mentors", filters: mentorFilters(), text: mentorText',
                 "address: false",
                 'bar.setOptions("status", distinct(function (m) { return [m.status]; }));',
                 "bar.drawn({ shown: rows.length, total: pool.length, tbody: $(\"mentorTbody\") })",
                 "if (bar) bar.clearSearch();", "if (bar) await bar.ready;"):
        assert text in ASSIGN, text
    for gone in ("mentorFilter.", "mfSetup", "MF_KEYS", "mfActive", "mfClearAll", "mentorHaystack", "fillFilterSelect",
                 "uiOn()", "mentorCount", "mentorAvailOnly", "No mentors match the current filters"):
        assert gone not in ASSIGN, gone
    for gone in ('id="mentorSearch"', 'id="mentorStatusFilter"', 'id="mentorTypeFilter"', 'id="mentorIndustryFilter"',
                 'id="mentorExpertiseFilter"', 'id="mentorAvailOnly"', 'id="mentorCount"', "mentor-controls"):
        assert gone not in ASSIGN_HTML, gone
    assert ASSIGN_HTML.index('id="mentorBar"') < ASSIGN_HTML.index('id="mentorContext"') < ASSIGN_HTML.index('id="mentorTable"')
    css = (ROOT / "assignments" / "frontend" / "styles.css").read_text()
    for gone in (".mentor-controls", ".mentor-search", ".mentor-availonly", ".mentor-count", ".mentor-empty"):
        assert gone not in css, gone


def test_members_are_left_out_for_an_engagement_and_the_popup_says_so():
    """The rule of the context (core/member_kinds.py) is fixed, never a
    member's filter, and is stated in words above the list."""
    for text in ('function isMember(m) { return mentorTypes(m).indexOf("Member") >= 0; }',
                 "? reviewMentors.filter(function (m) { return !isMember(m); })",
                 "if (mentorReviewCtx && reviewMentors.some(isMember)) {",
                 "Members who do not mentor are left out of this list, because it was opened to choose a mentor for a client.",
                 "var pool = mentorPool();"):
        assert text in ASSIGN, text
    part = ASSIGN[ASSIGN.index("function mentorFilters()"):ASSIGN.index("function mentorFilterOptions()")]
    assert "isMember" not in part and "Member" not in part, "members are not a filter"


def test_the_declined_marks_still_show_in_available_mentors():
    for text in ("var dcl = mentorReviewCtx ? declineOf(mentorReviewCtx.eng.id, m.id) : null;",
                 "if (dcl) nameTd.appendChild(declinedWord(dcl));"):
        assert text in ASSIGN, text


def test_available_mentors_type_shows_the_same_mentors_and_offers_not_set():
    """#137, FC4: Type was declared with a test of its own, which the toolbar
    does not watch, so a mentor with no type could not be found. Declared by
    `field` it shows exactly the mentors the old test showed for every type,
    and offers "Not set", last, while a mentor has no type."""
    from tests.test_grid_toolbar import _pure

    fn = re.search(r"  function mentorTypes\(m\) \{.*?\n  \}\n", ASSIGN, re.S).group(0)
    out = _pure(fn + """
      const old = (m, type) => mentorTypes(m).indexOf(type) >= 0;        // the test before the change
      const f = { key: "type", label: "Type", kind: "one", field: mentorTypes };
      const m = B.model([f]);
      const roster = [{ n: "Ada", mentorType: ["Mentor"] }, { n: "Ben", mentorType: ["Mentor", "Co-Mentor"] },
                      { n: "Cy", mentorType: "Member" }, { n: "Di", mentorType: [] }, { n: "Ed", mentorType: null },
                      { n: "Flo" }, { n: "Gus", mentorType: [""] }];
      const shown = () => { const s = roster.filter(r => m.passes(r)).map(r => r.n); m.swept(roster.length); return s; };
      shown();
      const same = ["Mentor", "Co-Mentor", "Member", "SME"].map(t => { m.set("type", t);
        return JSON.stringify(shown()) === JSON.stringify(roster.filter(r => old(r, t)).map(r => r.n)); });
      m.set("type", ""); const all = shown().length;
      const choices = B.choicesOf(f, "").map(o => o.label);
      m.set("type", B.NOT_SET); const blank = shown();
      roster.forEach(r => { r.mentorType = ["Mentor"]; }); m.set("type", ""); shown();
      console.log(JSON.stringify({ same, all, choices, blank, gone: B.choicesOf(f, "").length }));
    """)
    assert out["same"] == [True, True, True, True], "every type shows the mentors it showed before"
    assert out["all"] == 7 and out["choices"] == ["Not set"], "the page sets the real choices; Not set is the toolbar's"
    assert out["blank"] == ["Di", "Ed", "Flo", "Gus"]
    assert out["gone"] == 0, "no mentor without a type: no Not set"


# --- filters that take several values (#139, task 2; FILTER_SEVERAL) ----------------------

SEVERAL_BODY = 'document.body.className = "cbm-filter-several";\n'

PERSON_STEPS = """
  var box = host.appendChild(tag("div"));
  var h = CBMHistory.mount(box, { key: "mentoradmin.history" });
  await h.load("/hist", true); await wait(30);
  press("Filter")[0].click();
  var kinds = group("who").querySelectorAll("input").map(function (i) { return i.type; });
  function names() { return h.filtered().map(function (l) { return l.who; }); }
  var one, two = null;
  if (MANY) {
    tick("who", "Jane Staff", true); one = [label(), names()];
    tick("who", "System — nightly clean-up", true); two = [label(), names()];
  } else { choose("who", "Jane Staff"); one = [label(), names()]; }
  await wait(900);
  out = { kinds: kinds, one: one, two: two, saved: PUTS[PUTS.length - 1].body.value.filters.values.who };
"""


def test_the_history_panels_person_takes_one_value_off_and_any_ticked_person_on():
    """Hid every line before: `personOf(ln) === ["Jane Staff", …]`. On, a line
    by any ticked person shows, the system's own job among them."""
    answers = {"/hist": {"lines": LINES, "actionHistory": True, "crmNotes": True}}
    off = _page("var MANY = false;" + PERSON_STEPS, answers=answers)
    on = _page("var MANY = true;" + PERSON_STEPS, answers=answers, extra=SEVERAL_BODY)
    assert set(off["kinds"]) == {"radio"} and set(on["kinds"]) == {"checkbox"}
    assert off["one"] == ["Filtered by: Person · 1 of 3 changes", ["Jane Staff"]], "off: as at v0.486.0"
    assert on["one"] == off["one"], "on: one ticked person shows what the one choice showed"
    assert on["two"] == ["Filtered by: Person · 2 of 3 changes", ["Jane Staff", "System"]]
    assert off["saved"] == "Jane Staff", "off: the memory holds one text, as before"
    assert on["saved"] == ["Jane Staff", "System — nightly clean-up"]


def test_a_remembered_person_loads_in_either_state():
    """A member's choice made before the change arrives as one ticked box."""
    answers = {"/hist": {"lines": LINES, "actionHistory": True, "crmNotes": True},
               "/api/portal/preferences/grid.mentoradmin.history": {"value": {"filters": {"bar": 1, "values": {"who": "Marcus Bell"}}}}}
    steps = """
      var box = host.appendChild(tag("div"));
      var h = CBMHistory.mount(box, { key: "mentoradmin.history" });
      await h.load("/hist", true); await wait(30);
      out = [label(), h.filtered().map(function (l) { return l.who; })];
    """
    off = _page(steps, answers=answers)
    on = _page(steps, answers=answers, extra=SEVERAL_BODY)
    assert off == on == ["Filtered by: Person · 1 of 3 changes", ["Marcus Bell"]]


def _roster_filters() -> str:
    return """
var mentors = [
  { n: "Ada", status: "Active", recordStatus: "Complete", mentorType: "Mentor" },
  { n: "Ben", status: "Active", recordStatus: "Incomplete", mentorType: "Member" },
  { n: "Cy", status: "Provisional", recordStatus: "Duplicate", mentorType: "Mentor" },
  { n: "Di", status: "Inactive", recordStatus: "Complete", mentorType: "" },
];
""" + cut("mentoradmin/frontend/app.js", "  function distinct(getList)", "  // A spinner over a grid or panel") \
        + cut("mentoradmin/frontend/app.js", "  var mentorTypeOptions = [];", "  // What the search reads")


def test_the_roster_record_and_type_take_one_value_off_and_any_ticked_value_on():
    off, on = both(_roster_filters(), """
mentorTypeOptions = ["Mentor", "Member", "Subject Matter Expert"];
out = { record: each(rosterFilters(), "record", ["Complete", "Incomplete", "Duplicate"], mentors, "n"),
        type: each(rosterFilters(), "type", ["Mentor", "Member", "Subject Matter Expert"], mentors, "n"),
        typeChoices: B.optionsOf(rosterFilters()[2]).map(o => o.value) };
if (MANY) {
  out.two = { record: shown(pick(rosterFilters(), "record", ["Incomplete", "Duplicate"]), mentors, "n"),
              type: shown(pick(rosterFilters(), "type", ["Member", "Subject Matter Expert"]), mentors, "n") };
  const m = B.model(rosterFilters()); mentors.forEach(r => m.passes(r)); m.swept(mentors.length);
  m.set("type", ["Member", B.NOT_SET]); out.blank = shown(m, mentors, "n");
  m.set("type", []); m.set("status", ["Active"]); m.set("record", ["Complete", "Duplicate"]); out.across = shown(m, mentors, "n");
}
""")
    for got in (off, on):
        assert got["record"] == {"Complete": ["Ada", "Di"], "Incomplete": ["Ben"], "Duplicate": ["Cy"]}
        assert got["type"] == {"Mentor": ["Ada", "Cy"], "Member": ["Ben"], "Subject Matter Expert": []}
        assert got["typeChoices"] == ["Mentor", "Member", "Subject Matter Expert"], "every type the CRM has is still offered"
    assert on["two"] == {"record": ["Ben", "Cy"], "type": ["Ben"]}
    assert on["blank"] == ["Ben", "Di"], '"Not set" joins the same "any of these"'
    assert on["across"] == ["Ada"], "each filter must still pass"


def _mentor_filters() -> str:
    return """
var reviewMentors = [], mentorGrid = null;
function mentorHasCapacity(m) { return !!m.room; }
const roster = [{ n: "Ada", mentorType: ["Mentor"], room: true }, { n: "Ben", mentorType: ["Mentor", "Co-Mentor"] },
                { n: "Cy", mentorType: "Member", room: true }, { n: "Di", mentorType: [] }, { n: "Ed", mentorType: null }];
""" + re.search(r"  function mentorTypes\(m\) \{.*?\n  \}\n", ASSIGN, re.S).group(0) \
        + cut("assignments/frontend/app.js", '  var MENTOR_START_STATUS = ["Active"];', "  // The choices come from the roster once it has loaded")


def test_available_mentors_type_takes_one_value_off_and_any_ticked_type_on():
    """Named in the plan as hiding every row: Type had a test of its own
    until v0.485.0 declared it by `field`. By `field` the mark is the whole
    change, and "Not set" is still offered while a mentor has no type."""
    off, on = both(_mentor_filters(), """
const old = (m, type) => mentorTypes(m).indexOf(type) >= 0;        // the test before v0.485.0
function fresh() { const m = B.model(mentorFilters()); m.showEverything(); roster.forEach(r => m.passes(r)); m.swept(roster.length); return m; }
out = { same: ["Mentor", "Co-Mentor", "Member"].map(t => { const m = fresh(); m.set("type", one(t));
          return JSON.stringify(shown(m, roster, "n")) === JSON.stringify(roster.filter(r => old(r, t)).map(r => r.n)); }) };
let m = fresh(); out.choices = B.choicesOf(m.filter("type"), m.get("type")).map(o => o.label);
m.set("type", one(B.NOT_SET)); out.blank = shown(m, roster, "n");
m = fresh(); m.set("capacity", "yes"); out.capacity = [m.get("capacity"), shown(m, roster, "n")];
if (MANY) {
  m = fresh(); m.set("type", ["Co-Mentor", "Member"]); out.two = shown(m, roster, "n");
  m.set("type", ["Member", B.NOT_SET]); out.withBlank = shown(m, roster, "n");
}
""")
    for got in (off, on):
        assert got["same"] == [True, True, True], "every type shows the mentors it showed before"
        assert got["choices"] == ["Not set"], "the page sets the real choices; Not set is the toolbar's"
        assert got["blank"] == ["Di", "Ed"]
        assert got["capacity"] == ["yes", ["Ada", "Cy"]], "Has capacity keeps one value"
    assert on["two"] == ["Ben", "Cy"]
    assert on["withBlank"] == ["Cy", "Di", "Ed"]
