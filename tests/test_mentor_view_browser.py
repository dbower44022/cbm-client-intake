"""The mentor's window in Client Administration, in a real browser (#173), fed
by the local copy ``scripts/dev/field_additions_preview.py``; skipped when
Playwright's browser is not installed."""

from __future__ import annotations

import subprocess
import sys
import time
import urllib.request

import pytest

from tests.browser_pages import close, local_only, two_ports
from tests.test_cleveland_reports_browser import ROOT, _browser_installed, browser  # noqa: F401

pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")


@pytest.fixture(scope="module")
def base():
    port = two_ports()
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts/dev/field_additions_preview.py"), "--port", str(port)],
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


@pytest.fixture
def page(browser, base):  # noqa: F811
    pg = browser.new_page(viewport={"width": 1440, "height": 1000})
    local_only(pg, base)
    yield pg
    close(pg)


def _open_mentor(page, base):
    page.goto(f"{base}/assignments/?fields=present")
    page.get_by_role("button", name="Review Mentors").click()
    page.locator("#mentorTable .mentor-name-link").first.click()
    page.wait_for_selector("#mentorDetailPanels .cbm-view")


def _on_top(page, selector):
    """Whether what the member sees at the element's centre is the element."""
    return page.evaluate("""(s) => { const n = document.querySelector(s), r = n.getBoundingClientRect();
        const hit = document.elementFromPoint(r.x + r.width / 2, r.y + Math.min(r.height / 2, 200));
        return !!hit && (n.contains(hit)); }""", selector)


def test_the_window_shows_the_sections_and_no_bar(page, base):
    _open_mentor(page, base)
    titles = [t.lower() for t in page.locator("#mentorDetailPanels :is(h2, h3)").all_inner_texts()]
    assert [t for t in titles if t.startswith("ment") or t in ("client preferences", "record")] == [
        "mentor status", "client preferences", "mentor settings", "record"], titles
    assert "max active clients" in page.inner_text("#mentorDetailPanels").lower()
    assert page.locator("#mentorDetailPanels .cbm-view__bar").count() == 0


def test_f1_opens_help_over_the_mentors_window_and_gives_it_back(page, base):
    _open_mentor(page, base)
    page.keyboard.press("F1")
    page.wait_for_selector("dialog.cbm-dlg[open] .cbm-hdr__help")
    page.wait_for_timeout(300)                       # the page's own sweep has run
    assert _on_top(page, "dialog.cbm-dlg .cbm-hdr__help")
    assert page.locator("dialog.cbm-dlg #mentorDetailModal").count() == 0
    page.keyboard.press("Escape")
    page.wait_for_selector("dialog.cbm-dlg", state="detached")
    assert _on_top(page, "#mentorDetailPanels")


def test_a_window_opened_from_a_shared_pop_up_still_shows_above_it(page, base):
    """What the shared pop-up takes windows in for: one the page opens later."""
    _open_mentor(page, base)
    page.click("#mentorDetailModal >> text=Close")
    page.evaluate("CBMDialog.open({ title: 'First', body: 'x' })")
    page.evaluate("""() => { const d = document.createElement('div'); d.id = 'later'; d.className = 'x-modal';
        d.style.cssText = 'position:fixed;inset:0;background:#fff'; document.body.appendChild(d); }""")
    page.wait_for_selector("dialog.cbm-dlg #later")
    assert _on_top(page, "#later")
