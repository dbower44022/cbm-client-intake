"""The verification and repair of defects on the Reports screen
(prds/170-defect-resolution-plan.md, task 2) in a real browser, over the local
copy ``scripts/dev/defect_repairs_preview.py``, and what its page script may
and may not write. Nothing live is touched; the browser's part is skipped when
Playwright's browser is not installed."""

from __future__ import annotations

import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from tests.browser_pages import close, local_only, two_ports
from tests.test_cleveland_reports_browser import _browser_installed

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = (ROOT / "central/frontend/repairs.js").read_text()
in_browser = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")
PLAN, REPAIR, FULL, CODE = ("The list of partners is empty", "Saving a session loses the notes", "The calendar shows the wrong day",
                            "The <b>title</b> of a report with <img src=x onerror=alert(1)> in it")


def test_the_script_writes_no_page_code_disables_nothing_and_opens_no_browser_dialog():
    for never in ("innerHTML", "insertAdjacentHTML", "outerHTML", "document.write", ".disabled", "window.confirm", "alert(", "prompt("):
        assert never not in SCRIPT, never
    # The filter is declared for the shared toolbar; the page draws none (UI-31).
    assert '{ key: "repairs", label: "Verification and repair", kind: "several"' in SCRIPT
    assert 'el("select"' not in SCRIPT


@pytest.fixture(scope="module")
def base():
    port = two_ports()
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts/dev/defect_repairs_preview.py"), "--port", str(port)],
                            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://localhost:{port}"
    try:
        for _ in range(480):
            try:
                urllib.request.urlopen(url + "/central/dev/", timeout=5).read()
                break
            except OSError:
                assert proc.poll() is None, "the local copy stopped"
                time.sleep(0.25)
        else:
            raise AssertionError("the local copy did not start")
        yield url
    finally:
        proc.terminate()
        proc.wait(10)


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture(params=[1700])
def page(request, browser, base):
    ctx = browser.new_context(viewport={"width": request.param, "height": 1000})
    page = ctx.new_page()
    local_only(page, base)
    page.failures = []
    page.on("pageerror", lambda e: page.failures.append(str(e)))
    page.on("dialog", lambda d: page.failures.append("a browser dialog: " + d.message))
    page.goto(base + "/central/dev/again")
    yield page
    assert page.failures == []
    close(page)
    ctx.close()


def _as(page, base, who):
    page.goto(f"{base}/central/dev/as/{who}")
    page.goto(f"{base}/central/?view=reports")


def _open(page, base, title, who="dana"):
    _as(page, base, who)
    page.locator("#reportsRows a.cs__name", has_text=title).first.click()
    page.click("#rpTabs button:text-is('Verification')")
    page.wait_for_selector("#rpBody .cs__panel")


def _press(page, label):
    page.click(f"#rpBody button:text-is('{label}')")
    page.wait_for_selector("dialog[open]")
    return page.inner_text("dialog[open]")


def _do(page, label):
    page.click(f"dialog[open] button:text-is('{label}')")


@in_browser
@pytest.mark.parametrize("page", [1700, 420], indirect=True)
def test_a_developer_approves_a_plan_and_later_the_repair(page, base):
    _open(page, base, PLAN)
    assert "Plan waits for a Developer" in page.inner_text("#rpBody")
    text = _press(page, "Approve the plan")
    assert "version 2 of the plan" in text and "Nothing is released" in text
    _do(page, "Approve the plan")
    page.wait_for_selector("#rpBody >> text=Plan approved; the repair waits to start")
    assert "already approved by Dana" in _press(page, "Approve the plan")
    _do(page, "Close")
    assert page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0
    # The program makes the repair.
    page.goto(base + "/central/dev/work")
    _open(page, base, PLAN)
    assert "Repair waits for a Developer" in page.inner_text("#rpBody") and "Not in the plan" in page.inner_text("#rpBody")
    assert page.evaluate("[...document.querySelectorAll('.cs__rpshots img')].length") == 2
    _press(page, "See every line that changed")
    page.wait_for_selector("dialog[open] .cs__rpadd")
    _do(page, "Close")
    assert "tests/fakes.py" in _press(page, "Approve the repair")
    _do(page, "Approve the repair")
    page.wait_for_selector("#rpBody >> text=Repair approved for release")
    assert page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0


