"""Phase 6: Client, Partner and Funder Management converted (UI_SESSIONS,
v0.435.0; prds/ui-standards-page-audit.md; UI-STANDARDS.md UI-8, UI-10,
UI-16, UI-18, UI-24, UI-28, UI-30, UI-32, UI-36; Doug's ruling on audit
question 8).

With the switch off every page is served as before. With it on, the body
carries `cbm-ui-sessions` and the session pages' code takes the converted
paths, each guarded by `uiOn()`.
"""

from __future__ import annotations

import re
from pathlib import Path

from core import branding
from core.config import Settings
from core.settings_registry import SETTINGS

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "sessions" / "frontend" / "app.js").read_text()
UI = (ROOT / "sessions" / "frontend" / "ui-sessions.js").read_text()
HTML = (ROOT / "sessions" / "frontend" / "index.html").read_text()
CSS = (ROOT / "sessions" / "frontend" / "styles.css").read_text()
DIALOG = (ROOT / "frontend" / "shared" / "dialog.js").read_text()

STAFF = ('<html><head><script src="/shared/textsize.js"></script></head>'
         '<body class="x"><p>x</p></body></html>')


def test_off_nothing_changes():
    assert "cbm-ui-sessions" not in branding.render_page(STAFF, Settings())


def test_on_the_body_is_marked():
    assert "cbm-ui-sessions" in branding.render_page(STAFF, Settings(ui_sessions=True))


def test_the_switch_is_a_setting_and_changes_the_brand_key():
    assert any(s.key == "ui_sessions" for s in SETTINGS)
    assert branding.brand_key(Settings()) != branding.brand_key(Settings(ui_sessions=True))


def test_the_page_loads_its_pop_up_script_after_app_js():
    assert HTML.index('src="app.js"') < HTML.index('src="ui-sessions.js"')


def test_messages_go_to_a_pop_up_or_the_pressed_button():
    start = APP.index("function notice(")
    body = APP[start:APP.index("\n  }\n", start)]      # the whole function
    assert "CBMDialog.message" in body and "CBMDialog.done" in body


def test_every_two_click_confirmation_has_a_pop_up_path():
    for text in ("Accept engagement", "Remove conversation", "Remove contact", "Archive document"):
        assert text in APP, text
    # Each "Really …?" label is reached only when the switch is off.
    for m in re.finditer(r'textContent = "Really ', APP):
        before = APP[max(0, m.start() - 300):m.start()]
        assert "uiOn()" in before, APP[m.start():m.start() + 60]


def test_the_record_opens_on_its_own_overview_tab():
    # Doug, 12-11-26, overturning question 8: Overview is its own first tab
    # and the record opens on it; Details is second, the page for editing.
    assert '["overview", "details", "sessions"' in APP
    assert 'p.hidden = p.dataset.dpanel !== tab;' in APP
    assert 'if (uiOn() && tab === "overview") tab = "details"' not in APP
    assert 'if (tab === "overview") q.delete("tab")' in APP


def test_the_open_tab_is_in_the_address():
    assert 'q.set("tab", tab)' in APP and "history.replaceState" in APP


def test_a_section_edit_opens_in_the_shared_pop_up():
    assert "function uiSectionEdit" in APP
    assert "onCloseRequest" in APP and "opts.onCloseRequest" in DIALOG


def test_dates_go_through_the_shared_formatter():
    assert "CBMFormat.date" in APP and "CBMFormat.dateTime" in APP


def test_the_page_pop_ups_close_only_by_a_button():
    assert "sx__modal-backdrop" in UI and "stopPropagation" in UI
    assert "body.cbm-ui-sessions .sx__modal-close { display: none !important; }" in CSS


def test_labels_sit_above_values_on_details():
    assert "body.cbm-ui-sessions .sxd__row { display: block;" in CSS


def test_the_browser_tab_names_the_record_then_the_application():
    assert '" · " + config.title' in APP


def test_the_overview_keeps_its_compact_facts():
    # Doug, 12-11-26: an exception to UI-24 on the engagement Overview.
    css = (ROOT / "sessions" / "frontend" / "styles.css").read_text()
    assert 'body.cbm-ui-look [data-dpanel="overview"] .sx__fact {' in css
    assert "grid-template-columns: 9rem 1fr" in css


def test_contact_rows_act_in_pop_ups():
    # UI-9, UI-10 (v0.437.0): Edit opens the contact's form in a pop-up; Make
    # primary and Remove sit in Other Actions ▾ and ask first; + Add's choices
    # open in a pop-up.
    assert 'title: "Edit contact: " + info.name' in APP
    assert 'var editing = !!detailsEditSet[editKey] && !uiOn();' in APP
    assert 'btn.textContent = "Other Actions ▾"' in APP
    assert 'others.push({ label: "Make primary"' in APP
    assert 'others.push({ label: "Remove"' in APP
    assert "the primary contact?" in APP and "this record's manager?" in APP
    assert 'if (!uiOn() && detailsAdd === "client-existing")' in APP
    assert "function uiAddSync(cardKey)" in APP


def test_contact_row_actions_never_grey_out():
    # Doug's rule: a press while an action runs says "Still saving…".
    start = APP.index("function uiContactName(")
    block = APP[start:APP.index('// Two-step "Remove"', start)]
    assert ".disabled = true" not in block
    assert "uiStillSaving()" in block
    assert 'd.say("Still saving…")' in APP


def test_more_tabs_past_eight():
    # UI-36: tabs that would wrap go under More ▾.
    # By width (Doug, 12-11-26, option B): only tabs that would wrap move.
    assert "function uiTabsFit()" in APP and "last.offsetTop === bs[0].offsetTop" in APP
    assert 'more.textContent = b ? "More: " + b.textContent + " ▾" : "More ▾";' in APP
    assert "if (uiOn()) uiTabsMore(nav);" in APP and "uiTabsFit(); }" in APP


def test_the_record_list_follows_ui_31():
    # The record list is on the one shared toolbar (UI-31 as rewritten 12-14-26,
    # rulings GS1 to GS11): the page declares its filters and writes no control
    # of its own. Each grid's own test is tests/test_grid_sessions.py.
    for gone in ("function uiListSetup()", "CBMGrid.multiFilter(", "CBMGrid.filterChips(", "CBMGrid.countText(",
                 "saveFilters(", "onFilters", "uiStatusBox"):
        assert gone not in APP, gone
    for text in ('declareGrid("recordsTable"', '"engagement|engagements"', '"partner|partners"', '"funder|funders"',
                 '{ key: "status", label: "Status", kind: "several"'):
        assert text in APP, text


def test_the_shared_grid_offers_list_pieces():
    import json, shutil, subprocess
    node = shutil.which("node")
    if not node:
        import pytest
        pytest.skip("no node runtime available")
    prog = ("require(" + json.dumps(str(ROOT / "frontend" / "shared" / "grid.js")) + ");"
            "const G=globalThis.CBMGrid; console.log(JSON.stringify([G.queryWords('  Lakewood  RÉTAIL '),"
            "G.plural(1,'partner|partners'), G.plural(8,'partner|partners'),"
            "typeof G.filterChips, typeof G.multiFilter, typeof G.countText, typeof G.highlightRow]));")
    out = subprocess.run([node, "-e", prog], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    # filterChips, multiFilter and countText left grid.js with the last grid
    # converted to the shared toolbar (#129, prds/grid-standard-plan.md § 6).
    assert json.loads(out.stdout) == [["lakewood", "retail"], "1 partner", "8 partners",
                                      "undefined", "undefined", "undefined", "function"]
