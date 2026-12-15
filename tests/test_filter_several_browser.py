"""Filters that take several values, on the pages whose grid tests belong to
another task's file (#139, task 2 of ``prds/139-filter-multi-select-plan.md``):
Marketing Management's Calls (Campaign) and its list of lists (Type), whose
other tests are in ``tests/test_grid_marketing.py``.

Each page's own declarations run on the shared toolbar's model with the
setting FILTER_SEVERAL off and on (``tests/filter_several_pages.py``)."""

from __future__ import annotations

from tests.filter_several_pages import both, cut, marks

CALLS = "campaigns/frontend/calls.js"
LISTS = "campaigns/frontend/listview.js"


def _calls() -> str:
    return cut(CALLS, "  var CALL_FILTERS = [", "  // What the search reads") + """
const calls = [{ id: 1, campaignId: "c1" }, { id: 2, campaignId: "c2" }, { id: 3, campaignId: "c3" }, { id: 4, campaignId: "c1" }];
"""


def test_calls_campaign_is_marked_and_nothing_else_changed():
    code = cut(CALLS, "  var CALL_FILTERS = [", "  // What the search reads")
    assert marks(code) == [("campaign", "several", "one", "")]
    assert 'field: "campaignId"' in code and "test:" not in code, "compared by field: the mark is the whole change"
    # The choices still come from the server's list of campaigns, and the page's address is never read.
    js = cut(CALLS, "  var CALL_FILTERS = [", "  // The shared grid") + (
        __import__("pathlib").Path(__file__).resolve().parent.parent / CALLS).read_text()
    assert 'grid.bar.setOptions("campaign", (d.campaigns || []).map(function (c) { return { value: c.id, label: c.name }; }));' in js
    assert "address: false" in js


def test_calls_campaign_takes_one_value_off_and_any_ticked_value_on():
    off, on = both(_calls(), """
out = { single: each(CALL_FILTERS, "campaign", ["c1", "c2", "c3"], calls),
        get: pick(CALL_FILTERS, "campaign", one("c1")).get("campaign"),
        memory: pick(CALL_FILTERS, "campaign", one("c1")).toMemory().values };
if (MANY) out.two = shown(pick(CALL_FILTERS, "campaign", ["c1", "c3"]), calls);
""")
    single = {"c1": [1, 4], "c2": [2], "c3": [3]}
    assert off["single"] == single, "off: each campaign shows the calls it showed at v0.486.0"
    assert on["single"] == single, "on: one ticked campaign shows what the one choice showed"
    assert (off["get"], on["get"]) == ("c1", ["c1"])
    assert off["memory"] == {"campaign": "c1"}, "off: the member's memory holds one text, as before"
    assert on["two"] == [1, 3, 4], "on: a call of any ticked campaign"


def _lists() -> str:
    return "function copyOn() { return true; }\n" + cut(LISTS, "  var LIST_FILTERS = [", "  // What the search reads") + """
const lists = [
  { id: 1, kind: "dynamic", status: "active", ccSync: true }, { id: 2, kind: "static", status: "active", ccSync: false },
  { id: 3, kind: "dynamic", status: "retired", ccSync: false }, { id: 4, kind: "static", status: "active", ccSync: true }];
"""


def test_the_list_of_lists_marks_type_and_gives_in_constant_contact_its_reason():
    code = cut(LISTS, "  var LIST_FILTERS = [", "  // What the search reads")
    assert marks(code) == [("type", "several", "one", ""), ("cc", "one", "", "yes-no"), ("status", "several", "", "")]
    assert 'start: ["Active"]' in code, "the list still opens on the active lists"


def test_the_list_of_lists_type_takes_one_value_off_and_any_ticked_value_on():
    off, on = both(_lists(), """
const open = B.model(LIST_FILTERS);
out = { start: shown(open, lists), single: {}, cc: {} };
for (const v of ["dynamic", "static"]) { const m = B.model(LIST_FILTERS); m.set("type", one(v)); out.single[v] = shown(m, lists); }
for (const v of ["yes", "no"]) { const m = B.model(LIST_FILTERS); m.set("cc", v); out.cc[v] = [m.get("cc"), shown(m, lists)]; }
if (MANY) {
  const m = B.model(LIST_FILTERS); m.set("type", ["dynamic", "static"]);
  out.both = [shown(m, lists), m.names()];
  m.showEverything(); m.set("type", ["dynamic"]); out.retired = shown(m, lists);
}
""")
    for got in (off, on):
        assert got["start"] == [1, 2, 4], "opens on the active lists"
        assert got["single"] == {"dynamic": [1], "static": [2, 4]}, "with Status at Active, as at v0.486.0"
        # In Constant Contact keeps one value in both states: a Yes or No question.
        assert got["cc"] == {"yes": ["yes", [1, 4]], "no": ["no", [2]]}
    assert on["both"] == [[1, 2, 4], ["Status"]], "both types ticked is every type: no filter (UI-31)"
    assert on["retired"] == [1, 3]
