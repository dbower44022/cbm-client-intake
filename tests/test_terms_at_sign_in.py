"""The terms at sign-in (#177, task 3): who is asked, what is refused, what is
never refused, and what accepting writes. ``core/terms.py`` is the one rule."""

from __future__ import annotations

import asyncio
import inspect
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from assignments import auth
from core import action_log, terms
from core.app import create_app
from core.config import Settings, get_settings
from core.espo import EspoError
from forms import info_request

ROOT = Path(__file__).resolve().parent.parent
F = terms.FIELD
ON = dict.fromkeys(terms.CONTACT_CONSENTS, True)
USER = {"userId": "u-1", "userName": "maya.owes", "name": "Maya Osei", "token": "t", "isAdmin": False,
        "teams": ["Mentor Team"], "roles": []}


# --- D2: who counts as accepted ------------------------------------------------------------

CASES = [
    # No date anywhere.
    ({}, None, "", False, "", False),                                          # no Contact
    ({}, {}, "", False, "", False),                                            # nothing ticked
    ({}, {**ON, "cCodeOfConductAccepted": False}, "", False, "", False),       # one tick missing
    ({}, {**ON, "cPrivacyPolicyAccepted": None}, "", False, "", False),
    ({}, ON, "", True, "", False),                                             # existing ticks are trusted (TS1)
    ({}, ON, "2026-12-15", False, "", True),                                   # but not after a change
    ({}, {}, "2026-12-15", False, "", False),                                  # a first time, whatever changed
    # A date.
    ({F: "2026-03-15"}, None, "", True, "2026-03-15", False),                  # an administrator with no Contact
    ({}, {F: "2026-03-15"}, "", True, "2026-03-15", False),                    # a registration form's
    ({F: "2026-03-15"}, {F: "2026-12-20"}, "2026-12-15", True, "2026-12-20", False),   # the later of the two
    ({F: "2026-12-20"}, {F: "2026-03-15"}, "2026-12-15", True, "2026-12-20", False),
    ({F: "2026-12-15"}, None, "2026-12-15", True, "2026-12-15", False),        # the same day counts
    ({F: "2026-12-14"}, ON, "2026-12-15", False, "2026-12-14", True),          # the day before does not
]


@pytest.mark.parametrize("user, contact, changed, accepted, on, again", CASES)
def test_who_counts_as_accepted(user, contact, changed, accepted, on, again):
    assert terms.standing(user, contact, changed) == terms.Standing(accepted, on, again)


def test_a_change_still_to_come_asks_nobody():
    assert terms.changed_on(SimpleNamespace(terms_changed_on="2999-01-01")) == ""
    assert terms.changed_on(SimpleNamespace(terms_changed_on="2026-12-15")) == "2026-12-15"
    today = terms.day_of(None)
    assert terms.changed_on(SimpleNamespace(terms_changed_on=today)) == today


# --- a CRM -----------------------------------------------------------------------------------

class Crm:
    """One person. ``refuse`` names the record types whose writes fail."""

    def __init__(self, user=None, contact=None, profile=True):
        self.rows = {"User": {"u-1": {"id": "u-1", "userName": "maya@rivertown.example", F: user}}, "CMentorProfile": {}, "Contact": {}}
        if contact is not None:
            self.rows["Contact"]["c-1"] = {"id": "c-1", **contact}
        if profile:
            self.rows["CMentorProfile"]["p-1"] = {
                "id": "p-1", "name": "Maya Osei", "mentorStatus": "Active", "assignedUsersIds": ["u-1"],
                "cbmEmail": "Maya@rivertown.example",
                "contactRecordId": "c-1" if contact is not None else None, "termsAccepted": True}
        self.fields = {"User": {F: {"type": "date"}}, "Contact": {F: {"type": "date"}}}
        self.account = "admin"              # the provisioning account's own type
        self.refuse, self.writes, self.down, self.slow, self.drops = set(), [], False, 0, False

    async def _ready(self):
        await asyncio.sleep(self.slow)
        if self.down:
            raise EspoError("the CRM is not answering: HTTP 503")

    async def app_user(self):
        await self._ready()
        return {"user": {"type": self.account}}

    async def metadata(self, key):
        await self._ready()
        return self.fields.get(key.split(".")[1], {})

    async def get(self, entity, record_id, select=None):
        await self._ready()
        if record_id not in self.rows[entity]:
            raise EspoError(f"get {entity} failed: HTTP 404")
        return dict(self.rows[entity][record_id])

    async def list(self, entity, **kw):
        await self._ready()
        return {"list": list(self.rows[entity].values())}

    async def update(self, entity, record_id, payload):
        await self._ready()
        if entity in self.refuse:
            raise EspoError(f"update {entity} failed: HTTP 403")
        self.writes.append((entity, payload))
        if not self.drops:
            self.rows[entity][record_id].update(payload)


