"""The central system's Email templates tab
(prds/179-review-email-templates-plan.md, task 4) in a real browser, over the
local copy ``scripts/dev/central_templates_preview.py``. Nothing live is
touched; skipped when Playwright's browser is not installed."""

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


@pytest.fixture(scope="module")
def base():
    port = two_ports()
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts/dev/central_templates_preview.py"), "--port", str(port)],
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
    page.goto(base + "/central/dev/again")
    yield page
    assert page.failures == []
    close(page)
    ctx.close()


def _as(page, base, who, query="view=templates"):
    page.goto(f"{base}/central/dev/as/{who}")      # signs in; ``local_only`` follows its redirect itself
    page.goto(f"{base}/central/?{query}")


def _open(page, name):
    page.click(f"#shared-gridBody .te__link:text-is('{name}')")
    page.wait_for_selector("#shared-editView:not([hidden])")
    page.wait_for_function("n => document.getElementById('shared-tName').textContent === n", arg=name)


def _pop(page):
    page.wait_for_selector("#shared-dlg[open]")
    return page.inner_text("#shared-dlg")


def test_the_role_is_needed_and_said_in_words(page, base):
    _as(page, base, "ada")
    page.wait_for_selector("#templatesNoRole:not([hidden])")
    assert "Marketing role" in page.inner_text("#templatesNoRole")
    # Nothing of the editor was fetched for her, and the other tabs work.
    assert page.evaluate("typeof window.CBMTemplateEditor") == "undefined"
    page.click("#tabPeople")
    page.wait_for_selector("#peopleBody tr")
    assert page.is_hidden("#templatesView")


@pytest.mark.parametrize("page", [1700, 420], indirect=True)
def test_an_author_writes_and_someone_else_approves_and_releases(page, base):
    _as(page, base, "ana")
    page.click("#shared-newBtn")
    page.fill("#shared-fName", "Spring greeting")
    page.fill("#shared-fSubject", "Spring at [[orgName]]")
    page.click("#shared-saveBtn")
    page.wait_for_function("document.getElementById('shared-draftLine').innerText.includes('version 1')")
    page.click("#shared-approveBtn")
    assert "You wrote part of this draft" in _pop(page)
    page.click("#shared-dlgFoot button")
    page.click("#shared-sendBtn")
    page.click("#shared-dlgFoot button:text-is('Send for review')")
    page.wait_for_function("document.getElementById('shared-draftLine').innerText.startsWith('In review')")
    draft = page.url.split("draft=")[1]
    # Rey opens it by its address, as a Reminder will.
    _as(page, base, "rey", f"view=templates&draft={draft}")
    page.wait_for_selector("#shared-editView:not([hidden])")
    page.click("#shared-approveBtn")
    page.click("#shared-dlgFoot button:text-is('Approve')")
    page.wait_for_function("document.getElementById('shared-draftLine').innerText.startsWith('Approved')")
    page.wait_for_selector("#shared-dlg:not([open])", state="attached")
    page.click("#shared-releaseBtn")
    assert "becomes revision 1 of this shared template" in _pop(page)
    page.click("#shared-dlgFoot button:text-is('Release')")
    page.wait_for_function("document.getElementById('shared-draftLine').innerText.includes('revision 1')")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "the page scrolls sideways"


def test_marking_up_posts_a_picture_of_the_filled_draft(page, base):
    _as(page, base, "rey")
    _open(page, "Session follow-up")
    page.click("text=Mark up this template")
    page.wait_for_selector(".cbm-pic__img", timeout=20000)
    page.wait_for_function("document.querySelector('.cbm-pic-dlg').getAnimations().length === 0")
    page.get_by_label("Comment", exact=True).fill("Please look at this.")
    page.click(".cbm-dlg__btn--main")
    page.wait_for_selector(".cbm-pic", state="detached")
    page.wait_for_function("(() => { const i = [...document.querySelectorAll('.cbm-talk__img')].pop(); if (!i) return false; i.scrollIntoView(); return i.complete && i.naturalWidth > 100; })()")
    assert "/central/api/email-templates/comments/" in page.locator(".cbm-talk__img").last.get_attribute("src")


def test_what_every_refusal_says(page, base):
    _as(page, base, "rey")
    _open(page, "Workshop invitation")
    assert "Cannot be released as it is" in page.inner_text("#shared-draftLine")
    page.click("#shared-releaseBtn")
    assert "“Riverside Business Mentors”" in _pop(page) and "[[orgName]]" in _pop(page)
    page.click("#shared-dlgFoot button")
    page.click("#shared-otherBtn")
    page.click("#shared-deleteItem")
    assert "Nothing to retire" in _pop(page)
    page.click("#shared-dlgFoot button")
    for b in page.query_selector_all("#templatesView button.cbm-button"):
        assert b.is_enabled()


def test_a_template_names_the_chapters_with_a_local_version_and_is_retired(page, base):
    _as(page, base, "ana")
    _open(page, "Client welcome")
    line = page.inner_text("#shared-draftLine")
    assert "revision 2" in line and "Lakeside Mentors, since" in line and "Harbor City Mentors, since" in line
    page.click("#shared-previewBtn")
    page.wait_for_function("document.querySelector('#shared-dlgBody').innerText.includes('For Jordan Example')")
    assert "Filled when the email is sent, not here: [[orgName]]" in _pop(page)
    page.click("#shared-dlgFoot button")
    page.click("#shared-otherBtn")
    page.click("#shared-deleteItem")
    assert "No chapter loses this template" in _pop(page)
    page.click("#shared-dlgFoot button:text-is('Retire the template')")
    page.wait_for_selector("#shared-listView:not([hidden])")
    page.wait_for_function("!document.getElementById('shared-gridBody').innerText.includes('Client welcome')")


def test_what_was_typed_is_still_there_after_another_tab(page, base):
    _as(page, base, "ana")
    _open(page, "Partner introduction")
    page.fill("#shared-fSubject", "Half typed")
    page.click("#tabReports")
    assert page.is_hidden("#templatesView") and "id=" not in page.url
    page.click("#tabTemplates")
    page.wait_for_function("location.search.includes('id=')")
    assert page.input_value("#shared-fSubject") == "Half typed"
    page.click("#shared-backBtn")
    assert "Leave without saving" in _pop(page)
