"""User Administration, phase 1 (prds/user-administration-plan.md)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import Settings, get_settings
from core.settings_registry import SETTINGS
from forms import info_request
from users import service

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class Fake:
    """The slice of EspoClient the service reads, answering like the
    Association's CRM did in phase 0."""

    def __init__(self):
        self.lists = []
        self.users = {
            "u1": {"id": "u1", "name": "Joe Mentor", "userName": "joe@bma.test", "type": "regular",
                   "isActive": True, "teamsIds": ["t1"], "teamsNames": {"t1": "Mentor Team"},
                   "teamsColumns": {"t1": {"role": "Lead"}}, "rolesIds": [], "rolesNames": {},
                   "apiKey": None, "cLinkedContactId": "c1", "cLinkedContactName": "Joe Mentor",
                   "emailAddressData": [{"emailAddress": "joe@bma.test", "primary": True}]},
            "u2": {"id": "u2", "name": "API", "userName": "api", "type": "api", "isActive": True,
                   "authMethod": "ApiKey", "apiKey": "SECRET-KEY-VALUE", "teamsIds": [],
                   "rolesIds": ["r1"], "rolesNames": {"r1": "Mentor Role"}},
            "u3": {"id": "u3", "name": "Admin", "userName": "admin", "type": "admin",
                   "isActive": True, "teamsIds": [], "rolesIds": []},
        }

    async def get(self, entity, rid, select=None):
        if entity == "User" and rid.endswith("/acl"):
            return {
                "table": {
                    "CEngagement": {"read": "team", "edit": "own", "create": "no", "delete": "no"},
                    "Lead": {"read": "no", "edit": "no", "create": "no", "delete": "no"},
                    "AuthToken": False,
                    "Calendar": True,
                },
                "assignmentPermission": "team", "exportPermission": "no",
            }
        if entity == "User":
            return dict(self.users[rid])
        if entity == "Role":
            return {"id": rid, "name": "Mentor Role", "assignmentPermission": "team",
                    "data": {"CEngagement": {"read": "team", "edit": "own"}, "Calendar": True}}
        raise AssertionError((entity, rid))

    async def list(self, entity, **kw):
        self.lists.append((entity, kw))
        if entity == "User":
            return {"total": 1, "list": [{
                "id": "u1", "name": "Joe Mentor", "type": "regular", "isActive": True,
                "teamsIds": ["t1"], "teamsNames": {"t1": "Mentor Team"}, "userName": "joe@bma.test"}]}
        if entity == "CMentorProfile":
            return {"list": [{"id": "m1", "name": "Joe Mentor", "mentorStatus": "Active",
                              "cbmEmail": "someone.else@bma.test", "assignedUsersIds": ["u1"]}]}
        return {"total": 0, "list": []}

    async def list_related(self, entity, rid, link, select=None, **kw):
        return {"list": [{"id": "r1", "name": "Mentor Role"}]}

    async def layout(self, entity, name="list"):
        if name == "list":
            return [{"name": "name", "link": True}, {"name": "isActive"}, {"name": "type"},
                    {"name": "teams", "notSortable": True}, {"name": "userName"}]
        return [{"rows": [[{"name": "userName"}, {"name": "cLinkedContact"}],
                          [{"name": "name"}, {"name": "emailAddress"}]]}]

    async def metadata(self, key):
        if key == "scopes":
            return {"CEngagement": {"entity": True, "tab": True},
                    "Lead": {"entity": True, "tab": True},
                    "AuthToken": {"entity": True},
                    "Calendar": {"tab": True}}
        if key.startswith("entityDefs.User.fields"):
            return {"name": {"type": "personName"}, "type": {"type": "enum"},
                    "isActive": {"type": "bool"}, "teams": {"type": "linkMultiple"},
                    "userName": {"type": "varchar"}}
        return None

    async def i18n(self, scope):
        if scope == "Global":
            return {"Global": {"scopeNamesPlural": {"CEngagement": "Engagements", "Lead": "Leads"}}}
        return {}


async def test_the_list_columns_are_in_dougs_order_with_status_in_words():
    out = await service.list_users(Fake())
    assert [c["key"] for c in out["columns"]] == ["name", "userName", "emailAddress", "isActive",
                                                  "type", "teams"]
    assert [c["label"] for c in out["columns"]][3] == "Status"
    assert out["rows"][0]["isActive"] == "Active" and out["rows"][0]["type"] == "Regular"


