"""Filters that take several values, task 3 "server-small" (#139, rulings FM1
to FM4; ``prds/139-filter-multi-select-plan.md``): a list's members (Reachable
by, Brought in by), System Settings (Read by on the Settings tab, Setting on
Settings history) and the email templates (Category). Template set keeps one
value, as do System Settings' three Yes or No filters.

For each server route: two values return the rows fitting either, one value
returns what it did, "None of these" or "Not set" joins the others as "or",
and a value the server refused is still refused. For each page: with the
setting ``FILTER_SEVERAL`` off the filter holds one text, the request is what
it was at v0.486.0 and a remembered choice loads unchanged; with it on the
values travel as a repeated name.
"""

from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from comms import template_editor
from core.config import Settings
from core.grid_filters import NOT_SET
from tests.test_campaign_list_screens import _people
from tests.test_campaign_lists import API, Both, ListCrm, _client, _lead, _new, match
from tests.test_grid_toolbar import SEVERAL_ON, _pure

ROOT = Path(__file__).resolve().parent.parent
MEMBERS_JS = (ROOT / "campaigns/frontend/list-members.js").read_text()
SETUP_JS = (ROOT / "setup/frontend/app.js").read_text()
TEMPLATES_JS = (ROOT / "frontend/shared/template-editor.js").read_text()


def _between(text: str, start: str, end: str) -> str:
    at = text.index(start)
    return text[at:text.index(end, at)]


def _js(on: bool, script: str):
    """The shared toolbar's pure part under node, the setting on or off."""
    return _pure((SEVERAL_ON if on else "") + script)


def _declared(text: str) -> dict[str, tuple[str, bool, str]]:
    """key -> (kind, marked `was: "one"`, why) for every filter declared in ``text``."""
    out = {}
    for line in text.splitlines():
        m = re.search(r'\{ key: "(\w+)", label: "[^"]+", kind: "(\w+)"', line)
        if m:
            why = re.search(r'why: "([\w-]+)"', line)
            out[m.group(1)] = (m.group(2), 'kind: "several", was: "one"' in line, why.group(1) if why else "")
    return out


# --- the declarations ------------------------------------------------------------------

def test_each_filter_is_marked_or_says_why_it_keeps_one_value():
    members = _declared(_between(MEMBERS_JS, "  var MEMBER_FILTERS = [", "  var EMPTY_WORDS"))
    assert members == {"channel": ("several", True, ""), "group": ("several", True, "")}
    settings = _declared(_between(SETUP_JS, "  var SETTINGS_FILTERS = [", "  var SOURCE_WORDS"))
    assert settings == {"overridden": ("one", False, "yes-no"), "overrideKind": ("several", False, ""),
                        "restart": ("one", False, "yes-no"), "component": ("several", True, ""),
                        "readonly": ("one", False, "yes-no")}
    history = _declared(_between(SETUP_JS, "  var HISTORY_FILTERS = [", "  function ensureHistoryGrid"))
    assert history == {"setting": ("several", True, ""), "when": ("steps", False, "")}
    templates = _declared(_between(TEMPLATES_JS, "  var TEMPLATE_FILTERS = [", "  function query(offset)"))
    assert templates == {"set": ("one", False, "one-choice"), "category": ("several", True, "")}
    # No page joins a list by hand or reads a marked filter's value as one text.
    for js in (MEMBERS_JS, TEMPLATES_JS):
        assert "new URLSearchParams(grid.bar.params())" not in js
    assert "encodeURIComponent(p.channel)" not in MEMBERS_JS and "encodeURIComponent(query[k])" not in SETUP_JS


# --- a list's members: the server ---------------------------------------------------------

def _counted(monkeypatch):
    crm = ListCrm()
    everywhere, card_only, nobody = _people(crm)
    keys = [f"contact:{everywhere['id']}", f"lead:{card_only['id']}", f"contact:{nobody['id']}"]
    client = _client(monkeypatch, crm, Both())
    sid = _new(client, "Picked", "static")
    client.post(f"{API}/{sid}/add-people", json={"keys": keys})
    return client, sid, keys


def _keys(client, sid, query):
    resp = client.get(f"{API}/{sid}/members?{query}")
    assert resp.status_code == 200, resp.text
    return sorted(m["key"] for m in resp.json()["members"])


