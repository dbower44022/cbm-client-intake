"""Members' reports from Cleveland, repaired (#172), in a real browser.

Chapter News: an unread item can be cleared from Past news too, and an item's
button never covers its title. Home: with no home page to go to, the tab
becomes it and is never closed. The report's own picture keeps the page's
fonts, so it shows no overlap the member did not have. Fed by the local copy
``scripts/dev/home_page_preview.py`` (nothing live is touched); skipped when
Playwright's browser is not installed.
"""

from __future__ import annotations

import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from tests.browser_pages import close, local_only, two_ports

ROOT = Path(__file__).resolve().parent.parent
FONTS = "https://fonts.googleapis.com/"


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
    port = two_ports()
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts/dev/home_page_preview.py"), "--port", str(port)],
                            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://localhost:{port}"
    try:
        for _ in range(240):
            try:
                urllib.request.urlopen(url + "/?as=mentor", timeout=2).read()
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


@pytest.fixture
def ctx(browser):
    c = browser.new_context(viewport={"width": 1280, "height": 900})
    yield c
    for page in list(c.pages):
        close(page)
    c.close()


def _home(ctx, base, more=""):
    page = ctx.new_page()
    local_only(page, base)
    page.goto(f"{base}/?as=mentor&reset=1{more}")
    page.wait_for_selector(".home2__news .news-item")
    return page


def _past(page):
    page.locator(".cbm-panel", has=page.locator(".home2__news")).first.get_by_role("button", name="Options").click()
    page.get_by_text("Past news", exact=True).first.click()
    page.wait_for_selector(".home2__past .news-item")


def _row(page, title):
    return page.locator(".home2__past .news-item", has_text=title)


# --- Chapter News (1E89EB6C) ----------------------------------------------------

def test_an_unread_item_is_cleared_from_past_news_and_the_count_follows(ctx, base):
    page = _home(ctx, base)
    count = page.locator(".home2__newscount").first
    assert count.inner_text() == "2 unread"
    _past(page)
    row = _row(page, "New mentors joined")
    assert "Unread" in row.inner_text()
    row.get_by_role("button", name="Dismiss: New mentors joined in November").click()
    page.wait_for_function("document.querySelector('.home2__newscount').textContent === '1 unread'")
    # Past news stays open and says how the item stands now, with no button left.
    row = _row(page, "New mentors joined")
    row.get_by_text("Dismissed", exact=True).wait_for()
    assert row.locator(".news-item__acts button").count() == 0
    assert _row(page, "volunteer picnic").locator(".news-item__acts button").count() == 0


def test_an_item_to_confirm_is_confirmed_from_past_news(ctx, base):
    page = _home(ctx, base, "&ack=1")
    _past(page)
    _row(page, "Updated code of conduct").get_by_role("button", name="I have read").click()
    _row(page, "Updated code of conduct").get_by_text("Acknowledged", exact=True).wait_for()
    assert page.locator(".home2__newscount").first.inner_text() == "2 unread"


def _count(page):
    return page.locator(".home2__newscount").first.inner_text()


def _listed(page, title):
    return page.locator(".home2__news:not(.home2__past *) .news-item", has_text=title)


def _opens(page, base):
    return page.request.get(f"{base}/dev/news-opens").json()


def test_opening_an_item_lowers_the_number_and_the_item_stays(ctx, base):
    page = _home(ctx, base)
    before = len(_opens(page, base))
    row = _listed(page, "New mentors joined")
    title = row.locator(".news-item__title")
    assert not row.locator(".news-item__opened").is_visible()
    page.evaluate("""() => { window.spun = false; new MutationObserver(() => {
        window.spun = window.spun || !!document.querySelector('.news-item .cbm-busy');
      }).observe(document.body, { subtree: true, attributes: true, attributeFilter: ['class'] }); }""")
    with page.expect_response("**/n2/open"):
        title.dblclick()                       # one gesture, one receipt
        assert _count(page) == "1 unread"      # at once, before the request is sent
    assert page.evaluate("window.spun") is False
    assert row.locator(".news-item__body").is_visible() and row.locator(".news-item__opened").is_visible()
    for shown in (False, True):                # closed and opened again: nothing more is sent
        page.wait_for_timeout(700)
        title.click()
        assert row.locator(".news-item__body").is_visible() is shown
    page.wait_for_timeout(400)
    assert _opens(page, base)[before:] == ["n2"]
    # Another computer: still there, no longer counted, and dismissed as before.
    again = ctx.new_page()
    local_only(again, base)
    again.goto(f"{base}/")
    again.wait_for_selector(".home2__news .news-item")
    assert _count(again) == "1 unread" and _listed(again, "New mentors joined").count() == 1
    _listed(again, "New mentors joined").get_by_role("button", name="Dismiss: ").click()
    _listed(again, "New mentors joined").wait_for(state="detached")
    assert _count(again) == "1 unread"


