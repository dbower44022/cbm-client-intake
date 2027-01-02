"""A button whose request is running is never greyed out: a second press starts
nothing and says so (UI-8; #147, point 2). In a browser, over the local copies;
every request is held or answered here."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request

import pytest

from tests.browser_pages import close, local_only
from tests.test_window_messages import ROOT, _browser_installed, _serve_until_ready, browser  # noqa: F401

pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")
WIDTHS = pytest.mark.parametrize("width", [1440, 400])


@pytest.fixture(scope="module")
def admin():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts/dev/mentoradmin_after_save_preview.py"), str(port)],
                            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(600):
            try:
                urllib.request.urlopen(base + "/mentoradmin/", timeout=5).close()
                break
            except OSError:
                assert proc.poll() is None, "the local copy stopped"
                time.sleep(0.1)
        yield base
    finally:
        proc.terminate()
        proc.wait(10)


@pytest.fixture(scope="module")
def sessions():
    yield from _serve_until_ready("grid_sessions_preview.py", "/mentorsessions/")


def _shot(page, name):
    if os.environ.get("BUSY_SHOTS"):
        page.wait_for_timeout(300)
        page.screenshot(path=f"{os.environ['BUSY_SHOTS']}/busy-{name}-{page.viewport_size['width']}.png")


def _open(browser, base, path, width=1440):  # noqa: F811
    page = browser.new_page(viewport={"width": width, "height": 900})
    local_only(page, base)
    page.goto(base + path)
    return page


def _edit(browser, base, width):  # noqa: F811
    page = _open(browser, base, "/mentoradmin/?mentor=m1", width)
    page.get_by_role("button", name="Edit", exact=True).first.click()
    page.wait_for_selector(".ma__editpop", state="visible")
    page.fill("#f_firstName", "Patricia")
    return page


@WIDTHS
def test_a_second_press_of_save_says_it_is_still_saving(admin, browser, width):  # noqa: F811
    page = _edit(browser, admin, width)
    held: list = []
    page.route("**/api/mentors/m1", lambda r: held.append(r) if r.request.method == "PUT" else r.fallback())
    page.click("#saveBtn")
    page.get_by_role("button", name="Save anyway").click()     # asked in the foot: the record is incomplete
    page.wait_for_function("document.getElementById('saveBtn').getAttribute('aria-busy') === 'true'")
    assert page.is_enabled("#saveBtn")
    page.click("#saveBtn")
    assert page.inner_text("#maEditMsg") == "Still saving…" and len(held) == 1
    _shot(page, "save")
    held[0].fulfill(response=held[0].fetch())
    page.wait_for_selector(".ma__editpop", state="hidden")
    assert page.get_attribute("#saveBtn", "aria-busy") is None
    close(page)


def test_a_second_press_in_email_setup_says_so(admin, browser):  # noqa: F811
    page = _open(browser, admin, "/mentoradmin/")
    page.route("**/api/setup/google", lambda r: r.fulfill(json={"available": True}) if r.request.method == "GET" else None)
    tests: list = []
    page.route("**/api/setup/google/test", tests.append)
    page.wait_for_function("document.getElementById('setupTestBtn')")
    page.evaluate("document.getElementById('setupBtn').click()")
    page.wait_for_selector("#setupTestBtn", state="visible")
    for button, words in (("#setupTestBtn", "Still testing the connection."), ("#setupSaveBtn", "Still saving.")):
        page.click(button)
        assert page.is_enabled(button)
        page.evaluate("id => document.querySelector(id).click()", button)
        page.get_by_text(words).first.wait_for()
        page.locator("dialog button", has_text="Close").click()
    assert len(tests) == 1
    close(page)


def test_a_second_press_of_archive_says_it_is_still_archiving(sessions, browser):  # noqa: F811
    page = _open(browser, sessions, "/mentorsessions/record/E1?tab=documents")
    held: list = []
    page.route("**/documents/*/archive", held.append)
    page.locator("#docsBody button", has_text="Archive").first.click()
    page.get_by_role("button", name="Archive document").click()
    row = page.locator("#docsBody button", has_text="Archiving").first
    row.wait_for()
    assert row.is_enabled()
    row.click()
    page.get_by_text("Still archiving the document.").wait_for()
    _shot(page, "archive")
    assert len(held) == 1
    close(page)


def test_no_button_of_mentor_administration_is_disabled():
    assert ".disabled = true" not in (ROOT / "mentoradmin/frontend/app.js").read_text()
