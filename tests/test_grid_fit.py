"""UI-37, grids fit the window (UI-STANDARDS.md 0.33; plan
prds/ui-grid-fit-and-buttons-plan.md phase A1): the kinds of column and of
screen, the width plan, the shared grid's fit mode and the divider's preview
toggle, and the Training center as the first page that asks for them.

The pure rules run under node against the real module; the rest is read
from the files (the behaviour was checked in Chrome on a local copy)."""
from __future__ import annotations

from pathlib import Path

from tests.test_shared_grid import _node

ROOT = Path(__file__).resolve().parent.parent
SHARED = ROOT / "frontend" / "shared"


def test_the_kinds_of_screen_follow_the_window_width():
    got = _node("console.log(JSON.stringify([699, 700, 1600, 1601].map(G.bandOf)));")
    assert got == ["mobile", "laptop", "laptop", "desktop"]


def test_the_kinds_of_column_set_minimum_and_maximum_in_characters():
    got = _node("console.log(JSON.stringify(G.KINDS));")
    assert got["code"] == {"min": 6, "max": 12} and got["name"] == {"min": 12, "max": 30}
    assert got["date"] == {"min": 12, "max": 12} and got["long"]["min"] == 25
    assert got["actions"] is None


def _plan(cols, box, ch=8):
    import json
    return _node(f"console.log(JSON.stringify(G.planWidths({json.dumps(cols)}, {box}, {ch})));")


def test_the_opening_fit_holds_each_column_between_its_limits_and_long_text_takes_the_rest():
    got = _plan([{"col": "a", "kind": "name", "natural": 500}, {"col": "b", "kind": "code", "natural": 10},
                 {"col": "c", "kind": "long"}, {"col": "d", "kind": "actions", "natural": 150}], 1000)
    w = got["widths"]
    assert w["a"] == 240 and w["b"] == 48 and w["d"] == 150      # 30 and 6 characters of 8 px
    assert w["c"] == 1000 - 240 - 48 - 150 and got["total"] == 1000


def test_too_little_room_keeps_every_minimum_and_the_grid_scrolls():
    got = _plan([{"col": "a", "kind": "name", "natural": 500}, {"col": "c", "kind": "long"},
                 {"col": "d", "kind": "actions", "natural": 150}], 300)
    assert got["widths"]["c"] == 200 and got["total"] > 300       # 25 characters, never squeezed


def test_a_width_the_member_set_or_the_page_fixed_wins_but_never_below_the_minimum():
    got = _plan([{"col": "a", "kind": "name", "natural": 500, "saved": 50},
                 {"col": "b", "kind": "name", "natural": 500, "fixed": 130},
                 {"col": "c", "kind": "long", "saved": 400}], 2000)["widths"]
    assert got["a"] == 96 and got["b"] == 130
    # A grid always fills its box (Doug, 12-12-26): the long-text column
    # grows past the width the member gave it.
    assert got["c"] == 2000 - 96 - 130


def test_with_no_long_text_the_room_left_is_shared_in_proportion():
    got = _plan([{"col": "a", "kind": "name", "natural": 100, "saved": 100},
                 {"col": "b", "kind": "code", "natural": 50},
                 {"col": "d", "kind": "actions", "natural": 150}], 1000)
    w = got["widths"]
    assert w["d"] == 150                                       # the buttons never grow
    assert w["a"] == 566 and w["b"] == 283                     # 100 and 48 scaled to fill 850
    assert 998 <= got["total"] <= 1000


def test_the_shared_grid_fits_only_a_grid_that_asks_while_the_standards_are_on():
    js = (SHARED / "grid.js").read_text()
    assert "var fitOn = !!opts.fit && uiGrids();" in js
    assert 'scroller.className = "cbm-grid__scroll";' in js
    assert "state.bands" in js and "bands: bands" in js          # widths per kind of screen, remembered
    css = (SHARED / "grid.css").read_text()
    for rule in (".cbm-grid__scroll { overflow-x: auto;", "-webkit-line-clamp: 2;",
                 "td.cbm-grid__pinl", ".cbm-grid--fit .cbm-grid__pinr { right: 0;"):
        assert rule in css


def test_the_divider_offers_a_toggle_that_closes_only_when_the_first_column_cannot_show():
    js = (SHARED / "splitpane.js").read_text()
    assert '"Hide preview" : "Show preview"' in js
    assert "left.clientWidth < roomFor()" in js
    assert 'on = saved.on === undefined ? band !== "mobile" : !!saved.on;' in js
    assert '"/api/portal/preferences/split."' in js
    assert ".disabled" not in js


def test_the_training_center_asks_for_the_fit_and_marks_its_columns():
    html = (ROOT / "courses/frontend/center.html").read_text()
    assert '<th data-col="about" data-kind="long">About</th>' in html
    assert 'data-col="acts" data-kind="actions"' in html
    assert '<span id="paneToggle"></span>' in html
    js = (ROOT / "courses/frontend/assets/center.js").read_text()
    assert "fit: true," in js and 'toggle: $("paneToggle"),' in js and "minLeft:" in js
    assert 'menu.style.position = "fixed";' in js


def test_the_review_fixes_of_12_12_26():
    """Doug's five findings at stop A1: white rows, the grid's own tooltip,
    an unbroken frame on the current row, menus above the pinned cells, and
    a grid that always fills its box (the width plan above)."""
    css = (SHARED / "grid.css").read_text()
    # Colours are tokens since round B1a (UI-6), the value kept as the fallback.
    assert ".cbm-grid--fit tbody td { background-color: var(--cbm-c-white, #ffffff); }" in css
    assert ".cbm-grid__tip {" in css and "font-size: 16px" in css
    assert "tr.cbm-grid__current > td:first-child { box-shadow: inset 2px 0 0 var(--cbm-c-blue-750-173b60, #173b60)" in css
    js = (SHARED / "grid.js").read_text()
    assert 'clip.setAttribute("data-cbm-full"' in js and "clip.title" not in js
    center = (ROOT / "courses/frontend/assets/center.js").read_text()
    assert "document.body.appendChild(menu);" in center and "m._home.appendChild(m)" in center


def test_the_headings_sit_on_the_bottom_of_the_heading_row():
    """Doug, 12-12-26: no gap between the headings and the first row."""
    assert ".cbm-grid--fit thead th { vertical-align: bottom; }" in (SHARED / "grid.css").read_text()
