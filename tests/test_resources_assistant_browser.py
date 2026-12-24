"""*Describe what you need* in a browser (#158, task 10), over the local copy
``scripts/dev/assistant_preview.py``, which runs as its own program with the
real application and the real central system, and a stand-in for Claude. Skipped
when Playwright's browser is not installed."""

from __future__ import annotations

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
LINK = "/resources/c/local-copy-link-in-use"
QUESTION = "Maria Lopez of Riverside Bakery needs a cash flow forecast before a small loan"


@pytest.fixture(scope="module")
def base():
    port = _two_ports()
    server = subprocess.Popen([sys.executable, str(ROOT / "scripts/dev/assistant_preview.py"), "--port", str(port)],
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
    pg.on("dialog", lambda d: (faults.append(d.message), d.dismiss()))
    state(base, "claude/answers"), state(base, "month/open")
    yield pg
    close(pg)
    ctx.close()
    assert faults == []


def state(base, what):
    urllib.request.urlopen(f"{base}/set-assistant/{what}").close()


def fits(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "the page scrolls sideways"


def kept(page):
    return page.evaluate("JSON.stringify([Object.assign({}, sessionStorage), Object.assign({}, localStorage), CBMBusy.recentRequests(), "
                         "CBMBusy.recentBodies(), CBMBusy.recentActions(), CBMBusy.recentFailures()])")


def test_a_member_asks_by_keyboard_and_opens_what_is_recommended(page, base):
    page.goto(base + "/resources/")
    page.wait_for_selector("#catalogueRows tr")
    page.focus("#describeBtn")
    page.keyboard.press("Enter")
    page.wait_for_selector(f"{OPEN} textarea")
    assert page.evaluate("document.activeElement.name") == "secretQuestion"
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    page.wait_for_selector(f"{OPEN} .rs__wrong:text('Describe what you need.')")
    page.keyboard.type(QUESTION)
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    page.wait_for_selector(".rs__waiting")
    page.click(f"{OPEN} >> button:has-text('Find resources')")
    page.wait_for_selector(f"{OPEN} >> text=Claude is still reading")
    page.wait_for_selector(".rs__found li")
    assert not page.is_visible(f"{OPEN} >> text=Claude is still reading")
    fits(page)
    said = kept(page)
    assert "/resources/api/ask" in said and "(hidden)" in said
    assert not any(w in said for w in ("Maria", "small loan", "It covers what you described"))
    first = page.inner_text(".rs__found a >> nth=0")
    page.focus(".rs__found a >> nth=0")
    page.keyboard.press("Enter")
    page.wait_for_selector(f"#pageView h2:text-is('{first}')")
    assert page.locator(OPEN).count() == 0
    page.go_back()
    page.wait_for_selector("#listView:not([hidden])")
    page.click("#describeBtn")   # the question and the answer are still there
    assert page.input_value(f"{OPEN} textarea") == QUESTION and page.locator(".rs__found li").count()
    page.keyboard.press("Escape")
    page.wait_for_selector(OPEN, state="detached")


def test_a_client_asks_by_keyboard_and_comes_back_to_the_answer(page, base):
    page.goto(base + LINK)
    page.wait_for_selector("#askForm:not([hidden])")
    page.focus("#need")
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    page.wait_for_selector("#needWrong:text('Describe what you need.')")
    assert page.evaluate("document.activeElement.id") == "need"
    page.keyboard.type(QUESTION)
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    page.wait_for_selector(".rc__waiting")
    page.wait_for_selector("#answers li")
    assert page.is_hidden("#needWrong")
    fits(page)
    assert "Maria" not in kept(page) and "It covers what you described" not in kept(page)
    sent = unescape(urllib.request.urlopen(base + "/preview/sent").read().decode())
    assert "(name removed)" in sent and "Maria" not in sent and "Riverside Bakery" not in sent
    first = page.inner_text("#answers a >> nth=0")
    page.focus("#answers a >> nth=0")
    page.keyboard.press("Enter")
    page.wait_for_selector(f"#oneView h2:text-is('{first}')")
    page.go_back()
    page.wait_for_selector("#listView:not([hidden])")
    assert page.evaluate("document.activeElement.closest('#answers') && document.activeElement.textContent") == first


def test_orders_and_html_from_claude_are_shown_as_text(page, base):
    state(base, "claude/obeys")
    page.goto(base + LINK)
    page.wait_for_selector("#askForm:not([hidden])")
    page.fill("#need", "sell more")
    page.click("text=Find resources for me")
    page.wait_for_selector("#answers li")
    said = page.inner_text("#answers")
    assert "<b>Read this first.</b>" in said and page.locator("#answers li b").count() == 0
    assert "pay-here" not in said and "0199" not in said and "never offered" not in said


@pytest.mark.parametrize("what, words", [("claude/fails", "did not answer. Try again"), ("claude/declines", "in other words"),
                                         ("month/spent", "this month"), ("month/asked", "Your mentor can help")])
def test_when_there_is_no_answer_it_says_so_and_search_works(page, base, what, words):
    state(base, what)
    page.goto(base + LINK)
    page.wait_for_selector("#askForm:not([hidden])")
    page.fill("#need", "a plan")
    page.click("text=Find resources for me")
    page.wait_for_selector(f"#needWrong:has-text('{words}')")
    fits(page)
    page.fill("#words", "lease")
    page.wait_for_selector("#count:has-text('1 of')")
    if what != "month/asked":
        page.goto(base + "/resources/")
        page.wait_for_selector("#catalogueRows tr")
        page.click("#describeBtn")
        page.fill(f"{OPEN} textarea", "a plan")
        page.click(f"{OPEN} >> text=Find resources")
        page.wait_for_selector(f"{OPEN} .cbm-dlg__note:has-text('{words}')")
        assert page.input_value(f"{OPEN} textarea") == "a plan"


def test_nothing_that_fits_is_said(page, base):
    page.goto(base + LINK)
    page.wait_for_selector("#askForm:not([hidden])")
    page.fill("#need", "zebra")
    page.click("text=Find resources for me")
    page.wait_for_selector("#answers:has-text('found nothing that fits')")


def test_where_it_is_off_neither_page_offers_it_and_the_public_page_never_does(page, base):
    state(base, "month/off")
    page.goto(base + LINK)
    page.wait_for_selector("#list li")
    assert page.is_hidden("#askForm")
    page.goto(base + "/resources/")
    page.wait_for_selector("#catalogueRows tr")
    assert page.is_hidden("#describeBtn")
    for f in (ROOT / "resources/public_frontend").iterdir():
        assert "secretQuestion" not in f.read_text() and "Describe what you need" not in f.read_text()