@pytest.fixture
def world(monkeypatch):
    """The application with the page on, over :class:`Crm`, and a request
    that counts the work it does."""
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    monkeypatch.setenv("TERMS_AT_SIGN_IN", "true")
    monkeypatch.setenv("TERMS_CHANGED_ON", "")
    get_settings.cache_clear()
    terms._accepted_here.clear()
    terms._ask_again.clear()
    w = SimpleNamespace(crm=Crm(contact={}), work=[], log=[], settings=get_settings())

    async def factory():
        if isinstance(w.crm, Exception):
            raise w.crm
        return w.crm
    monkeypatch.setattr(terms, "_admin", lambda settings: factory)
    monkeypatch.setattr(terms, "_records_client", lambda settings: w.crm)

    async def authenticate(settings, username, password, **kw):
        return {**USER, "userName": username}

    async def refresh(settings, user):
        return await terms.at_refresh(settings, dict(user))

    async def record_action(client, **kw):
        w.log.append(kw)

    async def birthdays(settings, user):
        return {"others": ["someone"]}
    monkeypatch.setattr("portal.router.authenticate", authenticate)
    monkeypatch.setattr("portal.router.refresh_membership", refresh)
    monkeypatch.setattr("portal.router.birthday_check.greetings_for", birthdays)
    monkeypatch.setattr(action_log, "record_action", record_action)
    app = create_app([info_request.SPEC])

    async def work(request: Request):
        w.work.append(request.method)
        return {"done": True}
    app.add_api_route("/testonly/api/work", work, methods=["GET", "POST"])
    with TestClient(app, follow_redirects=False) as client:
        w.c = client
        w.sign_in = lambda: client.post("/api/portal/login", json={"username": "maya.owes", "password": "x"})
        w.try_it = lambda: client.post("/testonly/api/work").status_code
        w.read = lambda quick=False: client.get("/api/portal/terms" + ("?quick=1" if quick else "")).json()
        w.accept = lambda agreed=True, user="u-1": client.post(
            "/api/portal/terms/accept", json={"agreed": agreed, "userId": user})
        yield w
    terms._accepted_here.clear()
    get_settings.cache_clear()


# --- refused, and nothing done -----------------------------------------------------------------

def test_a_person_who_owes_the_terms_is_refused_before_any_work(world):
    r = world.sign_in()
    assert r.status_code == 200 and r.headers[terms.HEADER] == "required"
    assert r.json()["birthdays"] is None                     # other members' names
    for verb in ("get", "post"):
        r = getattr(world.c, verb)("/testonly/api/work")
        assert r.status_code == 409 and r.json()["reason"] == "terms_required"
        assert "Nothing was done" in r.json()["detail"] and r.headers[terms.HEADER] == "required"
    assert world.work == []
    r = world.c.get("/reporting/open")                        # a staff address that is not /api/
    assert r.status_code == 303 and r.headers["location"] == "/"


def test_a_person_who_accepted_is_not(world):
    world.crm = Crm(user="2026-12-20", contact={})
    r = world.sign_in()
    assert r.headers[terms.HEADER] == "clear" and world.try_it() == 200
    assert r.json()["birthdays"] and world.read() == {"required": False}


def test_an_administrator_with_no_profile_is_asked_and_has_nowhere_else_to_be_asked_from(world):
    world.crm = Crm(profile=False)
    world.sign_in()
    assert world.try_it() == 409
    assert world.accept().status_code == 200 and world.try_it() == 200
    assert world.crm.writes == [("User", {F: terms.day_of(world.settings)})]


