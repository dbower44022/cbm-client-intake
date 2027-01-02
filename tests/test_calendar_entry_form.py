"""The session form opened from a calendar entry, in a browser (#178, task 2).

``scripts/dev/calendar_entry_preview.py`` serves the application's own pages
over the real session engine and an invented calendar; nothing live is
touched. ``CALENDAR_ENTRY_SHOTS=<folder>`` keeps a picture of each step.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from tests.test_session_past_date import DLG, _browser_installed, close, local_only

ROOT = Path(__file__).resolve().parents[1]
SLUGS = ("mentorsessions", "partnersessions", "sponsorsessions")
PEOPLE = {"mentorsessions": ("Riverside monthly", "Rosa Rivera", "Luis Rivera", "Ana Rivera"),
          "partnersessions": ("Lakewood monthly", "Grace Obi", "Paul Nagy", "Marta Lind"),
          "sponsorsessions": ("Erie monthly", "Dev Shah", "Nora Kim", "Lee Chen")}
HELP = "This session uses the entry already in your Google Calendar. Saving it sends nothing."
GONE = "This meeting is no longer in your Google Calendar."

pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")


@pytest.fixture(scope="module", params=[False, True], ids=["popup", "page"])
def site(request):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    proc = subprocess.Popen(
        [sys.executable, str(ROOT / "scripts/dev/calendar_entry_preview.py"), "--port", str(port),
         *(["--plain"] if request.param else [])],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(600):
            try:
                urllib.request.urlopen(base + "/reset", timeout=5)
                break
            except OSError:
                assert proc.poll() is None, "the local copy stopped"
                time.sleep(0.1)
        else:
            raise AssertionError("the local copy did not start")
        yield base, request.param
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


class Form:
    def __init__(self, page, base, plain, slug):
        self.page, self.base, self.plain, self.slug = page, base, plain, slug
        self.asked, self.sent = [], []
        page.on("request", lambda r: self.asked.append(r.url) if "/api/" in r.url else None)
        page.on("request", lambda r: self.sent.append(r.post_data_json) if r.method in ("POST", "PUT")
                and "/sessions" in r.url and "/invitation" not in r.url else None)
        local_only(page, base)

    def open(self, entry, tab="sessions"):
        self.page.goto(f"{self.base}/{self.slug}/record/E1?tab={tab}" + (f"&fromCalendar={entry}" if entry else ""))
        self.page.locator("#newSessionBtn, #sessionForm [data-field=name]").locator("visible=true").first.wait_for()

    def form(self, entry):
        self.open(entry)
        self.page.wait_for_selector("#entryHelp", state="visible")
        return self

    def edit(self, name):
        self.open("")
        self.page.get_by_text(name, exact=True).first.click()
        self.page.click("#viewEditBtn")
        self.page.wait_for_selector("#sessionForm [data-field=dateStart]", state="visible")
        self.page.wait_for_timeout(700)

    def value(self, field):
        return self.page.input_value(f"#sessionForm [data-field={field}]")

    def title(self, text):
        self.page.fill("#sessionForm [data-field=name]", text)

    def later(self):
        """A day later, through the date control."""
        self.page.evaluate("""() => {
          const el = document.querySelector('#sessionForm [data-field=dateStart]');
          const at = new Date(window.CBMDateTime.read(el).replace(' ', 'T') + 'Z');
          at.setDate(at.getDate() + 1);
          el.setValue(at.toISOString().slice(0, 19).replace('T', ' '));
          el.querySelector('.cbm-dt__date').dispatchEvent(new Event('change', {bubbles: true}));
        }""")

    def ticked(self):
        return self.page.evaluate("[...document.querySelectorAll('#attendees input:checked')].map(c => c.parentNode.textContent.trim())")

    def save(self):
        self.page.click("#saveSessionBtn" if self.plain else f"{DLG} .cbm-dlg__btn--main")

    def sees(self, text):
        self.page.get_by_text(text).last.wait_for(state="visible", timeout=8000)

    def press(self, label):
        self.page.locator("button:visible", has_text=label).last.click()

    def calendar(self):
        return self.page.request.get(f"{self.base}/{self.slug}/calendar.json").json()

    def shot(self, name):
        folder = os.environ.get("CALENDAR_ENTRY_SHOTS")
        if folder and not self.plain:
            self.page.wait_for_timeout(300)
            self.page.screenshot(path=f"{folder}/{self.slug.removesuffix('sessions')}-{name}-{self.page.viewport_size['width']}.png")


@pytest.fixture(params=[1440, 390], ids=["wide", "narrow"])
def form(site, browser, request):
    base, plain = site
    contexts = []

    def make(slug):
        urllib.request.urlopen(base + "/reset", timeout=5)
        ctx = browser.new_context(timezone_id="America/New_York",
                                  viewport={"width": request.param, "height": 900})
        contexts.append(ctx)
        return Form(ctx.new_page(), base, plain, slug)
    yield make
    for c in contexts:
        for p in c.pages:
            close(p)
        c.close()


@pytest.mark.parametrize("slug", SLUGS)
def test_a_guest_match_fills_the_form_and_the_save_sends_nothing(form, slug):
    f = form(slug)
    before = f.calendar()
    f.form("guest")
    title, contact, _luis, _other = PEOPLE[slug]
    assert "fromCalendar" not in f.page.url and "tab=sessions" in f.page.url
    assert f.value("name") == title and f.value("duration") == "2700"
    assert f.value("videoMeetingLink") == "https://zoom.us/j/5550123"
    assert f.ticked() == [contact, "Joe Mentor (SBM)"]
    assert f.page.inner_text("#entryHelp") == HELP
    # No invitation is offered: nothing goes out.
    assert not f.page.is_visible("#invMessageBox") and not f.page.is_visible("#invOthers")
    f.shot("guest-form")
    f.title("Monthly review")
    f.later()
    f.page.select_option("#sessionForm [data-field=duration]", "3600")
    f.page.wait_for_function("document.querySelector('#entryHelp').textContent.includes('keeps its own')")
    assert f.page.inner_text("#entryHelp") == (
        HELP + " The calendar entry keeps its own title, date and length until you send an update.")
    f.shot("guest-form-changed")
    f.save()
    f.page.wait_for_selector("#editorView", state="hidden")
    f.sees("Monthly review")
    (body,) = f.sent
    assert body["calendarEntryId"] == "guest" and "invitation" not in body
    assert not any("invitation/preview" in u for u in f.asked)
    assert f.calendar() == before
    # The section says so, and offers the update.
    f.page.get_by_text("Monthly review", exact=True).first.click()
    f.sees("This session uses an entry typed in Google Calendar. Nothing has been sent from here.")
    f.shot("saved-session")
    f.press("Send update")
    f.sees(f"Title in Google Calendar: '{title}' becomes 'Monthly review'")
    f.sees("Length in Google Calendar: 45 minutes becomes 60 minutes")


@pytest.mark.parametrize("slug", SLUGS)
def test_a_title_match_ticks_the_contact_named(form, slug):
    f = form(slug).form("title")
    assert f.ticked() == [PEOPLE[slug][1], "Joe Mentor (SBM)"]
    assert f.value("videoMeetingLink") == "" and f.value("duration") == "1800"
    f.shot("title-form")


@pytest.mark.parametrize("slug", SLUGS)
def test_an_entry_somebody_else_organizes(form, slug):
    f = form(slug).form("other")
    f.later()
    f.page.wait_for_function("document.querySelector('#entryHelp').textContent.includes('Ask them')")
    assert f.page.inner_text("#entryHelp") == (
        f"{HELP} The entry is on {PEOPLE[slug][3]}'s calendar and keeps its own date. "
        "Ask them to change it there.")
    f.shot("other-form")
    before = f.calendar()
    f.edit("Planning day")
    f.later()
    f.save()
    f.sees(f"This meeting is on {PEOPLE[slug][3]}'s calendar. Ask them to move it there.")
    f.shot("other-notice")
    assert f.calendar() == before
    assert not f.page.is_visible("text=Send update")


@pytest.mark.parametrize("slug", SLUGS)
def test_an_entry_gone_at_the_save_offers_an_ordinary_session(form, slug):
    f = form(slug).form("vanishes")
    f.title("Budget talk, part two")
    f.save()
    f.sees(GONE + " Nothing was saved. You can save an ordinary session instead. "
           "You are asked before any invitation is sent.")
    f.shot("gone-at-save")
    f.press("Cancel")
    assert f.value("name") == "Budget talk, part two"          # nothing typed is lost
    f.save()
    f.sees("Nothing was saved.")
    if not f.plain:   # Escape is Cancel, and the form stays
        f.page.keyboard.press("Escape")
        assert f.value("name") == "Budget talk, part two" and f.page.is_visible("#entryHelp")
        f.save()
        f.sees("Nothing was saved.")
    f.press("Save an ordinary session")
    f.sees("Save without inviting")                            # asked before anything goes out
    f.shot("gone-then-ordinary")
    assert not any(e.startswith("ev") for e in f.calendar())
    f.press("Save without inviting")
    f.page.wait_for_selector("#editorView", state="hidden")
    assert "calendarEntryId" not in f.sent[-1] and f.sent[-1]["invitation"] == "withoutInviting"


@pytest.mark.parametrize("slug", SLUGS)
def test_an_entry_that_cannot_be_opened(form, slug):
    f = form(slug)
    f.open("nothere")
    f.sees(GONE + " You can add an ordinary session instead.")
    f.shot("gone-at-open")
    f.press("Add an ordinary session")
    f.page.wait_for_selector("#sessionForm [data-field=name]", state="visible")
    assert f.page.query_selector("#entryHelp") is None and len(f.ticked()) == 5
    f.open("tied")
    f.sees("This meeting already has a session. Look for it in the list of sessions.")
    assert not f.page.is_visible("text=Add an ordinary session")


def test_the_place_typed_in_google_calendar_is_carried_into_the_session(form):
    """#180: it stayed on the calendar, and the session said nothing of it."""
    f = form("partnersessions").form("title")
    assert f.value("locationDetails") == "Lakewood Library, Room 4"
    f.shot("place")
    f.save()
    f.page.wait_for_selector("#editorView", state="hidden")
    (body,) = f.sent
    assert body["changes"]["locationDetails"] == "Lakewood Library, Room 4"