def test_reachable_by_two_values_returns_the_members_either_reaches(monkeypatch):
    client, sid, keys = _counted(monkeypatch)
    client.post(f"{API}/{sid}/refresh")   # reach: etp, p, and nobody
    # One value returns what it did.
    assert _keys(client, sid, "channel=email") == [keys[0]]
    assert _keys(client, sid, "channel=text") == [keys[0]]
    assert _keys(client, sid, "channel=postcard") == sorted(keys[:2])
    assert _keys(client, sid, "channel=none") == [keys[2]]
    assert _keys(client, sid, "channel=") == sorted(keys), "a blank value is no filter, as before"
    # Two values: the members either one reaches, each member once.
    assert _keys(client, sid, "channel=email&channel=postcard") == sorted(keys[:2])
    assert _keys(client, sid, "channel=text&channel=email") == [keys[0]]
    # "None of these" joins the others as "or".
    assert _keys(client, sid, "channel=email&channel=none") == sorted([keys[0], keys[2]])
    assert _keys(client, sid, "channel=postcard&channel=none") == sorted(keys)
    both = client.get(f"{API}/{sid}/members?channel=email&channel=none").json()
    assert (both["total"], both["all"]) == (2, 3), "the count is of what the two values leave, beside the whole list"
    # The same value twice is that value once.
    assert _keys(client, sid, "channel=none&channel=none") == [keys[2]]


def test_reachable_by_still_refuses_an_unknown_value_alone_or_among_others(monkeypatch):
    client, sid, _keys_ = _counted(monkeypatch)
    client.post(f"{API}/{sid}/refresh")
    for query in ("channel=fax", "channel=email&channel=fax", "channel=fax&channel=none"):
        resp = client.get(f"{API}/{sid}/members?{query}")
        assert resp.status_code == 400 and resp.json()["detail"] == "Filter by email, text, postcard or none.", query


def test_reachable_by_leaves_out_a_member_not_counted_yet_whatever_is_asked(monkeypatch):
    client, sid, keys = _counted(monkeypatch)   # never refreshed: every reach is unknown
    for query in ("channel=email", "channel=email&channel=none", "channel=email&channel=text&channel=postcard&channel=none"):
        got = client.get(f"{API}/{sid}/members?{query}").json()
        assert (got["total"], got["all"], got["uncounted"]) == (0, 3, 3), query


def test_brought_in_by_two_groups_returns_the_members_of_either(monkeypatch):
    crm = ListCrm()
    acme = _lead(crm, "Acme", industry="Manufacturing")
    bakery = _lead(crm, "Bakery", industry="Retail Trade")
    client = _client(monkeypatch, crm, Both())
    lid = _new(client, "Two groups", "dynamic", include=[
        match("lead", ("industry", "in", ["Manufacturing"])), match("lead", ("industry", "in", ["Retail Trade"]))])
    client.post(f"{API}/{lid}/run")

    def ids(query):
        resp = client.get(f"{API}/{lid}/members?{query}")
        assert resp.status_code == 200, resp.text
        return sorted(m["id"] for m in resp.json()["members"])
    assert ids("group=1") == [acme["id"]] and ids("group=2") == [bakery["id"]], "one value returns what it did"
    assert ids("group=1&group=2") == sorted([acme["id"], bakery["id"]])
    assert ids("group=2&group=7") == [bakery["id"]], "a group the list does not have brings nobody, as before"
    assert ids("group=7") == []
    assert ids("group=0") == sorted([acme["id"], bakery["id"]]), "0 is no filter, as before"
    assert ids("group=0&group=2") == [bakery["id"]]
    # A value that is not a number was refused before and still is.
    assert client.get(f"{API}/{lid}/members?group=two").status_code == 422
    assert client.get(f"{API}/{lid}/members?group=1&group=two").status_code == 422
    # Both filters together narrow as before: any group ticked AND any channel ticked.
    client.post(f"{API}/{lid}/refresh")
    assert ids("group=1&group=2&channel=postcard&channel=none") == sorted([acme["id"], bakery["id"]])
    assert ids("group=1&channel=email&channel=text") == []


# --- a list's members: the page ------------------------------------------------------------

#: The members page's request as it was built at v0.486.0, for comparison.
OLD_MEMBERS_PATH = r"""
function oldPath(offset) {
  var p = grid.bar.params(), q = grid.bar.view().search, sort = grid.sortParam();
  return listPath("/members") + "?detail=true&offset=" + offset + "&limit=" + st.limit +
    (q ? "&q=" + encodeURIComponent(q) : "") + (sort ? "&sort=" + encodeURIComponent(sort) : "") +
    (p.channel ? "&channel=" + encodeURIComponent(p.channel) : "") + (p.group ? "&group=" + encodeURIComponent(p.group) : "");
}
"""


