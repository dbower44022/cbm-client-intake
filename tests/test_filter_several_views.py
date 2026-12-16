"""Three filters whose choices are views: every box ticked still filters
(#139, Doug's ruling FM5 of 12-16-26, ``prds/139-filter-multi-select-plan.md``;
``UI-STANDARDS.md`` UI-31).

UI-31 says a tick-box filter with every box ticked hides nothing. That holds
where the choices cover every row, as statuses do. On three filters the
choices are views that do not cover every row:

- My Email's Show (Unread; Awaiting your reply);
- Logins and their Contacts' Show (Differs from its Contact; Has no Contact);
- Following on Across the network (Reports I follow; Reports I support; My
  own reports).

On those three every box ticked still filters. The shared toolbar reads every
box of a FIXED list as no filter, so each of the three gives its choices by a
function, and does in its own page what the toolbar does only for a fixed
list: a value outside the list, in the address or in the memory, is dropped
(``knownAddress`` and ``dropUnknown`` in each page script).

Each page's own declaration runs on the shared toolbar's model with the
setting FILTER_SEVERAL off and on (``tests/filter_several_pages.py``), beside
the declaration as it was at v0.493.0: the same one with its choices as a
fixed list."""

from __future__ import annotations

import json
import re

import pytest

from tests.filter_several_pages import ROOT, both, cut
from tests.test_grid_toolbar import _declarations, _page_scripts

#: The three, and only these three. A fourth is a ruling of Doug's first.
VIEWS = {
    ("myemail/frontend/app.js", "show"),
    ("users/frontend/contact-links.js", "show"),
    ("reporting/frontend/app.js", "follow"),
}

KEY = re.compile(r'key: "(\w+)"')
#: A list given by a function that only hands back a fixed list.
FUNCTION_OVER_A_FIXED_LIST = re.compile(r"options: function \(\) \{ return [A-Z_]+; \}")


def _marked_declarations():
    marked, by_function = set(), set()
    for path in _page_scripts():
        text = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(ROOT).as_posix()
        for spec in _declarations(text):
            named = KEY.search(spec)
            key = named.group(1) if named else spec[:40]
            if re.search(r"\bviews: true\b", spec):
                marked.add((rel, key))
            if FUNCTION_OVER_A_FIXED_LIST.search(spec):
                by_function.add((rel, key))
    return marked, by_function


def test_only_these_three_filters_still_filter_with_every_box_ticked():
    """The exception is pinned: a fourth filter marked `views: true`, or a
    fourth whose fixed choices are wrapped in a function, fails here, so
    adding one is a deliberate act (a ruling, then this list). Leads'
    Assigned to is not one of them: its list is not the whole of who a lead
    may be assigned to, and its function is named (`assignedChoices`)."""
    marked, by_function = _marked_declarations()
    assert marked == VIEWS
    assert by_function == VIEWS, "the mark and the mechanism go together"


# --- the three pages' declarations, with rows ----------------------------------------

#: What every run has beside the page's code: `NOW`, the page's filters;
#: `THEN`, the same with the marked filter's choices as the fixed list it was
#: at v0.493.0; `KEY`, `NOUN`, `rows`, `known`.
HARNESS = r"""
var window = { location: { search: "" } };
function specs(list, fixed) {
  return list.map(f => Object.assign({}, f, fixed && f.views ? { options: f.options() } : {}));
}
function now() { return B.model(specs(NOW, false)); }
function then() { return B.model(specs(NOW, true)); }
function state(m) {
  return { value: m.get(KEY), shown: shown(m, rows), names: m.names(), memory: m.toMemory().values[KEY],
           atStart: m.atStart() };
}
function line(m) {
  return B.countLine({ shown: shown(m, rows).length, total: rows.length, noun: NOUN, names: m.names() });
}
// The page's own cleaning, on a model: what `bar.ready.then(dropUnknown)` does.
function clean(m) { dropUnknown({ get: k => m.get(k), set: (k, v) => m.set(k, v) }, KEY, known); return m; }
function fromMemory(m, value, page) {
  const values = {}; values[KEY] = value;
  m.fromMemory({ bar: 1, values: values });
  return page ? clean(m) : m;
}
function fromAddress(m, search, page) {
  window.location.search = search;
  const took = m.fromAddress(page ? knownAddress(KEY, known) : B.addressValues(search));
  return [took, state(m)];
}
"""

