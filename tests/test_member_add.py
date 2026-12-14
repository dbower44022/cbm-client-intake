"""Mentor Administration's Add a member (#102 decision C, plan phase 2),
the Contact type that follows a profile's type, and ruling 137."""
from __future__ import annotations

import itertools

import pytest
from fastapi.testclient import TestClient

from core.config import get_settings
from mentoradmin import service


@pytest.fixture(autouse=True)
def _fresh_settings():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class Crm:
    """An in-memory CRM: find_one, create, get, update."""

    def __init__(self):
        self.rows: dict[str, dict[str, dict]] = {}
        self.created: list[tuple[str, dict]] = []
        self.updated: list[tuple[str, str, dict]] = []
        self._ids = itertools.count(1)

    def add(self, entity, **row):
        row.setdefault("id", f"{entity[:2].lower()}{next(self._ids)}")
        self.rows.setdefault(entity, {})[row["id"]] = row
        return row

    async def find_one(self, entity, attribute, value, select=None):
        for row in self.rows.get(entity, {}).values():
            if (row.get(attribute) or "") == value:
                return dict(row)
        return None

    async def create(self, entity, payload):
        row = self.add(entity, **dict(payload))
        self.created.append((entity, dict(payload)))
        return dict(row)

    async def get(self, entity, record_id, select=None):
        return dict(self.rows[entity][record_id])

    async def update(self, entity, record_id, payload):
        self.updated.append((entity, record_id, dict(payload)))
        self.rows[entity][record_id].update(payload)
        return dict(self.rows[entity][record_id])


def _raw(**kw):
    base = {"firstName": "Angela", "lastName": "Fournier",
            "emailAddress": "Angela@Home.example", "phoneNumber": "216 555 0100"}
    base.update(kw)
    return base


@pytest.mark.asyncio
async def test_a_new_person_gets_a_member_contact_and_a_member_profile():
    crm = Crm()
    out = await service.add_member(crm, _raw())
    assert out["contact"] == "created"
    contact = crm.rows["Contact"][out["contactId"]]
    assert contact["cContactType"] == ["Member"]
    assert contact["emailAddress"] == "angela@home.example"
    assert contact["phoneNumber"] == "+12165550100"
    profile = crm.rows["CMentorProfile"][out["id"]]
    assert profile["mentorType"] == "Member"
    assert profile["mentorStatus"] == "Accepted-Provisional"
    assert profile["contactRecordId"] == out["contactId"]
    assert profile["name"] == "Angela Fournier"
    assert out["fields"]["mentorType"] == {"from": None, "to": "Member"}


@pytest.mark.asyncio
async def test_a_known_contact_is_reused_filled_and_gains_member():
    crm = Crm()
    c = crm.add("Contact", emailAddress="angela@home.example", firstName="Angela",
                lastName="", cContactType=["Prospect", "Client"])
    out = await service.add_member(crm, _raw(mentorStatus="Active"))
    assert out["contact"] == "matched" and out["contactId"] == c["id"]
    row = crm.rows["Contact"][c["id"]]
    # Member appended, Prospect removed (ruling 137), Client kept.
    assert row["cContactType"] == ["Client", "Member"]
    assert row["lastName"] == "Fournier"          # blank filled
    assert crm.rows["CMentorProfile"][out["id"]]["mentorStatus"] == "Active"


@pytest.mark.asyncio
async def test_an_address_with_a_profile_is_stopped_before_any_write():
    crm = Crm()
    c = crm.add("Contact", emailAddress="angela@home.example")
    crm.add("CMentorProfile", id="mp9", name="Angela Fournier", contactRecordId=c["id"])
    with pytest.raises(service.MemberExists) as exc:
        await service.add_member(crm, _raw())
    assert exc.value.profile_id == "mp9"
    assert crm.created == [] and crm.updated == []


@pytest.mark.asyncio
async def test_a_cbm_email_of_a_profile_is_stopped():
    crm = Crm()
    crm.add("CMentorProfile", id="mp8", name="Someone", cbmEmail="someone@home.example")
    with pytest.raises(service.MemberExists):
        await service.add_member(crm, _raw(emailAddress="someone@home.example"))


