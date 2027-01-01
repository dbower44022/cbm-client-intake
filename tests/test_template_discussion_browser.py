"""The Discussion beside a draft and the drawing tool
(prds/179-review-email-templates-plan.md, task 2), in a real browser over the
local copy ``scripts/dev/template_review_preview.py``. Nothing live is touched;
skipped when Playwright's browser is not installed."""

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

EDITOR = "/shared/template-editor.html"
# A picture, or anything else, on the clipboard of the page.
PASTE = """([type, size, text, where]) => {
  const c = document.createElement('canvas'); c.width = 400; c.height = 200;
  const x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, 400, 200);
  return new Promise((done) => c.toBlob((blob) => {
    const d = new DataTransfer();
    d.items.add(new File([size ? new Uint8Array(size) : blob], 'p', { type }));
    if (text) d.setData('text/plain', text);
    document.querySelector(where).dispatchEvent(new ClipboardEvent('paste', { clipboardData: d, bubbles: true, cancelable: true }));
    done();
  }, 'image/png'));
}"""


@pytest.fixture(scope="module")
def base():
    port = two_ports()
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts/dev/template_review_preview.py"), "--port", str(port)],
                            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://localhost:{port}"
    try:
        for _ in range(240):
            try:
                urllib.request.urlopen(url + "/", timeout=2).read()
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
def page(browser, base):
    ctx = browser.new_context(viewport={"width": 1700, "height": 1000})
    page = ctx.new_page()
    local_only(page, base)
    page.failures = []
    page.on("pageerror", lambda e: page.failures.append(str(e)))
    page.goto(base + "/again")
    ctx.add_cookies([{"name": "review_who", "value": "rey", "url": base}])
    page.goto(base + EDITOR + "?id=t2")
    page.wait_for_selector(".cbm-talk__row")
    page.evaluate("CBMTextSize.set('standard')")       # the copy remembers the last test's
    yield page
    assert page.failures == []
    close(page)
    ctx.close()


def _tool(page):
    page.click("text=Mark up this template")
    page.wait_for_selector(".cbm-pic__img", timeout=15000)
    # The pop-up slides into place as it opens.
    page.wait_for_function("document.querySelector('.cbm-pic-dlg').getAnimations().length === 0")


def _marks(page):
    return page.eval_on_selector_all(".cbm-pic__mark", "all => all.map(g => g.getAttribute('aria-label'))")


def _shows(page):
    return page.get_by_label("What the picture shows").input_value()


def _post(page):
    page.click(".cbm-dlg__btn--main")
    page.wait_for_selector(".cbm-pic", state="detached")


def _last_picture(page, *points):
    """The posted picture as the server serves it: its size, and at each point
    (a part of its width and height) whether a mark's red is within a few pixels."""
    page.wait_for_function("(() => { const i = [...document.querySelectorAll('.cbm-talk__img')].pop(); i.scrollIntoView(); return i.complete && i.naturalWidth; })()")
    return page.evaluate("""(points) => {
      const i = [...document.querySelectorAll('.cbm-talk__img')].pop();
      const c = document.createElement('canvas'); c.width = i.naturalWidth; c.height = i.naturalHeight;
      const x = c.getContext('2d'); x.drawImage(i, 0, 0);
      return [c.width, c.height, ...points.map(([a, b]) => {
        const d = x.getImageData(a * c.width - 6, b * c.height - 6, 12, 12).data;
        for (let k = 0; k < d.length; k += 4) if (d[k] > 150 && d[k + 1] < 90 && d[k + 2] < 110) return true;
        return false; })];
    }""", list(points))


