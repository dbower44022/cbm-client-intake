"""A client's own resources link keeps its secret (#158): the email the client
receives has the working link, and every copy the application stores, shows or
puts in a defect report has ``/resources/c/(hidden)``."""

from __future__ import annotations

import base64
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from comms import service as comms_service
from comms.store import MemoryCommsStore
from comms.sync import ingest_message
from core.email_clean import clean_email, hide_client_links, sanitize_original_html
from core.gmail import parse_message
from tests.test_central_modes_browser import MAIN, _fill, _open, base, browser, page  # noqa: F401
from tests.test_comms_send import CFG, USER, FakeGmailSend, espo_with_contacts
from tests.test_comms_sync import FakeEspo, raw_message, scope
from tests.test_email_attachments import Cfg, OriginalEspo
from tests.test_figures_panel_heads import _browser_installed

ROOT = Path(__file__).resolve().parent.parent
SECRET = "aB3-_xYz09QwErTyUiOpAsDfGhJkLzXcVbNmQwErTy1"
LINK = f"https://apps.example.org/resources/c/{SECRET}"

#: The link as it may stand in a text, and what is left of it.
FORMS = {
    LINK: "https://apps.example.org/resources/c/(hidden)",
    f"https://apps.example.org/resources/c/#{SECRET}": "https://apps.example.org/resources/c/#(hidden)",
    f'<a href="{LINK}?x=1">open</a>, then': '<a href="https://apps.example.org/resources/c/(hidden)?x=1">open</a>, then',
    f"{LINK}. {LINK}\n": "https://apps.example.org/resources/c/(hidden). https://apps.example.org/resources/c/(hidden)\n",
    f"https://safe.example/?url=https%3A%2F%2Fapps.example.org%2Fresources%2Fc%2F{SECRET}&data=05":
        "https://safe.example/?url=https%3A%2F%2Fapps.example.org%2Fresources%2Fc%2F(hidden)&data=05",
    f"u=https%253A%252F%252Fa.org%252Fresources%252Fc%252F{SECRET}%26k": "u=https%253A%252F%252Fa.org%252Fresources%252Fc%252F(hidden)%26k",
    "https://urldefense.example/v2/url?u=https-3A__a.org_resources_c_aB3-2D-5FxYz09QwErTyUiOpAsDf&d=Dw":
        "https://urldefense.example/v2/url?u=https-3A__a.org_resources_c_(hidden)&d=Dw",
    # Left as they are: the preview's own forms, and other addresses.
    "https://a.org/resources/c/(hidden) https://a.org/resources/c/…": "https://a.org/resources/c/(hidden) https://a.org/resources/c/…",
    "https://a.org/resources/clients/abc /resources/?q=c/abc": "https://a.org/resources/clients/abc /resources/?q=c/abc",
}


@pytest.mark.parametrize("text, left", FORMS.items())
def test_the_secret_goes_and_the_rest_stays(text, left):
    assert hide_client_links(text) == left


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_page_hides_the_same_as_the_server():
    js = (ROOT / "frontend/shared/busy.js").read_text()
    code = js[js.index("  var CLIENT_LINK ="):js.index("  function hideIn(")]
    script = f"{code}; console.log(JSON.stringify({json.dumps(list(FORMS))}.map(hideLinks)));"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == list(FORMS.values())


def test_a_cleaned_email_and_an_original_hold_no_secret():
    for body, html in ((f"It works: {LINK}", None), ("", f'<p>It works: <a href="{LINK}">{LINK}</a></p>')):
        cleaned = clean_email(body, html, outbound=True)
        assert "resources/c/(hidden)" in cleaned.html + cleaned.text
        assert SECRET not in cleaned.html + cleaned.text + cleaned.snippet + cleaned.quoted
    # A slash written as an entity is a slash once the page is read.
    out = sanitize_original_html(f'<a href="https://a.org&#x2F;resources/c&#47;{SECRET}">Open</a>')
    assert SECRET not in out and "(hidden)" in out


async def test_the_mailbox_syncs_copy_of_a_reply_holds_no_secret():
    espo = FakeEspo()
    parsed = parse_message(raw_message(subject=f"Re: {LINK}", body=f"{LINK} does not open for me, Bob.\n"))
    assert SECRET not in repr(parsed)      # what every reader of a mailbox is given
    assert await ingest_message(espo, MemoryCommsStore(), scope(), parsed)
    kept = json.dumps(list(espo.records.values()), default=str)
    assert "/resources/c/(hidden) does not open for me" in kept and SECRET not in kept