def test_a_page_opened_for_someone_else_is_told_that_first(world):
    world.settings.signin_guard = True
    world.sign_in()
    r = world.c.get("/testonly/api/work", headers={"X-CBM-As-User": "u-2"})
    assert r.json()["reason"] == "signed_in_elsewhere"


# --- D3: an open session is never interrupted ------------------------------------------------

def test_a_session_from_before_the_switch_is_left_alone_until_the_next_sign_in(world):
    world.settings.terms_at_sign_in = False
    r = world.sign_in()
    assert terms.HEADER not in r.headers
    world.settings.terms_at_sign_in = True
    assert world.try_it() == 200
    assert world.c.get("/api/portal/session").status_code == 200 and world.try_it() == 200
    world.sign_in()
    assert world.try_it() == 409


def test_a_change_of_the_terms_waits_for_the_next_sign_in(world):
    world.crm = Crm(user="2026-03-15")
    world.sign_in()
    world.settings.terms_changed_on = "2026-12-15"
    world.c.get("/api/portal/session")
    assert world.try_it() == 200
    world.sign_in()
    assert world.try_it() == 409 and world.read()["changedOn"] == "2026-12-15"


# --- D4: a fault lets the person in, and it is asked again later -------------------------------

def _broken(name):
    crm = Crm(contact={})
    if name == "down":
        crm.down = True
    elif name == "slow":
        crm.slow = 1
    elif name == "no field":
        crm.fields["User"] = {}
    elif name == "no field on the Contact":
        crm.fields["Contact"] = {}
    elif name == "read-only field":
        crm.fields["User"] = {F: {"type": "date", "readOnly": True}}
    elif name == "the account cannot write":
        crm.account = "regular"
    elif name == "the account cannot sign in":
        return auth.AuthError("Service account credentials were rejected.")
    elif name == "the person is not there":
        crm.rows["User"].clear()
    return crm


@pytest.mark.parametrize("fault", ["down", "slow", "no field", "no field on the Contact", "read-only field", "the account cannot sign in",
                                   "the account cannot write",
                                   "the person is not there"])
def test_a_fault_lets_the_person_in_and_asks_again_at_the_next_re_read(world, monkeypatch, fault):
    patience = terms.CHECK_SECONDS
    monkeypatch.setattr(terms, "CHECK_SECONDS", 0.05)
    world.settings.membership_refresh_seconds = 0
    world.crm = _broken(fault)
    assert world.sign_in().status_code == 200
    assert world.try_it() == 200
    world.c.get("/api/portal/session")                        # still broken: still in
    assert world.try_it() == 200
    world.crm = Crm(contact={})                               # the CRM answers again
    monkeypatch.setattr(terms, "CHECK_SECONDS", patience)     # a busy computer is not a slow CRM
    world.c.get("/api/portal/session")
    assert world.try_it() == 409


def test_a_wrong_password_is_tried_once_not_at_every_page(world, monkeypatch):
    """Every failed sign-in counts toward the CRM blocking the application's address."""
    tries, clock = [], [1000.0]
    world.settings.membership_refresh_seconds = 900
    monkeypatch.setattr(terms.time, "monotonic", lambda: clock[0])

    async def factory():
        tries.append(world.settings.espo_provision_password)
        if tries[-1] != "right":
            raise auth.AuthError("Service account credentials were rejected.")
        return world.crm
    monkeypatch.setattr(terms, "_admin", lambda settings: factory)

    def open_pages():
        for _ in range(5):
            world.c.get("/api/portal/session")
            world.c.get("/api/portal/me")
    world.sign_in()
    open_pages()
    world.c.post("/api/portal/login", json={"username": "someone.else", "password": "x"})
    assert asyncio.run(terms.for_staff(terms.everyone(world.settings))) is None
    assert len(tries) == 1 and world.try_it() == 200
    clock[0] += 901
    open_pages()
    assert len(tries) == 2 and world.try_it() == 200
    world.settings.espo_provision_password = "right"          # corrected in System Settings
    asyncio.run(terms._signed_in_admin(world.settings))       # tried at once
    clock[0] += 901
    open_pages()
    assert world.try_it() == 409


