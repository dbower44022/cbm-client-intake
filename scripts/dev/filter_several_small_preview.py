"""A local copy of the grids of #139's task 3 "server-small"
(``prds/139-filter-multi-select-plan.md``): a list's members (Reachable by,
Brought in by), System Settings (Read by on the Settings tab, Setting on
Settings history) and the email templates (Category), with the setting
``FILTER_SEVERAL`` on or off.

It serves the real pages over canned data by starting three local copies that
already exist, each on a port of its own, and replacing the three answers that
must read a parameter sent several times:

- ``scripts/dev/grid_marketing_preview.py``: a list's members page;
- ``scripts/dev/grid_ops_setup_preview.py``: System Settings;
- ``scripts/dev/grid_directories_preview.py``: the email templates, answered
  by the real ``comms.template_editor.list_page`` over an in-memory CRM.

No CRM, no database, no sign-in: nothing here touches a live system. Those
three scripts are not changed.

Start it (from the repository root)::

    uv run python scripts/dev/filter_several_small_preview.py

It prints the addresses. Choices:

- ``--port 9871``   the first of three ports in a row (9871, 9872, 9873)
- ``--off``         start with the setting off

On any port, ``/several/on`` and ``/several/off`` switch the setting for that
copy and return to the page named by ``?back=``. Add ``?fresh=1`` to an
address to forget the remembered filters, sort and widths first. Stop with
Ctrl+C.
"""
from __future__ import annotations

import argparse
import asyncio
import importlib.util
import random
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from fastapi import Query, Request  # noqa: E402
from fastapi.responses import JSONResponse, RedirectResponse  # noqa: E402

from comms import template_editor  # noqa: E402

PORT = 9871
#: The setting, for every copy started here.
STATE = {"several": True}
REACH = {"email": "e", "text": "t", "postcard": "p", "none": ""}


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name[:-3], Path(__file__).with_name(name))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name[:-3]] = module
    spec.loader.exec_module(module)
    return module


def _with_setting(real):
    """The copy's own settings, with FILTER_SEVERAL as this script holds it."""
    def settings(ui: bool):
        return real(ui).model_copy(update={"filter_several": STATE["several"]})
    return settings


def _first(app, path: str, endpoint) -> None:
    """A route that answers before the copy's own of the same address."""
    app.add_api_route(path, endpoint, methods=["GET"])
    app.router.routes.insert(0, app.router.routes.pop())


def _switch(app) -> None:
    def several(to: str, back: str = "/"):
        STATE["several"] = to == "on"
        return RedirectResponse(back if back.startswith("/") else "/", status_code=303)
    _first(app, "/several/{to}", several)


# --- a list's members -----------------------------------------------------------------

def _marketing():
    mk = _load("grid_marketing_preview.py")
    mk.pilot._settings = _with_setting(mk.pilot._settings)
    app = mk.build()

    def members(list_id: str, request: Request, channel: list[str] = Query(default=[]),
                group: list[int] = Query(default=[])):
        q = request.query_params
        lst = next((x for x in mk.LISTS if x["id"] == list_id), None)
        if lst is None:
            return JSONResponse({"detail": "This list does not exist."}, status_code=404)
        rnd = random.Random(list_id)
        whole = [m for m in mk.MEMBERS if rnd.random() < (1.0 if lst["kind"] == "dynamic" else 0.4)]
        rows = whole
        channel = [c for c in channel if c]
        if channel:
            if any(c not in REACH for c in channel):
                return JSONResponse({"detail": "Filter by email, text, postcard or none."}, status_code=400)
            letters = [REACH[c] for c in channel]
            rows = [m for m in rows if m["reach"] is not None
                    and any((x and x in m["reach"]) or (not x and m["reach"] == "") for x in letters)]
        groups = {g for g in group if g}
        if groups:
            rows = [m for m in rows if m["group"] in groups]
        words = mk._fold(q.get("q") or "").split()
        if words:
            rows = [m for m in rows if all(w in mk._fold(m["name"]) for w in words)]

        def value(m, col):
            if col in ("reachEmail", "reachText", "reachPostcard"):
                letter = {"reachEmail": "e", "reachText": "t", "reachPostcard": "p"}[col]
                return None if m["reach"] is None else (0 if letter in m["reach"] else 1)
            return {"broughtInBy": m["group"]}.get(col, m.get(col))
        rows = mk._sorted(rows, q.get("sort") or "", value)
        offset, limit = max(0, int(q.get("offset") or 0)), min(200, max(1, int(q.get("limit") or 50)))
        page_rows = [m | {"broughtInBy": mk.GROUPS[m["group"] - 1] if lst["kind"] == "dynamic" else None,
                          "broughtInByIndex": m["group"]} for m in rows[offset:offset + limit]]
        return {"members": page_rows, "total": len(rows), "all": len(whole), "offset": offset, "limit": limit,
                "neverRun": False, "changedSinceRun": False, "uncounted": sum(1 for m in whole if m["reach"] is None)}

    _first(app, "/campaigns/api/lists/{list_id}/members", members)
    _switch(app)
    return app, [(f"/campaigns/lists/{mk.LISTS[0]['id']}/members", "A list's members (Reachable by, Brought in by)")]