@in_browser
def test_returning_needs_a_comment_and_typing_is_not_lost(page, base):
    _open(page, base, REPAIR)
    _press(page, "Return the repair")
    _do(page, "Return the repair")
    assert "Write what should change." in page.inner_text("dialog[open]")
    page.fill("dialog[open] textarea", "Keep the order")
    _do(page, "Cancel")
    assert "Discard what you wrote?" in page.inner_text("dialog[open]")
    _do(page, "Return the repair")
    page.wait_for_selector("#rpBody >> text=Keep the order")


@in_browser
def test_the_support_team_releases_the_full_report_and_a_button_that_cannot_act_says_why(page, base):
    _open(page, base, FULL, "sam")
    assert page.locator("#rpBody button:disabled").count() == 0
    text = _press(page, "Release the full report")
    assert "the screenshot" in text and "one verification" in text
    _do(page, "Release the full report")
    page.wait_for_selector("#rpBody >> text=Waiting to be verified")
    assert "already has this report" in _press(page, "Verify again")
    _do(page, "Close")
    _open(page, base, PLAN, "sam")
    assert "is for a Developer" in _press(page, "Approve the plan")
    _do(page, "Close")
    assert "has not asked for the full report" in _press(page, "Release the full report")
    _do(page, "Close")
    _press(page, "See what Claude reads")
    page.wait_for_selector("dialog[open] >> text=Left out whole")
    text = page.inner_text("dialog[open]")
    assert "Hazel" not in text and "Maple" not in text and "216.555" not in text and "[telephone number]" in text


@in_browser
def test_what_waits_is_a_filter_of_the_shared_toolbar_and_the_panel_tells_the_money(page, base):
    _as(page, base, "dana")
    page.wait_for_selector("#repairsPanel li")
    panel = page.inner_text("#repairsPanel")
    assert "of $50.00 spent in" in panel and "The program was last heard from" in panel and REPAIR in panel
    page.click("#repairsPanel button:text-is('Allow one more run')")
    assert "no permission is needed" in page.inner_text("dialog[open]")
    _do(page, "Close")
    page.click("#reportsBar button:text-is('Filter')")
    page.click(".cbm-bar__box[aria-label^='Verification and repair']")
    page.click(".cbm-bar__drop:not([hidden]) >> text=Waits for a Developer")
    page.wait_for_function("document.querySelectorAll('#reportsRows tr').length === 3")
    assert "Filtered by: Verification and repair" in page.inner_text("#reportsBar")


@in_browser
def test_text_that_looks_like_page_code_is_shown_as_text(page, base):
    _open(page, base, CODE)
    body = page.inner_text("#rpBody")
    assert "<b>Opened</b> the page." in body and "<img src=x onerror=alert(2)> is shown as text." in body
    assert page.locator("#rpBody img, #rpBody b, #rpTitle img, #repairsPanel img").count() == 0
    assert "broken" not in page.title()


@in_browser
def test_a_member_and_an_administrator_see_none_of_it(page, base):
    for who in ("mia", "ada"):
        page.goto(f"{base}/central/dev/as/{who}")
        page.goto(f"{base}/central/?view=reports")
        page.wait_for_selector("#memberView:not([hidden]), #pageView:not([hidden])")
        page.wait_for_timeout(300)
        assert page.is_hidden("#repairsPanel") and "Verification" not in page.inner_text("main")


@in_browser
def test_switched_off_the_screen_is_as_it_was(page, base):
    import json

    def off(route):
        answer = route.fetch()
        route.fulfill(response=answer, body=json.dumps({**answer.json(), "repairsOn": False}))

    page.route("**/central/api/session", off)
    _as(page, base, "dana")
    page.wait_for_selector("#reportsRows tr")
    assert page.is_hidden("#repairsPanel") and "Verification" not in page.inner_text("#reportsGrid thead")
    page.click("#reportsBar button:text-is('Filter')")
    page.wait_for_selector("main >> text=Target release")
    assert "Verification and repair" not in page.inner_text("main")
    page.locator("#reportsRows a.cs__name").first.click()
    page.wait_for_selector("#rpTabs button")
    assert page.inner_text("#rpTabs").split("\n") == ["Overview", "Details", "Conversation", "Internal notes", "History"]
