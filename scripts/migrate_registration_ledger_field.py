"""Make ``CEventRegistration.confirmationSentAt`` writable, once per CRM.

The application stamps this field when it sends a registrant's confirmation
or waiting-list email, so a retried delivery never sends it twice. It was
built Read-only, and EspoCRM turns the Read-only tick into a global ACL
restriction that silently drops every API write — HTTP 200, nothing stored
(the ruling-40 lesson). Found 12-07-26 on the Business Mentors Association's
CRM (and read the same on Boston's) during the events check. Handoff:
``ceventregistration-ledger-writable-crm-handoff.md``.

What it does: reads the field's complete definition, clears ``readOnly``,
writes the definition back whole (the field manager wants the complete
body), rebuilds, and reads it back. Idempotent; dry run by default. Needs an
administrator.

Usage::

    PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env \\
        scripts/migrate_registration_ledger_field.py            # dry run
    ... scripts/migrate_registration_ledger_field.py --apply    # apply

Exit codes: 0 done (or nothing to do), 1 a write or the read-back failed,
2 no credential or not an administrator.
"""
from __future__ import annotations

import argparse
import asyncio
import sys

sys.path.insert(0, ".")

from scripts.espo_admin import connect, load_env  # noqa: E402

ENTITY = "CEventRegistration"
FIELD = "confirmationSentAt"


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--apply", action="store_true", help="make the change")
    args = parser.parse_args()
    env = load_env()
    client, profile = await connect(env)
    try:
        print(f"CRM:  {env.get('ESPO_ADMIN_BASE')}")
        print(f"User: {profile.get('userName')} (type={profile.get('type')})")
        print(f"Mode: {'APPLY' if args.apply else 'DRY RUN - nothing will change'}\n")
        url = f"{client._base}/Admin/fieldManager/{ENTITY}/{FIELD}"
        resp = await client._request("GET", url, op=f"read field {ENTITY}.{FIELD}")
        if resp.status_code != 200:
            print(f"! could not read {ENTITY}.{FIELD}: HTTP {resp.status_code}")
            return 1
        field = resp.json()
        if not field.get("readOnly"):
            print(f"- {ENTITY}.{FIELD} is already writable; nothing to do.")
            return 0
        print(f"+ {ENTITY}.{FIELD}: Read-only -> writable")
        if not args.apply:
            print("\nDry run only. Re-run with --apply to make the change.")
            return 0
        body = dict(field)
        body["readOnly"] = False
        put = await client._request("PUT", url, op=f"update field {ENTITY}.{FIELD}", json_body=body)
        if put.status_code >= 300:
            print(f"! refused: HTTP {put.status_code} {put.text[:200]}")
            return 1
        await client._request("POST", f"{client._base}/Admin/rebuild", op="rebuild", json_body={})
        back = await client._request("GET", url, op=f"read field {ENTITY}.{FIELD}")
        if back.status_code != 200 or back.json().get("readOnly"):
            print("! read back: still Read-only")
            return 1
        print("Read back: writable.")
        return 0
    finally:
        closer = getattr(client, "aclose", None)
        if closer is not None:
            await closer()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
