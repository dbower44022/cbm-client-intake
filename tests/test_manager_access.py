"""Partner and funder managers reach their own records (#111, phase 2).

``sessions/manager_access.py`` against an in-memory CRM: grant, revoke,
promote, the shared company or contact kept (PM2), the engagement-mentor
exception, team join and leave, the switch off, a CRM refusal reported and
not raised, the nightly pass, both domains, and the calls from the routes.
"""

from __future__ import annotations

import copy

import pytest
from fastapi.testclient import TestClient

from core import action_log
from core.config import get_settings
from core.espo import EspoError
from sessions import manager_access as ma
from sessions.config import PARTNER, SPONSOR

# link -> (target entity, how the fake resolves it)
_TARGET = {
    "additionalManagers": "CMentorProfile",
    "contacts": "Contact", "sponsorContacts": "Contact",
    "sessions": "CSession", "sponsorSessions": "CSession",
    "managedPartners": "CPartnerProfile", "comanagedPartners": "CPartnerProfile",
    "managedSponsors": "CSponsorProfile", "comanagedSponsors": "CSponsorProfile",
    "engagements1": "CEngagement", "engagements": "CEngagement",
    "engagementContacts": "Contact", "users": "User",
}


class FakeCRM:
    """Records by (entity, id); explicit relationship lists; users and teams."""

    def __init__(self):
        self.rec: dict[tuple[str, str], dict] = {}
        self.rel: dict[tuple[str, str, str], list[str]] = {}
        self.updates: list[tuple[str, str, dict]] = []
        self.refuse: set[tuple[str, str]] = set()

    def add(self, entity, rid, **fields):
        self.rec[(entity, rid)] = {"id": rid, **fields}

    def link(self, entity, rid, link, ids):
        self.rel[(entity, rid, link)] = list(ids)

    async def get(self, entity, rid, select=None):
        if (entity, rid) not in self.rec:
            raise EspoError(f"get {entity} failed: HTTP 404")
        return copy.deepcopy(self.rec[(entity, rid)])

    async def list(self, entity, select=None, max_size=50, offset=0, **kw):
        rows = [copy.deepcopy(v) for (e, _), v in self.rec.items() if e == entity]
        return {"list": rows[offset:offset + max_size], "total": len(rows)}

    async def find_one(self, entity, attr, value, select="id"):
        return next((copy.deepcopy(v) for (e, _), v in self.rec.items()
                     if e == entity and v.get(attr) == value), None)

    def _derived(self, entity, rid, link):
        if entity == "CMentorProfile" and link in ("managedPartners", "managedSponsors"):
            target = _TARGET[link]
            fk = "partnerManagerId" if target == "CPartnerProfile" else "cBMSponsorManagerId"
            return [i for (e, i), v in self.rec.items() if e == target and v.get(fk) == rid]
        if entity == "CMentorProfile" and link in ("comanagedPartners", "comanagedSponsors"):
            target = _TARGET[link]
            return [i for (e, i), _ in self.rec.items()
                    if e == target and rid in self.rel.get((e, i, "additionalManagers"), [])]
        if entity == "CMentorProfile" and link == "engagements1":
            return [i for (e, i), v in self.rec.items()
                    if e == "CEngagement" and v.get("mentorProfileId") == rid]
        if entity == "Team" and link == "users":
            return [i for (e, i), v in self.rec.items()
                    if e == "User" and rid in (v.get("teamsIds") or [])]
        return None

    async def list_related(self, entity, rid, link, select=None, max_size=200):
        if link not in _TARGET:
            raise EspoError(f"list {entity}/{link} failed: HTTP 404")
        ids = self._derived(entity, rid, link)
        if ids is None:
            ids = self.rel.get((entity, rid, link), [])
        target = _TARGET[link]
        return {"list": [copy.deepcopy(self.rec[(target, i)]) for i in ids
                         if (target, i) in self.rec]}

    async def update(self, entity, rid, payload):
        if (entity, rid) in self.refuse:
            raise EspoError(f"update {entity} failed: HTTP 403 Forbidden")
        self.updates.append((entity, rid, copy.deepcopy(payload)))
        self.rec[(entity, rid)].update(copy.deepcopy(payload))
        return self.rec[(entity, rid)]

    async def metadata(self, key):
        return None

    def stamps(self, entity, rid):
        return list(self.rec[(entity, rid)].get("assignedUsersIds") or [])

    def teams(self, uid):
        return list(self.rec[("User", uid)].get("teamsIds") or [])


