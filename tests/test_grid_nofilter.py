"""The grids with no filter, on the one shared toolbar (UI-STANDARDS.md UI-5,
UI-9, UI-31; prds/grid-standard-plan.md § 6, rulings GS1 to GS11): Server
Administration's list of servers and a server's actions, and the Ambassador
Program's My activity and review list.

A grid with no filter has the toolbar without Filter and Clear: the count,
the search where the list is long, and one drop-down at the right end. Each
grid's part of its page and script is named in ``GRIDS`` below, in the shape
of ``CONVERTED`` in ``tests/test_grid_toolbar.py``; the guard here is that
file's guard, so these pages are held to it before they join that list.

My clients, on the home page, is not converted: its panel already has an
Options menu (UI-38), and the toolbar would give it a second one."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.test_grid_toolbar import _part

ROOT = Path(__file__).resolve().parent.parent

GRIDS = {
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
}


def _read(rel):
    return (ROOT / rel).read_text()


# --- the guard, as tests/test_grid_toolbar.py applies it to a converted page ------------

@pytest.mark.parametrize("name", sorted(GRIDS))
def test_the_page_loads_the_shared_piece(name):
    page = _read(GRIDS[name]["html"][0])
    assert 'href="/shared/gridbar.css"' in page
    assert page.index('src="/shared/dropmenu.js"') < page.index('src="/shared/gridbar.js"') < page.index('src="/shared/grid.js"')


@pytest.mark.parametrize("name", sorted(GRIDS))
def test_the_grid_writes_no_control_count_or_drop_down_of_its_own(name):
    html = _part(GRIDS[name]["html"])
    for banned in ("<select", "<details", 'type="search"', 'type="text"', 'type="date"', 'type="number"',
                   "<datalist", "Clear filters", "Reset filters", "More filters", "Previous", "Next ›",
                   "▾", "aria-haspopup"):
        assert banned not in html, f"{name}: the page has its own {banned}"
    js = _part(GRIDS[name]["js"])
    for banned in ("CBMGrid.filterChips(", "CBMGrid.multiFilter(", "CBMGrid.countText(", "CMList.", "localStorage.setItem",
                   '"Clear filters"', '"Clear search"', '"Clear sort"', '"Reset columns"', '"Reset filters"',
                   'el("select"', 'createElement("select")', 'type = "checkbox"', 'type = "search"', 'type = "date"',
                   "cbm-filter--on", "saveFilters(", "onFilters", "▾", "aria-haspopup", "wireMenu("):
        assert banned not in js, f"{name}: the script writes its own {banned}"
    # No filter is declared, so the toolbar has no Filter and no Clear (UI-31).
    assert "toolbar: {" in js and "filters:" not in js, name
    # Every grid here keeps filter values out of the address it shares.
    assert "address: false" in js, name


# --- Server Administration ----------------------------------------------------------------

def test_the_servers_list_declares_its_toolbar_and_its_other_actions():
    part = _part(GRIDS["Servers"]["js"])
    for text in ('key: "servers.list", sort: [{ col: "name", dir: "asc" }]',
                 'toolbar: { host: $("listBar"), noun: "server|servers", search: false, address: false, actions: $("listActions")',
                 'menu: { label: "Other Actions", items: function () { return serverItems(chosen, true); } }',
                 'empty: "No server is listed yet. Click Add Server."',
                 "grid.bar.drawn({ shown: rows.length, total: rows.length, tbody: body });"):
        assert text in part, text
    html = _part(GRIDS["Servers"]["html"])
    # The toolbar, then this page's two buttons (moved into it), then the grid; nothing below the grid.
    assert html.index('id="listBar"') < html.index('id="listActions"') < html.index('id="addBtn"') \
        < html.index('id="viewBtn"') < html.index('id="grid"')
    assert html.rstrip().endswith("</section>") and "sv__hint" not in html[html.index("</table>"):]
    page, app = _read("servers/frontend/index.html"), _read("servers/frontend/app.js")
    for gone in ('id="count"', 'id="empty"', 'id="listMenuBtn"', 'id="listMenu"'):
        assert gone not in page, gone
    for gone in ('$("count")', '$("empty")', "listMenuBtn"):
        assert gone not in app, gone
    # The three actions on the chosen server are unchanged, and still say why when no row is chosen.
    for text in ('{ label: "Make a new code", run: with_(newCode) }', '{ label: "Link to a droplet", run: with_(openLinking) }',
                 '{ label: "Remove this server", run: with_(askRemove) }',
                 'if (!s) notice("Choose a server in the list first: click its row.");'):
        assert text in app, text
    # The timed refresh never redraws under the toolbar's open menu.
    assert '.sv__menu:not([hidden]), .cbm-drop__menu:not([hidden])' in app


def test_a_servers_actions_declare_run_an_action_as_the_toolbars_one_drop_down():
    part = _part(GRIDS["Server actions"]["js"])
    for text in ('key: "servers.actions", sort: [{ col: "asked", dir: "desc" }]',
                 'toolbar: { host: bar, noun: "action|actions", address: false',
                 'menu: { label: "Run an action", items: function () { notice(""); return menuItems(s); } }',
                 'empty: "No action has been run on this server yet."',
                 "var kept = histGrid.bar.prune(tb);",
                 "histGrid.bar.drawn({ shown: kept, total: rows.length, tbody: tb });"):
        assert text in part, text
    # The table is there before the answer, so the menu is too; the empty words are the toolbar's.
    assert part.index("histGrid = CBMGrid.enhance(table, {") < part.index('api("/servers/" + encodeURIComponent(s.id) + "/actions")')
    assert 'hist.appendChild(el("p", null, "No action has been run' not in part
    # An action is still refused in words to a member who is not a CRM administrator (SA5).
    assert 'notice("Only a CRM administrator can run an action on a server.")' in _read("servers/frontend/app.js")


# --- the Ambassador Program -----------------------------------------------------------------

def test_my_activity_has_the_toolbar_with_the_count_the_search_and_options():
    part = _part(GRIDS["Ambassador activity"]["js"])
    for text in ('key: "ambassador.mine", sort: [{ col: "date", dir: "desc" }]',
                 'toolbar: { host: $("mineBar"), noun: "activity|activities", address: false',
                 'empty: "You have not logged an activity yet.", onChange: drawMine',
                 "var kept = S.grid.bar.prune(body);",
                 "S.grid.bar.drawn({ shown: kept, total: S.mine.length, tbody: body });"):
        assert text in part, text
    assert "menu:" not in part, "no Other Actions here: the drop-down is Options"
    html = _part(GRIDS["Ambassador activity"]["html"])
    assert html.index('id="mineBar"') < html.index('id="mineTable"')
    assert 'id="mineEmpty"' not in html and '<table class="am__table" id="mineTable">' in html
    # Correct stays on its row (UI-38: a control that acts on one item stays with the item).
    assert 'var b = el("button", "cbm-action--second", "Correct");' in part


def test_the_review_list_has_the_toolbar_with_refresh_among_its_actions():
    part = _part(GRIDS["Ambassador review"]["js"])
    for text in ('key: "ambassador.review", sort: [{ col: "received", dir: "asc" }]',
                 'toolbar: { host: $("reviewBar"), noun: "item to review|items to review", address: false',
                 'actions: $("reviewActions")',
                 'empty: "Nothing to review. Every follow-up is done and every contact is placed."',
                 "var kept = S.grid.bar.prune(body);",
                 "S.grid.bar.drawn({ shown: kept, total: S.rows.length, tbody: body });"):
        assert text in part, text
    html = _part(GRIDS["Ambassador review"]["html"])
    assert html.index('id="reviewBar"') < html.index('id="reviewActions"') < html.index('id="refreshBtn"') < html.index('id="reviewTable"')
    for gone in ('id="countText"', 'id="emptyText"', "amr__toolbar"):
        assert gone not in _read("ambassador/frontend/review/index.html"), gone
    for gone in ("countText", "emptyText"):
        assert gone not in _read("ambassador/frontend/review/review.js"), gone
    css = _read("ambassador/frontend/styles.css")
    assert ".amr__toolbar" not in css and ".am__empty" not in css and ".amr__baractions" in css


# --- the home page --------------------------------------------------------------------------

def test_my_clients_keeps_one_options_menu_and_no_toolbar():
    """A home page panel has one Options menu (UI-38). The shared toolbar
    always draws a drop-down at its right end, so My clients is left as it
    is until the toolbar can put the grid's choices in the panel's menu."""
    home = _read("portal/frontend/home.js")
    assert 'CBMGrid.enhance(table, { key: "home.clients", sort: [{ col: "client", dir: "asc" }] });' in home
    assert "gridbar" not in _read("portal/frontend/index.html")
