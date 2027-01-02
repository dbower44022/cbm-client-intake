"""Client Administration's pop-ups are never taller than the window (UI-18,
#147, point 7): a long text scrolls, and the title and buttons stay in view.
The pop-up's own markup under the page's own stylesheets, in a browser."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.test_window_messages import _browser_installed, browser  # noqa: F401

pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")
ROOT = Path(__file__).resolve().parents[1]
CSS = "".join((ROOT / f).read_text() for f in ("frontend/shared/tokens.css", "assignments/frontend/styles.css"))
POPUP = """<div class="modal-overlay"><div class="modal-card"><h3>Reassign</h3><p id="text">%s</p>
<select class="mentor-pick-select"><option>Select a mentor</option></select>
<button class="mentor-browse-link">Browse the full mentor list</button>
<div class="modal-actions"><button class="cbm-button">Reassign</button>
<button class="cbm-button">Cancel</button></div></div></div>"""


@pytest.mark.parametrize("width,height", [(1440, 500), (400, 500)])
@pytest.mark.parametrize("words", [4, 900])
def test_the_title_and_the_buttons_stay_in_view(browser, width, height, words):  # noqa: F811
    page = browser.new_page(viewport={"width": width, "height": height})
    page.set_content(f"<style>{CSS}</style>" + POPUP % ("word " * words))
    top, foot, whole, scrolls = page.evaluate("""() => {
      const t = document.getElementById('text');
      return [document.querySelector('.modal-card h3').getBoundingClientRect().top,
              document.querySelector('.modal-actions').getBoundingClientRect().bottom,
              document.querySelector('.modal-card').getBoundingClientRect().height,
              t.scrollHeight > t.clientHeight + 1]; }""")
    page.close()
    assert top >= 0 and foot <= height and whole <= height * 0.9 + 1
    assert scrolls is (words > 4)
