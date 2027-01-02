"""The low entries of the courses' walk that were repaired with it (#156, #157):
Marketing Management's words, and hosting on an in-person event."""

from __future__ import annotations

import pytest

from tests.browser_pages import close, local_only
from tests.test_window_messages import ROOT, _browser_installed, _serve_until_ready, browser  # noqa: F401

CAMPAIGNS = (ROOT / "campaigns/frontend/app.js").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def marketing():
    yield from _serve_until_ready("grid_marketing_preview.py", "/campaigns/")


@pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")
def test_a_campaigns_responses_read_in_the_screens_own_words(marketing, browser):  # noqa: F811
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    local_only(page, marketing)
    page.route("**/campaigns/api/campaigns/*/responses", lambda r: r.fulfill(json={
        "responses": [{"id": "s1", "form": "event-registration", "status": "processing",
                       "receivedAt": "2027-01-01 20:00:00", "email": "morgan@riverside.example.com"}],
        "totals": {"event-registration": 1}, "responded": 1, "converted": 0, "became": 0}))
    page.goto(marketing + "/campaigns/record/c000000000000001?lo=1")
    page.locator("button", has_text="Responses").first.click()
    page.locator("#responseRows tr").first.wait_for()
    said = page.inner_text("#responseRows") + page.inner_text("#responseTiles")
    assert "event registration" in said.lower() and "Received" in said
    assert "event-registration" not in said and "processing" not in said
    close(page)


def test_escape_closes_pick_the_email_and_a_new_campaign_opens_next():
    pick = CAMPAIGNS[CAMPAIGNS.index('$("emailPickBtn").addEventListener'):CAMPAIGNS.index('$("emailSignoffBtn").addEventListener')]
    assert pick.count("openModal(") == pick.count("modal.guard = function () { return true; };") == 2
    assert "opens in its own tab" not in CAMPAIGNS


def test_an_in_person_event_shows_no_hosting_method():
    source = (ROOT / "events/frontend/app.js").read_text(encoding="utf-8")
    assert 'if (spec.name === "hostedBy" && raw.format === "In-Person") return;' in source
