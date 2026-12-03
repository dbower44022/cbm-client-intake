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


async def test_a_mentor_profiles_address_is_sent_to_mentor_administration():
    f = Writes(profiles=[{"id": "m1", "name": "Jo Mentor", "cbmEmail": "Jo.Mentor@bma.test",
                          "mentorStatus": "Approved"}])
    with pytest.raises(service.Refused) as e:
        await service.create_user(f, {"userName": "jo.mentor@bma.test", "lastName": "Mentor"},
                                  send_access=False)
    assert e.value.status == 409 and e.value.extra["mentorProfile"]["id"] == "m1"
    assert "Mentor Administration" in e.value.detail and not f.created


async def test_a_taken_user_name_and_a_missing_email_are_refused_before_any_write():
    f = Writes()
    with pytest.raises(service.Refused) as e:
        await service.create_user(f, {"userName": "joe@bma.test", "lastName": "X"}, send_access=False)
    assert e.value.status == 409
    with pytest.raises(service.Refused):
        await service.create_user(f, {"userName": "new@bma.test", "lastName": "X"}, send_access=True)
    assert not f.created


async def test_create_asks_the_crm_to_email_the_sign_in():
    f = Writes()
    out = await service.create_user(f, {"userName": "new@bma.test", "lastName": "Person",
                                        "emailAddressData": [{"value": "new@bma.test"}]},
                                    send_access=True)
    sent = f.created[0]
    assert sent["sendAccessInfo"] is True and "password" not in sent
    assert sent["type"] == "regular" and sent["isActive"] is True
    assert service.changes({}, out["after"])["userName"] == {"to": "new@bma.test"}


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


def test_create_and_edit_are_for_administrators_only(monkeypatch):
    with TestClient(_app(monkeypatch, _STAFF, USER_ADMIN="true")) as c:
        assert c.post("/users/api/users", json={"fields": {}}).status_code == 403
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