async def test_view_original_holds_no_secret(monkeypatch):
    raw = raw_message(body="x")
    html = f'<p>Thanks</p><blockquote><a href="{LINK}">Open your resources</a><br>{LINK}</blockquote>'
    raw["payload"].update(mimeType="text/html", body={"data": base64.urlsafe_b64encode(html.encode()).decode()})

    class Mailbox:
        mailbox = "bob.mentor@cbmentors.org"

        async def get_message(self, _):
            return raw

        async def aclose(self):
            pass

    async def shared(*_):
        return Mailbox()
    monkeypatch.setattr(comms_service, "gmail_for_shared_mailbox", shared)
    seen = await comms_service.get_original(Cfg(), OriginalEspo(), "comm1", cid_base="/x")
    assert SECRET not in json.dumps(seen) and seen["bodyHtml"].count("/resources/c/(hidden)") == 2


async def test_a_message_stored_before_this_is_shown_without_the_secret():
    espo = FakeEspo()
    espo.records[(comms_service.crm.CONVERSATION, "v1")] = {"name": "Resources"}
    espo.records[(comms_service.crm.COMMUNICATION, "m1")] = {
        comms_service.crm.CONVERSATION_FK: "v1", "bodyCleaned": f"<p>{LINK}</p>"}
    seen = await comms_service.get_conversation(espo, "v1")
    assert seen["messages"][0]["bodyHtml"] == "<p>https://apps.example.org/resources/c/(hidden)</p>"


@pytest.mark.parametrize("refused", [False, True])
async def test_the_client_gets_the_working_link_and_the_crms_copy_does_not(refused):
    gmail, crm_as_user = FakeGmailSend(), FakeEspo()
    if refused:
        async def create(*_):
            raise RuntimeError("no")
        crm_as_user.create = create
    result = await comms_service.send_message(
        settings=None, api_client=espo_with_contacts(), store=MemoryCommsStore(), gmail=gmail, cfg=CFG,
        parent_id="E1", user=USER, to=["james@acme.test"], subject="Resources", user_client=crm_as_user,
        body_html=f'<p><a href="{LINK}">Open your resources</a></p>')
    [(mime, _)] = gmail.sent
    assert LINK in mime.get_body(("html",)).get_content()
    assert SECRET not in json.dumps(result, default=str)     # what a retry would send again, too
    if not refused:
        [email] = [r for (entity, _), r in crm_as_user.records.items() if entity == "Email"]
        assert "/resources/c/(hidden)" in email["body"] and SECRET not in email["body"]


@pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")
def test_a_defect_report_holds_no_secret(page):  # noqa: F811
    """Everything the page keeps for a report, then the report itself, with
    the link in an answer, a refusal, the console, a click and a box."""
    page.route(re.compile("/reporting/api/mail-"), lambda route: route.fulfill(
        status=500 if "bad" in route.request.url else 200, content_type="application/json",
        body=json.dumps({"detail": f"Not sent: {LINK}", "bodyHtml": f'<a href="{LINK}">x</a>'})))
    page.evaluate("""async link => {
      await fetch('/reporting/api/mail-good', {method: 'POST', body: JSON.stringify({html: link})}).then(r => r.text());
      await fetch('/reporting/api/mail-bad').then(r => r.text());
      await fetch('/reporting/api/mail-/resources/c/' + link.split('/').pop()).then(r => r.text());
      console.error('Could not open ' + link);
      const b = document.createElement('button'); b.textContent = link; document.querySelector('main').append(b); b.click();
      const i = document.createElement('input'); i.setAttribute('aria-label', 'Message'); i.value = link;
      document.querySelector('main').append(i); }""", LINK)
    page.wait_for_function("CBMBusy.recentBodies().filter(b => b.url.includes('mail-')).length === 3")
    kept = page.evaluate("""JSON.stringify([CBMBusy.recentBodies(), CBMBusy.recentRequests(), CBMBusy.recentFailures(),
      CBMBusy.recentActions(), CBMBusy.recentConsole(), Object.values(sessionStorage)])""")
    assert SECRET not in kept and kept.count("/resources/c/(hidden)") >= 6
    _open(page)
    _fill(page, f"This does not open: {LINK}")
    page.check("input[value=production][name=cbm-rpt-destination]")
    page.click(MAIN)
    page.wait_for_selector("text=/^Sent, reference/")
    [sent] = page.sent
    assert SECRET not in json.dumps(sent)
    assert sent["title"] == "This does not open: https://apps.example.org/resources/c/(hidden)"
    assert any(f["value"].endswith("/resources/c/(hidden)") for f in sent["state"]["fields"])