def _world() -> FakeCRM:
    """OBCDC (P1): Sally (m1, u1) manages, Pat (m2, u2) is an additional
    manager; company A1, contacts C1 (primary) and C2, session S1. P3: Pat
    manages it, same company A1. E1: Pat mentors it, its contact is C2.
    F1: a funder Sally manages, company A5, contact C5, session S5."""
    crm = FakeCRM()
    crm.add("Team", "T-PM", name="Partner Manager Team")
    crm.add("Team", "T-SM", name="Sponsor Manager Team")
    crm.add("Team", "T-STAFF", name="Partner Management Team")
    for uid, name in (("u1", "sally"), ("u2", "pat"), ("u3", "ray"), ("u9", "zed")):
        crm.add("User", uid, name=name, teamsIds=[], teamsNames={}, defaultTeamId=None)
    crm.add("CMentorProfile", "m1", name="Sally Manager", assignedUsersIds=["u1"])
    crm.add("CMentorProfile", "m2", name="Pat Partner", assignedUsersIds=["u2"])
    crm.add("CMentorProfile", "m3", name="Ray Other", assignedUsersIds=["u3"])
    crm.add("CMentorProfile", "m4", name="No Login")
    crm.add("CPartnerProfile", "P1", name="OBCDC", partnerManagerId="m1",
            partnerCompanyId="A1", primaryPartnercontactId="C1", assignedUsersIds=["staff"])
    crm.link("CPartnerProfile", "P1", "additionalManagers", ["m2"])
    crm.link("CPartnerProfile", "P1", "contacts", ["C1", "C2"])
    crm.link("CPartnerProfile", "P1", "sessions", ["S1"])
    crm.add("CPartnerProfile", "P3", name="OBCDC Youth", partnerManagerId="m2",
            partnerCompanyId="A1", assignedUsersIds=["u2"])
    for ent, rid in (("Account", "A1"), ("Contact", "C1"), ("Contact", "C2"),
                     ("CSession", "S1"), ("Account", "A5"), ("Contact", "C5"),
                     ("CSession", "S5")):
        crm.add(ent, rid, assignedUsersIds=[])
    crm.add("CEngagement", "E1", name="Acme", mentorProfileId="m2",
            primaryEngagementContactId="C2")
    crm.add("CSponsorProfile", "F1", name="Fund", cBMSponsorManagerId="m1",
            sponsorCompanyId="A5", sponsorContactId="C5", assignedUsersIds=[])
    crm.link("CSponsorProfile", "F1", "sponsorContacts", ["C5"])
    crm.link("CSponsorProfile", "F1", "sponsorSessions", ["S5"])
    return crm


@pytest.fixture
def logged(monkeypatch):
    rows: list[dict] = []

    async def fake_log(**kw):
        rows.append(kw)
        return True

    monkeypatch.setattr(action_log, "log_action", fake_log)
    return rows


@pytest.fixture
def switch_on(monkeypatch):
    monkeypatch.setenv("MANAGER_OWN_ACCESS", "true")
    monkeypatch.setenv("ESPO_DRY_RUN", "false")
    monkeypatch.setenv("ESPO_API_KEY", "k")
    monkeypatch.setenv("ESPO_BASE_URL", "https://crm.example.org")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _admin(crm):
    async def factory():
        return crm
    return factory


async def _sync(crm, cfg=PARTNER, rid="P1", **kw):
    return await ma.sync_record(cfg, rid, client=crm, admin_factory=_admin(crm),
                                actor_id="ux", actor_name="The Boss", **kw)


# --- the switch ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_switch_off_does_nothing(monkeypatch, logged):
    monkeypatch.setenv("ESPO_DRY_RUN", "false")
    monkeypatch.setenv("ESPO_API_KEY", "k")
    get_settings.cache_clear()
    crm = _world()
    assert await _sync(crm) is None
    assert crm.updates == [] and logged == []
    summary = {"errors": 0}
    assert await ma.run_reconciliation(get_settings(), crm, summary) is None
    assert crm.updates == [] and summary == {"errors": 0}
    get_settings.cache_clear()


# --- grant ----------------------------------------------------------------------