@pytest.mark.parametrize("size", ["standard", "larger"])
def test_draw_by_mouse_and_post(page, size):
    page.evaluate("s => CBMTextSize.set(s)", size)
    page.get_by_label("Add a comment").fill("Shorten this line.")
    _tool(page)
    area = page.locator(".cbm-pic__svg").bounding_box()

    def at(x, y):
        return area["x"] + x * area["width"], area["y"] + y * area["height"]

    def drag(a, b):
        page.mouse.move(*at(*a))
        page.mouse.down()
        page.mouse.move(*at(*b), steps=4)
        page.mouse.up()
    page.click(".cbm-pic__tool:text-is('Box')")
    drag((.1, .2), (.4, .6))
    page.click(".cbm-pic__tool:text-is('Arrow')")
    drag((.9, .9), (.6, .7))
    page.click(".cbm-pic__tool:text-is('Text box')")
    drag((.6, .05), (.9, .2))
    page.keyboard.type("Too long")
    assert _marks(page) == ["Box 1", "Arrow 1", "Text box 1: Too long"]
    assert _shows(page) == "Version 1 of the draft “Session follow-up”, with 1 box, 1 arrow and the words “Too long”."
    # The box moved by its edge.
    page.keyboard.press("Tab")
    drag((.1, .4), (.2, .4))
    assert page.get_by_label("Comment", exact=True).input_value() == "Shorten this line."
    _post(page)
    row = page.locator(".cbm-talk__row").last
    assert "Rey Reviewer" in row.inner_text() and "version 1" in row.inner_text() and "Shorten this line." in row.inner_text()
    assert page.get_by_label("Add a comment").input_value() == "" and "2 open" in page.inner_text(".cbm-talk__count")
    # The box's two sides after the move, the arrow's point, and where the box was.
    assert _last_picture(page, (.2, .4), (.5, .4), (.6, .7), (.1, .4))[2:] == [True, True, True, False]
    # Large, by its own button, and back.
    page.locator("button.cbm-talk__pic").last.click()
    assert page.locator(".cbm-pic__whole").get_attribute("alt").endswith("“Too long”.")
    page.keyboard.press("Escape")
    assert page.evaluate("document.activeElement.className") == "cbm-talk__pic"


def test_draw_by_keyboard_alone(page):
    page.get_by_label("Add a comment").focus()
    for _ in range(2):
        page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    page.wait_for_selector(".cbm-pic__img", timeout=15000)
    assert page.evaluate("document.activeElement.textContent") == "Box"
    page.keyboard.press("Enter")

    def box():
        return page.locator(".cbm-pic__mark rect >> nth=1").evaluate("r => ['x','y','width','height'].map(k => +r.getAttribute(k))")
    was = box()
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("ArrowUp")
    page.keyboard.press("Shift+ArrowRight")
    now = box()
    assert now[0] < was[0] and now[1] < was[1] and now[2] > was[2] and now[3] == was[3]
    # It never leaves the picture.
    for _ in range(80):
        page.keyboard.press("ArrowLeft")
    assert box()[0] == 0
    page.keyboard.press("Delete")
    assert _marks(page) == [] and page.evaluate("document.activeElement.textContent") == "Box"
    page.keyboard.press("Tab")
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")          # Text box: the words are typed at once
    page.keyboard.type("Say when")
    assert _marks(page) == ["Text box 1: Say when"]
    page.locator(".cbm-dlg__btn--main").focus()
    page.keyboard.press("Enter")
    page.wait_for_selector(".cbm-pic", state="detached")
    assert page.locator(".cbm-talk__img").last.get_attribute("alt") == "Version 1 of the draft “Session follow-up”, with the words “Say when”."


def test_refusals_are_said_and_nothing_typed_is_lost(page):
    page.get_by_label("Add a comment").fill("Begun")
    _tool(page)
    page.click("text=Remove mark")
    assert "Choose a mark on the picture first" in page.inner_text(".cbm-dlg__note")
    page.focus(".cbm-pic__tool:text-is('Text box')")
    page.keyboard.press("Enter")
    page.click(".cbm-dlg__btn--main")
    assert "has no words" in page.inner_text(".cbm-dlg__note")
    page.keyboard.type("Now it has")
    page.route("**/comments", lambda r: r.fulfill(status=503, json={"detail": "The database did not answer. Try again."}))
    page.click(".cbm-dlg__btn--main")
    page.wait_for_function("document.querySelector('.cbm-dlg__note').textContent.includes('did not answer')")
    assert _marks(page) == ["Text box 1: Now it has"]
    page.keyboard.press("Escape")
    assert "Discard your changes?" in page.inner_text(".cbm-dlg__note")
    page.click("text=Discard changes")
    assert page.get_by_label("Add a comment").input_value() == "Begun"
    # Leaving asks about the comment, and approving waits for it.
    page.click("#backBtn")
    assert "Your comment has not been posted." in page.inner_text("#dlg")
    page.click("text=Stay here")
    page.click("#returnBtn")
    assert "Post your comment first" in page.inner_text("#dlg")


