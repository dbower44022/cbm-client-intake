"""A Scheduled session whose start has passed is asked about before it is saved (#167).

"This date is in the past: Jan 4, 2026. Is that right?" A question, never a
refusal, in Client, Partner and Funder Management alike. These tests drive the
real session form in headless Chromium against the local copy
``scripts/dev/session_invitations_preview.py`` (nothing live is touched), and
skip when Playwright's browser is not installed.
"""

from __future__ import annotations

import os
import socket
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "dev"))
SLUGS = ("mentorsessions", "partnersessions", "sponsorsessions")
HERE = ZoneInfo("America/New_York")
DLG = "dialog.cbm-dlg[open]"
YES, NO = "Save with this date", "Change the date"


def _browser_installed() -> bool:
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            return Path(p.chromium.executable_path).exists()
    except Exception:  # noqa: BLE001
        return False


pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")


class Form:
    """The session form as a member uses it. ``plain``: the page's own form
    (UI standards switches off); ``invitations``: SESSION_INVITATIONS;
    ``ahead`` False: the record has no Scheduled session still to come."""

    def __init__(self, page, base: str, slug: str, *, plain: bool = False, invitations: bool = True,
                 ahead: bool = True):
        self.page, self.plain, self.saves = page, plain, []
        page.on("request", lambda r: self.saves.append(r.post_data_json) if (
            r.method in ("PUT", "POST") and "/sessions" in r.url and "/invitation" not in r.url) else None)
        self._open: set = set()    # requests still waiting for their answer
        page.on("request", self._open.add)
        page.on("requestfinished", self._open.discard)
        page.on("requestfailed", self._open.discard)
        # Chromium drops its open requests (net::ERR_NETWORK_CHANGED) when a
        # network interface comes or goes, and the database tests start and
        # stop containers beside these. So Playwright itself fetches from the
        # local copy, and nothing outside it is fetched at all.
        page.route("**/*", lambda route: route.fulfill(response=route.fetch())
                   if route.request.url.startswith(base) else route.abort())
        page.request.get(base + "/reset")
        if not ahead:
            import session_invitations_preview as preview
            for s in preview.store(slug).values():
                s["status"] = "Completed"
        page.goto(f"{base}/{slug}/record/E1?tab=sessions&invitations={'on' if invitations else 'off'}")
        page.wait_for_selector("#newSessionBtn", state="visible")

    def new(self):
        self.page.click("#newSessionBtn")
        self._opened()

    def edit(self, name: str):
        self.page.get_by_text(name, exact=True).first.click()
        self.page.click("#viewEditBtn")
        self._opened()

    def _opened(self):
        self.page.wait_for_selector("#sessionForm [data-field=dateStart]", state="visible")
        self._settle()

    def _settle(self):
        """Until 0.4 seconds pass with no request open. A fixed wait failed
        once in a full parallel run; the page's "networkidle" state is
        reached once per load and says nothing about later requests."""
        deadline, quiet = time.monotonic() + 15, 0
        while quiet < 4 and time.monotonic() < deadline:
            self.page.wait_for_timeout(100)
            quiet = 0 if self._open else quiet + 1

    def start(self, when: datetime):
        self.page.evaluate(
            """(iso) => {
              const el = document.querySelector('#sessionForm [data-field=dateStart]');
              el.setValue(new Date(iso).toISOString().slice(0, 19).replace('T', ' '));
              el.querySelector('.cbm-dt__date').dispatchEvent(new Event('change', {bubbles: true}));
            }""", when.isoformat())

    def status(self, value: str):
        self.page.select_option("#sessionForm [data-field=status]", value)

    def notes(self, text: str):
        self.page.click("#editorTabs button:has-text('Notes')")
        self.page.locator("#sessionForm [data-field=sessionNotes] .jodit-wysiwyg").click()
        self.page.keyboard.type(text)
        self.page.wait_for_timeout(300)        # the editor reports a change after a moment

    def save(self):
        self.page.click("#saveSessionBtn" if self.plain else f"{DLG} .cbm-dlg__btn--main")
        self._settle()

    def question(self) -> str:
        """The past-date question on screen, or ""."""
        for sel in (f"{DLG} .cbm-dlg__note", "#confirmMsg"):
            for el in self.page.query_selector_all(sel):
                if el.is_visible() and "in the past" in el.inner_text():
                    return el.inner_text()
        return ""

    def press(self, label: str):
        self.page.locator("button:visible", has_text=label).last.click()
        self._settle()

    def on_start(self) -> bool:
        return self.page.evaluate("!!document.activeElement.closest('[data-field=dateStart]')"
                                  " && !document.activeElement.closest('.tab-panel').hidden")

    def shows(self, text: str) -> bool:
        return self.page.get_by_text(text).first.is_visible()


def days(n: float) -> datetime:
    return (datetime.now(HERE) + timedelta(days=n)).replace(second=0, microsecond=0)


def asked(when: datetime, *, time_too: bool = False) -> str:
    text = f"{when:%b} {when.day}, {when.year}"
    if time_too:
        text += f", {when.hour % 12 or 12}:{when:%M} {when:%p}"
    return f"This date is in the past: {text}. Is that right?"


