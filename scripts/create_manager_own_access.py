"""Partner and funder managers reach their own records — the CRM change of
phase 1 (``prds/partner-manager-access-plan.md``; handoff
``partner-manager-own-access-crm-handoff.md``; rulings PM1 to PM4, Doug's
option A of 12-09-26 for Multiple Assigned Users).

What it makes, in this order:

1. **Multiple Assigned Users** on ``CPartnerProfile`` and ``CSponsorProfile``
   where it is off. A record whose single ``assignedUser`` is filled is read
   FIRST, because once the setting is on the CRM no longer reads that field;
   after the switch the same person is merged into ``assignedUsers``.
2. **Partner Manager Own Role** and **Sponsor Manager Own Role**: for the
   role's own record type read, edit and stream at *own*, no create, no
   delete; for ``Account``, ``Contact`` and ``CSession`` create, and read,
   edit and stream at *own*, no delete. Assignment Permission *all*. Nothing
   else.
3. **Partner Manager Team** and **Sponsor Manager Team**, each holding its
   role and no members (the application adds members in phase 2).

Dry run by default: reads the CRM and prints what it would do. ``--apply``
makes the change and reads every piece back. Idempotent: what is already as
the handoff says is left alone. A team or role of the same name that differs
from the handoff is never changed: the difference is reported and nothing at
all is applied. Runs as the administrator (``.env`` parsed, never sourced)::

    PYTHONPATH=. uv run python scripts/run_with_admin.py \\
      --env ~/.config/cbm-bma/bma.env scripts/create_manager_own_access.py           # dry run
    PYTHONPATH=. uv run python scripts/run_with_admin.py \\
      --env ~/.config/cbm-bma/bma.env scripts/create_manager_own_access.py --apply   # apply
"""

from __future__ import annotations

import asyncio
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ACTIONS = ("create", "read", "edit", "delete", "stream")
MAU_ENTITIES = ("CPartnerProfile", "CSponsorProfile")
SHARED_GRANT = {"create": "yes", "read": "own", "edit": "own", "delete": "no", "stream": "own"}
OWN_RECORD_GRANT = {"create": "no", "read": "own", "edit": "own", "delete": "no", "stream": "own"}
#: Permissions the role sets besides its scopes. Assignment ``all``: the
#: application stamps every manager of a partner on its sessions, contacts
#: and company, so a manager's own save carries other people's logins.
ROLE_PERMISSIONS = {
    "assignmentPermission": "all",
    "userPermission": "no",
    "exportPermission": "no",
    "massUpdatePermission": "no",
    "portalPermission": "no",
}


@dataclass(frozen=True)
class Domain:
    record: str
    role: str
    team: str
    word: str


DOMAINS = (
    Domain("CPartnerProfile", "Partner Manager Own Role", "Partner Manager Team", "partner"),
    Domain("CSponsorProfile", "Sponsor Manager Own Role", "Sponsor Manager Team", "funder"),
)


def wanted_data(domain: Domain) -> dict[str, dict[str, str]]:
    return {
        domain.record: dict(OWN_RECORD_GRANT),
        "Account": dict(SHARED_GRANT),
        "Contact": dict(SHARED_GRANT),
        "CSession": dict(SHARED_GRANT),
    }


def wanted_role(domain: Domain) -> dict[str, Any]:
    return {"name": domain.role, **ROLE_PERMISSIONS, "data": wanted_data(domain)}


def team_description(domain: Domain) -> str:
    return (f"Every person named manager or additional manager of a {domain.word}. "
            f"Kept by the application; never edited by hand. Its role reaches only "
            f"the {domain.word}s the person manages.")


def _level(value: Any) -> str:
    return "no" if value in (None, "", "not-set") else str(value)


def _scope_map(value: Any) -> dict[str, str]:
    value = value if isinstance(value, dict) else {}
    return {a: _level(value.get(a)) for a in ACTIONS}


def _grants_anything(value: Any) -> bool:
    if value is True:
        return True
    if isinstance(value, dict):
        return any(_level(v) != "no" for v in value.values())
    return _level(value) != "no"


def role_differences(live: dict[str, Any], domain: Domain) -> list[str]:
    """How a live role of the handoff's name differs from the handoff; empty
    when it is exactly the handoff's role (not-set read as no)."""
    out: list[str] = []
    for key, want in ROLE_PERMISSIONS.items():
        if _level(live.get(key)) != want:
            out.append(f"{key} is {live.get(key)!r}, the handoff says {want!r}")
    data = live.get("data") or {}
    want_data = wanted_data(domain)
    for scope, want in want_data.items():
        have = _scope_map(data.get(scope))
        if have != want:
            out.append(f"{scope} is {have}, the handoff says {want}")
    for scope, value in sorted(data.items()):
        if scope not in want_data and _grants_anything(value):
            out.append(f"{scope} is granted ({value}); the handoff grants nothing there")
    for scope, rules in sorted((live.get("fieldData") or {}).items()):
        if rules:
            out.append(f"{scope} carries field rules; the handoff sets none")
    return out


