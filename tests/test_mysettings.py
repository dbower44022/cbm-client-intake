"""My settings, phase 1 (prds/member-settings-plan.md)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from assignments.auth import AuthError
from core.app import create_app
from core.config import Settings, get_settings
from core.settings_registry import SETTINGS
from forms import info_request

ROOT = Path(__file__).resolve().parent.parent

JOE = {"userId": "u-joe", "userName": "joe", "name": "Joe Mentor", "isAdmin": False,
       "teams": ["Mentor Team", "Analytics Admin Team"], "token": "t"}


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _app(monkeypatch, user, refresh=None, **env):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    monkeypatch.setattr("mysettings.router.current_user", lambda request, key=None: user)

    async def _refresh(settings, u):
        if refresh is not None:
            return refresh(u)
        return u

    monkeypatch.setattr("mysettings.router.refresh_membership", _refresh)
    return create_app([info_request.SPEC])


def test_off_until_the_switch(monkeypatch):
    with TestClient(_app(monkeypatch, JOE)) as c:
        assert c.get("/mysettings/api/me").status_code == 404
        assert c.get("/mysettings/").status_code == 404


def test_every_signed_in_member_may_open_it(monkeypatch):
    with TestClient(_app(monkeypatch, None, MEMBER_SETTINGS="true")) as c:
        assert c.get("/mysettings/api/me").status_code == 401
    get_settings.cache_clear()
    with TestClient(_app(monkeypatch, {**JOE, "teams": []}, MEMBER_SETTINGS="true")) as c:
        r = c.get("/mysettings/api/me")
        assert r.status_code == 200
        assert r.json()["access"]["teams"] == []
        page = c.get("/mysettings/")
        assert page.status_code == 200 and "My settings" in page.text
        assert "{{org}}" not in page.text


def test_the_read_carries_the_sections_and_my_access(monkeypatch):
    env = dict(MEMBER_SETTINGS="true", HOME_V2="true", CHAPTER_NEWS="true", NEWS_DIGEST="true",
               TRAINING_COURSES="true", ESPO_DRY_RUN="false",
               ESPO_BASE_URL="https://crm.example.org/", ESPO_API_KEY="k")
    with TestClient(_app(monkeypatch, JOE, **env)) as c:
        body = c.get("/mysettings/api/me").json()
    assert body["user"] == {"id": "u-joe", "name": "Joe Mentor", "userName": "joe", "isAdmin": False}
    # Teams sorted as a reader would, whatever order the CRM gave them in.
    assert body["access"]["teams"] == ["Analytics Admin Team", "Mentor Team"]
    titles = [a["title"] for a in body["access"]["apps"]]
    assert "Client Management" in titles and "My Mentor Profile" in titles
    assert "Mentor Administration" not in titles
    assert body["sections"]["homePage"] is True
    assert body["sections"]["newsDigest"] is True
    assert body["sections"]["trainingReminders"] is True
    assert body["crmPreferencesUrl"] == "https://crm.example.org/#Preferences/edit/u-joe"


def test_the_sections_follow_their_switches(monkeypatch):
    with TestClient(_app(monkeypatch, JOE, MEMBER_SETTINGS="true", CHAPTER_NEWS="true")) as c:
        body = c.get("/mysettings/api/me").json()
    # The digest needs both switches; a dry run has no CRM to link to.
    assert body["sections"] == {"preferencesSaved": False, "homePage": False,
                                "newsDigest": False, "trainingReminders": False}
    assert body["crmPreferencesUrl"] == ""


def test_my_access_reads_the_membership_fresh(monkeypatch):
    fresh = lambda u: {**u, "teams": ["Mentor Administration Team"]}  # noqa: E731
    with TestClient(_app(monkeypatch, JOE, refresh=fresh, MEMBER_SETTINGS="true")) as c:
        body = c.get("/mysettings/api/me").json()
    assert body["access"]["teams"] == ["Mentor Administration Team"]
    assert "Mentor Administration" in [a["title"] for a in body["access"]["apps"]]


def test_a_failed_refresh_falls_back_and_a_dead_sign_in_is_401(monkeypatch):
    def broken(u):
        raise RuntimeError("CRM down")

    with TestClient(_app(monkeypatch, JOE, refresh=broken, MEMBER_SETTINGS="true")) as c:
        assert c.get("/mysettings/api/me").json()["access"]["teams"] == [
            "Analytics Admin Team", "Mentor Team"]
    get_settings.cache_clear()

    def dead(u):
        raise AuthError("Your session has expired.")

    with TestClient(_app(monkeypatch, JOE, refresh=dead, MEMBER_SETTINGS="true")) as c:
        assert c.get("/mysettings/api/me").status_code == 401


def test_the_home_page_offers_the_link_only_while_on(monkeypatch):
    from portal import router as portal_router

    monkeypatch.setattr(portal_router, "_home_payload_v1", lambda *a, **k: {})
    for on in (False, True):
        monkeypatch.setenv("HOME_V2", "true")
        monkeypatch.setenv("MEMBER_SETTINGS", "true" if on else "false")
        get_settings.cache_clear()
        payload = portal_router._home_payload(JOE, None, get_settings())
        assert payload["home"]["memberSettings"] is on
    js = (ROOT / "portal/frontend/home.js").read_text()
    assert 'data.home.memberSettings' in js and '"/mysettings/"' in js
    # Text size leaves the menu while My settings is on (Doug, 12-03-26).
    assert "(data.home && data.home.memberSettings) ? null : textSizeControl()" in js


def test_the_setting_is_on_the_setup_page_and_off_by_default():
    assert Settings().member_settings is False
    assert "member_settings" in {getattr(x, "key", None) for x in SETTINGS}


def test_the_page_follows_the_conventions():
    html = (ROOT / "mysettings" / "frontend" / "index.html").read_text()
    scripts = [line.strip() for line in html.splitlines() if "<script src=" in line]
    assert scripts[:2] == ['<script src="/shared/busy.js"></script>',
                           '<script src="/shared/textsize.js"></script>']
    assert '<meta name="cbm-org" content="{{org}}" />' in html
    js = (ROOT / "mysettings" / "frontend" / "app.js").read_text()
    # Never disables a button; every save goes to the endpoint that owns it.
    assert ".disabled" not in js and "disabled =" not in js
    for owner in ("CBMTextSize.set", "news.digest", "home.sections", "/remind"):
        assert owner in js, owner


# --- phase 2: the password (MS5) ---------------------------------------------------

from core.espo import EspoError  # noqa: E402


class PwFake:
    """The CRM's answers to the member's own calls, as EspoCRM 9.3.10 gives
    them: refusals in X-Status-Reason, which ``http_error_detail`` keeps."""

    def __init__(self, refuse: str = "", status: int = 403, email: str = "joe@bma.test",
                 user_read: bool = True):
        self.refuse, self.status, self.email, self.user_read = refuse, status, email, user_read
        self.calls = []

    async def action(self, method, path, payload=None):
        self.calls.append((method, path, payload))
        if path == "Settings":
            return {"passwordStrengthLength": 8, "passwordStrengthNumberCount": 1,
                    "passwordStrengthBothCases": True, "passwordStrengthLetterCount": None}
        if path == "App/user":
            return {"user": {"emailAddress": self.email}}
        if self.refuse:
            raise EspoError(f"put {path} failed: HTTP {self.status} [{self.refuse}]")
        return True

    async def get(self, entity, rid, select=None):
        if not self.user_read:
            raise EspoError(f"get {entity}/{rid} failed: HTTP 403")
        return {"id": rid, "emailAddress": self.email}


def _pw_app(monkeypatch, fake, **env):
    logged, resets = [], []
    monkeypatch.setattr("mysettings.router.client_for", lambda settings, u: fake)

    async def _log(**kw):
        logged.append(kw)
        return True

    async def _reset(settings, username, email):
        resets.append((username, email))

    monkeypatch.setattr("mysettings.router.action_log.log_action", _log)
    monkeypatch.setattr("mysettings.router.request_password_reset", _reset)
    app = _app(monkeypatch, JOE, MEMBER_SETTINGS="true", **env)
    return app, logged, resets


def test_the_rules_are_said_in_words(monkeypatch):
    app, _, _ = _pw_app(monkeypatch, PwFake())
    with TestClient(app) as c:
        body = c.get("/mysettings/api/password/rules").json()
    assert body == {"known": True, "rules": ["at least 8 characters", "at least 1 digit",
                                              "both capital and small letters"]}


def test_a_change_goes_to_the_crm_as_the_member_and_is_logged_without_the_password(monkeypatch):
    fake = PwFake()
    app, logged, _ = _pw_app(monkeypatch, fake)
    with TestClient(app) as c:
        r = c.put("/mysettings/api/password", json={"currentPassword": "Old-pass1", "newPassword": "New-pass2"})
    assert r.status_code == 200 and r.json()["changed"] is True
    assert ("PUT", "UserSecurity/password", {"password": "New-pass2", "currentPassword": "Old-pass1"}) in fake.calls
    assert len(logged) == 1 and logged[0]["action"] == "Own password changed"
    assert "Old-pass1" not in repr(logged) and "New-pass2" not in repr(logged)


@pytest.mark.parametrize("reason, words", [
    ("Wrong password.", "Your current password is not right"),
    ("Password is weak.", "does not meet the CRM's rules: at least 8 characters; at least 1 digit"),
    ("Password exceeds max length.", "too long"),
    ("Authentication method is not `Espo`.", "managed outside the CRM"),
])
def test_each_refusal_is_said_in_words_and_never_logged_as_a_change(monkeypatch, reason, words):
    app, logged, _ = _pw_app(monkeypatch, PwFake(refuse=reason))
    with TestClient(app) as c:
        r = c.put("/mysettings/api/password", json={"currentPassword": "a1", "newPassword": "b2"})
    assert r.status_code == 400 and words in r.json()["detail"]
    assert "Nothing was changed" in r.json()["detail"]
    assert logged == []


def test_an_expired_sign_in_is_401_and_a_crm_fault_502(monkeypatch):
    app, _, _ = _pw_app(monkeypatch, PwFake(refuse="Unauthorized", status=401))
    with TestClient(app) as c:
        assert c.put("/mysettings/api/password",
                     json={"currentPassword": "a", "newPassword": "b"}).status_code == 401
    get_settings.cache_clear()
    app, _, _ = _pw_app(monkeypatch, PwFake(refuse="Internal", status=500))
    with TestClient(app) as c:
        r = c.put("/mysettings/api/password", json={"currentPassword": "a", "newPassword": "b"})
    assert r.status_code == 502 and "Nothing was changed" in r.json()["detail"]


def test_empty_same_or_long_passwords_are_refused_before_the_crm_and_never_echoed(monkeypatch):
    fake = PwFake()
    app, _, _ = _pw_app(monkeypatch, fake)
    with TestClient(app) as c:
        for body in ({"currentPassword": "", "newPassword": "x"},
                     {"currentPassword": "x", "newPassword": ""},
                     {"currentPassword": "same1", "newPassword": "same1"},
                     {"currentPassword": "x", "newPassword": "Q" * 300}):
            r = c.put("/mysettings/api/password", json=body)
            assert r.status_code == 400, body
            assert "same1" not in r.text and "QQQQ" not in r.text
    assert not [x for x in fake.calls if x[1] == "UserSecurity/password"]


def test_the_password_endpoints_are_off_with_the_switch(monkeypatch):
    monkeypatch.setattr("mysettings.router.client_for", lambda settings, u: PwFake())
    with TestClient(_app(monkeypatch, JOE)) as c:
        assert c.get("/mysettings/api/password/rules").status_code == 404
        assert c.put("/mysettings/api/password",
                     json={"currentPassword": "a", "newPassword": "b"}).status_code == 404
        assert c.post("/mysettings/api/password/reset-link").status_code == 404


def test_the_reset_link_goes_to_the_members_own_address(monkeypatch):
    app, _, resets = _pw_app(monkeypatch, PwFake())
    with TestClient(app) as c:
        r = c.post("/mysettings/api/password/reset-link")
    assert r.status_code == 200 and "joe@bma.test" in r.json()["message"]
    assert resets == [("joe", "joe@bma.test")]
    # A member who may not read their own User record: the CRM's App/user answers.
    get_settings.cache_clear()
    app, _, resets = _pw_app(monkeypatch, PwFake(user_read=False, email="j2@bma.test"))
    with TestClient(app) as c:
        assert c.post("/mysettings/api/password/reset-link").status_code == 200
    assert resets == [("joe", "j2@bma.test")]


def test_no_address_and_a_refused_reset_are_said(monkeypatch):
    app, _, _ = _pw_app(monkeypatch, PwFake(email=""))
    with TestClient(app) as c:
        r = c.post("/mysettings/api/password/reset-link")
    assert r.status_code == 400 and "no email address" in r.json()["detail"]
    get_settings.cache_clear()
    app, _, _ = _pw_app(monkeypatch, PwFake())

    async def refused(settings, username, email):
        raise AuthError("The password reset email could not be sent.")

    monkeypatch.setattr("mysettings.router.request_password_reset", refused)
    with TestClient(app) as c:
        r = c.post("/mysettings/api/password/reset-link")
    assert r.status_code == 400 and "could not be sent" in r.json()["detail"]

    async def silent(settings, username, email):
        raise AuthError("The CRM could not be reached — please try again in a moment.")

    monkeypatch.setattr("mysettings.router.request_password_reset", silent)
    with TestClient(app) as c:
        r = c.post("/mysettings/api/password/reset-link")
    assert r.status_code == 400 and "mail server" in r.json()["detail"]


def test_the_password_panel_follows_the_conventions():
    html = (ROOT / "mysettings" / "frontend" / "index.html").read_text()
    for marker in ('autocomplete="current-password"', 'autocomplete="new-password"',
                   'autocomplete="username"', 'id="pwLink"'):
        assert marker in html, marker
    js = (ROOT / "mysettings" / "frontend" / "app.js").read_text()
    assert "console.log" not in js
    # The boxes are emptied after a change.
    assert 'cur.value = ""; nw.value = ""; again.value = "";' in js


# --- phase 3: my details (MS2) -----------------------------------------------------


class DetailsFake:
    """The member's own CRM calls for My details."""

    def __init__(self, edit="own", strip=(), profile=None, values=None):
        self.edit, self.strip, self.profile = edit, set(strip), profile
        self.user = {"firstName": "Joe", "lastName": "Mentor", "phoneNumber": "+12165550100",
                     "avatarId": None, **(values or {})}
        self.updates, self.uploads = [], []

    async def action(self, method, path, payload=None):
        if path == "App/user":
            return {"user": {"emailAddress": "joe@bma.test"},
                    "acl": {"table": {"User": {"read": "own", "edit": self.edit}}}}
        raise AssertionError(path)

    async def get(self, entity, rid, select=None):
        assert entity == "User"
        return dict(self.user)

    async def update(self, entity, rid, payload):
        assert entity == "User"
        self.updates.append(payload)
        for k, v in payload.items():
            if k not in self.strip:  # a field rule drops it with HTTP 200
                self.user[k] = v
        return dict(self.user)

    async def upload_attachment(self, **kw):
        self.uploads.append(kw)
        return "att1"

    async def download_attachment(self, aid):
        return b"PNG", "image/png"