@pytest.mark.parametrize("slug", SLUGS)
def test_the_send_update_pop_up_says_what_it_replaces(form, slug):
    f = form(slug)
    f.edit("Coffee and numbers")
    f.title("Spring plan")
    f.page.locator("#attendees label", has_text=PEOPLE[slug][2]).locator("input").uncheck()
    f.save()
    f.sees("Title in Google Calendar: 'Coffee and numbers' becomes 'Spring plan'")
    f.sees(f"Guest removed: {PEOPLE[slug][2]}, ")
    f.sees("Guest removed: Tom Baker, tom.baker@supplier.example")
    f.sees("With Send update, the message above replaces any description typed in the calendar entry.")
    assert not f.page.is_visible("text=Title: Spring plan")     # said once
    f.shot("send-update")
    f.press("Send update")
    f.page.wait_for_selector("#editorView", state="hidden")
    entry = f.calendar()["tied"]
    assert entry["summary"] == "Spring plan" and len(entry["attendees"]) == 1
    # From now on it is as any other: none of those lines again.
    f.edit("Spring plan")
    f.title("Spring plan, second")
    f.save()
    f.sees("Title: Spring plan, second, was Spring plan")
    assert not f.page.is_visible("text=in Google Calendar:")


def test_by_keyboard_alone(form):
    f = form("mentorsessions").form("guest")
    if f.plain:
        pytest.skip("the pop-up's keyboard")
    f.page.focus("#sessionForm [data-field=name]")
    f.page.keyboard.press("End")
    f.page.keyboard.type(" call")
    f.sees("The calendar entry keeps its own title until you send an update.")
    described = f.page.get_attribute("#sessionForm [data-field=name]", "aria-describedby")
    assert described == "entryHelp"
    f.page.keyboard.press("Enter")                              # Enter saves from a one-line field
    f.page.wait_for_selector("#editorView", state="hidden")
    assert f.sent[0]["calendarEntryId"] == "guest"
    f.form("vanishes")
    f.page.focus("#sessionForm [data-field=name]")
    f.page.keyboard.press("Enter")
    f.sees("Nothing was saved.")
    assert f.page.evaluate("document.activeElement.textContent") == "Save an ordinary session"
    f.page.keyboard.press("Tab")
    assert f.page.evaluate("document.activeElement.textContent") == "Cancel"
    f.page.keyboard.press("Enter")
    assert f.page.evaluate("document.activeElement.dataset.field") == "name"


