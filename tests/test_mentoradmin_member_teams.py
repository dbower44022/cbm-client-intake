"""Teams chosen before approval (#130, the member registration plan's task 2:
MR4 to MR6, D1 to D3, D6), and the switch off giving today's behaviour."""
from __future__ import annotations

import importlib.util
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from core.espo import EspoError
from forms.info_request import SPEC as INFO_SPEC
from mentoradmin import registration_store, service, views
from mentoradmin.registration_store import MemoryRegistrationStore

ROOT = Path(__file__).resolve().parents[1]
APP_JS = (ROOT / "mentoradmin/frontend/app.js").read_text()
USER = {"userId": "s1", "userName": "staff", "name": "Staff", "isAdmin": False, "token": "t",
        "teams": ["Mentor Administration Team"]}
TEAMS = [{"id": "t1", "name": "Client Administration Team"}, {"id": "t2", "name": "Mentor Team"},
         {"id": "t3", "name": "Partner Management Team"}]
REFUSED = ("This member was not approved. No teams are chosen for them, and a member is never given "
           "the Mentor Team by default. Choose their teams under Permission teams on this record, "
           "then approve again.")


class CRM:
    def __init__(self, kind="Member", status="Provisional", **profile):
        self.profile = {"id": "m1", "name": "Morgan Reyes", "mentorStatus": status, "mentorType": kind,
                        "assignedUserId": None, "assignedUsersIds": [], "contactRecordId": "c1",
                        "cbmEmail": "morgan.reyes@cbmentors.org", "termsAccepted": True,
                        "trainingCompleted": True, **profile}
        self.contact = {"id": "c1", "firstName": "Morgan", "lastName": "Reyes"}
        self.user = None            # an existing login, found by its user name
        self.created, self.updates, self.fail_create = [], [], False

    async def get(self, entity, record_id, select=None):
        return dict({"Contact": self.contact, "User": self.user or {}}.get(entity, self.profile))

    async def update(self, entity, record_id, payload):
        self.updates.append((entity, record_id, payload))
        if entity == "CMentorProfile":
            self.profile.update(payload)
        return {"id": record_id}

    async def create(self, entity, payload):
        if self.fail_create:
            raise EspoError("the CRM refused")
        self.created.append((entity, payload))
        return {"id": "u-new"}

    async def find_one(self, entity, attribute, value, select="id"):
        if entity == "Team":
            return next((t for t in TEAMS if t["name"] == value), None)
        return self.user if entity == "User" else None

    async def list(self, entity, **kw):
        return {"list": [dict(t) for t in TEAMS] if entity == "Team" else []}

    async def metadata(self, key):
        return {}


class Broken:
    def __getattr__(self, name):
        async def fail(*a, **k):
            raise RuntimeError("database away")
        return fail


async def _provision(crm, store):
    return [e async for e in service.provision_mentor_user_steps(
        crm, crm, "m1", team_name="Mentor Team", registration=store)]


@pytest.fixture
def switched_on(monkeypatch):
    monkeypatch.setenv("MEMBER_REGISTRATION", "true")
    get_settings.cache_clear()


# --- the choice, before a sign-in ---------------------------------------------

async def test_a_choice_is_kept_and_read_before_a_sign_in():
    crm, store = CRM(), MemoryRegistrationStore()
    got = await service.set_mentor_teams(crm, crm, "m1", ["t3", "t1", "bogus"], registration=store)
    assert got["chosenTeamIds"] == ["t3", "t1"] and got["previousTeamIds"] == []
    assert crm.updates == [] and store.choices == {"m1": ["t3", "t1"]}
    shown = await service.get_mentor_teams(crm, crm, "m1", registration=store)
    assert shown["assignedTeamIds"] == ["t3", "t1"]
    assert shown["provisioned"] is False and shown["chosenBeforeApproval"] is True


async def test_choosing_none_deletes_the_choice():
    crm, store = CRM(), MemoryRegistrationStore()
    store.choices["m1"] = ["t1"]
    got = await service.set_mentor_teams(crm, crm, "m1", [], registration=store)
    assert store.choices == {} and got["assignedTeamIds"] == [] and got["hasChoice"] is False


