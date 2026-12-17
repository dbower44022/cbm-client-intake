"""A local copy of Marketing Management's three older Lists screens on the grid standard (#129).

The older screens show only where the newer list screens are switched off
(``CAMPAIGN_LIST_SCREENS`` off, the session's ``listScreensOn`` false). This
copy serves the Marketing Management preview (``grid_marketing_preview.py``)
with that one answer changed, so the Lists tab opens on the older screens:

- the list of lists (Type and Status, opening on Active; a search);
- a list's Used by (no filter, no search: the count and Options);
- a list's members (the server searches, sorts and counts; it scrolls).

Canned data only. No CRM, no database, no sign-in: nothing here touches a
live system.

Start it (from the repository root)::

    uv run python scripts/dev/grid_old_lists_preview.py

``?fresh=1`` on a link forgets the remembered filters, sort and widths.
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import HTMLResponse  # noqa: E402

_spec = importlib.util.spec_from_file_location("grid_marketing_preview", Path(__file__).with_name("grid_marketing_preview.py"))
mk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mk)

PORT = 9041
API = "/campaigns/api"


def build() -> FastAPI:
    inner = mk.build()
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get(API + "/session")
    def session():
        # The one change: the newer list screens are off, so the older ones show.
        return {**_inner_session(), "listScreensOn": False}

    def _inner_session():
        for route in inner.router.routes:
            if getattr(route, "path", "") == API + "/session":
                return route.endpoint()
        return {}

    @app.get(API + "/lists/{list_id}/used-by")
    def used_by(list_id: str):
        n = sum(ord(ch) for ch in list_id) % 5
        return {"usedBy": [{"campaignId": c["id"], "name": c["name"], "kind": c["campaignKind"],
                            "status": c["campaignStatus"], "date": c["startDate"], "reach": c["reached"]}
                           for c in mk.CAMPAIGNS[n:n + 2 + n]]}

    @app.get(API + "/lists/{list_id}/counts")
    def counts(list_id: str):
        return {"members": 412, "counts": [{"label": "Email", "count": 290, "skipped": 122},
                                           {"label": "Postcard", "count": 330, "skipped": 82}]}

    @app.get("/preview")
    def preview(request: Request):
        base = str(request.base_url).rstrip("/")
        rows = "".join(f'<li><a href="{url}">{text}</a></li>' for url, text in _links(""))
        return HTMLResponse(
            "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><title>The older Lists screens</title>"
            "<style>body{font:16px/1.5 system-ui,sans-serif;margin:2rem;color:#111827}li{margin:.3rem 0}</style></head><body>"
            "<h1>Marketing Management's older Lists screens on the grid standard</h1>"
            f"<ul>{rows}</ul><p>Served from <code>{base}</code> with canned data. Nothing here reaches a live system.</p>"
            "</body></html>")

    app.router.routes.extend(inner.router.routes)
    app.user_middleware = inner.user_middleware
    return app


def _links(base: str) -> list[tuple[str, str]]:
    dynamic, static = mk.LISTS[0]["id"], mk.LISTS[5]["id"]
    return [
        (f"{base}/campaigns/?fresh=1#lists", "The list of lists (opens on Active)"),
        (f"{base}/campaigns/#lists?list={dynamic}", "A dynamic list: Used by, and its members with Brought in by"),
        (f"{base}/campaigns/#lists?list={static}", "A static list: Used by, and its members"),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    base = f"http://localhost:{args.port}"
    print("The older Lists screens on the grid standard:")
    print(f"  {base}/preview")
    for url, text in _links(base):
        print(f"  {url}   {text}")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
