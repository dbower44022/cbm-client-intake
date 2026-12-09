"""The CRM change of partner manager access phase 1
(``scripts/create_manager_own_access.py``; plan § 5, phase 1)."""
from __future__ import annotations

import asyncio
import copy
import itertools
from types import SimpleNamespace
from typing import Any

from scripts import create_manager_own_access as m

PARTNER, FUNDER = m.DOMAINS


class FakeCRM:
    """Just enough of EspoClient: Role and Team records, two scopes, records
    with a single assigned user, the updateEntity action."""

    _base = "https://crm.example/api/v1"

    def __init__(self, mau: bool = False, single: dict[str, list[tuple[str, str]]] | None = None):
        self.ids = (f"id{i}" for i in itertools.count())
        self.rows: dict[str, dict[str, dict[str, Any]]] = {"Role": {}, "Team": {}}
        self.mau = {e: mau for e in m.MAU_ENTITIES}
        for entity in m.MAU_ENTITIES:
            self.rows[entity] = {}
            for rid, uid in (single or {}).get(entity, []):
                self.rows[entity][rid] = {"id": rid, "assignedUserId": uid, "assignedUsersIds": []}
        self.writes: list[str] = []

    async def metadata(self, key: str) -> Any:
        kind, entity = key.split(".")[0], key.split(".")[1]
        if kind == "scopes":
            return {"assignedUsers": self.mau[entity]}
        return {"assignedUsers": {}} if self.mau[entity] else {"assignedUser": {}}

    async def list(self, entity, *, select=None, max_size=50, offset=0, where=None):
        rows = list(self.rows[entity].values())
        for w in where or []:
            if w["type"] == "equals":
                rows = [r for r in rows if r.get(w["attribute"]) == w["value"]]
            elif w["type"] == "isNotNull":
                rows = [r for r in rows if r.get(w["attribute"])]
        return {"total": len(rows), "list": copy.deepcopy(rows[offset:offset + max_size])}

    async def get(self, entity, record_id, select=None):
        row = copy.deepcopy(self.rows[entity][record_id])
        if entity == "Team":
            row["rolesNames"] = {r: self.rows["Role"][r]["name"] for r in row.get("rolesIds", [])}
        return row

    async def create(self, entity, payload):
        rid = next(self.ids)
        self.rows[entity][rid] = {"id": rid, **copy.deepcopy(payload)}
        self.writes.append(f"create {entity} {payload.get('name')}")
        return {"id": rid}

    async def update(self, entity, record_id, payload):
        self.rows[entity][record_id].update(copy.deepcopy(payload))
        self.writes.append(f"update {entity}/{record_id}")
        return {}

    async def _request(self, method, url, op=None, json_body=None):
        assert url.endswith("EntityManager/action/updateEntity")
        self.mau[json_body["name"]] = True
        # As EspoCRM does: the single field goes dark once the setting is on.
        for row in self.rows[json_body["name"]].values():
            row["assignedUserId"] = None
        self.writes.append(f"assignedUsers on {json_body['name']}")
        return SimpleNamespace(status_code=200, text="")


def run(coro):
    return asyncio.run(coro)


async def _plan(crm):
    state = await m.read_state(crm)
    return state, m.plan_changes(state)


def test_the_roles_grant_own_only_and_nothing_else():
    role = m.wanted_role(PARTNER)
    assert role["assignmentPermission"] == "all"
    assert set(role["data"]) == {"CPartnerProfile", "Account", "Contact", "CSession"}
    assert role["data"]["CPartnerProfile"] == {"create": "no", "read": "own", "edit": "own",
                                               "delete": "no", "stream": "own"}
    for scope in ("Account", "Contact", "CSession"):
        assert role["data"][scope] == {"create": "yes", "read": "own", "edit": "own",
                                       "delete": "no", "stream": "own"}
    assert set(m.wanted_role(FUNDER)["data"]) == {"CSponsorProfile", "Account", "Contact", "CSession"}
    assert all("all" not in g.values() for g in role["data"].values())


def test_a_bare_crm_plans_the_whole_change_in_order():
    state, plan = run(_plan(FakeCRM(single={"CPartnerProfile": [("p1", "u1")]})))
    kinds = [(k, getattr(w, "role", w)) for k, w in plan.actions]
    assert kinds == [("mau", "CPartnerProfile"), ("mau", "CSponsorProfile"),
                     ("role", PARTNER.role), ("team", PARTNER.role),
                     ("role", FUNDER.role), ("team", FUNDER.role)]
    assert not plan.refusals
    assert "copy the single assigned user of 1 record" in m.describe(plan.actions[0], state)


def test_dry_run_writes_nothing():
    crm = FakeCRM()
    run(_plan(crm))
    assert crm.writes == []


def test_apply_then_a_second_run_finds_nothing_to_do():
    crm = FakeCRM(single={"CPartnerProfile": [("p1", "u1")], "CSponsorProfile": [("s1", "u2")]})
    state, plan = run(_plan(crm))
    assert run(m.apply_plan(crm, plan, state)) == []
    # The single assignee survived the switch, in assigned users.
    assert crm.rows["CPartnerProfile"]["p1"]["assignedUsersIds"] == ["u1"]
    assert crm.rows["CSponsorProfile"]["s1"]["assignedUsersIds"] == ["u2"]
    team = next(t for t in crm.rows["Team"].values() if t["name"] == PARTNER.team)
    role = next(r for r in crm.rows["Role"].values() if r["name"] == PARTNER.role)
    assert team["rolesIds"] == [role["id"]]
    writes = len(crm.writes)
    _, again = run(_plan(crm))
    assert again.actions == [] and again.refusals == []
    assert len(again.already) == 6
    assert len(crm.writes) == writes


def test_a_differing_role_is_refused_not_changed():
    crm = FakeCRM(mau=True)
    role = m.wanted_role(PARTNER)
    role["data"]["CPartnerProfile"]["read"] = "all"
    role["data"]["CEngagement"] = {"read": "all"}
    run(crm.create("Role", role))
    crm.writes.clear()
    _, plan = run(_plan(crm))
    assert any("CPartnerProfile is" in r for r in plan.refusals)
    assert any("CEngagement is granted" in r for r in plan.refusals)
    # The team waits on its refused role; it is neither planned nor refused twice.
    assert ("team", PARTNER) not in plan.actions
    assert crm.writes == []


def test_not_set_reads_as_no():
    live = copy.deepcopy(m.wanted_role(PARTNER))
    live["userPermission"] = "not-set"
    live["data"]["Account"]["delete"] = "not-set"
    live["data"]["Lead"] = {"create": "no", "read": "no"}
    assert m.role_differences(live, PARTNER) == []


def test_a_team_with_another_role_is_refused():
    crm = FakeCRM(mau=True)
    other = run(crm.create("Role", {"name": "Partner Manager Role", "data": {}}))
    run(crm.create("Team", {"name": PARTNER.team, "rolesIds": [other["id"]]}))
    _, plan = run(_plan(crm))
    assert any(PARTNER.team in r and "Partner Manager Role" in r for r in plan.refusals)


def test_two_roles_of_one_name_are_refused():
    crm = FakeCRM(mau=True)
    run(crm.create("Role", m.wanted_role(FUNDER)))
    run(crm.create("Role", m.wanted_role(FUNDER)))
    _, plan = run(_plan(crm))
    assert any("2 roles carry this name" in r for r in plan.refusals)