async def test_a_mentor_with_no_choice_is_shown_the_mentor_team():
    crm, store = CRM(kind="Mentor"), MemoryRegistrationStore()
    shown = await service.get_mentor_teams(crm, crm, "m1", registration=store)
    assert shown["assignedTeamIds"] == ["t2"] and shown["hasChoice"] is False


async def test_with_a_sign_in_the_crm_users_teams_are_the_record():
    crm, store = CRM(assignedUserId="u1"), MemoryRegistrationStore()
    store.choices["m1"] = ["t1"]
    crm.user = {"id": "u1", "teamsIds": ["t2"], "defaultTeamId": "t2"}
    assert (await service.get_mentor_teams(crm, crm, "m1", registration=store))["assignedTeamIds"] == ["t2"]
    await service.set_mentor_teams(crm, crm, "m1", ["t3"], registration=store)
    assert crm.updates == [("User", "u1", {"teamsIds": ["t3"], "defaultTeamId": "t3"})]


async def test_an_unreadable_store_says_so_and_changes_nothing():
    crm = CRM()
    for call in (service.get_mentor_teams(crm, crm, "m1", registration=Broken()),
                 service.set_mentor_teams(crm, crm, "m1", ["t1"], registration=Broken()),
                 service.update_mentor(crm, "m1", {"mentorStatus": "Approved"}, registration=Broken())):
        with pytest.raises(service.MentorAdminError, match="nothing was changed"):
            await call
    assert crm.updates == []


# --- provisioning -------------------------------------------------------------

async def test_the_sign_in_is_created_on_exactly_the_chosen_teams():
    crm, store = CRM(status="Approved"), MemoryRegistrationStore()
    store.choices["m1"] = ["t3", "t1"]
    events = await _provision(crm, store)
    payload = crm.created[0][1]
    assert payload["teamsIds"] == ["t3", "t1"] and payload["defaultTeamId"] == "t3"
    assert store.choices == {}
    result = events[-1]["result"]
    assert result["fields"] == {"permissionTeams": {
        "from": [], "to": ["Partner Management Team", "Client Administration Team"]}}
    assert "Partner Management Team and Client Administration Team" in events[-2]["message"]


async def test_a_mentor_with_no_choice_still_gets_the_mentor_team():
    crm, store = CRM(kind="Mentor", status="Approved"), MemoryRegistrationStore()
    events = await _provision(crm, store)
    assert crm.created[0][1]["teamsIds"] == ["t2"] and crm.created[0][1]["defaultTeamId"] == "t2"
    assert "fields" not in events[-1]["result"]


async def test_a_member_with_no_choice_is_never_provisioned():
    crm = CRM(status="Approved")
    events = await _provision(crm, MemoryRegistrationStore())
    assert [e["status"] for e in events] == ["error"] and "No teams are chosen" in events[0]["message"]
    assert crm.created == [] and crm.updates == []


async def test_teams_are_never_given_on_a_guess():
    for store in (Broken(), MemoryRegistrationStore()):
        if isinstance(store, MemoryRegistrationStore):
            store.choices["m1"] = ["t1", "gone"]
        crm = CRM(status="Approved")
        events = await _provision(crm, store)
        assert events[-1]["status"] == "error" and crm.created == [] and crm.updates == []


async def test_a_failed_create_keeps_the_choice():
    crm, store = CRM(status="Approved"), MemoryRegistrationStore()
    store.choices["m1"], crm.fail_create = ["t1"], True
    assert (await _provision(crm, store))[-1]["status"] == "error"
    assert store.choices == {"m1": ["t1"]}


def _user_writes(crm):
    return [u[2] for u in crm.updates if u[0] == "User"]


async def test_an_existing_sign_in_keeps_its_teams_and_its_default_team():
    crm, store = CRM(status="Approved"), MemoryRegistrationStore()
    crm.user = {"id": "u9", "teamsIds": ["t2", "tx"], "defaultTeamId": "tx",
                "teamsNames": {"t2": "Mentor Team", "tx": "System Management Team"}}
    store.choices["m1"] = ["t1", "t2"]
    events = await _provision(crm, store)
    assert _user_writes(crm) == [{"teamsIds": ["t2", "tx", "t1"]}]   # no default team written
    assert crm.created == [] and store.choices == {}
    assert events[-1]["result"]["fields"]["permissionTeams"] == {
        "from": ["Mentor Team", "System Management Team"],
        "to": ["Mentor Team", "System Management Team", "Client Administration Team"]}
    assert events[-2]["message"].endswith(
        "It was added to Client Administration Team. It keeps the teams it already had.")


