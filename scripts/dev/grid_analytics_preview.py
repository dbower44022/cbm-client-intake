"""A local copy of Analytics' grids on the grid standard, for reviewing.

Serves the real ``analytics/frontend`` and ``frontend/shared`` files, rendered
by ``core.branding.render_page``, and answers the page's API calls with canned
data. No CRM, no database, no sign-in: nothing here touches a live system.

The grids (``prds/grid-standard-plan.md``, rulings GS1 to GS11):

- Manage, the metric library: five declared filters (Record type, Applies to,
  Source, On a page, Shape), the search, + New metric and Deleted built-ins in
  the toolbar, Options at the right end.
- Manage, the pages list: two declared filters (Where it appears, Source).
- Manage, Suggestions: no filter and no search; the count and Options.
- A dashboard's tables (the ``rows`` result shape, the ranked list and the
  two-field table): hosted by the panel's own Other actions menu (the count
  beside the panel's title, Clear sort and Reset columns under a ruled line),
  at a wide and a narrow panel width. With ``?upgrade=off`` the panels have
  no menu, so each table has the toolbar: the count and Options above it.
- The drill-down pop-up (click a figure or a bar on the dashboard): the count
  and Other Actions above its list, which loads further rows on scrolling.
- ``/preview/home-table``: the three kinds of table, and a drill-down, on a
  page that loads the grid without the toolbar's script, as the home page
  does: each table is a plain list (ruling GS12: no sort, no resizing,
  nothing below); the drill-down is as it was (Show more).

A member's filters, sort and column widths are kept in memory until the
server stops, so they survive a reload, as the real preferences do.

Start it (from the repository root)::

    uv run python scripts/dev/grid_analytics_preview.py

It prints its links; ``/preview`` lists them too. Choices on any page link:

- ``?ui=off``     every UI switch off, as Cleveland's production has them
- ``?ui=on``      every UI switch on again (the default)
- ``?fresh=1``    forget the remembered filters, sort and widths first
- ``?manage=metrics|pages|suggestions``  open the Manage view on that tab
- ``?upgrade=off`` the analytics upgrade off (no panel menu); ``?upgrade=on`` on again

Only the grids are canned. The editors open, and their saves answer with
little or nothing.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import HTMLResponse, RedirectResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from core.branding import render_page  # noqa: E402
from core.config import Settings  # noqa: E402

PORT = 9027
FILES = ROOT
PREFS: dict[str, object] = {}
ME = {"userName": "dana.staff", "name": "Dana Whitlock"}

RECORD_TYPES = [
    {"entity": "CEngagement", "label": "Engagement"}, {"entity": "CMentorProfile", "label": "Mentor"},
    {"entity": "CSession", "label": "Session"}, {"entity": "CPartnerProfile", "label": "Partner"},
    {"entity": "CSponsorProfile", "label": "Funder"}, {"entity": "Contact", "label": "Contact"},
    {"entity": "Account", "label": "Company"},
]


def _settings(ui: bool) -> Settings:
    if not ui:
        return Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM")
    return Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM",
                    ui_look=True, ui_popups=True, ui_header=True, ui_grids=True)


def _metrics() -> dict:
    shapes = ["scalar", "series", "breakdown", "rows", "matrix"]
    names = ["Active clients", "New engagements", "Sessions held", "Hours mentored", "Engagements by status",
             "Engagements by industry", "Clients waiting for a mentor", "Mentor capacity", "Active mentors",
             "Sessions per month", "Partner referrals", "Funder contributions", "Open information requests",
             "Clients by city", "Average days to assignment", "Engagements closed", "No-show sessions",
             "Mentors by expertise", "Companies by type", "Contacts added"]
    builtins, metrics = [], []
    for n, name in enumerate(names):
        ent = RECORD_TYPES[n % len(RECORD_TYPES)]["entity"]
        key = name.lower().replace(" ", "_")
        row = {"key": key, "name": name, "entity": None if n % 7 == 6 else ent, "result_shape": shapes[n % len(shapes)],
               "applies_to": ["system"] if n % 3 else ["system", ent], "editable": n % 7 != 6,
               "usedBy": ["Chapter Analytics"] if n % 2 == 0 else [], "definition": {"aggregation": {"kind": "count"}}}
        builtins.append(row)
    own = [("Active partners", "CPartnerProfile", "scalar", "count", ["Fundraising"]),
           ("Top mentors by sessions", "CSession", "breakdown", "rank", []),
           ("Share of engagements that are active", "CEngagement", "scalar", "ratio", ["Chapter Analytics", "Fundraising"]),
           ("Intake to active", "CEngagement", "breakdown", "funnel", []),
           ("Café Éclair's sessions", "CSession", "rows", "list", []),
           ("My sessions this quarter", "CSession", "scalar", "count", ["My Analytics"])]
    for n, (name, ent, shape, kind, used) in enumerate(own):
        metrics.append({"id": f"m{n}", "key": "own_" + name.lower().replace(" ", "_")[:30], "name": name, "entity": ent,
                        "result_shape": shape, "applies_to": ["MyHomePage"] if "My sessions" in name else ["system"],
                        "usedBy": used, "overridesBuiltin": False, "definition": {"filters": [], "aggregation": {"kind": kind}},
                        "default_viz": "stat", "cache_mode": "cached"})
    metrics.append({"id": "m90", "key": "active_mentors", "name": "Active mentors (ours)", "entity": "CMentorProfile",
                    "result_shape": "scalar", "applies_to": ["system", "CMentorProfile"], "usedBy": ["Chapter Analytics"],
                    "overridesBuiltin": True, "definition": {"filters": [], "aggregation": {"kind": "count"}}})
    builtins = [b for b in builtins if b["key"] != "active_mentors"]
    return {"builtins": builtins, "metrics": metrics, "recordTypes": RECORD_TYPES,
            "hiddenBuiltins": [{"key": "legacy_signups", "name": "Sign-ups (old count)"},
                               {"key": "legacy_hours", "name": "Hours (old count)"}]}


def _pages_admin() -> dict:
    return {
        "pages": [
            {"id": "p1", "key": "fundraising", "title": "Fundraising", "scope": "system", "panels": [{}, {}, {}],
             "overridesBuiltin": False, "default_range": "last12mo", "team_gate": [], "options": {}},
            {"id": "p2", "key": "chapter", "title": "Chapter Analytics", "scope": "system", "portal_dashboard": True,
             "panels": [{}] * 6, "overridesBuiltin": True, "default_range": "fytd", "team_gate": [], "options": {}},
            {"id": "p3", "key": "my-home", "title": "My Analytics", "scope": "MyHomePage", "panels": [{}] * 4,
             "overridesBuiltin": False, "default_range": "fytd", "team_gate": [], "options": {}},
        ],
        "builtins": [
            {"key": "chapter", "title": "Chapter Analytics", "scope": "system", "panelCount": 6},
            {"key": "operations", "title": "Operations", "scope": "system", "panelCount": 5},
            {"key": "feedback", "title": "Feedback", "scope": "system", "panelCount": 7},
            {"key": "record-mentor", "title": "Mentor", "scope": "CMentorProfile", "panelCount": 4},
            {"key": "record-engagement", "title": "Engagement", "scope": "CEngagement", "panelCount": 3},
            {"key": "record-partner", "title": "Partner", "scope": "CPartnerProfile", "panelCount": 3},
            {"key": "record-funder", "title": "Funder", "scope": "CSponsorProfile", "panelCount": 3},
            {"key": "record-contact", "title": "Contact", "scope": "Contact", "panelCount": 2},
            {"key": "record-company", "title": "Company", "scope": "Account", "panelCount": 2},
        ],
    }


def _table(count: int) -> dict:
    cities = ["Lakewood", "Parma", "Euclid", "Cleveland", "Shaker Heights"]
    return {"columns": [{"key": "name", "label": "Client", "link": "record"}, {"key": "city", "label": "City"},
                        {"key": "status", "label": "Status"}, {"key": "sessions", "label": "Sessions", "align": "right"}],
            "rows": [{"name": f"Riverside Bakery {n}" if n % 3 else f"Café Éclair {n}", "city": cities[n % 5],
                      "status": ["Active", "Assigned", "On-Hold"][n % 3], "sessions": (n * 7) % 13,
                      "href": f"/mentorsessions/?record=e{n}"} for n in range(1, count + 1)]}


RANKED = {"format": "number", "items": [
    {"id": f"m{n}", "label": name, "value": value} for n, (name, value) in enumerate([
        ("Priya Desai", 41), ("Luis Ortega", 36), ("Joe Mentor", 36), ("Dana Whitlock", 29), ("Sam Okafor", 22),
        ("Renée Dubois", 17), ("Tomás Álvarez", 9), ("Mei Tanaka", 4)])]}

MATRIX = {"format": "number", "columns": ["Active", "Assigned", "On-Hold", "Completed"], "rows": [
    {"label": label, "values": values, "total": sum(values)} for label, values in [
        ("Retail", [21, 6, 2, 14]), ("Food and drink", [18, 4, 3, 11]), ("Professional services", [15, 9, 0, 20]),
        ("Construction", [9, 2, 1, 5]), ("Health and wellness", [8, 3, 2, 6]), ("Manufacturing", [0, 7, 1, 2])]]}


def _dashboard() -> dict:
    def panel(key, title, width, shape, data, viz, noun=None):
        out = {"key": key, "title": title, "width": width, "viz": viz,
               "result": {"shape": shape, "data": data, "cached": False}}
        if noun:
            out["noun"] = noun   # what analytics.service gives a ranking (#129 (d))
        return out
    return {
        "page": {"key": "chapter", "title": "Chapter Analytics", "subtitle": "How the chapter is doing"},
        "timeRange": {"key": "last12mo", "label": "Last 12 months", "presets": ["last30d", "last90d", "last12mo", "all"]},
        "compare": None, "filters": [],
        "panels": [
            panel("active_clients", "Active clients", 3, "scalar", {"value": 184, "label": "clients"}, "stat"),
            panel("by_status", "Engagements by status", 5, "breakdown",
                  {"items": [{"label": "Active", "value": 84}, {"label": "Assigned", "value": 31},
                             {"label": "Pending Acceptance", "value": 12}, {"label": "On-Hold", "value": 9}]}, "bar"),
            panel("waiting", "Clients waiting for a mentor", 4, "rows", _table(6), "table"),
            panel("recent", "Recently active clients", 9, "rows", _table(40), "table"),
            panel("small", "Newest clients", 3, "rows", _table(4), "table"),
            panel("none", "Clients with no session yet", 4, "rows", {"columns": [], "rows": []}, "table"),
            panel("top_mentors", "Top mentors by sessions", 4, "breakdown", RANKED, "rank", "mentor|mentors"),
            panel("by_industry", "Engagements by industry and status", 8, "matrix", MATRIX, "table"),
            panel("top_narrow", "Top mentors (a narrow panel)", 3, "breakdown", RANKED, "rank", "mentor|mentors"),
        ],
    }


HOME_TABLE = """<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><meta name="cbm-org" content="{{org}}" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" /><title>A table where the toolbar is not loaded</title>
<link rel="stylesheet" href="/shared/tokens.css" /><link rel="stylesheet" href="/shared/charts.css" />
<link rel="stylesheet" href="/shared/grid.css" /></head><body><main style="padding:1rem">
<h1>Dashboard tables on a page that loads the grid without the toolbar's script: plain lists</h1>
<div style="display:flex;flex-wrap:wrap;gap:1rem;align-items:flex-start">
<div id="t" style="width:28rem;border:1px solid #d8dee6;border-radius:8px;padding:0.75rem"></div>
<div id="r" style="width:22rem;border:1px solid #d8dee6;border-radius:8px;padding:0.75rem"></div>
<div id="m" style="width:34rem;border:1px solid #d8dee6;border-radius:8px;padding:0.75rem"></div></div>
<h2>A figure whose records open in the drill-down, as it was (Show more)</h2><div id="n" style="width:28rem"></div></main>
<script src="/shared/busy.js"></script><script src="/shared/textsize.js"></script>
<script src="/shared/grid.js"></script><script src="/shared/charts.js"></script>
<script src="/shared/analytics-drill.js"></script>
<script>CBMCharts.renderPanel(document.getElementById("t"), { key: "home", viz: "table", result: { shape: "rows", data: __DATA__ } }, {});
CBMCharts.renderPanel(document.getElementById("r"), { key: "homerank", viz: "rank", result: { shape: "breakdown", data: __RANKED__ } }, {});
CBMCharts.renderPanel(document.getElementById("m"), { key: "homematrix", viz: "table", result: { shape: "matrix", data: __MATRIX__ } }, {});
CBMCharts.renderPanel(document.getElementById("n"), { key: "n", title: "Active clients", viz: "stat", result: { shape: "scalar", data: { value: 120 } } },
  { onDrill: CBMDrill.handler({ page: "chapter" }) });</script>
