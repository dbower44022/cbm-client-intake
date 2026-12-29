"""A grid never breaks a word every few letters (#171, UI-35, UI-37).

In a narrow window a grid in a box that scrolls sideways takes the width its
words need and scrolls there, and the page itself does not; the grids of
Central services and My reports keep their words whole at every width. Driven
in headless Chromium against the local copies under ``scripts/dev``."""

from __future__ import annotations

import pytest

from tests.browser_pages import close, local_only
from tests.test_window_messages import _browser_installed, _serve_until_ready, browser  # noqa: F401

pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")

#: Words of up to 20 letters that are wider than the room of their cell.
BROKEN = """() => { const pen = document.createElement('canvas').getContext('2d'), out = [];
  document.querySelectorAll('table.cbm-grid tbody td').forEach(td => {
    if (!td.offsetParent) return;
    const s = getComputedStyle(td), room = td.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight);
    pen.font = s.font;
    td.innerText.split(/\\s+/).forEach(w => { if (w.length <= 20 && pen.measureText(w).width > room + 1.5) out.push(w); }); });
  return out; }"""


@pytest.fixture(scope="module")
def central():
    yield from _serve_until_ready("grid_central_preview.py", "/preview")


@pytest.fixture(scope="module")
def directories():
    yield from _serve_until_ready("grid_directories_preview.py", "/preview")


def _look(browser, base, path, width):  # noqa: F811
    page = browser.new_page(viewport={"width": width, "height": 900})
    local_only(page, base)
    page.goto(base + path)
    page.wait_for_selector("table.cbm-grid tbody tr", state="visible")
    page.wait_for_timeout(300)
    seen = page.evaluate(BROKEN), page.evaluate("document.documentElement.scrollWidth - innerWidth")
    close(page)
    return seen


@pytest.mark.parametrize("width", [1440, 1000, 400])
@pytest.mark.parametrize("path", ["/central/?view=reports", "/central/?view=people", "/central/?view=history",
                                  "/central/?view=chapters", "/reporting/reports/", "/reporting/reports/?view=network"])
def test_central_services_and_my_reports_keep_their_words_whole(central, browser, path, width):  # noqa: F811
    assert _look(browser, central, path, width) == ([], 0)


@pytest.mark.parametrize("path", ["/users/", "/users/contact-links.html", "/directory/mentors/"])
def test_any_grid_in_a_scrolling_box_does_in_a_narrow_window(directories, browser, path):  # noqa: F811
    broken, over = _look(browser, directories, path, 400)
    assert broken == [] and over <= 0
