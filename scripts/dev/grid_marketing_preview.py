"""A local copy of Marketing Management's grids on the grid standard, for reviewing.

Serves the real ``campaigns/frontend`` and ``frontend/shared`` files, rendered
by ``core.branding.render_page``, and answers the pages' API calls with canned
data. No CRM, no database, no sign-in: nothing here touches a live system.

The grids (``prds/grid-standard-plan.md``, rulings GS1 to GS11):

- Review, the lead research queue: filtered, searched, sorted and counted by
  this server from the page's own query parameters, a batch at a time, in
  both modes (Judge, Find contacts).
- Campaigns, in both sets of columns (lists only on and off).
- Calls, in both layouts (the side panel on and off), and Done today.
- The list of lists, Edit list's members, and a list's members page (about
  430 members; this server filters, searches, sorts and counts).
- Imports: the plain grid, and the import tool's Templates and History.
- A campaign's Links, Responses, Touches and Recipients (about 260
  recipients; this server filters, searches, sorts and counts).

Leads is here too, unchanged from the pilot, because it shares the page.

A member's filters, sort and column widths are kept in memory until the
server stops, so they survive a reload, as the real preferences do.

Start it (from the repository root)::

    uv run python scripts/dev/grid_marketing_preview.py

It prints its links; ``/preview`` lists them too. Choices on any page link:

- ``?ui=off``     every UI switch off, as Cleveland's production has them
- ``?ui=on``      every UI switch on again (the default)
- ``?fresh=1``    forget the remembered filters, sort and widths first
- ``?lo=1|0``     lists only on or off (the Campaigns grid's two sets of columns)
- ``?panel=1|0``  the Calls side panel on or off
- ``?tool=1|0``   the import tool on or off

Only the grids are canned. Other parts of these pages (a lead's page, the
Edit list builder, a campaign's run cards) answer with little or nothing.
"""
from __future__ import annotations

import argparse
import importlib.util
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from campaigns.calls import UNRECORDED_WARNING  # noqa: E402
from core.branding import render_page  # noqa: E402

# The pilot's preview holds the leads and the helpers; this one adds the rest.
_spec = importlib.util.spec_from_file_location("grid_pilot_preview", Path(__file__).with_name("grid_pilot_preview.py"))
pilot = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pilot)

PORT = 9011
ME = pilot.ME
PREFS: dict[str, object] = {}
FLAGS = {"lo": True, "panel": True, "tool": True}
_stamp, _day, _fold = pilot._stamp, pilot._day, pilot._fold

PARTNERS = [{"id": f"pa{n:014d}", "name": name} for n, name in enumerate(
    ["Lakewood Chamber of Commerce", "Heights Library", "North Coast Credit Union", "County Small Business Office",
     "Parma Chamber of Commerce", "West Side Market Vendors"], start=1)]
FUNDERS = [{"id": f"fu{n:014d}", "name": name} for n, name in enumerate(
    ["Erie Community Foundation", "First Lake Bank", "Gordon Family Fund"], start=1)]
EVENTS = [{"id": f"ev{n:014d}", "name": name} for n, name in enumerate(
    ["Reading a balance sheet", "Hiring your first employee", "Marketing on a small budget", "Pricing your work",
     "Starting a food business"], start=1)]
STAGES = ["Draft", "Ready", "Signed off", "Sent", "Results"]
STATUSES = ["Draft", "Awaiting sign-off", "Signed off", "Running", "Complete", "Cancelled"]
KINDS = ["Postcard", "Call", "Email", "SMS", "Social media"]