@pytest.mark.parametrize("raw, words", [
    (_raw(firstName=""), "a first name"),
    (_raw(lastName="", emailAddress=""), "a last name and a personal email address"),
    (_raw(emailAddress="not-an-address"), "is not an email address"),
    (_raw(emailAddress="angela@cbmentors.org"), "own email address"),
    (_raw(mentorStatus="Approved"), "starts at"),
])
@pytest.mark.asyncio
async def test_inputs_are_refused_in_words(raw, words):
    crm = Crm()
    with pytest.raises(service.MentorAdminError) as exc:
        await service.add_member(crm, raw)
    assert words in str(exc.value)
    assert crm.created == []


@pytest.mark.asyncio
async def test_an_unusable_phone_is_left_out_with_a_warning():
    crm = Crm()
    out = await service.add_member(crm, _raw(phoneNumber="12"))
    assert "phoneNumber" not in crm.rows["Contact"][out["contactId"]]
    assert out["warnings"] and "12" in out["warnings"][0]


# --- the Contact's type follows the profile's type ------------------------------------

@pytest.mark.parametrize("before, after, stored, expected", [
    ("Mentor", "Member", ["Mentor", "Client"], ["Client", "Member"]),
    ("Member", "Mentor", ["Member"], ["Mentor"]),
    (None, "Member", ["Mentor"], ["Member"]),                 # blank counts as Mentor
    ("Member", "Co-Mentor Only", ["Member", "Donor"], ["Donor", "Mentor"]),
])
@pytest.mark.asyncio
async def test_the_contact_type_swaps_one_value(before, after, stored, expected):
    crm = Crm()
    c = crm.add("Contact", cContactType=stored)
    crm.add("CMentorProfile", id="m1", contactRecordId=c["id"])
    assert await service.swap_contact_member_type(crm, "m1", before, after) == []
    assert crm.rows["Contact"][c["id"]]["cContactType"] == expected


@pytest.mark.asyncio
async def test_a_change_between_mentoring_types_leaves_the_contact_alone():
    crm = Crm()
    c = crm.add("Contact", cContactType=["Mentor"])
    crm.add("CMentorProfile", id="m1", contactRecordId=c["id"])
    await service.swap_contact_member_type(crm, "m1", "Mentor", "Co-Mentor Only")
    assert crm.updated == []


# --- the endpoint ---------------------------------------------------------------------

_USER = {"userId": "u1", "userName": "staff", "name": "Staff Member", "isAdmin": False,
         "teamsNames": {"t1": "Mentor Administration Team"}}


def _app(monkeypatch, *, on: bool):
    from forms import info_request
    from core.app import create_app

    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("MEMBER_ADD", "true" if on else "false")
    get_settings.cache_clear()
    monkeypatch.setattr("mentoradmin.router.current_user", lambda request, key=None: _USER)
    monkeypatch.setattr("mentoradmin.router.is_member", lambda user, teams: True)
    return create_app([info_request.SPEC])


def test_the_switch_off_answers_404(monkeypatch):
    with TestClient(_app(monkeypatch, on=False)) as c:
        assert c.post("/mentoradmin/api/mentors", json=_raw()).status_code == 404
        assert c.get("/mentoradmin/api/session").json()["memberAdd"] is False


def test_the_endpoint_adds_and_records(monkeypatch):
    crm = Crm()
    recorded = []

    async def fake_record(client, user, mentor_id, **kw):
        recorded.append((mentor_id, kw))

    monkeypatch.setattr("mentoradmin.router.client_for", lambda settings, user: crm)
    monkeypatch.setattr("mentoradmin.router._record", fake_record)
    with TestClient(_app(monkeypatch, on=True)) as c:
        assert c.get("/mentoradmin/api/session").json()["memberAdd"] is True
        r = c.post("/mentoradmin/api/mentors", json=_raw())
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["contact"] == "created" and body["id"] in crm.rows["CMentorProfile"]
    assert recorded[0][0] == body["id"]
    assert recorded[0][1]["details"]["fields"]["mentorType"]["to"] == "Member"


