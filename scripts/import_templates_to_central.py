"""Put the starting email templates in review on the central system, once
(prds/179-review-email-templates-plan.md, task 4; RT8).

Run in the central deployment's console (the web component), dry run first:

    .venv/bin/python scripts/import_templates_to_central.py            # dry run: writes nothing
    .venv/bin/python scripts/import_templates_to_central.py --apply    # loads them

The event emails, the resources link and the mentor assignment notice
(``central/templates/starting.py``) each become a draft *In review*, for the
marketing group to change, approve or return. Nothing is released, and no
chapter receives a word of it until the group releases it. A template the
central system already holds, as a template or a draft, or that an earlier run
loaded, is left as it is, whatever was done with it since: a second run adds
nothing.

Needs the database, ``CENTRAL_SERVICES`` and ``CENTRAL_TEMPLATES``, read as the
running application reads them (``central.bootstrap.load_stored_settings``);
the dry run needs only the database. The run is recorded in the central
history as the deployment's console.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from collections import Counter
from typing import Any, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from central.bootstrap import CONSOLE, load_stored_settings  # noqa: E402
from central.templates import service, starting  # noqa: E402


async def run(apply: bool, out: Any = sys.stdout, stores: Any = None, people: Any = None) -> int:
    """The load; 0 on success, 2 when it cannot run here. Tests pass stores."""
    from core.config import get_settings

    settings = get_settings()
    if stores is None:
        from central.store import people_store
        from central.templates.store import template_stores

        stores, people = template_stores(settings), people_store(settings)
    if stores is None:
        print("This deployment has no database (DATABASE_URL is empty), so there is nowhere to load the templates.",
              file=out)
        return 2
    if apply and not (settings.central_services and settings.central_templates):
        print("Central services and its shared email templates must both be switched on here (CENTRAL_SERVICES and "
              "CENTRAL_TEMPLATES, in the environment or at System Settings) before the load. Nothing was written.",
              file=out)
        return 2
    lines = await service.load_starting(stores, starting.templates(), service.rules(settings), CONSOLE, apply=apply)
    for line in lines:
        print(f"{line['name']}: {line['result']}" + (f" ({line['reason']})" if line["reason"] else ""), file=out)
    counts = Counter(line["result"] for line in lines)
    print(f"{len(lines)} starting templates: " + ", ".join(f"{n} {k}" for k, n in counts.items())
          + ("." if apply else ". Dry run: nothing was written; add --apply to load them."), file=out)
    if counts["loaded"] and people is not None:
        names = [line["name"] for line in lines if line["result"] == "loaded"]
        await people.add_history({
            "actor_name": CONSOLE, "category": service.CATEGORY, "action": "Load starting templates",
            "summary": f"Put {len(names)} starting email templates in review, from the deployment's console",
            "details": {"templates": names}})
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Put the starting email templates in review on the central system, once.")
    p.add_argument("--apply", action="store_true", help="Load them. Without it, a dry run that writes nothing.")
    args = p.parse_args(argv)
    load_stored_settings()

    async def go() -> int:
        from core.store import dispose_shared_engines

        try:
            return await run(args.apply)
        finally:
            await dispose_shared_engines()

    return asyncio.run(go())


if __name__ == "__main__":
    raise SystemExit(main())
