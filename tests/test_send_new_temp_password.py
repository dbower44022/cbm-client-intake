"""Topic 149, task 4: Send a new temporary password (rulings TP1, TP2, TP5).

Mentor Administration's record page offers, behind ``TEMP_PASSWORD_EMAIL``,
**Send a new temporary password** in an Other Actions ▾ beside Save changes.
The password is set in Google with change-at-next-login and emailed (Email 2,
ruling TP6) from the shared mailbox ONLY to the recovery email Google holds,
never to the record's Email; an administrator account is refused; a mailbox
with no recovery email is refused (TP5). The password is never in a response
or a log.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from core.config import get_settings
from core.google_directory import DirectoryUser, GoogleDirectory, GoogleDirectoryError
from mentoradmin import password_mail, service
from tests.test_mentoradmin import ProvisionClient, _app, _USER

ROOT = Path(__file__).resolve().parent.parent
PASSWORD = "New-Pa55word-QRS7"
CBM = "jane.doe@cbmentors.org"
GOOGLE_RECOVERY = "jane@gmail.com"


@pytest.fixture(autouse=True)
def _fixed_password(monkeypatch):
    monkeypatch.setattr("mentoradmin.service.gen_temp_password", lambda: PASSWORD)
    monkeypatch.delenv("ORGANIZATION_NAME", raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _settings(monkeypatch, *, ops="info@cbmentors.org", sandbox="", training=False):
    monkeypatch.setenv("OPS_MAILBOX", ops)
    monkeypatch.setenv("SANDBOX_ADDRESS_DOMAIN", sandbox)
    monkeypatch.setenv("TRAINING_MENTORS", "true" if training else "false")
    get_settings.cache_clear()
    return get_settings()


def _org(settings):
    from core.branding import render_text
    return render_text("{{org}}", settings)


class FakeGDir:
    """Google's side: one user, its recovery email and administrator flag."""

    def __init__(self, *, found=True, recovery=GOOGLE_RECOVERY, admin=False,
                 read_error=None, set_error=None):
        self.user = DirectoryUser(found=found, recovery_email=recovery, is_admin=admin)
        self.read_error, self.set_error = read_error, set_error
        self.reads, self.passwords, self.recoveries = [], [], []

    async def get_user(self, email):
        self.reads.append(email)
        if self.read_error:
            raise GoogleDirectoryError(self.read_error)
        return self.user

    async def set_password(self, email, password):
        if self.set_error:
            raise GoogleDirectoryError(self.set_error)
        self.passwords.append((email, password))

    async def set_recovery_email(self, email, recovery):
        self.recoveries.append((email, recovery))


class FakeSender:
    def __init__(self, error=None):
        self.error, self.sent = error, []

    async def __call__(self, settings, to, subject, body):
        if self.error:
            raise self.error
        self.sent.append({"from": settings.ops_mailbox, "to": to, "subject": subject, "body": body})


def _client(*, cbm=CBM, email="jane.record@example.com", mentor_type=None, first="Jane"):
    contact = {"id": "c1", "firstName": first, "lastName": "Doe"}
    if email is not None:
        contact["emailAddress"] = email
    prof = {"id": "m1", "name": "Jane Doe", "mentorStatus": "Active", "cbmEmail": cbm,
            "contactRecordId": "c1", "mentorType": mentor_type}
    return ProvisionClient(profile=prof, contact=contact)


async def _send(client, gdir, settings, sender=None):
    return await service.send_new_temp_password(
        client, "m1", directory=gdir, settings=settings, sender=sender or FakeSender())


# --- Email 2 -----------------------------------------------------------------

