"""The public Resources page in a browser (#158, task 9), over the local copy
``scripts/dev/public_resources_preview.py``, which runs as its own program with
the real application and the real central system. Skipped when Playwright's
browser is not installed."""

from __future__ import annotations

import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from tests.browser_pages import close, local_only
from tests.test_figures_panel_heads import _browser_installed
from tests.test_resources_app_browser import _two_ports, browser  # noqa: F401 — a fixture

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")
PAGE = "/resources/public/"


@pytest.fixture(scope="module")
def base():
    end = time.monotonic() + 90

    def start():
        port = _two_ports()
        return f"http://127.0.0.1:{port}", subprocess.Popen(
            [sys.executable, str(ROOT / "scripts/dev/public_resources_preview.py"), "--port", str(port)],
            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url, server = start()
    try:
        while True:
            try:
                urllib.request.urlopen(url + "/healthz", timeout=2).close()
                break
            except OSError:
                assert time.monotonic() < end, "the local copy did not start"
                if server.poll() is not None:   # a test beside this one took the port first
                    url, server = start()
                time.sleep(0.2)
        yield url
    finally:
        server.terminate()
        server.wait(15)


@pytest.fixture(params=[(1440, True), (400, True), (400, False)], ids=["wide", "phone", "no scripts"])
def page(request, base, browser):  # noqa: F811
    width, scripts = request.param
    ctx = browser.new_context(viewport={"width": width, "height": 900}, java_script_enabled=scripts)
    pg = ctx.new_page()
    local_only(pg, "http://127.0.0.1:")
    pg.scripts, faults = scripts, []
    pg.on("pageerror", lambda e: faults.append(str(e)))
    yield pg
    assert ctx.cookies() == []
    close(pg)
    ctx.close()
    assert faults == []


def _arrived(page, title):
    """On the resource's page with its script run. The server sends the page
    whole, so its buttons are there before the script is; one pressed then
    leaves the page, as it does for a visitor without scripts."""
    page.wait_for_selector(f"h1:text('{title}')")
    page.wait_for_load_state("load")


def test_a_visitor_finds_and_downloads_by_keyboard(page, base):
    page.goto(base + PAGE)
    page.keyboard.press("Tab")
    assert page.locator("*:focus").inner_text() == "Skip to the resources"
    page.keyboard.press("Enter")
    page.keyboard.press("Tab")
    assert page.locator("*:focus").get_attribute("id") == "q"
    page.keyboard.type("groomer")   # only what is inside the resource says so
    page.keyboard.press("Enter")
    page.wait_for_selector("#count:text('1 of 10 resources')")
    assert "?q=groomer" in page.url
    for _ in range(3 if page.scripts else 14):   # without scripts the page opened anew, from its top
        page.keyboard.press("Tab")
        if page.locator("*:focus").inner_text() == "Break-even worksheet":
            break
    assert page.locator("*:focus").inner_text() == "Break-even worksheet"
    page.keyboard.press("Enter")
    _arrived(page, "Break-even worksheet")
    storage = f":{int(base.rsplit(':')[-1]) + 1}/"
    assert storage not in page.content(), "no address of a file in the page"
    page.keyboard.press("Tab")
    while page.locator("*:focus").inner_text() != "Download":
        page.keyboard.press("Tab")
    if page.scripts:
        with page.expect_response(re.compile("/open$")) as answer:
            page.keyboard.press("Enter")
        assert storage in answer.value.json()["link"]["secretUrl"] and answer.value.status == 200
        assert page.inner_text("#wrong") == ""
        page.click("#back")   # to the list as it was left
        page.wait_for_selector("#count:text('1 of 10 resources')")


def test_the_list_follows_what_is_typed_and_chosen(page, base):
    if not page.scripts:
        pytest.skip("the button does it")
    page.goto(base + PAGE)
    page.select_option("#category", "Money and funding")
    page.wait_for_selector("#count:text('4 of 10 resources')")
    page.fill("#q", "loan")
    page.wait_for_selector("#count:text('1 of 10 resources')")
    page.fill("#q", "zebra")
    page.wait_for_selector("#count:text('Nothing fits')")


def test_a_video_plays_in_the_page(page, base):
    if not page.scripts:
        pytest.skip("the browser is sent to the video")
    page.goto(base + PAGE)
    page.click("text=Reading a profit and loss statement")
    _arrived(page, "Reading a profit and loss statement")
    page.click("text=Play video")
    page.wait_for_selector("video")
    page.wait_for_function("document.querySelector('video').readyState > 0")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_a_problem_is_said_beside_the_button_and_the_page_never_goes_blank(page, base):
    page.goto(base + PAGE)
    page.click("text=Registering a business in Ohio")
    _arrived(page, "Registering a business in Ohio")
    try:
        urllib.request.urlopen(base + "/set/central/down").close()
        page.click("text=Download")
        page.wait_for_selector("text=Resources are unavailable for the moment")
        page.goto(base + PAGE)
        assert page.is_visible("nav >> text=Mentoring") and page.is_visible("text=Try again in a few minutes")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    finally:
        urllib.request.urlopen(base + "/set/central/up").close()
    page.click("a:text('Try again')")
    page.wait_for_selector("#list li")