def team_differences(live: dict[str, Any], role_id: Optional[str], domain: Domain) -> list[str]:
    roles = sorted(live.get("rolesIds") or [])
    if role_id is None:
        return [f"the team exists but {domain.role!r} does not; the team holds "
                f"{sorted((live.get('rolesNames') or {}).values()) or 'no role'}"]
    if roles != [role_id]:
        return [f"the team holds {sorted((live.get('rolesNames') or {}).values()) or 'no role'}; "
                f"the handoff says {domain.role!r} only"]
    return []


@dataclass
class State:
    """What the CRM holds, read before anything is planned."""
    mau_on: dict[str, bool] = field(default_factory=dict)
    single_assignees: dict[str, list[tuple[str, str]]] = field(default_factory=dict)
    roles: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    teams: dict[str, list[dict[str, Any]]] = field(default_factory=dict)


@dataclass
class Plan:
    actions: list[tuple[str, Any]] = field(default_factory=list)
    already: list[str] = field(default_factory=list)
    refusals: list[str] = field(default_factory=list)


def plan_changes(state: State) -> Plan:
    """The changes the handoff needs, given what the CRM holds. Pure."""
    plan = Plan()
    for entity in MAU_ENTITIES:
        if state.mau_on.get(entity):
            plan.already.append(f"{entity}: Multiple Assigned Users already on")
        else:
            plan.actions.append(("mau", entity))
    for domain in DOMAINS:
        roles = state.roles.get(domain.role) or []
        role_id: Optional[str] = None
        if len(roles) > 1:
            plan.refusals.append(f"{domain.role!r}: {len(roles)} roles carry this name")
        elif roles:
            diff = role_differences(roles[0], domain)
            if diff:
                plan.refusals.extend(f"{domain.role!r}: {d}" for d in diff)
            else:
                role_id = roles[0]["id"]
                plan.already.append(f"{domain.role!r} already as the handoff says")
        else:
            plan.actions.append(("role", domain))
        teams = state.teams.get(domain.team) or []
        if len(teams) > 1:
            plan.refusals.append(f"{domain.team!r}: {len(teams)} teams carry this name")
        elif teams:
            if not roles:
                diff = team_differences(teams[0], None, domain)
            elif role_id is None:
                continue  # the role itself is refused; already reported
            else:
                diff = team_differences(teams[0], role_id, domain)
            if diff:
                plan.refusals.extend(f"{domain.team!r}: {d}" for d in diff)
            else:
                plan.already.append(f"{domain.team!r} already holds {domain.role!r}")
        elif roles and role_id is None:
            continue  # the team waits on its refused role
        else:
            plan.actions.append(("team", domain))
    return plan


def describe(action: tuple[str, Any], state: State) -> str:
    kind, what = action
    if kind == "mau":
        n = len(state.single_assignees.get(what) or [])
        return (f"{what}: turn on Multiple Assigned Users; copy the single assigned user "
                f"of {n} record{'s' if n != 1 else ''} into assigned users")
    if kind == "role":
        grants = "; ".join(f"{s} {g}" for s, g in wanted_data(what).items())
        return (f"create role {what.role!r}: Assignment Permission all, export no, "
                f"mass update no, portal no, user no; {grants}")
    return f"create team {what.team!r} holding {what.role!r}, no members"


# --- CRM side -------------------------------------------------------------------

async def _named(client: Any, entity: str, name: str) -> list[dict[str, Any]]:
    page = await client.list(entity, select="id,name", max_size=10,
                             where=[{"type": "equals", "attribute": "name", "value": name}])
    return [await client.get(entity, row["id"])
            for row in (page or {}).get("list") or [] if row.get("name") == name]


