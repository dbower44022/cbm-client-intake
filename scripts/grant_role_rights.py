"""Give one role the rights Doug approved for it, on one named CRM (#153, #150).

Two changes, each run on its own because each has its own approval:

* ``--change funder-manager-reads`` (#153, Doug's 153.2, 12-29-26: "yes, give the
  role both rights, the Association first"). The Sponsor Manager Role gets
  ``CSponsorProfile`` stream ``all`` and ``CMentorProfile`` read ``all``, as the
  Partner Manager Role has them. Without them a funder manager's Reminders and a
  funder's History say that some items could not be read.
* ``--change assignment-templates`` (#150 (5), Doug's 150.3, 12-29-26: "let the
  Client Assignment Role read email templates, the Association first").
  ``EmailTemplate`` read ``all``: the templates have no team and no assigned user,
  so ``team`` and ``own`` would show none of them, and the assignment email opens
  empty.

**Merge-only.** One action of one record type is raised to the wanted level; a
level already at or above it is left alone, and nothing is lowered or removed. A
record type the role had no entry for gets ``no`` for the actions not asked for.
The read-back proves that every other entry and the field rules are unchanged.

**It runs only against the CRM it is told.** ``--target`` is the CRM's host name,
and the run stops before it signs in when the configured address is another one.

Dry run by default. Inside a deployed web container::

    ESPO_ADMIN_BASE="$ESPO_BASE_URL" ESPO_ADMIN_USER="$ESPO_PROVISION_USERNAME" \\
    ESPO_ADMIN_PASS="$ESPO_PROVISION_PASSWORD" PYTHONPATH=/app \\
    python scripts/grant_role_rights.py --change funder-manager-reads --target <crm host>
    ... --apply                      # write
    ... --undo '<the JSON the run printed>' [--apply]

Exit codes: 0 done, nothing to do, or a dry run; 1 the read-back disagreed or the
rebuild failed; 2 a credential, usage or guard problem, nothing written; 3 the CRM
could not be reached or refused, so run the dry run again to see the state.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.espo import EspoClient, EspoError  # noqa: E402
from scripts.espo_admin import (  # noqa: E402
    Refused, RoleRulesChanged, connect, credentials, load_env, object_field_data, save_role,
)

#: change -> (role, {record type: {action: the lowest level it must hold}})
CHANGES: dict[str, tuple[str, dict[str, dict[str, str]]]] = {
    "funder-manager-reads": ("Sponsor Manager Role", {
        "CSponsorProfile": {"stream": "all"}, "CMentorProfile": {"read": "all"}}),
    "assignment-templates": ("Client Assignment Role", {"EmailTemplate": {"read": "all"}}),
}
ACTIONS = ("create", "read", "edit", "delete")
LEVEL_RANK = {"no": 0, "not-set": 0, "own": 1, "team": 2, "all": 3, "yes": 3}


def rank(level: Any) -> int:
    return LEVEL_RANK.get(level, 0) if isinstance(level, str) else 0


def raised(data: dict[str, Any], wanted: dict[str, dict[str, str]],
           streams: dict[str, bool]) -> tuple[dict[str, Any], list[str]]:
    """The role's entries with the wanted levels merged in, and what changed."""
    new, changes = dict(data), []
    for scope, levels in wanted.items():
        entry = data.get(scope)
        if entry is True:
            raise Refused(f"{scope} is stored as 'true', which this script does not merge into. "
                          "Nothing was changed; a person looks.", code=2)
        now = dict(entry) if isinstance(entry, dict) else {}
        after = dict(now)
        for action, level in levels.items():
            if rank(now.get(action)) < rank(level):
                after[action] = level
                changes.append(f"{scope} {action}: {now.get(action, '(not set)')} -> {level}")
        if after == now:
            continue
        if not now:
            for action in ACTIONS + (("stream",) if streams.get(scope) else ()):
                after.setdefault(action, "no")
        new[scope] = after
    return new, changes


def before_entries(data: dict[str, Any], wanted: dict[str, Any]) -> dict[str, Any]:
    """Each touched entry as it is now; ``null`` where the role has none."""
    return {scope: data.get(scope) for scope in wanted}


def restored(data: dict[str, Any], text: str, wanted: dict[str, Any]) -> dict[str, Any]:
    try:
        old = json.loads(text)
    except json.JSONDecodeError as exc:
        raise Refused(f"--undo takes the JSON a run printed: {exc}", code=2) from exc
    if not isinstance(old, dict) or set(old) != set(wanted) or any(
            v is not None and v is not False and not isinstance(v, dict) for v in old.values()):
        raise Refused(f"--undo must name exactly {sorted(wanted)}, each an object, false or null.",
                      code=2)
    new = {k: v for k, v in data.items() if k not in old}
    new.update({k: v for k, v in old.items() if v is not None})
    return new


