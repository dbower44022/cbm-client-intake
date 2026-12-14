"""User Administration phase 3a, part 1: a login's link to its Contact
(prds/user-administration-plan.md, U6 and U7)."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import Settings, get_settings
from core.espo import EspoError
from core.settings_registry import SETTINGS
from forms import info_request
from users import contact_link, service

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class CRM:
    """Users, mentor profiles and Contacts, answering like the CRM."""

    def __init__(self, *, field=True):
        self.field = field
        self.updated = []
        self.users = {
            "u1": {"id": "u1", "name": "Joe Mentor", "userName": "joe@bma.test", "type": "regular",
                   "isActive": True, "firstName": "Joe", "lastName": "Mentor",
                   "phoneNumber": "+12165551212"},
            "u2": {"id": "u2", "name": "API", "userName": "api", "type": "api", "isActive": True},
            "u3": {"id": "u3", "name": "Admin", "userName": "admin", "type": "admin", "isActive": True},
            "u4": {"id": "u4", "name": "Peggy Two", "userName": "peg@bma.test", "type": "regular",
                   "isActive": True, "firstName": "Peggy", "lastName": "Two"},
            "u5": {"id": "u5", "name": "Ann Linked", "userName": "ann@bma.test", "type": "regular",
                   "isActive": True, "firstName": "Ann", "lastName": "Linked",
                   "cLinkedContactId": "c5", "cLinkedContactName": "Ann Linked"},
        }
        self.profiles = [
            {"id": "p1", "name": "Joe Mentor", "cbmEmail": "JOE@bma.test", "assignedUserId": "u1",
             "contactRecordId": "c1"},
            {"id": "p4", "name": "Peggy Two", "cbmEmail": "peg@bma.test",
             "assignedUsersIds": ["u4"], "contactRecordId": "c4"},
            {"id": "p5", "name": "Ann Linked", "cbmEmail": "ann@bma.test", "assignedUserId": "u5",
             "contactRecordId": "c5"},
        ]
        self.contacts = {
            "c1": {"id": "c1", "name": "Joe Mentor", "firstName": "Joe", "lastName": "Mentor ",
                   "phoneNumber": "(216) 555-1212"},
            "c4": {"id": "c4", "name": "Margaret Two", "firstName": "Margaret", "lastName": "Two"},
            "c5": {"id": "c5", "name": "Ann Linked", "firstName": "Ann", "lastName": "Linked",
                   "salutationName": "Ms."},
        }

    async def metadata(self, key):
        assert key == "entityDefs.User.fields"
        return {"userName": {}, **({"cLinkedContact": {}} if self.field else {})}

    async def list(self, entity, *, select=None, max_size=50, offset=0, where=None, **kw):
        assert max_size <= 200
        if entity == "User":
            rows = list(self.users.values())
            if where:  # copy_on_save: the logins linked to one Contact
                w = where[0]
                assert w["type"] == "equals" and w["attribute"] == "cLinkedContactId"
                rows = [u for u in rows if u.get("cLinkedContactId") == w["value"]]
        elif entity == "CMentorProfile":
            rows = list(self.profiles)
        elif entity == "Contact":
            ids = where[0]["value"]
            rows = [self.contacts[i] for i in ids if i in self.contacts]
        else:
            raise AssertionError(entity)
        return {"list": rows[offset:offset + max_size]}

    async def get(self, entity, rid, select=None):
        return dict((self.users if entity == "User" else self.contacts)[rid])

    async def update(self, entity, rid, payload):
        assert entity == "User"
        self.updated.append((rid, payload))
        self.users[rid] = {**self.users[rid], **payload}
        return {}


def _run(coro):
    return asyncio.run(coro)


def _rows(report):
    return {r["id"]: r for r in report["rows"]}


def test_the_chain_names_the_contact_or_says_why():
    rows = _rows(_run(contact_link.build_report(CRM())))
    assert rows["u1"]["state"] == "to_link" and rows["u1"]["contactId"] == "c1"
    assert rows["u2"]["state"] == "not_person"
    assert rows["u3"]["state"] == "no_profile"  # admin and shared accounts
    assert rows["u5"]["state"] == "linked"
    assert rows["u2"]["reason"] == "Not a person's login"


def test_reader_differences_only():
    rows = _rows(_run(contact_link.build_report(CRM())))
    # Spacing and phone format are not differences; email is never compared.
    assert rows["u1"]["differences"] == []
    assert [d["field"] for d in rows["u4"]["differences"]] == ["firstName"]
    assert rows["u4"]["differences"][0] == {"field": "firstName", "label": "First name",
                                            "login": "Peggy", "contact": "Margaret"}
    assert [d["field"] for d in rows["u5"]["differences"]] == ["salutationName"]


def test_a_disagreeing_chain_writes_nothing():
    crm = CRM()
    crm.profiles.append({"id": "p9", "name": "Other", "cbmEmail": "joe@bma.test",
                         "assignedUserId": "u1", "contactRecordId": "c9"})
    crm.profiles[1]["cbmEmail"] = "someone.else@bma.test"
    crm.users["u5"]["cLinkedContactId"] = "c-other"
    report = _run(contact_link.build_report(crm))
    rows = _rows(report)
    assert rows["u1"]["state"] == "two_profiles"
    assert rows["u4"]["state"] == "email_differs"
    assert rows["u5"]["state"] == "link_differs"
    assert _run(contact_link.fill_links(crm, report)) == []
    assert crm.updated == []


def test_fill_links_writes_only_empty_links():
    crm = CRM()
    report = _run(contact_link.build_report(crm))
    done = _run(contact_link.fill_links(crm, report))
    assert sorted(crm.updated) == [("u1", {"cLinkedContactId": "c1"}),
                                   ("u4", {"cLinkedContactId": "c4"})]
    assert all(d["ok"] for d in done)
    # Part 1 never touches a name or a phone.
    assert all(set(p) == {"cLinkedContactId"} for _, p in crm.updated)


def test_a_crm_without_the_field_is_said():
    report = _run(contact_link.build_report(CRM(field=False)))
    assert report == {"field": False, "rows": [], "counts": {}}


def test_a_refused_link_is_reported_not_raised():
    class Refuses(CRM):
        async def update(self, entity, rid, payload):
            raise EspoError("403 forbidden")

    crm = Refuses()
    done = _run(contact_link.fill_links(crm, _run(contact_link.build_report(crm))))
    assert done and not any(d["ok"] for d in done)


def test_the_nightly_pass_needs_the_switch_and_says_when_it_lacks_the_admin(monkeypatch, caplog):
    off = Settings(espo_dry_run=False, espo_api_key="k")
    assert _run(contact_link.run_nightly(off)) is None
    on = Settings(espo_dry_run=False, espo_api_key="k", user_contact_link=True,
                  espo_provision_username="", espo_provision_password="")
    crm = CRM()
    monkeypatch.setattr("assignments.stamps.system_client", lambda s: crm)
    summary = _run(contact_link.run_nightly(on))
    assert summary["toLink"] == 2 and summary["linked"] == 0 and summary["errors"] == 2
    assert crm.updated == []
    assert "no administrator sign-in" in caplog.text


def test_the_nightly_pass_links_as_the_administrator(monkeypatch):
    crm, admin = CRM(), CRM()
    logged = []

    async def factory():
        return admin

    async def log_action(**kw):
        logged.append(kw)

    monkeypatch.setattr("assignments.stamps.system_client", lambda s: crm)
    monkeypatch.setattr("core.admin_client.admin_client_factory", lambda s: factory)
    monkeypatch.setattr("core.action_log.log_action", log_action)
    on = Settings(espo_dry_run=False, espo_api_key="k", user_contact_link=True)
    summary = _run(contact_link.run_nightly(on))
    assert summary["linked"] == 2 and crm.updated == [] and len(admin.updated) == 2
    assert {r["details"]["userId"] for r in logged} == {"u1", "u4"}
    assert logged[0]["details"]["fields"]["cLinkedContact"] == {"from": None, "to": "Joe Mentor"}


def test_the_setting_is_on_the_setup_page_and_off_by_default():
    assert Settings().user_contact_link is False
    spec = next(x for x in SETTINGS if x.key == "user_contact_link")
    assert spec.component == "both"


def test_the_user_page_says_why_there_is_no_contact():
    crm = CRM()
    assert _run(service._why_no_contact(crm, crm.users["u2"])) == "Not a person's login"
    assert "No mentor profile" in _run(service._why_no_contact(crm, crm.users["u3"]))
    assert "Not linked yet" in _run(service._why_no_contact(crm, crm.users["u1"]))

    class Broken:
        async def metadata(self, key):
            raise RuntimeError("boom")

    assert _run(service._why_no_contact(Broken(), {"id": "x"})) == ""


_ADMIN = {"userId": "u9", "userName": "s", "name": "S", "isAdmin": True, "token": "t"}


def _app(monkeypatch, user, crm, **env):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    monkeypatch.setattr("users.router.current_user", lambda request, key=None: user)
    monkeypatch.setattr("users.router.client_for", lambda settings, u: crm)
    return create_app([info_request.SPEC])


def test_the_report_needs_both_switches_and_an_administrator(monkeypatch):
    crm = CRM()
    with TestClient(_app(monkeypatch, _ADMIN, crm, USER_ADMIN="true")) as c:
        assert c.get("/users/api/contact-links").status_code == 404
    get_settings.cache_clear()
    with TestClient(_app(monkeypatch, {**_ADMIN, "isAdmin": False}, crm,
                         USER_ADMIN="true", USER_CONTACT_LINK="true")) as c:
        assert c.get("/users/api/contact-links").status_code == 403
        assert c.post("/users/api/contact-links/run").status_code == 403
    assert crm.updated == []


def test_run_now_links_as_the_administrator_and_records_it(monkeypatch):
    crm, logged = CRM(), []

    async def log_action(**kw):
        logged.append(kw)

    monkeypatch.setattr("core.action_log.log_action", log_action)
    with TestClient(_app(monkeypatch, _ADMIN, crm,
                         USER_ADMIN="true", USER_CONTACT_LINK="true")) as c:
        r = c.post("/users/api/contact-links/run")
        assert r.status_code == 200
        body = r.json()
    assert body["linked"] == 2 and body["failed"] == []
    assert _rows(body["report"])["u1"]["state"] == "linked"
    assert {x["actor_name"] for x in logged} == {"S"}


def test_the_page_follows_the_conventions():
    html = (ROOT / "users" / "frontend" / "contact-links.html").read_text()
    assert html.index("/shared/busy.js") < html.index("/shared/textsize.js") < html.index("contact-links.js")
    assert '<meta name="cbm-org" content="{{org}}" />' in html
    assert "/shared/grid.js" in html
    # The accounts list declares the page in its Other Actions (UI-31, GS10).
    app = (ROOT / "users" / "frontend" / "app.js").read_text()
    assert '{ label: "Logins and their Contacts", run: function () { location.href = "/users/contact-links.html"; } }' in app


# --- part 2: copying (USER_CONTACT_COPY) ------------------------------------------


def _copy_settings(monkeypatch, **extra):
    env = {"ESPO_DRY_RUN": "false", "ESPO_API_KEY": "k", "USER_CONTACT_LINK": "true",
           "USER_CONTACT_COPY": "true", **extra}
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()


def test_copy_needs_both_switches():
    assert not contact_link.copying(Settings(user_contact_copy=True))
    assert not contact_link.copying(Settings(user_contact_link=True))
    assert contact_link.copying(Settings(user_contact_link=True, user_contact_copy=True))


def test_copy_writes_only_linked_logins_and_only_what_differs():
    crm = CRM()
    done = _run(contact_link.copy_to_logins(crm, crm))
    # u5 is the only linked login; u1 and u4 are not linked yet, so untouched.
    assert crm.updated == [("u5", {"salutationName": "Ms."})]
    assert done[0]["fields"] == {"salutationName": {"from": None, "to": "Ms."}}
    assert done[0]["ok"]


def test_copy_sends_blank_as_none_and_phone_as_the_primary():
    contact = {"id": "c", "name": "X", "firstName": "Ann", "lastName": "", "phoneNumber": "+12165550000"}
    diffs = contact_link.differences({"firstName": "Ann", "lastName": "Old", "phoneNumber": "2165551111"},
                                     contact)
    assert contact_link.copy_payload(diffs, contact) == {"lastName": None, "phoneNumber": "+12165550000"}


def test_the_nightly_pass_links_then_copies(monkeypatch):
    crm = CRM()

    async def factory():
        return crm

    async def log_action(**kw):
        pass

    monkeypatch.setattr("assignments.stamps.system_client", lambda s: crm)
    monkeypatch.setattr("core.admin_client.admin_client_factory", lambda s: factory)
    monkeypatch.setattr("core.action_log.log_action", log_action)
    on = Settings(espo_dry_run=False, espo_api_key="k", user_contact_link=True, user_contact_copy=True)
    summary = _run(contact_link.run_nightly(on))
    assert summary["linked"] == 2 and summary["copied"] == 2
    assert crm.users["u4"]["firstName"] == "Margaret"  # linked, then copied, in one pass
    assert crm.users["u5"]["salutationName"] == "Ms."
    assert crm.users["u1"]["phoneNumber"] == "+12165551212"  # same number, other format: left


def test_copy_on_save_copies_at_once_as_the_administrator(monkeypatch):
    crm, admin, logged = CRM(), CRM(), []
    crm.contacts["c5"]["lastName"] = "Married"

    async def factory():
        return admin

    async def log_action(**kw):
        logged.append(kw)

    _copy_settings(monkeypatch)
    monkeypatch.setattr("assignments.stamps.system_client", lambda s: crm)
    monkeypatch.setattr("core.admin_client.admin_client_factory", lambda s: factory)
    monkeypatch.setattr("core.action_log.log_action", log_action)
    assert _run(contact_link.copy_on_save("c5")) == []
    assert admin.updated == [("u5", {"salutationName": "Ms.", "lastName": "Married"})]
    assert logged[0]["action"] == "Copy from Contact"
    assert logged[0]["details"]["fields"]["lastName"] == {"from": "Linked", "to": "Married"}
    # A Contact no login is linked to: nothing to do.
    assert _run(contact_link.copy_on_save("c1")) == []


def test_copy_on_save_never_fails_the_save(monkeypatch):
    crm = CRM()
    _copy_settings(monkeypatch)
    monkeypatch.setattr("assignments.stamps.system_client", lambda s: crm)
    monkeypatch.setattr("core.admin_client.admin_client_factory", lambda s: None)
    words = _run(contact_link.copy_on_save("c5"))
    assert words and "was not copied" in words[0]

    def broken(s):
        raise RuntimeError("down")

    monkeypatch.setattr("assignments.stamps.system_client", broken)
    assert "was not copied" in _run(contact_link.copy_on_save("c5"))[0]
    get_settings.cache_clear()
    monkeypatch.setenv("USER_CONTACT_COPY", "false")
    get_settings.cache_clear()
    assert _run(contact_link.copy_on_save("c5")) == []


def test_the_mentor_screens_copy_when_they_save_a_name_or_phone(monkeypatch):
    from mentorprofile import service as mp
    from tests.test_mentorprofile import FakeClient

    calls = []

    async def copy_on_save(cid):
        calls.append(cid)
        return ["copy note"]

    monkeypatch.setattr("users.contact_link.copy_on_save", copy_on_save)
    client = FakeClient()
    out = _run(mp.update_own_profile(client, "u1", {"phoneNumber": "(216) 555-1234"}))
    assert calls == ["c1"] and "copy note" in out["warnings"]
    _run(mp.update_own_profile(client, "u1", {"cLinkedInProfile": "https://linkedin.com/in/x"}))
    assert calls == ["c1"]  # not one of the four: no copy


def test_the_edit_form_leaves_the_contacts_fields_alone(monkeypatch):
    _copy_settings(monkeypatch)
    rec = {"id": "u5", "cLinkedContactId": "c5", "cLinkedContactName": "Ann Linked"}
    assert service.contact_owns(rec) == {"id": "c5", "name": "Ann Linked"}
    assert service.contact_owns({"id": "u1"}) is None

    class Users:
        async def get(self, entity, rid, select=None):
            return dict(rec)

        async def update(self, *a):
            raise AssertionError("must not write")

    with pytest.raises(service.Refused) as exc:
        _run(service.update_user(Users(), "u5", {"firstName": "Annie"}, actor_id="u9"))
    assert exc.value.status == 409 and "Change them on the Contact" in exc.value.detail
    monkeypatch.setenv("USER_CONTACT_COPY", "false")
    get_settings.cache_clear()
    assert service.contact_owns(rec) is None


def test_run_now_copies_when_copying_is_on(monkeypatch):
    crm = CRM()

    async def log_action(**kw):
        pass

    monkeypatch.setattr("core.action_log.log_action", log_action)
    with TestClient(_app(monkeypatch, _ADMIN, crm, USER_ADMIN="true", USER_CONTACT_LINK="true",
                         USER_CONTACT_COPY="true")) as c:
        body = c.post("/users/api/contact-links/run").json()
        assert c.get("/users/api/contact-links").json()["copying"] is True
    assert body["linked"] == 2 and body["copied"] == 2 and body["copying"] is True
    assert not any(r.get("differences") for r in body["report"]["rows"])


def test_the_copy_setting_is_on_the_setup_page_and_off_by_default():
    assert Settings().user_contact_copy is False
    assert "user_contact_copy" in {x.key for x in SETTINGS}


def test_copy_on_save_skips_a_link_whose_chain_no_longer_agrees(monkeypatch):
    crm = CRM()
    crm.contacts["c5"]["lastName"] = "Married"
    crm.profiles[2]["cbmEmail"] = "someone.else@bma.test"  # the chain now disagrees

    async def factory():
        raise AssertionError("must not sign in to write")

    _copy_settings(monkeypatch)
    monkeypatch.setattr("assignments.stamps.system_client", lambda s: crm)
    monkeypatch.setattr("core.admin_client.admin_client_factory", lambda s: factory)
    assert _run(contact_link.copy_on_save("c5")) == []


def test_a_hidden_or_blank_value_never_erases_the_logins():
    login = {"firstName": "Ann", "lastName": "Linked", "phoneNumber": "+12165550000"}
    hidden = {"id": "c", "firstName": "Ann", "lastName": "Linked"}  # phone not returned
    assert contact_link.copyable(login, hidden) == []
    blank = {"id": "c", "firstName": "Ann", "lastName": "", "phoneNumber": "+12165550000"}
    assert contact_link.copyable(login, blank) == []


def test_the_course_is_found_and_gives_the_chapters_own_address():
    from courses import render
    from courses.catalog import discover

    course = discover()["user-administration"]
    assert course.applications == ("users",) or list(course.applications) == ["users"]
    sub = render.app_sub("", {}, "https://apps.example.org/")
    assert sub("{{app_url}}/users/") == "https://apps.example.org/users/"
    assert "applications address" in render.app_sub("", {})("{{app_url}}")
    assert "applications address" in render.page_sub("")("{{app_url}}")