async def test_the_list_hides_the_system_user_and_never_searches_the_api_key():
    f = Fake()
    out = await service.list_users(f, q="jo", filt="active")
    where = f.lists[0][1]["where"]
    assert {"type": "notEquals", "attribute": "type", "value": "system"} in where
    assert "apiKey" not in str(where)
    assert {"type": "isTrue", "attribute": "isActive"} in where
    assert out["rows"][0]["teams"] == ["Mentor Team"]
    assert out["rows"][0]["type"] == "Regular"


async def test_an_api_users_key_never_reaches_the_page():
    out = await service.user_detail(Fake(), "u2")
    assert "SECRET-KEY-VALUE" not in str(out)
    api = next(s for s in out["sections"] if s["key"] == "api")
    assert {"label": "API key", "value": "Set", "kind": "text"} in api["fields"]


async def test_teams_carry_their_position_and_unused_kinds_stay_hidden():
    out = await service.user_detail(Fake(), "u1")
    access = next(s for s in out["sections"] if s["key"] == "access")
    teams = next(f for f in access["fields"] if f["label"] == "Teams")
    assert teams["value"] == [{"id": "t1", "name": "Mentor Team", "position": "Lead"}]
    assert not any(s["key"] in ("portal", "misc", "api") for s in out["sections"])


async def test_access_is_the_crms_own_answer_in_words_with_its_source():
    out = await service.access_in_words(Fake(), "u1")
    eng = next(s for s in out["scopes"] if s["scope"] == "CEngagement")
    read = next(a for a in eng["actions"] if a["action"] == "read")
    assert read["words"] == "Read: their teams' records"
    assert read["from"] == ["Mentor Role (through the Mentor Team)"]
    assert "Leads" in out["noAccess"]
    assert not any(s["scope"] == "AuthToken" for s in out["scopes"])
    assign = next(p for p in out["permissions"] if p["key"] == "assignmentPermission")
    assert assign["words"] == "their teams" and assign["from"]


async def test_an_administrator_needs_no_access_read():
    out = await service.access_in_words(Fake(), "u3")
    assert out["administrator"] is True and "checks no access rules" in out["summary"]


async def test_the_person_names_a_mismatched_cbm_email_and_their_faults():
    faults = [{"summary": "mine", "login": {"id": "u1"}, "mentors": []},
              {"summary": "by profile", "login": None, "mentors": [{"id": "m1"}]},
              {"summary": "someone else's", "login": {"id": "u9"}, "mentors": [{"id": "m9"}]}]
    out = await service.person(Fake(), "u1", google=None, faults=faults,
                               mentor_url=lambda mid: f"/mentoradmin/?mentor={mid}")
    assert out["contact"]["url"] == "/directory/contacts/record/c1"
    assert out["mentorProfiles"][0]["matchesLogin"] is False
    assert any("someone.else@bma.test" in n for n in out["notes"])
    assert [f["summary"] for f in out["faults"]] == ["mine", "by profile"]
    assert out["mailbox"]["state"] == "not-connected"


# --- the gate ------------------------------------------------------------------------


def _app(monkeypatch, user, **env):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    monkeypatch.setattr("users.router.current_user", lambda request, key=None: user)
    monkeypatch.setattr("users.router.client_for", lambda settings, u: Fake())
    return create_app([info_request.SPEC])


_STAFF = {"userId": "u9", "userName": "s", "name": "S", "isAdmin": False,
          "teams": ["System Management Team"], "token": "t"}
_ADMIN = {**_STAFF, "isAdmin": True}


def test_off_until_the_switch(monkeypatch):
    with TestClient(_app(monkeypatch, _ADMIN)) as c:
        assert c.get("/users/api/session").status_code == 404


