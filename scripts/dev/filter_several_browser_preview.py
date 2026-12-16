"""A local copy for checking the filters that take several values on screen
(#139, task 2 of ``prds/139-filter-multi-select-plan.md``).

It starts four of the existing local copies in one process, each on its own
port, with the setting FILTER_SEVERAL on (the body class
``cbm-filter-several``), or off with ``--several off``:

- Central services' Reports and My reports (``grid_central_preview``)
- Event Administration (``grid_events_preview``)
- the Training center (``grid_training_preview``)
- My Email and Logins and their Contacts (``grid_directories_preview``)

Three of the filters here still filter with every box ticked (Doug's ruling
FM5, 12-16-26): My Email's Show, Logins and their Contacts' Show, and
Following on Across the network.

Each copy serves the real page files with canned data. No CRM, no database,
no sign-in: nothing here touches a live system.

Start it (from the repository root)::

    uv run python scripts/dev/filter_several_browser_preview.py
    uv run python scripts/dev/filter_several_browser_preview.py --several off

It prints its links. ``--port`` is the first of four ports in a row
(default 9861). Add ``?fresh=1`` to a link to forget the remembered filters.
Stop it with Ctrl+C.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import uvicorn  # noqa: E402

import grid_central_preview  # noqa: E402
import grid_directories_preview  # noqa: E402
import grid_events_preview  # noqa: E402
import grid_training_preview  # noqa: E402

PORT = 9861
COPIES = (
    (grid_central_preview, [("/central/?view=reports", "Central services: Reports (six filters, each several values)"),
                            ("/reporting/reports/", "My reports (Kind, Status)"),
                            ("/reporting/reports/?view=network", "Across the network (Kind, Status, Following)")]),
    (grid_events_preview, [("/events/", "Event Administration (Show)")]),
    (grid_training_preview, [("/courses/", "The Training center (Status, Reminder, Application, Team)"),
                             ("/courses/?app=mentorsessions", "The Training center, opened by an application's Training button")]),
    (grid_directories_preview, [("/myemail/", "My Email (Show: every box ticked still filters)"),
                                ("/users/contact-links.html", "Logins and their Contacts (Show: every box ticked still filters)")]),
)


def _with_setting(module, on: bool) -> None:
    """The copy's own settings, with FILTER_SEVERAL as asked."""
    inner = module._settings

    def settings(*args, **kwargs):
        return inner(*args, **kwargs).model_copy(update={"filter_several": on})

    module._settings = settings


async def _serve(first: int) -> None:
    servers = [uvicorn.Server(uvicorn.Config(module.build(), host="127.0.0.1", port=first + n, log_level="warning"))
               for n, (module, _links) in enumerate(COPIES)]
    await asyncio.gather(*(s.serve() for s in servers))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT, help="the first of four ports in a row")
    parser.add_argument("--several", choices=("on", "off"), default="on", help="the setting FILTER_SEVERAL")
    args = parser.parse_args()
    on = args.several == "on"
    print(f"Filters that take several values, the setting {'ON' if on else 'OFF'}:")
    for n, (module, links) in enumerate(COPIES):
        _with_setting(module, on)
        for path, text in links:
            print(f"  http://localhost:{args.port + n}{path}   {text}")
    print("Stop with Ctrl+C.", flush=True)
    asyncio.run(_serve(args.port))


if __name__ == "__main__":
    main()