# --- System Settings ------------------------------------------------------------------

def _setup():
    ops = _load("grid_ops_setup_preview.py")
    ops._settings = _with_setting(ops._settings)
    app = ops.build()

    def history(key: list[str] = Query(default=[]), q: str = "", since: str = "", offset: int = 0, limit: int = 50):
        keys = {k for k in key if k}
        rows = [h for h in ops.HISTORY if (not keys or h["key"] in keys) and ops._history_matches(h, "", q, since)]
        limit = max(1, min(200, limit))
        return {"history": rows[offset:offset + limit], "total": len(rows), "allTotal": len(ops.HISTORY), "offset": offset}

    _first(app, "/setup/api/history", history)
    _switch(app)
    return app, [("/setup/?areas=on", "System Settings, the Settings tab (Read by)"),
                 ("/setup/?areas=on#history", "System Settings, Settings history (Setting)")]


# --- the email templates --------------------------------------------------------------

def _templates():
    dirs = _load("grid_directories_preview.py")
    dirs._settings = _with_setting(dirs._settings)
    real = dirs._matches

    def matches(row: dict[str, Any], where: Any) -> bool:
        """The in-memory CRM's conditions, with "is not set" added."""
        for w in where or []:
            if w.get("type") == "or":
                if not any(matches(row, [x]) for x in w["value"]):
                    return False
            elif w.get("type") == "isNull":
                if row.get(w.get("attribute")) not in (None, ""):
                    return False
            elif not real(row, [w]):
                return False
        return True
    dirs._matches = matches
    made: dict[str, Any] = {}
    real_init = dirs.TemplateCrm.__init__

    def init(self):
        real_init(self)
        made["crm"] = self
    dirs.TemplateCrm.__init__ = init
    app = dirs.build()

    async def templates(q: str = "", category: list[str] = Query(default=[]), set: str = "",  # noqa: A002
                        offset: int = 0, limit: int = template_editor.PAGE_SIZE, orderBy: str = "name", order: str = "asc"):
        return await template_editor.list_page(made["crm"], q=q, category_id=category, which=set, offset=offset,
                                               limit=min(limit, template_editor.MAX_PAGE), order_by=orderBy, order=order,
                                               settings=dirs._settings(True))

    _first(app, "/email-templates/api/templates", templates)
    _switch(app)
    return app, [("/shared/template-editor.html", "Email templates (Category; Template set keeps one value)"),
                 ("/shared/template-editor.html?set=events", "Email templates, opened from Event Administration")]


COPIES = (_marketing, _setup, _templates)


async def _serve(port: int) -> None:
    servers = []
    for n, make in enumerate(COPIES):
        app, pages = make()
        for path, title in pages:
            print(f"  http://localhost:{port + n}{path}   {title}")
        servers.append(uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port + n, log_level="warning")))
    print(f"  http://localhost:{port}/several/off?back=/ switches the setting off for every copy; /several/on switches it on.")
    print("Press Filter on each page. Stop with Ctrl+C.", flush=True)
    await asyncio.gather(*(s.serve() for s in servers))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT, help="the first of three ports in a row")
    parser.add_argument("--off", action="store_true", help="start with the setting off")
    args = parser.parse_args()
    STATE["several"] = not args.off
    print(f"Filters that take several values, task 3 (#139), FILTER_SEVERAL {'off' if args.off else 'on'}, "
          f"started {datetime.now():%H:%M}:")
    try:
        asyncio.run(_serve(args.port))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