async def test_an_existing_sign_in_with_no_default_team_gets_the_first_chosen():
    crm, store = CRM(status="Approved"), MemoryRegistrationStore()
    crm.user = {"id": "u9", "teamsIds": [], "teamsNames": {}, "defaultTeamId": None}
    store.choices["m1"] = ["t3", "t1"]
    await _provision(crm, store)
    assert _user_writes(crm) == [{"teamsIds": ["t3", "t1"], "defaultTeamId": "t3"}]


async def test_an_existing_sign_in_already_on_the_teams_is_not_written():
    crm, store = CRM(status="Approved"), MemoryRegistrationStore()
    crm.user = {"id": "u9", "teamsIds": ["t1"], "teamsNames": {}, "defaultTeamId": "t1"}
    store.choices["m1"] = ["t1"]
    events = await _provision(crm, store)
    assert _user_writes(crm) == [] and "already on Client Administration Team" in events[-2]["message"]


@pytest.mark.parametrize("answer", ["error", "no teams in it"])
async def test_an_existing_sign_in_whose_teams_cannot_be_read_is_not_touched(answer):
    class Unreadable(CRM):
        async def get(self, entity, record_id, select=None):
            if entity == "User" and answer == "error":
                raise EspoError("403")
            return await super().get(entity, record_id, select)

    crm, store = Unreadable(status="Approved"), MemoryRegistrationStore()
    crm.user, store.choices["m1"] = {"id": "u9"}, ["t1"]
    events = await _provision(crm, store)
    assert events[-1]["status"] == "error" and "its teams were not changed" in events[-1]["message"]
    assert crm.updates == [] and crm.created == [] and store.choices == {"m1": ["t1"]}


def test_teams_added_before_a_failed_link_are_in_the_history(client):
    class LinkFails(CRM):
        async def update(self, entity, record_id, payload):
            if entity == "CMentorProfile" and "assignedUserId" in payload:
                raise EspoError("the CRM refused")
            return await super().update(entity, record_id, payload)

    crm, store = LinkFails(status="Approved"), MemoryRegistrationStore()
    crm.user = {"id": "u9", "teamsIds": ["t2"], "teamsNames": {"t2": "Mentor Team"}, "defaultTeamId": "t2"}
    store.choices["m1"] = ["t1"]
    c, rows = client(crm, on=True, store=store)
    c.post("/mentoradmin/api/mentors/m1/provision")
    assert rows[-1]["outcome"] == "Failed" and store.choices == {"m1": ["t1"]}
    assert rows[-1]["details"]["fields"]["permissionTeams"] == {
        "from": ["Mentor Team"], "to": ["Mentor Team", "Client Administration Team"]}


async def test_a_training_member_gets_the_teams_and_no_google_account(monkeypatch):
    monkeypatch.setenv("TRAINING_MENTORS", "true")
    monkeypatch.setenv("SANDBOX_ADDRESS_DOMAIN", "bma.test")
    get_settings.cache_clear()
    crm, store = CRM(status="Accepted-Provisional", cbmEmail=""), MemoryRegistrationStore()
    crm.contact["emailAddress"] = "morgan.reyes@bma.test"
    store.choices["m1"] = ["t3"]
    async for _ in service.provision_mentor_email_steps(crm, "m1", admin_client=crm, directory=Broken()):
        pass
    assert crm.profile["mentorStatus"] == "Provisional" and crm.profile["cbmEmail"] == "morgan.reyes@bma.test"
    events = [e async for e in service.provision_mentor_user_steps(
        crm, crm, "m1", team_name="Mentor Team", directory=Broken(), create_mailbox=True,
        registration=store)]
    assert crm.created[0][1]["teamsIds"] == ["t3"] and crm.created[0][1]["sendAccessInfo"] is False
    assert events[-2]["message"] == (
        "Created the login morgan.reyes@bma.test in Partner Management Team. No welcome email was "
        "sent, because Morgan Reyes is a training mentor.")