def test_administrators_only_whatever_the_team(monkeypatch):
    with TestClient(_app(monkeypatch, _STAFF, USER_ADMIN="true")) as c:
        for path in ("/users/api/session", "/users/api/users", "/users/api/users/u1",
                     "/users/api/users/u1/access", "/users/api/users/u1/person"):
            r = c.get(path)
            assert r.status_code == 403 and "CRM administrators only" in r.json()["detail"], path
    get_settings.cache_clear()
    with TestClient(_app(monkeypatch, None, USER_ADMIN="true")) as c:
        assert c.get("/users/api/session").status_code == 401
    get_settings.cache_clear()
    with TestClient(_app(monkeypatch, _ADMIN, USER_ADMIN="true")) as c:
        assert c.get("/users/api/session").status_code == 200
        assert c.get("/users/api/users").json()["total"] == 1
        assert c.get("/users/api/users/u1/access").status_code == 200


def test_the_setting_is_on_the_setup_page_and_off_by_default():
    assert Settings().user_admin is False
    assert "user_admin" in {getattr(x, "key", None) for x in SETTINGS}


def test_the_page_follows_the_conventions():
    html = (ROOT / "users" / "frontend" / "index.html").read_text()
    assert html.index("/shared/busy.js") < html.index("/shared/textsize.js") < html.index("app.js")
    assert '<meta name="cbm-org" content="{{org}}" />' in html
    assert "/shared/grid.js" in html


# --- phase 2: create and edit ------------------------------------------------------


class Writes(Fake):
    def __init__(self, profiles=()):
        super().__init__()
        self.created, self.updated = [], []
        self.profiles = list(profiles)

    async def list(self, entity, **kw):
        if entity == "CMentorProfile" and kw.get("where"):
            wanted = kw["where"][0]["value"]
            return {"list": [p for p in self.profiles if p["cbmEmail"].lower() in [w.lower() for w in wanted]]}
        if entity == "CMentorProfile":
            return {"list": self.profiles}
        return await super().list(entity, **kw)

    async def find_one(self, entity, field, value, select=None):
        return next((u for u in self.users.values() if u.get(field) == value), None)

    async def create(self, entity, payload):
        self.created.append(payload)
        self.users["new"] = {"id": "new", "name": "New Person", **payload}
        return {"id": "new"}

    async def update(self, entity, rid, payload):
        self.updated.append((rid, payload))
        self.users[rid] = {**self.users[rid], **payload}
        return {}


def test_the_payload_keeps_the_whitelist_and_never_a_secret():
    out = service.clean_payload({
        "userName": "New.Person@BMA.test ", "lastName": "Person", "password": "x",
        "apiKey": "k", "secretKey": "s", "deleted": True, "isActive": 0,
        "teamsIds": ["t1"], "teamsColumns": {"t1": {"role": " Lead "}},
        "emailAddressData": [{"value": "a@x.org"}, {"value": "b@x.org", "primary": True}],
    })
    assert not {"password", "apiKey", "secretKey", "deleted"} & set(out)
    assert out["userName"] == "new.person@bma.test" and out["isActive"] is False
    assert out["teamsColumns"] == {"t1": {"role": "Lead"}}
    assert out["emailAddress"] == "b@x.org"
    with pytest.raises(service.Refused):
        service.clean_payload({"type": "super-admin"})


# --- no account is created here (Doug, 12-14-26: New Account removed) -----------------

def test_no_route_creates_an_account(monkeypatch):
    """The address that made an account answers 405 (its GET, the list,
    stays) for an administrator, and nothing is written or recorded."""
    calls = []

    async def fake_log(**kw):
        calls.append(kw)
        return True

    monkeypatch.setattr("core.action_log.log_action", fake_log)
    f = Writes()
    with TestClient(_app(monkeypatch, _ADMIN, USER_ADMIN="true")) as c:
        monkeypatch.setattr("users.router.client_for", lambda settings, u: f)
        for body in ({"fields": {"userName": "new@bma.test", "lastName": "Person"}},
                     {"fields": {"userName": "script.api", "lastName": "S", "type": "api"},
                      "notAPerson": True, "sendAccess": False}):
            assert c.post("/users/api/users", json=body).status_code in (404, 405)
        assert c.get("/users/api/users").status_code == 200       # the list stays
    assert not f.created and not calls


def test_the_service_and_router_hold_no_account_create():
    from users import contact_link, health, router

    for name in ("create_user", "person_refusal", "mentor_profile_for", "PERSON_TYPES",
                 "NOT_A_PERSON"):
        assert not hasattr(service, name), name
    assert not hasattr(router, "create") and not hasattr(router, "_registration_form")
    # No module of User Administration creates a CRM record of any kind.
    for module in (service, router, contact_link, health):
        text = Path(module.__file__).read_text()
        assert ".create(" not in text and "sendAccessInfo" not in text, module.__name__


