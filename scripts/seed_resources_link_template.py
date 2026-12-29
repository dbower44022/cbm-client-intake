"""Create the email template of *Send resources link* in a chapter's CRM (#158,
task 8). Dry run by default; it creates one template, once, and never changes
one that is there, so the chapter's own wording survives every run.

    # dry run: says what it would do, changes nothing
    PYTHONPATH=. uv run python scripts/run_with_admin.py scripts/seed_resources_link_template.py

    # create it
    PYTHONPATH=. uv run python scripts/run_with_admin.py scripts/seed_resources_link_template.py --apply

Inside a deployed web container, export the three ``ESPO_ADMIN_*`` from
``ESPO_BASE_URL`` / ``ESPO_PROVISION_USERNAME`` / ``ESPO_PROVISION_PASSWORD``
first, as for ``seed_event_templates.py``.

The words are ``resources/client_link.py``'s. ``[[resourcesLink]]`` is where
the client's link goes; a template without it is refused at the send.
``[[firstName]]``, ``[[mentorName]]``, ``[[orgName]]`` and ``[[orgAbbr]]`` are
filled in too. No sign-off: the mentor's own signature follows.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Any

sys.path.insert(0, ".")

from resources.client_link import BODY, LINK_TOKEN, SUBJECT, TEMPLATE  # noqa: E402


async def seed(client: Any, *, apply: bool) -> str:
    """Create the template if it is missing, and read it back. Answers what
    was done, in words."""
    rows = (await client.list("EmailTemplate", where=[{"type": "equals", "attribute": "name", "value": TEMPLATE}],
                              select="id,name,body", max_size=2)).get("list") or []
    if rows:
        good = f"[[{LINK_TOKEN}]]" in (rows[0].get("body") or "")
        return (f"= {TEMPLATE}: exists (id {rows[0]['id']}), untouched."
                + ("" if good else f" WARNING: it does not hold [[{LINK_TOKEN}]], so every send will be refused."))
    if not apply:
        return f"+ {TEMPLATE}: would create it.\n  Subject: {SUBJECT}\n  Body: {BODY}\nDry run only. Add --apply to create it."
    made = await client.create("EmailTemplate", {"name": TEMPLATE, "subject": SUBJECT, "body": BODY, "isHtml": True,
                                                 "oneOff": False})
    back = await client.get("EmailTemplate", made["id"], select="name,body")
    if back.get("name") != TEMPLATE or f"[[{LINK_TOKEN}]]" not in (back.get("body") or ""):
        raise SystemExit(f"The template was created (id {made['id']}) but reads back wrong. Look at it in the CRM.")
    return f"+ {TEMPLATE}: created (id {made['id']}) and read back."


async def main() -> int:
    from scripts.espo_admin import connect, load_env

    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--apply", action="store_true", help="create the template")
    args = ap.parse_args()
    env = load_env()
    client, profile = await connect(env)
    try:
        print(f"CRM:  {env.get('ESPO_ADMIN_BASE')}")
        print(f"User: {profile.get('userName')} (type={profile.get('type')})")
        print(f"Mode: {'APPLY' if args.apply else 'DRY RUN, nothing will change'}\n")
        print(await seed(client, apply=args.apply))
        return 0
    finally:
        close = getattr(client, "aclose", None)
        if close is not None:
            await close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