def _details_app(monkeypatch, fake, user=JOE, profile=None):
    logged = []
    monkeypatch.setattr("mysettings.router.client_for", lambda settings, u: fake)

    async def _log(**kw):
        logged.append(kw)
        return True

    async def _profile(client, uid):
        return profile

    monkeypatch.setattr("mysettings.router.action_log.log_action", _log)
    monkeypatch.setattr("sessions.service.resolve_manager_profile", _profile)
    return _app(monkeypatch, user, MEMBER_SETTINGS="true"), logged


STAFF = {**JOE, "teams": ["Client Administration Team"]}


def test_a_member_with_a_mentor_profile_is_sent_to_my_mentor_profile(monkeypatch):
    fake = DetailsFake()
    app, _ = _details_app(monkeypatch, fake, user=JOE, profile="mp1")
    with TestClient(app) as c:
        d = c.get("/mysettings/api/details").json()
        assert d["mode"] == "mentor" and d["link"] == "/mentorprofile/"
        r = c.put("/mysettings/api/details", json={"firstName": "X"})
        assert r.status_code == 409 and "My Mentor Profile" in r.json()["detail"]
        assert c.post("/mysettings/api/details/picture",
                      json={"contentType": "image/png", "dataBase64": "AA"}).status_code == 409
    assert fake.updates == [] and fake.uploads == []


