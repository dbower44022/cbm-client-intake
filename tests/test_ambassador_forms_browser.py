"""The event and success story forms in a real browser (topic 172 item 3), fed
by the local copy ``scripts/dev/ambassador_preview.py`` (nothing live is
touched); skipped when Playwright's browser is not installed."""

from __future__ import annotations

import subprocess
import sys
import time
import urllib.request

import pytest

from tests.browser_pages import close, local_only, two_ports
from tests.test_cleveland_reports_browser import ROOT, _browser_installed, browser  # noqa: F401

pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")
EVENT, STORY, MADE = "Represented us at an event", "Identified a success story", "Made a community introduction"


@pytest.fixture(scope="module")
def base():
    port = two_ports()
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts/dev/ambassador_preview.py"), "--port", str(port)],
                            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://localhost:{port}"
    try:
        for _ in range(240):
            try:
                urllib.request.urlopen(url + "/healthz", timeout=2).read()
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


@pytest.fixture(params=[1440, 400])
def page(request, browser, base):  # noqa: F811
    pg = browser.new_page(viewport={"width": request.param, "height": 900})
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    local_only(pg, base)
    yield pg
    assert pg.errors == []
    assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth")
    close(pg)


def _form(page, base, fields="all"):
    page.goto(f"{base}/ambassador/?fields={fields}")
    page.wait_for_selector("#formView:not([hidden])")


def _pick(page, activity):
    page.click(f'[data-act="{activity}"]')


def _save(page):
    page.click("#saveBtn")


def test_an_event_asks_for_a_person_only_after_yes(page, base):
    _form(page, base)
    _pick(page, EVENT)
    assert page.is_visible("#eventName") and page.is_visible("#eventGrid #zipCode")
    assert not page.is_visible("#cEmail")
    _save(page)
    assert page.inner_text("#formError") == "Type the event's name."
    assert page.evaluate("document.activeElement.id") == "eventName"
    # By keyboard: the questions in the order they read, and Yes opens the block.
    page.keyboard.type("Fall Fair")
    order = []
    for _ in range(4):
        page.keyboard.press("Tab")
        order.append(page.evaluate("document.activeElement.id || document.activeElement.dataset.met"))
    assert order == ["eventHost", "zipCode", "peopleReached", "yes"]
    page.keyboard.press("Enter")
    assert page.is_visible("#cEmail")
    page.fill("#cOrg", "The chamber")
    _save(page)
    assert "their email address or their name" in page.inner_text("#formError")
    page.click('[data-met="no"]')
    page.click('[data-fu="no"]')
    with page.expect_request("**/reports") as req:
        _save(page)
    sent = req.value.post_data_json
    assert sent["contact"] is None and sent["eventName"] == "Fall Fair" and "storyText" not in sent
    page.wait_for_selector("#doneView:not([hidden])")


def test_a_story_is_told_and_its_person_stays_in_sight(page, base):
    _form(page, base)
    _pick(page, MADE)
    assert page.is_visible("#titlePhoneZip #zipCode") and not page.is_visible("#metQ")
    page.fill("#cOrg", "Harbor Bakery")
    page.fill("#zipCode", "44113")
    _pick(page, EVENT)                         # someone typed is never put out of sight
    assert page.is_visible("#cOrg") and page.input_value("#zipCode") == ""
    _pick(page, STORY)
    assert page.inner_text("#contactLegend").startswith("Whose story is it?")
    assert not page.is_visible("#kindQ") and not page.is_visible("#eventName")
    page.fill("#storyText", "They hired four people.")
    _pick(page, MADE)
    _pick(page, STORY)
    assert page.input_value("#storyText") == "They hired four people."   # kept
    _save(page)                                # the sharing question is required
    assert "Choose Not asked if you do not know" in page.inner_text("#formError")
    assert page.evaluate("document.activeElement.dataset.consent") == "Yes"
    page.click('[data-consent="Not asked"]')
    page.click('[data-fu="no"]')
    with page.expect_request("**/reports") as req:
        _save(page)
    sent = req.value.post_data_json
    assert sent["contact"]["organization"] == "Harbor Bakery" and sent["personKind"] == ""
    assert sent["storyConsent"] == "Not asked"
    page.wait_for_selector("#doneView:not([hidden])")


def test_without_the_fields_the_note_asks(page, base):
    _form(page, base, "both")
    for activity, words in ((EVENT, "which event it was"), (STORY, "what happened")):
        _pick(page, activity)
        assert not page.is_visible("#eventName") and not page.is_visible("#storyText")
        assert not page.is_visible("#cEmail") and page.is_visible("#metQ")
        assert words in page.inner_text("#noteHelp").lower()
        page.click('[data-fu="no"]')
        _save(page)
        assert words in page.inner_text("#formError")


def test_the_correct_window_holds_the_answers_and_says_what_it_removes(page, base):
    _form(page, base)
    page.locator("#mineBody tr", has_text="Spring Small Business Fair").locator("button").click()
    assert page.input_value("#editEventName") == "Spring Small Business Fair"
    assert page.input_value("#editPeople") == "40" and not page.is_visible("#editStoryText")
    page.select_option("#editType", STORY)
    assert "removes the event's details" in page.inner_text("#editClears")
    page.click("#editSave")
    assert "what happened" in page.inner_text("#editError")
    page.fill("#editStoryText", "They hired four people.")
    page.click("#editSave")
    assert "Choose Not asked" in page.inner_text("#editError")
    assert page.evaluate("document.activeElement.id") == "editConsent"
    page.click("#editCancel")


def test_the_reviewer_reads_first_that_a_story_may_not_be_shared(page, base):
    page.goto(f"{base}/ambassador/review/?fields=all")
    row = page.locator("#reviewBody tr", has_text="Corner Print Studio").first
    assert "Do not share yet: not asked" in row.inner_text() and "Success story" in row.inner_text()
    row.focus()
    page.keyboard.press("Enter")
    assert page.inner_text("#storyShare") == "Do not share this story yet. They have not been asked."
    assert not page.is_visible("#contactSection")
    title, share, facts = (page.locator(s).bounding_box()["y"] for s in ("#detailTitle", "#storyShare", "#detailList"))
    assert title < share < facts
    # Answered here: the other window size reads the same local copy.
    page.route("**/seen", lambda route: route.fulfill(json={"status": "ok"}))
    with page.expect_request("**/seen"):
        page.click("#storySeenBtn")
    page.wait_for_selector("#detailOk:not([hidden])")
    assert page.inner_text("#detailOk") == "Marked as seen."