def test_the_endpoint_names_the_existing_profile(monkeypatch):
    crm = Crm()
    c0 = crm.add("Contact", emailAddress="angela@home.example")
    crm.add("CMentorProfile", id="mp9", name="Angela Fournier", contactRecordId=c0["id"])
    monkeypatch.setattr("mentoradmin.router.client_for", lambda settings, user: crm)
    with TestClient(_app(monkeypatch, on=True)) as c:
        r = c.post("/mentoradmin/api/mentors", json=_raw())
    assert r.status_code == 409
    assert r.json()["detail"]["mentorId"] == "mp9"
    assert "Angela Fournier" in r.json()["detail"]["message"]


def test_a_missing_name_is_a_400_in_words(monkeypatch):
    monkeypatch.setattr("mentoradmin.router.client_for", lambda settings, user: Crm())
    with TestClient(_app(monkeypatch, on=True)) as c:
        r = c.post("/mentoradmin/api/mentors", json=_raw(firstName=""))
    assert r.status_code == 400 and "a first name" in r.json()["detail"]


# --- a member is never called a mentor in the sign-in window (#102, 12-13-26) --

def _active_profile_client(mentor_type):
    from tests.test_mentoradmin import ProvisionClient

    return ProvisionClient(profile={
        "id": "m1", "name": "Pat Example", "mentorStatus": "Active",
        "mentorType": mentor_type, "assignedUserId": None, "cbmEmail": "",
        "contactRecordId": "c1",
    }, contact={"id": "c1", "firstName": "Pat", "lastName": "Example"})


async def _events(gen):
    return [ev async for ev in gen]


@pytest.mark.asyncio
@pytest.mark.parametrize("mentor_type,word,other", [
    ("Member", "member", "mentor"), ("Mentor", "mentor", "member"), (None, "mentor", "member"),
])
async def test_a_missing_mailbox_names_the_person_by_the_profiles_type(mentor_type, word, other):
    """With a Workspace connection that says the mailbox is missing, no
    sign-in is made (the guard, unchanged), and the line says "approving this
    member" for a profile typed Member, "this mentor" for everyone else."""
    from core.google_directory import MailboxStatus
    from tests.test_mentoradmin import FakeDirectory

    c = _active_profile_client(mentor_type)
    events = await _events(service.provision_mentor_user_steps(
        c, c, "m1", team_name="Mentor Team",
        directory=FakeDirectory(MailboxStatus.MISSING), create_mailbox=False))
    assert c.created == []                       # no sign-in for a missing mailbox
    last = events[-1]
    assert last["status"] == "error" and "does not exist" in last["message"]
    assert f"before approving this {word}" in last["message"]
    said = " ".join(e.get("message", "") for e in events)
    assert other not in said.replace("cbmentors.org", "")


@pytest.mark.asyncio
async def test_with_no_workspace_connection_the_sign_in_is_made_and_named_for_a_member():
    """No connection at all (no directory): the mailbox check cannot run and
    the sign-in is made, as before. Its lines never call a member a mentor."""
    c = _active_profile_client("Member")
    events = await _events(service.provision_mentor_user_steps(
        c, c, "m1", team_name="Mentor Team", directory=None))
    assert [e for e, _ in c.created] == ["User"]
    assert events[-1]["step"] == "done"
    said = (" ".join(e.get("message", "") for e in events)
            .replace("Mentor Team", "").replace("cbmentors.org", ""))
    assert "mentor" not in said and "member's contact record" in said


def test_person_word():
    assert service.person_word({"mentorType": "Member"}) == "member"
    assert service.person_word({"mentorType": "Mentor"}) == "mentor"
    assert service.person_word({}) == "mentor" and service.person_word(None) == "mentor"


def _node(script):
    import shutil
    import subprocess

    if shutil.which("node") is None:
        pytest.skip("node not installed")
    return subprocess.run(["node", "-e", script], capture_output=True, text=True,
                          check=True, env={"TZ": "America/New_York", "PATH": "/usr/bin:/bin"}).stdout.strip()


def _page_script():
    from pathlib import Path

    return (Path(__file__).resolve().parent.parent / "mentoradmin/frontend/app.js").read_text()