@pytest.mark.asyncio
async def test_grant_stamps_every_record_and_joins_the_team(switch_on, logged):
    crm = _world()
    res = await _sync(crm)
    for ent, rid in (("Account", "A1"), ("Contact", "C1"), ("Contact", "C2"), ("CSession", "S1")):
        assert crm.stamps(ent, rid) == ["u1", "u2"], (ent, rid)
    # merge-only: the creator stamp on the partner stays
    assert crm.stamps("CPartnerProfile", "P1") == ["staff", "u1", "u2"]
    assert {g["name"]: g["records"] for g in res["granted"]} == {"Sally Manager": 5, "Pat Partner": 5}
    assert res["errors"] == [] and res["revoked"] == []
    assert crm.teams("u1") == ["T-PM"] and crm.teams("u2") == ["T-PM"]
    assert {j["name"] for j in res["teamJoined"]} == {"Sally Manager", "Pat Partner"}
    # history: one row on the partner, one per team change on the profile
    access = [r for r in logged if r["action"] == action_log.ACT_MANAGER_ACCESS]
    assert len(access) == 1 and access[0]["parent_id"] == "P1"
    assert access[0]["details"]["fields"]["managerAccess"] == {
        "from": [], "to": ["Pat Partner", "Sally Manager"]}
    assert access[0]["actor_name"] == "The Boss"
    teams = [r for r in logged if r["action"] == action_log.ACT_TEAMS_CHANGED]
    assert {r["parent_id"] for r in teams} == {"m1", "m2"}
    assert teams[0]["details"]["fields"]["teams"] == {"from": [], "to": ["Partner Manager Team"]}
    # a second call finds nothing to do
    logged.clear()
    again = await _sync(crm)
    assert again["granted"] == [] and again["teamJoined"] == [] and logged == []


@pytest.mark.asyncio
async def test_funder_domain_works_the_same_way(switch_on, logged):
    crm = _world()
    res = await _sync(crm, SPONSOR, "F1")
    for ent, rid in (("CSponsorProfile", "F1"), ("Account", "A5"),
                     ("Contact", "C5"), ("CSession", "S5")):
        assert crm.stamps(ent, rid) == ["u1"], (ent, rid)
    assert crm.teams("u1") == ["T-SM"] and res["errors"] == []


@pytest.mark.asyncio
async def test_a_manager_with_no_login_contributes_nothing(switch_on, logged):
    crm = _world()
    crm.rec[("CPartnerProfile", "P1")]["partnerManagerId"] = "m4"
    crm.link("CPartnerProfile", "P1", "additionalManagers", [])
    res = await _sync(crm)
    assert res["granted"] == [] and crm.updates == []


# --- revoke (PM2) -----------------------------------------------------------------


def _stamped(crm, uids=("u1", "u2")):
    for ent, rid in (("CPartnerProfile", "P1"), ("Account", "A1"), ("Contact", "C1"),
                     ("Contact", "C2"), ("CSession", "S1")):
        crm.rec[(ent, rid)]["assignedUsersIds"] = list(uids)
    for uid in uids:
        crm.rec[("User", uid)].update(teamsIds=["T-PM"], teamsNames={"T-PM": "Partner Manager Team"})


@pytest.mark.asyncio
async def test_removal_ends_access_but_keeps_what_is_reached_another_way(switch_on, logged):
    """Pat is removed from OBCDC. Pat still manages P3 (same company A1) and
    mentors E1 (contact C2): those stay; everything else goes, their own
    session included. Pat still manages a partner, so stays in the team."""
    crm = _world()
    _stamped(crm)
    crm.link("CPartnerProfile", "P1", "additionalManagers", [])  # the change happened
    res = await _sync(crm, previous_profile_ids=["m2"])
    assert crm.stamps("CPartnerProfile", "P1") == ["u1"]
    assert crm.stamps("CSession", "S1") == ["u1"]
    assert crm.stamps("Contact", "C1") == ["u1"]
    assert crm.stamps("Account", "A1") == ["u1", "u2"]  # P3's company
    assert crm.stamps("Contact", "C2") == ["u1", "u2"]  # E1's contact
    assert res["revoked"] == [{"login": "u2", "profileId": "m2", "name": "Pat Partner", "records": 3}]
    assert {(k["entity"], k["id"]) for k in res["kept"]} == {("Account", "A1"), ("Contact", "C2")}
    assert crm.teams("u2") == ["T-PM"] and res["teamLeft"] == []
    row = next(r for r in logged if r["action"] == action_log.ACT_MANAGER_ACCESS)
    assert row["details"]["fields"]["managerAccess"] == {
        "from": ["Pat Partner", "Sally Manager"], "to": ["Sally Manager"]}
    assert "access ended for Pat Partner (3 records)" in row["summary"]