def _campaigns() -> list[dict]:
    rnd = random.Random(31)
    names = ["Spring postcard: new filings", "Lakewood chamber calls", "Summer workshop invitation",
             "Autumn postcard: food businesses", "Credit union referral follow-up", "Winter newsletter",
             "Balance sheet workshop: email", "Balance sheet workshop: texts", "Hiring workshop: postcard",
             "Parma chamber calls", "New daycare licences: postcard", "Food truck season: calls",
             "Pricing workshop: email", "Makers market follow-up", "Library partners: newsletter",
             "County new businesses: March", "County new businesses: June", "County new businesses: September",
             "Trade school graduates", "Heights neighbourhood postcard", "Dormant clients: check in",
             "Year-end thank you", "Marketing workshop: postcard", "Marketing workshop: email",
             "Marketing workshop: texts", "Food business workshop: calls", "Rocky River retail postcard",
             "Euclid home services calls", "Mentor recruiting: social posts", "Funder update: autumn",
             "Chamber breakfast follow-up", "Credit union members: email", "Home daycare owners: calls",
             "Spring cleaning services postcard", "Summer food trucks: texts", "Tutoring businesses: email"]
    out = []
    for n, name in enumerate(names, start=1):
        kind = "Social media" if "social" in name else rnd.choice(KINDS[:4])
        status = rnd.choices(STATUSES, [5, 3, 2, 3, 8, 1])[0]
        stage = None if status == "Cancelled" or kind == "Social media" else {
            "Draft": "Draft", "Awaiting sign-off": "Ready", "Signed off": "Signed off", "Running": "Sent",
            "Complete": "Results"}[status]
        start = -rnd.randint(5, 300)
        out.append({
            "id": f"c{n:015d}", "name": name, "campaignKind": kind, "campaignStatus": status, "stage": stage,
            "assignedUserName": rnd.choice([ME["name"], "Dana Whitfield", "Marcus Bell"]),
            "partners": rnd.sample(PARTNERS, rnd.choice([0, 0, 1, 1, 2])),
            "funders": rnd.sample(FUNDERS, rnd.choice([0, 0, 0, 1])),
            "events": rnd.sample(EVENTS, 1) if "workshop" in name.lower() else [],
            "startDate": _day(start), "endDate": _day(start + rnd.randint(7, 45)), "createdAt": _stamp(start - 4, 10),
            "links": rnd.randint(0, 4), "visits": rnd.randint(0, 240), "submissions": rnd.randint(0, 18),
            "reached": None if status in ("Draft", "Awaiting sign-off") else rnd.randint(40, 900),
        })
    return out


CAMPAIGNS = _campaigns()
pilot.CAMPAIGNS[:] = CAMPAIGNS[:6]        # the leads' "In a campaign" ids are the first six


def _calls() -> dict:
    rnd = random.Random(41)
    camps = [c for c in CAMPAIGNS if c["campaignKind"] == "Call"][:4] or CAMPAIGNS[:3]
    rows = []
    for n in range(64):
        c = rnd.choice(camps)
        city, _zip = rnd.choice(pilot.PLACES)
        first, last = rnd.choice(pilot.FIRST), rnd.choice(pilot.LAST)
        attempts = rnd.choice([0, 0, 0, 1, 1, 2, 3])
        later = rnd.random() < 0.12
        rows.append({
            "touchId": f"t{n:015d}", "campaignId": c["id"], "campaignName": c["name"],
            "name": f"{rnd.choice(['Riverside', 'Lakeside', 'Erie', 'West Park', 'Old Brooklyn'])} {rnd.choice(pilot.BUSINESS)}",
            "person": f"{first} {last}" if rnd.random() < 0.8 else "", "phone": f"(216) 555-{rnd.randint(100, 199):04d}",
            "city": city, "stage": rnd.choice(["Qualified", "Unqualified", "Prospect"]), "kind": "prospect",
            "business": True, "firstName": first, "lastName": last, "email": "", "website": "",
            "level": rnd.choice(["Identified", "Contactable", "Referred"]), "attempts": attempts,
            "lastAttempt": {"at": _stamp(-rnd.randint(1, 20), 11), "outcome": "No answer"} if attempts else None,
            "later": later, "plannedAt": _stamp(rnd.randint(1, 6) if later else -rnd.randint(0, 9), 10),
            "link": f"http://localhost:{PORT}/c/abc123/L{n:05d}", "linkNote": "", "doNotCall": False,
        })
    done = [{"name": r["name"], "person": r["person"], "outcome": rnd.choice(["No answer", "Interested", "Declined"]),
             "doneAt": _stamp(0, 9 + i % 6), "campaignName": r["campaignName"]} for i, r in enumerate(rows[:7])]
    return {"rows": rows, "campaigns": [{"id": c["id"], "name": c["name"],
                                         "brief": "<p>Say who you are, ask how the business is going, offer the free mentoring.</p>"}
                                        for c in camps],
            "warning": UNRECORDED_WARNING, "message": "", "doneToday": done, "counts": {"left": len(rows), "calledToday": len(done)}}


CALLS = _calls()


