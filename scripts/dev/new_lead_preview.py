"""A local copy of + New lead, one lead entered by hand (#155).

Serves the real Marketing Management page, and answers its leads with the REAL
code (``campaigns/router.py``, ``campaigns/hand_entry.py``,
``campaigns/imports.py``, ``campaigns/leads.py``) over an invented CRM and an
invented database held in memory. So what a typed lead becomes, the question
about a repeated name and every refusal are the application's own. The other
tabs answer with the canned data of ``grid_marketing_preview.py``. Nothing here
touches a live system, and everything is forgotten when it stops.

Start it (from the repository root)::

    uv run python scripts/dev/new_lead_preview.py

It prints its links; ``/new-lead-preview`` lists them with what to type. On any
link of the page:

- ``?ui=off`` / ``?ui=on``          the shared pop-up and look off, or on (the default)
- ``?choice=off`` / ``?choice=on``  a CRM without, or with, "Entered by hand"
- ``?db=off`` / ``?db=on``          no application database, or one
"""
from __future__ import annotations

import argparse
import asyncio
import importlib.util
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import HTMLResponse, JSONResponse  # noqa: E402

import campaigns.router as router_mod  # noqa: E402
from campaigns import config as cfg  # noqa: E402
from core.branding import render_page  # noqa: E402
from core.config import Settings  # noqa: E402
from core.espo import EspoError, EspoTransportError  # noqa: E402
from tests.test_campaign_new_lead import HandCrm, HandStore  # noqa: E402

_spec = importlib.util.spec_from_file_location("grid_marketing_preview", Path(__file__).with_name("grid_marketing_preview.py"))
mk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mk)

PORT = 9073
API = "/campaigns/api"
FLAGS = {"choice": True, "db": True}

#: What to type, and what the invented CRM then does.
TRY = [
    ("Blue Heron Cafe", "an ordinary new lead: Unqualified alone, Qualified with a website or an email"),
    ("Riverside Bakery", "one lead has this name already: the question"),
    ("Salt and Vine", "three leads have it: the question for several"),
    ("Harbor Street Records", "its one lead is stopped (Do Not Contact)"),
    ("Marigold Pet Grooming, website marigoldpets.example.com", "matches a company: Duplicate"),
    ("Anything, email ana.ruiz@example.com", "matches a contact: Duplicate"),
    ("Slow Cafe", "takes five seconds: press Add lead twice, or Cancel"),
    ("Lost Answer Cafe", "the CRM saves it and its answer is lost: press Add lead again"),
    ("Refused Cafe", "the CRM refuses for lack of permission"),
    ("Wrong Value Cafe", "the CRM refuses a value"),
]


class PreviewCrm(HandCrm):
    """The tests' CRM, with the Leads list's searches and a few names that make
    the CRM misbehave."""

    async def metadata(self, key):
        self.choice = FLAGS["choice"]
        out = await super().metadata(key)
        if key == f"entityDefs.{cfg.PROSPECT}.fields":
            sources = [*mk.pilot.LEAD_SOURCES, *([cfg.SOURCE_BY_HAND] if self.choice else [])]
            out = {**out, "leadSource": {"options": list(dict.fromkeys(["", *sources, *cfg.IMPORT_SOURCES]))}}
        return out

    def _match(self, row, clause):
        kind, value = clause.get("type"), clause.get("value")
        have = row.get(clause.get("attribute") or "")
        if kind == "and":
            return all(self._match(row, c) for c in value)
        if kind in ("greaterThanOrEquals", "lessThanOrEquals"):
            return have not in (None, "") and (have >= value if kind[0] == "g" else have <= value)
        if kind == "notEquals":
            return have != value
        if kind == "isTrue":
            return bool(have)
        return super()._match(row, clause)

    async def list(self, entity, *, where=None, max_size=50, offset=0, order_by=None, order=None, **kw):
        page = await super().list(entity, where=where, max_size=100000, offset=0)
        rows = sorted(page["list"], key=lambda r: str(r.get(order_by) or ""), reverse=order == "desc") if order_by else page["list"]
        return {"total": len(rows), "list": rows[offset:offset + max_size]}

    async def create(self, entity, payload):
        name = payload.get("businessName", "")
        if name.startswith("Refused"):
            raise EspoError("create CProspect failed: HTTP 403 ")
        if name.startswith("Wrong Value"):
            raise EspoError("create CProspect failed: HTTP 400 [Field validation failure; entityType: CProspect, "
                            "field: phone, type: valid.]")
        if name.startswith("Slow"):
            await asyncio.sleep(5)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        row = await super().create(entity, {**payload, "createdAt": now, "modifiedAt": now})
        if name.startswith("Lost Answer"):
            raise EspoTransportError("create CProspect failed: timed out")
        return row