def test_email_two_words(monkeypatch):
    s = _settings(monkeypatch)
    org = _org(s)
    subject, body = password_mail.compose_new_password(
        s, first_name="Jane", address=CBM, password=PASSWORD)
    assert subject == f"A new password for your {org} email account"
    assert body == (
        "<p>Hello Jane,</p>"
        f"<p>A new temporary password has been set for your {org} email account. "
        "Your previous password no longer works.</p>"
        f"<p>Email address: {CBM}<br>"
        f"Temporary password: {PASSWORD}</p>"
        "<p>Sign in at https://mail.google.com with these. Google will ask you to choose "
        "your own password the first time.</p>"
        "<p>If you did not ask for this, reply to this email and tell us.</p>"
    )
    _, no_name = password_mail.compose_new_password(s, first_name="", address="a@b.org", password="x")
    assert no_name.startswith("<p>Hello,</p>")


# --- step 1 and step 2's refusals: their words, and no Google write ----------

@pytest.mark.asyncio
async def test_no_chapter_email_is_refused(monkeypatch):
    s = _settings(monkeypatch)
    g, sender = FakeGDir(), FakeSender()
    r = await _send(_client(cbm=""), g, s, sender)
    assert r["message"] == "Jane has no chapter email account, so there is no password to send."
    assert (r["ok"], r["passwordSet"]) == (False, False)
    assert g.reads == [] and g.passwords == [] and sender.sent == []


@pytest.mark.asyncio
async def test_a_training_mentor_is_refused(monkeypatch):
    s = _settings(monkeypatch, sandbox="bma.test", training=True)
    g = FakeGDir()
    r = await _send(_client(cbm="jane.doe@bma.test", email="jane@bma.test"), g, s)
    assert r["message"] == "Jane has no chapter email account, so there is no password to send."
    assert g.reads == [] and g.passwords == []


@pytest.mark.asyncio
async def test_no_google_account_is_refused(monkeypatch):
    s = _settings(monkeypatch)
    g = FakeGDir(found=False)
    r = await _send(_client(), g, s)
    assert r["message"] == f"Google has no account for {CBM}."
    assert g.passwords == []


@pytest.mark.asyncio
async def test_an_administrator_account_is_refused(monkeypatch):
    s = _settings(monkeypatch)
    g, sender = FakeGDir(admin=True), FakeSender()
    r = await _send(_client(), g, s, sender)
    assert r["message"] == (f"{CBM} is a Google administrator account. Its password is "
                            "changed in Google only.")
    assert g.passwords == [] and sender.sent == []


@pytest.mark.asyncio
async def test_no_recovery_email_is_refused(monkeypatch):
    s = _settings(monkeypatch)
    g = FakeGDir(recovery=None)
    r = await _send(_client(), g, s)
    assert r["message"] == (f"Google holds no recovery email for {CBM}, so no password can be "
                            "sent. An administrator adds one in Google, then tries again.")
    assert g.passwords == []


@pytest.mark.asyncio
async def test_no_shared_mailbox_is_refused_before_any_change(monkeypatch):
    s = _settings(monkeypatch, ops="")
    g = FakeGDir()
    r = await _send(_client(), g, s)
    assert r["message"].startswith("No new password was set: no shared mailbox is set up for sending.")
    assert g.passwords == [] and r["passwordSet"] is False


@pytest.mark.asyncio
async def test_a_training_recovery_address_is_refused_before_any_change(monkeypatch):
    s = _settings(monkeypatch, sandbox="bma.test")
    g = FakeGDir(recovery="jane@bma.test")
    r = await _send(_client(), g, s)
    assert "jane@bma.test, the recovery email held by Google, is a training address" in r["message"]
    assert g.passwords == []


@pytest.mark.asyncio
async def test_google_unreachable_or_not_connected_changes_nothing(monkeypatch):
    s = _settings(monkeypatch)
    g = FakeGDir(read_error="HTTP 503")
    r = await _send(_client(), g, s)
    assert r["message"] == f"Google could not be asked about {CBM}: HTTP 503. Nothing was changed."
    assert g.passwords == []
    r = await service.send_new_temp_password(_client(), "m1", directory=None, settings=s)
    assert r["message"].startswith("Google Workspace is not connected in Email Setup")


