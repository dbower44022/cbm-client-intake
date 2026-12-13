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
