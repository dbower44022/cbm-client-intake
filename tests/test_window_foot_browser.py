"""Nothing of a window's form shows below its buttons (#180): where the buttons
sit inside the scrolling body, they reach its very bottom. In a browser, over
the local copy of #178, which serves the application's own pages."""

from __future__ import annotations

import os

import pytest

from tests.test_calendar_reminders_browser import base, browser, pytestmark  # noqa: F401 (fixtures)

BELOW = """id => {
  const body = document.querySelector('#' + id + ' .sx__modal-body');
  const acts = document.querySelector('#' + id + ' .ui-actsright');
  if (!acts || body.scrollHeight <= body.clientHeight) return null;      // not scrolling: proves nothing
  const inside = body.contains(acts);
  return [inside, Math.round(body.getBoundingClientRect().bottom - acts.getBoundingClientRect().bottom)];
}"""


@pytest.mark.parametrize("width", [1440, 390])
@pytest.mark.parametrize("address,press,window,height,inside", [
    ("/sponsorsessions/record/E1?tab=contributions", "#ctbAddBtn", "ctbModal", 700, True),
    ("/partnersessions/", "#addRecordBtn", "qaddModal", {1440: 260, 390: 380}, True),
    ("/sponsorsessions/record/E1?tab=grants", "#grtAddBtn", "grtModal", 700, False),
], ids=["contribution", "add a partner", "grant"])
def test_no_strip_below_the_buttons(base, browser, width, address, press, window, height, inside):  # noqa: F811
    ctx = browser.new_context(viewport={"width": width, "height": 800})
    ctx.route(lambda url: not url.startswith(base), lambda route: route.abort())
    page = ctx.new_page()
    try:
        page.goto(base + address)
        page.locator(press).click()
        page.wait_for_selector(f"#{window} .ui-actsright", state="visible")
        page.set_viewport_size({"width": width, "height": height if isinstance(height, int) else height[width]})
        page.wait_for_timeout(300)
        found = page.evaluate(BELOW, window)
        assert found is not None, "the window does not scroll"
        assert found[0] is inside
        if inside:
            assert found[1] == 0
        else:       # a foot of its own, below the scrolling form
            assert found[1] < 0
    finally:
        ctx.close()


@pytest.mark.parametrize("width", [1440, 400])
def test_cancel_stands_clear_of_the_contribution_windows_edge(base, browser, width):  # noqa: F811
    """It touched the window's right edge, and the form its left (#180)."""
    ctx = browser.new_context(viewport={"width": width, "height": 800})
    ctx.route(lambda url: not url.startswith(base), lambda route: route.abort())
    page = ctx.new_page()
    try:
        page.goto(base + "/sponsorsessions/record/E1?tab=contributions")
        page.locator("#ctbAddBtn").click()
        page.wait_for_selector("#ctbModal .ui-actsright", state="visible")
        left, right = page.evaluate("""() => {
          const body = document.querySelector('#ctbModal .sx__modal-body'), b = body.getBoundingClientRect();
          return [document.getElementById('ctbForm').getBoundingClientRect().left - b.left,
                  b.left + body.clientWidth - document.getElementById('ctbCancelBtn').getBoundingClientRect().right]; }""")
        if os.environ.get("FOOT_SHOTS"):
            page.screenshot(path=f"{os.environ['FOOT_SHOTS']}/contribution-{width}.png")
        assert left >= 12 and right >= 12
    finally:
        ctx.close()