def test_the_page_offers_no_way_to_create_an_account():
    front = ROOT / "users" / "frontend"
    for path in sorted(front.iterdir()):
        if path.suffix not in (".html", ".js"):
            continue
        low = path.read_text().lower()
        for words in ("new account", "newbtn", "notaperson", "not a person", "sendaccess",
                      "registrationform", "creating", "?new", "email the sign-in"):
            assert words not in low, (path.name, words)
    # The form's script only ever saves an account that exists.
    edit = (front / "edit.js").read_text()
    assert 'method: "POST"' not in edit and 'method: "PUT"' in edit
    assert "UAEdit.open(null" not in (front / "app.js").read_text()


async def test_mentor_administrations_provisioning_still_creates_the_sign_in():
    """The one place the applications create a person's sign-in: Mentor
    Administration's provisioning, at Approved or Active, as the dedicated
    administrator account. It calls nothing of User Administration's."""
    from mentoradmin import service as ma
    from tests.test_mentoradmin import ProvisionClient

    c = ProvisionClient(profile={
        "id": "m1", "name": "Pat Example", "mentorStatus": "Approved", "mentorType": "Mentor",
        "assignedUserId": None, "cbmEmail": "", "contactRecordId": "c1",
    }, contact={"id": "c1", "firstName": "Pat", "lastName": "Example"})
    events = [e async for e in ma.provision_mentor_user_steps(
        c, c, "m1", team_name="Mentor Team", directory=None)]
    assert events[-1]["step"] == "done"
    made = [(entity, payload) for entity, payload in c.created]
    assert [entity for entity, _ in made] == ["User"]
    assert made[0][1]["sendAccessInfo"] is True and made[0][1]["type"] == "regular"
    text = Path(ma.__file__).read_text()
    assert "users.service" not in text and "from users import" not in text


async def test_an_administrator_cannot_lock_themselves_out():
    f = Writes()
    for change in ({"isActive": False}, {"type": "regular"}):
        with pytest.raises(service.Refused):
            await service.update_user(f, "u3", change, actor_id="u3")
    assert not f.updated


async def test_a_mentors_login_keeps_its_user_name():
    f = Writes(profiles=[{"id": "m1", "name": "Joe Mentor", "cbmEmail": "joe@bma.test",
                          "mentorStatus": "Active", "assignedUsersIds": ["u1"]}])
    with pytest.raises(service.Refused) as e:
        await service.update_user(f, "u1", {"userName": "joseph@bma.test"}, actor_id="u3")
    assert "Mentor Administration" in e.value.detail and not f.updated


async def test_teams_change_with_positions_and_the_log_names_them():
    f = Writes()
    out = await service.update_user(
        f, "u1", {"teamsIds": ["t1", "t2"], "teamsColumns": {"t1": {"role": "Lead"}, "t2": {"role": ""}}},
        actor_id="u3")
    rid, sent = f.updated[0]
    assert sent["teamsIds"] == ["t1", "t2"] and sent["teamsColumns"]["t2"] == {"role": None}
    f.users["u1"]["teamsNames"] = {"t1": "Mentor Team", "t2": "Partner Management Team"}
    moved = service.changes(out["before"], f.users["u1"])
    assert moved["teams"]["to"] == ["Mentor Team (Lead)", "Partner Management Team"]


def test_edit_is_for_administrators_only(monkeypatch):
    with TestClient(_app(monkeypatch, _STAFF, USER_ADMIN="true")) as c:
        assert c.put("/users/api/users/u1", json={"fields": {"title": "x"}}).status_code == 403
        assert c.get("/users/api/options").status_code == 403


def test_the_edit_form_is_loaded_before_the_page_script():
    html = (ROOT / "users" / "frontend" / "index.html").read_text()
    assert html.index("edit.js") < html.index("app.js")