def test_a_person_the_crm_cannot_answer_for_does_not_stop_the_check_for_others(world):
    world.settings.membership_refresh_seconds = 900
    world.crm = _broken("the person is not there")
    world.sign_in()
    world.crm.rows["User"]["u-2"] = {"id": "u-2", "userName": "b", F: None}
    other = {"userId": "u-2", "userName": "b"}
    assert asyncio.run(terms.check(world.settings, other))["state"] == terms.OWED


def test_a_fault_while_the_page_is_open_lets_the_person_in_on_a_reload(world):
    world.sign_in()
    world.crm = _broken("the account cannot sign in")
    assert world.read() == {"required": False} and world.try_it() == 200


def test_membership_is_re_read_with_the_answer_asked_again(monkeypatch):
    """The real ``refresh_membership`` carries the answer, and only an unknown
    one is asked again."""
    class Client:
        @classmethod
        def for_user_token(cls, *a, **k):
            return cls()

        async def get(self, *a, **k):
            return {"type": "regular"}
    asked = []

    async def check(settings, user):
        asked.append(user["userId"])
        return {"state": terms.OWED}
    monkeypatch.setattr(auth, "EspoClient", Client)
    monkeypatch.setattr(terms, "check", check)
    monkeypatch.setattr(terms, "active", lambda *a: True)
    for state, after in ((None, None), ("ok", "ok"), ("owed", "owed"), ("unknown", "owed")):
        user = {**USER, **({"terms": {"state": state}} if state else {})}
        got = asyncio.run(auth.refresh_membership(Settings(), user))
        assert terms.state_of(got) == (after or "")
    assert asked == ["u-1"]


# --- the switch ------------------------------------------------------------------------------

def test_off_every_answer_is_as_it_was(world):
    world.settings.terms_at_sign_in = False
    login = world.sign_in()
    session, me = world.c.get("/api/portal/session"), world.c.get("/api/portal/me")
    for r in (login, session, me, world.c.post("/testonly/api/work")):
        assert r.status_code == 200 and terms.HEADER not in r.headers and "terms" not in r.text
    assert world.read() == {"required": False} and world.accept().json() == {"status": "ok"}
    assert world.crm.writes == [] and world.log == []
    request = SimpleNamespace(session={})                     # the cookie gains nothing
    auth.set_session(request, USER)
    assert set(request.session[auth.SESSION_KEY]) == {*auth._SESSION_FIELDS, "refreshedAt"}


def test_turning_it_off_lets_everyone_through_at_once(world):
    world.sign_in()
    assert world.try_it() == 409
    world.settings.terms_at_sign_in = False
    assert world.try_it() == 200
    assert world.read(quick=True) == {"required": False} and world.accept().status_code == 200
    assert world.crm.writes == []                             # an acceptance nobody is asked for is not recorded


def test_without_an_account_to_record_it_nobody_is_asked(world, monkeypatch):
    monkeypatch.setattr(terms, "_admin", lambda settings: None)
    assert terms.HEADER not in world.sign_in().headers and world.try_it() == 200


def test_it_can_be_switched_on_for_one_person_first(world, monkeypatch):
    world.settings.terms_at_sign_in = False
    monkeypatch.setattr("core.settings_store.feature_enabled_for",
                        lambda key, user, settings: (user or {}).get("userName") == "maya.owes")
    world.sign_in()
    assert world.try_it() == 409


# --- D7: what accepting writes -----------------------------------------------------------------