def test_the_list_shows_the_local_day_a_profile_was_created():
    """Created at 7:42 PM Eastern on Dec 13 is stored as 00:42 UTC on Dec 14;
    the list showed 2026-12-14 while the profile showed Dec 13."""
    import json

    js = _page_script()
    code = js[js.index("  function fmtDate(v) {"):js.index("  function num(v)")]
    out = json.loads(_node(
        "var window = globalThis;\n" + code + """
var plain = [fmtDate("2026-12-14 00:42:10"), fmtDate("2026-12-13 15:00:00"), fmtDate(""), fmtDate("2026-12-14")];
window.CBMFormat = { date: function (v) { return "shared:" + v; } };
console.log(JSON.stringify({ plain: plain, shared: fmtDate("2026-12-14 00:42:10") }));
"""))
    assert out["plain"] == ["2026-12-13", "2026-12-13", "—", "2026-12-14"]
    assert out["shared"] == "shared:2026-12-14 00:42:10"   # UI-32's formatter where loaded


def test_the_page_names_a_member_in_the_sign_in_window_and_notice():
    import json

    js = _page_script()
    code = js[js.index("  function personWord(m)"):js.index("  function rebaseline()")]
    out = json.loads(_node(code + """
console.log(JSON.stringify([personWord({mentorType: "Member"}), personWord({mentorType: "Mentor"}),
  personWord({}), personWord(null)]));"""))
    assert out == ["member", "mentor", "mentor", "mentor"]
    assert "Setting up the mentor's" not in js and "The mentor's mailbox" not in js
    assert '"Saved. Setting up the " + personWord(current)' in js
    assert 'h.textContent = "Setting up the " + who' in js


# --- the connection in use is named, never skipped or hidden (#118, option A) --

@pytest.mark.asyncio
async def test_no_workspace_connection_is_said_in_the_window():
    for mentor_type, word in (("Member", "member"), ("Mentor", "mentor")):
        c = _active_profile_client(mentor_type)
        events = await _events(service.provision_mentor_user_steps(
            c, c, "m1", team_name="Mentor Team", directory=None))
        assert events[0] == {
            "step": "mailbox", "status": "done",
            "message": f"No Google Workspace connection: the {word}'s mailbox "
                       "pat.example@cbmentors.org was not checked."}
        assert [e for e, _ in c.created] == ["User"]     # the sign-in is still made


class _EmptyStore:
    async def get_google_config(self):
        return None

    async def get_meta(self, key):
        return None

    async def dispose(self):
        pass


class _Dir:
    def __init__(self):
        self.asked = []

    async def mailbox_status(self, email):
        from core.google_directory import MailboxStatus

        self.asked.append(email)
        return MailboxStatus.EXISTS


def _setup_client(monkeypatch, directory):
    from tests import test_mentoradmin as tm

    tm._authed(monkeypatch)
    monkeypatch.setenv("GOOGLE_DELEGATED_ADMIN", "admin@example.org")
    monkeypatch.setattr("mentoradmin.router.make_app_config_store", lambda s: _EmptyStore())
    monkeypatch.setattr("mentoradmin.router._settings_directory", lambda s: directory)
    return TestClient(tm._app(monkeypatch))


def test_email_setup_says_the_connection_comes_from_system_settings(monkeypatch):
    with _setup_client(monkeypatch, _Dir()) as c:
        data = c.get("/mentoradmin/api/setup/google").json()
    assert data["configured"] is False and data["fromSystemSettings"] is True
    assert "comes from System Settings" in _page_script()


def test_email_setup_with_no_connection_anywhere_still_says_not_configured(monkeypatch):
    with _setup_client(monkeypatch, None) as c:
        data = c.get("/mentoradmin/api/setup/google").json()
        r = c.post("/mentoradmin/api/setup/google/test", json={"delegated_admin": ""})
    assert data["configured"] is False and data["fromSystemSettings"] is False
    assert r.status_code == 400 and "Provide (or save)" in r.json()["detail"]


def test_test_connection_tests_the_connection_in_use(monkeypatch):
    d = _Dir()
    with _setup_client(monkeypatch, d) as c:
        r = c.post("/mentoradmin/api/setup/google/test", json={"delegated_admin": ""})
    assert r.status_code == 200, r.text
    assert d.asked == ["admin@example.org"]
    assert r.json() == {"ok": True, "message": "The connection from System Settings works: "
                        "connected to Google Workspace and found admin@example.org."}