def test_paste_a_picture_and_what_is_refused(page):
    page.evaluate(PASTE, ["image/gif", 10, "", ".cbm-talk__input"])
    page.wait_for_selector("#dlg[open]")
    assert "Only a PNG or JPEG picture can be added" in page.inner_text("#dlg")
    page.keyboard.press("Escape")
    page.evaluate(PASTE, ["image/png", 1_600_000, "", ".cbm-talk__input"])
    page.wait_for_selector("#dlg[open]")
    assert "1.6 MB, and 1.5 MB is the most" in page.inner_text("#dlg")
    page.keyboard.press("Escape")
    page.evaluate(PASTE, ["image/png", 20, "", ".cbm-talk__input"])       # not a picture at all
    page.wait_for_selector("#dlg[open]")
    assert "could not be read" in page.inner_text("#dlg")
    page.keyboard.press("Escape")
    # Words with a picture of themselves, and a picture pasted in another field, are left alone.
    page.evaluate(PASTE, ["image/png", 0, "cell", ".cbm-talk__input"])
    page.evaluate(PASTE, ["image/png", 0, "", "#fSubject"])
    page.wait_for_timeout(300)
    assert page.locator("dialog[open]").count() == 0
    page.evaluate(PASTE, ["image/png", 0, "", "body"])
    page.wait_for_selector(".cbm-pic__img")
    page.click(".cbm-dlg__btn--main")
    assert "Say in words what the picture shows." in page.inner_text(".cbm-dlg__note")
    page.keyboard.type("The email on my phone.")
    _post(page)
    assert _last_picture(page) == [400, 200]
    assert page.locator(".cbm-talk__img").last.get_attribute("alt") == "The email on my phone."


def test_mark_as_dealt_with_and_open_again(page):
    first = page.locator(".cbm-talk__row").first
    first.get_by_text("Mark as dealt with").click()
    page.wait_for_function("document.querySelector('.cbm-talk__count').textContent === ''")
    assert "Dealt with by Rey Reviewer" in first.inner_text()
    assert page.evaluate("document.activeElement.textContent") == "Open again"
    page.keyboard.press("Enter")
    page.wait_for_function("document.querySelector('.cbm-talk__count').textContent === '1 open'")


def test_approve_shows_the_comments_open_now(page):
    # Someone else comments after this page was opened.
    d = page.evaluate("fetch('/email-templates/api/templates/t2').then(r => r.json())")["draft"]["id"]
    page.evaluate("d => fetch('/email-templates/api/drafts/' + d + '/comments', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({version: 1, text: '<img src=x onerror=window.ran=1>Late'})})", d)
    page.click("#approveBtn")
    page.wait_for_selector("#dlg[open]")
    said = page.inner_text("#dlg")
    assert "2 comments are still open" in said and "Please name the next step" in said and "onerror=window.ran=1>Late" in said
    page.locator("#dlgFoot >> text=Approve").click()
    page.wait_for_function("document.querySelector('#draftLine').textContent.includes('Approved')")
    assert page.evaluate("window.ran") is None and page.locator("#talk .cbm-talk__row").count() == 3


def test_nothing_in_a_template_runs_when_its_picture_is_made(page):
    page.route("**/preview", lambda r: r.fulfill(json={
        "subject": "<img src=x onerror=window.ran=1>", "version": 1, "attachments": [], "contactName": "",
        "bodyHtml": "<p>Hi</p><img src=x onerror='window.ran=1;top.ran=1'><svg/onload=top.ran=1></svg>"
                    "<script>top.ran=1</script><iframe srcdoc='<script>top.ran=1</script>'></iframe>"
                    "<style>.cbm-talk{display:none}</style>"}))
    _tool(page)
    page.wait_for_timeout(500)
    assert page.evaluate("window.ran") is None and page.locator(".cbm-pic__frame").count() == 0
    assert page.evaluate("getComputedStyle(document.querySelector('.cbm-talk')).display") != "none"


