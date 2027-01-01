"""The Reminders, a received shared template, its local version and the two
wordings side by side (prds/179-review-email-templates-plan.md, tasks 3 and 5)
in a real browser, over ``scripts/dev/shared_templates_preview.py``. Nothing
live is touched; skipped when Playwright's browser is not installed."""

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
pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")
EDITOR = "/shared/template-editor.html"


@pytest.fixture(scope="module")
def base():
    port = two_ports()
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts/dev/shared_templates_preview.py"), "--port", str(port)],
                            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://localhost:{port}"
    try:
        for _ in range(480):
            try:
                urllib.request.urlopen(url + "/dev/", timeout=5).read()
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
    page.goto(base + "/dev/again")
    yield page
    assert page.failures == []
    close(page)
    ctx.close()


def _as(page, base, who, path=EDITOR):
    page.goto(f"{base}/dev/as/{who}")      # signs in; ``local_only`` follows its redirect itself
    page.goto(base + path)


def _open(page, name):
    page.click(f"#gridBody .te__link:text-is('{name}')")
    page.wait_for_function("n => document.getElementById('tName').textContent === n", arg=name)


def _pop(page):
    page.wait_for_selector("#dlg[open]")
    return page.inner_text("#dlg")


def _menu(page, item):
    page.click("#otherBtn")
    page.click(item)


def test_the_reminders_open_what_they_name_and_can_be_dismissed(page, base):
    _as(page, base, "ana", "/")
    page.wait_for_selector(".home2__need")
    page.wait_for_function("document.querySelectorAll('.home2__need').length === 4")
    said = [r.inner_text() for r in page.query_selector_all(".home2__need")]
    assert [s.split("\n")[0].strip() for s in said] == ["Review", "Review", "Template", "Wording"]
    links = page.eval_on_selector_all(".home2__need a", "all => all.map(a => a.getAttribute('href'))")
    page.get_by_label("Dismiss: Year-end thank you").click()
    page.wait_for_function("document.querySelectorAll('.home2__need').length === 3")
    page.goto(base + links[0])
    page.wait_for_function("document.getElementById('tName').textContent === 'Client survey invitation'")
    page.goto(base + links[3])
    assert "Your version and the shared wording" in _pop(page)


@pytest.mark.parametrize("page", [1700, 420], indirect=True)
def test_a_local_version_is_made_through_the_chapters_review(page, base):
    _as(page, base, "ana")
    _open(page, "Client welcome")
    assert "Shared template · revision 1" in page.inner_text("#sharedLine")
    _menu(page, "#localItem")
    assert "no longer receives the network's improvements" in _pop(page)
    page.click("#dlgFoot button:text-is('Make a local version')")
    page.wait_for_function("document.getElementById('draftLine').innerText.startsWith('Draft')")
    page.fill("#fSubject", "Our own welcome")
    page.click("#saveBtn")
    page.wait_for_function("document.getElementById('draftLine').innerText.includes('version 2')")
    page.click("#sendBtn")
    page.get_by_label("Rey Reviewer").check()
    page.click("#dlgFoot button:text-is('Send for review')")
    page.wait_for_function("document.getElementById('dlg').innerText.includes('Emailed: Rey Reviewer.')")
    _as(page, base, "rey")
    _open(page, "Client welcome")
    page.click("#approveBtn")
    page.click("#dlgFoot button:text-is('Approve')")
    page.wait_for_function("document.getElementById('draftLine').innerText.startsWith('Approved')")
    page.wait_for_selector("#dlg:not([open])", state="attached")
    page.click("#releaseBtn")
    page.click("#dlgFoot button:text-is('Release')")
    page.wait_for_function("document.getElementById('sharedLine').innerText.includes('Local version')")
    page.goto(base + "/dev/mail")
    assert "rey.reviewer@riverside.example" in page.inner_text("body")
    # The network's next revision does not touch it, and is compared.
    page.goto(base + "/dev/next")
    _as(page, base, "ana")
    _open(page, "Client welcome")
    assert page.input_value("#fSubject") == "Our own welcome" and "New shared wording · revision 2" in page.inner_text("#sharedLine")
    _menu(page, "#compareItem")
    said = _pop(page)
    assert "Our own welcome" in said and "Shared, revision 2" in said
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "the page scrolls sideways"
    page.click("#dlgFoot button:text-is('Use the shared one')")
    page.wait_for_function("document.getElementById('sharedLine').innerText.includes('Shared template · revision 2')")
    assert page.input_value("#fSubject") == "Welcome to [[orgName]], {Person.firstName}"


def test_a_change_typed_into_a_shared_template_asks_first(page, base):
    _as(page, base, "ana")
    _open(page, "Client welcome")
    page.fill("#fSubject", "Typed")
    page.click("#saveBtn")
    assert "Make a local version of" in _pop(page)
    page.click("#dlgFoot button:text-is('Cancel')")
    assert page.input_value("#fSubject") == "Typed" and "No draft" in page.inner_text("#draftLine")


def test_keep_ours_and_the_answers_that_explain(page, base):
    _as(page, base, "ana")
    _open(page, "Session follow-up")
    _menu(page, "#localItem")
    assert "local version already" in _pop(page)
    page.click("#dlgFoot button")
    _menu(page, "#compareItem")
    page.wait_for_selector("#dlgFoot button:text-is('Keep ours')")
    page.click("#dlgFoot button:text-is('Keep ours')")
    page.wait_for_function("!document.getElementById('sharedLine').innerText.includes('New shared wording')")
    page.wait_for_selector("#dlg:not([open])", state="attached")
    page.click("#backBtn")
    _open(page, "Client survey invitation")
    assert page.is_hidden("#sharedLine")
    _menu(page, "#compareItem")
    assert "not a shared template" in _pop(page)