def _serve(plain: bool):
    import uvicorn
    import session_invitations_preview as preview

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(preview.build(plain), port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    end = time.time() + 30
    while not server.started and time.time() < end:
        time.sleep(0.05)
    return server, thread, f"http://127.0.0.1:{port}"


@pytest.fixture(scope="module")
def environment():
    """The local copy runs in this process and sets its chapter's name and
    switches in the environment, some of them only on its first import. Put
    back once the whole file is done, or a later test in the same
    pytest-xdist worker reads them (tests/test_shared_branding.py did, #168)."""
    before = dict(os.environ)
    yield
    os.environ.clear()
    os.environ.update(before)


@pytest.fixture(scope="module", params=[False, True], ids=["popup", "page"])
def site(request, environment):
    server, thread, base = _serve(request.param)
    yield base, request.param
    server.should_exit = True
    thread.join(10)


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def form(site, browser):
    base, plain = site
    contexts = []

    def open_(slug="mentorsessions", **kw):
        ctx = browser.new_context(timezone_id="America/New_York")
        contexts.append(ctx)
        return Form(ctx.new_page(), base, slug, plain=plain, **kw)
    yield open_
    for c in contexts:
        c.close()


@pytest.mark.parametrize("slug", SLUGS)
def test_a_new_session_with_a_past_date_asks_and_both_answers_work(form, slug):
    f = form(slug)
    f.new()
    past = days(-40)
    f.start(past)
    f.page.fill("#sessionForm [data-field=name]", "Typed by hand")
    f.save()
    assert f.question() == asked(past)
    assert f.saves == []
    offered = f.page.locator("#confirmModal button:visible" if f.plain else f"{DLG} .cbm-dlg__buttons button:visible")
    assert offered.all_inner_texts() == [YES, NO]
    f.press(NO)
    assert f.question() == "" and f.on_start()
    assert f.page.input_value("#sessionForm [data-field=name]") == "Typed by hand"
    f.save()
    assert f.question()
    f.press(YES)
    assert len(f.saves) == 1 and f.saves[0]["changes"]["name"] == "Typed by hand"
    assert f.question() == ""


def test_a_future_date_is_not_asked_about_and_the_calendar_question_still_comes(form):
    f = form(invitations=False)
    f.new()
    f.start(days(5))
    f.save()
    assert f.question() == "" and f.page.is_visible("#gcalModal")
    f.press("Save without invite")
    assert len(f.saves) == 1


def test_an_old_scheduled_session_saved_for_its_notes_is_not_asked_about(form):
    f = form()
    f.edit("Winter review")
    f.notes("They will send the lease.")
    f.save()
    assert f.question() == "" and len(f.saves) == 1
    assert list(f.saves[0]["changes"]) == ["sessionNotes"]


def test_a_start_changed_to_a_past_date_asks_once_then_the_update_question(form):
    f = form()
    f.edit("Quarterly check-in")
    past = days(-3)
    f.start(past)
    f.save()
    assert f.question() == asked(past)
    f.press(YES)
    assert f.question() == "" and f.shows("Send update") and f.saves == []
    f.press("Send update")
    assert len(f.saves) == 1 and f.question() == ""


def test_a_status_changed_back_to_scheduled_asks(form):
    f = form()
    f.edit("Kick-off")
    f.status("Scheduled")
    f.save()
    assert f.question().startswith("This date is in the past: ")
    f.press(NO)
    f.status("Completed")
    f.page.fill("#sessionForm [data-field=name]", "Kick-off, held")
    f.save()
    assert f.question() == "" and len(f.saves) == 1


def test_earlier_today_counts_once_its_start_has_passed_and_names_the_time(form):
    now = datetime.now(HERE)
    if now.hour == 0 or now.hour == 23:
        pytest.skip("no earlier or later time today")
    f = form()
    f.new()
    f.start(days(1 / 24))                      # an hour from now: not past
    f.save()
    assert f.question() == ""
    f.press("Cancel")
    earlier = days(-1 / 24)
    f.start(earlier)
    f.save()
    assert f.question() == asked(earlier, time_too=True)


def test_another_past_date_is_asked_about_afresh(form):
    f = form(invitations=False)
    f.new()
    f.start(days(-10))
    f.save()
    assert f.question() == asked(days(-10))
    f.start(days(-20))                         # changed while the question stands
    f.press(YES) if not f.plain else f.page.click("#confirmSave")
    assert f.question() == asked(days(-20)) and f.saves == []


def test_the_follow_up_question_still_comes_after_the_date_is_kept(form):
    """Held after all: the past date asked about, then marked Completed."""
    f = form(invitations=False, ahead=False)
    f.new()
    f.start(days(-10))
    f.save()
    assert f.question()
    f.press(NO)
    f.status("Completed")
    f.page.evaluate("""() => { const el = document.querySelector('[data-field=nextSessionDateTime]');
        el.setValue(new Date(Date.now() + 40 * 864e5).toISOString().slice(0, 19).replace('T', ' ')); }""")
    f.save()
    assert f.question() == "" and f.shows("This will create the agreed next session")
    f.press("Don't send invites")
    assert len(f.saves) == 1 and f.saves[0]["skipFollowUpInvite"] is True


def test_the_calendar_question_comes_after_the_date_is_kept(form):
    """Started two minutes ago: past, and still early enough for an event."""
    f = form(invitations=False)
    f.new()
    f.start(days(-2 / 1440))
    f.save()
    assert f.question() and not f.page.is_visible("#gcalModal")
    f.press(YES)
    assert f.question() == "" and f.page.is_visible("#gcalModal") and f.saves == []
    f.press("Save without invite")
    assert len(f.saves) == 1 and f.question() == ""


def test_leaving_with_unsaved_changes_and_escape(form):
    f = form()
    f.new()
    f.start(days(-40))
    f.press("Cancel") if not f.plain else f.page.click("#editorBackBtn")
    f.press("Save changes")
    assert f.question() == asked(days(-40))
    f.page.keyboard.press("Escape")
    f.page.wait_for_timeout(300)
    assert f.question() == "" and f.on_start() and f.saves == []
