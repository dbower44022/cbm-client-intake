"""A local copy of the activity page, for checking its Person filter with
several people ticked (#139, ``prds/139-filter-multi-select-plan.md``, task 6).

Serves the real ``activity/frontend`` and ``frontend/shared`` files, rendered
by ``core.branding.render_page``, and answers the page through the REAL
``activity/router.py`` and ``activity/service.py``. Only the CRM is a
stand-in: an in-memory one that applies the ``where`` it is sent, holding
about 1,700 application actions and CRM notes over 60 days by six people and
the application's own jobs. No CRM, no database, no sign-in: nothing here
touches a live system.

Start it (from the repository root)::

    uv run python scripts/dev/filter_several_activity_preview.py --port 9891

It prints its links; ``/preview`` lists them too. Choices on a page link:

- ``?several=off``  the setting FILTER_SEVERAL off (one person, round buttons)
- ``?several=on``   the setting on again (the default here)
- ``?fresh=1``      forget the remembered filters, sort and widths first
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ["ACTIVITY_PAGE"] = "true"

import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import HTMLResponse, RedirectResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

import activity.router as activity_router  # noqa: E402
from core import action_log  # noqa: E402
from core.branding import render_page  # noqa: E402
from core.config import Settings  # noqa: E402
from core.espo import EspoError  # noqa: E402

PORT = 9891
ME = {"userId": "6a2b8368418e40000", "userName": "pat.admin", "name": "Pat Rivera", "isAdmin": True,
      "teams": ["System Management Team"], "token": "local"}
PREFS: dict[str, object] = {}
KEY_USER = "6a186482490b9f3f2"
STAFF = ["Pat Rivera", "Jane Staff", "Marcus Bell", "Ines Duarte", "Theo Lang", "Wanda Cho"]
USERS = [{"id": f"6a2b8368418e4{n:04x}", "name": name, "userName": name.lower().replace(" ", ".") + "@example.org",
          "type": "regular", "isActive": n != 2} for n, name in enumerate(STAFF)]
JOBS = ["nightly clean-up", "assignment repair", "receipt sweep"]
TYPES = ["CMentorProfile", "CEngagement", "Contact", "Account"]


def _stamp(days: float, minute: int) -> str:
    when = datetime.now(timezone.utc) + timedelta(days=days, minutes=minute)
    return when.strftime("%Y-%m-%d %H:%M:%S")


def _data() -> tuple[list[dict], list[dict]]:
    rnd = random.Random(139)
    rows, notes = [], []
    for n in range(1100):
        days = -(rnd.random() ** 1.6) * 60
        system = rnd.random() < 0.15
        user = rnd.choice(USERS)
        rows.append({
            "createdAt": _stamp(days, n % 50), "app": rnd.choice(["Mentor Administration", "Client Administration"]),
            "category": action_log.CAT_RECORD_EDIT, "actionType": action_log.ACT_RECORD_EDITED,
            "actorName": action_log.SYSTEM_ACTOR_PREFIX + rnd.choice(JOBS) if system else user["name"],
            "summary": "Saved Mentor Status.", "outcome": "Success",
            "recordType": rnd.choice(TYPES), "recordId": f"6a87e7247d54{rnd.randint(0, 400):05x}",
            "details": json.dumps({"fields": {"mentorStatus": {"from": "Provisional", "to": "Active"}}}),
        })
    for n in range(600):
        days = -(rnd.random() ** 1.6) * 60
        user = rnd.choice(USERS)
        by_key = rnd.random() < 0.1
        notes.append({
            "type": "Update", "createdAt": _stamp(days, n % 47), "createdById": KEY_USER if by_key else user["id"],
            "createdByName": "API" if by_key else user["name"], "parentType": rnd.choice(TYPES),
            "parentId": f"6a87e7247d54{rnd.randint(401, 800):05x}",
            "data": {"fields": [], "attributes": {"was": {}, "became": {}}, "value": "Active"},
        })
    return rows, notes


class LocalCrm:
    """A stand-in CRM that applies the ``where`` it is sent."""

    def __init__(self) -> None:
        self.rows, self.notes = _data()

    @classmethod
    def _fits(cls, row: dict, clause: dict) -> bool:
        kind, value = clause["type"], clause.get("value")
        if kind == "or":
            return any(cls._fits(row, c) for c in value)
        got = row.get(clause.get("attribute"))
        if kind == "in":
            return got in value
        if kind == "notIn":
            return got not in value
        if kind == "equals":
            return got == value
        if kind == "startsWith":
            return str(got or "").startswith(value)
        if kind == "isNotNull":
            return got is not None
        if kind == "after":
            return str(got) > value
        if kind == "before":
            return str(got) < value
        raise EspoError(f"list failed: HTTP 400 (unknown where {kind})")

    async def get(self, entity, rid, select=None):
        for u in USERS:
            if u["id"] == rid:
                return u
        raise EspoError("get User failed: HTTP 404")

    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0, order_by=None, order=None):
        if max_size > 200:
            raise EspoError("list failed: HTTP 403")
        if entity == "User":
            data = sorted(USERS, key=lambda u: u["name"])
        elif entity in ("Note", action_log.ACTION_LOG_ENTITY):
            data = [r for r in (self.notes if entity == "Note" else self.rows)
                    if all(self._fits(r, c) for c in where or [])]
            data.sort(key=lambda r: r["createdAt"], reverse=True)
            print(f"  CRM list {entity}: {len(data)} rows for where={json.dumps(where)[:300]}", flush=True)
        else:  # a record-name read
            ids = next(c["value"] for c in where if c["attribute"] == "id")
            data = [{"id": i, "name": f"Record {i[-3:]}"} for i in ids]
        return {"total": len(data), "list": data[offset:offset + max_size]}

    async def app_user(self):
        return {"user": {"id": KEY_USER}}

    async def i18n(self, scope):
        if scope == "Global":
            return {"Global": {"scopeNames": {"CMentorProfile": "Mentor", "CEngagement": "Engagement",
                                              "Account": "Company"}}}
        return {scope: {"fields": {"mentorStatus": "Mentor Status"}}}

    async def metadata(self, key):
        return {"stream": True, "statusField": "mentorStatus"}


def build() -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    crm = LocalCrm()
    activity_router.current_user = lambda request, key=None: ME
    activity_router.service.key_client = lambda settings: crm

    @app.get("/")
    def root():
        return RedirectResponse("/preview")

    @app.get("/preview")
    def preview():
        rows = "".join(f'<li><a href="{url}">{text}</a></li>' for url, text in _links(""))
        return HTMLResponse(
            "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><title>The activity page: several people</title>"
            "<style>body{font:16px/1.5 system-ui,sans-serif;margin:2rem;color:#111827}li{margin:.3rem 0}</style></head>"
            f"<body><h1>The activity page: the Person filter with several people (#139)</h1><ul>{rows}</ul>"
            "<p>Canned data behind the real route and service. Nothing here reaches a live system.</p></body></html>")

    @app.get("/healthz")
    def healthz():
        return {"version": "preview", "environment": "dev", "releaseTag": None}

    @app.get("/api/portal/me")
    def me():
        return {"name": ME["name"], "userName": ME["userName"], "email": "pat.rivera@example.com", "isAdmin": True,
                "teams": ME["teams"], "training": False, "chapter": "Riverside Business Mentors",
                "links": {"docs": "https://docs.example.com/", "trainingCenter": "/courses/", "mySettings": None}}

    @app.get("/api/portal/preferences/{key}")
    def get_pref(key: str):
        return {"key": key, "value": PREFS.get(key), "stored": True}

    @app.put("/api/portal/preferences/{key}")
    async def put_pref(key: str, request: Request):
        body = await request.json()
        PREFS[key] = body.get("value")
        return {"key": key, "value": body.get("value"), "stored": True}

    @app.get("/api/portal/drafts")
    def drafts():
        return {"drafts": []}

    @app.get("/reporting/api/state")
    def reporting_state():
        return {"reports": False, "detail": False, "myReports": False}

    @app.get("/api/help/state")
    def help_state():
        return {"available": False, "words": "The help assistant is not part of this local copy."}

    @app.get("/api/courses/mine")
    def courses_mine():
        return {"courses": []}

    @app.post("/api/client-errors")
    def client_errors():
        return {"ok": True}

    @app.get("/activity/")
    def activity_page(request: Request):
        q = request.query_params
        several = (q.get("several") or request.cookies.get("several") or "on") != "off"
        if q.get("fresh"):
            PREFS.clear()
        settings = Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM",
                            ui_look=True, ui_popups=True, ui_header=True, ui_grids=True, filter_several=several)
        html = render_page((ROOT / "activity/frontend/index.html").read_text(encoding="utf-8"), settings)
        resp = HTMLResponse(html, headers={"Cache-Control": "no-store"})
        resp.set_cookie("several", "on" if several else "off", path="/")
        return resp

    app.include_router(activity_router.router)          # the real routes
    app.mount("/shared", StaticFiles(directory=str(ROOT / "frontend/shared")), name="shared")
    app.mount("/activity", StaticFiles(directory=str(ROOT / "activity/frontend")), name="activity")

    @app.middleware("http")
    async def fresh(request: Request, call_next):
        resp = await call_next(request)
        resp.headers["Cache-Control"] = "no-store"
        return resp

    return app


def _links(base: str) -> list[tuple[str, str]]:
    return [
        (f"{base}/activity/?several=on&fresh=1", "The activity page, FILTER_SEVERAL on: tick several people"),
        (f"{base}/activity/?several=off&fresh=1", "The activity page, FILTER_SEVERAL off: one person, as before"),
        (f"{base}/activity/?several=on", "The activity page, the setting on, with what was remembered"),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    base = f"http://localhost:{args.port}"
    print("The activity page, several people:")
    print(f"  {base}/preview")
    for url, text in _links(base):
        print(f"  {url}   {text}")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
