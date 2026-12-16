"""Delete the one email template "XX Practice" from a training system.

Topic 142 (``prds/142-association-baseline-plan.md``, ruling AB2; repair R1 of
``prds/142-association-baseline/clean-night-run-sheet.md``). The template is a
practice copy made on the Business Mentors Association's CRM on 12-09-26.
Email templates are a table the nightly restore keeps, so a restore never
removes it, and the applications' own CRM key may not delete an email
template. This script deletes that one record as the CRM administrator.

What it does, and nothing more:

* It finds email templates whose name is EXACTLY ``XX Practice`` (compared
  again in Python, because a CRM's own comparison may ignore case).
* A dry run (the default) names the record it would delete and changes
  nothing.
* ``--apply`` deletes that one record. Nothing else is read for deletion and
  no other name can be given: the name is fixed in this file.
* None found means nothing to do, so it is safe to run again.
* More than one found is refused: one record was expected, and a person
  decides which.

Where it may run: only on a training system. The CRM address must pass
``core.sandbox_reset.is_sandbox`` AND be one of the two training systems of
``targets.py`` by exact host name. Every other CRM is refused before any
sign-in is attempted.

EspoCRM deletes softly: the row stays as a deleted row until
``reset_crm_sandbox.py purge-deleted --apply`` erases it on the CRM's server.

Runs as the CRM administrator, through the launcher (the credential file is
parsed, never sourced)::

    PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env \\
      scripts/sandbox/delete_practice_email_template.py --env-file ~/.config/cbm-bma/bma.env
    PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env \\
      scripts/sandbox/delete_practice_email_template.py --env-file ~/.config/cbm-bma/bma.env --apply
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from types import SimpleNamespace
from typing import Any, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import targets  # noqa: E402  (puts the repository and scripts/ on the path)

from core.espo import EspoError  # noqa: E402
from core.sandbox_reset import is_sandbox  # noqa: E402

ENTITY = "EmailTemplate"
#: The one name this script deletes. Fixed here on purpose: no option changes it.
TEMPLATE_NAME = "XX Practice"


def refusal(base_url: str) -> Optional[str]:
    """Why this CRM is refused, or None when it is a training system.

    Both tests must pass: the application's own rule for a sandbox
    (``core.sandbox_reset.is_sandbox``) and the seeders' exact host list
    (``targets.resolve``). A chapter's production CRM passes neither."""
    if not is_sandbox(SimpleNamespace(espo_base_url=base_url)):
        return (f"REFUSING: {base_url or '(no CRM address)'!r} is not a training sandbox "
                "(core.sandbox_reset.is_sandbox).")
    if targets.resolve(base_url) is None:
        return targets.refusal(base_url)
    return None


async def find_templates(client: Any) -> list[dict[str, Any]]:
    """Every email template named exactly :data:`TEMPLATE_NAME`."""
    data = await client.list(
        ENTITY, select="id,name,createdAt,createdByName", max_size=50,
        where=[{"type": "equals", "attribute": "name", "value": TEMPLATE_NAME}],
    )
    return [row for row in data.get("list", []) if row.get("name") == TEMPLATE_NAME]


async def run(client: Any, *, apply: bool) -> int:
    """Find the template and, with ``apply``, delete it. Returns the exit code."""
    found = await find_templates(client)
    if not found:
        print(f'No email template named "{TEMPLATE_NAME}". Nothing to do.')
        return 0
    for row in found:
        print(f'  found: "{row.get("name")}", id {row.get("id")}, '
              f'made {row.get("createdAt") or "(no date)"} UTC '
              f'by {row.get("createdByName") or "(not named)"}')
    if len(found) > 1:
        print(f'REFUSING: {len(found)} email templates are named "{TEMPLATE_NAME}"; '
              "one was expected. Nothing deleted. Decide which goes, then delete it by hand.")
        return 1
    row = found[0]
    if not apply:
        print(f'DRY RUN: would delete the email template "{TEMPLATE_NAME}" (id {row["id"]}). '
              "Nothing changed. Re-run with --apply.")
        return 0
    await client.delete(ENTITY, row["id"])
    left = await find_templates(client)
    if left:
        print(f'! The delete was accepted, but "{TEMPLATE_NAME}" is still listed. Stop and report this.')
        return 1
    print(f'Deleted the email template "{TEMPLATE_NAME}" (id {row["id"]}). '
          "The deleted row is erased by reset_crm_sandbox.py purge-deleted on the CRM's server.")
    return 0


async def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="actually delete the one record")
    targets.add_env_file_argument(parser)
    args = parser.parse_args(argv)

    from espo_admin import connect, credentials

    env = targets.load_env_file(args.env_file)
    base = credentials(env)[0]
    why = refusal(base)
    if why:
        print(why)
        return 2
    client, me = await connect(env)
    if me.get("type") != "admin":
        print("Deleting an email template needs an Admin-type account. Nothing done.")
        return 2
    print(f"{targets.resolve(base).label}: {base}")
    print("APPLY: one record will be deleted\n" if args.apply
          else "DRY RUN: nothing will be deleted\n")
    try:
        return await run(client, apply=args.apply)
    except EspoError as exc:
        print(f"STOPPED: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
