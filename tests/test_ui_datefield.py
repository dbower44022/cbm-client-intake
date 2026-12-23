"""The shared date-only control (v0.436.0, UI_GRIDS; UI-STANDARDS.md UI-11,
UI-32, UI-34).

The switch loads datefield.js and its stylesheet with the grids; a date typed
by hand is read in any common form; the control never greys out a button; a
pop-up's Escape closes only the open calendar.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from core import branding
from core.config import Settings, get_settings

ROOT = Path(__file__).resolve().parents[1]
SHARED = ROOT / "frontend" / "shared"
JS = (SHARED / "datefield.js").read_text()
PAGE = '<html><head><script src="/shared/textsize.js"></script></head><body><p>x</p></body></html>'

STUB = """
globalThis.window = globalThis;
globalThis.HTMLInputElement = function () {};
Object.defineProperty(HTMLInputElement.prototype, "value", {get() { return ""; }, set(v) {}, configurable: true});
globalThis.document = {readyState: "complete", querySelector: () => null, addEventListener() {}};
"""


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_the_grids_switch_loads_the_date_control():
    off = branding.render_page(PAGE, Settings())
    on = branding.render_page(PAGE, Settings(ui_grids=True))
    assert "datefield" not in off
    assert '<script src="/shared/datefield.js"></script>' in on
    assert '<link rel="stylesheet" href="/shared/datefield.css" />' in on
    assert (SHARED / "datefield.css").exists()


def test_public_pages_do_not_get_it():
    public = '<html><head></head><body><p>x</p></body></html>'
    assert "datefield" not in branding.render_page(public, Settings(ui_grids=True))


def test_dates_typed_by_hand_are_read():
    node = shutil.which("node")
    if not node:
        pytest.skip("no node runtime available")
    prog = STUB + f"require({json.dumps(str(SHARED / 'datefield.js'))});\n" + """
      const P = CBMDateField.parse;
      console.log(JSON.stringify([
        P("2026-12-09"), P("12/9/2026"), P("12-09-26"), P("Dec 9, 2026"), P("December 9 2026"),
        P("9 Dec 2026"), P("Sept 3 2026"), P("2/30/2026"), P("hello"), P(""), P("13/1/2026"),
      ]));
    """
    out = subprocess.run([node, "-e", prog], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == [
        "2026-12-09", "2026-12-09", "2026-12-09", "2026-12-09", "2026-12-09",
        "2026-12-09", "2026-09-03", None, None, None, None,
    ]


def test_never_a_greyed_out_button():
    # Doug's rule: a day outside the allowed range says why when pressed; a
    # date that cannot be changed has no calendar button at all.
    assert ".disabled = true" not in JS
    assert "btn.disabled" not in JS
    assert "rangeText()" in JS and "btn.hidden = input.disabled || input.readOnly" in JS


def test_the_value_stays_on_the_original_input():
    # The page keeps reading and setting the browser's own date input.
    assert 'dispatchEvent(new Event("change"' in JS
    assert 'Object.defineProperty(input, "value"' in JS
    assert "cbm-date__native" in JS


def test_escape_in_a_popup_closes_only_the_calendar():
    assert ".cbm-date__pop" in (SHARED / "dialog.js").read_text()


def test_enter_in_the_date_box_never_saves_the_pop_up():
    assert 'else if (e.key === "Enter") { e.preventDefault(); e.stopPropagation(); commit(); }' in JS


# --- choosing another month, with real clicks ---------------------------------
#
# Found 12-23-26: each arrow redrew the whole calendar, its own button
# included, so the click that reached the document came from a button no longer
# on the page. The outside-click rule took it for a click elsewhere and closed
# the calendar, and it reopened on the displayed month: no other month could be
# chosen, in any date box. Only a real click, bubbling to the document, shows it.

try:  # pragma: no cover - import guard
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None


@pytest.fixture(scope="module")
def browser():
    if sync_playwright is None:
        pytest.skip("playwright is not installed")
    with sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as exc:
            pytest.skip(f"no Chromium for Playwright: {exc}")
        yield b
        b.close()


@pytest.fixture(params=["date", "date and time"])
def calendar(browser, request):
    """An open calendar on Dec 9, 2026: a date box alone, and the date half of
    the session editor's date-and-time control."""
    pg = browser.new_page()
    pg.set_content(
        f"<style>{(SHARED / 'datetime.css').read_text()}{(SHARED / 'datefield.css').read_text()}</style>"
        '<div id="host"></div><p id="elsewhere" style="margin-top:420px">Elsewhere</p>')
    pg.add_script_tag(content=(SHARED / "datetime.js").read_text())
    pg.add_script_tag(content=JS)
    pg.evaluate("""(both) => {
      const host = document.getElementById("host");
      if (both) host.appendChild(CBMDateTime.create({value: "2026-12-09 17:00:00"}));
      else host.innerHTML = '<input type="date" value="2026-12-09">';
      CBMDateField.enhance(host.querySelector("input[type=date]"));
    }""", request.param == "date and time")
    pg.click(".cbm-date__btn")
    yield pg
    pg.close()


def _title(pg):
    assert pg.is_visible(".cbm-date__pop"), "the calendar closed"
    return pg.inner_text(".cbm-date__title")


def _value(pg):
    return pg.evaluate("() => document.querySelector('input[type=date]').value")


def test_the_arrows_change_the_month_and_a_day_there_can_be_chosen(calendar):
    assert _title(calendar) == "December 2026"
    calendar.click("[aria-label='Next month']")
    assert _title(calendar) == "January 2027"
    calendar.click("[aria-label='Next month']")
    assert _title(calendar) == "February 2027"
    assert calendar.locator(".cbm-date__day").count() == 28
    assert _value(calendar) == "2026-12-09"
    calendar.click("[data-date='2027-02-15']")
    assert _value(calendar) == "2027-02-15"
    assert not calendar.is_visible(".cbm-date__pop")


def test_the_previous_arrow_goes_back(calendar):
    for month in ("November 2026", "October 2026"):
        calendar.click("[aria-label='Previous month']")
        assert _title(calendar) == month
    calendar.click("[data-date='2026-10-01']")
    assert _value(calendar) == "2026-10-01"


def test_an_arrow_keeps_the_keyboards_place(calendar):
    calendar.focus("[aria-label='Next month']")
    calendar.keyboard.press("Enter")
    calendar.keyboard.press("Enter")
    assert _title(calendar) == "February 2027"


def test_a_click_elsewhere_still_closes_the_calendar(calendar):
    calendar.click("[aria-label='Next month']")
    calendar.click("#elsewhere")
    assert not calendar.is_visible(".cbm-date__pop")
