"""The shared date-and-time control never loses a half-filled value (#133, S3b).

The tester sitting of 12-18-26 saved a session Completed with a Next session
date and no time: "Session saved ✓", and the date was gone, because
``CBMDateTime.read`` returns null while the time is empty. No default time is
invented; a half-filled control is refused in words under it (UI-28), and
every save path that reads the control asks it first. The time box is also
reachable and usable by keyboard and has a spoken name (UI-34).

The browser tests drive the real control in headless Chromium and skip when
Playwright's browser is not installed (``uv run playwright install chromium``).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DT_JS = ROOT / "frontend" / "shared" / "datetime.js"
DT_CSS = ROOT / "frontend" / "shared" / "datetime.css"


# --- every save path asks the control first ------------------------------------

# A script that reads the control but cannot lose a half-filled value another
# way, with the reason.
READS_WITHOUT_CHECK = {
    # Plan the call refuses any null with "Choose the day and time to call
    # again.", so a half-filled picker is never sent.
    ROOT / "campaigns" / "frontend" / "calls.js",
}


def _scripts_that_read_the_control():
    for path in ROOT.rglob("*.js"):
        if any(part in {"node_modules", ".venv", "vendor"} for part in path.parts):
            continue
        if path == DT_JS:
            continue
        text = path.read_text(errors="ignore")
        if re.search(r"CBMDateTime\.read\(", text):
            yield path, text


def test_every_save_path_that_reads_the_control_checks_it_first():
    found = list(_scripts_that_read_the_control())
    assert found, "no caller found: the search is broken"
    missing = [str(p.relative_to(ROOT)) for p, text in found
               if p not in READS_WITHOUT_CHECK
               and "CBMDateTime.check" not in text and "CBMDateTime.problem" not in text]
    assert not missing, ("these read CBMDateTime but never ask it about a "
                         "half-filled value (#133): " + ", ".join(missing))


def test_no_default_time_is_invented():
    """A date with no time stays unreadable; the fix is a refusal, not a guess."""
    src = DT_JS.read_text()
    body = src[src.index("CBMDateTime.read = function"):]
    body = body[:body.index("};")]
    assert "if (!dateEl.value || !t) return null;" in body


# --- the control in a real browser ------------------------------------------------

def _chromium_ready() -> bool:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False
    try:
        with sync_playwright() as p:
            return Path(p.chromium.executable_path).exists()
    except Exception:
        return False


needs_browser = pytest.mark.skipif(not _chromium_ready(), reason="Playwright's Chromium is not installed")

PAGE = """<!doctype html><html><head><style>{css}</style></head><body>
<div class="cbm-field"><label>Next session</label><div id="host"></div></div>
<button id="elsewhere" type="button">Elsewhere</button>
<script>{js}</script>
<script>
  window.ctl = CBMDateTime.create({{}});
  document.getElementById("host").appendChild(window.ctl);
