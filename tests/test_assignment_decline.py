"""Declining an assignment, with a reason (Doug's rulings D1 to D9, 12-13-26).

The gate, the required reason, one record per press, the resume path, what is
left alone on the engagement, the feature-detect, Client Administration's
payloads, the Reminders row, History, and the CRM plan.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core import action_log, assignment_declines as ad, history
from core.app import create_app
from core.config import get_settings
from core.espo import EspoError
from forms import info_request, volunteer
from portal import needs
from sessions import service
from sessions.config import MENTOR

ROOT = Path(__file__).resolve().parents[1]
PENDING, DECLINED = "Pending Acceptance", "Assignment Declined"


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    action_log._exists_cache.clear()
    yield
    get_settings.cache_clear()


# --- a small CRM kept in memory ------------------------------------------------

class Crm:
    """Engagements, mentor profiles and declines, with the calls made."""

    def __init__(self, *, has_entity=True):
        self.has_entity = has_entity
        self.fail_status_writes = 0
        self.slow_create = False
        self.writes: list[tuple] = []
        self.notes: list[dict] = []
        self.logs: list[dict] = []
        self.seq = 0
        self.data = {
            "CEngagement": {
                "E1": {"id": "E1", "name": "Riverside Bakery", "engagementStatus": PENDING,
                       "mentorProfileId": "mp-joe", "mentorProfileName": "Joe Mentor",
                       "engagementAssignedDate": "2026-12-10 15:00:00",
                       "assignedUsersIds": ["u-joe", "u-co"], "assignedUserId": "u-joe"},
                "E2": {"id": "E2", "name": "Lakewood Cycles", "engagementStatus": PENDING,
                       "mentorProfileId": "mp-joe", "mentorProfileName": "Joe Mentor",
                       "engagementAssignedDate": "2026-12-11 15:00:00",
                       "assignedUsersIds": ["u-joe"], "assignedUserId": "u-joe"},
            },
            "CMentorProfile": {
                "mp-joe": {"id": "mp-joe", "name": "Joe Mentor", "mentorStatus": "Active",
                           "acceptingNewClients": True, "mentorType": ["Mentor"],
                           "assignedUserId": "u-joe", "assignedUsersIds": ["u-joe"]},
                "mp-ann": {"id": "mp-ann", "name": "Ann Advisor", "mentorStatus": "Active",
                           "acceptingNewClients": True, "mentorType": ["Mentor"],
                           "assignedUserId": "u-ann", "assignedUsersIds": ["u-ann"]},
            },
            ad.ENTITY: {},
        }

    def client(self, who="key"):
        return Client(self, who)

    def declines(self, eng=None):
        rows = list(self.data[ad.ENTITY].values())
        return [r for r in rows if eng is None or r["engagementId"] == eng]


def _match(row, clause):
    attr, value = clause["attribute"], clause.get("value")
    if clause["type"] == "equals":
        return row.get(attr) == value
    if clause["type"] == "in":
        return row.get(attr) in value
    raise AssertionError(clause)


class Client:
    def __init__(self, crm, who):
        self.crm, self.who = crm, who

    async def metadata(self, key):
        if key == f"entityDefs.{ad.ENTITY}.fields":
            return {"reason": {"type": "text"}, "declinedAt": {"type": "datetime"}} if self.crm.has_entity else None
        if key == "scopes":
            return {"CActionLog": {}}
        return {}

    async def get(self, entity, record_id, select=None):
        row = self.crm.data.get(entity, {}).get(record_id)
        if row is None:
            raise EspoError(f"GET {entity}/{record_id} failed: HTTP 404")
        return dict(row)

    async def list(self, entity, where=None, select=None, max_size=200, offset=0, order_by=None, order=None):
        if entity == ad.ENTITY and not self.crm.has_entity:
            raise EspoError(f"list {entity} failed: HTTP 404")
        rows = [dict(r) for r in self.crm.data.get(entity, {}).values()
                if all(_match(r, c) for c in (where or []))]
        return {"list": rows[offset:offset + max_size], "total": len(rows)}

    async def list_related(self, entity, record_id, link, select=None, max_size=200, **kw):
        if entity == "CMentorProfile" and link == MENTOR.manager_owned_link:
            rows = [dict(r) for r in self.crm.data["CEngagement"].values() if r["mentorProfileId"] == record_id]
            return {"list": rows}
        return {"list": []}

    async def create(self, entity, payload):
        if entity == "Note":
            self.crm.notes.append({"by": self.who, **payload})
            return {"id": "n1"}
        if entity == "CActionLog":
            self.crm.logs.append(payload)
            return {"id": "log1"}
        if self.crm.slow_create:
            await asyncio.sleep(0.01)
        self.crm.seq += 1
        rid = f"d{self.crm.seq}"
        self.crm.data[entity][rid] = {"id": rid, **payload}
        if entity == ad.ENTITY:
            mp = self.crm.data["CMentorProfile"].get(payload.get("mentorProfileId"), {})
            self.crm.data[entity][rid]["mentorProfileName"] = mp.get("name", "")
            self.crm.data[entity][rid]["declinedByName"] = mp.get("name", "")
        self.crm.writes.append(("create", entity, self.who, payload))
        return {"id": rid}

    async def update(self, entity, record_id, payload):
        if entity == "CEngagement" and "engagementStatus" in payload and self.crm.fail_status_writes:
            self.crm.fail_status_writes -= 1
            raise EspoError("PUT CEngagement failed: HTTP 403 forbidden")
        self.crm.data[entity][record_id].update(payload)
        if entity == "CEngagement" and payload.get("mentorProfileId"):
            self.crm.data[entity][record_id]["mentorProfileName"] = \
                self.crm.data["CMentorProfile"][payload["mentorProfileId"]]["name"]
        self.crm.writes.append(("update", entity, self.who, payload))
        return dict(self.crm.data[entity][record_id])


async def _decline(crm, eng="E1", profile="mp-joe", user="u-joe", reason="My calendar is full until March."):
    return await ad.decline(crm.client(user), crm.client("key"), engagement_id=eng,
                            profile_id=profile, user_id=user, reason=reason)


# --- D3, D4: the write ---------------------------------------------------------

@pytest.mark.asyncio
async def test_a_decline_is_one_record_under_the_key_then_the_status_as_the_mentor():
    crm = Crm()
    before = dict(crm.data["CEngagement"]["E1"])
    res = await _decline(crm)
    assert res["status"] == "ok" and res["from"] == PENDING and res["to"] == DECLINED
    assert [(w[0], w[1], w[2]) for w in crm.writes] == [
        ("create", ad.ENTITY, "key"), ("update", "CEngagement", "u-joe")]
    rec = crm.declines("E1")[0]
    assert rec["reason"] == "My calendar is full until March."
    assert rec["engagementId"] == "E1" and rec["mentorProfileId"] == "mp-joe"
    assert rec["declinedById"] == "u-joe" and rec["declinedAt"]
    assert rec["name"].startswith("Riverside Bakery — declined by Joe Mentor — ")
    # Nothing but the status moved: the mentor and the assigned users stay
    # (an engagement's mentor changes only through Assign and Reassign).
    after = crm.data["CEngagement"]["E1"]
    assert crm.writes[1][3] == {"engagementStatus": DECLINED}
    assert {k: v for k, v in after.items() if k != "engagementStatus"} == \
           {k: v for k, v in before.items() if k != "engagementStatus"}


@pytest.mark.asyncio
async def test_only_the_assigned_mentor_and_only_at_pending_acceptance():
    crm = Crm()
    with pytest.raises(ad.DeclineError) as e:            # another mentor (a co-mentor, staff)
        await _decline(crm, profile="mp-ann", user="u-ann")
    assert str(e.value) == ad.NOT_THE_MENTOR
    with pytest.raises(ad.DeclineError):                 # a sign-in with no mentor profile
        await _decline(crm, profile=None, user="u-staff")
    crm.data["CEngagement"]["E1"]["engagementStatus"] = "Assigned"
    with pytest.raises(ad.DeclineError) as e:
        await _decline(crm)
    assert "no longer" in str(e.value) and "Assigned" in str(e.value)
    assert crm.writes == [] and crm.declines() == []


@pytest.mark.asyncio
@pytest.mark.parametrize("reason", ["", "   ", "\n\t \r\n", None])
async def test_an_empty_reason_is_refused_in_the_pages_words(reason):
    crm = Crm()
    with pytest.raises(ad.DeclineError) as e:
        await _decline(crm, reason=reason)
    assert str(e.value) == ad.REASON_REQUIRED
    assert crm.writes == []


@pytest.mark.asyncio
async def test_a_reason_past_the_limit_is_refused_not_cut_short():
    crm = Crm()
    assert (await _decline(crm, eng="E2", reason="x" * ad.REASON_MAX))["status"] == "ok"
    with pytest.raises(ad.DeclineError) as e:
        await _decline(crm, reason="x" * (ad.REASON_MAX + 1))
    assert str(e.value) == ad.REASON_TOO_LONG and crm.declines("E1") == []


@pytest.mark.asyncio
async def test_a_double_click_writes_one_record():
    crm = Crm()
    crm.slow_create = True
    a, b = await asyncio.gather(_decline(crm), _decline(crm))
    assert len(crm.declines("E1")) == 1
    assert {a["status"], b["status"]} == {"ok"}
    assert sorted([bool(a.get("already")), bool(b.get("already"))]) == [False, True]
    # A third press from a page that had not caught up is the same decline.
    again = await _decline(crm)
    assert again["already"] is True and len(crm.declines("E1")) == 1
    assert len([w for w in crm.writes if w[0] == "update"]) == 1


@pytest.mark.asyncio
async def test_a_failed_status_write_says_so_and_the_next_press_resumes():
    crm = Crm()
    crm.fail_status_writes = 1
    first = await _decline(crm, reason="Too far to travel.")
    assert first["status"] == "partial"
    assert "could not be changed" in first["message"] and "not be recorded twice" in first["message"]
    assert len(crm.declines("E1")) == 1
    assert crm.data["CEngagement"]["E1"]["engagementStatus"] == PENDING
    second = await _decline(crm, reason="A different wording on the retry.")
    assert second["status"] == "ok" and second["resumed"] is True
    assert second["declineId"] == first["declineId"]
    assert len(crm.declines("E1")) == 1
    # The record is never edited: the reason first given stands, and is the
    # one the action history records.
    assert crm.declines("E1")[0]["reason"] == "Too far to travel."
    assert second["reason"] == "Too far to travel."
    assert crm.data["CEngagement"]["E1"]["engagementStatus"] == DECLINED


@pytest.mark.asyncio
async def test_every_decline_is_kept_a_second_assignment_is_a_second_record():
    crm = Crm()
    await _decline(crm)
    # Staff reassign to Ann; she declines too.
    crm.data["CEngagement"]["E1"].update(mentorProfileId="mp-ann", mentorProfileName="Ann Advisor",
                                         engagementStatus=PENDING,
                                         engagementAssignedDate=ad.now_crm())
    await _decline(crm, profile="mp-ann", user="u-ann", reason="Not my field.")
    # Back to Joe later: his earlier decline belongs to the earlier assignment.
    later = (datetime.now(timezone.utc) + timedelta(seconds=5)).strftime("%Y-%m-%d %H:%M:%S")
    crm.data["CEngagement"]["E1"].update(mentorProfileId="mp-joe", mentorProfileName="Joe Mentor",
                                         engagementStatus=PENDING, engagementAssignedDate=later)
    res = await _decline(crm, reason="Still no room.")
    assert res["status"] == "ok" and res["resumed"] is False
    assert len(crm.declines("E1")) == 3
    assert not [w for w in crm.writes if w[1] == ad.ENTITY and w[0] != "create"]   # never edited


# --- D10: Reassign from Assignment Declined asks the new mentor to accept --------

def _clock(monkeypatch):
    """One clock for the assignment stamp and the decline stamp, a minute a tick."""
    from assignments import service as assign
    tick = {"n": 0}

    def now():
        tick["n"] += 1
        return (datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)
                + timedelta(minutes=tick["n"])).strftime("%Y-%m-%d %H:%M:%S")

    monkeypatch.setattr(assign, "espo_now", now)
    monkeypatch.setattr(ad, "now_crm", now)
    return assign


@pytest.mark.asyncio
async def test_decline_reassign_decline_again_and_back_to_the_first_mentor(monkeypatch):
    assign = _clock(monkeypatch)
    monkeypatch.setattr(ad, "key_client", lambda settings=None: crm.client("key"))
    crm = Crm()
    staff, key = crm.client("u-staff"), crm.client("key")
    crm.data["CEngagement"]["E1"]["engagementAssignedDate"] = "2026-12-14 08:00:00"

    first = await _decline(crm, reason="No room.")
    assert [r["id"] for r in await ad.waiting(staff, key)] == ["E1"]

    # Staff reassign to Ann: the status restarts, the reminder row is gone.
    res = await assign.reassign_engagement(staff, "E1", "mp-ann", actor="Sam Staff")
    eng = crm.data["CEngagement"]["E1"]
    assert res["acceptanceRestarted"] is True and eng["engagementStatus"] == PENDING
    assert eng["mentorProfileId"] == "mp-ann"
    assert await ad.waiting(staff, key) == []
    # Ann is offered the client like any newly assigned mentor; Joe's list no
    # longer holds it, and his earlier decline is not hers to resume.
    rows = [dict(r) for r in crm.data["CEngagement"].values() if r["mentorProfileId"] == "mp-ann"]
    assert [(r["id"], r["engagementStatus"]) for r in await ad.hide_declined(rows, "mp-ann")] == [("E1", PENDING)]
    with pytest.raises(ad.DeclineError):                     # no longer Joe's to decline
        await _decline(crm, reason="Again.")

    second = await _decline(crm, profile="mp-ann", user="u-ann", reason="Not my field.")
    assert second["status"] == "ok" and second["resumed"] is False
    assert second["declineId"] != first["declineId"]
    assert [r["id"] for r in await ad.waiting(staff, key)] == ["E1"]

    # Back to Joe: a new assignment, so a new record, never a resume of his first.
    res = await assign.reassign_engagement(staff, "E1", "mp-joe", actor="Sam Staff")
    assert res["acceptanceRestarted"] is True and await ad.waiting(staff, key) == []
    third = await _decline(crm, reason="Still no room.")
    assert third["status"] == "ok" and third["resumed"] is False and not third.get("already")
    assert len({first["declineId"], second["declineId"], third["declineId"]}) == 3

    # Every decline is kept, newest first, and the marks stay on that engagement.
    block = await ad.detail_block(key, "E1")
    assert [(d["mentorName"], d["reason"]) for d in block["list"]] == [
        ("Joe Mentor", "Still no room."), ("Ann Advisor", "Not my field."), ("Joe Mentor", "No room.")]
    rows = [{"id": "E1"}, {"id": "E2"}]
    await ad.mark_rows(key, rows)
    assert {d["mentorId"] for d in rows[0]["declinedBy"]} == {"mp-joe", "mp-ann"} and rows[1]["declinedBy"] == []
    assert not [w for w in crm.writes if w[1] == ad.ENTITY and w[0] != "create"]      # never edited


@pytest.mark.asyncio
async def test_the_restart_keys_on_the_status_not_on_the_record_type(monkeypatch):
    """A CRM without the decline record type can still hold an engagement set
    to Assignment Declined by hand; its new mentor needs asking just the same."""
    assign = _clock(monkeypatch)
    crm = Crm(has_entity=False)
    crm.data["CEngagement"]["E1"]["engagementStatus"] = DECLINED
    res = await assign.reassign_engagement(crm.client("u-staff"), "E1", "mp-ann", actor="Sam Staff")
    assert res["acceptanceRestarted"] is True
    assert crm.data["CEngagement"]["E1"]["engagementStatus"] == PENDING
    # From any other status a reassign leaves it alone, with or without the type.
    crm.data["CEngagement"]["E2"]["engagementStatus"] = "Active"
    res = await assign.reassign_engagement(crm.client("u-staff"), "E2", "mp-ann", actor="Sam Staff")
    assert res["acceptanceRestarted"] is False
    assert crm.data["CEngagement"]["E2"]["engagementStatus"] == "Active"


def test_the_reassign_endpoint_records_the_status_change_old_and_new(monkeypatch):
    _clock(monkeypatch)
    crm = Crm()
    crm.data["CEngagement"]["E1"]["engagementStatus"] = DECLINED
    staff = {"userId": "u-staff", "userName": "sam", "name": "Sam Staff", "isAdmin": False, "token": "t",
             "teams": ["Client Administration Team"], "roles": []}
    monkeypatch.setattr("assignments.router._require_user", lambda request: staff)
    monkeypatch.setattr("assignments.router.client_for", lambda settings, u: crm.client("u-staff"))
    monkeypatch.setattr(ad, "key_client", lambda settings=None: crm.client("key"))
    monkeypatch.setattr(action_log, "_actionlog_client", lambda: crm.client("key"))
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/assignments/api/engagements/E1/reassign", json={"mentorProfileId": "mp-ann"})
    assert r.status_code == 200, r.text
    assert r.json()["engagementStatus"] == PENDING and r.json()["acceptanceRestarted"] is True
    log = [p for p in crm.logs if p["actionType"] == action_log.ACT_MENTOR_REASSIGNED][0]
    fields = json.loads(log["details"])["fields"]
    assert fields["engagementStatus"] == {"from": DECLINED, "to": PENDING}
    assert fields["mentorProfile"] == {"from": "Joe Mentor", "to": "Ann Advisor"}


def test_the_reassign_confirmation_says_the_new_mentor_will_be_asked():
    ca = (ROOT / "assignments/frontend/app.js").read_text()
    assert "The new mentor will be asked to accept this client." in ca
    assert 'eng.status === STATUS_ASSIGNMENT_DECLINED' in ca


# --- D8: dark until the CRM has the record type --------------------------------

@pytest.mark.asyncio
async def test_without_the_record_type_nothing_is_offered_and_nothing_is_written():
    crm = Crm(has_entity=False)
    assert await ad.available(crm.client("key")) is False
    assert await ad.available(None) is False                 # a dry run has no CRM
    with pytest.raises(ad.DeclineError) as e:
        await _decline(crm)
    assert str(e.value) == ad.NOT_AVAILABLE and crm.writes == []
    rows = [{"id": "E1"}]
    assert await ad.mark_rows(crm.client("key"), rows) is False and "declinedBy" not in rows[0]
    assert await ad.detail_block(crm.client("key"), "E1") == {"available": False, "list": []}
    assert await ad.waiting(crm.client("u-staff"), crm.client("key")) == []


@pytest.mark.asyncio
async def test_a_metadata_read_that_fails_is_not_here():
    class Broken:
        async def metadata(self, key):
            raise ValueError("200 with an empty body")
    assert await ad.available(Broken()) is False


# --- the router ----------------------------------------------------------------

_JOE = {"userId": "u-joe", "userName": "joe", "name": "Joe Mentor", "isAdmin": False,
        "token": "tok", "teams": ["Mentor Team"], "roles": []}


def _app(monkeypatch, **env):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    return create_app([info_request.SPEC, volunteer.SPEC])


def _wire(monkeypatch, crm, user=_JOE):
    monkeypatch.setattr("sessions.router.current_user", lambda request, key=None: user)
    monkeypatch.setattr("sessions.router.client_for", lambda settings, u: crm.client(u["userId"]))
    monkeypatch.setattr(ad, "key_client", lambda settings=None: crm.client("key"))
    monkeypatch.setattr(action_log, "_actionlog_client", lambda: crm.client("key"))

    async def profile(client, user_id):
        return {"u-joe": "mp-joe", "u-ann": "mp-ann"}.get(user_id)

    monkeypatch.setattr("sessions.service.resolve_manager_profile", profile)


def test_the_page_is_told_to_offer_decline_only_where_the_record_type_is(monkeypatch):
    crm = Crm()
    _wire(monkeypatch, crm)
    with TestClient(_app(monkeypatch)) as c:
        mentor = c.get("/mentorsessions/api/session").json()
    assert mentor["statusDecline"] == {"from": PENDING, "to": DECLINED, "reasonMax": 2000,
                                       "reasonRequired": ad.REASON_REQUIRED}
    assert mentor["statusAccept"] == {"from": PENDING, "to": "Assigned"}
    crm.has_entity = False
    with TestClient(_app(monkeypatch)) as c:
        assert c.get("/mentorsessions/api/session").json()["statusDecline"] is None


def test_partner_and_funder_management_have_no_decline(monkeypatch):
    crm = Crm()
    staff = dict(_JOE, isAdmin=True)
    _wire(monkeypatch, crm, staff)
    with TestClient(_app(monkeypatch)) as c:
        assert c.get("/partnersessions/api/session").json()["statusDecline"] is None
        assert c.get("/sponsorsessions/api/session").json()["statusDecline"] is None
        for slug in ("partnersessions", "sponsorsessions"):
            r = c.post(f"/{slug}/api/records/P1/decline", json={"reason": "No."})
            assert r.status_code in (404, 405)
    assert crm.writes == []


def test_the_endpoint_declines_logs_old_and_new_and_keeps_the_reason_out_of_the_stream(monkeypatch):
    crm = Crm()
    _wire(monkeypatch, crm)
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/mentorsessions/api/records/E1/decline",
                   json={"reason": "  I have a conflict of interest with this business.  "})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "ok" and r.json()["to"] == DECLINED
    assert "reason" not in r.json()
    rec = crm.declines("E1")[0]
    assert rec["reason"] == "I have a conflict of interest with this business."
    # The stream note is written as the mentor and carries no value.
    assert len(crm.notes) == 1 and crm.notes[0]["by"] == "u-joe"
    assert "conflict" not in crm.notes[0]["post"] and "Joe Mentor" in crm.notes[0]["post"]
    # The action history holds old and new, each as {"from", "to"} (ruling Q5.4).
    log = crm.logs[0]
    assert log["actionType"] == action_log.ACT_ASSIGNMENT_DECLINED == "Assignment Declined"
    assert log["category"] == action_log.CAT_ASSIGNMENT and log["app"] == "Client Management"
    assert log["recordType"] == "CEngagement" and log["recordId"] == "E1"
    assert log["actorName"] == "Joe Mentor"
    fields = json.loads(log["details"])["fields"]
    assert fields["engagementStatus"] == {"from": PENDING, "to": DECLINED}
    assert fields["declineReason"] == {"from": None,
                                       "to": "I have a conflict of interest with this business."}


@pytest.mark.parametrize("body", [{"reason": ""}, {"reason": "  \n "}, {}, None])
def test_the_endpoint_refuses_an_empty_reason_in_the_same_words(monkeypatch, body):
    crm = Crm()
    _wire(monkeypatch, crm)
    with TestClient(_app(monkeypatch)) as c:
        r = (c.post("/mentorsessions/api/records/E1/decline", json=body) if body is not None
             else c.post("/mentorsessions/api/records/E1/decline"))
    assert r.status_code == 400 and r.json()["detail"] == ad.REASON_REQUIRED
    assert crm.writes == [] and crm.logs == [] and crm.notes == []


def test_the_endpoint_gate_and_the_resume(monkeypatch):
    crm = Crm()
    ann = dict(_JOE, userId="u-ann", userName="ann", name="Ann Advisor")
    _wire(monkeypatch, crm, ann)
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/mentorsessions/api/records/E1/decline", json={"reason": "Not mine."})
    assert r.status_code == 400 and r.json()["detail"] == ad.NOT_THE_MENTOR
    assert crm.writes == []
    _wire(monkeypatch, crm)
    crm.fail_status_writes = 1
    with TestClient(_app(monkeypatch)) as c:
        first = c.post("/mentorsessions/api/records/E1/decline", json={"reason": "No time."})
        assert first.status_code == 502 and "Press Decline the assignment again" in first.json()["detail"]
        assert crm.logs == [] and len(crm.declines("E1")) == 1
        second = c.post("/mentorsessions/api/records/E1/decline", json={"reason": "No time."})
        assert second.status_code == 200 and second.json()["resumed"] is True
        third = c.post("/mentorsessions/api/records/E1/decline", json={"reason": "No time."})
        assert third.status_code == 200 and third.json()["already"] is True
    assert len(crm.declines("E1")) == 1 and len(crm.logs) == 1 and len(crm.notes) == 1


def test_the_status_picker_never_declines_without_a_reason(monkeypatch):
    crm = Crm()
    _wire(monkeypatch, crm)
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/mentorsessions/api/records/E1/status", json={"status": DECLINED})
    assert r.status_code == 400 and "use Decline" in r.json()["detail"]
    assert crm.writes == []
    # On a CRM without the record type the picker behaves as before.
    crm.has_entity = False
    called = {}

    async def set_status(cfg, client, parent_id, new_status, actor=None):
        called["status"] = new_status
        return {"status": "ok", "from": PENDING, "to": new_status, "changed": False}

    monkeypatch.setattr("sessions.service.set_status", set_status)
    with TestClient(_app(monkeypatch)) as c:
        assert c.post("/mentorsessions/api/records/E1/status", json={"status": DECLINED}).status_code == 200
    assert called == {"status": DECLINED}


# --- D4: what the declining mentor still sees ----------------------------------

@pytest.mark.asyncio
async def test_a_declined_client_leaves_its_mentors_list(monkeypatch):
    crm = Crm()
    monkeypatch.setattr(ad, "key_client", lambda settings=None: crm.client("key"))
    rows = [dict(r) for r in crm.data["CEngagement"].values()]
    assert await ad.hide_declined(rows, "mp-joe") == rows        # nothing declined, no read made
    await _decline(crm)
    rows = [dict(r) for r in crm.data["CEngagement"].values()]
    assert [r["id"] for r in await ad.hide_declined(rows, "mp-joe")] == ["E2"]
    # A status set by hand in the CRM, with no decline, stays as it was.
    crm.data["CEngagement"]["E2"]["engagementStatus"] = DECLINED
    rows = [dict(r) for r in crm.data["CEngagement"].values()]
    assert [r["id"] for r in await ad.hide_declined(rows, "mp-joe")] == ["E2"]
    # Without the record type the list is exactly today's.
    crm.has_entity = False
    assert await ad.hide_declined(rows, "mp-joe") == rows


@pytest.mark.asyncio
async def test_the_mentors_own_list_read_hides_it(monkeypatch):
    crm = Crm()
    monkeypatch.setattr(ad, "key_client", lambda settings=None: crm.client("key"))

    async def detail(client, user_id):
        return "mp-joe", [{"id": "mp-joe", "name": "Joe Mentor", "mentorStatus": "Active"}]

    async def nothing(*a, **kw):
        return None

    monkeypatch.setattr(service, "resolve_manager_profile_detail", detail)
    monkeypatch.setattr(service, "_attach_sessions_near_now", nothing)
    monkeypatch.setattr(service, "fill_company_fallback", nothing)

    async def select(cfg, client):
        return "name"

    monkeypatch.setattr(service, "_list_select", select)
    before = await service.list_records(MENTOR, crm.client("u-joe"), _JOE)
    assert sorted(r["id"] for r in before["records"]) == ["E1", "E2"]
    await _decline(crm)
    after = await service.list_records(MENTOR, crm.client("u-joe"), _JOE)
    assert [r["id"] for r in after["records"]] == ["E2"]


# --- D5: Client Administration --------------------------------------------------

@pytest.mark.asyncio
async def test_the_declines_list_is_newest_first_with_each_reason_in_full():
    crm = Crm()
    crm.data[ad.ENTITY] = {
        "d1": {"id": "d1", "engagementId": "E1", "mentorProfileId": "mp-joe", "mentorProfileName": "Joe Mentor",
               "declinedAt": "2026-12-11 14:00:00", "reason": "No room.\nSecond line.", "declinedByName": "Joe Mentor"},
        "d2": {"id": "d2", "engagementId": "E1", "mentorProfileId": "mp-ann", "mentorProfileName": "Ann Advisor",
               "declinedAt": "2026-12-12 09:30:00", "reason": "Not my field. " + "y" * 1500, "declinedByName": "Ann Advisor"},
        "d3": {"id": "d3", "engagementId": "E2", "mentorProfileId": "mp-ann", "mentorProfileName": "Ann Advisor",
               "declinedAt": "2026-12-13 09:30:00", "reason": "Other client.", "declinedByName": "Ann Advisor"},
    }
    block = await ad.detail_block(crm.client("key"), "E1")
    assert block["available"] is True
    assert [(d["mentorName"], d["declinedAt"]) for d in block["list"]] == [
        ("Ann Advisor", "2026-12-12 09:30:00"), ("Joe Mentor", "2026-12-11 14:00:00")]
    assert block["list"][0]["reason"].endswith("y" * 1500)          # in full
    assert block["list"][1]["reason"] == "No room.\nSecond line."


@pytest.mark.asyncio
async def test_the_declined_mark_is_for_that_engagement_only():
    crm = Crm()
    await _decline(crm)                                             # Joe declines E1 only
    rows = [{"id": "E1"}, {"id": "E2"}]
    assert await ad.mark_rows(crm.client("key"), rows) is True
    assert [d["mentorId"] for d in rows[0]["declinedBy"]] == ["mp-joe"]
    assert "reason" not in rows[0]["declinedBy"][0]                 # the grid carries no reasons
    assert rows[1]["declinedBy"] == []                              # never for another engagement


def test_client_administrations_payloads(monkeypatch):
    crm = Crm()
    asyncio.run(_decline(crm))
    staff = {"userId": "u-staff", "userName": "sam", "name": "Sam Staff", "isAdmin": False, "token": "t",
             "teams": ["Client Administration Team"], "roles": []}
    monkeypatch.setattr("assignments.router.auth.current_user", lambda request, key=None: staff, raising=False)
    monkeypatch.setattr("assignments.router._require_user", lambda request: staff)
    monkeypatch.setattr("assignments.router.client_for", lambda settings, u: object())
    monkeypatch.setattr(ad, "key_client", lambda settings=None: crm.client("key"))

    async def rows(client, statuses):
        return [{"id": "E1", "name": "Riverside Bakery", "status": DECLINED, "mentorId": "mp-joe"},
                {"id": "E2", "name": "Lakewood Cycles", "status": PENDING, "mentorId": "mp-joe"}]

    async def wys(client):
        return set()

    async def detail(client, engagement_id):
        return {"id": engagement_id, "name": "Riverside Bakery", "status": DECLINED}

    monkeypatch.setattr("assignments.service.list_engagements", rows)
    monkeypatch.setattr("assignments.service.live_wysiwyg_fields", wys)
    monkeypatch.setattr("assignments.service.get_engagement_detail", detail)
    with TestClient(_app(monkeypatch)) as c:
        grid = c.get("/assignments/api/engagements").json()
        one = c.get("/assignments/api/engagements/E1").json()
        crm.has_entity = False
        dark_grid = c.get("/assignments/api/engagements").json()
        dark_one = c.get("/assignments/api/engagements/E1").json()
    assert grid["declinesAvailable"] is True
    by = {e["id"]: e["declinedBy"] for e in grid["engagements"]}
    assert [d["mentorName"] for d in by["E1"]] == ["Joe Mentor"] and by["E2"] == []
    assert one["declines"]["available"] is True
    assert one["declines"]["list"][0]["reason"] == "My calendar is full until March."
    assert dark_grid["declinesAvailable"] is False
    assert all("declinedBy" not in e for e in dark_grid["engagements"])
    assert dark_one["declines"] == {"available": False, "list": []}


# --- D6: Reminders --------------------------------------------------------------

@pytest.mark.asyncio
async def test_waiting_is_declined_and_not_yet_reassigned():
    crm = Crm()
    await _decline(crm)
    got = await ad.waiting(crm.client("u-staff"), crm.client("key"))
    assert [(r["id"], r["name"], r["mentorName"]) for r in got] == [("E1", "Riverside Bakery", "Joe Mentor")]
    # Reassigned (Reassign re-stamps the date and leaves the status): no longer waiting.
    crm.data["CEngagement"]["E1"].update(mentorProfileId="mp-ann", mentorProfileName="Ann Advisor",
                                         engagementAssignedDate=ad.now_crm())
    assert await ad.waiting(crm.client("u-staff"), crm.client("key")) == []


def test_declined_rows_have_their_own_kind_and_open_client_administration():
    now = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)
    rows = needs.declined_items([{"id": "E1", "name": "Riverside Bakery", "mentorName": "Joe Mentor",
                                  "declinedAt": "2026-12-11 12:00:00"}], now)
    assert rows == [{"kind": "declined", "tone": "purple", "chip": "Declined", "name": "Riverside Bakery",
                     "reason": "Joe Mentor declined this client on Dec 11. Choose another mentor",
                     "url": "/assignments/?engagement=E1", "target": "cbm-assignments", "age": 2.0,
                     "key": "declined:"}]
    # After every mentoring row, before the staff queues' counts.
    assert needs.RANK["calls"] < needs.RANK["declined"] < needs.RANK["staff"]
    assert '"declined"' in (ROOT / "portal/frontend/home.js").read_text() or \
           "declined:" in (ROOT / "portal/frontend/home.js").read_text()


def test_the_staff_count_never_counted_declined_engagements():
    # The waiting-clients count is Submitted alone, so the Declined rows add
    # to it without counting anything twice.
    from core import attention
    assert attention.ENGAGEMENTS.where == (
        {"type": "equals", "attribute": "engagementStatus", "value": "Submitted"},)


def test_the_reminders_read_gives_the_row_to_the_client_administration_team_only(monkeypatch):
    crm = Crm()
    asyncio.run(_decline(crm))

    class Staff(Client):
        async def list(self, entity, where=None, **kw):
            if entity == "CEngagement" and where and where[0].get("value") == "Submitted":
                return {"list": [], "total": 4}
            return await super().list(entity, where=where, **kw)

    def run(teams):
        user = {"userId": "u-staff", "userName": "sam", "name": "Sam Staff", "token": "tok",
                "isAdmin": False, "teams": list(teams), "roles": []}

        async def fake_auth(settings, username, password, *, gate=True, **kwargs):
            return user

        async def fake_refresh(settings, session_user):
            return dict(session_user)

        monkeypatch.setattr("portal.router.authenticate", fake_auth)
        monkeypatch.setattr("portal.router.refresh_membership", fake_refresh)
        monkeypatch.setattr("portal.router.client_for", lambda settings, u: Staff(crm, "u-staff"))
        monkeypatch.setattr("portal.router._org_client", lambda settings: crm.client("key"))
        with TestClient(_app(monkeypatch, HOME_V2="true")) as c:
            c.post("/api/portal/login", json={"username": "sam", "password": "x"})
            r = c.get("/api/portal/home/needs")
        assert r.status_code == 200, r.text
        return r.json()

    data = run(["Client Administration Team"])
    kinds = [(i["kind"], i["name"], i["reason"]) for i in data["items"] if i["kind"] in ("declined", "staff")]
    assert kinds[0][0] == "declined" and kinds[0][1] == "Riverside Bakery"
    assert ("staff", "Clients awaiting mentor assignment", "4 waiting") in kinds     # unchanged, not 5
    assert "declined" not in data["unavailable"]
    other = run(["Mentor Administration Team"])
    assert not [i for i in other["items"] if i["kind"] == "declined"]
    crm.has_entity = False
    dark = run(["Client Administration Team"])
    assert not [i for i in dark["items"] if i["kind"] == "declined"]


# --- D7: History ----------------------------------------------------------------

def test_history_shows_the_decline_with_the_reason_as_a_recorded_value():
    row = {"createdAt": "2026-12-13 12:00:00", "app": "Client Management",
           "category": action_log.CAT_ASSIGNMENT, "actionType": action_log.ACT_ASSIGNMENT_DECLINED,
           "actorName": "Joe Mentor", "outcome": "Success",
           "summary": f"Assignment declined: {PENDING} → {DECLINED}.",
           "details": json.dumps({"fields": {
               "engagementStatus": {"from": PENDING, "to": DECLINED},
               "declineReason": {"from": None, "to": "My calendar is full until March."}}})}
    line = history._app_line(row, {"engagementStatus": "Engagement Status"})
    assert line["what"].startswith("Assignment declined") and line["valuesRecorded"] is True
    got = {c["field"]: (c["from"], c["to"]) for c in line["changes"]}
    assert got["Engagement Status"] == (PENDING, DECLINED)
    assert got["Decline Reason"][1] == "My calendar is full until March."


def test_client_management_still_has_no_history_tab(monkeypatch):
    crm = Crm()
    _wire(monkeypatch, crm)
    with TestClient(_app(monkeypatch, RECORD_HISTORY_TAB="true")) as c:
        assert c.get("/mentorsessions/api/records/E1/history").status_code == 404


# --- D9: the CRM plan -----------------------------------------------------------

def _load(rel, name):
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


applier = _load("scripts/apply_crm_plan.py", "apply_crm_plan_for_declines")
PLAN = json.loads((ROOT / "crm-plans/assignment-decline.json").read_text())


class _Resp:
    def __init__(self, status, body=None):
        self.status_code = status
        self.content = b"" if body is None else json.dumps(body).encode()
        self.text = self.content.decode()

    def json(self):
        return json.loads(self.content)


class _PlanCrm:
    """A CRM that keeps what the applier builds, so a second run finds it."""

    _base = "https://crm.example/api/v1"

    def __init__(self):
        self.scopes = {"CEngagement": {"isCustom": True, "entity": True},
                       "CMentorProfile": {"isCustom": True, "entity": True},
                       "User": {"entity": True}}
        self.fields: dict[str, dict] = {}
        self.links: dict[str, dict] = {"CEngagement": {}, "CMentorProfile": {}, "User": {}}
        self.writes: list[tuple[str, str, dict]] = []

    async def _request(self, method, url, op="", params=None, json_body=None):
        path = url[len(self._base) + 1:]
        if method == "GET":
            if path == "Metadata":
                return self._meta((params or {}).get("key", ""))
            if path.startswith("Admin/fieldManager/"):
                _, _, entity, name = path.split("/")
                have = self.fields.get(entity, {}).get(name)
                return _Resp(200, have) if have else _Resp(404)
            return _Resp(200)
        self.writes.append((method, path, json_body))
        if path == "EntityManager/action/createEntity":
            stored = "C" + json_body["name"]
            self.scopes[stored] = {"isCustom": True, "entity": True}
            self.fields[stored] = {"name": {"type": "varchar"}}
            self.links[stored] = {}
        elif path.startswith("Admin/fieldManager/"):
            entity = path.split("/")[2]
            self.fields[entity][json_body["name"]] = dict(json_body)
        elif path == "EntityManager/action/createLink":
            near, far = json_body["entity"], json_body["entityForeign"]
            far_name = json_body["linkForeign"]
            if not self.scopes[far].get("isCustom"):
                far_name = "c" + far_name[0].upper() + far_name[1:]
            self.links[near][json_body["link"]] = {"type": "belongsTo", "entity": far, "foreign": far_name}
            self.links[far][far_name] = {"type": "hasMany", "entity": near, "foreign": json_body["link"]}
        return _Resp(200, {})

    def _meta(self, key):
        parts = key.split(".")
        if parts[0] == "scopes":
            return _Resp(200, self.scopes.get(parts[1]))
        if parts[0] == "entityDefs":
            node = {"fields": self.fields.get(parts[1]), "links": self.links.get(parts[1])}.get(parts[2])
            for p in parts[3:]:
                node = (node or {}).get(p)
            return _Resp(200, node or None)
        return _Resp(200)


def test_the_plan_names_the_entity_so_the_crm_stores_cassignmentdecline():
    assert [e["name"] for e in PLAN["entities"]] == ["AssignmentDecline"]
    assert applier.stored_entity_name("AssignmentDecline") == ad.ENTITY == "CAssignmentDecline"
    assert not [f["name"] for f in PLAN["fields"] if f.get("readOnly")]          # ruling 40
    assert {f["name"] for f in PLAN["fields"]} == {"reason", "declinedAt"}
    assert {(ln["link"], ln["entityForeign"]) for ln in PLAN["links"]} == {
        ("engagement", "CEngagement"), ("mentorProfile", "CMentorProfile"), ("declinedBy", "User")}
    # Every attribute the application reads or writes is one the plan builds.
    built = {"id", "name", "reason", "declinedAt"} | {
        ln["link"] + suffix for ln in PLAN["links"] for suffix in ("Id", "Name")}
    assert set(ad.SELECT.split(",")) <= built


def test_the_plan_dry_run_writes_nothing_and_says_what_it_would_build():
    crm = _PlanCrm()
    app = applier.Applier(crm, PLAN, apply=False)
    asyncio.run(app.run())
    assert not app.failed and crm.writes == []
    assert "create entity CAssignmentDecline (from name 'AssignmentDecline', type Base)" in app.actions
    assert "create link CAssignmentDecline.engagement -> CEngagement.assignmentDeclines (manyToOne)" in app.actions
    assert "create link CAssignmentDecline.mentorProfile -> CMentorProfile.assignmentDeclines (manyToOne)" in app.actions
    # User is a native entity: its side of the link gains the c prefix.
    assert "create link CAssignmentDecline.declinedBy -> User.cAssignmentDeclines (manyToOne)" in app.actions
    assert len([a for a in app.actions if a.startswith("create field")]) == 2


def test_the_plan_applies_reads_every_link_back_and_a_second_run_changes_nothing():
    crm = _PlanCrm()
    first = applier.Applier(crm, PLAN, apply=True)
    asyncio.run(first.run())
    assert not first.failed, first.failed
    for near, far in (("engagement", "CEngagement.assignmentDeclines"),
                      ("mentorProfile", "CMentorProfile.assignmentDeclines"),
                      ("declinedBy", "User.cAssignmentDeclines")):
        assert f"verified link CAssignmentDecline.{near} <-> {far}" in first.actions
    # Each link landed on the side the plan means.
    assert crm.links["CAssignmentDecline"]["engagement"]["entity"] == "CEngagement"
    assert crm.links["CEngagement"]["assignmentDeclines"]["entity"] == "CAssignmentDecline"
    assert crm.links["User"]["cAssignmentDeclines"]["entity"] == "CAssignmentDecline"
    built = len(crm.writes)
    second = applier.Applier(crm, PLAN, apply=True)
    asyncio.run(second.run())
    assert not second.failed, second.failed
    changed = [w for w in crm.writes[built:] if w[1] != "Admin/rebuild"]
    assert changed == []
    assert "entity CAssignmentDecline exists" in second.skipped
    assert len([s for s in second.skipped if s.startswith(("field ", "link "))]) == 5


def test_the_roles_script_grants_what_the_handoff_says():
    roles = _load("scripts/migrate_assignment_decline_roles.py", "decline_roles_under_test")
    assert roles.ENTITY == ad.ENTITY
    assert dict(roles.GRANTS) == {"CustomAppAPIRole": {"create": "yes", "read": "all"},
                                  "Client Assignment Role": {"read": "all"}}
    handoff = (ROOT / "cassignmentdecline-entity-crm-handoff.md").read_text()
    for word in ("AssignmentDecline", "CAssignmentDecline", "cAssignmentDeclines",
                 "scripts/apply_plan.sh bma crm-plans/assignment-decline.json",
                 "scripts/apply_plan.sh test crm-plans/assignment-decline.json",
                 "Sunday 17:00 UTC"):
        assert word in handoff


# --- the pages ------------------------------------------------------------------

def test_the_pages_keep_the_action_rules():
    cm = (ROOT / "sessions/frontend/app.js").read_text()
    start = cm.index("function statusAcceptDecline")
    block = cm[start:cm.index("function fmtDate", start)]
    assert "Decline the assignment" in block and '"Cancel"' in block
    # Never greyed out, never the browser's own dialogs (UI-8, UI-10).
    assert ".disabled" not in block and "confirm(" not in block.replace("uiConfirm(", "")
    assert "alert(" not in block and "prompt(" not in block
    assert "maxLength = declineLimit()" in block
    ca = (ROOT / "assignments/frontend/app.js").read_text()
    assert "declinedSentence" in ca and 'id="modalDeclines"' in (ROOT / "assignments/frontend/index.html").read_text()
    assert "Declined by" in ca and "No mentor has declined this client." in ca