def test_a_change_is_logged_without_a_record_the_crm_would_refuse(monkeypatch):
    calls = []

    async def fake_log(**kw):
        calls.append(kw)
        return True

    monkeypatch.setattr("core.action_log.log_action", fake_log)
    f = Writes()
    monkeypatch.setattr("users.router.client_for", lambda settings, u: f)
    with TestClient(_app(monkeypatch, _ADMIN, USER_ADMIN="true")) as c:
        monkeypatch.setattr("users.router.client_for", lambda settings, u: f)
        r = c.put("/users/api/users/u1", json={"fields": {"title": "Chair"}})
        assert r.status_code == 200 and r.json()["changed"] == ["title"]
    assert calls[0]["parent_type"] == "" and calls[0]["details"]["userId"] == "u1"
    assert calls[0]["details"]["fields"]["title"] == {"from": None, "to": "Chair"}


# --- phase 3: account actions and Preferences ---------------------------------------


class Acts(Writes):
    """Answers the CRM's user-security endpoints as read from its source on
    crm-test 12-03-26."""

    def __init__(self, two_fa=False, signed_in=False, assigned=()):
        super().__init__()
        self.users["u1"]["emailAddress"] = "joe@bma.test"
        self.users["u2"]["authMethod"] = "Hmac"
        self.calls, self.deleted = [], []
        self.two_fa, self.signed_in, self.assigned = two_fa, signed_in, set(assigned)
        self.prefs = {"u1": {"id": "u1", "timeZone": None, "receiveMentionEmailNotifications": True,
                             "signature": "<p>Joe</p>", "autoFollowEntityTypeList": []}}

    async def action(self, method, path, payload=None):
        self.calls.append((method, path, payload))
        if path.startswith("UserSecurity/") and method == "GET":
            return {"auth2FA": self.two_fa, "auth2FAMethod": "Totp" if self.two_fa else None}
        if path == "UserSecurity/apiKey/generate":
            return {"id": payload["id"], "apiKey": "NEW-KEY", "secretKey": "NEW-SECRET",
                    "authMethod": "Hmac"}
        if path == "Settings":
            return {"currencyList": ["USD"], "timeZone": "America/New_York"}
        return True

    async def get(self, entity, rid, select=None):
        if entity == "Preferences":
            return dict(self.prefs[rid])
        return await super().get(entity, rid, select)

    async def update(self, entity, rid, payload):
        if entity == "Preferences":
            self.prefs[rid].update(payload)
            self.updated.append((entity, rid, payload))
            return {}
        return await super().update(entity, rid, payload)

    async def delete(self, entity, rid):
        self.deleted.append((entity, rid))

    async def list(self, entity, **kw):
        if entity == "AuthLogRecord":
            return {"total": 1 if self.signed_in else 0, "list": [{"id": "a"}] if self.signed_in else []}
        if entity in ("Contact", "CEngagement"):
            hit = entity in self.assigned
            return {"total": 1 if hit else 0, "list": [{"id": "x"}] if hit else []}
        return await super().list(entity, **kw)

    async def metadata(self, key):
        if key == "scopes":
            return {"Contact": {"entity": True, "tab": True}, "CEngagement": {"entity": True, "tab": True},
                    "Note": {"entity": True}}
        if key in ("entityDefs.Contact.fields", "entityDefs.CEngagement.fields"):
            return {"assignedUser": {}, "assignedUsers": {}}
        if key == "entityDefs.Note.fields":
            return {}
        if key == "entityDefs.Preferences.fields":
            return {"timeZone": {"type": "enum"}, "receiveMentionEmailNotifications": {"type": "bool"},
                    "signature": {"type": "wysiwyg"}, "tabList": {"type": "array"},
                    "autoFollowEntityTypeList": {"type": "multiEnum"}}
        if key == "entityDefs.Settings.fields":
            return {"timeZone": {"options": ["", "UTC", "America/New_York"]}}
        if key in ("app.dateTime", "app.language", "themes"):
            return {}
        return await super().metadata(key)

    async def layout(self, entity, name="list"):
        if entity == "Preferences":
            return [{"tabLabel": "$label:Locale", "rows": [[{"name": "timeZone"}, False]]},
                    {"tabLabel": "$label:General", "rows": [[{"name": "signature"}],
                                                          [{"name": "autoFollowEntityTypeList"}]]},
                    {"rows": [[{"name": "tabList"}]]},
                    {"tabLabel": "$label:Notifications",
                     "rows": [[{"name": "receiveMentionEmailNotifications"}]]}]
        return await super().layout(entity, name)


