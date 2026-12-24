"""A local copy for the messages of the page's own windows (#168; UI-18).

Funder Management's New contribution, Grant (with its deliverables) and Add a
funder, and Partner Management's Add a partner: a message belongs in the foot
of the window that is open, and a save that works leaves no old one. The
pages are the application's own (``grid_sessions_preview.py``); the saves are
kept in this process. ``/refuse?on=1`` makes every save answer as a CRM that
refuses it, ``/refuse?on=0`` puts it right. ``/fields?answer=wait`` holds the
answer that names a form's fields, ``fail`` refuses it, ``unbuilt`` says the CRM
has no grants yet, ``now`` lets it through. Nothing here touches a live system.

Start it (from the repository root)::

    uv run python scripts/dev/window_messages_preview.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import grid_sessions_preview as grids  # noqa: E402

PORT = 8994
REFUSED = "The CRM refused this save: No edit access."
UNREAD = "Could not load the form's fields. The CRM is not answering."


def build(plain: bool = False):
    import asyncio

    from starlette.applications import Starlette
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    inner = grids.build(plain)
    from sessions import config, service

    domains = {"partnersessions": config.PARTNER, "sponsorsessions": config.SPONSOR}
    state: dict[str, Any] = {"refuse": False, "grants": {}, "deliverables": {}, "fields": "now"}

    def saved(kept: dict[str, dict], key: str, changes: dict[str, Any]) -> dict[str, Any]:
        kept.setdefault(key, {"id": key}).update(changes)
        return kept[key]

    def grant(gid: str) -> dict[str, Any]:
        return {**state["grants"].get(gid, {"id": gid, "name": "Small business resilience 2026"}),
                "deliverables": [d for d in state["deliverables"].values() if d["grant"] == gid]}

    async def refuse(request):
        state["refuse"] = request.query_params.get("on") == "1"
        return JSONResponse(state["refuse"])

    async def fields(request):
        state["fields"] = request.query_params.get("answer", "now")
        return JSONResponse(state["fields"])

    async def form_fields(request):
        while state["fields"] == "wait":
            await asyncio.sleep(0.05)
        if state["fields"] == "fail":
            return JSONResponse({"detail": UNREAD}, status_code=502)
        if state["fields"] == "unbuilt":
            return JSONResponse({"available": False, "fields": [], "options": {}, "required": []})
        return JSONResponse(grids.form_spec(request.url.path.rsplit("/", 1)[1]))

    def write(answer):
        async def view(request):
            if request.method == "GET":
                return JSONResponse(answer(request, None))
            if state["refuse"]:
                return JSONResponse({"detail": REFUSED}, status_code=403)
            return JSONResponse(answer(request, (await request.json()).get("changes") or {}))
        return view

    def one_grant(request, changes):
        if changes is not None:
            saved(state["grants"], request.path_params["gid"], changes)
        return grant(request.path_params["gid"])

    def new_grant(request, changes):
        gid = f"new{len(state['grants']) + 1}"
        saved(state["grants"], gid, changes)
        return grant(gid)

    def deliverable(request, changes):
        did = f"d{len(state['deliverables']) + 1}"
        return saved(state["deliverables"], did, {**changes, "grant": request.path_params["gid"]})

    async def create_fields(request):
        return JSONResponse({"fields": service.create_field_spec(domains[request.path_params["slug"]]), "options": {},
                             "managers": [{"id": "mp-joe", "name": "Joe Mentor"}], "defaultManagerId": "mp-joe"})

    async def companies(request):
        return JSONResponse({"companies": [{"id": "A1", "name": "Lakewood Cycles"}]})

    api = "/{slug}/api"
    routes = [
        Route("/refuse", refuse),
        Route("/fields", fields),
        Route(api + "/contributionfields", form_fields),
        Route(api + "/grantfields", form_fields),
        Route(api + "/createfields", create_fields),
        Route(api + "/createcompanies", companies),
        Route(api + "/records", write(lambda r, c: {"id": "R2", "name": c.get("name"), "accountCreated": True}), methods=["POST"]),
        Route(api + "/records/{rid}/contributions", write(lambda r, c: {"id": "cb9", **c}), methods=["POST"]),
        Route(api + "/contributions/{cid}", write(lambda r, c: {"id": r.path_params["cid"], "name": "Gift 2026-1", **(c or {})}),
              methods=["GET", "PUT"]),
        Route(api + "/records/{rid}/grants", write(new_grant), methods=["POST"]),
        Route(api + "/grants/{gid}", write(one_grant), methods=["GET", "PUT"]),
        Route(api + "/grants/{gid}/deliverables", write(deliverable), methods=["POST"]),
    ]
    ours = Starlette(routes=routes)

    async def app(scope, receive, send):
        from starlette.routing import Match
        mine = scope["type"] == "http" and any(r.matches(scope)[0] == Match.FULL for r in routes)
        await (ours if mine else inner)(scope, receive, send)

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--plain", action="store_true", help="UI standards switches off")
    args = parser.parse_args()
    import uvicorn

    app = build(args.plain)
    base = f"http://localhost:{args.port}"
    print("The messages of the page's own windows, as Joe Mentor:")
    print(f"  {base}/sponsorsessions/record/E1?tab=contributions   + Add contribution")
    print(f"  {base}/sponsorsessions/record/E1?tab=grants          + Add grant, then a deliverable")
    print(f"  {base}/sponsorsessions/                              + Add funder")
    print(f"  {base}/partnersessions/                              + Add partner")
    print(f"  {base}/refuse?on=1   every save is refused (?on=0 puts it right)")
    print(f"  {base}/fields?answer=wait   a form's fields do not arrive (fail, unbuilt; now lets them through)")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