def test_a_profile_without_the_mentor_team_edits_the_sign_in(monkeypatch):
    """A partner manager's mentor profile is not theirs to open in My Mentor
    Profile, so the details are edited here (MS2's one edit place)."""
    app, _ = _details_app(monkeypatch, DetailsFake(), user=STAFF, profile="mp1")
    with TestClient(app) as c:
        d = c.get("/mysettings/api/details").json()
    assert d["mode"] == "own" and d["editable"] is True
    assert d["values"] == {"firstName": "Joe", "lastName": "Mentor", "phoneNumber": "+12165550100"}


def test_the_crm_decides_whether_the_sign_in_may_edit_itself(monkeypatch):
    fake = DetailsFake(edit="no")
    app, _ = _details_app(monkeypatch, fake, user=STAFF)
    with TestClient(app) as c:
        d = c.get("/mysettings/api/details").json()
        assert d["mode"] == "own" and d["editable"] is False and "administrator" in d["message"]
        assert c.put("/mysettings/api/details", json={"firstName": "X"}).status_code == 403
    assert fake.updates == []


def test_a_save_sends_only_what_changed_and_records_old_and_new(monkeypatch):
    fake = DetailsFake()
    app, logged = _details_app(monkeypatch, fake, user=STAFF)
    with TestClient(app) as c:
        r = c.put("/mysettings/api/details",
                  json={"firstName": "Joe", "lastName": "Mentor-Smith", "phoneNumber": "(216) 555-0199"})
    assert r.status_code == 200 and r.json()["saved"] is True
    assert fake.updates == [{"lastName": "Mentor-Smith", "phoneNumber": "+12165550199"}]
    assert logged[0]["details"]["fields"] == {
        "lastName": {"old": "Mentor", "new": "Mentor-Smith"},
        "phoneNumber": {"old": "+12165550100", "new": "+12165550199"}}