</body></html>"""


def build() -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def page(html: str, request: Request) -> HTMLResponse:
        q = request.query_params
        ui = (q.get("ui") or request.cookies.get("gridanalytics_ui") or "on") != "off"
        if q.get("fresh"):
            PREFS.clear()
        resp = HTMLResponse(render_page(html, _settings(ui)), headers={"Cache-Control": "no-store"})
        resp.set_cookie("gridanalytics_ui", "on" if ui else "off", path="/")
        if q.get("upgrade"):
            resp.set_cookie("gridanalytics_upgrade", "off" if q.get("upgrade") == "off" else "on", path="/")
        return resp

    @app.get("/")
    def root():
        return RedirectResponse("/preview")

    @app.get("/preview")
    def preview(request: Request):
        base = str(request.base_url).rstrip("/")
        items = "".join(f'<li><a href="{u}">{t}</a></li>' for u, t in _links(base))
        return HTMLResponse(f"<!DOCTYPE html><title>Analytics' grids</title><h1>Analytics' grids on the grid standard</h1><ul>{items}</ul>")

    @app.get("/preview/home-table")
    def home_table(request: Request):
        import json
        return page(HOME_TABLE.replace("__DATA__", json.dumps(_table(5))).replace("__RANKED__", json.dumps(RANKED))
                    .replace("__MATRIX__", json.dumps(MATRIX)), request)

    @app.get("/healthz")
    def healthz():
        return {"version": "preview", "environment": "dev"}

    @app.get("/api/portal/preferences/{key}")
    def get_pref(key: str):
        return {"key": key, "value": PREFS.get(key), "stored": True}

    @app.put("/api/portal/preferences/{key}")
    async def put_pref(key: str, request: Request):
        body = await request.json()
        PREFS[key] = body.get("value")
        return {"key": key, "value": body.get("value"), "stored": True}

    @app.get("/analytics/")
    def analytics_page(request: Request):
        html = (FILES / "analytics/frontend/index.html").read_text(encoding="utf-8")
        tab = request.query_params.get("manage")
        if tab in ("metrics", "pages", "suggestions"):
            # The preview's own shortcut into the Manage view; the page has none.
            html = html.replace("</body>", "<script>(function w(){var b=document.getElementById('manageBtn');"
                                "if(!b||b.hidden){setTimeout(w,50);return;}b.click();"
                                f"var t=document.querySelector('[data-mtab=\"{tab}\"]');if(t)t.click();}})();</script></body>")
        return page(html, request)

    @app.get("/analytics/api/session")
    def session(request: Request):
        upgrade = request.cookies.get("gridanalytics_upgrade") != "off"
        return {**ME, "isAdmin": True, "crmUrl": "", "pages": [{"key": "chapter", "title": "Chapter Analytics"},
                                                               {"key": "fundraising", "title": "Fundraising"}],
                "canAuthor": True, "authoringAvailable": True, "upgrade": upgrade, "agent": True}

    @app.get("/analytics/api/pages")
    def pages():
        return {"pages": [{"key": "chapter", "title": "Chapter Analytics"}, {"key": "fundraising", "title": "Fundraising"}]}

    @app.get("/analytics/api/pages/{key}")
    def page_view(key: str):
        return _dashboard()

    @app.post("/analytics/api/pages/{key}/refresh")
    def page_refresh(key: str):
        return _dashboard()

    @app.get("/analytics/api/admin/metrics")
    def admin_metrics():
        return _metrics()

    @app.get("/analytics/api/admin/pages")
    def admin_pages():
        return _pages_admin()

    @app.get("/analytics/api/admin/suggestions")
    def admin_suggestions(request: Request):
        if request.query_params.get("none"):
            return {"suggestions": []}
        return {"suggestions": [
            {"id": f"s{n}", "title": t, "userName": who, "updatedAt": f"2026-12-{10 + n:02d} 15:00:00",
             "metric": {"name": t, "entity": "CEngagement", "definition": {"filters": [], "aggregation": {"kind": "count"}}, "viz": "stat"},
             "turns": [{"role": "member", "text": "Show me " + t.lower()}, {"role": "agent", "text": "Here is a draft."}]}
            for n, (t, who) in enumerate([("New engagements by industry", "Joe Mentor"), ("Sessions per mentor", "Priya Desai"),
                                          ("Clients by city", "Luis Ortega")])]}

    @app.get("/analytics/api/admin/entities")
    def admin_entities():
        return {"entities": RECORD_TYPES}

    @app.get("/analytics/api/admin/fields")
    def admin_fields(entity: str = ""):
        return {"fields": [{"name": "status", "label": "Status", "type": "enum"},
                           {"name": "createdAt", "label": "Created", "type": "datetime", "date": True}],
                "links": [], "rankPaths": []}

    @app.post("/analytics/api/drill")
    async def drill(request: Request):
        body = await request.json()
        off = int(body.get("offset") or 0)
        rows = _table(120)["rows"][off:off + 50]
        return {"available": True, "heading": "Engagements", "range": "Last 12 months", "readAs": "viewer", "entity": "CEngagement",
                "columns": [{"key": "name", "label": "Client", "link": "record"}, {"key": "city", "label": "City"},
                            {"key": "status", "label": "Status"}],
                "rows": rows, "total": 120, "offset": off, "nextOffset": off + 50 if off + 50 < 120 else None, "outside": 0}

    app.mount("/shared", StaticFiles(directory=str(FILES / "frontend/shared")), name="shared")
    app.mount("/analytics", StaticFiles(directory=str(FILES / "analytics/frontend")), name="analytics")

    @app.middleware("http")
    async def fresh(request: Request, call_next):
        resp = await call_next(request)
        resp.headers["Cache-Control"] = "no-store"
        if resp.status_code == 404 and "/api/" in request.url.path:
            print(f"  (no canned answer for {request.method} {request.url.path})", flush=True)
        return resp

    return app


def _links(base: str) -> list[tuple[str, str]]:
    return [
        (f"{base}/analytics/?manage=metrics", "Manage: the metric library (five filters, the search, Deleted built-ins, + New metric)"),
        (f"{base}/analytics/?manage=pages", "Manage: the pages list (two filters)"),
        (f"{base}/analytics/?manage=suggestions", "Manage: Suggestions (the count and Options)"),
        (f"{base}/analytics/?upgrade=on", "A dashboard: its tables (rows, ranked list, two-field table) hosted by each panel's Other actions"),
        (f"{base}/analytics/?upgrade=off", "The same dashboard with no panel menu: each table under the count and Options"),
        (f"{base}/preview/home-table", "The three kinds of table where the toolbar's script is not loaded, as on the home page: plain lists"),
        (f"{base}/analytics/?manage=metrics&ui=off", "The metric library with every UI switch off, as production has them"),
        (f"{base}/analytics/?ui=on&fresh=1", "Switches on again, and everything remembered forgotten"),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    base = f"http://localhost:{args.port}"
    print("The grid standard: Analytics' grids:")
    print(f"  {base}/preview")
    for url, text in _links(base):
        print(f"  {url}   {text}")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