</script></body></html>"""


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def page(browser):
    ctx = browser.new_context(timezone_id="America/New_York")
    pg = ctx.new_page()
    pg.set_content(PAGE.format(css=DT_CSS.read_text(), js=DT_JS.read_text()))
    yield pg
    ctx.close()


@needs_browser
def test_a_date_without_a_time_is_refused_in_words_under_the_field(page):
    page.fill(".cbm-dt__date", "2026-12-25")
    out = page.evaluate("""() => ({
      read: CBMDateTime.read(ctl),
      problems: CBMDateTime.check(document.body),
      msg: ctl.querySelector('.cbm-dt__msg').textContent,
      shown: !ctl.querySelector('.cbm-dt__msg').hidden,
      focused: document.activeElement.className,
    })""")
    assert out["read"] is None
    assert out["problems"] == ["Choose a time for Next session, or clear its date."]
    assert out["msg"] == "Choose a time for Next session, or clear its date."
    assert out["shown"] is True
    assert out["focused"] == "cbm-dt__time"


@needs_browser
def test_leaving_the_control_half_filled_shows_the_message(page):
    page.fill(".cbm-dt__date", "2026-12-25")
    page.click("#elsewhere")
    page.wait_for_timeout(50)
    assert page.is_visible(".cbm-dt__msg")
    assert page.text_content(".cbm-dt__msg") == "Choose a time for Next session, or clear its date."


@needs_browser
def test_the_time_box_works_by_keyboard_and_has_a_spoken_name(page):
    page.fill(".cbm-dt__date", "2026-12-25")
    page.focus(".cbm-dt__time")
    names = page.evaluate("""() => [ctl.querySelector('.cbm-dt__date').getAttribute('aria-label'),
                                    ctl.querySelector('.cbm-dt__time').getAttribute('aria-label')]""")
    assert names == ["Next session date", "Next session time"]
    page.keyboard.press("Enter")
    assert page.evaluate("() => ctl.querySelector('.cbm-dt__pop').classList.contains('open')")
    assert page.evaluate("() => document.activeElement.textContent") == "8:00 AM"
    page.keyboard.press("Tab")
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")          # 9:00 AM
    out = page.evaluate("""() => ({ time: ctl.querySelector('.cbm-dt__time').value,
      open: ctl.querySelector('.cbm-dt__pop').classList.contains('open'),
      focused: document.activeElement.className, read: CBMDateTime.read(ctl),
      problems: CBMDateTime.check(document.body) })""")
    assert out["time"] == "9:00 AM"
    assert out["open"] is False
    assert out["focused"] == "cbm-dt__time"
    assert out["read"] == "2026-12-25 14:00:00"   # 9:00 AM in New York, as UTC
    assert out["problems"] == []


@needs_browser
def test_escape_closes_the_grid_and_returns_to_the_time_box(page):
    page.focus(".cbm-dt__time")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Escape")
    out = page.evaluate("""() => ({ open: ctl.querySelector('.cbm-dt__pop').classList.contains('open'),
      focused: document.activeElement.className })""")
    assert out == {"open": False, "focused": "cbm-dt__time"}


@needs_browser
def test_a_time_can_be_taken_back_and_clearing_the_date_clears_the_field(page):
    page.evaluate("() => ctl.setValue('2026-12-25 14:00:00')")
    page.focus(".cbm-dt__time")
    page.keyboard.press("Delete")
    assert page.input_value(".cbm-dt__time") == ""
    page.evaluate("() => ctl.setValue('2026-12-25 14:00:00')")
    page.click(".cbm-dt__time")
    page.click(".cbm-dt__clear")
    assert page.input_value(".cbm-dt__time") == ""
    page.evaluate("() => ctl.setValue('2026-12-25 14:00:00')")
    page.fill(".cbm-dt__date", "")
    page.dispatch_event(".cbm-dt__date", "change")
    out = page.evaluate("() => ({ time: ctl.querySelector('.cbm-dt__time').value, problems: CBMDateTime.check(document.body) })")
    assert out == {"time": "", "problems": []}


@needs_browser
def test_a_time_without_a_date_is_refused_too(page):
    page.click(".cbm-dt__time")
    page.click(".cbm-dt__grid button >> nth=0")
    assert page.evaluate("() => CBMDateTime.check(document.body)") == [
        "Choose a date for Next session, or clear its time."]


@needs_browser
def test_with_the_shared_date_field_the_refusal_still_holds(browser):
    """Where datefield.js hides the browser's date box behind its own text box
    (UI_GRIDS), the date is still the native input's value, the box takes the
    spoken name, and the cursor goes to the box when the date is missing."""
    ctx = browser.new_context(timezone_id="America/New_York")
    pg = ctx.new_page()
    df = (ROOT / "frontend" / "shared" / "datefield.js").read_text()
    pg.set_content(PAGE.format(css=DT_CSS.read_text(), js=DT_JS.read_text() + "\n" + df))
    pg.evaluate("() => CBMDateField.enhance(ctl.querySelector('input[type=date]'))")
    pg.fill(".cbm-date__box", "12/25/2026")
    pg.click("#elsewhere")
    pg.wait_for_timeout(50)
    out = pg.evaluate("""() => ({ date: ctl.querySelector('input[type=date]').value,
      msg: ctl.querySelector('.cbm-dt__msg').textContent, shown: !ctl.querySelector('.cbm-dt__msg').hidden })""")
    assert out == {"date": "2026-12-25", "msg": "Choose a time for Next session, or clear its date.", "shown": True}
    pg.focus(".cbm-date__box")
    assert pg.get_attribute(".cbm-date__box", "aria-label") == "Next session date"
    pg.evaluate("() => ctl.setValue('')")
    pg.click(".cbm-dt__time")
    pg.click(".cbm-dt__grid button >> nth=0")
    assert pg.evaluate("() => CBMDateTime.check(document.body)") == [
        "Choose a date for Next session, or clear its time."]
    assert pg.evaluate("() => document.activeElement.className").startswith("cbm-date__box")
    ctx.close()