def _lists() -> list[dict]:
    rnd = random.Random(53)
    names = [("Everyone who opted in to email", "dynamic", True), ("Prospects, never mailed a card", "dynamic", True),
             ("Dormant clients", "dynamic", True), ("Qualified leads with a phone", "dynamic", True),
             ("Text opt-ins", "dynamic", True), ("Lakewood chamber members", "static", False),
             ("Workshop attendees 2026", "dynamic", False), ("Food businesses", "dynamic", False),
             ("Board and funders", "static", False), ("Do not include: asked to stop", "static", False),
             ("Heights library referrals", "dynamic", False), ("Credit union members", "static", False),
             ("New filings: spring", "dynamic", False), ("New filings: summer", "dynamic", False),
             ("New filings: autumn", "dynamic", False), ("Trade school graduates", "static", False),
             ("Makers market vendors", "static", False), ("Home daycare owners", "dynamic", False),
             ("Partners' primary contacts", "dynamic", False), ("Old newsletter list (2025)", "static", False),
             ("Pilot postcard list", "static", False), ("Test list: do not send", "static", False)]
    out = []
    for n, (name, kind, system) in enumerate(names, start=1):
        people = rnd.randint(8, 900)
        retired = name.startswith(("Old ", "Pilot ", "Test "))
        out.append({
            "id": f"l{n:015d}", "name": name, "kind": kind, "system": system, "status": "retired" if retired else "active",
            "notes": rnd.choice(["", "", "Rebuilt before every send.", "Ask Dana before changing.", "Used for the workshop series."]),
            "members": people, "needsRebuild": False,
            "counts": None if n % 9 == 0 else {"people": people, "email": int(people * .7), "text": int(people * .2),
                                               "postcard": int(people * .8), "notReachable": int(people * .05)},
            "countedAt": _stamp(-1, 3), "lastUsed": None if n % 4 == 0 else _stamp(-rnd.randint(2, 200), 14),
            "updatedAt": _stamp(-rnd.randint(1, 300), 11), "ccSync": kind == "dynamic" and n % 3 == 0,
            "partners": [PARTNERS[n % 6]["name"]] if n % 5 == 0 else [], "events": [EVENTS[n % 5]["name"]] if n % 7 == 0 else [],
            "funders": [], "recipe": {"include": [], "exclude": []},
        })
    return out


LISTS = _lists()
GROUPS = ["Leads at Qualified in Lakewood", "Contacts who opted in to email", "Everyone on Workshop attendees 2026"]


def _members() -> list[dict]:
    rnd = random.Random(67)
    out = []
    for n in range(432):
        first, last = rnd.choice(pilot.FIRST), rnd.choice(pilot.LAST)
        kind = rnd.choices(["lead", "contact", "client", "partner"], [5, 4, 1, 1])[0]
        reach = None if rnd.random() < 0.04 else "".join(
            ch for ch, p in (("e", .7), ("t", .25), ("p", .8)) if rnd.random() < p)
        city, _zip = rnd.choice(pilot.PLACES)
        out.append({"key": f"{kind}:m{n:015d}", "id": f"m{n:015d}", "type": kind, "name": f"{first} {last}",
                    "missing": False, "reach": reach, "group": rnd.choice([1, 1, 2, 2, 3]),
                    "details": {"company": f"{rnd.choice(['Riverside', 'Lakeside', 'Erie'])} {rnd.choice(pilot.BUSINESS)}",
                                "status": rnd.choice(["Qualified", "Prospect", "Active", "Unqualified"]),
                                "email": f"{first.lower()}.{last.lower()}@example.com" if reach and "e" in reach else "",
                                "phone": f"(216) 555-{rnd.randint(100, 199):04d}" if rnd.random() < .6 else "",
                                "city": city, "activity": _stamp(-rnd.randint(1, 300), 12)}})
    return out


MEMBERS = _members()


def _recipients() -> list[dict]:
    rnd = random.Random(71)
    out = []
    for n in range(264):
        first, last = rnd.choice(pilot.FIRST), rnd.choice(pilot.LAST)
        status = rnd.choices(["Delivered", "Sent", "Returned", "Planned", "Cancelled"], [60, 15, 8, 12, 5])[0]
        sent = None if status in ("Planned", "Cancelled") else _stamp(-rnd.randint(1, 20), 9)
        out.append({"who": f"{first} {last}", "reachedAt": f"{first.lower()}.{last.lower()}@example.com", "status": status,
                    "vendorStatus": "mailbox full" if status == "Returned" else "",
                    "outcome": rnd.choice(["", "", "Clicked", "Scanned"]) if status == "Delivered" else "",
                    "sentAt": sent, "returnedAt": _stamp(-1, 8) if status == "Returned" else None,
                    "opens": rnd.randint(0, 4) if status == "Delivered" else 0,
                    "clicks": rnd.randint(0, 2) if status == "Delivered" else 0, "scans": 0})
    return out


