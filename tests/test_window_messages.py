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

from tests.browser_pages import close, local_only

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
    yield from _serve_until_ready(script, "/healthz", *args)


def _serve_until_ready(script: str, first: str, *args: str):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts" / "dev" / script), "--port", str(port), *args],
                            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(600):
            try:
                urllib.request.urlopen(base + first, timeout=5)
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
        local_only(page, base)
        page.goto(base + path)
        return page
    yield go
    for p in pages:
        close(p)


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
    """The tab's own rows are drawn."""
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


ADDS = [("contributions", "ctb", "+ Add contribution"), ("grants", "grt", "+ Add grant")]


@pytest.fixture
def fields(windows):
    def answer(how: str) -> None:
        urllib.request.urlopen(f"{windows}/fields?answer={how}", timeout=5).close()
    yield answer
    answer("now")


def _early(windows, open_page, fields, tab: str, x: str):
    """The tab as it is before the form's fields have been read, its Add
    button pressed."""
    fields("wait")
    page = open_page(windows, f"/sponsorsessions/record/E1?tab={tab}")
    page.click(f"#{x}AddBtn")
    page.wait_for_timeout(300)
    return page


@pytest.mark.parametrize("tab, x, label", ADDS)
def test_add_pressed_before_the_tab_has_loaded_waits_and_then_opens_right(windows, open_page, fields, tab, x, label):
    page = _early(windows, open_page, fields, tab, x)
    # It shows that it waits, says nothing false and opens nothing empty.
    assert page.locator(f"#{x}AddBtn.cbm-busy").count() == 1 and page.inner_text(f"#{x}AddBtn") == label
    assert not page.is_visible(f"#{x}Modal") and page.locator(DLG).count() == 0
    page.click(f"#{x}AddBtn")      # a second press while it waits opens nothing more
    fields("now")
    page.wait_for_selector(f"#{x}Modal", state="visible")
    assert page.locator(f"#{x}Form .ctb__field").count() > 5
    assert page.inner_text("#detailName") in page.locator(f"#{x}Form input[type=text]").first.input_value()
    assert page.locator(f"#{x}AddBtn.cbm-busy").count() == 0
    quiet(page)


@pytest.mark.parametrize("tab, x, label", ADDS)
def test_add_says_once_that_the_fields_could_not_be_read_and_reads_again(windows, open_page, fields, tab, x, label):
    page = _early(windows, open_page, fields, tab, x)
    fields("fail")
    words = page.locator(f"{DLG}, #{x}Notice:visible").first
    words.wait_for(state="visible")
    page.wait_for_timeout(300)
    assert "Could not load the form's fields" in words.inner_text() and page.locator(DLG).count() <= 1
    assert not page.is_visible(f"#{x}Modal") and page.locator(f"#{x}AddBtn.cbm-busy").count() == 0
    if page.locator(DLG).count():
        page.click(f"{DLG} .cbm-dlg__btn--close")
    fields("now")
    page.click(f"#{x}AddBtn")
    page.wait_for_selector(f"#{x}Modal", state="visible")
    assert page.locator(f"#{x}Form .ctb__field").count() > 5


def test_a_wait_that_outlives_the_tab_opens_nothing(windows, open_page, fields):
    page = _early(windows, open_page, fields, "contributions", "ctb")
    page.evaluate("document.querySelector('[data-dtab=grants]').click()")
    fields("now")
    page.wait_for_function("!document.querySelector('#ctbAddBtn').classList.contains('cbm-busy')")
    page.wait_for_timeout(200)
    assert not page.is_visible("#ctbModal")


def test_grants_are_called_unbuilt_only_when_the_crm_says_so(windows, open_page, fields):
    page = _early(windows, open_page, fields, "grants", "grt")
    assert page.locator(DLG).count() == 0
    fields("unbuilt")
    page.locator(f"{DLG}, #grtNotice:visible").first.wait_for(state="visible")
    assert "built in this CRM yet" in page.locator(f"{DLG}, #grtNotice:visible").first.inner_text()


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


READY = "#lv_rows tr:has-text('Ready-made')"


def test_a_ready_made_list_opens_with_no_message_to_close(lists, open_page):
    """It says on the page that it cannot be changed (#180)."""
    page = open_page(lists, "/campaigns/?query=on#lists")
    page.locator(READY).first.dblclick()
    page.wait_for_selector("#lv_eReady", state="visible")
    page.wait_for_timeout(500)
    assert page.locator(DLG).count() == 0
    assert "cannot be changed" in page.inner_text("#lv_eReady")
    # Changing it is still refused in words.
    page.locator("#lv_eWho button:visible", has_text="+ Records matching conditions").first.click()
    page.wait_for_selector(DLG)
    assert "cannot be changed" in page.inner_text(DLG)


@pytest.mark.parametrize("where", ["edit", "preview", "members"])
def test_counted_follows_a_refresh_at_once(lists, open_page, where):
    """With every later reading of the list held back, the new time is there (#180)."""
    page = open_page(lists, "/campaigns/?query=on#lists")
    row = page.locator(READY).first
    row.wait_for()
    list_id = row.get_attribute("data-id")
    if where == "members":
        page.goto(f"{lists}/campaigns/lists/{list_id}/members")
        button, place = "#lm_refreshBtn", "#lm_sum"
    elif where == "edit":
        row.dblclick()
        button, place = "#lv_eRefreshBtn", "#lv_eLive"
    else:
        row.click()
        if not page.is_visible("#lv_preview"):
            page.locator("button:visible", has_text="Show preview").click()
        button, place = "#lv_preview button:text-is('Refresh')", "#lv_preview"
    page.wait_for_selector(button)
    page.wait_for_timeout(500)
    page.route(f"**/lists/{list_id}/refresh", lambda route: route.fulfill(json={
        "run": None, "countedAt": "2031-05-06T12:00:00+00:00",
        "counts": {"people": 77, "email": 7, "text": 5, "postcard": 3, "notReachable": 0}}))
    page.route("**/api/lists", lambda route: None)
    page.route(f"**/api/lists/{list_id}", lambda route: None)
    page.click(button)
    page.wait_for_function("p => document.querySelector(p).textContent.includes('2031')", arg=place, timeout=5000)
    assert "77" in page.inner_text(place)
