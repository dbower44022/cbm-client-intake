"""Role access for the grant record types (#153, Doug's answer 153.1).

``scripts/migrate_grant_schema.py`` makes Grant (``CGrant``), Grant Deliverable
(``CGrantDeliverable``) and Grant Report (``CGrantReport``) and gives no role
any access. This gives it, as ``cgrant-entities-crm-handoff.md`` section 7
says (Doug's ruling of 08-23-26), to one role:

    Sponsor Manager Role     create yes, read all, edit all, delete no, stream no
    (the Sponsor Management Team holds it)    the same on all three record types

* **Why these levels.** Funder Management reads and saves a grant and a
  deliverable as the signed-in person (``sessions/service.py``, ``create_grant``
  to ``update_deliverable``), after that person's own read of the funder has
  passed, exactly as it does a contribution; the role holds the same levels on
  ``CContribution``. Without read, the CRM leaves the record types out of what
  it tells that person, and the Grants tab says they are not built.
* **No delete.** The application has none: a grant that falls through is
  Declined or Cancelled.
* **Every other role: nothing**, the applications' own key (CustomAppAPIRole)
  included. Nothing in the application reads a grant under it. Nor does the
  Sponsor Manager Own Role get any: it has none on contributions either.

Idempotent and merge-only: a level already at or above the wanted one is left
alone, nothing is lowered or removed, and a role that may already delete is
named, not changed. A missing role is reported, not made. All three record
types must exist, or nothing is done. A dry run unless ``--apply`` is given.
Needs an Admin-type sign-in::

    PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/migrate_grant_roles.py           # dry run
    PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/migrate_grant_roles.py --apply   # apply

Order: the Business Mentors Association's CRM (153.1); any other CRM only with
Doug's go for it. Run after ``scripts/migrate_grant_schema.py --apply``.

Undo: Administration, Roles, Sponsor Manager Role, set the three record types
back to "not-set". Roles are configuration, so the nightly reset never undoes it.
"""

from __future__ import annotations

import asyncio
import os
import sys
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from assignments.auth import login_token  # noqa: E402
from core.espo import EspoClient  # noqa: E402
from scripts.espo_admin import save_role  # noqa: E402

ENTITIES = ("CGrant", "CGrantDeliverable", "CGrantReport")
LEVELS: dict[str, str] = {"create": "yes", "read": "all", "edit": "all"}
GRANTS: list[tuple[str, dict[str, str]]] = [("Sponsor Manager Role", LEVELS)]
ACTIONS = ("create", "read", "edit", "delete", "stream")
LEVEL_RANK: dict[str, int] = {"no": 0, "not-set": 0, "own": 1, "team": 2, "all": 3, "yes": 3}


def _rank(level: Any) -> int:
    return LEVEL_RANK.get(level, 0) if isinstance(level, str) else 0


def merged(current: Any, wanted: dict[str, str]) -> tuple[dict[str, Any], list[str]]:
    """(the role's levels for one record type after the change, what changes)."""
    current = dict(current) if isinstance(current, dict) else {}
    new, changes = dict(current), []
    for action, level in wanted.items():
        if _rank(current.get(action)) < _rank(level):
            new[action] = level
            changes.append(f"{action}: {current.get(action, '(not set)')} -> {level}")
    if changes:
        for action in ACTIONS:
            new.setdefault(action, "no")
    return new, changes


async def _find_role(client: EspoClient, name: str) -> dict[str, Any] | None:
    page = await client.list("Role", where=[{"type": "equals", "attribute": "name", "value": name}],
                             select="id,name", max_size=5)
    for row in page.get("list", []):
        if row.get("name") == name:
            return await client.get("Role", row["id"])
    return None


async def main() -> int:
    apply = "--apply" in sys.argv
    base = (os.environ.get("ESPO_ADMIN_BASE") or os.environ.get("ADMIN_BASE", "")).rstrip("/")
    user = os.environ.get("ESPO_ADMIN_USER") or os.environ.get("ADMIN_USER", "")
    password = os.environ.get("ESPO_ADMIN_PASS") or os.environ.get("ADMIN_PASS", "")
    if not (base and user and password):
        print("Set ESPO_ADMIN_BASE, ESPO_ADMIN_USER, ESPO_ADMIN_PASS.", file=sys.stderr)
        return 2
    name, token = await login_token(base, user, password, 30)
    client = EspoClient.for_user_token(base, name, token)
    profile = (await client.app_user()).get("user", {})
    if profile.get("type") != "admin":
        print(f"{user} is type={profile.get('type')} - role changes need an Admin-type account.", file=sys.stderr)
        return 2
    print(f"CRM:  {base}\nUser: {name} (type={profile.get('type')})")
    print(f"Mode: {'APPLY' if apply else 'DRY RUN - nothing will change'}\n")
    missing = []
    for entity in ENTITIES:
        meta = await client.metadata(f"entityDefs.{entity}")
        if not (isinstance(meta, dict) and meta.get("fields")):
            missing.append(entity)
    if missing:
        print(f"{', '.join(missing)}: not on this CRM - apply scripts/migrate_grant_schema.py first. "
              "Nothing was changed.", file=sys.stderr)
        return 2

    done: list[str] = []
    skipped: list[str] = []
    failed: list[str] = []
    touched = False
    for role_name, wanted in GRANTS:
        role = await _find_role(client, role_name)
        if role is None:
            failed.append(f"role '{role_name}' does not exist on this instance")
            continue
        data: dict[str, Any] = dict(role.get("data") or {})
        labels = []
        for entity in ENTITIES:
            new_map, changes = merged(data.get(entity), wanted)
            if _rank(new_map.get("delete")):
                print(f"Note: {role_name} may delete {entity} ('{new_map['delete']}'). The handoff "
                      "gives no delete; left as it is.\n")
            if not changes:
                skipped.append(f"{role_name}: {entity} already {new_map}")
                continue
            data[entity] = new_map
            labels.append(f"{role_name}: {entity} {{{', '.join(changes)}}}")
        if not labels:
            continue
        if not apply:
            done.extend(f"WOULD set {label}" for label in labels)
            continue
        # One save for the three, so the role never holds only some of them.
        try:
            stored = (await save_role(client, role, {"data": data})).get("data") or {}
        except Exception as exc:  # noqa: BLE001
            failed.extend(f"{label} - {exc}" for label in labels)
            continue
        touched = True
        for entity in ENTITIES:
            _, short = merged(stored.get(entity), wanted)
            if short:
                failed.append(f"{role_name}: {entity} - read-back is missing {short}: {stored.get(entity)}")
            else:
                done.append(f"{role_name}: {entity} reads back {stored[entity]}")

    if touched:
        resp = await client._request("POST", f"{client._base}/Admin/rebuild", op="rebuild", json_body={})
        (done if resp.status_code < 300 else failed).append(f"rebuild -> HTTP {resp.status_code}")
    elif not apply and done:
        done.append("WOULD rebuild")
    for title, rows in (("CHANGES", done), ("SKIPPED (already correct)", skipped), ("FAILED", failed)):
        if rows:
            print(f"{title}:")
            for row in rows:
                print(f"  {'!' if title == 'FAILED' else '-'} {row}")
            print()
    if not apply:
        print("Dry run only. Re-run with --apply to make these changes.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
