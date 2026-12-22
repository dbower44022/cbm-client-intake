"""The test member's scripts (#144, task 3 "mailbox"; ``prds/144-tester-role-plan.md``).

``scripts/tester/set_member_password.py`` and ``scripts/tester/read_mailbox.py``.
Every test uses fakes: a fake credential file in a temporary folder
(``CBM_TESTER_CREDENTIALS``), a fake CRM client, fake Google clients and a
fake key. Nothing reaches a CRM or Google.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pytest

from core.gcalendar import KIND_AUTH, CalendarError
from core.gmail import GmailError
from scripts.tester import credentials as creds
from scripts.tester import read_mailbox as rm
from scripts.tester import set_member_password as smp

MEMBER = "tess.tester@mentorsassociation.org"
ASSOCIATION_CRM = "https://crm.businessmentorsassociation.org"
ADMIN_PW = "Fake-Admin-pw-3k!"


@pytest.fixture
def cred_file(tmp_path, monkeypatch) -> Path:
    path = tmp_path / "tester-credentials.json"
    path.write_text(json.dumps({"joe.mentor@bma.test": "Fake-Joe-pw-7Q!x"}))
    os.chmod(path, 0o600)
    monkeypatch.setenv(creds.ENV_PATH, str(path))
    return path


# --- set_member_password: a fake CRM --------------------------------------------

class FakeCrm:
    def __init__(self, user: dict | None = None, refuse_update: bool = False):
        self.user = user if user is not None else {
            "id": "u1", "userName": MEMBER, "type": "regular", "isActive": True,
            "name": "Tess Tester"}
        self.updates: list[tuple[str, str, dict]] = []
        self.finds: list[tuple] = []
        self.refuse_update = refuse_update

    async def find_one(self, entity, attribute, value, select="id"):
        self.finds.append((entity, attribute, value))
        if entity == "User" and attribute == "userName" and self.user \
                and value == self.user.get("userName"):
            return dict(self.user)
        return None

    async def update(self, entity, record_id, payload):
        from core.espo import EspoError

        if self.refuse_update:
            raise EspoError("update User/u1 failed: HTTP 400 password too weak")
        self.updates.append((entity, record_id, dict(payload)))
        return {"id": record_id}


def _env(base: str = ASSOCIATION_CRM) -> dict[str, str]:
    return {"ESPO_ADMIN_BASE": base, "ESPO_ADMIN_USER": "crm.config", "ESPO_ADMIN_PASS": ADMIN_PW}


async def _set(argv, *, crm=None, env=None, me_type="admin", signin_result="accepted"):
    crm = crm or FakeCrm()
    connected: list = []
    tried: list = []

    async def connect(e):
        connected.append(e)
        return crm, {"type": me_type}

    async def try_signin(base, name, password):
        tried.append((base, name, password.reveal()))
        return signin_result

    out = io.StringIO()
    # The shared credential loading refuses an unsafe address itself, on
    # standard error and with the same exit code (#159).
    with contextlib.redirect_stderr(out):
        try:
            code = await smp.run(argv, connect=connect, try_signin=try_signin,
                                 load_env=lambda _p: env or _env(), out=out)
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), crm, connected, tried


def _assert_hidden(text: str, *secrets: str) -> None:
    for value in secrets:
        assert value not in text
        assert json.dumps(value)[1:-1] not in text


async def test_dry_run_reads_and_writes_nothing(cred_file):
    before = cred_file.read_bytes()
    code, out, crm, connected, tried = await _set([])
    assert code == 0
    assert "Dry run" in out and MEMBER in out
    assert crm.updates == [] and tried == []
    assert crm.finds == [("User", "userName", MEMBER)]
    assert cred_file.read_bytes() == before
    _assert_hidden(out, ADMIN_PW)


async def test_apply_sets_stores_and_never_prints_the_password(cred_file):
    code, out, crm, _c, tried = await _set(["--apply"])
    assert code == 0, out
    assert len(crm.updates) == 1
    entity, rid, payload = crm.updates[0]
    assert (entity, rid) == ("User", "u1")
    assert set(payload) == {"password", "passwordConfirm"}
    new = payload["password"]
    assert payload["passwordConfirm"] == new and len(new) >= 20
    stored = json.loads(cred_file.read_text())
    assert stored[MEMBER] == new
    assert stored["joe.mentor@bma.test"] == "Fake-Joe-pw-7Q!x"  # the training sign-ins kept
    assert oct(cred_file.stat().st_mode & 0o777) == "0o600"
    assert tried == [(ASSOCIATION_CRM, MEMBER, new)]
    assert "accepted" in out
    _assert_hidden(out, new, ADMIN_PW, "Fake-Joe-pw-7Q!x")


async def test_a_second_apply_sets_a_different_password(cred_file):
    await _set(["--apply"])
    first = json.loads(cred_file.read_text())[MEMBER]
    await _set(["--apply"])
    assert json.loads(cred_file.read_text())[MEMBER] != first


@pytest.mark.parametrize("signin", [
    "joe.mentor@bma.test", "mentor.admin@bma.test", "tester.admin@bma.test",
    "crm.config", "tess.tester@bma.test", "admin", "",
])
async def test_every_other_signin_is_refused(cred_file, signin):
    code, out, crm, connected, _t = await _set(["--apply", "--signin", signin])
    assert code == 2
    assert "Refused" in out
    assert connected == [] and crm.updates == []
    assert MEMBER not in json.loads(cred_file.read_text())


@pytest.mark.parametrize("base", [
    "https://crm.clevelandbusinessmentors.org",
    "https://crm-test.clevelandbusinessmentors.org",
    "https://crm.bbmentors.org",
    "http://crm.businessmentorsassociation.org",
    "https://crm.businessmentorsassociation.org.evil.example",
    "https://crm.businessmentorsassociation.org:8443",
    "https://user:pw@crm.businessmentorsassociation.org",
    "",
])
async def test_every_other_crm_is_refused(cred_file, base):
    code, out, crm, connected, _t = await _set(["--apply"], env=_env(base))
    assert code == 2
    assert "refus" in out.lower()
    assert connected == [] and crm.updates == []
    _assert_hidden(out, ADMIN_PW, "pw@")


@pytest.mark.parametrize("user, words", [
    ({}, "No CRM sign-in"),
    ({"id": "u1", "userName": MEMBER, "type": "admin", "isActive": True}, "admin-type"),
    ({"id": "u1", "userName": MEMBER, "type": "api", "isActive": True}, "api-type"),
    ({"id": "u1", "userName": MEMBER, "type": "regular", "isActive": False}, "inactive"),
])
async def test_the_user_found_must_be_her_active_regular_signin(cred_file, user, words):
    code, out, crm, _c, _t = await _set(["--apply"], crm=FakeCrm(user=user))
    assert code == 2 and words in out
    assert crm.updates == []


async def test_a_non_administrator_credential_changes_nothing(cred_file):
    code, out, crm, _c, _t = await _set(["--apply"], me_type="regular")
    assert code == 2 and "not an administrator" in out
    assert crm.updates == []


async def test_a_refused_update_stores_nothing(cred_file):
    code, out, crm, _c, tried = await _set(["--apply"], crm=FakeCrm(refuse_update=True))
    assert code == 1 and "unchanged" in out
    assert MEMBER not in json.loads(cred_file.read_text())
    assert tried == []


async def test_a_refused_signin_afterwards_is_reported(cred_file):
    code, out, *_ = await _set(["--apply"], signin_result="refused")
    assert code == 1 and "refused" in out


def test_new_password_meets_every_class():
    for _ in range(50):
        pw = smp.new_password().reveal()
        assert any(c.islower() for c in pw) and any(c.isupper() for c in pw)
        assert any(c.isdigit() for c in pw) and any(c in smp._MARKS for c in pw)
    assert str(smp.new_password()) == creds.Secret.PLACEHOLDER


# --- read_mailbox: fake Google clients -------------------------------------------

FAKE_KEY = {"type": "service_account", "client_email": "sa@example.iam.gserviceaccount.com",
            "client_id": "1234567890", "private_key": "-----FAKE KEY-----"}

NOW = datetime(2026, 12, 17, 16, 0, tzinfo=timezone.utc)


def _message(mid, subject, snippet, frm="Mentor Admin <mentor.admin@bma.test>"):
    return {"id": mid, "snippet": snippet, "labelIds": ["INBOX", "UNREAD"],
            "internalDate": str(int(NOW.timestamp() * 1000) - 60_000),
            "payload": {"headers": [{"name": "Subject", "value": subject},
                                    {"name": "From", "value": frm},
                                    {"name": "To", "value": MEMBER}]}}


class FakeGmail:
    made: list = []

    def __init__(self, info, mailbox, *, refuse=None, messages=None):
        self.info, self.mailbox = info, mailbox
        self.refuse = refuse
        self.scopes: list[str] = []
        self.queries: list[str] = []
        self.messages = messages if messages is not None else [
            _message("m1", "Welcome to the chapter", "Hello Tess, your mentor administrator wrote"),
            _message("m2", "Your new password", "Your temporary password is Xy7-secret"),
        ]
        FakeGmail.made.append(self)

    async def _token(self, scope):
        self.scopes.append(scope)
        if self.refuse:
            raise GmailError(f"Gmail auth failed for {self.mailbox}: {self.refuse}")
        return "tok"

    async def list_messages(self, query, page_token=None, max_results=100):
        self.queries.append(query)
        return {"messages": [{"id": m["id"]} for m in self.messages]}

    async def get_message_headers(self, mid):
        return next(m for m in self.messages if m["id"] == mid)

    async def send(self, *a, **k):  # pragma: no cover - must never be called
        raise AssertionError("read_mailbox sent mail")

    async def aclose(self):
        pass


class FakeCalendar(rm.ReadOnlyCalendar):
    """The real read-only calendar class, with Google replaced at its two edges."""

    made: list = []
    refuse: str | None = None

    def __init__(self, info, mailbox):
        super().__init__(info, mailbox)
        self.requests: list = []
        self.minted: list[str] = []
        FakeCalendar.made.append(self)

    async def _token(self, scope: str = rm.CALENDAR_SCOPE) -> str:  # replaces the mint only
        self.minted.append(scope)
        if FakeCalendar.refuse:
            raise CalendarError(f"Calendar auth failed: {FakeCalendar.refuse}", kind=KIND_AUTH)
        return "tok"

    async def _request(self, method, path, **kw):
        await self._token()
        self.requests.append((method, path, kw.get("params")))
        return {"items": [{
            "id": "e1", "status": "confirmed", "summary": "Mentoring session",
            "start": {"dateTime": "2026-12-18T15:00:00Z"}, "updated": "2026-12-17T15:55:00Z",
            "organizer": {"email": "joe.mentor@mentorsassociation.org", "displayName": "Joe"},
            "attendees": [{"email": MEMBER, "self": True, "responseStatus": "needsAction"}]}]}


@pytest.fixture(autouse=True)
def _reset_fakes():
    FakeGmail.made = []
    FakeCalendar.made = []
    FakeCalendar.refuse = None
    yield


async def _read(argv, *, gmail_refuse=None, cal_refuse=None, messages=None):
    FakeCalendar.refuse = cal_refuse
    out = io.StringIO()
    code = await rm.run(
        argv, key_loader=lambda _p: dict(FAKE_KEY),
        mail_factory=lambda info, mb: FakeGmail(info, mb, refuse=gmail_refuse, messages=messages),
        calendar_factory=FakeCalendar, now=NOW, out=out)
    return code, out.getvalue()


@pytest.mark.parametrize("mailbox", [
    "joe.mentor@mentorsassociation.org", "doug@mentorsassociation.org",
    "tess.tester@clevelandbusinessmentors.org", "tess.tester@bma.test",
    "TESS.TESTER@mentorsassociation.org.evil", "", "mentor.admin@bma.test",
])
async def test_every_other_mailbox_is_refused(mailbox):
    code, out = await _read(["--mailbox", mailbox])
    assert code == 2 and "Refused" in out
    assert FakeGmail.made == [] and FakeCalendar.made == []


async def test_scopes_are_reported_and_only_read_only_ones_asked_for():
    code, out = await _read(["--check"])
    assert code == 0
    assert "mail, read-only (https://www.googleapis.com/auth/gmail.readonly): granted" in out
    assert "calendar, read-only (https://www.googleapis.com/auth/calendar.events.readonly): granted" in out
    asked = [s for g in FakeGmail.made for s in g.scopes] + [s for c in FakeCalendar.made for s in c.minted]
    assert asked and all(s.endswith(".readonly") for s in asked)
    assert all(g.mailbox == MEMBER for g in FakeGmail.made)
    assert all(c.mailbox == MEMBER for c in FakeCalendar.made)
    assert all(g.queries == [] for g in FakeGmail.made)  # --check reads nothing


async def test_a_missing_scope_stops_and_names_it():
    code, out = await _read(["--since", "15m"],
                            cal_refuse="('unauthorized_client: Client is unauthorized', {})")
    assert code == 3
    assert "NOT granted" in out
    assert "add https://www.googleapis.com/auth/calendar.events.readonly" in out
    assert "1234567890" in out
    assert all(g.queries == [] for g in FakeGmail.made)
    assert all(c.requests == [] for c in FakeCalendar.made)
    _assert_hidden(out, FAKE_KEY["private_key"])


async def test_an_unreachable_google_stops_without_reading():
    code, out = await _read([], gmail_refuse="TransportError")
    assert code == 3 and "not checked" in out
    assert all(g.queries == [] for g in FakeGmail.made)


async def test_mail_and_calendar_since_15_minutes():
    code, out = await _read(["--since", "15m"])
    assert code == 0, out
    reader = FakeGmail.made[-1]
    after = int(NOW.timestamp()) - 15 * 60
    assert reader.queries == [f"in:anywhere after:{after}"]
    assert "Welcome to the chapter" in out and "Hello Tess" in out
    assert "From: Mentor Admin <mentor.admin@bma.test>" in out
    # A message that mentions a password keeps its subject and loses its first lines.
    assert "Your new password" in out and "Xy7-secret" not in out
    assert "first lines withheld" in out
    cal = FakeCalendar.made[-1]
    method, path, params = cal.requests[-1]
    assert (method, path) == ("GET", "/calendars/primary/events")
    assert params["updatedMin"] == "2026-12-17T15:45:00Z"
    assert "Mentoring session" in out and "Her answer: needsAction" in out
    _assert_hidden(out, FAKE_KEY["private_key"])


async def test_read_only_calendar_asks_only_the_read_only_scope():
    cal = rm.ReadOnlyCalendar(FAKE_KEY, MEMBER)
    minted = []

    async def parent_token(self, scope="https://www.googleapis.com/auth/calendar.events"):
        minted.append(scope)
        return "tok"

    import core.gcalendar as gc
    orig = gc.CalendarClient._token
    gc.CalendarClient._token = parent_token
    try:
        await cal._token()
    finally:
        gc.CalendarClient._token = orig
    assert minted == [rm.CALENDAR_SCOPE]


@pytest.mark.parametrize("since", ["15", "15s", "-5m", "0m", "31d", "abc", ""])
async def test_since_must_be_a_period_within_30_days(since):
    code, out = await _read([f"--since={since}"])
    assert code == 2
    assert FakeGmail.made == []


def test_the_key_file_is_checked_and_never_quoted(tmp_path):
    key = tmp_path / "google-key.json"
    key.write_text(json.dumps(FAKE_KEY))
    os.chmod(key, 0o644)
    with pytest.raises(rm.Refused) as exc:
        rm.load_key(str(key))
    assert "chmod 600" in str(exc.value)
    os.chmod(key, 0o600)
    assert rm.load_key(str(key))["client_email"] == FAKE_KEY["client_email"]
    key.write_text("{not json " + FAKE_KEY["private_key"])
    with pytest.raises(rm.Refused) as exc:
        rm.load_key(str(key))
    assert FAKE_KEY["private_key"] not in str(exc.value)
    with pytest.raises(rm.Refused):
        rm.load_key(str(tmp_path / "absent.json"))


def test_the_two_scripts_share_one_test_member():
    assert rm.TEST_MAILBOX == smp.TEST_MEMBER == MEMBER