def test_accepting_writes_the_three_records_and_one_row(world):
    world.crm = Crm(user="2026-03-15", contact={F: "2026-03-15", "cTermsOfUseAccepted": True})
    world.settings.terms_changed_on = "2026-12-15"
    world.sign_in()
    shown = world.read()
    assert shown["required"] and shown["documents"] == {
        "conduct": world.settings.policy_mentor_ethics_url, "terms": world.settings.policy_terms_url,
        "privacy": world.settings.policy_privacy_url}
    assert world.accept(agreed=False).status_code == 400 and world.crm.writes == []
    assert world.accept().json() == {"status": "ok"}
    today = terms.day_of(world.settings)
    assert world.crm.writes == [
        ("User", {F: today}),
        ("CMentorProfile", {"mentorCodeAccepted": True, "ethicsAgreementAccepted": True}),
        ("Contact", {"cPrivacyPolicyAccepted": True, "cCodeOfConductAccepted": True, F: today})]
    row, = world.log
    assert (row["parent_type"], row["parent_id"], row["actor_id"]) == ("CMentorProfile", "p-1", "u-1")
    assert row["action"] == "Terms Accepted" and "notWritten" not in row["details"]
    assert row["details"]["fields"] == {
        F: {"from": "2026-03-15", "to": today},
        **{n: {"from": None, "to": True} for n in ("mentorCodeAccepted", "ethicsAgreementAccepted",
                                                   "cPrivacyPolicyAccepted", "cCodeOfConductAccepted")}}
    assert row["details"]["contactDate"] == {"from": "2026-03-15", "to": today}
    assert world.try_it() == 200
    world.accept()                                            # a second press records nothing more
    assert len(world.log) == 1


@pytest.mark.parametrize("fault", ["refused", "dropped", "down", "account"])
def test_when_the_date_is_not_stored_the_person_is_told_and_stays(world, fault):
    world.sign_in()
    if fault == "refused":
        world.crm.refuse = {"User"}
    elif fault == "dropped":                                  # HTTP 200 and nothing stored
        world.crm.drops = True
    elif fault == "down":
        world.crm.down = True
    else:
        world.crm = EspoError("the account cannot sign in")
    r = world.accept()
    assert r.status_code == 502 and "could not be recorded" in r.json()["detail"]
    assert world.try_it() == 409 and world.log == []


def test_an_administrator_who_cannot_be_recorded_reaches_system_settings_and_nothing_else(world, monkeypatch):
    """The switch can always be reached (the coordinator's ruling 01-01-27)."""
    async def authenticate(settings, username, password, **kw):
        return {**USER, "isAdmin": username == "admin", "userName": username}
    monkeypatch.setattr("portal.router.authenticate", authenticate)

    async def work():
        return {"done": True}
    for path in ("/setup/api/testonly", "/setupx/api/testonly"):
        world.c.app.add_api_route(path, work, methods=["GET"])

    def get(path):
        r = world.c.get(path)
        return r.status_code, r.headers.get(terms.HEADER)
    world.crm.refuse = {"User"}
    world.c.post("/api/portal/login", json={"username": "admin", "password": "x"})
    assert get("/setup/api/testonly") == (409, "required")    # not before they have tried
    r = world.accept()
    assert r.status_code == 502 and r.json()["settingsOnly"] and "open System Settings" in r.json()["detail"]
    assert get("/setup/api/testonly") == (200, "settings")
    for path in ("/testonly/api/work", "/setupx/api/testonly", "/users/api/users", "/mentoradmin/api/mentors",
                 "/api/setup/mailing/connect", "/api/portal/home/needs", "/api/help/state"):
        assert get(path) == (409, "settings"), path
    assert world.c.get("/reporting/open").status_code == 303
    assert world.read()["settingsOnly"] is True and get("/setup/api/testonly")[0] == 200    # kept on a reload
    world.crm.refuse = set()
    assert world.accept().status_code == 200 and get("/testonly/api/work") == (200, "clear")
    # Nobody but an administrator.
    world.crm = Crm(contact={})
    world.crm.refuse = {"User"}
    world.sign_in()
    r = world.accept()
    assert r.status_code == 502 and not r.json()["settingsOnly"] and r.json()["detail"].endswith("tell an administrator.")
    assert get("/setup/api/testonly") == (409, "required")


@pytest.mark.parametrize("refuse, failed", [({"Contact"}, ["Contact"]), ({"CMentorProfile"}, ["CMentorProfile"]),
                                            ({"Contact", "CMentorProfile"}, ["CMentorProfile", "Contact"])])
def test_their_other_records_failing_never_stops_them_nor_asks_again(world, refuse, failed):
    world.sign_in()
    world.crm.refuse = refuse
    assert world.accept().status_code == 200 and world.try_it() == 200
    world.c.get("/api/portal/session")
    assert world.try_it() == 200 and world.read() == {"required": False}
    assert world.log[0]["details"]["notWritten"] == failed
    world.sign_in()                                           # nor at the next sign-in
    assert world.try_it() == 200