MAIL = """
const KEY = "show", NOUN = "conversation|conversations", ALL = ["unread", "awaiting"];
const rows = [{ id: 1, unread: true }, { id: 2, awaitingReply: true }, { id: 3 }, { id: 4, unread: true, awaitingReply: true },
              { id: 5 }, { id: 6 }];
""" + cut("myemail/frontend/app.js", "  var SHOW_VIEWS = [", "  // The rows carry markers") + """
const NOW = INBOX_FILTERS, known = showKnown;
"""

LINKS = """
const KEY = "show", NOUN = "login|logins", ALL = ["differs", "unlinked"];
const rows = [
  { id: 1, state: "linked", differences: [{ label: "Phone" }] }, { id: 2, state: "linked", differences: [] },
  { id: 3, state: "to_link", differences: [] }, { id: 4, state: "unlinkable", differences: [{ label: "Name" }] },
  { id: 5, state: "linked", differences: [] }];
""" + cut("users/frontend/contact-links.js", "  var SHOW_VIEWS = [", "  function rowText(r)") + """
const NOW = LINK_FILTERS, known = showKnown;
"""

NETWORK = """
const KEY = "follow", NOUN = "report|reports", ALL = ["following", "supporting", "mine"];
var CLOSED = ["fixed", "declined"];
function closed(r) { return CLOSED.indexOf(r.status) >= 0; }
const rows = [
  { id: "n1", kind: "problem", status: "confirmed", following: true },
  { id: "n2", kind: "idea", status: "fixed", supporting: true, following: true },
  { id: "n3", kind: "problem", status: "scheduled", yours: true },
  { id: "n4", kind: "idea", status: "planned" }, { id: "n5", kind: "idea", status: "new" }];
function mineRows() { return []; }
function netRows() { return rows; }
function canFollow() { return true; }
""" + cut("reporting/frontend/app.js", "  var KIND_OPTIONS", "  var specs = {};") + """
const NOW = NETWORK_FILTERS, known = followKnown;
"""

#: page -> (code, the filter's label, {choice: the rows it shows alone},
#:          the rows every box ticked shows, the count line then)
PAGES = {
    "My Email": (MAIL, "Show", {"unread": [1, 4], "awaiting": [2, 4]}, [1, 2, 4],
                 "Filtered by: Show · 3 of 6 conversations"),
    "Logins and their Contacts": (LINKS, "Show", {"differs": [1, 4], "unlinked": [3, 4]}, [1, 3, 4],
                                  "Filtered by: Show · 3 of 5 logins"),
    "Across the network": (NETWORK, "Following", {"following": ["n1", "n2"], "supporting": ["n2"], "mine": ["n3"]},
                           ["n1", "n2", "n3"], "Filtered by: Following · 3 of 5 reports"),
}

EVERY_BOX = """
out = { single: each(NOW, KEY, ALL, rows) };
if (MANY) {
  const m = now(); m.set(KEY, ALL);
  out.every = { value: m.get(KEY), shown: shown(m, rows), names: m.names(), line: line(m), atStart: m.atStart(),
                active: B.isActive(m.filter(KEY), m.get(KEY)) };
  // A reload: what was saved comes back through the memory and the page's cleaning.
  const back = fromMemory(now(), m.toMemory().values[KEY], true);
  out.reload = { value: back.get(KEY), shown: shown(back, rows), line: line(back) };
  // Clear, then nothing ticked: no filter.
  m.set(KEY, []); out.none = { shown: shown(m, rows).length, names: m.names(), line: line(m) };
  // Show everything unticks the boxes: every row, and no filter.
  m.set(KEY, ALL); m.showEverything(); out.everything = { value: m.get(KEY), shown: shown(m, rows).length, names: m.names() };
  // One tick alone, drawn from the memory as a member's older choice arrives.
  out.oneTick = {};
  for (const v of ALL) { const o = fromMemory(now(), v, true); out.oneTick[v] = [o.get(KEY), shown(o, rows)]; }
}
"""