async def test_password_actions_call_the_crm_and_never_carry_a_password():
    f = Acts()
    await service.send_password_link(f, "u1")
    await service.generate_password(f, "u1", actor_id="u3")
    posts = [c for c in f.calls if c[0] == "POST"]
    assert posts == [("POST", "UserSecurity/password/recovery", {"id": "u1"}),
                     ("POST", "UserSecurity/password/generate", {"id": "u1"})]


async def test_password_actions_refuse_in_words_before_any_call():
    f = Acts()
    f.users["u1"]["emailAddress"] = ""
    with pytest.raises(service.Refused) as e:
        await service.send_password_link(f, "u1")
    assert "no email address" in e.value.detail
    with pytest.raises(service.Refused):
        await service.generate_password(f, "u2", actor_id="u3")  # an API user
    with pytest.raises(service.Refused) as e:
        await service.generate_password(f, "u3", actor_id="u3")  # one's own
    # Sent to My settings, never to the CRM (Doug, 12-08-26).
    assert "My settings" in e.value.detail and "CRM" not in e.value.detail
    assert not [c for c in f.calls if c[0] == "POST"]


async def test_two_factor_resets_only_where_it_is_on():
    f = Acts(two_fa=False)
    with pytest.raises(service.Refused) as e:
        await service.reset_two_factor(f, "u1", actor_id="u3")
    assert "already off" in e.value.detail
    f.two_fa = True
    await service.reset_two_factor(f, "u1", actor_id="u3")
    assert ("PUT", "UserSecurity/u1", {"auth2FA": False, "password": "-"}) in f.calls
    with pytest.raises(service.Refused):
        await service.reset_two_factor(f, "u3", actor_id="u3")


async def test_an_api_key_only_for_an_api_user():
    f = Acts()
    with pytest.raises(service.Refused):
        await service.generate_api_key(f, "u1")
    out = await service.generate_api_key(f, "u2")
    assert out["apiKey"] == "NEW-KEY" and out["secretKey"] == "NEW-SECRET"


def test_the_new_key_reaches_the_page_once_and_never_the_log(monkeypatch):
    calls = []

    async def fake_log(**kw):
        calls.append(kw)
        return True

    monkeypatch.setattr("core.action_log.log_action", fake_log)
    f = Acts()
    with TestClient(_app(monkeypatch, _ADMIN, USER_ADMIN="true")) as c:
        monkeypatch.setattr("users.router.client_for", lambda settings, u: f)
        r = c.post("/users/api/users/u2/api-key")
        assert r.status_code == 200 and r.json()["apiKey"] == "NEW-KEY"
        assert r.headers["cache-control"] == "no-store"
    assert "NEW-KEY" not in repr(calls) and "NEW-SECRET" not in repr(calls)
    assert calls[0]["action"] == "Generate API key"


async def test_delete_refuses_a_used_or_assigned_account_and_fails_closed():
    f = Acts(signed_in=True, assigned=("CEngagement",))
    check = await service.delete_check(f, "u1", actor_id="u3")
    assert not check["allowed"]
    assert any("signed in" in r for r in check["reasons"])
    assert any(r.startswith("Records are assigned to it") for r in check["reasons"])
    with pytest.raises(service.Refused) as e:
        await service.delete_user(f, "u1", actor_id="u3")
    assert "Deactivate" in e.value.detail and not f.deleted


async def test_delete_goes_ahead_for_an_unused_account():
    f = Acts()
    out = await service.delete_user(f, "u1", actor_id="u3")
    assert f.deleted == [("User", "u1")] and out["before"]["userName"] == "joe@bma.test"
    with pytest.raises(service.Refused):
        await service.delete_user(Acts(), "u3", actor_id="u3")


async def test_deactivate_goes_through_the_self_guard():
    f = Acts()
    with pytest.raises(service.Refused):
        await service.set_active(f, "u3", False, actor_id="u3")
    out = await service.set_active(f, "u1", False, actor_id="u3")
    assert out["after"]["isActive"] is False