def test_a_crm_that_loses_the_contact_s_date_still_takes_the_consents(world):
    world.sign_in()
    world.crm.fields["Contact"] = {}
    world.accept()
    assert dict(world.crm.writes)["Contact"] == ON


def test_an_answer_already_on_its_way_cannot_ask_again(world):
    """Every answer sends the signed cookie again, so one that started before
    the acceptance puts the old session back after it."""
    world.sign_in()
    stale = dict(world.c.cookies)
    world.accept()
    world.c.cookies.clear()
    world.c.cookies.update(stale)
    assert world.try_it() == 200
    terms._accepted_here.clear()                              # another process, or after a restart
    world.c.cookies.clear()
    world.c.cookies.update(stale)
    assert world.try_it() == 409 and world.read() == {"required": False} and world.try_it() == 200


def _on_joes_profile(contact):
    """Maya's sign-in sits in the Assigned Users of Joe's profile, and she has none."""
    crm = Crm(contact=contact)
    crm.rows["CMentorProfile"]["p-1"].update(name="Joe Park", cbmEmail="joe@rivertown.example",
                                             assignedUsersIds=["u-joe", "u-1"])
    crm.rows["User"]["u-joe"] = {"id": "u-joe", "userName": "joe@rivertown.example", F: None}
    return crm


def test_one_person_s_acceptance_is_never_another_s(world):
    world.crm = _on_joes_profile({**ON, F: "2026-12-20"})
    world.sign_in()
    assert world.try_it() == 409                              # Joe accepted, Maya has not
    joe = {"userId": "u-joe", "userName": "joe@rivertown.example"}
    assert asyncio.run(terms.check(world.settings, joe)) == {"state": terms.OK}

    world.crm = _on_joes_profile({})
    world.sign_in()
    world.accept()                                            # Maya accepts: nothing of Joe's is written
    assert [entity for entity, _ in world.crm.writes] == ["User"] and world.try_it() == 200
    assert world.log[0]["parent_id"] == ""
    assert asyncio.run(terms.check(world.settings, joe))["state"] == terms.OWED


def test_somebody_whose_two_addresses_differ_is_asked_once(world):
    world.crm = Crm(contact={**ON, F: "2026-12-20"})
    world.crm.rows["CMentorProfile"]["p-1"]["cbmEmail"] = "m.osei@rivertown.example"
    world.sign_in()
    assert world.try_it() == 409
    world.accept()
    world.sign_in()
    assert world.try_it() == 200 and len(world.crm.writes) == 1


def test_it_is_never_accepted_for_someone_else(world):
    world.sign_in()
    r = world.accept(user="u-2")
    assert r.status_code == 409 and "nothing was accepted" in r.json()["detail"] and world.crm.writes == []
    world.c.cookies.clear()
    assert world.accept().status_code == 401 and world.c.get("/api/portal/terms").status_code == 401
    # One way in, the person's own press: no script, job or screen accepts (D8).
    callers = [p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.py")
               if ".venv" not in p.parts and "tests" not in p.parts
               and re.search(r"\bterms\.accept\(", p.read_text(encoding="utf-8"))]
    assert callers == ["portal/terms_router.py"]


# --- one way in --------------------------------------------------------------------------------

def test_only_the_portal_signs_anyone_in():
    """A second way in would have to ask too."""
    ways = [p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.py")
            if ".venv" not in p.parts and "tests" not in p.parts and "scripts" not in p.parts
            and re.search(r"await (staff_)?(auth\.)?authenticate\(\s*(get_)?settings", p.read_text(encoding="utf-8"))]
    assert ways == ["portal/router.py"]
    login = inspect.getsource(__import__("portal.router", fromlist=["login"]).login)
    assert login.index("terms.at_sign_in(") < login.index("set_session(")


# --- D9 and System Settings --------------------------------------------------------------------

def _settings(**kw):
    return Settings(**{"organization_name": "Rivertown Business Mentors", **kw})


OWN = {"policy_mentor_ethics_url": "https://rivertown.example/ethics", "policy_terms_url": "https://rivertown.example/t",
       "policy_client_conduct_url": "https://rivertown.example/c", "policy_privacy_url": "https://rivertown.example/p"}


