"""Production or Testing in a browser (#169, task 2), over the local copy
``scripts/dev/central_modes_preview.py``: the real application with two real
central systems. Skipped when Playwright's browser is not installed."""

from __future__ import annotations

import re
import subprocess
import sys
import time
import urllib.request

import pytest

from tests.browser_pages import close, local_only
from tests.test_figures_panel_heads import _browser_installed
from tests.test_resources_app_browser import ROOT, _two_ports

pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")
MAIN = ".cbm-dlg__btn--main"
PROD, TEST = "input[value=production][name=cbm-rpt-destination]", "input[value=central][name=cbm-rpt-destination]"


@pytest.fixture(scope="module")
def base():
    port = _two_ports()
    server = subprocess.Popen([sys.executable, str(ROOT / "scripts/dev/central_modes_preview.py"), "--port", str(port)],
                              cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        while "Start here" not in (line := server.stdout.readline()):
            assert line or server.poll() is None, "the local copy did not start"
        yield f"http://127.0.0.1:{port}"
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
    """My reports, as a member, with every report the form sends in ``sent``."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 950})
    pg = ctx.new_page()
    local_only(pg, "http://")
    faults, pg.sent = [], []
    pg.on("pageerror", lambda e: faults.append(str(e)))
    pg.on("request", lambda r: pg.sent.append(r.post_data_json)
          if r.method == "POST" and r.url.endswith("/reporting/api/reports") else None)
    pg.goto(base + "/as/tess")
    _mine(pg, base)
    yield pg
    for path in ("/preview/down/none", "/preview/switch/on"):
        urllib.request.urlopen(base + path).close()
    close(pg)
    ctx.close()
    assert faults == []


def _mine(page, base, query=""):
    page.goto(f"{base}/reporting/reports/{query}")
    page.wait_for_selector("#mineRows tr, #reportView:not([hidden]), dialog[open]", state="attached")


def _open(page, what="Report a defect"):
    page.keyboard.press("F1")
    page.wait_for_selector(".cbm-hdr__myreports")
    page.click(f"text={what}")
    page.wait_for_selector(".cbm-rpt__shotimg")


def _fill(page, title="The map does not load"):
    page.fill("#cbm-rpt-title", title)
    page.fill("#cbm-rpt-happened", "Nothing came up.")
    page.select_option("#cbm-rpt-urgency", "slows")


def _look(page):
    """The send button's words, the band's words, and the pop-up's border."""
    return page.evaluate("""() => {
      const d = document.querySelector('dialog[open]'), band = d.querySelector('.cbm-rpt__band');
      return [d.querySelector('.cbm-dlg__btn--main').textContent, band && band.offsetParent ? band.textContent : '',
              (d.className.match(/cbm-rpt-dlg--(\\w+)/) || ['', ''])[1]]; }""")


NONE = ["Send report", "", ""]
PRODUCTION = ["Send to PRODUCTION", "PRODUCTION: this goes to the real support list for all chapters.", "production"]
TESTING = ["Send to the test system", "TESTING: this is practice. No one will act on it.", "testing"]


def test_nothing_is_chosen_and_sending_asks_for_the_choice(page):
    _open(page)
    assert _look(page) == NONE
    assert not page.is_checked(PROD) and not page.is_checked(TEST)
    assert page.locator(".cbm-rpt__label").first.text_content() == "Where should this report go? Required"
    _fill(page)
    page.click(MAIN)
    assert page.text_content(".cbm-dlg__note") == "Choose Production or Testing first."
    assert page.evaluate("document.activeElement.name") == "cbm-rpt-destination"
    assert page.sent == []
    page.check(TEST)     # the message goes with its reason
    assert not page.is_visible(".cbm-dlg__note") and not page.is_visible(".cbm-rpt__err--steady")


def test_the_choice_changes_until_sending_and_keeps_the_typing_and_the_screenshot(page):
    _open(page)
    _fill(page)
    shot = page.get_attribute(".cbm-rpt__shotimg", "src")
    for choice, look in ((PROD, PRODUCTION), (TEST, TESTING), (PROD, PRODUCTION)):
        page.check(choice)
        assert _look(page) == look
        assert page.input_value("#cbm-rpt-title") == "The map does not load"
        assert page.input_value("#cbm-rpt-happened") == "Nothing came up."
        assert page.get_attribute(".cbm-rpt__shotimg", "src") == shot
    assert page.locator("dialog button:disabled, dialog input:disabled").count() == 0
    page.click(MAIN)
    page.wait_for_selector("text=/^Sent, reference/")
    assert [r["destination"] for r in page.sent] == ["production"] and page.sent[0]["screenshot"] == shot
    # Sent: the choice says so and goes back.
    page.click(TEST)
    assert page.is_checked(PROD) and "can no longer change" in page.text_content(".cbm-dlg__note")
    assert _look(page)[1:] == PRODUCTION[1:]


@pytest.mark.parametrize("choice, words", [(PROD, "Production"), (TEST, "Testing")])
def test_a_report_arrives_where_it_was_sent_and_my_reports_says_so(page, base, choice, words):
    title = f"For {words} alone"
    _open(page)
    _fill(page, title)
    page.check(choice)
    page.click(MAIN)
    page.wait_for_selector("text=/^Sent, reference/")
    _mine(page, base)
    row = page.locator("#mineRows tr", has_text=title)
    assert row.count() == 1 and row.locator("td").nth(1).text_content() == words


def test_a_restored_draft_does_not_bring_back_the_choice(page):
    _open(page)
    _fill(page)
    page.check(PROD)
    page.reload()
    page.wait_for_selector("#mineRows tr")
    _open(page)
    assert _look(page)[1:] == NONE[1:] and not page.is_checked(PROD)
    page.check(TEST)     # chosen while the question stands: still made again
    page.click("dialog >> text=Restore")
    assert page.input_value("#cbm-rpt-title") == "The map does not load"
    assert _look(page) == NONE and not page.is_checked(PROD) and not page.is_checked(TEST)
    assert "production" not in page.evaluate("sessionStorage.getItem('cbm-report-draft')")


def test_the_button_keeps_its_words_after_a_question_in_the_foot(page):
    _open(page)
    _fill(page)
    page.check(TEST)
    page.keyboard.press("Escape")
    page.click("text=Keep editing")
    assert _look(page) == TESTING


def test_a_first_click_elsewhere_lands_although_the_choice_is_missing(page):
    """The keyboard starts on the choice, so the first click leaves it."""
    _open(page)
    box = page.locator("input[value=idea]").bounding_box()
    page.mouse.move(box["x"] + 5, box["y"] + 5)
    page.mouse.down()
    page.wait_for_selector(".cbm-rpt__err--steady:not([hidden])")
    assert page.locator("input[value=idea]").bounding_box() == pytest.approx(box, abs=1)
    page.mouse.up()
    assert page.is_checked("input[value=idea]")


def test_the_keyboard_chooses_and_sends(page):
    _open(page, "Request an enhancement")
    assert page.evaluate("document.activeElement.value") == "production" and not page.is_checked(PROD)
    page.keyboard.press("ArrowDown")
    assert _look(page) == TESTING
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.value") == "idea"
    page.keyboard.press("Tab")
    page.keyboard.type("A keyboard report")
    page.keyboard.press("Tab")
    page.keyboard.type("Send it.")
    page.select_option("#cbm-rpt-urgency", "can_wait")
    page.focus(MAIN)
    page.keyboard.press("Enter")
    page.wait_for_selector("text=/^Sent, reference/")
    assert page.sent[-1]["destination"] == "central"


def test_suggestions_are_productions_and_only_once_production_is_chosen(page):
    title = "Partner list export stops"     # one in production, one practice report
    with page.expect_response("**/reporting/api/network"):   # My reports' own is over by now
        _open(page)
        page.check(PROD)
        page.fill("#cbm-rpt-title", title)
    page.wait_for_selector(".cbm-rpt__simrow")
    assert page.locator(".cbm-rpt__simsum").all_text_contents() == ["The partner list export stops at 200 rows"]
    page.check(TEST)
    assert not page.is_visible(".cbm-rpt__similar")
    page.check(PROD)
    page.wait_for_selector(".cbm-rpt__simrow")
    with page.expect_response(re.compile("/follow")) as asked:
        page.click("text=This is my problem too")
    assert asked.value.url.endswith("/follow?system=production") and asked.value.status == 200


def _support(page, base, modes, width):
    """The form with a title like a report already there, and *This is my
    problem too* pressed on it."""
    page.set_viewport_size({"width": width, "height": 900})

    def not_yet_supported(route):    # an earlier test may have supported it
        answer = route.fetch()
        body = answer.json()
        for report in body["reports"]:
            report["supporting"] = False
        route.fulfill(response=answer, json=body)
    page.route("**/reporting/api/network", not_yet_supported)
    if modes == "off":
        page.goto(base + "/preview/switch/off")
        _mine(page, base)
    _open(page)
    if modes == "on":
        page.check(PROD)
    page.fill("#cbm-rpt-title", "Partner list export stops")
    page.click("text=This is my problem too")
    page.wait_for_function("document.querySelector('.cbm-dlg__note').textContent.includes('You now follow')")


@pytest.mark.parametrize("width", [1440, 400])
@pytest.mark.parametrize("modes", ["on", "off"])
def test_after_supporting_a_report_this_one_can_still_be_sent(page, base, modes, width):
    """What the form says is what Send does (#171)."""
    _support(page, base, modes, width)
    assert "or send it if your problem is a different one" in page.text_content(".cbm-dlg__note")
    # Send as it stands checks the form, as ever: it does not call it saved.
    page.click(MAIN)
    assert "attention" in page.text_content(".cbm-dlg__note") and page.sent == []
    page.fill("#cbm-rpt-happened", "Mine stops at 20 rows.")
    page.select_option("#cbm-rpt-urgency", "slows")
    page.click(MAIN)
    page.wait_for_selector("text=/^Sent, reference/")
    assert [r["title"] for r in page.sent] == ["Partner list export stops"]
    # Once sent it is never sent again.
    page.click(MAIN)
    assert page.text_content(".cbm-dlg__note").startswith("This report is sent") and len(page.sent) == 1


@pytest.mark.parametrize("modes", ["on", "off"])
def test_after_supporting_a_report_the_form_closes_without_a_question(page, base, modes):
    _support(page, base, modes, 1440)
    assert page.evaluate("sessionStorage.getItem('cbm-report-draft')") is None
    page.locator("dialog:has(.cbm-rpt) .cbm-dlg__btn--close").click()
    page.wait_for_selector(".cbm-rpt", state="detached")
    _mine(page, base)
    # Going on with it makes it the member's own again: kept, and asked about.
    _support(page, base, modes, 1440)
    page.fill("#cbm-rpt-happened", "Mine stops at 20 rows.")
    assert "20 rows" in page.evaluate("sessionStorage.getItem('cbm-report-draft')")
    page.keyboard.press("Escape")
    page.wait_for_selector("text=Keep editing")
    assert page.sent == []


@pytest.mark.parametrize("scheme", ["none", "active"])
def test_the_two_bands_differ_in_more_than_colour(page, scheme):
    page.emulate_media(forced_colors=scheme)
    _open(page)
    looks = []
    for choice in (PROD, TEST):
        page.check(choice)
        looks.append(page.evaluate("""() => [document.querySelector('dialog[open]'),
          document.querySelector('.cbm-rpt__band')].map(n => { const s = getComputedStyle(n);
            return [s.borderTopStyle, s.borderImageSource, s.backgroundImage]; })"""))
    for production, testing in zip(*looks):
        if scheme == "active":
            assert (production[0], testing[0]) == ("solid", "dashed")
        else:
            assert "gradient" not in "".join(production) and "repeating-linear-gradient" in "".join(testing)


@pytest.mark.parametrize("width", [1440, 400])
def test_the_form_fits_at_the_largest_text_size(page, base, width):
    page.set_viewport_size({"width": width, "height": 860})
    page.evaluate("CBMTextSize.set('larger')")
    _open(page)
    page.check(PROD)
    inside = page.evaluate("""() => { const d = document.querySelector('dialog[open]'), b = d.getBoundingClientRect();
      return [b.left >= 0 && b.right <= innerWidth && b.bottom <= innerHeight,
        d.querySelector('.cbm-dlg__body').scrollWidth <= d.querySelector('.cbm-dlg__body').clientWidth,
        [...d.querySelectorAll('.cbm-band__words, .cbm-dlg__btn--main, .cbm-dlg__btn--close')].every(n => {
          const r = n.getBoundingClientRect(); return r.left >= b.left && r.right <= b.right && r.bottom <= b.bottom; })]; }""")
    page.evaluate("CBMTextSize.set('standard')")
    assert inside == [True, True, True]


# --- My reports ---------------------------------------------------------------------------------


def _titles(page):
    return page.locator("#mineRows .rr__name").all_text_contents()


def test_my_reports_filters_by_where_a_report_was_sent(page):
    assert page.locator("#mineGrid th").nth(1).text_content().startswith("Sent to")
    page.click("#mineBar >> text=Filter")
    page.locator(".cbm-bar__panel:visible label", has_text="Testing").click()
    page.wait_for_function("!document.querySelector('#mineRows').textContent.includes('Production')")
    assert "Practice: my first idea" in _titles(page) and "A map of our partners" not in _titles(page)
    assert "Filtered by: Sent to" in page.text_content("#mineBar")
    page.locator(".cbm-bar__panel:visible label", has_text="Testing").click()


@pytest.mark.parametrize("bad, missing, there, gone", [
    ("production", "Production", "Practice: my first idea", "A map of our partners"),
    ("testing", "Testing", "A map of our partners", "Practice: my first idea")])
def test_one_system_that_does_not_answer_is_named_beside_the_others_reports(page, base, bad, missing, there, gone):
    page.goto(f"{base}/preview/down/{bad}")
    _mine(page, base)
    assert there in _titles(page) and gone not in _titles(page)
    assert page.text_content("#unavailable").startswith(f"Your {missing} reports are missing from this list.")


def test_a_link_opens_the_report_at_the_system_it_names(page, base):
    for query, title in (("?report=production-1&system=production", "The session form lost my notes"),
                         ("?report=testing-1&system=central", "Practice: exercise 4 of the course"),
                         ("?report=testing-1", "Practice: exercise 4 of the course")):
        with page.expect_response(re.compile("/seen")) as seen:
            _mine(page, base, query)
        assert page.text_content("#rTitle") == title and seen.value.status == 200
        page.wait_for_selector("#reportView >> text=/Sent to (Production|Testing)/")
    # A production report is never looked for at the test copy.
    page.goto(f"{base}/reporting/reports/?report=production-1")
    page.wait_for_selector("dialog[open] >> text=Report not found")


def test_a_reply_goes_to_the_reports_own_system_and_keeps_its_name(page, base):
    _mine(page, base, "?report=production-1&system=production")
    page.click("#replyBtn")
    page.fill("dialog textarea", "Firefox, on Windows.")
    with page.expect_response(re.compile("/reply")) as sent:
        page.click("text=Send reply")
    assert sent.value.url.endswith("/reports/production-1/reply?system=production") and sent.value.status == 200
    page.wait_for_selector("#rTalk >> text=Firefox, on Windows.")
    assert "Sent to Production" in page.text_content("#rFacts")


def test_a_reminder_opens_its_report(page, base):
    page.goto(base + "/")
    page.wait_for_selector(".home2__need")
    links = {a.text_content(): a.get_attribute("href") for a in page.locator(".home2__need .cbm-row__name").all()}
    assert links["Practice: exercise 4 of the course"].endswith("?report=testing-1&system=central")


# --- the menu, the band on the test copy, and the switch off ----------------------------------


def test_each_menu_entry_opens_its_own_system_and_only_the_test_copy_has_the_band(page, base):
    # The browser itself follows the way in, from one system to the other.
    page.unroute_all()
    page.route(re.compile(r"^https?://(?!127\.0\.0\.1|localhost)"), lambda route: route.abort())
    page.set_viewport_size({"width": 2560, "height": 1300})   # an administrator's row of applications is long
    page.goto(base + "/as/ada")
    page.goto(base + "/")
    page.click("#home2Nav >> text=System Admin")
    links = [(a.text_content(), a.get_attribute("href")) for a in
             page.locator("#home2Nav [role=menuitem]", has_text="Central services").all()]
    assert [t for t, _ in links] == ["Central services (Production)", "Central services (Testing)"]
    page.goto(base + links[1][1])
    page.wait_for_selector("#testBand >> text=TESTING: this is practice. No one will act on it.")
    page.wait_for_selector("text=Practice: my first idea")
    page.goto(base + links[0][1])
    page.wait_for_selector("text=A map of our partners")
    assert not page.url.startswith(base) and not page.is_visible("#testBand")


def test_with_the_switch_off_every_page_is_as_before(page, base):
    page.goto(base + "/preview/switch/off")
    _mine(page, base)
    assert "Sent to" not in page.text_content("#listView") and "A map of our partners" not in _titles(page)
    _open(page)
    assert _look(page) == NONE and page.locator("[name=cbm-rpt-destination], .cbm-band").count() == 0
    assert page.evaluate("document.activeElement.value") == "problem"
    _fill(page)
    page.click(MAIN)
    page.wait_for_selector("text=/^Sent, reference/")
    assert "destination" not in page.sent[0]
    page.goto(base + "/")
    page.wait_for_selector("#home2Nav >> text=Central services")
    assert page.text_content("#home2Nav >> text=Central services") == "Central services"
    page.goto(base + "/central/")
    page.wait_for_selector("text=Central services")
    assert not page.is_visible("#testBand")