# --- the refusal --------------------------------------------------------------

@pytest.mark.parametrize("status", ["Approved", "Active"])
async def test_a_member_with_no_teams_is_refused_before_any_write(status):
    crm = CRM()
    with pytest.raises(service.MemberTeamsRequired) as err:
        await service.update_mentor(crm, "m1", {"mentorStatus": status, "name": "New"},
                                    registration=MemoryRegistrationStore())
    assert str(err.value) == REFUSED and crm.updates == [] and crm.created == []


async def test_a_type_change_to_member_at_approved_is_refused_too():
    with pytest.raises(service.MemberTeamsRequired):
        await service.update_mentor(CRM(kind="Mentor", status="Approved"), "m1", {"mentorType": "Member"},
                                    registration=MemoryRegistrationStore())


async def test_what_is_not_refused():
    store = MemoryRegistrationStore()
    for crm, changes in (
        (CRM(), {"mentorStatus": "Paused"}),
        (CRM(kind="Mentor"), {"mentorStatus": "Approved"}),
        (CRM(status="Approved"), {"mentorStatusNotes": "x"}),          # already approved
        (CRM(assignedUserId="u1"), {"mentorStatus": "Active"}),       # has a sign-in
    ):
        await service.update_mentor(crm, "m1", changes, registration=store)
        assert ("CMentorProfile", "m1", changes) in crm.updates
    store.choices["m1"] = ["t1"]
    crm = CRM()
    await service.update_mentor(crm, "m1", {"mentorStatus": "Approved"}, registration=store)
    assert crm.profile["mentorStatus"] == "Approved"


# --- the endpoints ------------------------------------------------------------

@pytest.fixture
def client(monkeypatch):
    def make(crm, *, on, store=None):
        monkeypatch.setenv("SESSION_SECRET", "s")
        monkeypatch.setenv("DATABASE_URL", "")
        monkeypatch.setenv("MEMBER_REGISTRATION", "true" if on else "false")
        get_settings.cache_clear()
        rows = []

        async def record(c, **kw):
            rows.append(kw)

        async def admin():
            return crm

        monkeypatch.setattr(registration_store, "_STORE", store)
        monkeypatch.setattr("mentoradmin.router.current_user", lambda request, key=None: USER)
        monkeypatch.setattr("mentoradmin.router.client_for", lambda settings, user: crm)
        monkeypatch.setattr("mentoradmin.router._provision_factory", lambda settings: admin)
        monkeypatch.setattr("mentoradmin.router.action_log.record_action", record)
        return TestClient(create_app([INFO_SPEC])), rows
    return make


def test_the_save_answers_with_the_refusal_and_its_code(client):
    crm = CRM()
    c, rows = client(crm, on=True, store=MemoryRegistrationStore())
    r = c.put("/mentoradmin/api/mentors/m1",
              json={"changes": {"mentorStatus": "Approved"}, "provision": False})
    assert r.status_code == 400 and r.json()["detail"] == REFUSED
    assert r.headers["X-CBM-Refusal"] == "member-teams" and crm.updates == [] and rows == []


def test_choosing_teams_is_recorded_without_values_in_the_stream_note(client):
    store = MemoryRegistrationStore()
    c, rows = client(CRM(), on=True, store=store)
    r = c.put("/mentoradmin/api/mentors/m1/teams", json={"teamIds": ["t1"]})
    assert r.status_code == 200 and r.json()["assignedTeamIds"] == ["t1"]
    assert rows[0]["details"] == {"fields": {"teamsChosenBeforeApproval": {
        "from": [], "to": ["Client Administration Team"]}}}
    assert "Client Administration" not in rows[0]["note"]
    assert c.get("/mentoradmin/api/mentors/m1/teams").json()["assignedTeamIds"] == ["t1"]


def test_the_provision_window_records_the_teams_given(client):
    store, crm = MemoryRegistrationStore(), CRM(status="Approved")
    store.choices["m1"] = ["t3"]
    c, rows = client(crm, on=True, store=store)
    assert "Partner Management Team" in c.post("/mentoradmin/api/mentors/m1/provision").text
    assert crm.created[0][1]["teamsIds"] == ["t3"]
    assert rows[-1]["details"]["fields"] == {"permissionTeams": {"from": [], "to": ["Partner Management Team"]}}
    assert "Partner Management" not in rows[-1]["summary"]