def _members_page(on: bool, steps: str, remembered=None):
    block = _between(MEMBERS_JS, "  function includeGroups()", "  var EMPTY_WORDS")
    path = _between(MEMBERS_JS, "  function membersPath(offset) {", "  // The server reads a batch at a time")
    return _js(on, f"""
      var CBMGridBar = B, SORT = "";
      var st = {{ limit: 100, detail: {{ sentences: {{ include: ["Leads in Lakewood", "Opted in, 2026", "Workshop"] }} }} }};
      function isDynamic() {{ return true; }}
      function own() {{ return null; }}          // the switch "Campaign list query" is off
      function listPath(suffix) {{ return "/lists/L1" + (suffix || ""); }}
      {block}
      const m = B.model(MEMBER_FILTERS);
      m.fromMemory({json.dumps(remembered)});
      var grid = {{ sortParam: function () {{ return SORT; }},
                   bar: {{ params: function () {{ return m.params(); }}, get: function (k) {{ return m.get(k); }},
                          view: function () {{ return {{ search: m.search().trim() }}; }} }} }};
      {path}
      {OLD_MEMBERS_PATH}
      function same(a, b) {{ return new URLSearchParams(a.split("?")[1]).toString() === new URLSearchParams(b.split("?")[1]).toString(); }}
      var out = null;
      {steps}
      console.log(JSON.stringify(out));
    """)


def test_the_members_page_with_the_setting_off_asks_what_it_asked():
    steps = """
      var got = [];
      function note() { got.push([membersPath(0), same(membersPath(0), oldPath(0)), same(membersPath(200), oldPath(200))]); }
      note();
      m.set("channel", "email"); note();
      m.set("group", "2"); note();
      m.search("pat doe & co"); SORT = "name:asc,type:desc"; note();
      m.set("channel", "none"); m.set("group", ""); note();
      out = { got: got, values: m.values(), kinds: MEMBER_FILTERS.map(function (f) { return typeof m.get(f.key); }) };
    """
    out = _members_page(False, steps)
    assert all(row[1] and row[2] for row in out["got"]), "the same names and values as at v0.486.0"
    assert [row[0] for row in out["got"]] == [
        "/lists/L1/members?detail=true&offset=0&limit=100",
        "/lists/L1/members?detail=true&offset=0&limit=100&channel=email",
        "/lists/L1/members?detail=true&offset=0&limit=100&channel=email&group=2",
        "/lists/L1/members?detail=true&offset=0&limit=100&q=pat+doe+%26+co&sort=name%3Aasc%2Ctype%3Adesc&channel=email&group=2",
        "/lists/L1/members?detail=true&offset=0&limit=100&q=pat+doe+%26+co&sort=name%3Aasc%2Ctype%3Adesc&channel=none",
    ]
    assert out["values"] == {"channel": "none", "group": ""} and out["kinds"] == ["string", "string"], "one text, never a list"
    # A member's remembered choice loads unchanged.
    kept = _members_page(False, "out = [m.values(), membersPath(0)];", remembered={"bar": 1, "values": {"channel": "postcard", "group": ""}})
    assert kept == [{"channel": "postcard", "group": ""}, "/lists/L1/members?detail=true&offset=0&limit=100&channel=postcard"]


def test_the_members_page_with_the_setting_on_repeats_the_name_for_each_value():
    steps = """
      var got = [];
      m.set("channel", ["email"]); got.push(membersPath(0));
      m.set("channel", ["email", "none"]); got.push(membersPath(100));
      m.set("group", ["1", "3"]); got.push(membersPath(0));
      m.set("channel", ["email", "text", "postcard", "none"]); got.push(membersPath(0));
      m.set("group", ["1", "2", "3"]); got.push(membersPath(0));
      m.set("channel", []); m.set("group", []); got.push(membersPath(0));
      out = got;
    """
    assert _members_page(True, steps) == [
        "/lists/L1/members?detail=true&offset=0&limit=100&channel=email",
        "/lists/L1/members?detail=true&offset=100&limit=100&channel=email&channel=none",
        "/lists/L1/members?detail=true&offset=0&limit=100&channel=email&channel=none&group=1&group=3",
        # Every box of a fixed list ticked is no filter (UI-31).
        "/lists/L1/members?detail=true&offset=0&limit=100&group=1&group=3",
        # Brought in by's choices come from the list itself, so every box ticked is still sent.
        "/lists/L1/members?detail=true&offset=0&limit=100&group=1&group=2&group=3",
        "/lists/L1/members?detail=true&offset=0&limit=100",
    ]
    # A single text remembered while the filter took one value is one ticked box.
    kept = _members_page(True, "out = [m.values(), membersPath(0)];", remembered={"bar": 1, "values": {"channel": "postcard", "group": ""}})
    assert kept == [{"channel": ["postcard"], "group": []}, "/lists/L1/members?detail=true&offset=0&limit=100&channel=postcard"]