async def test_preferences_follow_the_crms_layout_and_save_only_changes():
    f = Acts()
    form = await service.preferences_form(f, "u1")
    names = [x["name"] for s in form["sections"] for x in s["fields"]]
    # Notifications and the auto-follow panel are not shown (Doug, 12-03-26).
    assert names == ["timeZone", "signature"]
    tz = form["sections"][0]["fields"][0]
    assert [o["value"] for o in tz["options"]] == ["UTC", "America/New_York"]
    # Unset on the account: the CRM's system setting is what it uses, and shows.
    assert tz["value"] == "America/New_York"
    assert form["crmOnly"] == ["tabList"]
    out = await service.save_preferences(f, "u1", {
        "timeZone": "UTC", "receiveMentionEmailNotifications": True,
        "signature": "<p>Joe M.</p><script>x()</script>", "tabList": ["Lead"], "dashboardLayout": []})
    entity, rid, sent = f.updated[0]
    assert set(sent) == {"timeZone", "signature"} and "<script" not in sent["signature"]
    assert out["changed"]["Time Zone" if "Time Zone" in out["changed"] else "timeZone"] == {
        "from": "America/New_York", "to": "UTC"}
    with pytest.raises(service.Refused):
        await service.save_preferences(f, "u1", {"timeZone": "Mars/Base"})


def test_phase_three_is_for_administrators_only(monkeypatch):
    with TestClient(_app(monkeypatch, _STAFF, USER_ADMIN="true")) as c:
        for method, path in (("post", "/users/api/users/u1/password/link"),
                             ("post", "/users/api/users/u1/password/generate"),
                             ("post", "/users/api/users/u1/two-factor/reset"),
                             ("post", "/users/api/users/u2/api-key"),
                             ("get", "/users/api/users/u1/delete-check"),
                             ("delete", "/users/api/users/u1"),
                             ("get", "/users/api/users/u1/preferences"),
                             ("get", "/users/api/users/u1/actions")):
            assert getattr(c, method)(path).status_code == 403, path


def test_the_actions_and_the_rich_editor_load_before_the_page_script():
    html = (ROOT / "users" / "frontend" / "index.html").read_text()
    assert html.index("richtext.js") < html.index("actions.js") < html.index("app.js")
    assert "jodit.min.js" in html


def test_a_crm_that_cannot_send_mail_is_said_in_words(monkeypatch):
    """Stop 3, 12-03-26: the Association's CRM could not reach its mail
    server; the page showed only "Request failed (504)"."""
    from core.espo import EspoError, EspoTransportError

    class NoMail(Acts):
        def __init__(self, exc):
            super().__init__()
            self.exc = exc

        async def action(self, method, path, payload=None):
            if path.startswith("UserSecurity/password/"):
                raise self.exc
            return await super().action(method, path, payload)

    cases = (
        (EspoError("post UserSecurity/password/generate failed: HTTP 500 [Email sending error.]"),
         "/password/generate", "could not reach its mail server. The password was not changed."),
        (EspoTransportError("post UserSecurity/password/recovery failed: could not reach the CRM "
                            "(crm.example.org): ReadTimeout: "),
         "/password/link", "did not answer within 20 seconds"),
    )
    for exc, path, words in cases:
        f = NoMail(exc)
        with TestClient(_app(monkeypatch, _ADMIN, USER_ADMIN="true")) as c:
            monkeypatch.setattr("users.router.client_for", lambda settings, u: f)
            r = c.post("/users/api/users/u1" + path)
        assert r.status_code == 400 and words in r.json()["detail"], r.json()


def test_the_search_matches_the_type_column_words():
    """Stop 3, 12-04-26: "API" found nothing, because the API users are
    named customapps and traininghelp."""
    ors = [w for w in service._where("API", "") if w["type"] == "or"][0]["value"]
    assert {"type": "in", "attribute": "type", "value": ["api"]} in ors
    ors = [w for w in service._where("admin", "") if w["type"] == "or"][0]["value"]
    assert {"type": "in", "attribute": "type", "value": ["admin"]} in ors
    ors = [w for w in service._where("joe", "") if w["type"] == "or"][0]["value"]
    assert all(o["attribute"] != "type" for o in ors)


