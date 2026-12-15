"""Clear sort returns a grid to its starting order (UI-5, UI-31, ruling GS11;
#133). A grid with no starting sort returns to the order the page drew its
rows in, as a dashboard's rows table returns to the metric's own order; a
grid with a declared starting sort returns to that sort; a grid the server
sorts is left to the server. Run through the real ``CBMGrid.enhance`` on the
stand-in document of ``tests/test_grid_toolbar.py``."""

from __future__ import annotations

from tests.test_grid_toolbar import _page

#: Rows drawn by the page into the stand-in table (headings name, status).
ROWS = r"""
function fill(list) {
  tbody.children.slice().forEach(function (tr) { tbody.removeChild(tr); });
  list.forEach(function (r) {
    var tr = tbody.appendChild(tag("tr"));
    tr.appendChild(tag("td", "", r[0])); tr.appendChild(tag("td", "", r[1]));
  });
}
function names() { return tbody.rows.map(function (tr) { return tr.cells[0].textContent; }); }
function clearSort(grid) { grid.choices().filter(function (c) { return c.label === "Clear sort"; })[0].run(); }
"""


def test_clear_sort_with_no_starting_sort_returns_the_drawn_order():
    """The fault of #133: a hosted dashboard table, sorted by a column, kept
    that order after Clear sort."""
    out = _page(ROWS + """
      fill([["Gamma", "Open"], ["Alpha", "Closed"], ["Delta", "Open"], ["Beta", "Closed"]]);
      var grid = CBMGrid.enhance(table, { key: "test.metric", toolbar: { hosted: true } });
      var served = names();
      grid.setSort([{ col: "name", dir: "asc" }]);
      var sorted = names();
      clearSort(grid);
      var cleared = names();
      grid.setSort([{ col: "status", dir: "desc" }, { col: "name", dir: "desc" }]);
      grid.clearSort();
      out = { served: served, sorted: sorted, cleared: cleared, again: names(), keys: grid.keys(), has: grid.hasSort() };
    """)
    assert out["served"] == ["Gamma", "Alpha", "Delta", "Beta"]
    assert out["sorted"] == ["Alpha", "Beta", "Delta", "Gamma"]
    assert out["cleared"] == out["served"], "Clear sort returns the order the page drew"
    assert out["again"] == out["served"]
    assert out["keys"] == [] and out["has"] is False


def test_a_redraw_after_a_sort_becomes_the_order_to_return_to():
    out = _page(ROWS + """
      fill([["Gamma", "Open"], ["Alpha", "Closed"]]);
      var grid = CBMGrid.enhance(table, { key: "test.redraw", toolbar: { hosted: true } });
      grid.setSort([{ col: "name", dir: "asc" }]);
      fill([["Zeta", "Open"], ["Eta", "Closed"], ["Theta", "Open"]]);
      grid.refresh();
      var resorted = names();
      grid.clearSort();
      out = { resorted: resorted, cleared: names() };
    """)
    assert out["resorted"] == ["Eta", "Theta", "Zeta"], "the redrawn rows take the member's sort"
    assert out["cleared"] == ["Zeta", "Eta", "Theta"], "Clear sort returns the order of the new drawing"


def test_a_declared_starting_sort_is_still_where_clear_sort_returns():
    """Rows level on the starting sort keep the drawn order, whatever sort
    came between."""
    out = _page(ROWS + """
      fill([["Gamma", "Open"], ["Alpha", "Closed"], ["Delta", "Open"], ["Beta", "Closed"]]);
      var grid = CBMGrid.enhance(table, { key: "test.declared", sort: [{ col: "status", dir: "asc" }] });
      var start = names();
      grid.setSort([{ col: "name", dir: "desc" }]);
      grid.clearSort();
      out = { start: start, cleared: names(), keys: grid.keys() };
    """)
    assert out["start"] == ["Alpha", "Beta", "Gamma", "Delta"]
    assert out["cleared"] == out["start"]
    assert out["keys"] == [{"col": "status", "dir": "asc"}]


def test_a_grid_the_server_sorts_is_left_to_the_server():
    out = _page(ROWS + """
      fill([["Gamma", "Open"], ["Alpha", "Closed"], ["Beta", "Open"]]);
      var asked = [];
      var grid = CBMGrid.enhance(table, { key: "test.server", serverSort: true,
                                          onSort: function (keys) { asked.push(keys); } });
      grid.setSort([{ col: "name", dir: "asc" }]);
      var after = names();
      grid.clearSort();
      out = { after: after, cleared: names(), asked: asked };
    """)
    assert out["after"] == ["Gamma", "Alpha", "Beta"], "the grid never reorders rows the server sorts"
    assert out["cleared"] == out["after"]
    assert out["asked"] == [[{"col": "name", "dir": "asc"}], []]