def test_opening_from_past_news_by_the_keyboard_counts_too(ctx, base):
    page = _home(ctx, base)
    _past(page)
    row = _row(page, "Annual meeting moved")
    row.locator(".news-item__title").focus()
    with page.expect_response("**/n1/open"):
        page.keyboard.press("Enter")
    row.get_by_text("Opened", exact=True).wait_for()
    assert _count(page) == "1 unread"
    assert _listed(page, "Annual meeting moved").locator(".news-item__opened").is_visible()
    assert row.get_by_role("button", name="Dismiss: ").count() == 1     # still on the home page
    page.goto(f"{base}/")
    page.wait_for_selector(".home2__news .news-item")
    _past(page)
    assert _row(page, "Annual meeting moved").get_by_role("button", name="Dismiss: ").count() == 1


def test_opening_an_item_to_confirm_changes_nothing(ctx, base):
    page = _home(ctx, base, "&ack=1")
    before = _opens(page, base)
    row = _listed(page, "Updated code of conduct")
    row.locator(".news-item__title").click()
    assert row.locator(".news-item__body").is_visible()
    page.wait_for_timeout(500)
    assert _count(page) == "3 unread" and _opens(page, base) == before


@pytest.mark.parametrize("flag", ["noopen", "openfails"])
def test_an_opening_that_cannot_be_recorded_leaves_the_item_unread_and_open(ctx, base, flag):
    page = _home(ctx, base, f"&{flag}=1")
    before = _opens(page, base)
    row = _listed(page, "New mentors joined")
    row.locator(".news-item__title").click()
    page.wait_for_timeout(700)
    assert row.locator(".news-item__body").is_visible() and _count(page) == "2 unread"
    assert not row.locator(".news-item__opened").is_visible()
    assert len(_opens(page, base)) - len(before) == (flag == "openfails")



# --- the publishers' report: an opening is never taken for a confirmation -----------

REPORT = {"of": 3, "read": 2, "mustAcknowledge": False, "acknowledged": [], "notRead": [{"name": "Cara Hill"}],
          "opened": [{"name": "Ann Bell", "at": "2026-12-24 15:00:00"}],
          "dismissed": [{"name": "Bob Carr", "at": "2026-12-24 16:00:00"}], "recordsOpening": True}
NEWS_ITEM = {"id": "n1", "title": "Annual meeting", "summary": "", "body": "", "status": "Published",
             "importance": "Normal", "audienceTeams": [], "publishAt": "2026-12-23 15:00:00", "expiresAt": None}


def _report(ctx, report, item=NEWS_ITEM):
    """The View screen of one item, its page from the repository's own files."""
    page, host = ctx.new_page(), "http://news.example"
    api = {"/news/api/session": {"name": "Pat", "isAdmin": True, "built": True, "teams": [], "importances": []},
           "/news/api/items": {"items": [item], "readUnavailable": True},
           "/news/api/items/n1": item, "/news/api/items/n1/report": report}

    def answer(route):
        path = urlsplit(route.request.url).path
        folder = "frontend/shared" if path.startswith("/shared/") else "news/frontend"
        file = ROOT / folder / ("/".join(path.split("/")[2:]) or "index.html")
        if path in api:
            route.fulfill(json=api[path])
        elif route.request.url.startswith(host) and file.is_file():
            route.fulfill(path=file)
        else:
            route.fulfill(status=404, json={})

    page.route("**/*", answer)
    page.goto(f"{host}/news/")
    page.get_by_text("Annual meeting").first.dblclick()
    page.wait_for_selector(".nw__people")
    return page, [b.inner_text().split("\n") for b in page.locator(".nw__people").all()]


def test_the_report_lists_opened_apart_from_dismissed(ctx):
    _, lists = _report(ctx, REPORT)
    assert [x[0].upper() for x in lists] == ["NOT READ YET (1)", "OPENED, NOT DISMISSED (1)", "DISMISSED (1)"]
    assert lists[1][1].startswith("Ann Bell") and lists[2][1].startswith("Bob Carr")


@pytest.mark.parametrize("change", [{"recordsOpening": False}, {"mustAcknowledge": True}],
                         ids=["the CRM cannot record an opening", "an item to confirm"])
def test_the_report_makes_no_empty_claim_about_openings(ctx, change):
    _, lists = _report(ctx, {**REPORT, "opened": [], **change})
    assert not any("OPENED" in x[0].upper() for x in lists)


