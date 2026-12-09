"""The application's own set-password links (prds/crm-email-elimination-plan.md,
E1 = A; phase 0 findings § 5a)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from core.espo import EspoError
from forms import info_request
from passwords import mail, service
from passwords.store import RESET, REPLACED, USED, WELCOME, MemoryPasswordStore, hash_token


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def run(coro):
    return asyncio.run(coro)


class Admin:
    """The CRM as an administrator sees it: one account and the Settings."""

    def __init__(self, *, type_="regular", active=True, email="joe@example.org", crm=None,
                 refuse_update=False):
        self.user = {"id": "u1", "name": "Joe Mentor", "userName": "joe.mentor", "type": type_,
                     "isActive": active, "emailAddress": email}
        self.crm = crm or {}
        self.updates: list = []
        self.refuse_update = refuse_update

    async def get(self, entity, rid, select=None):
        assert entity == "User" and rid == "u1"
        return dict(self.user)

    async def action(self, method, path, payload=None):
        assert (method, path) == ("GET", "Settings")
        return dict(self.crm)

    async def update(self, entity, rid, payload):
        if self.refuse_update:
            raise EspoError("put User/u1 -> 500")
        self.updates.append((entity, rid, payload))
        return {"id": rid}


def Settings():
    from core.config import Settings as AppSettings

    return AppSettings(app_password_mail=True, app_base_url="https://apps.example.org/",
                       organization_name="Example Mentors")


def _sender(box):
    async def send(settings, to, subject, body):
        box.append((to, subject, body))
    return send


def _send(store, admin, box, purpose=RESET, now=None):
    return run(service.send_link(store=store, admin=admin, settings=Settings(), user_id="u1",
                                 purpose=purpose, created_by="admin.person",
                                 sender=_sender(box), now=now))


def _token_from(body: str) -> str:
    return body.split("/password/")[1].split('"')[0]


# --- the rules ----------------------------------------------------------------

def test_the_floor_applies_when_the_crm_has_no_rules():
    """Phase 0: the CRM accepted a one-letter password from an administrator."""
    assert service.problems("a", {}) == ["it needs at least 10 characters"]
    assert service.problems("abcdefghij", {}) == []
    assert service.rules_in_words({}) == ["at least 10 characters"]


def test_the_crm_rules_are_checked_and_a_longer_crm_length_wins():
    crm = {"passwordStrengthLength": 14, "passwordStrengthNumberCount": 2,
           "passwordStrengthSpecialCharacterCount": 1, "passwordStrengthBothCases": True}
    wrong = service.problems("abcdefghijkl", crm)
    assert "it needs at least 14 characters" in wrong
    assert "it needs at least 2 digits" in wrong
    assert "it needs at least 1 character that is not a letter or digit" in wrong
    assert "it needs both capital and small letters" in wrong
    assert service.problems("Abcdefghijk12!", crm) == []
    words = service.rules_in_words(crm)
    assert words[0] == "at least 14 characters" and len([w for w in words if "14" in w]) == 1


# --- making a link ------------------------------------------------------------

def test_a_link_is_emailed_and_only_its_hash_is_stored():
    store, box = MemoryPasswordStore(), []
    sent = _send(store, Admin(), box)
    (to, subject, body), = box
    assert to == ["joe@example.org"] and "joe.mentor" in body
    token = _token_from(body)
    assert "https://apps.example.org/password/" + token in body
    row, = store.rows
    assert row["token_hash"] == hash_token(token) and token not in str(row)
    assert sent.expires_at - row["created_at"] == timedelta(minutes=120)


def test_a_welcome_link_lasts_days_and_says_so():
    store, box = MemoryPasswordStore(), []
    _send(store, Admin(), box, purpose=WELCOME)
    (_, subject, body), = box
    assert "sign-in" in subject and "7 days" in body
    assert store.rows[0]["expires_at"] - store.rows[0]["created_at"] == timedelta(days=7)


def test_a_new_link_replaces_the_open_one():
    store, box = MemoryPasswordStore(), []
    _send(store, Admin(), box)
    _send(store, Admin(), box)
    assert [r["closed_reason"] for r in store.rows] == [REPLACED, None]
    first = _token_from(box[0][2])
    assert run(service.open_link(store, first)) is None


@pytest.mark.parametrize("admin, words", [
    (Admin(type_="api"), "API user"),
    (Admin(active=False), "inactive"),
    (Admin(email=""), "no email address"),
    (Admin(type_="admin", crm={"passwordRecoveryForAdminDisabled": True}), "administrator"),
])
def test_refusals_in_words_and_nothing_sent(admin, words):
    store, box = MemoryPasswordStore(), []
    with pytest.raises(service.Refused) as err:
        _send(store, admin, box)
    assert words in str(err.value) and box == [] and store.rows == []


def test_three_links_an_hour_at_most():
    store, box = MemoryPasswordStore(), []
    now = datetime.now(timezone.utc)
    for _ in range(3):
        _send(store, Admin(), box, now=now)
    with pytest.raises(service.Refused) as err:
        _send(store, Admin(), box, now=now)
    assert err.value.status == 429 and len(box) == 3


def test_no_database_no_link():
    with pytest.raises(service.Refused) as err:
        _send(None, Admin(), [])
    assert err.value.status == 503


# --- using a link -------------------------------------------------------------

def _made(admin=None):
    store, box = MemoryPasswordStore(), []
    _send(store, admin or Admin(), box)
    return store, _token_from(box[0][2])


def test_a_good_password_is_set_once():
    admin = Admin()
    store, token = _made(admin)
    out = run(service.set_password(store=store, admin=admin, token=token, password="abcdefghij"))
    assert out["userName"] == "joe.mentor"
    assert admin.updates == [("User", "u1", {"password": "abcdefghij",
                                             "passwordConfirm": "abcdefghij"})]
    assert store.rows[0]["closed_reason"] == USED
    with pytest.raises(service.Refused):
        run(service.set_password(store=store, admin=admin, token=token, password="abcdefghij"))
    assert len(admin.updates) == 1


def test_a_weak_password_leaves_the_link_open():
    admin = Admin()
    store, token = _made(admin)
    with pytest.raises(service.Refused) as err:
        run(service.set_password(store=store, admin=admin, token=token, password="short"))
    assert "10 characters" in str(err.value) and admin.updates == []
    assert run(service.open_link(store, token)) is not None


def test_a_crm_refusal_reopens_the_link():
    admin = Admin(refuse_update=True)
    store, token = _made(Admin())
    with pytest.raises(EspoError):
        run(service.set_password(store=store, admin=admin, token=token, password="abcdefghij"))
    assert run(service.open_link(store, token)) is not None


def test_an_expired_link_is_closed():
    store, token = _made()
    store.rows[0]["expires_at"] = datetime.now(timezone.utc) - timedelta(seconds=1)
    assert run(service.open_link(store, token)) is None


def test_an_account_made_inactive_since_cannot_use_its_link():
    store, token = _made()
    with pytest.raises(service.Refused) as err:
        run(service.set_password(store=store, admin=Admin(active=False), token=token,
                                 password="abcdefghij"))
    assert err.value.status == 409


def test_the_email_escapes_what_it_shows():
    subject, body = mail.compose(Settings(), purpose=RESET, user_name="<b>x</b>",
                                 first_name="<i>", url="https://a/password/t",
                                 lifetime=timedelta(minutes=120))
    assert "<b>x</b>" not in body and "&lt;b&gt;" in body and "2 hours" in body


# --- the public page ----------------------------------------------------------

def _app(monkeypatch, store, admin, **env):
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()

    async def factory():
        return admin

    monkeypatch.setattr("passwords.router.admin_client_factory", lambda s: factory)
    logged = []

    async def log_action(**kw):
        logged.append(kw)
        return True

    monkeypatch.setattr("passwords.router.action_log.log_action", log_action)
    app = create_app([info_request.SPEC])
    return app, logged


def test_every_address_answers_404_while_the_switch_is_off(monkeypatch):
    store, token = _made()
    app, _ = _app(monkeypatch, store, Admin())
    with TestClient(app) as c:
        c.app.state.password_store = store
        assert c.get(f"/password/{token}").status_code == 404
        assert c.get(f"/api/passwords/{token}").status_code == 404
        assert c.post(f"/api/passwords/{token}", json={}).status_code == 404


def test_the_page_and_a_set_with_the_switch_on(monkeypatch):
    admin = Admin()
    store, token = _made(admin)
    app, logged = _app(monkeypatch, store, admin, APP_PASSWORD_MAIL="true")
    with TestClient(app) as c:
        c.app.state.password_store = store
        page = c.get(f"/password/{token}")
        assert page.status_code == 200 and "Choose your password" in page.text
        assert page.headers["cache-control"] == "no-store"
        info = c.get(f"/api/passwords/{token}").json()
        assert info == {"userName": "joe.mentor", "purpose": RESET,
                        "rules": ["at least 10 characters"]}
        r = c.post(f"/api/passwords/{token}", json={"password": "abcdefghij", "confirm": "x"})
        assert r.status_code == 400 and admin.updates == []
        r = c.post(f"/api/passwords/{token}", json={"password": "short", "confirm": "short"})
        assert r.status_code == 400 and "short" not in r.text
        r = c.post(f"/api/passwords/{token}",
                   json={"password": "abcdefghij", "confirm": "abcdefghij"})
        assert r.status_code == 200 and "abcdefghij" not in r.text
        assert c.get(f"/password/{token}").status_code == 404
    row, = logged
    assert row["parent_type"] == "" and row["details"]["userId"] == "u1"
    assert "abcdefghij" not in str(row)


def test_unknown_and_malformed_tokens_get_one_answer(monkeypatch):
    store, _ = _made()
    app, _ = _app(monkeypatch, store, Admin(), APP_PASSWORD_MAIL="true")
    with TestClient(app) as c:
        c.app.state.password_store = store
        for bad in ("x" * 43, "short", "a" * 43 + "%2F"):
            r = c.get(f"/api/passwords/{bad}")
            assert r.status_code == 404 and r.json()["detail"] == "This link is no longer valid."


def test_the_honeypot_sets_nothing(monkeypatch):
    admin = Admin()
    store, token = _made(admin)
    app, _ = _app(monkeypatch, store, admin, APP_PASSWORD_MAIL="true")
    with TestClient(app) as c:
        c.app.state.password_store = store
        r = c.post(f"/api/passwords/{token}", json={"password": "abcdefghij",
                                                    "confirm": "abcdefghij", "company_url": "x"})
    assert r.status_code == 404 and admin.updates == []


# --- User Administration's Send password link (place 3) -----------------------

def test_user_administration_sends_the_application_link_when_on(monkeypatch):
    from tests.test_users import _ADMIN

    admin, box, store = Admin(), [], MemoryPasswordStore()
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("USER_ADMIN", "true")
    monkeypatch.setenv("APP_PASSWORD_MAIL", "true")
    get_settings.cache_clear()
    monkeypatch.setattr("users.router.current_user", lambda request, key=None: _ADMIN)
    monkeypatch.setattr("users.router.client_for", lambda settings, u: admin)
    monkeypatch.setattr("passwords.mail.send_shared", _sender(box))
    logged = []

    async def log_action(**kw):
        logged.append(kw)
        return True

    monkeypatch.setattr("core.action_log.log_action", log_action)
    with TestClient(create_app([info_request.SPEC])) as c:
        c.app.state.password_store = store
        r = c.post("/users/api/users/u1/password/link")
    assert r.status_code == 200 and "joe@example.org" in r.json()["message"]
    assert len(box) == 1 and store.rows[0]["created_by"] == _ADMIN["userName"]
    assert logged[0]["action"] == "Send password link" and "CRM" not in logged[0]["summary"]


# --- phase 2: the minimum, Generate password, Forgot your password, My settings --

def test_the_minimum_is_a_setting_never_below_six():
    from core.config import Settings as AppSettings

    assert service.min_length(AppSettings()) == 10
    assert service.min_length(AppSettings(password_min_length=14)) == 14
    assert service.min_length(AppSettings(password_min_length=4)) == 6
    assert service.problems("abcdefghijkl", {}, 14) == ["it needs at least 14 characters"]
    assert service.rules_in_words({}, 14) == ["at least 14 characters"]


def test_system_settings_refuses_a_minimum_below_six():
    from setup import verify

    assert run(verify.probe("password_min_length", "5")).blocks_save
    assert not run(verify.probe("password_min_length", "6")).blocks_save
    assert run(verify.probe("password_min_length", "ten")).blocks_save
    assert not run(verify.probe("password_min_length", "12")).blocks_save


class FindAdmin(Admin):
    async def find_one(self, entity, attribute, value, select="id"):
        assert (entity, attribute) == ("User", "userName")
        return dict(self.user) if value == self.user["userName"] else None


def test_generate_stops_the_old_password_then_emails_a_link():
    admin, box, store = Admin(), [], MemoryPasswordStore()
    sent = run(service.generate_and_send(store=store, admin=admin, settings=Settings(),
                                         user_id="u1", created_by="admin.person",
                                         sender=_sender(box)))
    (entity, rid, payload), = admin.updates
    assert payload["password"] == payload["passwordConfirm"] and len(payload["password"]) > 40
    assert sent.email == "joe@example.org" and len(box) == 1
    assert payload["password"] not in box[0][2]


def test_generate_refuses_before_touching_the_password():
    admin = Admin(email="")
    with pytest.raises(service.Refused):
        run(service.generate_and_send(store=MemoryPasswordStore(), admin=admin,
                                      settings=Settings(), user_id="u1", created_by="a"))
    assert admin.updates == []


@pytest.mark.parametrize("name, email, crm, outcome", [
    ("joe.mentor", "JOE@example.org ", {}, "sent"),
    ("joe.mentor", "other@example.org", {}, "nomatch"),
    ("nobody", "joe@example.org", {}, "nomatch"),
    ("joe.mentor", "joe@example.org", {"passwordRecoveryEnabled": False}, "disabled"),
    ("joe.mentor", "joe@example.org", {"passwordRecoveryForInternalUsersDisabled": True}, "disabled"),
])
def test_forgot_sends_only_on_a_match(name, email, crm, outcome):
    admin, box, store = FindAdmin(crm=crm), [], MemoryPasswordStore()
    got = run(service.forgot(store=store, admin=admin, settings=Settings(), user_name=name,
                             email=email, sender=_sender(box)))
    assert got == outcome and len(box) == (1 if outcome == "sent" else 0)


def test_forgot_never_raises():
    class Broken(FindAdmin):
        async def find_one(self, *a, **k):
            raise EspoError("get User -> 500")

    assert run(service.forgot(store=MemoryPasswordStore(), admin=Broken(), settings=Settings(),
                              user_name="joe.mentor", email="joe@example.org")) == "failed"


def test_the_portal_answers_alike_and_works_after_the_answer(monkeypatch):
    calls = []

    async def fake(store, settings, user_name, email):
        calls.append((user_name, email))

    monkeypatch.setattr("passwords.service.forgot_in_background", fake)
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("APP_PASSWORD_MAIL", "true")
    get_settings.cache_clear()
    with TestClient(create_app([info_request.SPEC])) as c:
        a = c.post("/api/portal/forgot-password", json={"username": "nobody", "emailAddress": "x@y.org"})
        b = c.post("/api/portal/forgot-password", json={"username": "joe.mentor", "emailAddress": "joe@example.org"})
    assert a.status_code == b.status_code == 200 and a.json() == b.json()
    assert a.json()["message"] == service.FORGOT_SENT
    assert calls == [("nobody", "x@y.org"), ("joe.mentor", "joe@example.org")]


def test_my_settings_reset_link_is_the_application_link(monkeypatch):
    from tests.test_mysettings import JOE, _app as ms_app

    admin, box, store = Admin(), [], MemoryPasswordStore()
    admin.user["id"] = JOE["userId"]

    async def get(entity, rid, select=None):
        return dict(admin.user)

    admin.get = get

    async def factory():
        return admin

    monkeypatch.setattr("core.admin_client.admin_client_factory", lambda s: factory)
    monkeypatch.setattr("passwords.mail.send_shared", _sender(box))
    app = ms_app(monkeypatch, JOE, MEMBER_SETTINGS="true", APP_PASSWORD_MAIL="true")
    with TestClient(app) as c:
        c.app.state.password_store = store
        r = c.post("/mysettings/api/password/reset-link")
    assert r.status_code == 200 and "joe@example.org" in r.json()["message"]
    assert len(box) == 1 and store.rows[0]["user_id"] == JOE["userId"]


def test_user_administration_generate_with_the_switch_on(monkeypatch):
    from tests.test_users import _ADMIN

    admin, box, store = Admin(), [], MemoryPasswordStore()
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("USER_ADMIN", "true")
    monkeypatch.setenv("APP_PASSWORD_MAIL", "true")
    get_settings.cache_clear()
    monkeypatch.setattr("users.router.current_user", lambda request, key=None: _ADMIN)
    monkeypatch.setattr("users.router.client_for", lambda settings, u: admin)
    monkeypatch.setattr("passwords.mail.send_shared", _sender(box))

    async def log_action(**kw):
        return True

    monkeypatch.setattr("core.action_log.log_action", log_action)
    with TestClient(create_app([info_request.SPEC])) as c:
        c.app.state.password_store = store
        r = c.post("/users/api/users/u1/password/generate")
        own = c.post(f"/users/api/users/{_ADMIN['userId']}/password/generate")
    assert r.status_code == 200 and "no longer works" in r.json()["message"]
    assert len(admin.updates) == 1 and len(box) == 1
    assert own.status_code == 400 and "My settings" in own.json()["detail"]
