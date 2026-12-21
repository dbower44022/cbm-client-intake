"""Topic 149, task 3: a new mailbox's temporary password is emailed, never shown.

With ``TEMP_PASSWORD_EMAIL`` on, Mentor Administration emails the password
from the shared mailbox to the recovery email it set on the mailbox (Email 1,
ruling TP6), and the status window says where it went, or why it did not
(ruling TP1). Off is today's behaviour, event for event.
"""

from __future__ import annotations

import json
import logging

import pytest
from fastapi.testclient import TestClient

from core.config import get_settings
from core.google_directory import MailboxStatus
from mentoradmin import password_mail, service
from tests.test_mentoradmin import (
    GROUP, FakeDirectory, ProvisionClient, _afactory, _app, _USER,
)

PASSWORD = "Tmp-Pa55word-XYZ9"
PERSONAL = "jane.personal@example.com"
NEXT = "Use Send a new temporary password in Other Actions ▾ once this is fixed."


@pytest.fixture(autouse=True)
def _fixed_password(monkeypatch):
    monkeypatch.setattr("mentoradmin.service.gen_temp_password", lambda: PASSWORD)
    monkeypatch.delenv("ORGANIZATION_NAME", raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _settings(monkeypatch, *, ops="info@cbmentors.org", sandbox=""):
    monkeypatch.setenv("OPS_MAILBOX", ops)
    monkeypatch.setenv("SANDBOX_ADDRESS_DOMAIN", sandbox)
    get_settings.cache_clear()
    return get_settings()


class FakeSender:
    def __init__(self, error=None):
        self.error = error
        self.sent = []

    async def __call__(self, settings, to, subject, body):
        if self.error:
            raise self.error
        self.sent.append({"from": settings.ops_mailbox, "to": to,
                          "subject": subject, "body": body})


def _client(email=PERSONAL, **profile):
    contact = {"id": "c1", "firstName": "Jane", "lastName": "Doe"}
    if email is not None:
        contact["emailAddress"] = email
    prof = {"id": "m1", "name": "Jane Doe", "mentorStatus": service.STATUS_ACCEPTED_PROVISIONAL,
            "assignedUserId": None, "cbmEmail": "", "contactRecordId": "c1"}
    prof.update(profile)
    return ProvisionClient(profile=prof, contact=contact)


async def _noop_sleep(_s):
    return None


async def _run(c, d, mailer, **kw):
    return [ev async for ev in service.provision_mentor_email_steps(
        c, "m1", admin_client=c, directory=d, create_mailbox=True, members_group=GROUP,
        poll_seconds=1, poll_timeout=3, sleep=_noop_sleep, password_mail=mailer, **kw,
    )]


def _org(settings):
    from core.branding import render_text
    return render_text("{{org}}", settings)


# --- Email 1 ----------------------------------------------------------------

def test_email_one_words(monkeypatch):
    s = _settings(monkeypatch)
    org = _org(s)
    subject, body = password_mail.compose_new_mailbox(
        s, first_name="Jane", address="jane.doe@cbmentors.org", password=PASSWORD)
    assert subject == f"Your {org} email account"
    assert body == (
        "<p>Hello Jane,</p>"
        f"<p>Your {org} email account is ready.</p>"
        "<p>Email address: jane.doe@cbmentors.org<br>"
        f"Temporary password: {PASSWORD}</p>"
        "<p>Sign in at https://mail.google.com with these. Google will ask you to choose "
        "your own password the first time, and the temporary one then stops working.</p>"
        "<p>If you did not expect this email, reply to it and tell us.</p>"
    )
    _, no_name = password_mail.compose_new_mailbox(
        s, first_name="", address="a@b.org", password="x")
    assert no_name.startswith("<p>Hello,</p>")


@pytest.mark.asyncio
async def test_sent_from_the_shared_mailbox_to_the_recovery_email(monkeypatch):
    s = _settings(monkeypatch)
    sender = FakeSender()
    c, d = _client(), FakeDirectory(MailboxStatus.MISSING)
    events = await _run(c, d, password_mail.mailer(s, sender))

    assert d.created[0]["recovery"] == PERSONAL
    assert d.created[0]["password"] == PASSWORD          # Google got the password
    assert len(sender.sent) == 1
    mail = sender.sent[0]
    assert mail["from"] == "info@cbmentors.org" and mail["to"] == [PERSONAL]
    assert mail["subject"] == f"Your {_org(s)} email account"
    assert PASSWORD in mail["body"] and "jane.doe@cbmentors.org" in mail["body"]

    pw = [e for e in events if e["step"] == "password"]
    assert pw == [{"step": "password", "status": "done",
                   "message": f"The temporary password was emailed to {PERSONAL}."}]
    # sent before the wait for the mailbox to go live
    steps = [(e["step"], e["status"], e["message"]) for e in events]
    i = steps.index(("password", "done", pw[0]["message"]))
    assert steps[i + 1][2].startswith("Created jane.doe@cbmentors.org")
    # the run finishes as today
    assert ("status", "done", "Status set to Provisional") in steps
    final = events[-1]
    assert final["step"] == "done"
    assert final["result"]["passwordEmailed"] is True
    assert final["result"]["passwordEmailedTo"] == PERSONAL
    assert "tempPassword" not in final["result"]
    assert PASSWORD not in json.dumps(events)


@pytest.mark.asyncio
async def test_real_send_goes_through_the_shared_mailbox(monkeypatch):
    """The default sender is passwords/mail.py's: Gmail as OPS_MAILBOX."""
    s = _settings(monkeypatch)
    seen = {}

    class Gmail:
        async def aclose(self):
            seen["closed"] = True

    async def gmail_for(settings, mailbox):
        seen["mailbox"] = mailbox
        return Gmail()

    async def quick(*, gmail, to, subject, body_html, sender_name):
        seen.update(to=to, subject=subject)

    monkeypatch.setattr("comms.service.gmail_for_shared_mailbox", gmail_for)
    monkeypatch.setattr("comms.service.send_quick_message", quick)
    res = await password_mail.send_new_mailbox_password(
        s, to=PERSONAL, first_name="Jane", address="jane.doe@cbmentors.org", password=PASSWORD)
    assert res.sent and res.to == PERSONAL
    assert seen["mailbox"] == "info@cbmentors.org" and seen["to"] == [PERSONAL]
    assert seen["closed"]


# --- the not-sent cases -----------------------------------------------------

async def _not_sent(monkeypatch, *, email=PERSONAL, ops="info@cbmentors.org", sandbox="",
                    error=None, member=False):
    s = _settings(monkeypatch, ops=ops, sandbox=sandbox)
    sender = FakeSender(error)
    c = _client(email, **({"mentorType": "Member"} if member else {}))
    d = FakeDirectory(MailboxStatus.MISSING)
    events = await _run(c, d, password_mail.mailer(s, sender))
    assert d.created, "the mailbox is still created"
    pw = [e for e in events if e["step"] == "password"]
    assert len(pw) == 1 and pw[0]["status"] == "warning"
    # the run still finishes: group, status advance and the done event
    steps = [(e["step"], e["status"]) for e in events]
    assert ("group", "done") in steps and ("status", "done") in steps
    assert events[-1]["step"] == "done"
    assert events[-1]["result"]["passwordEmailed"] is False
    assert PASSWORD not in json.dumps(events)
    return pw[0]["message"], sender, events


@pytest.mark.asyncio
async def test_no_personal_email(monkeypatch):
    msg, sender, _ = await _not_sent(monkeypatch, email=None)
    assert msg == ("The temporary password was not emailed: this mentor has no personal "
                   "email. " + NEXT)
    assert sender.sent == []


@pytest.mark.asyncio
async def test_no_personal_email_says_member_for_a_member(monkeypatch):
    msg, _, _ = await _not_sent(monkeypatch, email=None, member=True)
    assert "this member has no personal email." in msg


@pytest.mark.asyncio
async def test_no_shared_mailbox(monkeypatch):
    msg, sender, _ = await _not_sent(monkeypatch, ops="")
    assert msg == ("The temporary password was not emailed: no shared mailbox is set up "
                   "for sending. " + NEXT)
    assert sender.sent == []


@pytest.mark.asyncio
async def test_sandbox_address_is_stopped_before_the_send(monkeypatch):
    msg, sender, _ = await _not_sent(
        monkeypatch, email="jane@sandbox.example", sandbox="sandbox.example")
    assert msg == ("The temporary password was not emailed: jane@sandbox.example is a "
                   "training address. " + NEXT)
    assert sender.sent == []


@pytest.mark.asyncio
async def test_sandbox_refusal_from_the_gmail_guard(monkeypatch):
    """The Gmail send's own guard (``SandboxAddressRefused``), as
    ``send_quick_message`` re-raises it, gives the same words, never a crash."""
    from comms.service import CommsError
    from core.gmail import SandboxAddressRefused

    try:
        try:
            raise SandboxAddressRefused("Not sent: x")
        except SandboxAddressRefused as inner:
            raise CommsError(str(inner)) from inner
    except CommsError as wrapped:
        error = wrapped
    msg, _, _ = await _not_sent(monkeypatch, error=error)
    assert msg == (f"The temporary password was not emailed: {PERSONAL} is a training "
                   "address. " + NEXT)


@pytest.mark.asyncio
async def test_gmail_error(monkeypatch):
    from core.gmail import GmailError

    msg, _, _ = await _not_sent(monkeypatch, error=GmailError("Gmail send failed (403)"))
    assert msg == ("The temporary password was not emailed: Gmail send failed (403). " + NEXT)


@pytest.mark.asyncio
async def test_a_mailer_that_raises_never_fails_the_run(monkeypatch):
    _settings(monkeypatch)

    async def boom(**kw):
        raise RuntimeError("unexpected")

    c, d = _client(), FakeDirectory(MailboxStatus.MISSING)
    events = await _run(c, d, boom)
    pw = [e for e in events if e["step"] == "password"][0]
    assert pw["status"] == "warning"
    assert pw["message"] == "The temporary password was not emailed: unexpected. " + NEXT
    assert events[-1]["step"] == "done"


@pytest.mark.asyncio
async def test_created_but_not_active_carries_no_password(monkeypatch):
    s = _settings(monkeypatch)
    c, d = _client(), FakeDirectory(MailboxStatus.MISSING, stays_missing=True)
    events = await _run(c, d, password_mail.mailer(s, FakeSender()))
    last = events[-1]
    assert last["status"] == "error"
    assert last["message"] == (
        "The mailbox jane.doe@cbmentors.org was created but is not active yet. Save this "
        "mentor again in a few minutes to finish setting them up. "
        f"The temporary password was emailed to {PERSONAL}.")
    assert "tempPassword" not in last and last["passwordEmailed"] is True
    assert PASSWORD not in json.dumps(events)


@pytest.mark.asyncio
async def test_login_flow_emails_too(monkeypatch):
    s = _settings(monkeypatch)
    sender = FakeSender()
    c = _client(mentorStatus="Approved")
    d = FakeDirectory(MailboxStatus.MISSING)
    events = [ev async for ev in service.provision_mentor_user_steps(
        c, c, "m1", team_name="Mentor Team", directory=d, create_mailbox=True,
        poll_seconds=1, poll_timeout=3, sleep=_noop_sleep,
        password_mail=password_mail.mailer(s, sender),
    )]
    assert sender.sent and sender.sent[0]["to"] == [PERSONAL]
    assert events[-1]["step"] == "done" and "tempPassword" not in events[-1]["result"]
    assert PASSWORD not in json.dumps(events)


@pytest.mark.asyncio
async def test_existing_mailbox_sends_nothing(monkeypatch):
    s = _settings(monkeypatch)
    sender = FakeSender()
    events = await _run(_client(), FakeDirectory(MailboxStatus.EXISTS),
                        password_mail.mailer(s, sender))
    assert sender.sent == [] and not [e for e in events if e["step"] == "password"]


@pytest.mark.asyncio
async def test_training_mentor_untouched(monkeypatch):
    """Topic 146: a training mentor gets no mailbox, so no password and no email."""
    monkeypatch.setenv("TRAINING_MENTORS", "true")
    s = _settings(monkeypatch, sandbox="bma.test")
    sender = FakeSender()
    d = FakeDirectory(MailboxStatus.MISSING)
    events = await _run(_client("jane@bma.test"), d, password_mail.mailer(s, sender))
    assert d.created == [] and sender.sent == []
    assert not [e for e in events if e["step"] == "password"]
    assert events[-1]["result"].get("trainingMentor") is True


# --- the switch off: today's events, exactly ---------------------------------

@pytest.mark.asyncio
async def test_switch_off_is_todays_events_exactly(monkeypatch):
    _settings(monkeypatch)
    c, d = _client(), FakeDirectory(MailboxStatus.MISSING)
    events = await _run(c, d, None)
    assert events == [
        {"step": "mailbox", "status": "running",
         "message": "Checking for the mentor email account — jane.doe@cbmentors.org"},
        {"step": "mailbox", "status": "running",
         "message": "No email account found — creating a new account for "
                    f"jane.doe@cbmentors.org (recovery to {PERSONAL})"},
        {"step": "mailbox", "status": "running",
         "message": "Created jane.doe@cbmentors.org — waiting for it to become active…"},
        {"step": "mailbox", "status": "done", "message": "The mailbox jane.doe@cbmentors.org is active"},
        {"step": "group", "status": "running", "message": f"Adding jane.doe@cbmentors.org to {GROUP}…"},
        {"step": "group", "status": "done", "message": f"jane.doe@cbmentors.org is a member of {GROUP}"},
        {"step": "status", "status": "running", "message": "Setting the status to Provisional…"},
        {"step": "status", "status": "done", "message": "Status set to Provisional"},
        {"step": "done", "status": "done", "message": "The mentor's email account is ready",
         "result": {"email": "jane.doe@cbmentors.org", "mailboxCreated": True,
                    "tempPassword": PASSWORD, "recoveryEmail": PERSONAL, "groupAdded": True,
                    "statusAdvanced": True, "mentorStatus": "Provisional"}},
    ]


@pytest.mark.asyncio
async def test_switch_off_not_active_is_todays_event(monkeypatch):
    _settings(monkeypatch)
    c, d = _client(), FakeDirectory(MailboxStatus.MISSING, stays_missing=True)
    events = await _run(c, d, None)
    assert events[-1] == {
        "step": "mailbox", "status": "error",
        "message": "The mailbox jane.doe@cbmentors.org was created but is not active yet. "
                   "Save this mentor again in a few minutes to finish setting them up.",
        "email": "jane.doe@cbmentors.org", "mailboxCreated": True,
        "tempPassword": PASSWORD, "recoveryEmail": PERSONAL,
    }


# --- the endpoint: the browser, the action log and the web log ---------------

def _endpoint(monkeypatch, *, on):
    from core.google_directory import ResolvedGoogle

    client = _client()
    d = FakeDirectory(MailboxStatus.MISSING)
    monkeypatch.setenv("MENTOR_PROVISION_USERS", "true")
    monkeypatch.setenv("OPS_MAILBOX", "info@cbmentors.org")
    if on:
        monkeypatch.setenv("TEMP_PASSWORD_EMAIL", "true")
    monkeypatch.setattr("mentoradmin.router.current_user", lambda request, key=None: _USER)
    monkeypatch.setattr("mentoradmin.router.client_for", lambda settings, user: client)
    monkeypatch.setattr("mentoradmin.router.admin_client_factory",
                        lambda settings: _afactory(client))

    async def resolved(settings):
        return ResolvedGoogle(d, True, True, GROUP)

    async def active(*a, **kw):
        return True

    monkeypatch.setattr("mentoradmin.router._resolve_google", resolved)
    monkeypatch.setattr("mentoradmin.service._mailbox_becomes_active", active)
    logged = []

    async def record(*a, **kw):
        logged.append(kw)

    monkeypatch.setattr("mentoradmin.router.action_log.record_action", record)
    sent = FakeSender()
    monkeypatch.setattr("passwords.mail.send_shared", sent)
    return d, logged, sent


def test_endpoint_on_never_sends_the_password_anywhere(monkeypatch, caplog):
    d, logged, sent = _endpoint(monkeypatch, on=True)
    caplog.set_level(logging.DEBUG)
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/mentoradmin/api/mentors/m1/provision")
    assert r.status_code == 200
    assert d.created[0]["password"] == PASSWORD
    assert sent.sent and sent.sent[0]["to"] == [PERSONAL] and PASSWORD in sent.sent[0]["body"]
    assert PASSWORD not in r.text and "tempPassword" not in r.text
    assert f"The temporary password was emailed to {PERSONAL}." in r.text
    # the action log
    assert len(logged) == 1
    assert PASSWORD not in json.dumps(logged, default=str)
    assert logged[0]["summary"] == (
        "Email account jane.doe@cbmentors.org created; status moved to Provisional; "
        f"Temporary password emailed to {PERSONAL}.")
    # the web log
    assert PASSWORD not in caplog.text
    assert f"emailed to {PERSONAL}" in caplog.text


def test_endpoint_on_not_sent_is_in_the_action_log(monkeypatch, caplog):
    _endpoint(monkeypatch, on=True)
    monkeypatch.setenv("OPS_MAILBOX", "")
    caplog.set_level(logging.DEBUG)
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/mentoradmin/api/mentors/m1/provision")
    assert PASSWORD not in r.text and PASSWORD not in caplog.text
    assert "no shared mailbox is set up for sending" in r.text


def test_endpoint_off_is_today(monkeypatch):
    d, logged, sent = _endpoint(monkeypatch, on=False)
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/mentoradmin/api/mentors/m1/provision")
    assert sent.sent == []
    assert f'"tempPassword": "{PASSWORD}"' in r.text           # shown for staff to relay
    assert "password" not in [json.loads(line[5:]).get("step")
                              for line in r.text.splitlines() if line.startswith("data:")]
    assert logged[0]["summary"] == (
        "Email account jane.doe@cbmentors.org created; status moved to Provisional.")
    assert PASSWORD not in json.dumps(logged, default=str)