@pytest.mark.asyncio
async def test_google_refusing_the_password_sends_nothing(monkeypatch):
    s = _settings(monkeypatch)
    g, sender = FakeGDir(set_error="HTTP 400 weak password"), FakeSender()
    r = await _send(_client(), g, s, sender)
    assert r["message"] == ("Google did not accept the new password: HTTP 400 weak password. "
                            "Nothing was changed.")
    assert sender.sent == [] and r["passwordSet"] is False


# --- the send ----------------------------------------------------------------

@pytest.mark.asyncio
async def test_set_with_change_at_next_login_then_emailed_to_googles_address(monkeypatch):
    s = _settings(monkeypatch)
    g, sender = FakeGDir(), FakeSender()
    r = await _send(_client(email="jane.outlook@example.com"), g, s, sender)
    assert g.passwords == [(CBM, PASSWORD)]
    assert len(sender.sent) == 1
    mail = sender.sent[0]
    # Google's recovery email, never the record's Email (TP2)
    assert mail["to"] == [GOOGLE_RECOVERY] and mail["from"] == "info@cbmentors.org"
    assert mail["subject"] == f"A new password for your {_org(s)} email account"
    assert PASSWORD in mail["body"] and CBM in mail["body"]
    assert r == {"email": CBM, "recoveryEmail": GOOGLE_RECOVERY, "ok": True, "passwordSet": True,
                 "sentTo": GOOGLE_RECOVERY,
                 "message": f"A new temporary password was emailed to {GOOGLE_RECOVERY}.",
                 "logLine": f"New temporary password emailed to {GOOGLE_RECOVERY}"}
    assert PASSWORD not in json.dumps(r)


@pytest.mark.asyncio
async def test_a_failed_email_after_the_set_gives_the_foots_words(monkeypatch):
    s = _settings(monkeypatch)
    g = FakeGDir()
    r = await _send(_client(), g, s, FakeSender(error=RuntimeError("Gmail said 429 rate limited")))
    assert g.passwords == [(CBM, PASSWORD)]
    assert (r["ok"], r["passwordSet"]) == (False, True)
    assert r["message"] == ("A new password was set, but the email did not go: Gmail said 429 "
                            "rate limited. Press Send new password again once this is fixed.")
    assert PASSWORD not in json.dumps(r)


# --- the pop-up's words ------------------------------------------------------

@pytest.mark.asyncio
async def test_the_popup_names_googles_address(monkeypatch):
    s = _settings(monkeypatch)
    chk = await service.check_new_temp_password(
        _client(email=GOOGLE_RECOVERY), "m1", directory=FakeGDir(), settings=s)
    assert chk.ok and not chk.mismatch
    assert chk.paragraphs() == [
        f"This sets a new temporary password for {CBM} and emails it to {GOOGLE_RECOVERY}, "
        "the recovery email held by Google. Jane's current password stops working at once."]


@pytest.mark.asyncio
async def test_the_mismatch_line(monkeypatch):
    s = _settings(monkeypatch)
    chk = await service.check_new_temp_password(
        _client(email="jane@outlook.com"), "m1", directory=FakeGDir(), settings=s)
    assert chk.mismatch
    assert chk.paragraphs()[1] == (
        "The record's email is jane@outlook.com, which is different. The password goes only "
        "to the address Google holds. To change that address, Jane updates the personal email "
        "in My Profile, or an administrator changes the recovery email in Google.")


@pytest.mark.asyncio
async def test_the_check_changes_nothing(monkeypatch):
    s = _settings(monkeypatch)
    c, g = _client(), FakeGDir()
    await service.check_new_temp_password(c, "m1", directory=g, settings=s)
    assert c.updates == [] and g.passwords == [] and g.recoveries == []


# --- the endpoints -----------------------------------------------------------