@pytest.mark.parametrize("page", list(PAGES))
def test_every_box_ticked_still_filters(page):
    """Doug's example: an inbox of 100, 10 unread, 5 awaiting a reply, 2 both;
    both boxes ticked shows the 13, not the 100. Here: only the rows that fit
    a ticked choice, "Filtered by" with the count, and the ticks back after a
    reload."""
    code, label, single, fits, words = PAGES[page]
    off, on = both(HARNESS + code, EVERY_BOX)
    assert off["single"] == on["single"] == single, "one choice alone shows what it showed at v0.493.0"
    every = on["every"]
    assert every["shown"] == fits, "only the rows that fit a ticked choice"
    assert every["names"] == [label] and every["active"] is True, "it counts as a filter: the label and the marked Filter button"
    assert every["line"] == words
    assert every["atStart"] is False, "so Clear has something to clear"
    assert on["reload"] == {"value": every["value"], "shown": fits, "line": words}, "a reload restores the ticks"
    assert on["none"]["names"] == [] and on["none"]["shown"] == _total(words), "nothing ticked is no filter"
    assert on["everything"] == {"value": [], "shown": _total(words), "names": []}, "Show everything unticks the boxes"
    assert on["oneTick"] == {v: [[v], ids] for v, ids in single.items()}, "a remembered single choice is one ticked box"


def _total(words: str) -> int:
    return int(re.search(r"of (\d+) ", words).group(1))


def test_dougs_example_thirteen_of_a_hundred():
    """100 conversations, 10 unread, 5 awaiting a reply, 2 both: 13, not 100."""
    rows = [{"id": n, "unread": n <= 10, "awaitingReply": 9 <= n <= 13} for n in range(1, 101)]
    code = MAIL.replace(MAIL[MAIL.index("const rows = ["):MAIL.index("  var SHOW_VIEWS")], "const rows = %s;\n" % json.dumps(rows))
    _off, on = both(HARNESS + code, """
const m = now(); m.set(KEY, ALL);
out = [shown(m, rows).length, line(m), each(NOW, KEY, ALL, rows).unread.length, each(NOW, KEY, ALL, rows).awaiting.length];
""")
    assert on == [13, "Filtered by: Show · 13 of 100 conversations", 10, 5]


#: The same steps on the declaration as it is and as it was at v0.493.0 (its
#: choices a fixed list): by hand, from the member's memory, from the address,
#: then Clear and Show everything.
SAME_AS_BEFORE = """
const JUNK = "nonsense", A = ALL[0], Z = ALL[ALL.length - 1];
const sets = [A, Z, JUNK, "", [A], [A, Z], [JUNK, A], [A, JUNK], ALL, [], null, 5];
const searches = ["", "?" + KEY + "=" + A, "?" + KEY + "=" + JUNK, "?" + KEY + "=" + JUNK + "&" + KEY + "=" + A,
                  "?" + KEY + "=" + A + "&" + KEY + "=" + JUNK, "?" + KEY + "=" + A + "&" + KEY + "=" + Z,
                  "?" + KEY + "=", "?other=1", "?" + KEY + "=" + A + "," + Z, "?" + KEY + "=" + ALL.join("&" + KEY + "=")];
function run(make, page) {
  const got = { open: state(make()), memory: [], address: [], clear: null, everything: null };
  for (const v of sets) got.memory.push([JSON.stringify(v), state(fromMemory(make(), v, page))]);
  for (const s of searches) got.address.push([s].concat(fromAddress(make(), s, page)));
  let m = fromMemory(make(), Z, page); m.clear(); got.clear = state(m);
  m = fromMemory(make(), Z, page); m.showEverything(); got.everything = shown(m, rows);
  return got;
}
out = { now: run(now, true), then: run(then, false), all: JSON.stringify(ALL) };
"""


@pytest.mark.parametrize("page", list(PAGES))
def test_with_the_setting_off_each_is_the_one_value_filter_it_was(page):
    """Off, nothing changed: the same value, rows, label, memory and starting
    view as the fixed list gave at v0.493.0, for a known value, a value
    outside the list, a list, and an address, and after Clear and Show
    everything."""
    off, _on = both(HARNESS + PAGES[page][0], SAME_AS_BEFORE)
    assert off["now"] == off["then"]
    # And it is one text, never a list.
    values = [state["value"] for _v, state in off["now"]["memory"]]
    assert all(isinstance(v, str) for v in values)