def world() -> PreviewCrm:
    crm = PreviewCrm()
    for lead in mk.pilot.LEADS:
        if not lead["businessName"].startswith("Riverside Bakery"):
            crm.add(cfg.PROSPECT, dict(lead))
    held = [
        ("Riverside Bakery LLC", "Lakewood", "44107", "Qualified", "", "State filing", "2026-11-03 15:00:00"),
        ("Salt & Vine LLC", "Cleveland", "44113", "Unqualified", "", "List", "2026-09-14 15:00:00"),
        ("SALT & VINE", "", "", "Converted", "", "Information request", "2026-10-02 15:00:00"),
        ("Salt and Vine, Inc.", "Parma", "44129", "Qualified", "", "Partner file", "2026-12-01 15:00:00"),
        ("Harbor Street Records", "Euclid", "44123", "Qualified", "Do Not Contact", "State filing", "2026-08-20 15:00:00"),
    ]
    for n, (name, city, zip_, status, stopped, source, at) in enumerate(held):
        crm.add(cfg.PROSPECT, {"id": f"held{n:012d}", "name": name, "businessName": name, "mailingAddressCity": city,
                               "mailingAddressPostalCode": zip_, "leadStatus": status, "sideExit": stopped,
                               "leadSource": source, "createdAt": at, "modifiedAt": at})
    crm.add(cfg.ACCOUNT, {"id": "company00000001", "name": "Marigold Pet Grooming LLC", "website": "https://marigoldpets.example.com",
                          "billingAddressPostalCode": "44107"})
    crm.add(cfg.CONTACT, {"id": "contact00000001", "name": "Ana Ruiz", "emailAddress": "ana.ruiz@example.com"})
    return crm


def build() -> FastAPI:
    crm, store = world(), HandStore()
    settings = Settings(_env_file=None, campaigns_enabled=True, lead_ladder=True, espo_dry_run=False,
                        organization_abbreviation="RBM")
    me = {"name": mk.ME["name"], "userName": mk.ME["userName"], "userId": mk.ME["userId"], "isAdmin": False}
    router_mod.get_settings = lambda: settings
    router_mod._actor = lambda request: (me, crm)
    router_mod._api_client = lambda s, request: crm
    router_mod._system_client = lambda s: crm

    async def record(client, **kw):
        crm.add("CActionLog", {"recordId": kw["parent_id"], "actionType": kw["action"], "summary": kw["summary"],
                               "actorName": kw["actor_name"], "details": kw.get("details"),
                               "createdAt": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")})
    router_mod.record_action = record

    inner = mk.build()
    canned = {r.path: r.endpoint for r in inner.router.routes if hasattr(r, "endpoint")}
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def flags(request: Request, call_next):
        if request.url.path == "/campaigns/":
            for flag in FLAGS:
                if request.query_params.get(flag) in ("on", "off"):
                    FLAGS[flag] = request.query_params[flag] == "on"
        app.state.campaign_store = store if FLAGS["db"] else None
        return await call_next(request)

    @app.get("/new-lead-preview")
    def index():
        links = [("/campaigns/?ui=on&choice=on&db=on#prospects", "The Leads tab, with the shared pop-up"),
                 ("/campaigns/?ui=off&choice=on&db=on#prospects", "The same with the shared pop-up and look off"),
                 ("/campaigns/?ui=on&choice=off&db=on#prospects", "A CRM without the choice: no button"),
                 ("/campaigns/?ui=on&choice=on&db=off#prospects", "No application database")]
        items = "".join(f'<li><a href="{u}">{t}</a></li>' for u, t in links)
        names = "".join(f"<li><strong>{n}</strong>: {t}</li>" for n, t in TRY)
        return HTMLResponse("<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><title>New lead</title>"
                            "<style>body{font:16px/1.6 system-ui,sans-serif;margin:2rem}</style></head><body><h1>New lead</h1>"
                            f"<ul>{items}</ul><h2>What to type as the business name</h2><ul>{names}</ul>"
                            "<p>Invented records only. Everything is forgotten when this copy stops.</p></body></html>")

    @app.get("/new-lead-preview/state")
    def made():
        """What the invented CRM was given, for the browser test."""
        return JSONResponse({"created": [p for _, p in crm.created], "history": list(crm.rows.get("CActionLog", {}).values()),
                             "links": [u for u in crm.updated if "alreadyKnownCompanyId" in u[2]]})

    @app.get(API + "/session")
    def session():
        return {**canned[API + "/session"](), "handSources": list(cfg.HAND_SOURCES), "storeAvailable": True}

    @app.get(API + "/fields")
    async def fields():
        out = canned[API + "/fields"]()
        live = await crm.metadata(f"entityDefs.{cfg.PROSPECT}.fields")
        out["prospectOptions"]["leadSource"] = [o for o in live["leadSource"]["options"] if o]
        return out

    @app.get("/campaigns/lead/{lead_id}")
    def lead_page(lead_id: str, request: Request):
        ui = request.cookies.get("gridmk_ui") != "off"
        html = render_page((ROOT / "campaigns/frontend/index.html").read_text(encoding="utf-8"), mk.pilot._settings(ui))
        return HTMLResponse(html.replace("<head>", '<head>\n  <base href="/campaigns/" />', 1), headers={"Cache-Control": "no-store"})

    # The lead's own page reads these two as well; unanswered, it says "Not Found".
    @app.get(API + "/prospects/partner-options")
    def partner_options():
        return {"options": []}

    @app.get("/enrichment/api/lead/{lead_id}")
    def lead_research(lead_id: str):
        return {"available": False}

    app.add_api_route(API + "/prospects/imports", canned[API + "/prospects/imports"])
    # The leads are the application's own; the rest of the page stays canned.
    for route in router_mod.api_router.routes:
        if route.path == API + "/prospects" or route.path.startswith((API + "/prospects/{prospect_id}", API + "/prospects/export")):
            app.router.routes.append(route)
    app.mount("/", inner)
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    print(f"New lead:\n  http://localhost:{args.port}/new-lead-preview\nStop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