def _endpoint(monkeypatch, *, on=True, gdir=None):
    from core.google_directory import ResolvedGoogle

    client, g = _client(), gdir or FakeGDir()
    monkeypatch.setenv("OPS_MAILBOX", "info@cbmentors.org")
    monkeypatch.setenv("TEMP_PASSWORD_EMAIL", "true" if on else "false")
    monkeypatch.setattr("mentoradmin.router.current_user", lambda request, key=None: _USER)
    monkeypatch.setattr("mentoradmin.router.client_for", lambda settings, user: client)

    async def resolved(settings):
        return ResolvedGoogle(g, True, True, "")

    monkeypatch.setattr("mentoradmin.router._resolve_google", resolved)
    logged = []

    async def record(*a, **kw):
        logged.append(kw)

    monkeypatch.setattr("mentoradmin.router.action_log.record_action", record)
    sent = FakeSender()
    monkeypatch.setattr("passwords.mail.send_shared", sent)
    return g, logged, sent


def test_endpoint_off_is_404_and_the_page_gets_no_menu(monkeypatch):
    g, logged, sent = _endpoint(monkeypatch, on=False)
    with TestClient(_app(monkeypatch)) as c:
        assert c.get("/mentoradmin/api/session").json()["tempPasswordEmail"] is False
        assert c.get("/mentoradmin/api/mentors/m1/new-password").status_code == 404
        assert c.post("/mentoradmin/api/mentors/m1/new-password").status_code == 404
    assert g.reads == [] and g.passwords == [] and sent.sent == [] and logged == []


def test_endpoint_on_never_answers_or_logs_the_password(monkeypatch, caplog):
    g, logged, sent = _endpoint(monkeypatch)
    caplog.set_level(logging.DEBUG)
    with TestClient(_app(monkeypatch)) as c:
        assert c.get("/mentoradmin/api/session").json()["tempPasswordEmail"] is True
        check = c.get("/mentoradmin/api/mentors/m1/new-password").json()
        assert check["canSend"] is True and check["title"] == "Send a new temporary password"
        assert check["mismatch"] is True                  # the record holds another address
        assert len(check["paragraphs"]) == 2
        assert g.passwords == []                         # opening the pop-up changes nothing
        r = c.post("/mentoradmin/api/mentors/m1/new-password")
    assert r.status_code == 200
    body = r.json()
    assert body["message"] == f"A new temporary password was emailed to {GOOGLE_RECOVERY}."
    assert "logLine" not in body
    assert g.passwords == [(CBM, PASSWORD)] and sent.sent[0]["to"] == [GOOGLE_RECOVERY]
    assert PASSWORD not in r.text and PASSWORD not in caplog.text
    assert PASSWORD not in json.dumps(logged, default=str)
    assert len(logged) == 1 and logged[0]["summary"] == (
        f"New temporary password emailed to {GOOGLE_RECOVERY}.")
    assert logged[0]["parent_id"] == "m1" and logged[0]["outcome"] == "Success"


def test_endpoint_refusal_is_answered_and_recorded(monkeypatch):
    g, logged, sent = _endpoint(monkeypatch, gdir=FakeGDir(admin=True))
    with TestClient(_app(monkeypatch)) as c:
        check = c.get("/mentoradmin/api/mentors/m1/new-password").json()
        assert check["canSend"] is False
        assert check["paragraphs"] == [
            f"{CBM} is a Google administrator account. Its password is changed in Google only."]
        r = c.post("/mentoradmin/api/mentors/m1/new-password").json()
    assert r["ok"] is False and r["passwordSet"] is False
    assert g.passwords == [] and sent.sent == []
    assert logged[0]["summary"] == (
        f"New temporary password not sent: {CBM} is a Google administrator account. "
        "Its password is changed in Google only.")
    assert logged[0]["outcome"] == "Failed"


def test_endpoint_is_behind_the_page_gate(monkeypatch):
    _endpoint(monkeypatch)
    outsider = dict(_USER, isAdmin=False, teams=["Mentor Team"])
    monkeypatch.setattr("mentoradmin.router.current_user", lambda request, key=None: outsider)
    with TestClient(_app(monkeypatch)) as c:
        assert c.post("/mentoradmin/api/mentors/m1/new-password").status_code == 403


# --- the page ----------------------------------------------------------------

