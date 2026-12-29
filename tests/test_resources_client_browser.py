"""A client's link in a browser (#158, task 8), over the local copy
``scripts/dev/client_link_preview.py``, which runs as its own program with the
real application and the real central system. Skipped when Playwright's browser
is not installed."""

from __future__ import annotations

import re
import subprocess
import sys
import time
import urllib.request
from html import unescape
from pathlib import Path

import pytest

from tests.browser_pages import close, local_only
from tests.test_figures_panel_heads import _browser_installed
from tests.test_resources_app_browser import OPEN, _two_ports, browser  # noqa: F401 — a fixture

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")
ON = "/resources/c/local-copy-link-in-use"


@pytest.fixture(scope="module")
def base():
    port = _two_ports()
    server = subprocess.Popen([sys.executable, str(ROOT / "scripts/dev/client_link_preview.py"), "--port", str(port)],
                              cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url, end = f"http://127.0.0.1:{port}", time.monotonic() + 90
    try:
        while True:
            try:
                urllib.request.urlopen(url + "/healthz", timeout=2).close()
                break
            except OSError:
                assert server.poll() is None and time.monotonic() < end, "the local copy did not start"
                time.sleep(0.2)
        yield url
    finally:
        server.terminate()
        server.wait(15)


@pytest.fixture(params=[1440, 400])
def page(request, base, browser):  # noqa: F811
    ctx = browser.new_context(viewport={"width": request.param, "height": 900})
    pg = ctx.new_page()
    local_only(pg, "http://127.0.0.1:")
    faults = []
    pg.on("pageerror", lambda e: faults.append(str(e)))
    yield pg
    close(pg)
    ctx.close()
    assert faults == []


def fits(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "the page scrolls sideways"


def test_the_secret_leaves_the_address_and_is_in_no_report(page, base):
    asked = []
    page.on("request", lambda r: asked.append((r.url, r.headers.get("referer", ""))))
    page.goto(base + ON)
    page.wait_for_selector("#list li")
    assert page.url.endswith("/resources/c/#local-copy-link-in-use")
    assert all("local-copy" not in u + ref for u, ref in asked if not u.endswith(ON))
    # What a defect report would carry of this page: every value busy.js keeps.
    page.click("#list a >> nth=0")
    page.wait_for_selector("#oneView:not([hidden])")
    kept = page.evaluate("JSON.stringify([Object.assign({}, sessionStorage), Object.assign({}, localStorage), "
                         "CBMBusy.recentRequests(), CBMBusy.recentBodies(), CBMBusy.recentActions(), CBMBusy.recentFailures()])")
    assert "/resources/api/client/open" in kept and "(hidden)" in kept and "local-copy" not in kept
    page.reload()   # stays on the resource, and the link still opens
    page.wait_for_selector("#oneView:not([hidden]) h2")


def test_a_client_finds_opens_rates_and_reports_by_keyboard(page, base):
    page.goto(base + ON)
    page.wait_for_selector("#list li")
    fits(page)
    assert "Ethics for mentors" not in page.inner_text("#list")
    page.focus("#words")
    page.keyboard.type("bakery")   # only what is inside the resource says so
    page.wait_for_selector("#list a:text('Business plan template')")
    page.keyboard.press("Tab")
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    page.wait_for_selector("#oneView h2:text('Business plan template')")
    fits(page)
    assert page.evaluate("document.activeElement.tagName") == "H2"
    with page.expect_response(re.compile("/open$")) as answer:
        page.click("text=Download")
    assert answer.value.json()["link"]["secretUrl"]
    page.focus("[aria-label='4 stars']")
    page.keyboard.press("Enter")
    page.wait_for_selector("text=You gave it 4 of 5 stars")
    if not page.is_visible("#note"):   # open already where this client reported one before
        page.click("summary:text('Report a problem')")
    page.click("text=Send report")
    page.wait_for_selector("#noteWrong:text('Say what is wrong')")
    page.fill("#note", "Maria Lopez: page 2 is blank")
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    page.wait_for_selector("text=Your report was sent")
    assert "(name removed): page 2 is blank" in page.inner_text(".rc__told")
    page.go_back()
    page.wait_for_selector("#listView:not([hidden])")
    assert page.evaluate("document.activeElement.textContent") == "Business plan template"


@pytest.mark.parametrize("secret, words", [("local-copy-switched-off", "switched off"), ("local-copy-past-its-time", "has ended"),
                                           ("local-copy-never-given", "does not open anything")])
def test_a_link_that_does_not_open_says_so_with_the_contact(page, base, secret, words):
    page.goto(f"{base}/resources/c/{secret}")
    page.wait_for_selector("#closedView:not([hidden])")
    said = page.inner_text("main")
    assert words in said and "hello@samplementors.example" in said and "(216) 555-0100" in said
    assert "Business plan" not in said and page.is_hidden("#listView")
    fits(page)


def test_a_mentor_sends_a_link_reads_what_stops_and_switches_it_off(page, base):
    page.goto(base + "/mentorsessions/record/E2?tab=resources")
    for n in (1, 2):
        page.click("text=Send resources link")
        page.wait_for_selector(f"{OPEN} iframe")
        assert page.is_visible(f"{OPEN} >> text=This stops the link they have now") is (n == 2)
        page.locator(f"{OPEN} iframe").scroll_into_view_if_needed()
        page.frame_locator(f"{OPEN} iframe").locator("text=Hello Dev,").wait_for()
        page.click(f"{OPEN} >> button:text-is('Send')")
        page.wait_for_selector(f"{OPEN} >> text=The link was emailed to Dev Shah")
        page.click(f"{OPEN} >> text=Close")
        page.wait_for_selector(".rl__link.is-on")
    assert page.locator(".rl__link.is-on").count() == 1
    fits(page)
    mail = unescape(urllib.request.urlopen(base + "/preview/outbox").read().decode())
    newest = re.search(r"/resources/c/([\w-]{40,})", mail)[1]
    assert newest not in page.content()
    page.click(".rl__link.is-on >> text=Switch off link")
    page.wait_for_selector(f"{OPEN} >> text=stops at once")
    page.click(f"{OPEN} >> button:text-is('Switch off link')")
    page.wait_for_selector(".rl__link.is-on", state="detached")
    page.goto(f"{base}/resources/c/{newest}")
    page.wait_for_selector("text=This link has been switched off")


def test_the_two_lists_of_what_was_opened(page, base):
    page.goto(base + "/mentorsessions/record/E1?tab=resources")
    page.wait_for_selector("#resPanel tbody tr")
    rows = page.inner_text("#resPanel tbody")
    assert "Downloaded the file" in rows and "Played the video" in rows and "Maria Lopez" in rows
    page.goto(base + "/mentoradmin/?mentor=mp-joe")
    page.click("[data-tab=__resources]")
    page.wait_for_selector("#maResources tbody tr")
    assert "Ethics for mentors" in page.inner_text("#maResources tbody")