def test_nothing_changed_writes_nothing(monkeypatch):
    fake = DetailsFake()
    app, logged = _details_app(monkeypatch, fake, user=STAFF)
    with TestClient(app) as c:
        r = c.put("/mysettings/api/details", json={"firstName": "Joe", "lastName": "Mentor"})
    assert r.json()["saved"] is False and fake.updates == [] and logged == []


def test_a_field_the_crm_drops_is_said(monkeypatch):
    fake = DetailsFake(strip={"phoneNumber"})
    app, logged = _details_app(monkeypatch, fake, user=STAFF)
    with TestClient(app) as c:
        r = c.put("/mysettings/api/details", json={"firstName": "Jo", "phoneNumber": "2165550199"})
    body = r.json()
    assert "did not keep your phone" in body["message"]
    assert logged[0]["details"]["fields"] == {"firstName": {"old": "Joe", "new": "Jo"}}


def test_bad_input_is_refused_in_words(monkeypatch):
    app, _ = _details_app(monkeypatch, DetailsFake(), user=STAFF)
    with TestClient(app) as c:
        assert "area code" in c.put("/mysettings/api/details",
                                    json={"phoneNumber": "555"}).json()["detail"]
        assert "first or a last name" in c.put("/mysettings/api/details",
                                               json={"firstName": "", "lastName": ""}).json()["detail"]
        r = c.post("/mysettings/api/details/picture",
                   json={"contentType": "application/pdf", "dataBase64": "AA"})
        assert r.status_code == 400 and "JPEG" in r.json()["detail"]