def test_the_page_offers_the_action_in_other_actions_beside_save():
    app = (ROOT / "mentoradmin" / "frontend" / "app.js").read_text()
    assert 'CBMDropMenu.shell("Other Actions", "maOtherMenu"' in app
    assert 'CBMDropMenu.item(d, "Send a new temporary password"' in app
    assert "if (!tempPasswordEmail || !window.CBMDropMenu" in app      # off: left out
    assert "tempPasswordEmail = !!user.tempPasswordEmail;" in app
    # beside Save changes, after it, in the record page's toolbar
    assert 'if (bar && $("maOtherActions")) bar.appendChild($("maOtherActions"));' in app
    # the pop-up: Send new password, then Cancel rightmost (UI-18); never disabled
    block = app[app.index("function newPasswordPopup"):app.index("// Compact, read-only summary card")]
    assert 'send.textContent = "Send new password";' in block
    assert block.index("actions.appendChild(send);") < block.index("actions.appendChild(cancel);")
    assert ".disabled" not in block
    assert "confirm(" not in block and "alert(" not in block
    assert "tempPassword" not in block.replace("tempPasswordEmail", "")


# --- core/google_directory.py: the three Google calls ------------------------

_REAL_ASYNC_CLIENT = httpx.AsyncClient


def _gd(monkeypatch, handler):
    calls = []

    def recorder(request):
        calls.append(request)
        return handler(request)

    transport = httpx.MockTransport(recorder)
    monkeypatch.setattr("core.google_directory.httpx.AsyncClient",
                        lambda **kw: _REAL_ASYNC_CLIENT(transport=transport, **kw))
    d = GoogleDirectory({}, "admin@cbmentors.org")

    async def token(scopes=None):
        calls.append(("scopes", scopes))
        return "tok"

    monkeypatch.setattr(d, "_access_token", token)
    return d, calls


@pytest.mark.asyncio
async def test_get_user_reads_recovery_email_and_admin_flags(monkeypatch):
    d, calls = _gd(monkeypatch, lambda r: httpx.Response(
        200, json={"primaryEmail": CBM, "recoveryEmail": GOOGLE_RECOVERY, "isDelegatedAdmin": True}))
    u = await d.get_user(CBM)
    assert (u.found, u.recovery_email, u.is_admin) == (True, GOOGLE_RECOVERY, True)
    assert calls[0] == ("scopes", ["https://www.googleapis.com/auth/admin.directory.user"])
    assert "recoveryEmail" in calls[1].url.params["fields"]
    d, _ = _gd(monkeypatch, lambda r: httpx.Response(404))
    assert (await d.get_user(CBM)).found is False
    d, _ = _gd(monkeypatch, lambda r: httpx.Response(500, text="boom"))
    with pytest.raises(GoogleDirectoryError):
        await d.get_user(CBM)


@pytest.mark.asyncio
async def test_set_password_sends_change_at_next_login_and_never_echoes_it(monkeypatch):
    d, calls = _gd(monkeypatch, lambda r: httpx.Response(200, json={}))
    await d.set_password(CBM, PASSWORD)
    req = calls[1]
    assert req.method == "PUT" and req.url.path.endswith(f"/users/{CBM}")
    assert json.loads(req.content) == {"password": PASSWORD, "changePasswordAtNextLogin": True}
    d, _ = _gd(monkeypatch, lambda r: httpx.Response(400, text="weak"))
    with pytest.raises(GoogleDirectoryError) as err:
        await d.set_password(CBM, PASSWORD)
    assert PASSWORD not in str(err.value)


@pytest.mark.asyncio
async def test_set_recovery_email_and_its_sandbox_guard(monkeypatch):
    monkeypatch.setenv("SANDBOX_ADDRESS_DOMAIN", "bma.test")
    get_settings.cache_clear()
    d, calls = _gd(monkeypatch, lambda r: httpx.Response(200, json={}))
    await d.set_recovery_email(CBM, "jane@new.example.com")
    assert json.loads(calls[1].content) == {"recoveryEmail": "jane@new.example.com"}
    with pytest.raises(GoogleDirectoryError):
        await d.set_recovery_email(CBM, "jane@bma.test")
    assert len([c for c in calls if not isinstance(c, tuple)]) == 1
