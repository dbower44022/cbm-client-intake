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