def test_on_without_a_database_nothing_is_guessed(client):
    crm = CRM()
    c, _ = client(crm, on=True)
    assert c.get("/mentoradmin/api/mentors/m1/teams").status_code == 503
    assert c.put("/mentoradmin/api/mentors/m1/teams", json={"teamIds": ["t1"]}).status_code == 400
    assert c.put("/mentoradmin/api/mentors/m1", json={"changes": {"mentorStatus": "Approved"}}).status_code == 400
    assert crm.updates == []


def test_switched_off_everything_is_as_today(client):
    store, crm = MemoryRegistrationStore(), CRM(mentoringWhyInterested="Because")
    store.choices["m1"] = ["t1"]                         # a stored choice is ignored
    store.applications["m1"] = {"submission_id": "s" * 36, "applied_at": datetime.now(timezone.utc)}
    c, _ = client(crm, on=False, store=store)
    assert c.get("/mentoradmin/api/session").json()["memberRegistration"] is False
    assert c.get("/mentoradmin/api/mentors/m1/teams").json() == {
        "teams": TEAMS, "assignedTeamIds": [], "provisioned": False, "available": True}
    r = c.put("/mentoradmin/api/mentors/m1/teams", json={"teamIds": ["t1"]})
    assert r.status_code == 400 and r.json()["detail"] == service.NO_LOGIN_TEAM_MESSAGE
    rec = c.get("/mentoradmin/api/mentors/m1").json()
    assert rec["completeness"]["issues"] == ["ethics agreement not confirmed"] and "appliedToMentor" not in rec
    r = c.put("/mentoradmin/api/mentors/m1", json={"changes": {"mentorStatus": "Approved"}, "provision": False})
    assert r.status_code == 200 and crm.profile["mentorStatus"] == "Approved"
    c.post("/mentoradmin/api/mentors/m1/provision")
    assert crm.created[0][1]["teamsIds"] == ["t2"] and store.choices == {"m1": ["t1"]}


# --- a Member's record --------------------------------------------------------

async def test_completeness_asks_a_member_for_no_ethics_agreement(switched_on):
    member, mentor = CRM(status="Candidate"), CRM(kind="Mentor", status="Candidate")
    assert (await service.check_completeness(member, member.profile))["status"] == "Complete"
    assert (await service.check_completeness(mentor, mentor.profile))["issues"] == [
        "ethics agreement not confirmed"]
    bare = {**member.profile, "termsAccepted": False, "trainingCompleted": False, "contactRecordId": None}
    assert len((await service.check_completeness(member, bare))["issues"]) == 3


FDEFS = {"mentoringWhyInterested": {"type": "wysiwyg"}, "aboutMentor": {"type": "wysiwyg"}}


def _titles(rec):
    return [g["title"] for g in views.build_view(rec, FDEFS, "m1")["groups"]]


def test_a_members_answers_come_first_under_about_this_applicant(switched_on):
    rec = {"mentorType": "Member", "mentoringWhyInterested": "<p>Would like to help with: Ambassador</p>"}
    view = views.build_view(rec, FDEFS, "m1")
    assert _titles(rec)[0] == "About this applicant" and "About them" not in _titles(rec)
    assert view["groups"][0]["items"][0]["value"] == "Would like to help with: Ambassador"
    assert "About this applicant" not in _titles({**rec, "mentorType": "Mentor"})


AGREE = {"ethicsAgreementAccepted": {"type": "bool"}}


def _agreements(kind, terms, **more):
    rec = {"mentorType": kind, "termsAccepted": terms, "ethicsAgreementAccepted": False,
           "mentorCodeAccepted": False, **more}
    items = [i for g in views.build_view(rec, AGREE, "m1")["groups"] for i in g["items"]]
    value = next(i for i in items if i["name"] == "ethicsAgreementAccepted")["value"]
    return value["parts"], value.get("tone")


