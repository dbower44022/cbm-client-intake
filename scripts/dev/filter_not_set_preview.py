"""A local copy of grids that offer "Not set" in their filter panel (#137,
``prds/137-filter-consistency-plan.md``, ruling FC4; the ``FILTER_FORMS``
switch), beside ``filter_forms_preview.py``.

It serves the real pages over canned data by starting two local copies that
already exist, each on a port of its own, with the ``FILTER_FORMS`` switch on:

- ``scripts/dev/grid_history_preview.py``: Mentor Administration's roster
  (the open form) and Client Administration's Available Mentors (the closed
  form), which the browser filters. Five mentors have no status and four have
  no type, so Status and Type each end in "Not set".
- ``scripts/dev/grid_directories_preview.py``: the Workspace Directories and
  the email templates, which the server filters through the real services
  (``directory.service.list_records``, ``comms.template_editor.list_page``)
  over an in-memory CRM. Some mentors have no status, no type or no industry
  experience (the closed form), some partners no partnership type and some
  templates no category (the open form), so those filters end in "Not set";
  the others do not.

No CRM, no database, no sign-in: nothing here touches a live system. Those two
scripts are not changed. This one wraps what each uses to render a page (so the
switch is as this script was asked), blanks some canned values, and teaches the
in-memory CRM the "is empty" conditions the services send.

Start it (from the repository root)::

    uv run python scripts/dev/filter_not_set_preview.py

It prints the addresses. Choices:

- ``--forms off``   the switch off: no "Not set" anywhere, every panel as today
- ``--port 9761``   the first of two ports in a row (9761, 9762)

On either port, ``/blanks/off`` fills every blank value (each "Not set" then
leaves its list) and ``/blanks/on`` blanks them again; both return to the page
they were opened from. Add ``?fresh=1`` to an address to forget the remembered
filters, sort and widths first. Stop with Ctrl+C.
"""
from __future__ import annotations

import argparse
import asyncio
import importlib.util
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from fastapi.responses import RedirectResponse  # noqa: E402

from core import grid_filters  # noqa: E402

PORT = 9761
FORMS = {"on": True}

