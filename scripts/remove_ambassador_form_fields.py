"""Undo ``crm-plans/ambassador-forms.json``: take the five event and story
fields off Ambassador Activity (topic 172 item 3).

The applier only ever adds. This removes exactly the fields that one plan
names, and nothing else: it checks that each still has the plan's type, and
it refuses while any report holds an answer in one of them, because removing
a field puts its answers out of reach. ``--with-answers`` removes them anyway.

The application needs no change on either side: without the fields the page
asks for the event or the story in the note. Applying the plan again puts the
fields back. Whether answers stored before a removal then reappear has not
been tried; take them as lost.

Usage (a dry run unless ``--apply``; the Association's CRM)::

    PYTHONPATH=. uv run python scripts/run_with_admin.py \\
      --env ~/.config/cbm-bma/bma.env scripts/remove_ambassador_form_fields.py

A CRM other than crm-test also needs ``--production`` with ``--apply``.

Exit codes: 0 done or nothing to do, 1 refused or failed, 2 the sign-in.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from espo_admin import connect, credentials, load_env  # noqa: E402

PLAN = ROOT / "crm-plans" / "ambassador-forms.json"


async def remove(client: Any, specs: list[dict[str, Any]], *, apply: bool,
                 with_answers: bool) -> tuple[list[str], list[str]]:
    """``(what was or would be done, what stopped it)``. Every field is
    checked before the first is removed."""
    done: list[str] = []
    failed: list[str] = []
    entity = specs[0]["entity"]
    have = await client.metadata(f"entityDefs.{entity}.fields")
    if not isinstance(have, dict):
        return done, [f"{entity} could not be read, or does not exist"]
    present = [s for s in specs if s["name"] in have]
    for s in present:
        name = f"{entity}.{s['name']}"
        if have[s["name"]].get("type") != s["type"]:
            failed.append(f"{name} is not the plan's field: it is a {have[s['name']].get('type')}")
            continue
        # An empty choice may be stored as an empty text, which is no answer.
        where = ({"type": "in", "attribute": s["name"], "value": [o for o in s["options"] if o]}
                 if s["type"] == "enum" else {"type": "isNotNull", "attribute": s["name"]})
        page = await client.list(entity, where=[where], select="id", max_size=1)
        held = int(page.get("total") or 0)
        if held and not with_answers:
            failed.append(f"{name} holds an answer on {held} report(s): --with-answers removes it anyway")
        else:
            done.append(f"remove field {name}" + (f", with {held} answer(s)" if held else ""))
    if failed or not apply or not present:
        return ([] if failed else done), failed
    for s in present:
        resp = await client._request("DELETE", f"{client._base}/Admin/fieldManager/{entity}/{s['name']}",
                                     op=f"remove field {entity}.{s['name']}")
        if resp.status_code >= 300:
            failed.append(f"remove {entity}.{s['name']} -> HTTP {resp.status_code}")
    resp = await client._request("POST", f"{client._base}/Admin/rebuild", op="rebuild", json_body={})
    if resp.status_code >= 300:
        failed.append(f"rebuild -> HTTP {resp.status_code}")
    # Read back past any cache: the same request the applier makes.
    resp = await client._request("GET", f"{client._base}/Metadata", op="read back",
                                 params={"key": f"entityDefs.{entity}.fields"})
    left = resp.json() if resp.status_code < 300 and resp.content else None
    if not isinstance(left, dict):
        failed.append("the fields could not be read back")
    else:
        failed.extend(f"{entity}.{s['name']} is still there" for s in present if s["name"] in left)
    return done, failed


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--apply", action="store_true", help="remove them (default: a dry run)")
    parser.add_argument("--with-answers", action="store_true", help="also when reports hold answers")
    parser.add_argument("--production", action="store_true", help="the target is not crm-test")
    args = parser.parse_args()
    env = load_env()
    base = credentials(env)[0]
    if args.apply and "crm-test" not in base and not args.production:
        print(f"The target is {base}, which is not crm-test. Pass --production.", file=sys.stderr)
        return 2
    client, me = await connect(env)
    if me.get("type") != "admin":
        print("This needs an Admin-type account.", file=sys.stderr)
        return 2
    print(f"CRM:  {base}\nMode: {'APPLY' if args.apply else 'DRY RUN, nothing will change'}\n")
    done, failed = await remove(client, json.loads(PLAN.read_text(encoding="utf-8"))["fields"],
                                apply=args.apply, with_answers=args.with_answers)
    for title, rows in (("REMOVED" if args.apply else "WOULD REMOVE", done), ("STOPPED", failed)):
        if rows:
            print(f"{title}:\n" + "\n".join(f"  - {r}" for r in rows) + "\n")
    if not done and not failed:
        print("Nothing to do: the CRM has none of the five fields.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