@pytest.mark.asyncio
async def test_removal_of_someone_managing_nothing_else_leaves_the_team(switch_on, logged):
    crm = _world()
    _stamped(crm)
    del crm.rec[("CPartnerProfile", "P3")]
    del crm.rec[("CEngagement", "E1")]
    crm.rec[("User", "u2")].update(teamsIds=["T-STAFF", "T-PM"], defaultTeamId="T-PM",
                                    teamsNames={"T-STAFF": "Partner Management Team",
                                                "T-PM": "Partner Manager Team"})
    crm.link("CPartnerProfile", "P1", "additionalManagers", [])
    res = await _sync(crm, previous_profile_ids=["m2"])
    for ent, rid in (("Account", "A1"), ("Contact", "C1"), ("Contact", "C2"), ("CSession", "S1")):
        assert crm.stamps(ent, rid) == ["u1"], (ent, rid)
    # out of the manager team, the staff team kept, the default team still valid
    assert crm.teams("u2") == ["T-STAFF"]
    assert crm.rec[("User", "u2")]["defaultTeamId"] == "T-STAFF"
    assert res["teamLeft"][0]["name"] == "Pat Partner"
    row = next(r for r in logged if r["action"] == action_log.ACT_TEAMS_CHANGED)
    assert row["parent_id"] == "m2" and row["details"]["fields"]["teams"] == {
        "from": ["Partner Management Team", "Partner Manager Team"],
        "to": ["Partner Management Team"]}


@pytest.mark.asyncio
async def test_a_managers_own_mentor_contact_is_kept(switch_on, logged):
    crm = _world()
    _stamped(crm)
    crm.rec[("CMentorProfile", "m2")]["contactRecordId"] = "C1"
    crm.link("CPartnerProfile", "P1", "additionalManagers", [])
    await _sync(crm, previous_profile_ids=["m2"])
    assert crm.stamps("Contact", "C1") == ["u1", "u2"]


@pytest.mark.asyncio
async def test_a_login_still_managing_through_another_profile_is_not_revoked(switch_on, logged):
    """One login on two profiles (a data fault): removing one profile must not
    take the login off while the other still manages the record."""
    crm = _world()
    _stamped(crm)
    crm.add("CMentorProfile", "m2b", name="Pat Duplicate", assignedUsersIds=["u2"])
    crm.link("CPartnerProfile", "P1", "additionalManagers", ["m2b"])
    res = await _sync(crm, previous_profile_ids=["m2"])
    assert res["revoked"] == [] and crm.stamps("CSession", "S1") == ["u1", "u2"]


# --- promote ----------------------------------------------------------------------


@pytest.mark.asyncio
async def test_promote_keeps_the_former_manager_as_additional(switch_on, logged):
    """Make primary: Pat becomes manager, Sally stays as an additional manager
    (ruling 10-12-26) — nobody loses access."""
    crm = _world()
    _stamped(crm)
    crm.rec[("CPartnerProfile", "P1")]["partnerManagerId"] = "m2"
    crm.link("CPartnerProfile", "P1", "additionalManagers", ["m1"])
    res = await _sync(crm)
    assert res["revoked"] == [] and res["granted"] == []
    assert crm.stamps("CSession", "S1") == ["u1", "u2"]


# --- failures are reported, never raised ------------------------------------------


@pytest.mark.asyncio
async def test_a_crm_refusal_is_reported_and_the_rest_still_applies(switch_on, logged):
    crm = _world()
    crm.refuse.add(("Account", "A1"))
    res = await _sync(crm)
    assert any("Account A1" in e for e in res["errors"])
    assert crm.stamps("Contact", "C1") == ["u1", "u2"]
    assert {g["records"] for g in res["granted"]} == {4}
    assert ma.warning(res).startswith("Saved.")


@pytest.mark.asyncio
async def test_no_admin_sign_in_is_reported(switch_on, logged):
    crm = _world()
    res = await ma.sync_record(PARTNER, "P1", client=crm, admin_factory=None,
                               reach=ma.Reach(crm, None))
    assert crm.stamps("CSession", "S1") == ["u1", "u2"]  # stamps still given
    assert any("provisioning administrator" in e for e in res["errors"])