RECIPIENTS = _recipients()
TEMPLATES = [{"id": f"tp{n}", "name": name, "source": src, "entersAt": enters, "qualifiedBy": "", "listSource": ls,
              "referrerPartnerName": ref, "mapping": [{"column": "Business", "field": "businessName"},
                                                      {"column": "ZIP", "field": "mailingAddressPostalCode"}],
              "updatedBy": ME["name"], "updatedAt": _stamp(-n * 9, 10)}
             for n, (name, src, enters, ls, ref) in enumerate([
                 ("State filings, monthly", "State filing", "Qualified", "", ""),
                 ("Chamber member list", "List", "Unqualified", "Lakewood Chamber", "Lakewood Chamber of Commerce"),
                 ("Credit union referrals", "Partner file", "Unqualified", "North Coast Credit Union", "North Coast Credit Union"),
                 ("County new businesses", "State filing", "Qualified", "", ""),
                 ("Workshop sign-in sheet", "List", "Unqualified", "Workshops", "")], start=1)]


def _batches() -> list[dict]:
    rnd = random.Random(73)
    out = []
    for n, name in enumerate(pilot.LEAD_BATCHES):
        rows = sum(1 for p in pilot.LEADS if p["importBatch"] == name)
        applied = n % 6 != 0
        out.append({"id": f"b{n:03d}", "name": name, "source": rnd.choice(["State filing", "List", "Partner file"]),
                    "templateName": TEMPLATES[n % 5]["name"] if n % 2 else "", "fileName": name.lower().replace(" ", "-") + ".csv",
                    "rowCount": rows, "planStatus": "ready", "status": "applied" if applied else "planned",
                    "createdAt": _stamp(-30 - n * 3, 9), "appliedAt": _stamp(-30 - n * 3, 10) if applied else None,
                    "result": {"created": rows, "duplicates": rnd.randint(0, 6)} if applied else None,
                    "counts": {"create": rows}})
    return out


BATCHES = _batches()
LINKS = [{"id": f"k{n}", "name": name, "token": f"tok{n:04d}", "destination_kind": kind, "destination_target": target,
          "destination_label": label, "state": "retired" if n == 5 else "active"}
         for n, (name, kind, target, label) in enumerate([
             ("Postcard QR", "form", "client-intake", "Request a Mentor"), ("Chamber newsletter", "form", "info-request", "Request Information"),
             ("Library flyer", "programme", "", "Workshops and webinars"), ("Facebook post", "event", EVENTS[0]["id"], EVENTS[0]["name"]),
             ("Old flyer", "form", "client-intake", "Request a Mentor"), ("Website banner", "website", "/mentors/", "/mentors/")], start=1)]


def _sorted(rows: list[dict], sort: str, get=None) -> list[dict]:
    keys = [(p.partition(":")[0], p.partition(":")[2] == "desc") for p in (sort or "").split(",") if p.strip()]
    get = get or (lambda r, c: r.get(c))
    for col, desc in reversed(keys):
        have = [r for r in rows if get(r, col) not in (None, "")]
        blank = [r for r in rows if get(r, col) in (None, "")]
        have.sort(key=lambda r: (str(get(r, col)).lower() if isinstance(get(r, col), str) else get(r, col)), reverse=desc)
        rows = have + blank
    return rows


