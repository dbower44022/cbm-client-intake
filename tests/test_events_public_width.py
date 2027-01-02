"""The public events pages fit the window (#171): the banner across the
programme page and the picture at the top of an event's page are full width
with padding, and stood 48 pixels past the edge.

The real pages over a stand-in CRM, served by a process of its own (this file
run as a program) and opened in headless Chromium; skipped when Playwright's
browser is not installed."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.browser_pages import close, local_only  # noqa: E402
from tests.test_window_messages import _browser_installed  # noqa: E402

pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")

PICTURE = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='1600' height='900'%3E"
           "%3Crect width='1600' height='900' fill='teal'/%3E%3C/svg%3E")


@pytest.fixture(scope="module")
def base():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = subprocess.Popen([sys.executable, __file__, str(port)], cwd=ROOT,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(600):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=5).close()
                break
            except OSError:
                assert server.poll() is None, "the local copy stopped"
                time.sleep(0.1)
        else:
            raise AssertionError("the local copy did not start")
        yield f"http://127.0.0.1:{port}"
    finally:
        server.terminate()
        server.wait(10)


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.mark.parametrize("width", [1440, 400])
@pytest.mark.parametrize("path", ["/webinars/", "/webinars/grant-writing-basics"])
def test_a_public_events_page_does_not_scroll_sideways(base, browser, path, width):
    page = browser.new_page(viewport={"width": width, "height": 900})
    local_only(page, base)
    page.goto(base + path)
    if path != "/webinars/":     # the event's own picture, where it has one
        page.wait_for_selector("#eventBody", state="visible")
        page.evaluate("src => { const i = document.getElementById('hero'); i.src = src; i.hidden = false; }", PICTURE)
    seen = page.evaluate("""() => {
      const hero = document.querySelector('.pub__hero, #hero'), r = hero.getBoundingClientRect(),
            box = hero.parentElement.getBoundingClientRect(), last = hero.lastElementChild;
      return {over: document.documentElement.scrollWidth - innerWidth,
              middle: r.x + r.width / 2 - box.x - box.width / 2,
              cut: last ? Math.max(0, last.getBoundingClientRect().bottom - r.bottom) : 0}; }""")
    close(page)
    assert seen["over"] <= 0 and abs(seen["middle"]) < 1 and seen["cut"] == 0


@pytest.mark.parametrize("width", [1440, 400])
def test_an_events_picture_has_no_frame(base, browser, width):
    page = browser.new_page(viewport={"width": width, "height": 900})
    local_only(page, base)
    page.goto(base + "/webinars/grant-writing-basics")
    page.wait_for_selector("#eventBody", state="visible")
    assert not page.is_visible("#hero")                      # none given: nothing is drawn
    page.evaluate("src => { const i = document.getElementById('hero'); i.src = src; i.hidden = false; }", PICTURE)
    look = page.evaluate("""() => { const s = getComputedStyle(document.getElementById('hero'));
      return [s.padding, s.backgroundColor]; }""")
    if os.environ.get("EVENT_SHOTS"):
        page.screenshot(path=f"{os.environ['EVENT_SHOTS']}/event-picture-{width}.png")
    close(page)
    assert look == ["0px", "rgba(0, 0, 0, 0)"]


def _serve(port: int) -> None:
    import uvicorn

    from tests.test_events_public import build
    from tests.test_events_service import make_event

    client, _ = build(pytest.MonkeyPatch(), events=[make_event()])
    uvicorn.run(client.app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    _serve(int(sys.argv[1]))