def test_the_picture_is_the_sign_ins_avatar(monkeypatch):
    fake = DetailsFake()
    app, logged = _details_app(monkeypatch, fake, user=STAFF)
    with TestClient(app) as c:
        assert c.get("/mysettings/api/details/picture").status_code == 404
        r = c.post("/mysettings/api/details/picture",
                   json={"filename": "me.png", "contentType": "image/png", "dataBase64": "AAAA"})
        assert r.status_code == 200
        assert fake.uploads[0]["related_type"] == "User" and fake.uploads[0]["field"] == "avatar"
        assert fake.updates[-1] == {"avatarId": "att1"}
        img = c.get("/mysettings/api/details/picture")
        assert img.status_code == 200 and img.content == b"PNG"
        assert c.delete("/mysettings/api/details/picture").status_code == 200
        assert fake.updates[-1] == {"avatarId": None}
    assert [x["action"] for x in logged] == ["Own picture changed", "Own picture removed"]


def test_details_are_off_with_the_switch(monkeypatch):
    monkeypatch.setattr("mysettings.router.client_for", lambda settings, u: DetailsFake())
    with TestClient(_app(monkeypatch, STAFF)) as c:
        assert c.get("/mysettings/api/details").status_code == 404
        assert c.put("/mysettings/api/details", json={}).status_code == 404