#: The pages, by copy: address, title, how it is filtered, where "Not set" shows.
PAGES = (
    ("grid_history_preview.py", (
        ("/mentoradmin/", "Mentor Administration, the roster", "the browser filters", "Status, Type"),
        ("/assignments/", "Client Administration, Available Mentors (press Review Mentors)", "the browser filters",
         "Status"),
    )),
    ("grid_directories_preview.py", (
        ("/directory/mentors/", "Workspace Directories, Mentors", "the server filters",
         "Mentor status, Mentor type, Industry experience"),
        ("/directory/partners/", "Workspace Directories, Partners", "the server filters", "Partnership type"),
        ("/shared/template-editor.html", "Email templates", "the server filters", "Category"),
    )),
)


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name[:-3], Path(__file__).with_name(name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    real = module.render_page

    def render(html: str, settings):
        return real(html, settings.model_copy(update={"filter_forms": FORMS["on"]}))

    module.render_page = render
    return module


# --- the roster (the browser filters) -------------------------------------------------

def _roster(module) -> Any:
    """Blank and filled copies of nine mentors' status or type."""
    mentors = module.MENTORS
    kept = {m["id"]: (m["status"], m["mentorType"]) for m in mentors}
    no_status = [m["id"] for m in mentors[3:60:12]]
    no_type = [m["id"] for m in mentors[5:60:14]]

    def blanks(on: bool) -> None:
        for m in mentors:
            m["status"], m["mentorType"] = kept[m["id"]]
            if on and m["id"] in no_status:
                m["status"] = ""
            if on and m["id"] in no_type:
                m["mentorType"] = None

    return blanks


# --- the directories and the templates (the server filters) ---------------------------

def _is_empty(have: Any) -> bool:
    return have is None or have == "" or have == []


def _matches(real):
    """The in-memory CRM's conditions, with the "is empty" ones added."""
    def matches(row: dict[str, Any], where: Any) -> bool:
        for w in where or []:
            kind, attr, value = w.get("type"), w.get("attribute"), w.get("value")
            have = row.get(attr)
            if kind == "or":
                if not any(matches(row, [x]) for x in value):
                    return False
            elif kind == "isNull":
                if have is not None:
                    return False
            elif kind == "arrayIsEmpty":
                if have:
                    return False
            elif kind == "equals" and value == "":
                if have != "":
                    return False
            elif not real(row, [w]):
                return False
        return True
    return matches


def _directories(module) -> Any:
    """The in-memory CRMs the copy builds, caught as they are made, and a
    switch that blanks some of their values or fills them again."""
    module._matches = _matches(module._matches)
    made: dict[str, Any] = {}
    for cls in ("DirCrm", "TemplateCrm"):
        real_init = getattr(module, cls).__init__

        def init(self, _real=real_init, _cls=cls):
            _real(self)
            made[_cls] = self

        getattr(module, cls).__init__ = init
    kept: dict[str, Any] = {}

    def blanks(on: bool) -> None:
        data = made["DirCrm"].data
        plan = (("CMentorProfile", "mentorStatus", 7, ""), ("CMentorProfile", "mentorType", 11, None),
                ("CMentorProfile", "industryExperience", 13, []), ("CPartnerProfile", "partnershipType", 6, None))
        for entity, field, every, blank in plan:
            for n, row in enumerate(data[entity]):
                key = (entity, field, row["id"])
                kept.setdefault(key, row.get(field))
                row[field] = blank if (on and n % every == 2) else kept[key]
        # One mentor's list holds a single blank value, as some CRM records do.
        if on:
            data["CMentorProfile"][15]["industryExperience"] = [""]
        for n, row in enumerate(made["TemplateCrm"].rows):
            key = ("tpl", row["id"])
            kept.setdefault(key, (row.get("categoryId"), row.get("categoryName")))
            had = kept[key]
            if on and not had[0]:
                row["categoryId"], row["categoryName"] = None, ""
            elif not on and not had[0]:
                row["categoryId"], row["categoryName"] = "cat-events", "Events"
            else:
                row["categoryId"], row["categoryName"] = had

    return blanks


def _build(name: str):
    module = _load(name)
    blanks = _roster(module) if name == "grid_history_preview.py" else _directories(module)
    app = module.build()
    blanks(True)

    def switch(to: str, back: str = "/"):
        blanks(to == "on")
        return RedirectResponse(back if back.startswith("/") else "/", status_code=303)

    app.add_api_route("/blanks/{to}", switch, methods=["GET"])
    # Routes added after the copy's own catch-all come first.
    app.router.routes.insert(0, app.router.routes.pop())
    return app


def links(port: int) -> list[tuple[str, str, str, str]]:
    out = []
    for n, (_, pages) in enumerate(PAGES):
        for path, title, how, where in pages:
            out.append((f"http://localhost:{port + n}{path}", title, how, where))
    return out


async def _serve(port: int) -> None:
    servers = []
    for n, (name, _) in enumerate(PAGES):
        servers.append(uvicorn.Server(uvicorn.Config(_build(name), host="127.0.0.1", port=port + n, log_level="warning")))
    await asyncio.gather(*(s.serve() for s in servers))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT, help="the first of two ports in a row")
    parser.add_argument("--forms", choices=("on", "off"), default="on",
                        help="the FILTER_FORMS switch: on (the two forms and Not set) or off (every panel as it is today)")
    args = parser.parse_args()
    FORMS["on"] = args.forms == "on"
    # The services read the switch from the settings; here it follows --forms.
    grid_filters.on = lambda settings=None: FORMS["on"]  # type: ignore[assignment]
    print(f'"Not set" in a filter panel (#137, ruling FC4), with the FILTER_FORMS switch {args.forms}:')
    for url, title, how, where in links(args.port):
        print(f"  {url}   {title} ({how}; Not set on: {where})")
    print(f"  http://localhost:{args.port}/blanks/off?back=/mentoradmin/ and http://localhost:{args.port + 1}"
          "/blanks/off?back=/directory/mentors/ fill every blank value; /blanks/on blanks them again.")
    print("Press Filter on each page. Stop with Ctrl+C.", flush=True)
    try:
        asyncio.run(_serve(args.port))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
