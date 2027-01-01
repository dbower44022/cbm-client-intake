"""The terms page on screen (#177, task 3), in a real browser over the whole
application and an invented CRM (``scripts/dev/terms_at_sign_in_preview.py``)."""

from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import sys
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
RECORD = "/mentorsessions/record/abc123?tab=sessions"


def _two_ports() -> int:
    """Two free ports side by side, in a range of this test process's own."""
    mine = int(re.sub(r"\D", "", os.environ.get("PYTEST_XDIST_WORKER", "")) or 0)
    for port in range(20200 + 20 * mine, 20220 + 20 * mine, 2):
        with socket.socket() as a, socket.socket() as b:
            try:
                a.bind(("127.0.0.1", port))
                b.bind(("127.0.0.1", port + 1))
                return port
            except OSError:
                continue
    pytest.skip("no two free ports")


@pytest.fixture(scope="module")
def copy():
    """The local copy, in a process of its own so that its settings stay there."""
    port = _two_ports()
    run = subprocess.Popen([sys.executable, str(ROOT / "scripts/dev/terms_at_sign_in_preview.py"), "--port", str(port)],
                           cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        for line in run.stdout:
            if line.startswith("Open "):
                break
        else:
            pytest.fail("the local copy did not start")
        yield f"http://127.0.0.1:{port}"
    finally:
        run.terminate()
        run.wait(10)


@pytest.fixture(scope="module")
def chrome():
    api = pytest.importorskip("playwright.sync_api")
    with api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception:  # noqa: BLE001
            try:
                browser = pw.chromium.launch(channel="chrome")
            except Exception:  # noqa: BLE001
                pytest.skip("no browser")
        yield browser
        browser.close()


@pytest.fixture
def tab(copy, chrome):
    urllib.request.urlopen(copy + "/preview/reset").read()
    context = chrome.new_context(base_url=copy)
    page = context.new_page()
    page.set_default_timeout(10000)
    yield page
    context.close()


def sign_in(page, user, to="/"):
    page.goto("/?next=" + to if to != "/" else "/")
    page.fill("input[name=username]", user)
    page.fill("input[name=password]", "x")
    with page.expect_response("**/api/portal/login"):
        page.keyboard.press("Enter")


def met(page):
    page.wait_for_selector("#cbmTermsAgree")


def gone(page):
    page.wait_for_function("!document.querySelector('.cbm-terms') && document.readyState === 'complete'")


def stored(copy, user):
    page = urllib.request.urlopen(copy + "/preview/").read().decode()
    return page.split(f"<b>{user}@example.com</b>")[1].split("</li>")[0].rsplit(": ", 1)[1]


def test_by_keyboard_to_the_page_that_was_wanted(tab, copy):
    sign_in(tab, "maya.owes", RECORD.split("?")[0])
    met(tab)
    focused = "document.activeElement.textContent || document.activeElement.id"
    assert tab.evaluate(focused) == "cbmTermsAgree"
    seen = []
    for _ in range(5):
        tab.keyboard.press("Tab")
        seen.append(tab.evaluate(focused))
    assert seen == ["Code of Conduct", "Terms of Use", "Privacy Policy", "Accept and continue", "Sign Out"]
    for _ in range(5):
        tab.keyboard.press("Shift+Tab")
    tab.keyboard.press("Escape")
    tab.keyboard.press("Escape")
    tab.keyboard.press("Enter")                 # not ticked: told, and nothing recorded
    assert tab.inner_text(".cbm-terms__problem") == "Tick the box first, to say that you agree."
    assert tab.evaluate(focused) == "cbmTermsAgree" and stored(copy, "maya.owes") == "no"
    tab.keyboard.press("Space")
    assert tab.locator(".cbm-terms__problem").is_hidden()
    tab.keyboard.press("Enter")
    gone(tab)
    assert tab.url.endswith("/mentorsessions/record/abc123")
    assert stored(copy, "maya.owes") != "no"


def test_by_mouse_and_never_again(tab, copy):
    sign_in(tab, "otto.admin")                  # an administrator with no member profile
    met(tab)
    accept = tab.get_by_role("button", name="Accept and continue")
    assert accept.is_enabled()
    accept.click()
    assert tab.locator(".cbm-terms__problem").is_visible()
    with tab.context.expect_page() as opened:   # a document opens beside it, and ticks nothing
        tab.get_by_role("link", name="Code of Conduct").click()
    assert opened.value.url.endswith("/preview/document/conduct")
    assert not tab.is_checked("#cbmTermsAgree")
    tab.click(".cbm-terms__agree", position={"x": 20, "y": 20})
    accept.click()
    gone(tab)
    for path in ("/", "/users/", "/mentoradmin/"):
        tab.goto(path)
        tab.wait_for_timeout(600)
        assert tab.locator(".cbm-terms").count() == 0


@pytest.mark.parametrize("path", [
    "/", RECORD, "/mentoradmin/", "/users/", "/assignments/", "/directory/contacts/", "/myemail/", "/mentorprofile/",
    "/mysettings/", "/ops/"])
def test_every_application_shows_it(tab, path):
    sign_in(tab, "maya.owes")
    met(tab)
    tab.goto(path)
    met(tab)
    assert tab.url.endswith(path)


def test_asked_again_names_the_day_the_terms_changed(tab):
    sign_in(tab, "ravi.again")
    met(tab)
    assert tab.inner_text("#cbmTermsTitle") == "Our terms have been updated"
    assert "have updated their terms on Dec 15, 2026." in tab.inner_text(".cbm-terms__card")


@pytest.mark.parametrize("user", ["ines.accepted", "tess.form"])
def test_a_person_who_accepted_goes_straight_in(tab, user):
    sign_in(tab, user)
    tab.wait_for_selector(".home2, #portalView, main")
    tab.wait_for_timeout(800)
    assert tab.locator(".cbm-terms").count() == 0


def test_sign_out_records_nothing_and_it_comes_back(tab, copy):
    sign_in(tab, "maya.owes")
    met(tab)
    tab.get_by_role("button", name="Sign Out").last.click()
    tab.wait_for_selector("input[name=password]")
    assert stored(copy, "maya.owes") == "no"
    sign_in(tab, "maya.owes")
    met(tab)


def test_the_refused_write_keeps_the_person_here_and_says_so(tab, copy):
    sign_in(tab, "maya.owes")
    met(tab)
    urllib.request.urlopen(copy + "/preview/fault/user-write").read()
    tab.check("#cbmTermsAgree")
    tab.click(".cbm-terms__accept")
    tab.wait_for_selector(".cbm-terms__problem:visible")
    assert "could not be recorded" in tab.inner_text(".cbm-terms__problem")
    urllib.request.urlopen(copy + "/preview/fault/user-write").read()
    tab.click(".cbm-terms__accept")             # the same press works once the CRM does
    gone(tab)


def test_the_crm_down_lets_the_person_through(tab, copy):
    sign_in(tab, "maya.owes")
    met(tab)
    urllib.request.urlopen(copy + "/preview/fault/down").read()
    tab.reload()
    tab.wait_for_timeout(1500)
    assert tab.locator(".cbm-terms").count() == 0


def test_the_switch_turned_off_frees_the_people_on_the_page(tab, copy):
    sign_in(tab, "maya.owes")
    met(tab)
    urllib.request.urlopen(copy + "/preview/switch").read()
    tab.evaluate("document.dispatchEvent(new Event('visibilitychange'))")    # as coming back to the tab does
    gone(tab)
    assert stored(copy, "maya.owes") == "no"


def test_accepting_in_one_tab_frees_the_others(tab):
    sign_in(tab, "maya.owes")
    met(tab)
    other = tab.context.new_page()
    other.goto("/mysettings/")
    met(other)
    other.check("#cbmTermsAgree")
    other.click(".cbm-terms__accept")
    gone(other)
    gone(tab)


def test_a_pop_up_of_the_page_never_covers_it(tab):
    sign_in(tab, "maya.owes")
    met(tab)
    tab.evaluate("""() => { var d = document.createElement('dialog'); d.id = 'late';
        d.textContent = 'This page could not load.'; document.body.appendChild(d); d.showModal(); }""")
    tab.check("#cbmTermsAgree")                 # a real click: it fails if anything is in the way
    tab.click(".cbm-terms__accept")
    gone(tab)


def _unaccept_ines(copy):
    """Her acceptance taken back in the CRM, so that her next sign-in owes it."""
    crm = f"http://127.0.0.1:{int(copy.rsplit(':', 1)[1]) + 1}/api/v1"
    for record, body in (("User/u-ines", {"cTermsAcceptedOn": None}),
                         ("Contact/c-ines", {"cTermsAcceptedOn": None, "cTermsOfUseAccepted": False})):
        urllib.request.urlopen(urllib.request.Request(
            f"{crm}/{record}", json.dumps(body).encode(), {"Content-Type": "application/json"}, method="PUT")).read()


@pytest.mark.parametrize("method, address", [("GET", "/mysettings/api/me"), ("POST", "/mysettings/api/password/reset-link")])
@pytest.mark.parametrize("opened", ["with the switch on", "before the switch went on"])
def test_signing_in_again_over_a_page_loses_nothing_typed(tab, copy, method, address, opened):
    """A page in use when the sign-in ended is uncovered, never reloaded,
    whatever request met the ended sign-in."""
    if opened != "with the switch on":
        urllib.request.urlopen(copy + "/preview/switch").read()
    sign_in(tab, "ines.accepted")
    tab.goto("/mysettings/")
    tab.wait_for_function("window.CBMTerms.worked")
    tab.wait_for_timeout(500)
    if opened != "with the switch on":
        urllib.request.urlopen(copy + "/preview/switch").read()
    tab.evaluate("window.kept = 'typed'")
    _unaccept_ines(copy)
    tab.context.clear_cookies()
    tab.evaluate("([m, a]) => { window.fetch(a, {method: m}); }", [method, address])
    tab.fill("dialog input[name=username]", "ines.accepted")
    tab.fill("dialog input[name=password]", "x")
    tab.keyboard.press("Enter")
    met(tab)
    tab.wait_for_timeout(400)
    tab.check("#cbmTermsAgree")
    tab.click(".cbm-terms__accept")
    gone(tab)
    assert tab.evaluate("window.kept") == "typed"


def test_a_page_opened_by_someone_who_owes_them_loads_afterwards(tab):
    """Nothing it was answered counts as use: not the text size, not the session."""
    sign_in(tab, "maya.owes")
    met(tab)
    tab.goto("/mentoradmin/")
    met(tab)
    tab.wait_for_timeout(500)
    assert tab.evaluate("window.CBMTerms.worked") is False
    tab.check("#cbmTermsAgree")
    tab.click(".cbm-terms__accept")
    tab.wait_for_selector("#mentorBody tr")


def test_someone_else_signing_in_takes_the_page_away(tab):
    sign_in(tab, "maya.owes")
    met(tab)
    other = tab.context.new_page()
    other.goto("/mysettings/")
    met(other)
    other.evaluate("""() => fetch('/api/portal/login', {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({username: 'ines.accepted', password: 'x'})})""")
    tab.wait_for_selector(".cbm-sg__card")
    assert tab.locator(".cbm-terms").count() == 0


def test_a_public_form_in_the_same_browser_is_never_touched(tab):
    sign_in(tab, "maya.owes")
    met(tab)
    for form in ("/client-intake/", "/member/", "/volunteer/"):
        tab.goto(form)
        status = tab.evaluate("""p => fetch('/api' + p + 'intake', {method: 'POST',
            headers: {'Content-Type': 'application/json'}, body: '{}'}).then(r => r.status)""", form)
        assert status == 422 and tab.locator(".cbm-terms").count() == 0


@pytest.mark.parametrize("width, height, size", [(1600, 900, "standard"), (390, 700, "standard"), (900, 600, "larger")])
def test_it_fits_the_window(tab, width, height, size):
    tab.set_viewport_size({"width": width, "height": height})
    tab.add_init_script(f"localStorage.setItem('cbm.textSize', {json.dumps(size)})")
    sign_in(tab, "ravi.again")
    met(tab)
    box = tab.evaluate("""() => { var c = document.querySelector('.cbm-terms'), r = c.getBoundingClientRect();
        return { w: r.width, h: r.height, wide: c.scrollWidth > c.clientWidth,
                 buttons: [...c.querySelectorAll('button')].map(b => Math.round(b.offsetHeight)),
                 zoom: +getComputedStyle(document.documentElement).zoom || 1,
                 small: [...c.querySelectorAll('p, a, label, button')].some(n => parseFloat(getComputedStyle(n).fontSize) < 13) }; }""")
    assert not box["wide"] and not box["small"] and box["buttons"] == [36, 36]
    assert abs(box["w"] - width) < 3 or abs(box["w"] * box["zoom"] - width) < 3
    assert abs(box["h"] - height) < 3 or abs(box["h"] * box["zoom"] - height) < 3


def test_an_administrator_who_cannot_be_recorded_still_opens_system_settings(tab, copy):
    sign_in(tab, "otto.admin")
    met(tab)
    urllib.request.urlopen(copy + "/preview/fault/user-write").read()
    tab.check("#cbmTermsAgree")
    tab.click(".cbm-terms__accept")
    tab.wait_for_selector("a:text-is('Open System Settings')")
    assert "nothing else" in tab.inner_text(".cbm-terms__problem")
    # The copy has no database and so no System Settings: a stand-in page with
    # the shared scripts, at that address, is never covered.
    tab.route("**/setup/", lambda r: r.fulfill(content_type="text/html", body=(
        "<!doctype html><body>Settings<script src='/shared/busy.js'></script>"
        "<script src='/shared/textsize.js'></script><script src='/shared/header.js'></script>"
        "<script>fetch('/api/portal/me'); fetch('/api/help/state')</script>")))
    tab.click("a:text-is('Open System Settings')")
    tab.wait_for_url("**/setup/")
    tab.wait_for_timeout(800)
    assert tab.locator(".cbm-terms").count() == 0
    tab.goto("/users/")
    met(tab)


@pytest.mark.parametrize("path, rows", [("/mentoradmin/", "#mentorBody tr"), ("/users/", "#gridBody tr")])
def test_staff_find_who_has_not_accepted(tab, path, rows):
    sign_in(tab, "otto.admin")
    met(tab)
    tab.check("#cbmTermsAgree")
    tab.click(".cbm-terms__accept")
    gone(tab)
    tab.goto(path)
    tab.wait_for_selector(rows)
    tab.get_by_role("button", name="Filter").first.click()
    for choice, here, not_here in (("No", "Maya Osei", "Tess Moreau"), ("Yes", "Tess Moreau", "Maya Osei")):
        tab.get_by_role("radio", name=choice, exact=True).last.check()
        tab.wait_for_function("([s, n]) => !document.querySelector(s.split(' ')[0]).textContent.includes(n)", arg=[rows, not_here])
        assert here in tab.inner_text(rows.split()[0])