def test_a_members_agreements_count_the_terms_alone(switched_on):
    assert _agreements("Member", True, ethicsAgreementAcceptanceDateTime="2026-12-01 10:00:00") == (
        ["Terms accepted"], None)
    assert _agreements("Member", False) == (["Terms pending"], "amber")


@pytest.mark.parametrize("kind", ["Mentor", None])
def test_a_mentors_agreements_are_as_today(switched_on, kind):
    assert _agreements(kind, True) == (["Ethics agreement, Mentor code pending"], "amber")
    assert _agreements(kind, True, ethicsAgreementAccepted=True, mentorCodeAccepted=True) == (
        ["All accepted"], None)


def test_a_members_agreements_are_as_today_while_switched_off():
    assert _agreements("Member", True) == (["Ethics agreement, Mentor code pending"], "amber")


def test_the_view_is_unchanged_while_switched_off():
    rec = {"mentorType": "Member", "mentoringWhyInterested": "x",
           "appliedToMentor": {"date": "2026-12-18", "reference": "5f3a9c1e"}}
    assert "About this applicant" not in _titles(rec) and "About them" in _titles(rec)
    assert views.build_view(rec, FDEFS, "m1")["alerts"] == []


def test_applied_to_mentor_shows_on_the_record(client):
    store = MemoryRegistrationStore()
    store.applications["m1"] = {"submission_id": "5f3a9c1e-0000-4000-8000-000000000000",
                                "applied_at": datetime(2026, 12, 18, 15, tzinfo=timezone.utc)}
    c, _ = client(CRM(), on=True, store=store)
    applied = c.get("/mentoradmin/api/mentors/m1").json()["appliedToMentor"]
    assert applied == {"date": "2026-12-18", "reference": "5f3a9c1e"}
    alert = views.build_view({"mentorType": "Member", "appliedToMentor": applied}, FDEFS, "m1")["alerts"][0]
    assert alert["parts"] == ["Applied to mentor on ", {"date": "2026-12-18"}, ", submission 5f3a9c1e"]


# --- the page, the table and the switch ---------------------------------------

def test_the_page_shows_the_refusal_in_a_pop_up_and_keeps_the_button_live():
    refuse = APP_JS[APP_JS.index("function refuseApproval"):APP_JS.index("function showConfirmModal")]
    assert "disabled" not in refuse and "alertdialog" in refuse and "maEditMsg" in refuse
    assert 'e.code === "member-teams"' in APP_JS
    assert "These teams are given when this person is approved." in APP_JS
    # Live while it saves, and given back whatever the answer (#147).
    assert "finally { free(); }" in APP_JS[APP_JS.index("async function doSave"):APP_JS.index("var PROV_ICON")]


def test_the_migration_matches_the_store():
    path = ROOT / "alembic/versions/0074_member_registration.py"
    spec = importlib.util.spec_from_file_location("m0074", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.down_revision == "0073_central_release_notes" and len(mod.revision) <= 32
    text = path.read_text()
    for table in (registration_store.team_choice, registration_store.applied_to_mentor):
        block = text[text.index(f'"{table.name}",\n'):].split("op.create_table")[0]
        assert re.findall(r'sa\.Column\("(\w+)"', block) == [c.name for c in table.columns]


def test_the_store_is_answered_only_while_switched_on(monkeypatch):
    monkeypatch.setattr(registration_store, "_STORE", None)
    on = get_settings().model_copy(update={
        "member_registration": True, "database_url": "postgresql://u:p@localhost/x"})
    assert registration_store.for_request(on.model_copy(update={"member_registration": False})) is None
    first = registration_store.for_request(on)
    assert isinstance(first, registration_store.RegistrationStore) and registration_store.for_request(on) is first


@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="set TEST_DATABASE_URL to run")
async def test_the_store_on_postgres():
    store = registration_store.RegistrationStore(os.environ["TEST_DATABASE_URL"])
    mid = uuid.uuid4().hex[:17]
    assert await store.team_choice(mid) == [] and await store.applied(mid) is None
    await store.save_team_choice(mid, ["b", "a"], "Staff")
    await store.save_team_choice(mid, ["c", "a"], "Staff")
    assert await store.team_choice(mid) == ["c", "a"]
    await store.delete_team_choice(mid)
    assert await store.team_choice(mid) == []
