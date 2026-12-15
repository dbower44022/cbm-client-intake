"""A local copy of the grids that have no filter, on the shared toolbar
(UI-STANDARDS.md UI-31; prds/grid-standard-plan.md § 6, the last group):

- Server Administration: the list of servers, and a server's actions.
- The Ambassador Program: My activity, and the review list.

Server Administration is the real ``servers/frontend`` over canned answers
written in this file. The Ambassador pages are the real router over the
in-memory CRM of ``scripts/dev/ambassador_preview.py``. No CRM, no database,
no sign-in, no DigitalOcean: nothing here touches a live system.

A member's sort and column widths are kept in memory until the server stops,
so they survive a reload, as the real preferences do.

Start it (from the repository root)::

    uv run python scripts/dev/grid_nofilter_preview.py

It prints its links; ``/preview`` lists them too. One choice on the Server
Administration link:

- ``?rows=none``  no server listed, and no action run (the empty words)
- ``?rows=some``  the canned servers and actions again (the default)
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "dev"))

import uvicorn  # noqa: E402
from fastapi import Request  # noqa: E402
from fastapi.responses import HTMLResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

import ambassador_preview  # noqa: E402
from core.branding import render_page  # noqa: E402
from core.config import Settings  # noqa: E402
from servers import actions as server_actions  # noqa: E402

PORT = 8967
PREFS: dict[str, object] = {}
STATE = {"rows": "some"}
SERVERS = ROOT / "servers" / "frontend"


def _ago(minutes: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat()


def _server(sid: str, name: str, level: str, reasons: list[str], *, disk: int, cert: int,
            agent: str = "1.4.0", connected: bool = True) -> dict:
    reading = {
        "disks": [{"mount": "/", "percent": disk}], "certificate": {"files": [{"days_left": cert}]},
        "dump": {"newest_at": _ago(600)}, "containers": [{"name": "espocrm"}, {"name": "espocrm-db"}],
        "actions_allowed": None,
    } if connected else {}
    return {"id": sid, "name": name, "droplet_id": 100 + len(name) if connected else None,
            "created_at": _ago(90000), "created_by": "Admin", "enrolled_at": _ago(80000) if connected else None,
            "last_report_at": _ago(1) if connected else None, "agent_version": agent if connected else None,
            "last_reading": reading, "last_errors": [], "enroll_expires_at": None, "connected": connected,
            "state": {"level": level, "reasons": reasons},
            "cloud": {"droplet": {"name": name.lower().replace(" ", "-")}} if connected else None,
            "crm_release": {}}


def _servers() -> list[dict]:
    if STATE["rows"] == "none":
        return []
    return [
        _server("s-1", "Riverside CRM", "green", [], disk=41, cert=62),
        _server("s-2", "Lakeside CRM", "amber", ["The certificate has 12 days left."], disk=58, cert=12, agent="1.3.0"),
        _server("s-3", "Harbor CRM", "red", ["The disk at / is 93% full.", "No database copy in 3 days."], disk=93, cert=40),
        _server("s-4", "Training CRM", "waiting", ["The agent has not reported yet."], disk=0, cert=0, connected=False),
    ]


def _actions() -> list[dict]:
    if STATE["rows"] == "none":
        return []
    out = []
    rows = [("renew_certificate", "finished", "The certificate was renewed.\nNew end date: in 89 days."),
            ("restart_container", "finished", "espocrm restarted."),
            ("os_updates", "failed", "apt could not reach the mirror.\nNothing was changed."),
            ("take_snapshot", "finished", "Snapshot taken."),
            ("fix_upload_owner", "refused", "Not allowed on this server (actions.conf)."),
            ("crm_patch", "finished", "EspoCRM 10.1.5 is running.\napp-check passed.")]
    for i, (key, state, output) in enumerate(rows):
        out.append({"id": f"a-{i}", "action": key, "label": server_actions.MENU.get(key, (key,))[0],
                    "params": {"container": "espocrm"} if key == "restart_container" else {},
                    "asked_at": _ago(200 + i * 1500), "asked_by": "Admin" if i % 2 == 0 else "Pat Keeper",
                    "state": state, "snapshot_id": f"snap-{4100 + i}" if key in ("os_updates", "crm_patch") else "",
                    "output": output})
    return out


def build():
    app = ambassador_preview.build()
    settings = Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM")

    @app.get("/preview")
    def index() -> HTMLResponse:
        links = [("/servers/", "Server Administration: the list of servers"),
                 ("/servers/?server=s-1", "Server Administration: a server (choose the Actions tab)"),
                 ("/servers/?rows=none", "Server Administration with no server listed"),
                 ("/ambassador/", "The Ambassador Program: My activity (below the form)"),
                 ("/ambassador/review/", "The Ambassador Program: the review list")]
        items = "".join(f'<li><a href="{href}">{text}</a></li>' for href, text in links)
        return HTMLResponse(f"<!DOCTYPE html><title>Grids with no filter</title><h1>Grids with no filter</h1><ul>{items}</ul>")

    @app.get("/servers/")
    def servers_page(request: Request) -> HTMLResponse:
        rows = request.query_params.get("rows")
        if rows in ("none", "some"):
            STATE["rows"] = rows
        return HTMLResponse(render_page((SERVERS / "index.html").read_text(encoding="utf-8"), settings),
                            headers={"Cache-Control": "no-store"})

    @app.get("/servers/api/session")
    def session() -> dict:
        return {"name": "Admin", "userName": "admin", "isAdmin": True}

    @app.get("/servers/api/servers")
    def servers() -> dict:
        return {"servers": _servers(), "agentVersion": "1.4.0", "account": None, "hosting": None,
                "tokenSet": True, "snapshotTokenSet": True, "menu": server_actions.menu(), "setup": [],
                "setupLink": "/setup/"}

    @app.get("/servers/api/servers/{sid}/actions")
    def actions(sid: str) -> dict:
        return {"actions": _actions() if sid != "s-2" else []}

    @app.get("/servers/api/servers/{sid}/{rest:path}")
    def other(sid: str, rest: str) -> dict:
        return {}

    @app.get("/api/portal/preferences/{key}")
    def get_pref(key: str) -> dict:
        return {"key": key, "value": PREFS.get(key), "stored": True}

    @app.put("/api/portal/preferences/{key}")
    async def put_pref(key: str, request: Request) -> dict:
        body = await request.json()
        PREFS[key] = body.get("value")
        return {"key": key, "value": body.get("value"), "stored": True}

    app.mount("/servers", StaticFiles(directory=str(SERVERS)), name="servers")
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    base = f"http://localhost:{args.port}"
    print("The grids with no filter, on the shared toolbar:")
    print(f"  {base}/preview")
    print(f"  {base}/servers/")
    print(f"  {base}/servers/?server=s-1   (then the Actions tab)")
    print(f"  {base}/ambassador/")
    print(f"  {base}/ambassador/review/")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