def test_the_members_page_reads_brought_in_by_as_a_list_before_it_forgets_it():
    """The plan's truth test: ``if (grid.bar.get("group") && …)`` passed an
    empty list, so with the setting on every visit rewrote the member's
    memory. The value is read through listOf."""
    line = next(ln for ln in MEMBERS_JS.splitlines() if 'grid.bar.set("group", "", true)' in ln)
    assert 'CBMGridBar.listOf(grid.bar.get("group")).length' in line and 'if (grid.bar.get("group") &&' not in MEMBERS_JS
    assert 'CBMGridBar.listOf(grid.bar.params().channel).length > 0' in MEMBERS_JS, "the not-counted note reads the list too"
    out = _pure(f"""
      var CBMGridBar = B, got = [];
      function visit(value, search) {{
        var sets = 0, location = {{ search: search || "" }};
        var grid = {{ bar: {{ get: function () {{ return value; }}, set: function () {{ sets++; }} }} }};
        {line}
        got.push(sets);
      }}
      visit(""); visit([]); visit("2"); visit(["2"]); visit(["1", "3"]);
      visit("2", "?group=2"); visit(["1", "3"], "?group=1&group=3");
      console.log(JSON.stringify(got));
    """)
    assert out == [0, 0, 1, 1, 1, 0, 0], "nothing held: nothing written; a held group is forgotten unless the address names it"


# --- System Settings: Read by, in the browser ----------------------------------------------

def _settings_rows(on: bool, steps: str):
    block = _between(SETUP_JS, "  var YES_NO = ", "  var SOURCE_WORDS")
    return _js(on, block + """
      const m = B.model(SETTINGS_FILTERS);
      const rows = [
        { key: "a", overridden: true, override: { temporary: true }, restart: false, component: "web", editable: true },
        { key: "b", overridden: true, override: { scoped: true }, restart: true, component: "worker", editable: true },
        { key: "c", overridden: false, restart: true, component: "both", editable: false },
      ];
      const keys = () => rows.filter(r => m.passes(r)).map(r => r.key).join("");
      const got = [];
    """ + steps + "\nconsole.log(JSON.stringify(got));")


def test_read_by_shows_the_settings_of_any_ticked_value_and_one_value_as_before():
    off = _settings_rows(False, """
      got.push(keys());
      for (const v of ["web", "worker", "both"]) { m.set("component", v); got.push(keys() + ":" + JSON.stringify(m.get("component"))); }
      m.set("component", ["web", "worker"]); got.push(keys() + ":" + JSON.stringify(m.get("component")));
      m.clear(); m.fromMemory({ bar: 1, values: { component: "both", overridden: "no" } }); got.push(keys() + ":" + JSON.stringify(m.values()));
    """)
    assert off[:4] == ["abc", 'a:"web"', 'b:"worker"', 'c:"both"']
    assert off[4] == 'a:"web"', "off, a list is cut to its first value: the filter holds one text"
    assert off[5] == 'c:' + json.dumps({"overridden": "no", "overrideKind": [], "restart": "", "component": "both", "readonly": ""},
                                       separators=(",", ":")), "a remembered choice loads unchanged"
    on = _settings_rows(True, """
      got.push(keys());
      for (const v of ["web", "worker", "both"]) { m.set("component", [v]); got.push(keys()); }
      m.set("component", ["web", "worker"]); got.push(keys());
      m.set("component", ["worker", "both"]); got.push(keys() + ":" + m.names().join("+"));
      m.set("component", ["web", "worker", "both"]); got.push(keys() + ":" + m.names().join("+"));
      m.set("component", ["web", "both"]); m.set("restart", "yes"); got.push(keys());
      m.clear(); m.fromMemory({ bar: 1, values: { component: "both" } }); got.push(keys() + ":" + JSON.stringify(m.get("component")));
      // The Yes or No filters keep one value with the setting on.
      m.clear(); m.set("overridden", ["yes", "no"]); got.push(keys() + ":" + JSON.stringify(m.get("overridden")));
    """)
    assert on == ["abc", "a", "b", "c", "ab", "bc:Read by", "abc:", "c", 'c:["both"]', 'ab:"yes"']


# --- System Settings: the history's Setting, on the server ---------------------------------

