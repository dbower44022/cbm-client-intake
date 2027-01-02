"""After an answer is sent from Submission Admin, the conversation is read again
(#157; ``coordination/sittings/2027-01-01-courses-report.md``, fault 4). In a
browser, over the local copy."""

from __future__ import annotations

import json

import pytest

from tests.browser_pages import close, local_only
from tests.test_window_messages import _browser_installed, _serve_until_ready, browser  # noqa: F401

pytestmark = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")


@pytest.fixture(scope="module")
def ops():
    yield from _serve_until_ready("hosted_ops_preview.py", "/ops/")


def test_after_an_answer_is_sent_the_conversation_is_read_again(ops, browser):  # noqa: F811
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    local_only(page, ops)
    sent: list = []
    row = {"id": "00000000-0000-4000-8000-000000000000", "form_slug": "info-request", "status": "completed",
           "payload": {"email": "ann@riverside.example.com", "first_name": "Ann"}, "result": {}, "viewers": [],
           "notes": [], "attempt_count": 1}
    message = {"id": "m1", "threadId": "t1", "direction": "sent", "fromName": "Riverside", "to": "ann@riverside.example.com",
               "subject": "Your question", "date": "2027-01-01 20:00:00", "snippet": "Hello Ann,", "bodyHtml": "<p>Hello Ann,</p>"}
    page.route("**/ops/api/submissions/*", lambda r: r.fulfill(json=row))
    page.route("**/ops/api/submissions/*/presence", lambda r: r.fulfill(json={"viewers": []}))
    page.route("**/ops/api/submissions/*/messages", lambda r: r.fulfill(json=(
        {"messages": [message]} if sent else {"messages": [], "reason": "No conversation for this submission yet"})))
    page.route("**/ops/api/session", lambda r: _with(r, commsEnabled=True, replyTemplate=""))
    page.route("**/ops/api/mailbox", lambda r: r.fulfill(json={"mailbox": "info@riverside.example.com", "sendEnabled": True}))
    page.route("**/ops/api/emailtemplates**", lambda r: r.fulfill(json={"templates": []}))

    def send(r):
        sent.append(json.loads(r.request.post_data))
        r.fulfill(json={"ok": True})
    page.route("**/ops/api/sendmail", send)
    page.goto(ops + "/ops/?submission=" + row["id"])
    page.click("#detailTabs button[data-tab=communications]")
    page.get_by_text("No conversation for this submission yet").last.wait_for()
    page.locator("#commActions button", has_text="Email the submitter").click()
    page.fill(".qm-subject, input[id*=ubject]", "Your question")
    page.locator(".jodit-wysiwyg").last.click()
    page.keyboard.type("Hello Ann,")
    page.wait_for_timeout(500)                                 # the editor hands its text over a moment later
    page.get_by_role("button", name="Send", exact=True).click()
    page.locator("#commList").get_by_text("Hello Ann,").wait_for()
    assert len(sent) == 1 and sent[0]["submissionId"] == row["id"]
    assert not page.locator("#commList").get_by_text("No conversation").count()
    close(page)


def _with(route, **more):
    answer = route.fetch()
    route.fulfill(response=answer, json={**answer.json(), **more})
