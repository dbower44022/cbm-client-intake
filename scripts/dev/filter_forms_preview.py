"""A local copy of the four grids of Doug's screenshots, for reviewing the two
forms of a grid's filter panel (#137, ``prds/137-filter-consistency-plan.md``,
rulings FC1 to FC5; the ``FILTER_FORMS`` switch).

It serves the real pages over canned data by starting three local copies that
already exist, each on a port of its own, with the ``FILTER_FORMS`` switch on:

- ``scripts/dev/grid_history_preview.py``: Mentor Administration's roster and
  the activity page;
- ``scripts/dev/grid_central_preview.py``: My reports;
- ``scripts/dev/grid_marketing_preview.py``: Marketing Management's Leads.

No CRM, no database, no sign-in: nothing here touches a live system. Those
three scripts are not changed; this one wraps the function each uses to render
a page, so that the page is rendered with the switch as this script was asked.
It also gives the activity page 48 people to choose from in place of twelve,
because a chapter's real list is every sign-in (40 to 60 or more, the plan's
inventory), and with twelve the rule would give that page the open form.

The four grids, and the form the rule gives each over this canned data:

- Mentor Administration's roster: the open form (Status has more than eight
  choices, so it runs down two columns);
- My reports: the open form;
- Marketing Management's Leads: the closed form;
- the activity page: the closed form (Person has more than twelve choices, so
  its list has the narrowing box and scrolls; Kind of change is tick boxes).

Start it (from the repository root)::

    uv run python scripts/dev/filter_forms_preview.py

It prints the four addresses. Choices:

- ``--forms off``   the switch off: every panel as it is today
- ``--port 9731``   the first of three ports in a row (9731, 9732, 9733)

Add ``?fresh=1`` to an address to forget the remembered filters, sort and
widths first. Stop with Ctrl+C.
"""
from __future__ import annotations

import argparse
import asyncio
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402

PORT = 9731
FORMS = {"on": True}

#: The three local copies this one starts: file, and the pages it shows.
COPIES = (
    ("grid_history_preview.py", (
        ("/mentoradmin/", "Mentor Administration, the roster", "open"),
        ("/activity/", "The activity page", "closed"),
    )),
    ("grid_central_preview.py", (
        ("/reporting/reports/", "My reports", "open"),
    )),
    ("grid_marketing_preview.py", (
        ("/campaigns/", "Marketing Management, Leads", "closed"),
    )),
)


def _load(name: str):
    """One of the existing local copies, as a module, rendering its pages
    with the FILTER_FORMS switch as this script was asked."""
    spec = importlib.util.spec_from_file_location(name[:-3], Path(__file__).with_name(name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    real = module.render_page

    def render(html: str, settings):
        return real(html, settings.model_copy(update={"filter_forms": FORMS["on"]}))

    module.render_page = render
    if hasattr(module, "PEOPLE") and hasattr(module, "FIRST") and hasattr(module, "LAST"):
        _more_people(module)
    return module


def _more_people(module, total: int = 48) -> None:
    """The activity page's people, as many as a chapter has sign-ins. The
    added people have made no change, so choosing one shows an empty list."""
    have = {p["name"] for p in module.PEOPLE}
    n = 0
    for last in module.LAST:
        for first in module.FIRST:
            if len(module.PEOPLE) >= total:
                return
            n += 1
            name = f"{first} {last}"
            if n % 7 or name in have:        # spread the names, never the same twice
                continue
            have.add(name)
            module.PEOPLE.append({"id": f"7c3d9479529f5{len(module.PEOPLE):04x}", "name": name, "active": True})


def links(port: int) -> list[tuple[str, str, str]]:
    out = []
    for n, (_, pages) in enumerate(COPIES):
        for path, title, form in pages:
            out.append((f"http://localhost:{port + n}{path}", title, form))
    return out


async def _serve(port: int) -> None:
    servers = []
    for n, (name, _) in enumerate(COPIES):
        app = _load(name).build()
        servers.append(uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port + n, log_level="warning")))
    await asyncio.gather(*(s.serve() for s in servers))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT, help="the first of three ports in a row")
    parser.add_argument("--forms", choices=("on", "off"), default="on",
                        help="the FILTER_FORMS switch: on (the two forms) or off (every panel as it is today)")
    args = parser.parse_args()
    FORMS["on"] = args.forms == "on"
    print(f"The two forms of a filter panel (#137), with the FILTER_FORMS switch {args.forms}:")
    for url, title, form in links(args.port):
        print(f"  {url}   {title}" + (f" (the {form} form)" if FORMS["on"] else ""))
    print("Press Filter on each page. Stop with Ctrl+C.", flush=True)
    try:
        asyncio.run(_serve(args.port))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