def _history_app(monkeypatch):
    from tests.test_system_settings import _ADMIN, HistoryStore, _app, _authed

    class Several(HistoryStore):
        """HistoryStore, which also answers a list of settings as SettingsStore does."""

        def _match(self, key, q, since):
            if isinstance(key, str):
                return super()._match(key, q, since)
            wanted = set(key)
            return [c for c in super()._match("", q, since) if not wanted or c["key"] in wanted]

    _authed(monkeypatch, _ADMIN)
    app = _app(monkeypatch)
    store = app.state.settings_store = Several()
    store.changes[1]["key"] = "espo_dry_run"
    store.changes[3]["key"] = "espo_dry_run"
    return TestClient(app), store


def test_the_history_returns_the_changes_to_any_of_several_settings(monkeypatch):
    client, store = _history_app(monkeypatch)
    one = client.get("/setup/api/history?key=zoom_events").json()
    assert one["total"] == 10 and {h["key"] for h in one["history"]} == {"zoom_events"}
    assert store.asked[-1]["key"] == "zoom_events", "one setting is still asked for as one text"
    two = client.get("/setup/api/history?key=zoom_events&key=espo_dry_run").json()
    assert store.asked[-1]["key"] == ["zoom_events", "espo_dry_run"]
    assert two["total"] == 12 and two["allTotal"] == 40
    assert {h["key"] for h in two["history"]} == {"zoom_events", "espo_dry_run"}
    assert [h["at"] for h in two["history"]] == sorted((h["at"] for h in two["history"]), reverse=True), "newest first, still"
    # Each alone, added up, is the two together: a change belongs to one setting.
    dry = client.get("/setup/api/history?key=espo_dry_run").json()
    assert one["total"] + dry["total"] == two["total"]
    # Several settings with the search, the date and a batch.
    part = client.get("/setup/api/history?key=zoom_events&key=espo_dry_run&q=zoom&limit=4&offset=4").json()
    assert part["total"] == 10 and len(part["history"]) == 4 and part["offset"] == 4
    # Nothing asked for, or only blanks, is the whole history.
    assert client.get("/setup/api/history").json()["total"] == 40 and store.asked[-1]["key"] == ""
    assert client.get("/setup/api/history?key=").json()["total"] == 40 and store.asked[-1]["key"] == ""
    assert client.get("/setup/api/history?key=&key=zoom_events").json()["total"] == 10
    # A setting nobody changed finds nothing, alone or beside one that was changed.
    assert client.get("/setup/api/history?key=no_such_setting").json()["total"] == 0
    assert client.get("/setup/api/history?key=no_such_setting&key=espo_dry_run").json()["total"] == 2
    assert client.get(f"/setup/api/history?key={NOT_SET}").json()["total"] == 0, "the history has no blank setting"


def test_the_history_still_refuses_what_it_refused(monkeypatch):
    from tests.test_system_settings import _app, _authed

    client, _store = _history_app(monkeypatch)
    long = "k" * 65
    assert client.get(f"/setup/api/history?key={long}").status_code == 422, "a key over 64 characters, as before"
    assert client.get(f"/setup/api/history?key=zoom_events&key={long}").status_code == 422
    assert client.get("/setup/api/history?key=" + "k" * 64).status_code == 200
    assert client.get("/setup/api/history?key=zoom_events&key=espo_dry_run&limit=500").status_code == 422
    _authed(monkeypatch, None)
    assert TestClient(_app(monkeypatch)).get("/setup/api/history?key=zoom_events&key=espo_dry_run").status_code == 401