async def test_the_contact_on_a_user_page_links_to_its_record_page():
    """Doug, 12-04-26: the Contact field opens the contact's record page."""
    class Linked(Fake):
        async def metadata(self, key):
            if key == "entityDefs.User.links":
                return {"cLinkedContact": {"type": "belongsTo", "entity": "Contact"}}
            return await super().metadata(key)

        async def layout(self, entity, name="list"):
            if name == "detail":
                return [{"rows": [[{"name": "userName"}, {"name": "cLinkedContact"}]]}]
            return await super().layout(entity, name)

    out = await service.user_detail(Linked(), "u1")
    f = [x for x in out["sections"][0]["fields"] if x["kind"] == "link"][0]
    assert f["value"] == {"id": "c1", "name": "Joe Mentor", "url": "/directory/contacts/record/c1"}
    assert service.record_url("CMentorProfile", "m1") == ""


async def test_a_type_with_several_assigned_users_is_asked_by_them_only():
    """Stop 3, 12-04-26: the CRM refuses a filter on the single assigned user
    of a type that has several, so every delete failed closed."""
    class Strict(Acts):
        async def list(self, entity, **kw):
            where = kw.get("where") or []
            if entity in ("Contact", "CEngagement") and any(
                    w.get("attribute") == "assignedUserId" for w in where):
                from core.espo import EspoError
                raise EspoError(f"list {entity} failed: HTTP 500")
            return await super().list(entity, **kw)

    check = await service.delete_check(Strict(), "u1", actor_id="u3")
    assert check["allowed"], check["reasons"]


@pytest.mark.parametrize("page,view,bar", [("index.html", "listView", "listBar"),
                                             ("contact-links.html", "mainView", "linksBar")])
def test_the_lists_have_the_directories_full_height_layout(page, view, bar):
    """Doug's rulings 129 (a), 12-17-26: "give User Administration the
    Directories' full-height layout", and "Logins and their Contacts too".
    While the list shows, the page is the window's height and the rows
    scroll inside their own box, so the header, the toolbar and the headings
    stay in sight (UI-22); the heights are written with --cbm-vh (UI-2). A
    user's page and the edit form keep the page's own scroll."""
    css = (ROOT / "users" / "frontend" / "styles.css").read_text()
    for text in (f"body:has(> .ua > #{view}:not([hidden]))",
                 "{ display: flex; flex-direction: column; height: calc(100 * var(--cbm-vh, 1vh)); margin: 0; }",
                 f"body:has(> .ua > #{view}:not([hidden])) > .ua",
                 "{ flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; padding-bottom: .5rem; }",
                 f".ua > #{view}:not([hidden])",
                 f"#{view} > .ua__gridwrap", "min-height: 0; overflow: auto;",
                 f"#{view} .ua__grid thead th", "{ position: sticky; top: 0;"):
        assert text in css, text
    html = (ROOT / "users" / "frontend" / page).read_text()
    # The list's toolbar, then the scrolling box holding the table, inside the list view.
    body = html[html.index(f'<section id="{view}"'):]
    body = body[:body.index("</section>")]
    assert body.index(f'id="{bar}"') < body.index('class="ua__gridwrap"') < body.index('id="grid"')
    assert '<main class="cbm-container ua">' in html


# --- a training account (topic 146) ------------------------------------------------

async def test_a_training_account_reads_as_training_not_as_a_missing_mailbox(monkeypatch):
    class Google:
        async def mailbox_status(self, email):
            raise AssertionError("Google is never asked about a training account")

    monkeypatch.setenv("TRAINING_MENTORS", "true")
    monkeypatch.setenv("SANDBOX_ADDRESS_DOMAIN", "bma.test")
    get_settings.cache_clear()
    try:
        out = await service.person(Fake(), "u1", google=Google(), faults=None)
    finally:
        get_settings.cache_clear()
    assert out["mailbox"] == {"state": "training",
                              "words": "This is a training account, with no email account."}


async def test_with_the_training_switch_off_the_mailbox_line_is_unchanged(monkeypatch):
    from core.google_directory import MailboxStatus

    class Google:
        async def mailbox_status(self, email):
            return MailboxStatus.MISSING

    monkeypatch.delenv("TRAINING_MENTORS", raising=False)
    monkeypatch.setenv("SANDBOX_ADDRESS_DOMAIN", "bma.test")
    get_settings.cache_clear()
    try:
        out = await service.person(Fake(), "u1", google=Google(), faults=None)
    finally:
        get_settings.cache_clear()
    assert out["mailbox"]["words"] == "There is no Google Workspace mailbox joe@bma.test."