OVERLAPS = """() => {
  const rects = e => { const g = document.createRange(); g.selectNodeContents(e); return [...g.getClientRects()]; };
  const hit = (a, b) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1
    && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 4;
  return [...document.querySelectorAll('.news-item')].filter(li => {
    const title = rects(li.querySelector('.news-item__title')), sub = rects(li.querySelector('.news-item__sub'));
    const other = [...li.querySelectorAll('.news-item__acts > *')].map(e => e.getBoundingClientRect());
    return title.some(t => sub.concat(other).some(o => hit(t, o))) || sub.some(s => other.some(o => hit(s, o)));
  }).map(li => li.innerText);
}"""


@pytest.mark.parametrize("size", ["standard", "larger"])
def test_nothing_covers_a_news_items_words_at_any_width(ctx, base, size):
    ctx.add_init_script(f"localStorage.setItem('cbm.textSize', '{size}')")
    page = _home(ctx, base, "&ack=1")
    _past(page)
    page.evaluate("s => CBMTextSize.set(s)", size)
    for width in range(360, 2000, 70):
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate(OVERLAPS) == [], f"{size} at {width}"


# --- Home (C5A54BCE) --------------------------------------------------------------

def _application(ctx, home, base):
    with ctx.expect_page() as opened:
        home.evaluate("window.open('/mysettings/', 'cbm-mysettings')")
    page = opened.value
    page.wait_for_selector(".cbm-hdr__home")
    return page


def _where(ctx, base):
    return [p.url.replace(base, "").split("?")[0] for p in ctx.pages]


def test_home_closes_the_tab_when_the_home_page_is_open(ctx, base):
    """UI-30, unchanged."""
    app = _application(ctx, _home(ctx, base), base)
    with app.expect_event("close"):
        app.click(".cbm-hdr__home")
    assert _where(ctx, base) == ["/"]


def test_home_opens_the_home_page_here_when_its_tab_was_closed(ctx, base):
    home = _home(ctx, base)
    app = _application(ctx, home, base)
    close(home)
    app.click(".cbm-hdr__home")
    app.wait_for_url(base + "/")
    assert not app.is_closed()


def test_home_never_lands_on_another_application(ctx, base):
    """The tab the home page was in has moved on, and keeps its name."""
    home = _home(ctx, base)
    app = _application(ctx, home, base)
    home.goto(base + "/mysettings/?moved=1")
    app.click(".cbm-hdr__home")
    app.wait_for_url(base + "/")
    assert _where(ctx, base) == ["/mysettings/", "/"]


def test_home_works_in_the_tab_the_member_signed_in_on(ctx, base):
    """Signing in on the way to an application leaves it in the home tab."""
    page = _home(ctx, base)
    page.goto(base + "/mysettings/")
    page.click(".cbm-hdr__home")
    page.wait_for_url(base + "/")


# --- the report's own picture ---------------------------------------------------------

def test_a_reports_picture_carries_only_the_fonts_the_page_uses(ctx, base):
    face = ("@font-face { font-family: 'Roboto'; font-style: normal; font-weight: 400; "
            "src: url(https://fonts.gstatic.com/s/latin.woff2) format('woff2'); unicode-range: %s; }\n")
    page = _home(ctx, base)
    page.route(FONTS + "**", lambda r: r.fulfill(
        content_type="text/css", headers={"access-control-allow-origin": "*"},
        body=face % "U+0000-00FF" + face % "U+0370-03FF"))
    page.route("https://fonts.gstatic.com/**", lambda r: r.fulfill(
        content_type="font/woff2", headers={"access-control-allow-origin": "*"}, body=b"font"))
    page.add_script_tag(url="/shared/reportform.js")
    page.evaluate("""() => {
      const loaded = { family: 'Roboto', weight: '400', style: 'normal', unicodeRange: 'U+0-FF', status: 'loaded' };
      Object.defineProperty(document, 'fonts', { value: [loaded], configurable: true });
      window.modernScreenshot = { domToJpeg: (root, opts) => { window.fontAsked = opts.font; return Promise.resolve('data:image/jpeg;base64,AAAA'); } };
      CBMReport.open({});
    }""")
    page.wait_for_function("'fontAsked' in window")
    css = page.evaluate("(window.fontAsked || {}).cssText || ''")
    assert "U+0000-00FF" in css and "U+0370-03FF" not in css
    # The file is in the rule: a picture loads nothing of its own.
    assert "url(data:font/woff2;base64,Zm9udA==)" in css and "https:" not in css
