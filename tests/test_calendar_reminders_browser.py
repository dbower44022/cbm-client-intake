"""The Calendar Reminder in a browser (#178, task 3): the home page's rows,
the form one opens, a dismissal, and the switch in My settings.

``scripts/dev/calendar_reminders_preview.py`` serves the application's own
pages and rules over an invented calendar; nothing live is touched.
``CALENDAR_REMINDER_SHOTS=<folder>`` keeps a picture of each step."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from tests.test_session_past_date import _browser_installed

ROOT = Path(__file__).resolve().parents[1]
HELP = "This session uses the entry already in your Google Calendar. Saving it sends nothing."
HOME = "/?as=mentor&rules=1"
SETTINGS = "/mysettings/?as=mentor&rules=1"
CHOICE = "Remind me of meetings in my Google Calendar that have no session."

pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")


@pytest.fixture(scope="module")
def base():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    proc = subprocess.Popen(
        [sys.executable, str(ROOT / "scripts/dev/calendar_reminders_preview.py"), "--port", str(port)],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(600):
            try:
                urllib.request.urlopen(url + "/start", timeout=5)
                break
            except OSError:
                assert proc.poll() is None, "the local copy stopped"
                time.sleep(0.1)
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


class Member:
    def __init__(self, context, base):
        self.context, self.base = context, base
        self.page = context.new_page()
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        # Nothing outside the local copy is asked for (the pages' fonts).
        context.route(lambda url: not url.startswith(base), lambda route: route.abort())

    def home(self, extra=""):
        self.page.goto(self.base + HOME + extra)
        self.page.wait_for_selector(".home2__need")
        return self

    def rows(self):
        self.page.wait_for_selector(".home2__need:has-text('Google Calendar')", state="attached")
        return self.page.locator(".home2__need", has_text="Google Calendar")

    def kinds(self):
        return self.page.eval_on_selector_all(
            ".home2__need", "els => els.map(e => e.querySelector('.cbm-kind-chip').textContent)")

    def shot(self, name, page=None, full=False):
        folder = os.environ.get("CALENDAR_REMINDER_SHOTS")
        if folder:
            page = page or self.page
            page.wait_for_timeout(400)
            page.screenshot(path=f"{folder}/{name}-{page.viewport_size['width']}.png", full_page=full)


@pytest.fixture(params=[1440, 390], ids=["wide", "narrow"])
def member(base, browser, request):
    urllib.request.urlopen(base + "/start", timeout=5)
    ctx = browser.new_context(timezone_id="America/New_York", viewport={"width": request.param, "height": 1000})
    m = Member(ctx, base)
    yield m
    ctx.close()
    assert m.errors == []


def test_the_list_is_drawn_first_and_the_rows_take_their_place(member):
    member.home()
    before = member.kinds()
    assert "Calendar" not in before and "Question" in before      # Google has not answered yet
    member.rows()
    after = member.kinds()
    at = after.index("Calendar")
    assert after[at - 1] == "Question" and after[at + after.count("Calendar")] == "New"
    assert [k for k in after if k != "Calendar"] == before
    names = member.rows().locator(".cbm-row__name").all_inner_texts()
    assert [n for n in names if n][:3] == ["Riverside Bakery", "Lakewood Chamber of Commerce", "Erie Shore Foundation"]
    assert "None" not in member.page.inner_text(".home2__needs") and "Dentist" not in member.page.content()
    assert member.page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    member.rows().first.scroll_into_view_if_needed()
    member.shot("home")
    more = member.page.get_by_role("button", name="more calendar meetings with no session")
    assert more.inner_text() == "Show 4 more calendar meetings with no session"
    more.click()
    assert member.rows().locator("visible=true").count() == 7
    member.shot("home-all", full=True)


@pytest.mark.parametrize("n,app,title,ticked", [
    (0, "mentorsessions", "Pricing talk", "Rosa Rivera"), (1, "partnersessions", "Autumn programme", "Paul Nagy"),
    (2, "sponsorsessions", "Erie Shore Foundation: grant report", "Joe Mentor")])
def test_a_row_opens_the_filled_form_and_goes_once_it_is_saved(member, n, app, title, ticked):
    member.home()
    name = member.rows().nth(n).locator(".cbm-row__name")
    with member.context.expect_page() as opened:
        if n == 0:
            name.click()
        else:       # by keyboard
            name.focus()
            member.page.keyboard.press("Enter")
    record = opened.value
    record.wait_for_selector("#entryHelp", state="visible")
    assert f"/{app}/record/E1" in record.url and record.inner_text("#entryHelp") == HELP
    assert record.input_value("#sessionForm [data-field=name]") == title
    people = record.evaluate(
        "[...document.querySelectorAll('#attendees input:checked')].map(c => c.parentNode.textContent.trim())")
    assert any(ticked in p for p in people)
    member.shot(f"form-{app}", record)
    record.click("dialog.cbm-dlg[open] .cbm-dlg__btn--main")
    record.get_by_text("Session saved").last.wait_for(state="visible")
    member.shot(f"saved-{app}", record)
    was = member.rows().count()
    member.page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")       # back on the home page
    member.page.wait_for_function(
        "n => [...document.querySelectorAll('.home2__need')].filter(e => e.textContent.includes('Google Calendar')).length === n",
        arg=was - 1)


def test_a_dismissed_series_stays_away(member):
    member.home()
    series = member.rows().filter(has_text="Riverside Bakery").nth(1)
    member.page.get_by_role("button", name="more calendar meetings").click()
    words = series.locator(".home2__sub").inner_text()
    member.page.wait_for_timeout(600)        # a press within half a second of a redraw does nothing
    button = series.get_by_role("button", name="Dismiss: Riverside Bakery")
    button.focus()
    member.page.keyboard.press("Enter")
    member.page.wait_for_function("w => !document.body.textContent.includes(w)", arg=words)
    assert member.page.evaluate("document.activeElement.className").startswith("home2__dismiss")
    member.home()
    assert member.rows().count() == 6
    assert words not in member.page.content()


def test_my_settings_stops_it_and_starts_it_again(member):
    page = member.page
    page.goto(member.base + SETTINGS)
    box = page.get_by_label(CHOICE)
    assert box.is_checked() and page.inner_text("#hCalendar") == "Google Calendar"
    assert "for the next 14 days" in page.inner_text("#calendarHelp")
    page.locator("#calendarPanel").scroll_into_view_if_needed()
    member.shot("settings")
    box.focus()
    page.keyboard.press("Space")
    page.get_by_text("Saved. Your Google Calendar will not be looked at.").wait_for()
    member.shot("settings-off")
    member.home()
    page.wait_for_timeout(1500)
    assert "Calendar" not in member.kinds()
    page.goto(member.base + SETTINGS)
    page.wait_for_function("(document.querySelector('#calendarPanel input') || {}).checked === false")
    box.click()
    page.get_by_text("Saved. You will be reminded of meetings that have no session.").wait_for()
    member.home()
    assert member.rows().count() == 7


def test_a_choice_that_is_not_saved_goes_back(member):
    page = member.page
    page.route("**/preferences/calendar.reminders", lambda r: r.fulfill(status=503, json={"detail": "no database"})
               if r.request.method == "PUT" else r.fallback())
    page.goto(member.base + SETTINGS)
    page.get_by_label(CHOICE).click()
    page.get_by_text("Your choice was not saved: no database.").last.wait_for()
    assert page.get_by_label(CHOICE).is_checked()


def test_with_the_switch_off_there_is_nothing(member):
    asked = []
    member.page.on("request", lambda r: asked.append(r.url))
    member.home("&calendar=off")
    member.page.wait_for_timeout(1200)
    assert "Calendar" not in member.kinds()
    assert not [u for u in asked if "needs/calendar" in u]
    member.shot("off-home")
    member.page.goto(member.base + SETTINGS + "&calendar=off")
    member.page.wait_for_selector("#homePanel", state="visible")
    assert member.page.locator("#calendarPanel").is_hidden()
    member.shot("off-settings")


def test_a_read_that_fails_says_so_and_keeps_the_list(member):
    member.page.route("**/home/needs/calendar", lambda r: r.fulfill(status=500, body="no"))
    member.home()
    member.page.get_by_text("Some items could not be read and are not shown.").wait_for()
    assert "Question" in member.kinds()


def test_the_rows_may_come_before_the_list(member):
    member.page.add_init_script("""
      const real = window.fetch;
      window.fetch = (url, o) => String(url).endsWith('/home/needs')
        ? new Promise(ok => setTimeout(ok, 1800)).then(() => real(url, o)) : real(url, o);""")
    member.home()
    member.rows()
    kinds = member.kinds()
    assert kinds[kinds.index("Calendar") - 1] == "Question"


def test_my_settings_fits_the_window(member):
    member.page.goto(member.base + SETTINGS)
    member.page.wait_for_selector("#calendarPanel", state="visible")
    assert member.page.evaluate(
        "[...document.querySelectorAll('.ms__panel')].filter(p => p.offsetWidth"
        " && p.getBoundingClientRect().right > innerWidth).map(p => p.textContent.trim().slice(0, 20))") == []
    assert member.page.evaluate("document.documentElement.scrollWidth <= innerWidth")
