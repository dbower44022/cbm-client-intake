"""What the walk of the four new courses found (#156, #157;
``coordination/sittings/2027-01-01-courses-report.md``), in a browser over the
local copy: the New event pop-up keeps what was typed when Escape closes the
time box or the calendar, and asks for the event type by name."""

from __future__ import annotations

import pytest

from events import config as cfg
from tests.browser_pages import close, local_only
from tests.test_window_messages import _browser_installed, _serve_until_ready, browser  # noqa: F401

pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")


@pytest.fixture(scope="module")
def events():
    yield from _serve_until_ready("grid_events_preview.py", "/events/")


def _new_event(browser, base):  # noqa: F811
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    local_only(page, base)
    shown = ("name", "eventType", "format", "dateStart")
    fields = [{"name": f.name, "label": f.label, "type": f.type, "group": f.group, "big": f.big, "help": f.help,
               "appManaged": False, "hidden": False, "required": f.name in ("name", "eventType"),
               "showWhen": None, "editableWhen": None} for f in cfg.EVENT_FIELDS if f.name in shown]
    page.route("**/events/api/fields", lambda r: r.fulfill(json={
        "fields": fields, "links": [], "presenters": {"enabled": False, "available": False},
        "options": {"eventType": ["In Person Event", "Webinar"], "format": ["In-Person", "Virtual"]},
        "optionLabels": {}, "hosting": None, "chapterKey": "rbm"}))
    page.goto(base + "/events/")
    page.wait_for_selector("#eventRows tr, tbody tr")
    page.click("#newEventBtn")
    page.fill("[name=name]", "Cash flow basics")
    return page


def test_escape_closes_the_time_box_or_the_calendar_and_not_the_new_event(events, browser):  # noqa: F811
    page = _new_event(browser, events)
    grid = ".cbm-dt__pop.open"
    page.click("[name=dateStart] .cbm-dt__time")
    assert page.is_visible(grid)
    page.keyboard.press("Escape")
    assert not page.locator(grid).count()
    assert page.is_visible("#modalTitle") and page.input_value("[name=name]") == "Cash flow basics"
    box = "[name=dateStart] .cbm-date__box"
    page.click("[name=dateStart] .cbm-dt__time")
    page.locator(box).focus()
    page.keyboard.press("ArrowDown")                       # the calendar opens, the time box closes
    assert page.is_visible("[name=dateStart] .cbm-date__pop") and not page.locator(grid).count()
    page.keyboard.press("Escape")
    assert not page.is_visible("[name=dateStart] .cbm-date__pop")
    assert page.is_visible("#modalTitle") and page.input_value("[name=name]") == "Cash flow basics"
    page.keyboard.press("Escape")                              # nothing open inside: Escape is Cancel
    page.wait_for_selector("#modalTitle", state="hidden")
    close(page)


def test_the_event_type_is_marked_required_and_asked_for_by_name(events, browser):  # noqa: F811
    page = _new_event(browser, events)
    label = page.locator(".ev__field", has=page.locator("[name=eventType]")).locator("span").first
    assert label.inner_text().split() == ["Event", "type", "Required"]
    asked: list = []
    page.route("**/events/api/events", lambda r: asked.append(r) if r.request.method == "POST" else r.fallback())
    page.click("#modalSave")
    page.get_by_text("Event type is required. Fill it in, then save.").first.wait_for()
    assert asked == []
    close(page)