@pytest.mark.asyncio
async def test_a_missing_team_is_reported(switch_on, logged, monkeypatch):
    monkeypatch.setenv("PARTNER_MANAGER_TEAM_NAME", "No Such Team")
    get_settings.cache_clear()
    crm = _world()
    res = await _sync(crm)
    assert any("does not exist" in e for e in res["errors"])


@pytest.mark.asyncio
async def test_an_unreadable_record_never_raises(switch_on, logged):
    crm = _world()
    res = await _sync(crm, rid="NOPE")
    assert res["errors"] and crm.updates == []


# --- a new session ----------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_new_session_carries_every_manager(switch_on, logged):
    crm = _world()
    crm.add("CSession", "S2", assignedUsersIds=["u1"])
    res = await ma.stamp_new_session(PARTNER, "P1", "S2", client=crm, admin_factory=_admin(crm))
    assert crm.stamps("CSession", "S2") == ["u1", "u2"]
    assert crm.stamps("Contact", "C1") == []  # only the session
    assert res["teamJoined"] == []
    row = next(r for r in logged if r["action"] == action_log.ACT_MANAGER_ACCESS)
    assert row["summary"].startswith("Manager access on the new session:")


# --- the nightly pass ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_nightly_grants_joins_and_clears_the_team_but_never_removes_a_stamp(switch_on, logged):
    crm = _world()
    # zed (u9) is in the manager team but manages nothing; his stamp on S1
    # (an Ambassador report, say) must stay.
    crm.rec[("User", "u9")].update(teamsIds=["T-PM"], teamsNames={"T-PM": "Partner Manager Team"})
    crm.rec[("CSession", "S1")]["assignedUsersIds"] = ["u9"]
    summary = {"errors": 0}
    said = await ma.run_reconciliation(get_settings(), crm, summary, admin_factory=_admin(crm))
    assert crm.stamps("CSession", "S1") == ["u9", "u1", "u2"]
    assert crm.teams("u9") == []
    assert crm.teams("u1") == ["T-PM", "T-SM"]  # Sally manages a partner and a funder
    assert crm.teams("u2") == ["T-PM"]
    assert summary["managerRecords"] == 3  # P1, P3, F1
    assert summary["managerTeamLeft"] == 1 and summary["managerTeamJoined"] == 3
    assert summary["errors"] == 0
    assert "zed (Partner Manager Team)" in said["left"]
    assert "Sally Manager on OBCDC" in said["granted"]
    nightly = [r for r in logged if r["action"] == action_log.ACT_MANAGER_ACCESS]
    assert nightly and all(r["actor_name"] == ma.JOB for r in nightly)


@pytest.mark.asyncio
async def test_stamp_reconciliation_runs_the_manager_phase(switch_on, logged, monkeypatch):
    from assignments import stamps

    seen = []

    async def fake_run(settings, client, summary, **kw):
        seen.append(client)
        summary["managerRecords"] = 0

    monkeypatch.setattr(ma, "run_reconciliation", fake_run)
    crm = _world()
    summary = await stamps.run_stamp_reconciliation(get_settings(), client=crm)
    assert seen == [crm] and "managerRecords" in summary


# --- the routes call the engine ------------------------------------------------------

_USER = {"userId": "ux", "userName": "boss", "name": "The Boss", "isAdmin": True, "token": "t"}


class _RouteClient(FakeCRM):
    async def relate(self, *a):
        pass

    async def unrelate(self, *a):
        pass


@pytest.fixture
def routed(monkeypatch):
    from core.app import create_app
    from forms import info_request

    calls: list[dict] = []

    async def fake_sync(cfg, record_id, **kw):
        calls.append({"entity": cfg.parent_entity, "id": record_id,
                      "previous": list(kw.get("previous_profile_ids") or [])})
        return {"granted": [], "revoked": [], "kept": [], "teamJoined": [], "teamLeft": [],
                "errors": ["boom"], "records": 1, "changed": 0}

    grants: list[tuple] = []

    async def fake_grants(settings, entity, rid, **kw):
        grants.append((entity, rid))

    monkeypatch.setattr(ma, "sync_record", fake_sync)

    async def fake_save(client, entity, rid, changes):
        await client.update(entity, rid, dict(changes))
        return {"entity": entity, "id": rid, "saved": list(changes)}

    monkeypatch.setattr("sessions.router.details_svc.save_details", fake_save)
    monkeypatch.setattr("sessions.router.doc_grants.sync_record_grants_safe", fake_grants)
    crm = _world()
    crm.__class__ = _RouteClient
    monkeypatch.setattr("sessions.router.current_user", lambda request, key=None: _USER)
    monkeypatch.setattr("sessions.router.client_for", lambda settings, u: crm)
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    get_settings.cache_clear()
    app = create_app([info_request.SPEC])
    with TestClient(app) as c:
        yield c, calls, grants, crm
    get_settings.cache_clear()


