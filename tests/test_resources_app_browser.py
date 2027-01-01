"""The Resources page in a browser (#158, task 7), over the local copy
``scripts/dev/resources_preview.py``, which runs as its own program with the
real application, the real central system and the real check of uploads.
Skipped when Playwright's browser is not installed."""

from __future__ import annotations

import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from tests.browser_pages import close, local_only
from tests.browser_pages import two_ports as _two_ports  # noqa: F401 — the other browser tests take it from here
from tests.test_figures_panel_heads import _browser_installed
from tests.test_central_resources_checks import office, pdf

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")
OPEN = "dialog[open]"


@pytest.fixture(scope="module")
def base():
    port = _two_ports()
    server = subprocess.Popen([sys.executable, str(ROOT / "scripts/dev/resources_preview.py"), "--port", str(port)],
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
        server.wait(15)


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def page(base, browser):
    """An ordinary member's page, at the catalogue."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 950})
    pg = ctx.new_page()
    local_only(pg, "http://127.0.0.1:")
    faults = []
    pg.on("pageerror", lambda e: faults.append(str(e)))
    pg.goto(base + "/as/member")
    pg.wait_for_selector("#catalogueRows tr")
    yield pg
    urllib.request.urlopen(base + "/set/central/up").close()
    close(pg)
    ctx.close()
    assert faults == []


def _as(page, base, who, query=""):
    page.goto(f"{base}/as/{who}")
    page.wait_for_selector("#catalogueRows tr")
    if query:
        page.goto(f"{base}/resources/?{query}")


def _suggest(page, title, name, body):
    page.click("#catalogueView >> text=Suggest a resource")
    page.locator(f"{OPEN} input[type=text]").fill(title)
    _file(page, name, body)
    page.click(f"{OPEN} >> text=Send suggestion")


def _file(page, name, body):
    page.locator(f"{OPEN} input[type=file]").set_input_files({"name": name, "mimeType": "", "buffer": body})


# --- reading ------------------------------------------------------------------------------------


def test_the_keyboard_opens_a_resource_and_comes_back_to_its_row(page):
    page.focus("#catalogueRows a")
    title = page.evaluate("document.activeElement.textContent")
    page.keyboard.press("Enter")
    page.wait_for_selector("#pageView:not([hidden]) h2")
    page.wait_for_function("t => document.activeElement.textContent === t", arg=title)
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.textContent") in ("Download", "Play video")
    page.click(".rs__back button")
    page.wait_for_function("t => document.activeElement.closest('#catalogueRows') && document.activeElement.textContent === t",
                           arg=title)


def test_search_finds_what_is_inside_a_resource(page):
    assert "bakery" not in page.inner_text("#catalogueRows").lower()
    page.fill(".cbm-bar__searchbox", "bakery")
    page.wait_for_function("document.querySelectorAll('#catalogueRows tr').length === 1")
    assert "Business plan template" in page.inner_text("#catalogueRows")


def test_a_file_is_asked_for_at_the_press_and_its_link_is_kept_nowhere(page):
    asked = []
    page.on("request", lambda r: asked.append(r.url) if r.url.endswith("/open") else None)
    page.click("text=Local grants and lenders")
    page.wait_for_selector("#pageView .rs__star")
    assert asked == []
    for n in (1, 2):
        with page.expect_response("**/open") as answer:
            page.click("#pageView >> text=Download")
        assert len(asked) == n
        token = answer.value.json()["link"]["secretUrl"].rsplit("/", 1)[1]
        kept = page.evaluate("""() => document.documentElement.outerHTML + JSON.stringify(sessionStorage) + JSON.stringify(localStorage)
          + JSON.stringify(window.CBMBusy.recentBodies())""")
        assert token not in kept
        assert "/open" in kept and "(hidden)" in kept, "the answer itself is recorded, its link hidden"


def test_a_recorded_answer_never_holds_the_link_a_file_is_sent_by(page):
    with page.expect_response("**/upload") as answer:
        _suggest(page, "Recorded", "good.pdf", pdf())
    token = answer.value.json()["upload"]["secretUrl"].rsplit("/", 1)[1]
    page.wait_for_selector(f"{OPEN}:has-text('Suggestion sent')", timeout=30000)
    kept = page.evaluate("JSON.stringify([window.CBMBusy.recentBodies(), window.CBMBusy.recentRequests()])")
    assert "/upload" in kept and token not in kept


def test_a_video_plays_in_the_page_and_goes_on_where_it_stopped(page):
    page.click("text=Your first meeting with a client")
    page.click("#pageView >> text=Play video")
    page.wait_for_function("(document.querySelector('video') || {}).currentTime > 0.3")
    first = page.evaluate("document.querySelector('video').src")
    page.evaluate("document.querySelector('video').dispatchEvent(new Event('error'))")
    page.click(f"{OPEN} >> text=Play from where it stopped")
    page.wait_for_function("s => { var v = document.querySelector('video'); return v.src !== s && v.currentTime > 0.3; }", arg=first)


# --- sending a file -------------------------------------------------------------------------------


def test_a_refused_file_says_why_and_another_may_take_its_place(page):
    _suggest(page, "Checklist", "old.doc", b"abc")
    assert "not accepted" in page.inner_text(f"{OPEN} .rs__wrong:not([hidden])")
    _file(page, "bad.docx", office(main="application/vnd.ms-word.document.macroEnabled.main+xml"))
    page.click(f"{OPEN} >> text=Send suggestion")
    page.wait_for_selector(f"{OPEN} .cbm-dlg__note:has-text('macros')", timeout=30000)
    _file(page, "good.docx", office())
    page.click(f"{OPEN} >> text=Send suggestion")
    page.wait_for_selector(f"{OPEN}:has-text('Suggestion sent')", timeout=30000)
    page.click(f"{OPEN} >> text=Close")
    page.click("#tabs >> text=My suggestions")
    page.wait_for_selector("#mineRows tr:has-text('Checklist')")
    assert page.locator("#mineRows tr:has-text('Checklist')").count() == 1, "one suggestion, whatever was sent to it"


def test_a_cut_line_is_tried_again_with_a_new_link_and_nothing_else_is_sent_to_the_storage(page):
    puts, port = [], page.url.split(":")[2].split("/")[0]

    def storage(route):
        r = route.request
        if r.method != "PUT":
            return route.fallback()
        puts.append((r.url, {k for k in r.headers if k.startswith("x-")}, r.headers.get("cookie")))
        return route.abort("connectionreset") if len(puts) == 1 else route.fallback()

    page.route(f"http://127.0.0.1:{int(port) + 1}/**", storage)
    _suggest(page, "Sent twice", "good.pdf", pdf())
    page.wait_for_selector(".rs__progress:has-text('The connection was cut. Sending the file again')")
    page.wait_for_selector(f"{OPEN}:has-text('Suggestion sent')", timeout=30000)
    assert len(puts) == 2 and puts[0][0] != puts[1][0]
    assert [p[1:] for p in puts] == [({"x-amz-acl"}, None)] * 2


def test_closing_while_a_file_is_sent_asks_first(page):
    held = []
    port = int(page.url.split(":")[2].split("/")[0]) + 1
    page.route(f"http://127.0.0.1:{port}/**", lambda route: held.append(route))
    _suggest(page, "Held", "good.pdf", pdf())
    page.wait_for_function("document.querySelector('.rs__progress') && !document.querySelector('.rs__progress').hidden")
    for _ in range(100):
        if held:
            break
        page.wait_for_timeout(50)
    page.keyboard.press("Escape")
    page.wait_for_selector(f"{OPEN} >> text=Closing stops it")
    page.click(f"{OPEN} >> text=Keep sending")
    assert page.locator(OPEN).count() == 1
    page.keyboard.press("Escape")
    page.click(f"{OPEN} >> text=Stop sending")
    page.wait_for_selector(OPEN, state="detached")


# --- the committee ----------------------------------------------------------------------------------


def test_the_committee_tab_is_the_committees(page, base):
    assert not page.is_visible("#committeeTab")
    page.goto(base + "/resources/?view=committee")
    page.wait_for_selector("#catalogueRows tr")
    assert not page.is_visible("#committeeView")
    _as(page, base, "committee", "view=committee&part=submissions")
    page.wait_for_selector("#submissionsRows tr")
    assert "Returned" in page.inner_text("#submissionsRows")


def _publishing(page, base, answer):
    """Publish opened on a draft without a summary, over a central system that
    answers the request for one by ``answer``. What the page sends is kept."""
    sent = []

    def summary(route):
        body = route.request.post_data_json
        sent.append(("summary", body))
        if "summary" in body:
            route.fulfill(json={"summary": body["summary"], "drafted": False, "message": ""})
        else:
            answer(route)

    def publish(route):
        sent.append(("publish", None))
        route.fulfill(json={})
    page.route("**/versions/*/summary", summary)
    page.route("**/versions/*/publish", publish)
    _as(page, base, "committee", "view=committee")
    page.click("#ownRows >> text=Workshop slides: writing a pitch")
    page.click("#workView >> text=Publish")
    page.wait_for_selector(f"{OPEN} >> text=What is inside")
    return sent


def test_a_late_draft_is_said_honestly_and_never_published_unread(page, base):
    late = {"summary": "", "drafted": False, "late": True, "message": "The draft is taking longer than usual."}
    sent = _publishing(page, base, lambda route: route.fulfill(json=late))
    page.wait_for_selector(f"{OPEN} >> text=The draft is taking longer than usual.")
    assert "No draft was written" not in page.inner_text(OPEN)
    page.click(f"{OPEN} button:text-is('Publish')")
    page.wait_for_selector(OPEN, state="detached")
    assert sent == [("summary", {}), ("summary", {"summary": ""}), ("publish", None)]


def test_an_answer_cut_off_on_the_way_is_not_called_a_failure(page, base):
    _publishing(page, base, lambda route: route.fulfill(status=504, body="<html>gateway</html>"))
    page.wait_for_selector(f"{OPEN} >> text=a finished draft is kept")
    assert "unavailable" not in page.inner_text(OPEN)


def test_a_draft_does_not_replace_what_was_typed_meanwhile(page, base):
    held = []
    _publishing(page, base, held.append)
    page.wait_for_selector(f"{OPEN} >> text=Claude is writing a draft")
    page.locator(f"{OPEN} textarea").fill("My own words")
    held[0].fulfill(json={"summary": "Claude's words", "drafted": True, "message": "This is a draft."})
    page.wait_for_selector(f"{OPEN} >> text=Claude's draft was not used")
    assert page.locator(f"{OPEN} textarea").input_value() == "My own words"


def _new_version_to_publish(page, base, answer):
    """Publish opened on a new version of a resource published before."""
    def work(route):
        got = route.fetch()
        r = (data := got.json())["resource"]
        r["versions"] = [{**r["versions"][0], "id": "v-old", "number": 1, "summary": "What version 1 holds."},
                         {**r["versions"][0], "number": None, "summary": ""}]
        r["currentVersionId"] = "v-old"
        route.fulfill(response=got, json=data)
    page.route(re.compile(r"/committee/items/[^/]+$"), work)
    return _publishing(page, base, answer)


def test_without_a_draft_a_new_version_starts_with_the_last_summary(page, base):
    """#175: the assistant is off, so the committee corrects what it wrote before."""
    off = {"summary": "", "drafted": False, "message": "The assistant is switched off for this chapter."}
    sent = _new_version_to_publish(page, base, lambda route: route.fulfill(json=off))
    page.wait_for_selector(f"{OPEN} >> text=starts with the summary of version 1")
    assert page.locator(f"{OPEN} textarea").input_value() == "What version 1 holds."
    page.click(f"{OPEN} button:text-is('Publish')")
    page.wait_for_selector(OPEN, state="detached")
    assert sent == [("summary", {}), ("summary", {"summary": "What version 1 holds."}), ("publish", None)]


def test_a_draft_on_its_way_leaves_the_box_empty(page, base):
    late = {"summary": "", "drafted": False, "late": True, "message": "A draft is being written now."}
    _new_version_to_publish(page, base, lambda route: route.fulfill(json=late))
    page.wait_for_selector(f"{OPEN} >> text=A draft is being written now.")
    assert page.locator(f"{OPEN} textarea").input_value() == ""


def test_a_draft_is_published_and_a_member_finds_it(page, base):
    _as(page, base, "committee", "view=committee")
    page.click("#ownRows >> text=Workshop slides: writing a pitch")
    page.click("#workView >> text=Publish")
    page.wait_for_selector(f"{OPEN} >> text=Write the summary by hand")
    page.locator(f"{OPEN} textarea").fill("Nine slides on a two minute pitch.")
    page.click(f"{OPEN} button:text-is('Publish')")
    page.wait_for_selector("#workView .rs__word:text-is('Published')")
    _as(page, base, "member")
    page.click("text=Workshop slides: writing a pitch")
    page.wait_for_selector("#pageView >> text=Nine slides on a two minute pitch.")


def test_a_refused_transcript_is_replaced_without_sending_the_video_again(page, base):
    _as(page, base, "committee", "view=committee")
    page.click("#addBtn")
    page.locator(f"{OPEN} input[type=text]").fill("A film of ours")
    pick = page.locator(f"{OPEN} input[type=file]")
    film = (ROOT / "scripts/dev/resources_preview_film.mp4").read_bytes()   # as bytes: a route cannot read a file's
    pick.nth(0).set_input_files({"name": "film.mp4", "mimeType": "", "buffer": film})
    pick.nth(1).set_input_files({"name": "words.txt", "mimeType": "", "buffer": b"\x00\xff\xfe\x00 not text"})
    page.click(f"{OPEN} >> text=Add as a draft")
    page.wait_for_selector(f"{OPEN} .cbm-dlg__note:has-text('cannot be taken away')", timeout=40000)
    page.click(f"{OPEN} >> text=Cancel")
    page.wait_for_selector("#workView >> text=Send another transcript in its place")
    page.click("#workView >> text=Publish")
    page.wait_for_selector(f"{OPEN}:has-text('transcript was not accepted')")
    page.click(f"{OPEN} >> text=Close")
    page.click("#workView >> text=Other Actions")
    page.click("text=Send the draft's file")
    sent = []
    page.on("request", lambda r: sent.append(r.url) if r.url.endswith("/upload") else None)
    pick.nth(1).set_input_files({"name": "words.txt", "mimeType": "", "buffer": b"Listen first."})
    page.click(f"{OPEN} >> text=Send file")
    page.wait_for_selector(OPEN, state="detached", timeout=30000)
    page.wait_for_selector("#workView >> text=Open transcript")
    assert len(sent) == 1


# --- the central system down, and a narrow window ------------------------------------------------------


def test_while_the_central_system_is_down_the_page_says_so_and_comes_back(page, base):
    urllib.request.urlopen(base + "/set/central/down").close()
    page.goto(base + "/resources/")
    page.wait_for_selector("#msgView:not([hidden])")
    assert "Resources are unavailable for the moment" in page.inner_text("#msgText")
    urllib.request.urlopen(base + "/set/central/up").close()
    page.click("#retryBtn")
    page.wait_for_selector("#catalogueRows tr")


@pytest.mark.parametrize("width", [400, 1440])
def test_no_page_scrolls_sideways(page, base, width):
    page.set_viewport_size({"width": width, "height": 900})
    _as(page, base, "committee")
    first = page.get_attribute("#catalogueRows a", "href")
    for query in ("", first, "?view=mine", *(f"?view=committee&part={p}" for p in ("own", "suggestions", "flags", "submissions"))):
        page.goto(base + "/resources/" + query)
        page.wait_for_selector("section:not([hidden]) :is(tbody tr, .rs__cols, .cbm-bar__none)")
        assert page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0, query


def test_put_on_our_list_says_what_changes(page, base):
    """A resource the chapter made is under Our chapter already (#175)."""
    said = page.evaluate("""() => ['chapter', 'central'].map(owner => {
        RS.list({ id: 'x', title: 'Pricing', owner: owner, audience: 'members', listed: false }, () => {});
        const d = document.querySelector('dialog[open]'), words = d.innerText;
        [...d.querySelectorAll('button')].find(b => b.textContent === 'Cancel' || b.textContent === 'Close').click();
        return words; })""")
    assert "is under Our chapter already" in said[0] and "marks it as on your chapter's list" in said[0]
    assert "will show under Our chapter" in said[1]