@pytest.mark.parametrize("page", list(PAGES))
def test_with_the_setting_on_only_every_box_ticked_differs_from_before(page):
    """On, the one difference from the fixed list is the ruling itself: every
    box ticked filters, and Show everything unticks the boxes. Everything
    else, a value outside the list among it, is as the fixed list gave."""
    code, _label, _single, fits, _words = PAGES[page]
    _off, on = both(HARNESS + code, SAME_AS_BEFORE)
    now, then, every = on["now"], on["then"], json.loads(on["all"])

    def all_ticked(state):
        return sorted(state["value"]) == sorted(every)

    differ = 0
    for kind in ("memory", "address"):
        for a, b in zip(now[kind], then[kind]):
            if all_ticked(a[-1]):
                differ += 1
                assert a[-1]["shown"] == fits and a[-1]["names"], f"{a[0]}: every box ticked filters"
                assert not b[-1]["names"], f"{a[0]}: as a fixed list it was no filter"
            else:
                assert a == b, a[0]
    assert differ >= 2, "every box ticked was tried from the memory and from the address"
    assert now["open"] == then["open"] and now["clear"] == then["clear"]
    assert len(now["everything"]) == len(then["everything"]), "Show everything shows every row either way"


JUNK = """
out = {};
for (const v of ["nonsense", ["nonsense"], ["nonsense", ALL[0]], B.NOT_SET]) {
  const raw = fromMemory(now(), v, false), page = fromMemory(now(), v, true);
  out[JSON.stringify(v)] = [raw.get(KEY), page.get(KEY), page.names(), shown(page, rows).length];
}
out.address = fromAddress(now(), "?" + KEY + "=nonsense", true);
out.addressRaw = fromAddress(now(), "?" + KEY + "=nonsense", false)[1].value;
"""


@pytest.mark.parametrize("page", list(PAGES))
def test_a_value_outside_the_list_is_still_dropped(page):
    """The toolbar drops an unknown value only for a fixed list, so the page
    does it: from the memory when the toolbar is ready, from the address
    before the toolbar reads it. Without the page's code the value stays."""
    code = PAGES[page][0]
    off, on = both(HARNESS + code, JUNK)
    for got, empty, first in ((off, "", None), (on, [], None)):
        assert got['"nonsense"'][0] in ("nonsense", ["nonsense"]), "the toolbar alone keeps it"
        assert got['"nonsense"'][1] == empty and got['"nonsense"'][2] == [], "the page drops it: no filter"
        assert got['["nonsense"]'][1] == empty
        assert got[json.dumps("__cbm_not_set__")][1] == empty, '"Not set" is never one of these choices'
        took, state = got["address"]
        assert took is True and state["value"] == empty and state["names"] == [], "named by the address, and dropped"
        assert got["addressRaw"] in ("nonsense", ["nonsense"])
    # Off, a list is its first value, and an unknown first value is no value, as at v0.493.0.
    assert off['["nonsense","%s"]' % _first(code)][1] == ""
    assert on['["nonsense","%s"]' % _first(code)][1] == [_first(code)], "on, the known value is kept"


def _first(code: str) -> str:
    return re.search(r'ALL = \["(\w+)"', code).group(1)


def test_each_page_cleans_before_it_draws_and_reads_its_own_address():
    """The wiring: the toolbar is given the page's cleaned address, and the
    memory is cleaned when the toolbar is ready, before the rows are drawn."""
    mail = (ROOT / "myemail/frontend/app.js").read_text()
    assert 'address: function () { return knownAddress("show", showKnown); },' in mail
    assert 'grid.bar.ready.then(function () { dropUnknown(grid.bar, "show", showKnown); renderRows(); });' in mail
    links = (ROOT / "users/frontend/contact-links.js").read_text()
    assert 'address: function () { return knownAddress("show", showKnown); }, onChange: draw },' in links
    assert 'grid.bar.ready.then(function () { dropUnknown(grid.bar, "show", showKnown); draw(); });' in links
    net = (ROOT / "reporting/frontend/app.js").read_text()
    assert 'if (which === "network") specs[which].address = function () { return knownAddress("follow", followKnown); };' in net
    made = net.index('grids[which] = CBMGrid.enhance($(which + "Grid")')
    cleaned = net.index('grids[which].bar.ready.then(function (bar) { dropUnknown(bar, "follow", followKnown); });')
    assert made < cleaned < net.index("function drawNetwork()"), "registered when the grid is made, before any drawing waits"
    for text in (mail, links, net):
        assert "bar.set(key, ok, true)" in text, "quietly: the cleaned value is saved and no redraw is asked for"
