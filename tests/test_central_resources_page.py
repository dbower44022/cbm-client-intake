"""The Resources tab in a real browser (#158, task 6), fed by its local copy,
``scripts/dev/central_resources_preview.py``, run as a program of its own.
Skipped where Playwright's browser is not installed."""

from __future__ import annotations

import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from tests.browser_pages import close, local_only
from tests.test_central_resources_checks import GOOD
from tests.test_datetime_half_filled import _chromium_ready

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not _chromium_ready(), reason="Playwright's Chromium is not installed")
DLG = "dialog.cs__dlg[open]"
#: The new version's transcript; the published one's is further down the page.
NEW = ".cbm-panel:has-text('The new video') .rs__file:has-text('Transcript')"


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def base():
    """A copy of its own for each test, because each changes what it holds."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    p = subprocess.Popen([sys.executable, "scripts/dev/central_resources_preview.py", "--port", str(port)], cwd=ROOT,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    for _ in range(240):
        try:
            urllib.request.urlopen(url + "/healthz", timeout=1)
            break
        except OSError:
            assert p.poll() is None, "the local copy stopped"
            time.sleep(0.25)
    yield url
    p.terminate()
    p.wait(timeout=20)


class Tab:
    def __init__(self, browser, base, who="both", width=1440):
        self.page = browser.new_page(viewport={"width": width, "height": 900})
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        local_only(self.page, base)
        # Signed in first: a fetch made here follows the redirect, and the page
        # would keep the address it began with.
        assert self.page.request.get(f"{base}/central/dev/as/{who}").ok
        self.page.goto(f"{base}/central/?view=resources")
        self.page.wait_for_selector("#resTabs button")
        self.page.wait_for_load_state("networkidle")

    def part(self, name):
        self.page.locator("#resTabs button", has_text=name).click()

    def open(self, title):
        self.page.locator("a.cs__name:visible", has_text=title).first.click()
        self.page.wait_for_selector(f"#resPage h2:has-text('{title}')")

    def press(self, label, where="#resPage"):
        self.page.locator(f"{where} button:visible", has_text=label).first.click()

    def says(self):
        self.page.wait_for_selector(DLG)
        return self.page.locator(DLG).inner_text()

    def refused(self, label, words):
        """The button is live, and says why it cannot act."""
        self.press(label)
        assert words in self.says(), label
        self.press("Close", DLG)
        self.page.wait_for_selector(DLG, state="detached")

    def done(self):
        assert not self.errors
        assert self.page.evaluate("document.querySelectorAll('#resourcesView button[disabled]').length") == 0
        close(self.page)


def test_a_reviewer_reads_corrects_and_approves(browser, base):
    t = Tab(browser, base)
    p = t.page
    t.open("Reading a profit and loss")
    assert "This video has no transcript" in p.inner_text("#resPage")
    t.press("Play the video")
    p.wait_for_function("document.querySelector('dialog video') && document.querySelector('dialog video').duration > 1")
    p.keyboard.press("Escape")
    p.wait_for_selector(DLG, state="detached")
    t.refused("Approve", "Write the summary first")
    t.press("Draft with Claude")
    assert "The draft is ready" in t.says()
    t.press("Close", DLG)
    p.fill(".rs__summary", "A walk through a profit and loss statement.")
    assert "Not saved yet" in p.inner_text(".rs__state")
    # What is typed survives going away and coming back.
    t.part("Categories")
    t.part("Submissions")
    t.open("Reading a profit and loss")
    assert p.input_value(".rs__summary") == "A walk through a profit and loss statement."
    t.press("Approve")
    p.fill(f"{DLG} textarea", "Please send a transcript when you have one.")
    t.press("Approve", DLG)
    p.wait_for_selector("#resPage h2 .cs__status:has-text('Approved')")
    p.wait_for_selector("#resTabs button:has-text('3 waiting')")
    t.press("Open the network's resource")
    p.wait_for_selector("#resPage h2 .cs__status:has-text('Published')")
    assert "A walk through a profit and loss statement." in p.inner_text("#resPage")
    p.go_back()
    p.wait_for_selector("#resPage h2 .cs__status:has-text('Approved')")
    t.refused("Decline", "already been decided")
    t.done()


def test_their_own_chapters_submission_is_read_and_not_decided(browser, base):
    t = Tab(browser, base, "committee")
    t.open("First meeting checklist")
    for label in ("Approve", "Return with a note", "Decline", "Save the summary"):
        t.refused(label, "a Committee member of another chapter decides it")
    with t.page.context.expect_page() as opened:
        t.press("Open the file")
    opened.value.close()
    t.part("Administration")
    assert "for central services administrators" in t.says()
    t.press("Close", DLG)
    t.done()


def test_returning_needs_the_reason(browser, base):
    t = Tab(browser, base)
    t.open("Twelve-month cash flow")
    t.press("Return with a note")
    t.press("Return to the chapter", DLG)
    assert "Write the note first" in t.says()
    t.page.fill(f"{DLG} textarea", "Two typing errors on the first sheet.")
    t.press("Return to the chapter", DLG)
    t.page.wait_for_selector("#resPage h2 .cs__status:has-text('Returned')")
    assert "belongs to Lakeside Mentors again" in t.page.inner_text("#resPage")
    assert t.page.locator(".rs__summary").count() == 0
    t.done()


def test_a_revision_from_a_refused_transcript_to_publishing(browser, base):
    t = Tab(browser, base)
    p = t.page
    t.part("Network resources")
    t.open("Ethics for mentors")
    assert "not plain text" in p.inner_text("#resPage")
    t.refused("Publish the revision", "The transcript was refused. Replace it or remove it")
    t.refused("Prepare a revision", "already started")
    t.press("Remove the transcript")
    t.press("Remove the transcript", DLG)
    p.wait_for_selector("text=This video has no transcript")
    # A new one is sent, checked by the application's own rules, and passes on screen by itself.
    p.fill(".rs__summary", "Typed while the check runs.")
    t.press("Send the transcript")
    p.set_input_files(f"{DLG} input[type=file]", {"name": "ethics.exe", "mimeType": "", "buffer": b"MZ"})
    t.press("Send the transcript", DLG)
    assert "A transcript is a text or caption file" in t.says()
    p.set_input_files(f"{DLG} input[type=file]", {"name": "Ethics.VTT", "mimeType": "", "buffer": GOOD["vtt"]})
    t.press("Send the transcript", DLG)
    p.wait_for_selector(f"{NEW} >> text=Being checked")
    t.refused("Publish the revision", "still being checked")
    p.wait_for_selector(f"{NEW} >> text=\"Checked\"", timeout=30_000)
    assert p.input_value(".rs__summary") == "Typed while the check runs."
    t.press("Publish the revision")
    t.press("Publish the revision", DLG)
    p.wait_for_selector("text=Version 2, published")
    assert p.locator("text=The next version, not published yet").count() == 0
    t.done()


def test_the_keyboard_alone(browser, base):
    t = Tab(browser, base)
    p = t.page
    p.wait_for_selector("#resSubmissionsRows tr")
    p.locator("#resSubmissionsRows a.cs__name").first.focus()
    p.keyboard.press("Enter")
    p.wait_for_selector("#resPage h2")
    p.locator("#resPage button", has_text="Decline").focus()
    p.keyboard.press("Enter")
    p.wait_for_selector(DLG)
    assert p.evaluate("document.activeElement.tagName") == "TEXTAREA", "the first field has the cursor"
    p.keyboard.press("Escape")
    p.wait_for_selector(DLG, state="detached")
    assert p.evaluate("document.activeElement.textContent") == "Decline", "back to the button"
    t.part("Network resources")
    t.open("Business plan template")
    p.locator("#resPage button", has_text="Other Actions").focus()
    p.keyboard.press("Enter")
    assert p.evaluate("document.activeElement.textContent") == "Edit the details"
    p.keyboard.press("ArrowDown")
    assert p.evaluate("document.activeElement.textContent") == "Retire the resource"
    p.keyboard.press("Escape")
    assert "Other Actions" in p.evaluate("document.activeElement.textContent")
    t.done()


def test_removing_a_history_says_what_goes_and_what_stays_and_asks_once(browser, base):
    t = Tab(browser, base, "admin")
    p = t.page
    p.wait_for_selector("#resLimitsRows tr")
    t.press("Remove a person's history", "#resourcesView")
    t.press("Find the history", DLG)
    assert "Choose the person's chapter first" in t.says()
    p.select_option(f"{DLG} select", label="Lakeside Mentors")
    p.check(f"{DLG} input[value=client]")
    p.fill(f"{DLG} input[type=text]", "6712d9be05fa3c447")
    t.press("Find the history", DLG)
    p.wait_for_selector(f"{DLG} >> text=What is removed")
    said = t.says()
    for words in ("9 pages, files and videos opened", "1 rating", "0 flags", "What stays", "Every count", "cannot be undone",
                  "This client's link still works"):
        assert words in said, words
    t.press("Remove the history", DLG)
    p.wait_for_selector(f"{DLG} >> text=The history is removed")
    t.press("Close", DLG)
    p.locator("#resLimitsRows tr", has_text="Harbor").click()
    t.press("Change the limit", "#resourcesView")
    p.fill(f"{DLG} input[type=text]", "a lot")
    t.press("Save the limit", DLG)
    assert "Type the limit in dollars" in t.says()
    p.fill(f"{DLG} input[type=text]", "$30")
    t.press("Save the limit", DLG)
    p.wait_for_selector("#resLimitsRows tr:has-text('Harbor') >> text=$30.00")
    t.done()


@pytest.mark.parametrize("width", [1440, 400])
def test_no_page_is_wider_than_the_window(browser, base, width):
    t = Tab(browser, base, width=width)
    for part, title in (("Submissions", "Twelve-month"), ("Network resources", "Ethics"), ("Network resources", "Marketing plan")):
        t.part(part)
        t.open(title)
        assert t.page.evaluate("document.documentElement.scrollWidth") <= width, title
    t.done()