def test_no_button_is_greyed_out_and_a_draft_keeps_to_its_entry(form):
    f = form("mentorsessions").form("guest")
    f.title("Half typed")
    f.page.wait_for_timeout(1500)
    grey = "[...document.querySelectorAll('button:not(.jodit-toolbar-button__button)')].filter(b => b.disabled && b.getClientRects().length).map(b => b.outerHTML.slice(0, 90))"
    assert f.page.evaluate(grey) == []
    f.form("title")
    assert not f.page.is_visible("#sessionDraftBar")            # another entry's typing
    f.form("guest")
    f.press("Restore them")
    assert f.value("name") == "Half typed" and "keeps its own title" in f.page.inner_text("#entryHelp")


@pytest.mark.parametrize("status,shown", [
    (404, None), (500, "The server is unwell"),
    (409, {"why": "another refusal"})])      # an object no caller knows reads as it always did
def test_switched_off_or_failing_the_address_opens_the_sessions_tab(form, status, shown):
    f = form("mentorsessions")
    f.page.route("**/calendarentry/**", lambda r: r.fulfill(
        status=status, json={"detail": shown or "Not found"}))
    f.open("guest")
    if shown:
        f.sees(shown if isinstance(shown, str) else '{"why":"another refusal"}')
    else:
        f.page.wait_for_timeout(400)
        assert not f.page.is_visible(DLG) and not f.page.is_visible("#editorView")
    assert f.page.get_attribute('[data-dtab="sessions"]', "aria-selected") == "true"
