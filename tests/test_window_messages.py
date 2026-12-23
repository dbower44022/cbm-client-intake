"""A message is seen where the member is looking (#168; UI-18).

A window's own message is in that window's foot and never behind it, and a
save that works leaves none. A list made a moment ago opens with no message.
Driven in headless Chromium against the local copies under ``scripts/dev``,
each in a process of its own (nothing live is touched); skipped when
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

ROOT = Path(__file__).resolve().parent.parent
DLG = "dialog.cbm-dlg[open]"
REFUSED = "The CRM refused this save: No edit access."


def _browser_installed() -> bool:
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            return Path(p.chromium.executable_path).exists()
    except Exception:  # noqa: BLE001
        return False


pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")


def _serve(script: str, *args: str):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts" / "dev" / script), "--port", str(port), *args],
                            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(600):
            try:
                urllib.request.urlopen(base + "/healthz", timeout=5)
                break
            except OSError:
                assert proc.poll() is None, f"{script} stopped"
                time.sleep(0.1)
        else:
            raise AssertionError(f"{script} did not start")
        yield base
    finally:
        proc.terminate()
        proc.wait(10)


@pytest.fixture(scope="module", params=["popups", "plain"])
def windows(request):
    yield from _serve("window_messages_preview.py", *(["--plain"] if request.param == "plain" else []))


@pytest.fixture(scope="module")
def lists():
    yield from _serve("list_builder_preview.py", "--fast")


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture(params=[1500, 400])
def open_page(request, browser):
    pages = []

    def go(base: str, path: str):
        page = browser.new_page(viewport={"width": request.param, "height": 850})
        pages.append(page)
        # Playwright fetches from the local copy itself, and nothing outside
        # it is fetched at all (tests/test_session_past_date.py says why).
        page.route("**/*", lambda route: route.fulfill(response=route.fetch())
                   if route.request.url.startswith(base) else route.abort())
        page.goto(base + path)
        return page
    yield go
    for p in pages:
        p.close()


def said(page, notice: str, words: str) -> None:
    """The words are on screen in the window's foot, nothing over them, and
    no second pop-up was opened."""
    line = page.locator(notice)
    line.wait_for(state="visible")
    assert words in line.inner_text()
    assert page.locator(DLG).count() == 0
    assert line.evaluate("""n => { const r = n.getBoundingClientRect();
        return r.bottom <= innerHeight && document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2) === n; }""")


def loaded(page, table: str) -> None:
    """The tab's own rows are drawn. Its Add button is there before the form's
    fields have arrived, and pressed that early it opens an empty window
    (OPEN-ITEMS.md #168), which a full parallel run met once."""
    page.locator(f"{table} tbody tr").first.wait_for(state="visible")


def quiet(page) -> None:
    page.wait_for_timeout(400)
    assert page.locator(DLG).count() == 0
    assert page.locator(".sx__notice.is-error:visible").count() == 0


def test_a_contributions_message_is_in_its_window_and_goes_with_a_good_save(windows, open_page):
    page = open_page(windows, "/sponsorsessions/record/E1?tab=contributions")
    loaded(page, "#ctbTable")
    page.click("#ctbAddBtn")
    page.locator("#ctbForm select").first.wait_for(state="visible")
    page.click("#ctbSaveBtn")
    said(page, "#ctbFormNotice", "Please complete: Status.")
    page.locator("#ctbForm .ctb__field", has_text="Status").locator("select").select_option("Received")
    page.request.get(windows + "/refuse?on=1")
    try:
        page.click("#ctbSaveBtn")
        page.wait_for_function("document.querySelector('#ctbFormNotice').textContent.includes('refused')")
        said(page, "#ctbFormNotice", REFUSED)
    finally:
        page.request.get(windows + "/refuse?on=0")
    page.click("#ctbSaveBtn")
    page.wait_for_selector("#ctbModal", state="hidden")
    quiet(page)
    # Cancel leaves no message behind either, and the next window opens clean.
    page.click("#ctbAddBtn")
    page.locator("#ctbForm select").first.wait_for(state="visible")
    assert not page.is_visible("#ctbFormNotice")
    page.click("#ctbSaveBtn")
    said(page, "#ctbFormNotice", "Please complete")
    page.click("#ctbCancelBtn")
    page.wait_for_selector("#ctbModal", state="hidden")
    quiet(page)


def test_a_grants_and_a_deliverables_messages_are_in_the_grants_foot(windows, open_page):
    page = open_page(windows, "/sponsorsessions/record/E1?tab=grants")
    loaded(page, "#grtTable")
    page.click("#grtAddBtn")
    name = page.locator("#grtForm input[type=text]").first
    name.fill("")
    page.click("#grtSaveBtn")
    said(page, "#grtFormNotice", "Please complete: Grant.")
    name.fill("Our grant")
    page.click("#grtSaveBtn")
    page.locator("#grtDelivAddBtn").wait_for(state="visible")
    quiet(page)
    page.click("#grtDelivAddBtn")
    page.click("#grtDelivSaveBtn")
    said(page, "#grtFormNotice", "Please complete: Deliverable.")
    page.locator("#grtDelivForm input[type=text]").first.fill("Ten workshops")
    page.click("#grtDelivSaveBtn")
    page.wait_for_function("document.querySelector('#grtDelivForm').hidden")
    quiet(page)


@pytest.mark.parametrize("slug", ["partnersessions", "sponsorsessions"])
def test_the_add_windows_message_is_in_its_foot(windows, open_page, slug):
    page = open_page(windows, f"/{slug}/")
    page.click("#addRecordBtn")
    page.locator("#qaddForm input").first.wait_for(state="visible")
    page.click("#qaddSaveBtn")
    said(page, "#qaddNotice", "Please complete: Company")


@pytest.mark.parametrize("query", ["on", "off"])
def test_a_new_dynamic_list_opens_with_no_message(lists, open_page, query):
    page = open_page(lists, f"/campaigns/?query={query}#lists")
    page.locator("button:visible", has_text="New list").first.click()
    page.locator("input[maxlength='200']:visible").fill("Bakeries")
    page.get_by_role("button", name="Create", exact=True).click()
    page.wait_for_selector("#lv_eWho", state="visible")
    page.wait_for_timeout(500)
    assert page.locator(DLG).count() == 0 and not page.is_visible("#lv_eNote")
    # Left as it was and opened again, the list says what to press, by a name on the screen.
    address = page.url if "edit=1" in page.url else page.url + "&edit=1"
    page.goto("about:blank")
    page.goto(address)
    message = page.locator(DLG)
    message.wait_for(state="visible")
    assert "press + Records matching conditions" in message.inner_text()
    assert page.locator("#lv_eWho button:visible", has_text="+ Records matching conditions").count() == 1