def test_a_file_attached_to_a_draft_opens(page, base):
    page.goto(base + EDITOR + "?id=t1")
    page.wait_for_selector(".te__att")
    with page.context.expect_page() as opened:
        page.click("text=Open")
    assert opened.value
    page.route("**/attachments/a1", lambda r: r.fulfill(status=404, json={"detail": "This file is no longer attached to the draft."}))
    page.click("text=Open")
    page.wait_for_selector("#dlg[open]")
    assert "no longer attached" in page.inner_text("#dlg")


def test_earlier_reviews_stay_with_the_template(page, base):
    page.goto(base + EDITOR + "?id=t5")
    page.wait_for_selector(".cbm-talk__more[open]")
    assert "Could we say how long it takes?" in page.inner_text("#talk")
    assert not page.locator(".cbm-talk__input").is_visible()


@pytest.mark.parametrize("size", ["standard", "larger"])
@pytest.mark.parametrize("width", [360, 700, 1000, 1300, 1920])
def test_nothing_runs_off_the_page(page, width, size):
    page.evaluate("s => CBMTextSize.set(s)", size)
    page.set_viewport_size({"width": width, "height": 850})
    _tool(page)
    wide = "document.documentElement.scrollWidth <= innerWidth + 1"
    page.wait_for_function(wide)
    assert page.evaluate("(() => { const b = document.querySelector('.cbm-pic-dlg .cbm-dlg__body'); return b.scrollWidth <= b.clientWidth + 1; })()")
    page.keyboard.press("Escape")
    page.wait_for_function(wide)


# --- the picture method itself, now shared with the report form ---------------------------


def _asked(page, script):
    """What the drawing library is asked for, with ``script`` run on the page."""
    page.evaluate("""() => { window.asked = [];
      window.modernScreenshot = { domToJpeg: (node, o) => { window.asked.push({node, o}); return Promise.resolve(window.answers.shift()); } }; }""")
    page.evaluate(script)


def test_the_report_forms_picture_is_taken_as_before(page):
    """The options, the smaller second try, what is left out, and the words
    when there is none: as they were inside reportform.js."""
    page.evaluate("window.scrollTo(0, 0)")
    big = "'data:image/jpeg;base64,' + 'A'.repeat(2100000)"
    page.add_script_tag(url="/shared/reportform.js")
    _asked(page, f"window.answers = [{big}, 'data:image/jpeg;base64,AAAA']; CBMReport.open({{}})")
    page.wait_for_selector(".cbm-rpt__shotimg")
    got = page.evaluate("""asked.map(a => ({root: a.node === document.documentElement, scale: a.o.scale, quality: a.o.quality,
      bg: a.o.backgroundColor, w: a.o.width, h: a.o.height, move: a.o.style.transform,
      form: a.o.filter(document.querySelector('.cbm-dlg')), rest: a.o.filter(document.querySelector('main'))}))""")
    one = {"root": True, "scale": 1600 / 1700, "quality": 0.8, "bg": "#ffffff", "w": 1700, "h": 1000,
           "move": "translateY(-0px)", "form": False, "rest": True}
    assert got == [one, {**one, "scale": 1600 / 1700 * 0.6, "quality": 0.6}]
    page.evaluate("document.querySelector('.cbm-dlg__btn--close').click()")
    _asked(page, f"window.answers = [{big}, {big}]; CBMReport.open({{}})")
    page.wait_for_function("(document.querySelector('.cbm-rpt__shotnone') || {}).textContent === 'The screenshot could not be taken. The report is sent without it.'")


def test_the_report_form_gives_up_after_eight_seconds_loading_included(page):
    page.evaluate("delete window.CBMPicture")
    page.unroute_all(behavior="ignoreErrors")
    page.route("**/shared/picture.js", lambda r: None)      # never answers
    page.add_script_tag(url="/shared/reportform.js")
    page.clock.install()
    page.evaluate("CBMReport.open({})")
    page.clock.run_for(7900)
    assert "Taking the screenshot" in page.inner_text(".cbm-rpt__shot")
    page.clock.run_for(200)
    page.wait_for_function("document.querySelector('.cbm-rpt__shot').textContent.includes('could not be taken')")