def test_a_chapter_sets_its_own_documents_first():
    assert terms.documents_to_set(Settings()) == []           # Cleveland's own
    assert len(terms.documents_to_set(_settings())) == 4
    assert terms.documents_to_set(_settings(**OWN)) == []
    assert terms.documents_to_set(_settings(**{**OWN, "policy_terms_url": " "})) == ["Terms of use URL"]
    why = terms.switch_refusal("terms_at_sign_in", "true", _settings(**{**OWN, "policy_privacy_url": ""}))
    assert "Privacy policy URL" in why and "Terms of use URL" not in why and "under Policies" in why
    for key, value, settings in (("terms_at_sign_in", "false", _settings()), ("signin_guard", "true", _settings()),
                                 ("terms_at_sign_in", "true", _settings(**OWN)), ("terms_at_sign_in", None, _settings())):
        assert terms.switch_refusal(key, value, settings) is None


def test_the_refusal_is_in_the_save_path():
    from fastapi import HTTPException

    from setup.router import _refuse_if_guarded
    with pytest.raises(HTTPException) as refused:
        _refuse_if_guarded("terms_at_sign_in", "true", _settings())
    assert refused.value.status_code == 409 and "cannot be switched on yet" in refused.value.detail


def test_switched_on_by_the_deployment_without_documents_it_stays_off():
    creds = {"espo_dry_run": False, "espo_provision_username": "a", "espo_provision_password": "b"}
    assert not terms.active(_settings(terms_at_sign_in=True, **creds))
    assert terms.active(_settings(terms_at_sign_in=True, **creds, **OWN))
    assert not terms.active(_settings(terms_at_sign_in=True, espo_dry_run=False, **OWN))
    # An address that is no address: the page is off, and no request fails.
    assert not terms.active(_settings(terms_at_sign_in=True, **creds, **{**OWN, "policy_terms_url": "http://[bad"}))


@pytest.mark.parametrize("value, ok", [("", True), ("2026-12-15", True), ("12/15/2026", False), ("2026-02-30", False),
                                       ("2999-01-01", False)])
def test_the_day_the_terms_changed_is_checked_where_it_is_typed(value, ok):
    from core.settings_store import SettingsError, validate_value
    if ok:
        validate_value("terms_changed_on", value)
    else:
        with pytest.raises(SettingsError):
            validate_value("terms_changed_on", value)


async def test_readiness_says_what_is_missing(monkeypatch):
    from setup import readiness

    async def snapshot(settings):
        return {"entities": {"User", "Contact"}, "fields": {"User": set(), "Contact": {F}}}
    monkeypatch.setattr(readiness, "_crm_snapshot", snapshot)
    payload = await readiness.readiness_payload(_settings(terms_at_sign_in=True, **{**OWN, "policy_terms_url": ""}))
    card = next(f for f in payload["features"] if f["key"] == "terms_at_sign_in")
    unmet = {c["label"]: c["detail"] for c in card["checks"] if c["ok"] is False}
    assert card["status"] == "blocked" and set(unmet) == {
        "espo_provision_username", "espo_provision_password", f"User.{F}", "this chapter's own documents"}
    assert unmet["this chapter's own documents"] == "not set: Terms of use URL"


# --- the page's script ---------------------------------------------------------------------------

def test_the_page_says_the_forms_words_and_is_loaded_by_busy_js_alone():
    script = (ROOT / "frontend/shared/terms.js").read_text(encoding="utf-8")
    form = (ROOT / "forms/member/frontend/index.html").read_text(encoding="utf-8")
    words = "I have read and agree to the Code of Conduct, Terms of Use, and Privacy Policy."
    assert words in form
    said = "".join(re.findall(r'"([^"]*)"', script[script.index("[document.createTextNode("):script.index("label.appendChild(box)")])
                   ).replace("span", "")
    assert said.startswith(words)
    assert ".disabled" not in script
    for page in ROOT.glob("*/frontend/**/*.html"):
        assert "terms.js" not in page.read_text(encoding="utf-8"), page
    assert json.loads((ROOT / "tests/fixtures/setup_payload_before_integrations.json").read_text())
