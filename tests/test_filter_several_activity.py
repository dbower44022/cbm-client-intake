"""The activity page's Person filter takes several people (#139, ruling FM4;
``prds/139-filter-multi-select-plan.md``, task 6), behind ``FILTER_SEVERAL``.

The page is run under node through the real ``CBMGridBar``, ``CBMGrid`` and
``CBMHistory``, against a stand-in server that answers ``/activity/api/changes``
by the people the request names, as the real one does. The server's own half
is in ``tests/test_activity_page.py``. With the setting off, the page's other
tests (``tests/test_grid_history_group.py``) run unchanged."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.test_grid_toolbar import BAR_JS, DROP_JS, GRID_JS, MORE_DOM, SEVERAL
from tests.test_home_header_options import DOM

ROOT = Path(__file__).resolve().parent.parent
HISTORY_JS = ROOT / "frontend" / "shared" / "history.js"
CSVSAFE_JS = ROOT / "frontend" / "shared" / "csvsafe.js"
ACTIVITY_JS = ROOT / "activity" / "frontend" / "app.js"

JANE, MARCUS, SYSTEM = "6a2b8368418e43c77", "6a2b8368418e43c78", "__system__"
PEOPLE = [{"id": SYSTEM, "name": "System (the application's own jobs)", "active": True},
          {"id": JANE, "name": "Jane Staff", "active": True},
          {"id": MARCUS, "name": "Marcus Bell", "active": False},
          {"id": "6a2b8368418e43c79", "name": "Ines Duarte", "active": True}]
LINES = [
    {"at": "2026-12-12T15:00:00Z", "who": "Jane Staff", "job": None, "where": "Mentor Administration",
     "what": "Saved the record: Mentor Status", "kind": "Record Edit", "valuesRecorded": True,
     "changes": [{"field": "Mentor Status", "from": "Provisional", "hasFrom": True, "to": "Active"}],
     "record": "Mentor Profile: Ana Diaz"},
    {"at": "2026-12-11T15:00:00Z", "who": "System", "job": "nightly clean-up", "where": "The application",
     "what": "Assigned the login", "kind": "Assignment", "changes": [], "record": "Contact: Ana Diaz"},
    {"at": "2026-12-10T15:00:00Z", "who": "Marcus Bell", "job": None, "where": "In the CRM directly",
     "what": "Created the record", "kind": "Created", "changes": [], "record": "Company: Diaz Bakery"},
    {"at": "2026-12-09T15:00:00Z", "who": "Jane Staff", "job": None, "where": "Client Administration",
     "what": "Assigned a mentor", "kind": "Assignment", "changes": [], "record": "Engagement: Diaz Bakery"},
    {"at": "2026-12-08T15:00:00Z", "who": "Ines Duarte", "job": None, "where": "Event Administration",
     "what": "Saved the record", "kind": "Record Edit", "changes": [], "record": "Event: Winter workshop"},
]
PREF = "/api/portal/preferences/grid.activity"

#: A server that answers by the people asked, a fixed clock, and a download kept as text.
SERVER = """
var ASKED = [], BLOBS = [], TRUNCATED = false;
var LINES = %s, WHO = %s;
(function () {
  var inner = window.fetch;
  window.fetch = function (url, opts) {
    if (String(url).indexOf("/activity/api/changes?") !== 0) return inner(url, opts);
    ASKED.push(url);
    var people = [];
    String(url).split("?")[1].split("&").forEach(function (kv) {
      var p = kv.split("="); if (p[0] === "person") people.push(WHO[decodeURIComponent(p[1])]); });
    var lines = LINES.filter(function (ln) { return !people.length || people.indexOf(ln.who) >= 0; });
    return Promise.resolve({ ok: true, status: 200, json: function () {
      return Promise.resolve({ lines: lines, actionHistory: true, crmNotes: true, truncated: TRUNCATED }); } });
  };
})();
globalThis.Blob = function (parts) { BLOBS.push(parts.join("")); };
URL.createObjectURL = function () { return "blob:x"; }; URL.revokeObjectURL = function () {};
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
function people() { return group("person").querySelectorAll("input").map(function (i) { return i.type + ":" + i.value + ":" + !!i.checked; }); }
function words() { return group("person").querySelectorAll("label").map(function (l) { return l.textContent; }); }
function asked() { return ASKED.slice(); }
function whos() { return document.getElementById("results").querySelectorAll("tbody")[0].rows.map(function (r) { return r.cells[1].textContent; }); }
function notices() { return byClass("cbm-hist__notice").map(function (n) { return n.textContent; }); }
""" % (json.dumps(LINES), json.dumps({SYSTEM: "System", JANE: "Jane Staff", MARCUS: "Marcus Bell",
                                      "6a2b8368418e43c79": "Ines Duarte"}))

THE_PAGE = """
["results", "whoName", "pageView", "msgView", "msgText", "logoutBtn"].forEach(function (id) {
  var n = host.appendChild(tag(id === "logoutBtn" ? "button" : "div")); n.setAttribute("id", id); });
