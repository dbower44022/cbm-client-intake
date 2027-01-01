"""A figures page's panel heads stay inside their panels (#168).

A stored figure's stamp ("as of Dec 23, 5:46 AM") is longer than "live", and
at 700 pixels it pushed Other actions out of the panel, over the next one.
Headless Chromium opens the three figures pages of the local copy
``scripts/dev/figures_stamps_preview.py``, which runs as its own process
because it replaces the application's figures and sign-in. Skipped when
Playwright's browser is not installed.
"""

from __future__ import annotations

import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from tests.browser_pages import close, local_only

ROOT = Path(__file__).resolve().parent.parent
PAGES = ("/mentoradmin/figures.html", "/ops/figures.html", "/ambassador/review/figures.html")
WIDTHS = (1440, 900, 700, 420)

# Each panel whose head has a part past the panel's own padding.
OUTSIDE = """() => [...document.querySelectorAll('.an-panel')].filter(p => {
  const box = p.querySelector('.an-panel__body').getBoundingClientRect();
  return [...p.querySelector('.an-panel__head').children].some(e => {
    const r = e.getBoundingClientRect();
    return r.width && (r.right > box.right + 1 || r.left < box.left - 1);
  });
}).map(p => p.querySelector('h3').textContent)"""
STAMPS = "() => [...new Set([...document.querySelectorAll('.an-panel__meta')].map(e => e.textContent.slice(0, 5)))]"


def _browser_installed() -> bool:
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            return Path(p.chromium.executable_path).exists()
    except Exception:  # noqa: BLE001
        return False


pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")


@pytest.fixture(scope="module")
def base():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = subprocess.Popen(
        [sys.executable, str(ROOT / "scripts/dev/figures_stamps_preview.py"), "--port", str(port)],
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
        server.wait(10)


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.mark.parametrize("path", PAGES)
def test_no_panel_head_leaves_its_panel(base, browser, path):
    ctx = browser.new_context()
    try:
        page = ctx.new_page()
        local_only(page, base)
        page.goto(base + path)
        page.wait_for_selector(".an-panel .and__panelacts button")
        for stamp in ("as of", "live"):
            if stamp == "live":
                page.click("button:has-text('Refresh')")
                page.wait_for_function(
                    "[...document.querySelectorAll('.an-panel__meta')].every(e => e.textContent === 'live')")
            assert page.evaluate(STAMPS) == [stamp]
            for width in WIDTHS:
                page.set_viewport_size({"width": width, "height": 1000})
                assert page.evaluate(OUTSIDE) == [], f"{path} at {width}, stamp {stamp!r}"
    finally:
        for p in ctx.pages:
            close(p)
        ctx.close()


@pytest.mark.parametrize("width", [1440, 700, 420])
def test_a_line_charts_labels_can_be_read_in_a_narrow_panel(base, browser, width):
    """*Active ambassadors by month* was drawn a few pixels high (#180): a
    chart in a narrow panel is drawn at the panel's width, also after the
    window changes its size, and its labels stay inside the drawing."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
    try:
        page = ctx.new_page()
        local_only(page, base)
        page.goto(base + "/ambassador/review/figures.html")
        page.wait_for_selector(".anc-svg .anc-axis--x")
        page.set_viewport_size({"width": width, "height": 1000})
        page.wait_for_timeout(400)
        charts = page.evaluate("""() => [...document.querySelectorAll('.anc-svg')].filter(s => s.querySelector('.anc-axis--x')).map(s => {
            const box = s.getBoundingClientRect(), scale = box.width / s.viewBox.baseVal.width;
            return [...s.querySelectorAll('.anc-axis')].map(t => { const r = t.getBoundingClientRect();
                return { size: parseFloat(getComputedStyle(t).fontSize) * scale, inside: r.left >= box.left - 1 && r.right <= box.right + 1 }; });
        })""")
        assert charts
        for label in (x for c in charts for x in c):
            assert label["size"] >= (10 if width == 1440 else 12) and label["inside"], (width, charts)
    finally:
        for p in ctx.pages:
            close(p)
        ctx.close()