def build() -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def page(path: Path, request: Request) -> HTMLResponse:
        q = request.query_params
        ui = (q.get("ui") or request.cookies.get("gridmk_ui") or "on") != "off"
        if q.get("fresh"):
            PREFS.clear()
        for flag in FLAGS:
            if q.get(flag) in ("0", "1"):
                FLAGS[flag] = q.get(flag) == "1"
        html = render_page(path.read_text(encoding="utf-8"), pilot._settings(ui))
        resp = HTMLResponse(html, headers={"Cache-Control": "no-store"})
        resp.set_cookie("gridmk_ui", "on" if ui else "off", path="/")
        return resp

    @app.get("/")
    def root():
        return RedirectResponse("/preview")

    @app.get("/preview")
    def preview(request: Request):
        base = str(request.base_url).rstrip("/")
        rows = "".join(f'<li><a href="{url}">{text}</a></li>' for url, text in _links(""))
        return HTMLResponse(
            "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><title>Marketing Management on the grid standard</title>"
            "<style>body{font:16px/1.5 system-ui,sans-serif;margin:2rem;color:#111827}"
            "li{margin:.3rem 0}code{background:#eef3f9;padding:1px 4px;border-radius:4px}</style></head><body>"
            "<h1>Marketing Management on the grid standard</h1>"
            f"<ul>{rows}</ul>"
            "<p>Add <code>?ui=off</code> to a link to see the page with every UI switch off, as production has "
            "them; <code>?ui=on</code> turns them on again. Add <code>?fresh=1</code> to forget the remembered "
            "filters, sort and column widths. <code>?lo=0</code>, <code>?panel=0</code> and <code>?tool=0</code> "
            "turn off lists only, the Calls side panel and the import tool; <code>=1</code> turns each on again.</p>"
            f"<p>This copy is served from <code>{base}</code> with canned data. Nothing here reaches a live system.</p>"
            "</body></html>")

    @app.get("/healthz")
    def healthz():
        return {"version": "preview", "environment": "dev", "releaseTag": None}

    # --- what every page asks ----------------------------------------------------
    @app.get("/api/portal/me")
    def me():
        return {"name": ME["name"], "userName": ME["userName"], "email": "pat.rivera@example.com",
                "isAdmin": True, "teams": pilot.TEAMS, "training": False, "chapter": "Riverside Business Mentors",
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

    @app.get("/email-templates/api/door")
    def template_door():
        return {"on": False}

    @app.post("/api/client-errors")
    def client_errors():
        return {"ok": True}

    @app.get("/enrichment/api/status")
    def enrichment_status():
        return {"available": False, "ready": False, "reason": "AI research is not part of this local copy."}

    # --- the pages -------------------------------------------------------------------
    @app.get("/campaigns/")
    def campaigns_page(request: Request):
        return page(ROOT / "campaigns/frontend/index.html", request)

    @app.get("/campaigns/record/{campaign_id}")
    def record_page(campaign_id: str, request: Request):
        # The record page asks for its own files beside its address.
        if "." in campaign_id:
            path = ROOT / "campaigns/frontend" / Path(campaign_id).name
            return FileResponse(path) if path.is_file() else JSONResponse({"detail": "Not found"}, status_code=404)
        return page(ROOT / "campaigns/frontend/index.html", request)

    @app.get("/campaigns/lists/{list_id}/members")
    def members_page(list_id: str, request: Request):
        return page(ROOT / "campaigns/frontend/list-members.html", request)

    api = "/campaigns/api"

    @app.get(api + "/session")
    def session():
        return {"name": ME["name"], "userName": ME["userName"], "userId": ME["userId"], "isAdmin": True,
                "callerOnly": False, "available": True, "reason": "", "storeAvailable": True,
                "landingPublic": False, "postal": {"provider": "dryrun", "testMode": True, "unitCost": 0.6, "currency": "USD"},
                "sms": {"provider": "dryrun"}, "baseUrl": "", "kindsBuilt": KINDS, "emailOn": True, "mailingConnected": False,
                "emailStages": [], "callsOn": True, "smsOn": True, "listsOn": True, "listSyncOn": True,
                "listsOnlyOn": FLAGS["lo"], "listScreensOn": True, "importTemplatesOn": FLAGS["tool"], "ladderOn": True,
                "sendReportOn": True, "formDestinations": [{"slug": "client-intake", "title": "Request a Mentor"}]}

    @app.get(api + "/fields")
    def fields():
        return {"fields": [], "missingFields": [],
                "options": {"campaignStatus": STATUSES, "campaignKind": KINDS},
                "prospectOptions": {"leadStatus": ["Unqualified", "Qualified", "Converted", "Disqualified"],
                                    "sideExit": pilot.EXITS, "leadSource": pilot.LEAD_SOURCES},
                "kindsBuilt": KINDS, "partnerOptions": PARTNERS, "fundersAvailable": True,
                "funderOptions": FUNDERS, "eventOptions": EVENTS, "teamOptions": []}

    @app.get(api + "/owner-options")
    def owner_options():
        return {"options": [{"id": i, "name": n} for i, n in pilot.OWNERS]}

    @app.get(api + "/campaigns")
    def campaigns_list():
        return {"campaigns": CAMPAIGNS}

    # --- Leads and Review ----------------------------------------------------------
    @app.get(api + "/prospects/imports")
    def lead_imports():
        return {"batches": BATCHES}

    @app.get(api + "/prospects")
    def leads(request: Request):
        q = dict(request.query_params)
        if q.get("review") in ("1", "true"):
            if q.get("mode") == "contacts":
                q["status"], q["exit"], q["level"] = "Qualified", "none", "Identified"
            else:
                q["status"], q["exit"] = "Unqualified", "none"
        rows = [p for p in pilot.LEADS if pilot._lead_matches(p, q)]
        rows, sort = pilot._sorted_leads(rows, q.get("sort", ""), q.get("dir", ""))
        offset = max(0, int(q.get("offset") or 0))
        limit = min(200, max(1, int(q.get("limit") or 50)))
        return {"prospects": rows[offset:offset + limit], "total": len(rows), "offset": offset, "limit": limit,
                "fit": True, "ladder": True, "multiSort": True, "sort": sort}

    @app.post(api + "/prospects/bulk/resolve")
    async def leads_resolve(request: Request):
        body = await request.json()
        q = dict(body.get("query") or {})
        if body.get("review"):
            q["status"], q["exit"] = ("Qualified", "none") if q.get("mode") == "contacts" else ("Unqualified", "none")
            if q.get("mode") == "contacts":
                q["level"] = "Identified"
        rows = [p for p in pilot.LEADS if pilot._lead_matches(p, q)]
        return {"items": [{"id": p["id"], "leadStatus": p["leadStatus"], "sideExit": p["sideExit"],
                           "qualificationLevel": p["qualificationLevel"]} for p in rows[:2000]]}

    @app.post(api + "/prospects/{lead_id}/review")
    async def lead_review(lead_id: str, request: Request):
        body = await request.json()
        for p in pilot.LEADS:
            if p["id"] == lead_id:
                p["leadStatus"] = "Qualified" if body.get("action") == "qualify" else "Disqualified"
                p["qualificationLevel"] = "Identified" if body.get("action") == "qualify" else ""
        return {"ok": True}

    @app.post(api + "/prospects/{lead_id}/contacts")
    async def lead_contacts(lead_id: str, request: Request):
        body = await request.json()
        for p in pilot.LEADS:
            if p["id"] == lead_id:
                for k in ("firstName", "lastName", "phone", "email"):
                    if body.get(k):
                        p[k] = body[k]
                reached = bool(p["firstName"] and p["lastName"] and (p["phone"] or p["email"]))
                if reached:
                    p["qualificationLevel"] = "Contactable"
                return {"stays": not reached, "needs": "a phone or an email", "level": p["qualificationLevel"],
                        "prospect": p, "findings": {"closed": [], "skipped": []}}
        return JSONResponse({"detail": "This lead does not exist."}, status_code=404)

    @app.get(api + "/prospects/export")
    def leads_export(request: Request):
        rows = [p for p in pilot.LEADS if pilot._lead_matches(p, dict(request.query_params))]
        text = "Business,City,ZIP,Lead status\n" + "".join(
            f'"{p["name"]}",{p["mailingAddressCity"]},{p["mailingAddressPostalCode"]},{p["leadStatus"]}\n' for p in rows)
        return HTMLResponse(text, media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="leads.csv"'})

    # --- Calls -----------------------------------------------------------------------
    @app.get(api + "/calls")
    def calls():
        return CALLS | {"panel": FLAGS["panel"]}

    # --- Lists -----------------------------------------------------------------------
    @app.get(api + "/lists/catalogue")
    def catalogue():
        return {"types": {"lead": {"label": "Leads", "fields": []}, "contact": {"label": "Contacts", "fields": []}},
                "groupKinds": [{"kind": "match", "label": "Records matching conditions"}], "orgs": {}}

    @app.get(api + "/lists")
    def lists():
        return {"lists": LISTS}

    def _list(list_id: str):
        return next((x for x in LISTS if x["id"] == list_id), None)

    @app.get(api + "/lists/{list_id}/used-by")
    def used_by(list_id: str):
        return {"usedBy": [{"campaignId": c["id"], "name": c["name"], "status": c["campaignStatus"],
                            "date": c["startDate"], "reach": c["reached"]} for c in CAMPAIGNS[:2]]}

    @app.get(api + "/lists/{list_id}/members")
    def members(list_id: str, request: Request):
        q = request.query_params
        lst = _list(list_id)
        if lst is None:
            return JSONResponse({"detail": "This list does not exist."}, status_code=404)
        rnd = random.Random(list_id)
        whole = [m for m in MEMBERS if rnd.random() < (1.0 if lst["kind"] == "dynamic" else 0.4)]
        rows = whole
        channel = q.get("channel") or ""
        if channel:
            letter = {"email": "e", "text": "t", "postcard": "p", "none": ""}[channel]
            rows = [m for m in rows if m["reach"] is not None and ((letter and letter in m["reach"]) or (not letter and m["reach"] == ""))]
        if q.get("group") and q.get("group") != "0":
            rows = [m for m in rows if m["group"] == int(q["group"])]
        words = _fold(q.get("q") or "").split()
        if words:
            rows = [m for m in rows if all(w in _fold(m["name"]) for w in words)]

        def value(m, col):
            if col in ("reachEmail", "reachText", "reachPostcard"):
                letter = {"reachEmail": "e", "reachText": "t", "reachPostcard": "p"}[col]
                return None if m["reach"] is None else (0 if letter in m["reach"] else 1)
            return {"broughtInBy": m["group"]}.get(col, m.get(col))
        rows = _sorted(rows, q.get("sort") or "", value)
        offset, limit = max(0, int(q.get("offset") or 0)), min(200, max(1, int(q.get("limit") or 50)))
        page_rows = [m | {"broughtInBy": GROUPS[m["group"] - 1] if lst["kind"] == "dynamic" else None,
                          "broughtInByIndex": m["group"]} for m in rows[offset:offset + limit]]
        return {"members": page_rows, "total": len(rows), "all": len(whole), "offset": offset, "limit": limit,
                "neverRun": False, "changedSinceRun": False,
                "uncounted": sum(1 for m in whole if m["reach"] is None)}

    @app.get(api + "/lists/{list_id}")
    def list_detail(list_id: str):
        lst = _list(list_id)
        if lst is None:
            return JSONResponse({"detail": "This list does not exist."}, status_code=404)
        dynamic = lst["kind"] == "dynamic"
        return {"list": lst, "sentences": {"include": GROUPS if dynamic else [], "exclude": []}, "problems": []}

    # --- Imports ---------------------------------------------------------------------
    @app.get(api + "/import-templates")
    def import_templates():
        return {"templates": TEMPLATES, "fields": [{"name": "businessName", "label": "Business"}],
                "entersAt": ["Unqualified", "Qualified"], "sources": ["State filing", "List", "Partner file"]}

    # --- a campaign's record page ----------------------------------------------------
    def _campaign(campaign_id: str):
        return next((c for c in CAMPAIGNS if c["id"] == campaign_id), None)

    @app.get(api + "/campaigns/{campaign_id}/links")
    def links(campaign_id: str):
        rnd = random.Random(campaign_id)
        return {"links": [link | {"shortUrl": f"http://localhost:{PORT}/c/{link['token']}",
                                  "counts": {"visits": rnd.randint(0, 90), "late": rnd.randint(0, 3), "scans": rnd.randint(0, 20),
                                             "submissions": {"client-intake": rnd.randint(0, 5)}}} for link in LINKS]}

    @app.get(api + "/campaigns/{campaign_id}/links/{link_id}/qr.png")
    def qr(campaign_id: str, link_id: str):
        # A one-pixel picture stands in for the code.
        import base64
        from fastapi.responses import Response
        return Response(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="),
                        media_type="image/png")

    @app.get(api + "/campaigns/{campaign_id}/responses")
    def responses(campaign_id: str):
        rnd = random.Random(campaign_id + "r")
        rows = [{"id": f"s{n:07d}", "receivedAt": _stamp(-rnd.randint(1, 60), 10 + n % 7),
                 "form": rnd.choice(["client-intake", "info-request", "event-registration", "partner"]),
                 "status": rnd.choice(["delivered", "delivered", "held_duplicate"]), "linkToken": rnd.choice(LINKS)["token"],
                 "email": f"{rnd.choice(pilot.FIRST).lower()}.{rnd.choice(pilot.LAST).lower()}@example.com", "records": {}}
                for n in range(37)]
        return {"responses": rows, "totals": {"client-intake": 14, "info-request": 12}, "responded": 37, "converted": 9, "became": 4}

    @app.get(api + "/campaigns/{campaign_id}/recipients")
    def recipients(campaign_id: str, request: Request):
        q = request.query_params
        words, status = _fold(q.get("q") or "").split(), q.get("status") or ""
        found = [r for r in RECIPIENTS if (not status or r["status"] == status)
                 and all(w in _fold(r["who"] + " " + r["reachedAt"]) for w in words)]
        found = _sorted(found, q.get("sort") or "")
        counts: dict[str, int] = {}
        for r in RECIPIENTS:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        offset, limit = max(0, int(q.get("offset") or 0)), min(200, max(1, int(q.get("limit") or 50)))
        return {"recipients": found[offset:offset + limit], "total": len(found), "all": len(RECIPIENTS),
                "statusCounts": counts, "opensRecorded": True, "offset": offset, "limit": limit, "capped": False}

    @app.get(api + "/campaigns/{campaign_id}/audience")
    def audience(campaign_id: str):
        return {"audience": None}

    @app.get(api + "/campaigns/{campaign_id}")
    def campaign(campaign_id: str):
        c = _campaign(campaign_id)
        if c is None:
            return JSONResponse({"detail": "This campaign was not found."}, status_code=404)
        rnd = random.Random(campaign_id + "t")
        touches = [{"id": f"th{n:06d}", "prospectName": f"{rnd.choice(['Riverside', 'Lakeside', 'Erie'])} {rnd.choice(pilot.BUSINESS)}",
                    "touchStatus": rnd.choice(["Planned", "Sent", "Delivered", "Returned"]), "outcome": rnd.choice(["", "Scanned"]),
                    "sentAt": _stamp(-rnd.randint(1, 30), 9), "vendorPieceId": f"dryrun-{n}", "scanCount": rnd.randint(0, 2),
                    "mailedAddress": f"{rnd.randint(100, 999)} Detroit Ave\nLakewood, OH 44107", "channel": "Postcard"}
                   for n in range(42)]
        lists_only = FLAGS["lo"]
        return {"campaign": c | {"description": "<p>Canned for the local copy.</p>", "assignedUserId": ME["userId"]},
                "partners": c["partners"], "events": c["events"], "funders": c["funders"], "manualMoves": [],
                "touchSummary": {"planned": 10, "sent": 12, "delivered": 15, "returned": 5, "scanned": 6, "pieces": 42},
                "touches": touches, "rule": {}, "estimatedCost": 25.2, "currency": "USD", "callBreakdown": {},
                "listsOnly": lists_only,
                "strip": {"stages": STAGES, "current": c["stage"], "next": "Read the results.", "tab": "Results"} if lists_only else None}

    # --- the real files ------------------------------------------------------------
    @app.get("/campaigns/lists/{list_id}/{name}")
    def members_file(list_id: str, name: str):
        # The members page asks for its own files beside its address.
        path = ROOT / "campaigns/frontend" / Path(name).name
        return FileResponse(path) if path.is_file() else JSONResponse({"detail": "Not found"}, status_code=404)

    app.mount("/shared", StaticFiles(directory=str(ROOT / "frontend/shared")), name="shared")
    app.mount("/campaigns", StaticFiles(directory=str(ROOT / "campaigns/frontend")), name="campaigns")

    @app.middleware("http")
    async def fresh(request: Request, call_next):
        resp = await call_next(request)
        resp.headers["Cache-Control"] = "no-store"
        if resp.status_code == 404 and "/api/" in request.url.path:
            print(f"  (no canned answer for {request.method} {request.url.path})", flush=True)
        return resp

    return app


def _links(base: str) -> list[tuple[str, str]]:
    rec = CAMPAIGNS[0]["id"]
    return [
        (f"{base}/campaigns/#review", "Review, the lead research queue (seven filters; the server filters and counts; it scrolls)"),
        (f"{base}/campaigns/#review?mode=contacts", "Review in its other mode, Find contacts"),
        (f"{base}/campaigns/#review?source=Partner%20file&place=Lakewood", "Review, opened with filters in its address"),
        (f"{base}/campaigns/?lo=1#campaigns", "Campaigns, lists only on (Channel, Stage, Event, Partner, Funder)"),
        (f"{base}/campaigns/?lo=0#campaigns", "Campaigns, lists only off (Status, Kind)"),
        (f"{base}/campaigns/?panel=1#calls", "Calls, the side panel layout, with Done today"),
        (f"{base}/campaigns/?panel=0#calls", "Calls, the plain layout (a form row opens under its call)"),
        (f"{base}/campaigns/#lists", "The list of lists (opens on Active; the preview toggle is in the toolbar)"),
        (f"{base}/campaigns/#lists?list={LISTS[5]['id']}&edit=1", "Edit list: a static list's members (the server searches; it scrolls)"),
        (f"{base}/campaigns/lists/{LISTS[0]['id']}/members", "A list's members page (Reachable by, Brought in by; it scrolls)"),
        (f"{base}/campaigns/lists/{LISTS[0]['id']}/members?channel=email", "A list's members page, opened with a filter in its address"),
        (f"{base}/campaigns/?tool=1#imports", "Imports with the import tool on: Templates and History"),
        (f"{base}/campaigns/?tool=0#imports", "Imports with the import tool off: the plain grid"),
        (f"{base}/campaigns/record/{rec}?lo=1", "A campaign's page, lists only on: Links, Recipients, Responses"),
        (f"{base}/campaigns/record/{rec}?lo=0", "A campaign's page, lists only off: Links, Responses with Touches"),
        (f"{base}/campaigns/", "Leads (the pilot, unchanged)"),
        (f"{base}/campaigns/?ui=off#review", "Review with every UI switch off, as production has them"),
        (f"{base}/campaigns/?ui=on&fresh=1#review", "Switches on again, and everything remembered forgotten"),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    base = f"http://localhost:{args.port}"
    print("Marketing Management on the grid standard:")
    print(f"  {base}/preview")
    for url, text in _links(base):
        print(f"  {url}   {text}")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