def test_remove_route_passes_the_removed_manager(routed, logged):
    c, calls, grants, _ = routed
    r = c.delete("/partnersessions/api/records/P1/comentors/m2")
    assert r.status_code == 200, r.text
    assert calls == [{"entity": "CPartnerProfile", "id": "P1", "previous": ["m2"]}]
    assert r.json()["managerAccess"]["errors"] == ["boom"]
    assert r.json()["warning"].startswith("Saved.")


def test_add_and_promote_routes_call_the_engine(routed, logged):
    c, calls, _, _ = routed
    assert c.post("/sponsorsessions/api/records/F1/comentors",
                  json={"mentorProfileId": "m2"}).status_code == 200
    assert calls[-1] == {"entity": "CSponsorProfile", "id": "F1", "previous": []}


def test_details_manager_change_passes_the_previous_manager_and_syncs_drive(routed, logged):
    c, calls, grants, crm = routed
    r = c.put("/partnersessions/api/details/CPartnerProfile/P1",
              json={"changes": {"partnerManagerId": "m3"}})
    assert r.status_code == 200, r.text
    assert calls == [{"entity": "CPartnerProfile", "id": "P1", "previous": ["m1"]}]
    assert grants == [("CPartnerProfile", "P1")]
    # a save that does not touch the manager calls neither
    calls.clear(); grants.clear()
    c.put("/partnersessions/api/details/CPartnerProfile/P1", json={"changes": {"name": "X"}})
    assert calls == [] and grants == []


def test_client_management_never_calls_the_engine(routed, logged):
    c, calls, _, crm = routed
    crm.add("CEngagement", "E9", assignedUsersIds=[], mentorProfileId="m1")
    c.delete("/mentorsessions/api/records/E9/comentors/m2")
    assert calls == []


def test_removal_row_uses_the_domains_own_word(routed, logged):
    """#111: a partner or funder record's History said "Co-mentor removed."
    beside "Additional manager added."; only Client Management says co-mentor."""
    c, _, _, crm = routed
    crm.add("CEngagement", "E9", assignedUsersIds=[], mentorProfileId="m1")
    said = {}
    for app, rid in (("partnersessions", "P1"), ("sponsorsessions", "F1"),
                     ("mentorsessions", "E9")):
        logged.clear()
        assert c.post(f"/{app}/api/records/{rid}/comentors",
                      json={"mentorProfileId": "m2"}).status_code == 200
        assert c.delete(f"/{app}/api/records/{rid}/comentors/m2").status_code == 200
        said[app] = [r["summary"] for r in logged
                     if r["summary"].endswith(("added.", "removed."))]
    assert said["partnersessions"] == ["Additional manager added.", "Additional manager removed."]
    assert said["sponsorsessions"] == said["partnersessions"]   # never differ
    assert said["mentorsessions"] == ["Co-mentor added.", "Co-mentor removed."]


@pytest.mark.asyncio
async def test_create_session_stamps_a_partner_session(monkeypatch):
    from sessions import service

    seen = []

    async def fake_stamp(cfg, parent_id, session_id, **kw):
        seen.append((cfg.parent_entity, parent_id, session_id))
        return {"granted": [], "revoked": [], "kept": [], "teamJoined": [], "teamLeft": [],
                "errors": [], "records": 1, "changed": 1}

    monkeypatch.setattr(ma, "stamp_new_session", fake_stamp)

    class C(FakeCRM):
        async def create(self, entity, payload):
            self.add(entity, "S9", **payload)
            return {"id": "S9", **payload}

    crm = C()
    crm.add("CPartnerProfile", "P1", name="OBCDC")
    monkeypatch.setattr(service, "get_session", lambda client, sid: crm.get("CSession", sid))
    session = await service.create_session(PARTNER, crm, "P1", {"name": "Kickoff"}, [],
                                           owner_user_id="u1")
    assert seen == [("CPartnerProfile", "P1", "S9")]
    assert session["managerAccess"]["changed"] == 1