"""

WEEK = "since=2026-12-07%2005%3A00%3A00&until=2026-12-15%2005%3A00%3A00"
BASE = "/activity/api/changes?"


def _page(steps: str, on: bool, remembered=None, address: str = ""):
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    answers = {"/activity/api/session": {"userName": "pat", "name": "Pat Rivera", "isAdmin": True},
               "/activity/api/people": {"people": PEOPLE}}
    if remembered is not None:
        answers[PREF] = {"value": {"sort": [], "widths": {}, "filters": {"bar": 1, "values": remembered}}}
    script = (DOM + MORE_DOM + "ANSWERS = " + json.dumps(answers) + ";\n"
              + "document.body.className = " + json.dumps(SEVERAL if on else "") + ";\n" + SERVER
              + (f"window.location = {{ search: {json.dumps(address)}, pathname: '/activity/' }};\n" if address else "")
              + DROP_JS.read_text() + "\n" + BAR_JS.read_text() + "\n" + GRID_JS.read_text() + "\n"
              + CSVSAFE_JS.read_text() + "\n" + HISTORY_JS.read_text() + "\n" + THE_PAGE + ACTIVITY_JS.read_text()
              + "\n(async function () { var out = null; await wait(150);\n" + steps
              + "\nconsole.log(JSON.stringify(out)); process.exit(0); })();")
    res = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=60,
                         env={"TZ": "America/New_York", "PATH": "/usr/bin:/bin:/usr/local/bin"})
    assert res.returncode == 0, res.stderr[-3000:]
    return json.loads(res.stdout.strip().splitlines()[-1])


def test_the_declaration_is_marked_and_period_says_why_it_stays_at_one_value():
    js = ACTIVITY_JS.read_text()
    assert '{ key: "person", label: "Person", kind: "several", was: "one", param: "person"' in js
    assert 'start: STARTING_PERIOD, why: "steps"' in js
    assert "CBMGridBar.listOf(params.person)" in js, "the value is never read directly"
    assert "!params.person" not in js and ".join(\",\")" not in js


# --- the setting off: everything as at v0.486.0 -------------------------------------------

def test_with_the_setting_off_person_is_one_value_and_the_request_is_what_it_was():
    out = _page("""
      press("Filter")[0].click();
      var first = { people: people(), words: words(), asked: asked(), label: label() };
      choose("person", "%s"); await wait(400);
      var one = { asked: asked(), label: label(), whos: whos(), value: panelValue() };
      choose("period", ""); await wait(400);
      var alone = asked();
      choose("person", "%s"); await wait(400);
      var system = { asked: asked(), whos: whos() };
      choose("person", ""); await wait(400);
      var none = byClass("cbm-bar__none")[0];
      await wait(900);
      out = { first: first, one: one, alone: alone, system: system, idle: [asked().length, none.hidden, none.textContent],
              saved: PUTS[PUTS.length - 1].body.value.filters.values };
      function panelValue() { return chosen("person"); }
    """ % (JANE, SYSTEM), on=False)
    assert out["first"]["people"][0] == "radio::true", 'round buttons with "Any" first, and "Any" chosen'
    assert all(p.startswith("radio:") for p in out["first"]["people"])
    assert out["first"]["words"] == ["Any", "System (the application's own jobs)", "Jane Staff",
                                     "Marcus Bell (no longer active)", "Ines Duarte"]
    assert out["first"]["asked"] == [BASE + WEEK] and out["first"]["label"] == "Filtered by: Period · 5 changes"
    assert out["one"]["asked"][-1] == f"{BASE}person={JANE}&{WEEK}", "the request it always was, character for character"
    assert out["one"]["label"] == "Filtered by: Person, Period · 2 changes"
    assert out["one"]["whos"] == ["Jane Staff", "Jane Staff"] and out["one"]["value"] == JANE
    assert out["alone"][-1] == f"{BASE}person={JANE}"
    assert out["system"]["asked"][-1] == f"{BASE}person={SYSTEM}" and out["system"]["whos"] == ["System — nightly clean-up"]
    assert out["idle"][0] == 4 and out["idle"][1] is False and "Choose a person or a period." in out["idle"][2]
    assert out["saved"]["person"] == "" and isinstance(out["saved"]["person"], str), "one text in the memory"


@pytest.mark.parametrize("remembered, value", [(JANE, JANE), ([MARCUS, JANE], MARCUS), ("", "")])
def test_with_the_setting_off_a_remembered_choice_loads_as_one_value(remembered, value):
    out = _page("""
      press("Filter")[0].click();
      out = { asked: asked(), chosen: chosen("person"), period: chosen("period") };
    """, on=False, remembered={"person": remembered, "period": "7", "kind": []})
    assert out["chosen"] == value and out["period"] == "7"
    assert out["asked"] == [BASE + (f"person={value}&" if value else "") + WEEK]


# --- the setting on: any of the ticked people ------------------------------------------------

def test_with_the_setting_on_two_people_show_what_either_changed():
    out = _page("""
      press("Filter")[0].click();
      var first = { people: people(), words: words(), asked: asked() };
      tick("person", "%(jane)s", true); await wait(400);
      var one = { asked: asked(), label: label(), whos: whos() };
      tick("person", "%(system)s", true); await wait(400);
      var two = { asked: asked(), label: label(), whos: whos(), people: people() };
      choose("period", ""); await wait(400);
      var alone = { asked: asked(), label: label(), whos: whos() };
      tick("person", "%(jane)s", false); await wait(400);
      var back = { asked: asked(), whos: whos() };
      tick("person", "%(system)s", false); await wait(400);
      var none = byClass("cbm-bar__none")[0];
      var idle = [asked().length, none.hidden, none.textContent];
      await wait(900);
      out = { first: first, one: one, two: two, alone: alone, back: back, idle: idle,
              saved: PUTS[PUTS.length - 1].body.value.filters.values };
    """ % {"jane": JANE, "system": SYSTEM}, on=True)
    assert all(p.startswith("checkbox:") and p.endswith(":false") for p in out["first"]["people"]), "tick boxes, none ticked"
    assert out["first"]["words"] == ["System (the application's own jobs)", "Jane Staff",
                                     "Marcus Bell (no longer active)", "Ines Duarte"], 'no "Any" row'
    assert out["first"]["asked"] == [BASE + WEEK]
    # One tick asks what the single choice asked.
    assert out["one"]["asked"][-1] == f"{BASE}person={JANE}&{WEEK}"
    assert out["one"]["whos"] == ["Jane Staff", "Jane Staff"]
    # Two ticks: the name repeated, never joined by a comma; the lines of either, the system sign-in among them.
    assert out["two"]["asked"][-1] in (f"{BASE}person={JANE}&person={SYSTEM}&{WEEK}", f"{BASE}person={SYSTEM}&person={JANE}&{WEEK}")
    assert "%2C" not in out["two"]["asked"][-1] and "," not in out["two"]["asked"][-1]
    assert out["two"]["whos"] == ["Jane Staff", "System — nightly clean-up", "Jane Staff"]
    assert out["two"]["label"] == "Filtered by: Person, Period · 3 changes", "the count is the rows"
    # A person, or both dates: any ticked person is enough with no period.
    assert out["alone"]["asked"][-1].split("?")[1].split("&") in ([f"person={JANE}", f"person={SYSTEM}"], [f"person={SYSTEM}", f"person={JANE}"])
    assert out["alone"]["label"] == "Filtered by: Person · 3 changes"
    assert out["back"]["asked"][-1] == f"{BASE}person={SYSTEM}" and out["back"]["whos"] == ["System — nightly clean-up"]
    # Nobody ticked and no period: the server would refuse, so it is not asked, and the page says what to do.
    assert out["idle"][0] == len(out["back"]["asked"]) and out["idle"][1] is False
    assert "Choose a person or a period." in out["idle"][2]
    assert out["saved"]["person"] == [], "a list in the memory"


def test_with_the_setting_on_every_person_ticked_is_no_filter():
    out = _page("""
      press("Filter")[0].click();
      %s
      await wait(400);
      var all = { last: asked()[asked().length - 1], label: label(), rows: whos().length };
      choose("period", ""); await wait(400);
      var none = byClass("cbm-bar__none")[0];
      out = { all: all, idle: [asked()[asked().length - 1], none.hidden, none.textContent] };
    """ % "".join(f'tick("person", "{p["id"]}", true);' for p in PEOPLE), on=True)
    assert out["all"]["last"] == BASE + WEEK and out["all"]["label"] == "Filtered by: Period · 5 changes"
    # Everybody with no period is the list too long to show: not asked.
    assert out["idle"][0] == BASE + WEEK and out["idle"][1] is False and "Choose a person or a period." in out["idle"][2]


@pytest.mark.parametrize("remembered, ticked", [(JANE, [JANE]), ([MARCUS, JANE], [MARCUS, JANE])])
def test_with_the_setting_on_a_remembered_choice_arrives_ticked(remembered, ticked):
    out = _page("""
      press("Filter")[0].click();
      out = { asked: asked(), people: people(), whos: whos() };
    """, on=True, remembered={"person": remembered, "period": "7", "kind": []})
    assert sorted(p.split(":")[1] for p in out["people"] if p.endswith(":true")) == sorted(ticked)
    asked = out["asked"][0].split("?")[1].split("&")
    assert sorted(a for a in asked if a.startswith("person=")) == sorted(f"person={t}" for t in ticked)
    assert set(out["whos"]) == {{JANE: "Jane Staff", MARCUS: "Marcus Bell"}[t] for t in ticked}


def test_an_address_that_names_one_person_or_repeats_the_name():
    one = _page('out = asked();', on=True, address=f"?person={JANE}&period=30")
    assert one == [f"{BASE}person={JANE}&since=2026-11-14%2005%3A00%3A00&until=2026-12-15%2005%3A00%3A00"]
    two = _page('out = { asked: asked(), whos: whos() };', on=True, address=f"?person={JANE}&person={SYSTEM}")
    parts = two["asked"][0].split("?")[1].split("&")
    assert sorted(parts[:2]) == sorted([f"person={JANE}", f"person={SYSTEM}"]), "a repeated name is read as a list"
    assert "&".join(parts[2:]) == WEEK, "a filter the address does not name is at its start"
    assert set(two["whos"]) == {"Jane Staff", "System — nightly clean-up"}
    off = _page('out = asked();', on=False, address=f"?person={JANE}&person={SYSTEM}")
    assert off == [f"{BASE}person={JANE}&{WEEK}"], "with the setting off a repeated name is its first value"


# --- the limit in words, and the download ------------------------------------------------------

def test_the_limit_of_lines_is_said_in_words_with_several_people_ticked():
    out = _page("""
      TRUNCATED = true;
      press("Filter")[0].click();
      tick("person", "%s", true); tick("person", "%s", true); await wait(400);
      out = notices();
    """ % (JANE, MARCUS), on=True)
    assert out == ["Only the most recent changes are listed. Choose a shorter period to see older ones."]


def test_the_download_holds_the_lines_shown():
    out = _page("""
      press("Filter")[0].click();
      tick("person", "%s", true); tick("person", "%s", true); await wait(400);
      press("Export CSV")[0].click();
      var both = { whos: whos(), csv: BLOBS[BLOBS.length - 1] };
      tick("kind", "Assignment", true); await wait(400);
      press("Export CSV")[0].click();
      out = { both: both, kind: { whos: whos(), csv: BLOBS[BLOBS.length - 1] }, told: TOLD.length };
    """ % (JANE, MARCUS), on=True)

    def rows(csv):
        return [r.split(",")[1] for r in csv.lstrip("﻿").strip().split("\r\n")[1:]]

    assert out["both"]["whos"] == ["Jane Staff", "Marcus Bell", "Jane Staff"]
    assert rows(out["both"]["csv"]) == out["both"]["whos"], "one row for each line on the screen, in its order"
    assert "Ines Duarte" not in out["both"]["csv"] and "System" not in out["both"]["csv"]
    assert out["kind"]["whos"] == ["Jane Staff"] and rows(out["kind"]["csv"]) == ["Jane Staff"]