async def _single_assignees(client: Any, entity: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    offset = 0
    while True:
        page = await client.list(entity, select="id,assignedUserId", max_size=200, offset=offset,
                                 where=[{"type": "isNotNull", "attribute": "assignedUserId"}])
        rows = (page or {}).get("list") or []
        out += [(r["id"], r["assignedUserId"]) for r in rows if r.get("assignedUserId")]
        offset += len(rows)
        if not rows or offset >= int((page or {}).get("total") or 0):
            return out


async def _mau_on(client: Any, entity: str) -> bool:
    scope = await client.metadata(f"scopes.{entity}") or {}
    fields = await client.metadata(f"entityDefs.{entity}.fields") or {}
    return bool(scope.get("assignedUsers")) and "assignedUsers" in fields


async def read_state(client: Any) -> State:
    state = State()
    for entity in MAU_ENTITIES:
        state.mau_on[entity] = await _mau_on(client, entity)
        state.single_assignees[entity] = (
            [] if state.mau_on[entity] else await _single_assignees(client, entity))
    for domain in DOMAINS:
        state.roles[domain.role] = await _named(client, "Role", domain.role)
        state.teams[domain.team] = await _named(client, "Team", domain.team)
    return state


async def _turn_on_mau(client: Any, entity: str, keep: list[tuple[str, str]]) -> list[str]:
    resp = await client._request("POST", f"{client._base}/EntityManager/action/updateEntity",
                                 op=f"assignedUsers on {entity}",
                                 json_body={"name": entity, "assignedUsers": True})
    if resp.status_code >= 300:
        return [f"{entity}: turning on Multiple Assigned Users -> HTTP {resp.status_code}"]
    if not await _mau_on(client, entity):
        return [f"{entity}: read-back says Multiple Assigned Users is still off"]
    failed: list[str] = []
    for record_id, user_id in keep:
        rec = await client.get(entity, record_id, select="id,assignedUsersIds")
        have = list(rec.get("assignedUsersIds") or [])
        if user_id not in have:
            await client.update(entity, record_id, {"assignedUsersIds": have + [user_id]})
            rec = await client.get(entity, record_id, select="id,assignedUsersIds")
            if user_id not in (rec.get("assignedUsersIds") or []):
                failed.append(f"{entity}/{record_id}: assigned user {user_id} did not read back")
    return failed


async def apply_plan(client: Any, plan: Plan, state: State) -> list[str]:
    """Make the planned changes in order; returns what failed."""
    failed: list[str] = []
    role_ids = {d.role: rs[0]["id"] for d in DOMAINS
                if len(rs := state.roles.get(d.role) or []) == 1}
    for kind, what in plan.actions:
        if kind == "mau":
            failed += await _turn_on_mau(client, what, state.single_assignees.get(what) or [])
        elif kind == "role":
            created = await client.create("Role", wanted_role(what))
            role_ids[what.role] = created["id"]
            diff = role_differences(await client.get("Role", created["id"]), what)
            failed += [f"{what.role!r} read back: {d}" for d in diff]
        else:
            role_id = role_ids.get(what.role)
            if not role_id:
                failed.append(f"{what.team!r} not created: {what.role!r} has no id")
                continue
            created = await client.create("Team", {"name": what.team,
                                                   "description": team_description(what),
                                                   "rolesIds": [role_id]})
            diff = team_differences(await client.get("Team", created["id"]), role_id, what)
            failed += [f"{what.team!r} read back: {d}" for d in diff]
    return failed


async def print_read_back(client: Any) -> None:
    print("READ-BACK:")
    for entity in MAU_ENTITIES:
        print(f"  - {entity}: Multiple Assigned Users {'on' if await _mau_on(client, entity) else 'OFF'}")
    for domain in DOMAINS:
        for role in await _named(client, "Role", domain.role):
            print(f"  - {domain.role!r}: assignmentPermission {role.get('assignmentPermission')}")
            for scope in wanted_data(domain):
                print(f"      {scope}: {_scope_map((role.get('data') or {}).get(scope))}")
        for team in await _named(client, "Team", domain.team):
            print(f"  - {domain.team!r}: roles {sorted((team.get('rolesNames') or {}).values())}")


async def main(apply: bool) -> int:
    from espo_admin import connect  # noqa: PLC0415 — only the live run needs a login

    client, me = await connect(dict(os.environ))
    if me.get("type") != "admin":
        print(f"{me.get('userName')} is type={me.get('type')}; this needs an Admin-type login.",
              file=sys.stderr)
        return 2
    print(f"CRM:  {client._base.rsplit('/api/', 1)[0]} as {me.get('userName')}")  # noqa: SLF001
    print(f"Mode: {'APPLY' if apply else 'DRY RUN - nothing will change'}\n")
    state = await read_state(client)
    plan = plan_changes(state)
    for title, rows in (("ALREADY AS THE HANDOFF SAYS", plan.already),
                        ("REFUSED (differs from the handoff; nothing will be applied)", plan.refusals),
                        ("CHANGES" if apply else "WOULD", [describe(a, state) for a in plan.actions])):
        if rows:
            print(f"{title}:")
            for row in rows:
                print(f"  - {row}")
            print()
    if plan.refusals:
        return 1
    if not plan.actions:
        print("Nothing to do.")
        return 0
    if not apply:
        print("Dry run only. Re-run with --apply to make these changes.")
        return 0
    failed = await apply_plan(client, plan, state)
    await print_read_back(client)
    if failed:
        print("\nFAILED:")
        for row in failed:
            print(f"  ! {row}")
        return 1
    print("\nApplied and read back.")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main("--apply" in sys.argv[1:])))