async def find_role(client: EspoClient, name: str) -> dict[str, Any]:
    page = await client.list("Role", where=[{"type": "equals", "attribute": "name", "value": name}],
                             select="id,name", max_size=5)
    rows = [r for r in page.get("list", []) if r.get("name") == name]
    if len(rows) != 1:
        raise Refused(f"This CRM has {len(rows)} roles named '{name}', not one. "
                      "Nothing was changed.", code=2)
    return await client.get("Role", rows[0]["id"])


async def run(client: EspoClient, args: argparse.Namespace, out=print) -> int:
    role_name, wanted = CHANGES[args.change]
    role = await find_role(client, role_name)
    data = dict(role.get("data") or {})
    object_field_data(role.get("fieldData"), role_name)     # refuses rules it could not send
    if args.undo is not None:
        new = restored(data, args.undo, wanted)
        changes = [f"{s}: {json.dumps(data.get(s))} -> {json.dumps(new.get(s))}"
                   for s in wanted if data.get(s) != new.get(s)]
    else:
        scopes = await client.metadata("scopes") or {}
        for scope in wanted:
            if scope not in scopes:
                raise Refused(f"This CRM has no record type {scope}. Nothing was changed.", code=2)
        new, changes = raised(data, wanted, {s: bool(scopes[s].get("stream")) for s in wanted})
    out(f"Role: {role_name}")
    for scope in wanted:
        out(f"  {scope} now:   {json.dumps(data.get(scope))}")
        out(f"  {scope} after: {json.dumps(new.get(scope))}")
    if not changes:
        out("\nNothing to do: the role already holds this.")
        return 0
    out("\n" + ("Setting" if args.apply else "WOULD set") + ":")
    for line in changes:
        out(f"  - {line}")
    out(f"\nTo undo:  --change {args.change} --target {args.target} --apply "
        f"--undo '{json.dumps(before_entries(data, wanted), separators=(',', ':'))}'")
    if not args.apply:
        out("\nDry run only. Nothing changed. Add --apply to make this change.")
        return 0

    problems = []
    try:
        after = await save_role(client, role, {"data": new})
    except RoleRulesChanged as exc:
        after = exc.after
        problems.append("the role's field rules (fieldData) changed")
    stored = after.get("data") or {}
    moved = sorted(k for k in set(new) | set(stored) if new.get(k) != stored.get(k))
    if moved:
        problems.append(f"entries that do not read back as intended: {moved}")
    if problems:
        out("\nREAD-BACK DISAGREES:\n  ! " + "\n  ! ".join(problems))
        return 1
    out("\nWritten and read back; every other entry and the field rules are unchanged.")
    resp = await client._request("POST", f"{client._base}/Admin/rebuild", op="rebuild", json_body={})
    out(f"rebuild -> HTTP {resp.status_code}")
    return 0 if resp.status_code < 300 else 1


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--change", required=True, choices=sorted(CHANGES))
    parser.add_argument("--target", required=True, metavar="HOST",
                        help="the CRM's host name; any other configured CRM is refused")
    parser.add_argument("--apply", action="store_true", help="write (default: dry run)")
    parser.add_argument("--undo", metavar="JSON", help="put back the entries a run printed")
    return parser.parse_args(argv)


def wrong_target(base: str, target: str) -> str | None:
    host = (urlsplit(base).hostname or "").lower()
    if host and host == target.strip().lower():
        return None
    return f"REFUSED: the configured CRM is {host or '(none)'}, not {target}. Nothing was sent."


async def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    env = load_env()
    base, _, _ = credentials(env)
    refusal = wrong_target(base, args.target)
    if refusal:
        print(refusal, file=sys.stderr)
        return 2
    try:
        client, profile = await connect(env)
        if profile.get("type") != "admin":
            print("Role changes need an Admin-type account. Nothing was changed.", file=sys.stderr)
            return 2
        print(f"CRM:  {base}\nMode: {'APPLY' if args.apply else 'DRY RUN - nothing will change'}\n")
        return await run(client, args)
    except SystemExit as exc:
        return int(exc.code or 2)
    except Refused as exc:
        print(f"\nREFUSED: {exc}", file=sys.stderr)
        return exc.code
    except EspoError as exc:
        print(f"\nCould not complete: {exc}\nRun the dry run again to see the state.",
              file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