def test_the_history_query_asks_for_one_setting_or_any_of_several():
    from sqlalchemy.dialects import postgresql

    from core.settings_store import SettingsStore

    def sql(key):
        conds = SettingsStore._history_where(key)
        assert len(conds) == 1
        return str(conds[0].compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
    assert sql("zoom_events") == "app_setting_history.key = 'zoom_events'", "one text, as before"
    assert sql(["zoom_events"]) == sql("zoom_events"), "a list of one is that one"
    assert sql(["zoom_events", "espo_dry_run"]) == "app_setting_history.key IN ('zoom_events', 'espo_dry_run')"
    assert sql(["zoom_events", "", "zoom_events", "espo_dry_run"]) == sql(["zoom_events", "espo_dry_run"])
    assert SettingsStore._history_where([]) == [] and SettingsStore._history_where("") == [] and SettingsStore._history_where([""]) == []
    # The rows and their count share the conditions, with the search and the date beside the settings.
    conds = SettingsStore._history_where(["a", "b"], "zoom pat", datetime(2026, 11, 1, tzinfo=timezone.utc))
    assert len(conds) == 4


# --- System Settings: the history's Setting, on the page -----------------------------------

#: The history's request as it was built at v0.486.0, for comparison.
OLD_HISTORY_PATH = r"""
function oldPath(offset) {
  var bar = historyGrid.bar, query = bar.params();
  if (bar.view().search) query.q = bar.view().search;
  query.limit = HISTORY_BATCH;
  query.offset = offset;
  return "/history?" + Object.keys(query).map(function (k) {
    return encodeURIComponent(k) + "=" + encodeURIComponent(query[k]);
  }).join("&");
}
"""


def _history_page(on: bool, steps: str):
    filters = _between(SETUP_JS, "  var HISTORY_FILTERS = [", "  function ensureHistoryGrid")
    path = _between(SETUP_JS, "  function historyPath(offset) {", "  function historyRow(h) {")
    return _js(on, f"""
      var HISTORY_BATCH = 100;
      function settingChoices() {{
        return ["espo_dry_run", "worker_batch_size", "zoom_events"].map(function (k) {{ return {{ value: k, label: k }}; }});
      }}
      {filters}
      const m = B.model(HISTORY_FILTERS, new Date(2026, 11, 15, 12));
      var historyGrid = {{ bar: {{ params: function () {{ return m.params(); }},
        query: function () {{ return B.query.apply(null, [m.params()].concat(Array.prototype.slice.call(arguments))); }},
        view: function () {{ return {{ search: m.search().trim() }}; }} }} }};
      {path}
      {OLD_HISTORY_PATH}
      function same(a, b) {{ return new URLSearchParams(a.split("?")[1]).toString() === new URLSearchParams(b.split("?")[1]).toString(); }}
      var out = null;
      {steps}
      console.log(JSON.stringify(out));
    """)


def test_the_history_page_with_the_setting_off_asks_what_it_asked():
    out = _history_page(False, """
      var got = [];
      function note() { got.push([historyPath(0), same(historyPath(0), oldPath(0)), same(historyPath(300), oldPath(300))]); }
      note();
      m.set("setting", "zoom_events"); note();
      m.search("dry run 50%"); note();
      m.set("when", "30"); note();
      m.fromMemory({ bar: 1, values: { setting: "espo_dry_run", when: "" } }); m.search(""); note();
      out = { got: got, value: m.get("setting") };
    """)
    assert all(row[1] and row[2] for row in out["got"]), "the same names and values as at v0.486.0"
    assert [row[0] for row in out["got"]][:3] == [
        "/history?limit=100&offset=0",
        "/history?key=zoom_events&limit=100&offset=0",
        "/history?key=zoom_events&q=dry+run+50%25&limit=100&offset=0",
    ]
    assert out["got"][3][0].startswith("/history?key=zoom_events&since=2026-11-") and out["got"][3][0].endswith("&q=dry+run+50%25&limit=100&offset=0")
    assert out["got"][4][0] == "/history?key=espo_dry_run&limit=100&offset=0" and out["value"] == "espo_dry_run", (
        "a remembered choice loads unchanged")


def test_the_history_page_with_the_setting_on_repeats_key_for_each_setting():
    out = _history_page(True, """
      var got = [];
      m.set("setting", ["zoom_events"]); got.push(historyPath(0));
      m.set("setting", ["zoom_events", "espo_dry_run"]); got.push(historyPath(100));
      m.search("ada"); got.push(historyPath(0));
      m.search(""); m.set("setting", []); got.push(historyPath(0));
      m.fromMemory({ bar: 1, values: { setting: "worker_batch_size" } }); got.push(historyPath(0));
      out = got;
    """)
    assert out == [
        "/history?key=zoom_events&limit=100&offset=0",
        "/history?key=zoom_events&key=espo_dry_run&limit=100&offset=100",
        "/history?key=zoom_events&key=espo_dry_run&q=ada&limit=100&offset=0",
        "/history?limit=100&offset=0",
        "/history?key=worker_batch_size&limit=100&offset=0",
    ]


# --- the email templates: Category, on the server ------------------------------------------

class _TemplateCrm:
    def __init__(self, fields=None):
        self.calls = []
        self.fields = {"category": {}, "attachments": {}} if fields is None else fields

    async def metadata(self, key):
        return self.fields

    async def list(self, entity, **kw):
        self.calls.append(kw)
        if kw.get("select") == "id":
            return {"list": [], "total": 42}
        return {"list": [{"id": "t1", "name": "Welcome", "subject": "Hello"}], "total": 9}


def _where(category_id, **kw):
    crm = _TemplateCrm(kw.pop("fields", None))
    got = asyncio.run(template_editor.list_page(crm, category_id=category_id, settings=Settings(_env_file=None), **kw))
    return crm.calls[0].get("where"), got, crm


EQ_C1 = {"type": "equals", "attribute": "categoryId", "value": "c1"}
BLANK = {"type": "isNull", "attribute": "categoryId"}


def test_the_templates_list_asks_for_one_category_or_any_of_several():
    # One value asks the CRM what it asked: as one text, and as a list of one.
    assert _where("c1")[0] == [EQ_C1] and _where(["c1"])[0] == [EQ_C1]
    assert _where(NOT_SET)[0] == [BLANK] and _where([NOT_SET])[0] == [BLANK]
    # Two values: the templates in either.
    assert _where(["c1", "c2"])[0] == [{"type": "in", "attribute": "categoryId", "value": ["c1", "c2"]}]
    assert _where(["c1", "c2", "c1", ""])[0] == _where(["c1", "c2"])[0], "a repeat or a blank adds nothing"
    # "Not set" joins the others as "or".
    assert _where(["c1", NOT_SET])[0] == [{"type": "or", "value": [EQ_C1, BLANK]}]
    assert _where([NOT_SET, "c2", "c1"])[0] == [{"type": "or", "value": [
        {"type": "in", "attribute": "categoryId", "value": ["c2", "c1"]}, BLANK]}]
    # Nothing chosen asks the CRM nothing, and counts once.
    for nothing in ("", [], [""], None):
        where, got, crm = _where(nothing)
        assert not where and len(crm.calls) == 1 and got["allTotal"] == got["total"] == 9
    # Narrowed, the whole list is still counted beside it; the search and the set stand beside the categories.
    where, got, crm = _where(["c1", NOT_SET], q="hello", which=template_editor.SET_EVENTS)
    assert len(where) == 3 and where[1] == {"type": "or", "value": [EQ_C1, BLANK]} and where[2]["type"] == "in"
    assert got["allTotal"] == 42 and got["missing"] == [], "the missing names are said only for the whole set"
    assert _where([], which=template_editor.SET_EVENTS)[1]["missing"], "and still are, with no category chosen"
    assert _where(["c1", "c2"], which=template_editor.SET_EVENTS)[1]["missing"] == []
    # A CRM whose templates have no category is asked nothing about it, as before.
    for value in ("c1", ["c1", "c2"], ["c1", NOT_SET]):
        assert not _where(value, fields={"attachments": {}})[0]


def test_the_templates_route_reads_category_once_or_several_times(monkeypatch):
    from tests.test_template_editor import _STAFF, Crm, _app

    crm = Crm()

    def asked():
        return [w for entity, w, _size in crm.lists if entity == template_editor.ENTITY][-2 if crm.lists[-1][1] is None else -1]
    with TestClient(_app(monkeypatch, _STAFF, crm, EMAIL_TEMPLATE_EDITOR="true")) as c:
        assert c.get("/email-templates/api/templates?category=c1").status_code == 200
        assert asked() == [EQ_C1]
        assert c.get("/email-templates/api/templates?category=c1&category=c2").status_code == 200
        assert asked() == [{"type": "in", "attribute": "categoryId", "value": ["c1", "c2"]}]
        assert c.get(f"/email-templates/api/templates?category=c1&category={NOT_SET}").status_code == 200
        assert asked() == [{"type": "or", "value": [EQ_C1, BLANK]}]
        assert c.get(f"/email-templates/api/templates?category={NOT_SET}&limit=1").status_code == 200
        assert asked() == [BLANK], "the page's own question, how many templates have no category"
        n = len(crm.lists)
        assert c.get("/email-templates/api/templates?category=").status_code == 200
        assert len(crm.lists) == n + 1 and not crm.lists[-1][1], "a blank value is no filter, as before"


# --- the email templates: the page ---------------------------------------------------------

#: The templates' request as it was built at v0.486.0, for comparison.
OLD_TEMPLATES_QUERY = r"""
function oldQuery(offset) {
  var qs = new URLSearchParams(grid.bar.params());
  if (grid.bar.view().search) qs.set("q", grid.bar.view().search);
  qs.set("offset", String(offset));
  qs.set("limit", String(PAGE));
  qs.set("orderBy", state.orderBy);
  qs.set("order", state.order);
  return "/templates?" + qs.toString();
}
"""


def _templates_page(on: bool, steps: str, address: str = ""):
    filters = _between(TEMPLATES_JS, "  var TEMPLATE_FILTERS = [", "  function query(offset) {")
    query = _between(TEMPLATES_JS, "  function query(offset) {", "  // The order the server is asked for")
    return _js(on, f"""
      var PAGE = 100, NOT_SET = B.NOT_SET;
      var params = new URLSearchParams({json.dumps(address)});
      var state = {{ data: {{ has: {{ category: true }} }}, orderBy: "name", order: "asc" }};
      {filters}
      const m = B.model(TEMPLATE_FILTERS);
      m.filter("category")._options = [{{ value: "c1", label: "Client Services" }}, {{ value: "c2", label: "Events, 2027" }},
                                       {{ value: "c,3", label: "Partners" }}];
      m.setBlank("category", true);
      m.fromAddress(B.addressValues({json.dumps(address)}));
      var grid = {{ bar: {{ params: function () {{ return m.params(); }},
        query: function () {{ return B.query.apply(null, [m.params()].concat(Array.prototype.slice.call(arguments))); }},
        view: function () {{ return {{ search: m.search().trim() }}; }} }} }};
      {query}
      {OLD_TEMPLATES_QUERY}
      var out = null;
      {steps}
      console.log(JSON.stringify(out));
    """)


def test_the_templates_page_with_the_setting_off_asks_what_it_asked():
    out = _templates_page(False, """
      var got = [];
      function note() { got.push([query(0), query(0) === oldQuery(0), query(200) === oldQuery(200)]); }
      note();
      m.set("category", "c1"); note();
      m.set("set", "events"); m.search("welcome & hello"); note();
      m.set("category", NOT_SET); m.set("set", ""); m.search(""); note();
      m.set("category", "c,3"); note();
      m.fromMemory({ bar: 1, values: { set: "events", category: "c2" } }); note();
      out = { got: got, values: m.values() };
    """)
    assert all(row[1] and row[2] for row in out["got"]), "letter for letter the request of v0.486.0"
    assert [row[0] for row in out["got"]] == [
        "/templates?offset=0&limit=100&orderBy=name&order=asc",
        "/templates?category=c1&offset=0&limit=100&orderBy=name&order=asc",
        "/templates?set=events&category=c1&q=welcome+%26+hello&offset=0&limit=100&orderBy=name&order=asc",
        f"/templates?category={NOT_SET}&offset=0&limit=100&orderBy=name&order=asc",
        "/templates?category=c%2C3&offset=0&limit=100&orderBy=name&order=asc",
        "/templates?set=events&category=c2&offset=0&limit=100&orderBy=name&order=asc",
    ]
    assert out["values"] == {"set": "events", "category": "c2"}, "a remembered choice loads unchanged, as one text"


def test_the_templates_page_with_the_setting_on_repeats_category_and_keeps_template_set_at_one_value():
    out = _templates_page(True, """
      var got = [];
      m.set("category", ["c1"]); got.push(query(0));
      m.set("category", ["c1", "c,3"]); got.push(query(100));
      m.set("category", ["c2", NOT_SET]); got.push(query(0));
      m.set("category", ["c1", "c2", "c,3", NOT_SET]); got.push(query(0));
      m.set("category", ["c1"]); m.set("set", ["events", "other"]); got.push(query(0));
      m.fromMemory({ bar: 1, values: { set: "events", category: "c2" } }); got.push(query(0));
      out = { got: got, values: m.values(), names: m.names() };
    """)
    assert out["got"] == [
        "/templates?category=c1&offset=0&limit=100&orderBy=name&order=asc",
        # A value that holds a comma stays whole: one name for each value.
        "/templates?category=c1&category=c%2C3&offset=100&limit=100&orderBy=name&order=asc",
        f"/templates?category=c2&category={NOT_SET}&offset=0&limit=100&orderBy=name&order=asc",
        # Every category and "Not set" ticked is no filter (UI-31).
        "/templates?offset=0&limit=100&orderBy=name&order=asc",
        # Template set has one choice and keeps one value, the setting on or off.
        "/templates?set=events&category=c1&offset=0&limit=100&orderBy=name&order=asc",
        "/templates?set=events&category=c2&offset=0&limit=100&orderBy=name&order=asc",
    ]
    assert out["values"] == {"set": "events", "category": ["c2"]} and out["names"] == ["Template set", "Category"]


def test_event_administrations_door_still_opens_on_the_event_emails():
    for on in (False, True):
        out = _templates_page(on, "out = [m.values(), query(0), m.hasStart()];", address="?set=events")
        assert out[0]["set"] == "events" and out[2] is True, on
        assert out[1] == "/templates?set=events&offset=0&limit=100&orderBy=name&order=asc", on
