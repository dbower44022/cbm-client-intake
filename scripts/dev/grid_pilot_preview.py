"""A local copy of the three grids of the grid standard's pilot, for reviewing.

Serves the real ``news/frontend``, ``campaigns/frontend``,
``assignments/frontend`` and ``frontend/shared`` files, rendered by
``core.branding.render_page``, and answers the pages' API calls with canned
data. No CRM, no database, no sign-in: nothing here touches a live system.

The three grids (``prds/grid-standard-plan.md``, rulings GS1 to GS9):

- Chapter News, the publishers' list: about 60 items, filtered in the browser.
- Leads, in Marketing Management: about 400 leads, filtered, sorted and
  counted by this server from the page's own query parameters, a batch at a
  time, as the CRM does.
- Client Administration's engagements: about 180 engagements across all
  twelve statuses, filtered by this server from the ``status=`` parameters;
  the list opens on three statuses.

A member's filters, sort and column widths are kept in memory until the
server stops, so they survive a reload, as the real preferences do.

Start it (from the repository root)::

    uv run python scripts/dev/grid_pilot_preview.py

It prints its links; ``/preview`` lists them too. Choices on any page link:

- ``?ui=off``   every UI switch off, as Cleveland's production has them
- ``?ui=on``    every UI switch on again (the default)
- ``?fresh=1``  forget the remembered filters, sort and widths first

Only the three grids are canned. Other parts of these pages (a lead's page,
the mentor list, the other Marketing Management tabs) answer with little or
nothing.
"""
from __future__ import annotations

import argparse
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from assignments import service as assign_service  # noqa: E402
from core.branding import render_page  # noqa: E402
from core.config import Settings  # noqa: E402

PORT = 8981
ME = {"userName": "pat.admin", "name": "Pat Rivera", "userId": "u0000000000000001"}
PREFS: dict[str, object] = {}
TEAMS = ["Mentor Team", "Client Administration Team", "Marketing Admin Team", "Partner Management Team",
         "Sponsor Management Team"]


def _settings(ui: bool) -> Settings:
    if not ui:
        return Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM")
    return Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM",
                    ui_look=True, ui_popups=True, ui_header=True, ui_grids=True)


def _stamp(days: float = 0.0, hour: int = 14) -> str:
    """A CRM stamp (UTC), ``days`` from today, at ``hour`` local time."""
    local = datetime.now().astimezone().replace(hour=hour, minute=0, second=0, microsecond=0)
    return (local + timedelta(days=days)).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _day(days: float = 0.0) -> str:
    return (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")


# --- Chapter News: about 60 items ---------------------------------------------------

NEWS_TITLES = [
    "Spring mentor meeting moved to the library", "New intake form for returning clients",
    "Welcome to our six new mentors", "Office closed for the holiday", "Quarterly results are in",
    "Workshop series: reading a balance sheet", "Parking changes at the downtown office",
    "Reminder: record your sessions within a week", "A client's bakery opens its second shop",
    "Volunteer hours due by the end of the month", "Changes to the mentor code of conduct",
    "Chapter picnic: bring a dish to share", "Funding news from the regional office",
    "How to request a co-mentor", "The training center has two new courses",
    "Board meeting notes", "Call for workshop presenters", "Client success: Lakeside Cycles",
    "Email signature update", "Survey: how are we doing?",
]


def _news_items() -> list[dict]:
    rnd = random.Random(7)
    out = []
    for n in range(62):
        title = NEWS_TITLES[n % len(NEWS_TITLES)] + ("" if n < len(NEWS_TITLES) else f" ({n // len(NEWS_TITLES) + 1})")
        kind = rnd.random()
        status, pub, exp = "Published", -rnd.randint(1, 150), None
        if kind < 0.16:
            status, pub = "Draft", rnd.randint(-5, 20)
        elif kind < 0.26:
            pub = rnd.randint(2, 30)                    # Published, in the future: Scheduled
        elif kind < 0.44:
            pub = -rnd.randint(40, 420); exp = pub + rnd.randint(10, 30)   # Expired
        elif kind < 0.56:
            status = "Withdrawn"; pub = -rnd.randint(10, 300)
        teams = [] if rnd.random() < 0.55 else rnd.sample(TEAMS, rnd.randint(1, 2))
        item = {
            "id": f"n{n:03d}", "status": status,
            "importance": rnd.choices(["Normal", "Pinned", "Must acknowledge"], [0.7, 0.15, 0.15])[0],
            "publishAt": _stamp(pub, 9), "expiresAt": _stamp(exp, 17) if exp is not None else None,
            "audienceTeams": teams, "createdAt": _stamp(pub - 3, 10), "modifiedAt": _stamp(min(pub, 0) - rnd.random() * 2, 11),
            "title": title, "summary": rnd.choice([
                "What changes, when, and what you need to do.", "A short note for every mentor.",
                "Details inside, with the dates.", "Please read before your next session.", ""]),
        }
        if status != "Draft":
            of = rnd.choice([24, 38, 61, 120])
            item["readCount"] = {"read": rnd.randint(0, of), "of": of}
        out.append(item)
    return out


NEWS = _news_items()


# --- Leads: about 400, filtered, sorted and counted here as the CRM does ------------

LEAD_SOURCES = ["State business filings", "Chamber member list", "Partner file", "Request Information form",
                "Event registration", "Info mailbox", "Postcard landing page"]
LEAD_BATCHES = [f"{name} {year}-{month:02d}" for name, year, month in [
    ("State filings", 2026, 3), ("State filings", 2026, 6), ("State filings", 2026, 9), ("State filings", 2026, 11),
    ("Lakewood chamber", 2026, 4), ("Lakewood chamber", 2026, 10), ("Parma chamber", 2026, 5),
    ("Heights library partners", 2026, 7), ("Credit union referrals", 2026, 8), ("Credit union referrals", 2026, 12),
    ("County new businesses", 2026, 2), ("County new businesses", 2026, 5), ("County new businesses", 2026, 8),
    ("County new businesses", 2026, 11), ("Workshop sign-in sheets", 2026, 9), ("Workshop sign-in sheets", 2026, 12),
    ("Neighbourhood association", 2026, 6), ("Trade school graduates", 2026, 7), ("Trade school graduates", 2026, 12),
    ("Makers market vendors", 2026, 10), ("Food truck permits", 2026, 4), ("Food truck permits", 2026, 9),
    ("Home daycare licences", 2026, 3), ("Home daycare licences", 2026, 11)]]
PLACES = [("Lakewood", "44107"), ("Cleveland", "44102"), ("Cleveland", "44113"), ("Parma", "44129"),
          ("Euclid", "44123"), ("Cleveland Heights", "44118"), ("Shaker Heights", "44120"), ("Rocky River", "44116"),
          ("Berea", "44017"), ("Akron", "44303"), ("Mentor", "44060"), ("Elyria", "44035")]
BUSINESS = ["Bakery", "Cycles", "Landscaping", "Print Shop", "Daycare", "Auto Repair", "Bookkeeping", "Catering",
            "Hair Studio", "Coffee Roasters", "Home Care", "Carpentry", "Florist", "Pet Grooming", "Tutoring",
            "Web Design", "Cleaning Co.", "Food Truck", "Yoga Studio", "Tailoring"]
FIRST = ["Ana", "Ben", "Carla", "Dev", "Elena", "Frank", "Grace", "Hugo", "Iris", "José", "Kim", "Leo", "Maya",
         "Noor", "Omar", "Priya", "Quinn", "Rosa", "Sam", "Tara"]
LAST = ["Alvarez", "Brooks", "Chen", "Diaz", "Evans", "Foster", "García", "Hughes", "Ito", "Jones", "Khan",
        "López", "Miller", "Nguyen", "Ortiz", "Patel", "Reed", "Smith", "Turner", "Wu"]
EXITS = ["Stale", "Do Not Contact", "Bad address"]
CAMPAIGNS = [{"id": f"c{n:015d}", "name": name, "campaignKind": kind, "campaignStatus": "Active",
              "assignedUserName": ME["name"], "partners": [], "events": [], "funders": [], "stage": "Sent"}
             for n, (name, kind) in enumerate([
                 ("Spring postcard: new filings", "Postcard"), ("Lakewood chamber calls", "Calls"),
                 ("Summer workshop invitation", "Email"), ("Autumn postcard: food businesses", "Postcard"),
                 ("Credit union referral follow-up", "Calls"), ("Winter newsletter", "Email")], start=1)]
OWNERS = [(ME["userId"], ME["name"]), ("u0000000000000002", "Dana Whitfield"), ("u0000000000000003", "Marcus Bell")]


def _leads() -> list[dict]:
    rnd = random.Random(11)
    out = []
    for n in range(412):
        city, zip_code = rnd.choice(PLACES)
        first, last = rnd.choice(FIRST), rnd.choice(LAST)
        name = f"{rnd.choice(['Riverside', 'Lakeside', 'North Coast', 'Erie', 'Gordon Square', 'West Park', 'Old Brooklyn', last + chr(39) + 's'])} {rnd.choice(BUSINESS)}"
        roll = rnd.random()
        status, level, exit_ = "Unqualified", "", ""
        if roll > 0.45:
            status, level = "Qualified", rnd.choices(["Identified", "Contactable", "Referred"], [0.5, 0.35, 0.15])[0]
        if roll > 0.9:
            status, level = "Disqualified", ""
        if roll > 0.97:
            status, level = "Converted", ""
        if status in ("Unqualified", "Qualified") and rnd.random() < 0.08:
            exit_ = rnd.choice(EXITS)
        has_person = level in ("Contactable", "Referred") or rnd.random() < 0.3
        arrived = -rnd.choice([1, 2, 3, 5, 6, 9, 14, 20, 27, 35, 50, 70, 85, 120, 200, 300, 400])
        owner = rnd.choice(OWNERS) if status == "Qualified" and rnd.random() < 0.5 else None
        scored = rnd.random() < 0.85
        gate = rnd.choices(["Passed", "Location unknown", "Out of area"], [0.8, 0.12, 0.08])[0] if scored else None
        out.append({
            "id": f"p{n:015d}", "name": name, "businessName": name,
            "firstName": first if has_person else "", "lastName": last if has_person else "",
            "mailingAddressStreet": f"{rnd.randint(100, 9999)} {rnd.choice(['Detroit', 'Lorain', 'Madison', 'Clifton', 'Pearl', 'Broadview'])} Ave" if rnd.random() < 0.9 else "",
            "mailingAddressCity": city, "mailingAddressState": "OH", "mailingAddressPostalCode": zip_code,
            "addressStatus": rnd.choices(["Unverified", "Verified", "Dead"], [0.5, 0.42, 0.08])[0],
            "website": f"https://{name.lower().replace(' ', '').replace(chr(39), '').replace('.', '')}.example.com" if rnd.random() < 0.5 else "",
            "email": f"{first.lower()}@example.com" if has_person and rnd.random() < 0.8 else "",
            "phone": f"(216) 555-{rnd.randint(100, 199):04d}" if rnd.random() < 0.6 else "",
            "leadStatus": status, "qualificationLevel": level, "sideExit": exit_,
            "leadSource": rnd.choice(LEAD_SOURCES), "importBatch": rnd.choice(LEAD_BATCHES) if rnd.random() < 0.8 else "",
            "createdAt": _stamp(arrived, rnd.randint(8, 17)), "modifiedAt": _stamp(min(0, arrived + rnd.randint(0, 10)), 12),
            "fitScore": rnd.randint(20, 98) if scored else None, "fitGate": gate,
            "fitCounty": "Cuyahoga" if scored else "", "fitReasons": "Retail trade: +20\nOpened this year: +15" if scored else "",
            "assignedUserId": owner[0] if owner else None, "assignedUserName": owner[1] if owner else "",
            "replied": status == "Qualified" and rnd.random() < 0.12,
            "campaignIds": rnd.sample([c["id"] for c in CAMPAIGNS], rnd.choice([0, 0, 0, 1, 1, 2])),
        })
    return out


LEADS = _leads()


def _fold(text: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(text or "")) if not unicodedata.combining(c)).lower()


def _lead_matches(p: dict, q: dict) -> bool:
    """The Leads list's filters, as ``campaigns/leads.build_where`` reads them."""
    words = _fold(q.get("q", "")).split()
    if words:
        hay = _fold(" ".join(str(p.get(k) or "") for k in (
            "name", "firstName", "lastName", "email", "phone", "website", "mailingAddressStreet",
            "mailingAddressCity", "mailingAddressPostalCode")))
        if not all(w in hay for w in words):
            return False
    if q.get("status") and p["leadStatus"] != q["status"]:
        return False
    if q.get("exit"):
        if q["exit"] == "none" and p["sideExit"]:
            return False
        if q["exit"] != "none" and p["sideExit"] != q["exit"]:
            return False
    if q.get("source") and p["leadSource"] != q["source"]:
        return False
    if q.get("batch") and p["importBatch"] != q["batch"]:
        return False
    place = (q.get("place") or "").strip()
    if place:
        if place.isdigit():
            if not p["mailingAddressPostalCode"].startswith(place):
                return False
        elif _fold(place) not in _fold(p["mailingAddressCity"]):
            return False
    day = datetime.strptime(p["createdAt"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).astimezone().strftime("%Y-%m-%d")
    if q.get("arrivedFrom") and day < q["arrivedFrom"]:
        return False
    if q.get("arrivedTo") and day > q["arrivedTo"]:
        return False
    camp = q.get("inCampaign")
    if camp == "yes" and not p["campaignIds"]:
        return False
    if camp == "no" and p["campaignIds"]:
        return False
    if camp and camp not in ("yes", "no") and camp not in p["campaignIds"]:
        return False
    if q.get("gate") and p["fitGate"] != q["gate"]:
        return False
    if q.get("minFit"):
        try:
            if p["fitScore"] is None or p["fitScore"] < int(q["minFit"]):
                return False
        except ValueError:
            pass
    if q.get("level") and p["qualificationLevel"] != q["level"]:
        return False
    who = q.get("assigned")
    if who == "me" and p["assignedUserId"] != ME["userId"]:
        return False
    if who == "none" and p["assignedUserId"]:
        return False
    if who and who not in ("me", "none") and p["assignedUserId"] != who:
        return False
    if (q.get("replied") or "").lower() in ("1", "true", "yes") and not (p["replied"] and p["leadStatus"] != "Converted"):
        return False
    return True


def _sorted_leads(rows: list[dict], sort: str, direction: str) -> tuple[list[dict], str]:
    keys = []
    for part in (sort or "createdAt:desc").split(","):
        col, _, way = part.partition(":")
        if col:
            keys.append((col, (way or direction or "desc").lower()))
    for col, way in reversed(keys):
        blank = [r for r in rows if r.get(col) in (None, "")]
        have = [r for r in rows if r.get(col) not in (None, "")]
        have.sort(key=lambda r: (str(r[col]).lower() if isinstance(r[col], str) else r[col]), reverse=way == "desc")
        rows = have + blank
    return rows, ",".join(f"{c}:{w}" for c, w in keys)


# --- Client Administration: about 180 engagements across the twelve statuses -------

def _engagements() -> list[dict]:
    rnd = random.Random(23)
    weights = {"Submitted": 9, "Declined": 5, "Pending Acceptance": 8, "Assigned": 14, "Assignment Declined": 4,
               "Assignment Dormant": 5, "Active": 60, "On-Hold": 9, "Dormant": 12, "Inactive": 10, "Abandoned": 8,
               "Completed": 40}
    statuses = [s for s in assign_service.ENGAGEMENT_STATUSES for _ in range(weights.get(s, 5))]
    mentors = [("m01", "Alice Moreno"), ("m02", "Bob Castellano"), ("m03", "Chandra Iyer"), ("m04", "Dwight Okafor"),
               ("m05", "Evelyn Park")]
    out = []
    for n, status in enumerate(statuses):
        first, last = rnd.choice(FIRST), rnd.choice(LAST)
        company = f"{rnd.choice(['Riverside', 'Lakeside', 'North Coast', 'Erie', 'West Park'])} {rnd.choice(BUSINESS)}"
        created = -rnd.randint(1, 500)
        unassigned = status in ("Submitted", "Declined", "Assignment Declined", "Assignment Dormant")
        mentor = None if unassigned else rnd.choice(mentors)
        out.append({
            "id": f"e{n:04d}", "name": f"{company} — {first} {last}", "createdAt": _stamp(created, 10),
            "status": status, "contactName": f"{first} {last}", "clientName": f"{first} {last}",
            "companyName": company, "mentorId": mentor[0] if mentor else None,
            "mentorName": mentor[1] if mentor else None,
            "assignedDate": _stamp(created + rnd.randint(1, 6), 15) if mentor else None,
            "lastContactDate": _day(created + rnd.randint(7, 60)) if status in ("Active", "On-Hold", "Completed", "Dormant") else None,
            "notes": rnd.choice(["", "", "Asked for an evening mentor.", "Prefers email.", "Second request; first mentor moved away."]),
        })
    # A declined assignment (rulings D5 to D7): who declined, and when.
    for e in out:
        if e["status"] == "Assignment Declined":
            e["declinedBy"] = [{"mentorId": "m02", "mentorName": "Bob Castellano", "declinedAt": _stamp(-3, 11)}]
    out.sort(key=lambda e: e["createdAt"], reverse=True)
    return out


ENGAGEMENTS = _engagements()
MENTORS = [{"id": f"m{n:02d}", "name": name, "status": "Active", "mentorType": "Mentor", "acceptingNewClients": True,
            "activeClients": 3 + n, "coMentorClients": 0, "maxCapacity": 8, "availableCapacity": 5 - n,
            "assignedLast30": 1, "lastClientAssigned": _day(-12 * n), "lifetimeClients": 20 + n,
            "industryExperience": ["Retail"], "expertise": ["Marketing"]}
           for n, name in enumerate(["Alice Moreno", "Bob Castellano", "Chandra Iyer", "Dwight Okafor", "Evelyn Park"], start=1)]


def build() -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def page(path: Path, request: Request) -> HTMLResponse:
        q = request.query_params
        ui = (q.get("ui") or request.cookies.get("gridpilot_ui") or "on") != "off"
        if q.get("fresh"):
            PREFS.clear()
        html = render_page(path.read_text(encoding="utf-8"), _settings(ui))
        resp = HTMLResponse(html, headers={"Cache-Control": "no-store"})
        resp.set_cookie("gridpilot_ui", "on" if ui else "off", path="/")
        return resp

    @app.get("/")
    def root():
        return RedirectResponse("/preview")

    @app.get("/preview")
    def preview(request: Request):
        base = str(request.base_url).rstrip("/")
        rows = "".join(
            f'<li><a href="{url}">{text}</a></li>' for url, text in _links(""))
        return HTMLResponse(
            "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><title>Grid standard pilot</title>"
            "<style>body{font:16px/1.5 system-ui,sans-serif;margin:2rem;color:#111827}"
            "li{margin:.3rem 0}code{background:#eef3f9;padding:1px 4px;border-radius:4px}</style></head><body>"
            "<h1>The grid standard's pilot: three grids</h1>"
            f"<ul>{rows}</ul>"
            "<p>Add <code>?ui=off</code> to a link to see the page with every UI switch off, as production has "
            "them; <code>?ui=on</code> turns them on again. Add <code>?fresh=1</code> to forget the remembered "
            "filters, sort and column widths.</p>"
            f"<p>This copy is served from <code>{base}</code> with canned data. Nothing here reaches a live system.</p>"
            "</body></html>")

    @app.get("/healthz")
    def healthz():
        return {"version": "preview", "environment": "dev", "releaseTag": None}

    # --- what every page asks ----------------------------------------------------
    @app.get("/api/portal/me")
    def me():
        return {"name": ME["name"], "userName": ME["userName"], "email": "pat.rivera@example.com",
                "isAdmin": True, "teams": TEAMS, "training": False, "chapter": "Riverside Business Mentors",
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

    # --- Chapter News ---------------------------------------------------------------
    @app.get("/news/")
    def news_page(request: Request):
        return page(ROOT / "news/frontend/index.html", request)

    @app.get("/news/api/session")
    def news_session():
        return {"name": ME["name"], "isAdmin": True, "built": True, "teams": TEAMS,
                "importances": ["Normal", "Pinned", "Must acknowledge"]}

    @app.get("/news/api/items")
    def news_items():
        return {"items": NEWS, "readUnavailable": False}

    @app.get("/news/api/items/{news_id}/report")
    def news_report(news_id: str):
        return {"available": False}

    @app.get("/news/api/items/{news_id}")
    def news_item(news_id: str):
        it = next((i for i in NEWS if i["id"] == news_id), None)
        if it is None:
            return JSONResponse({"detail": "This item does not exist."}, status_code=404)
        return {"item": it | {"body": "<p>The item's text, as members read it.</p>", "ctaLabel": "", "ctaUrl": "",
                              "createdByName": ME["name"], "modifiedByName": ME["name"]}}

    # --- Leads (Marketing Management) ----------------------------------------------
    @app.get("/campaigns/")
    def campaigns_page(request: Request):
        return page(ROOT / "campaigns/frontend/index.html", request)

    @app.get("/campaigns/api/session")
    def campaigns_session():
        return {"name": ME["name"], "userName": ME["userName"], "userId": ME["userId"], "isAdmin": True,
                "callerOnly": False, "available": True, "reason": "", "storeAvailable": True,
                "landingPublic": False, "postal": {"provider": "none", "testMode": True, "unitCost": 0.6, "currency": "USD"},
                "baseUrl": "", "kindsBuilt": ["Postcard", "Calls", "Email"], "emailOn": False, "mailingConnected": False,
                "emailStages": [], "callsOn": False, "smsOn": False, "listsOn": False, "listSyncOn": False,
                "listsOnlyOn": False, "listScreensOn": False, "importTemplatesOn": False, "ladderOn": True}

    @app.get("/campaigns/api/fields")
    def campaigns_fields():
        return {"fields": [], "missingFields": [],
                "options": {"campaignStatus": ["Draft", "Active", "Complete"], "campaignKind": ["Postcard", "Calls", "Email"]},
                "prospectOptions": {"leadStatus": ["Unqualified", "Qualified", "Converted", "Disqualified"],
                                    "sideExit": EXITS, "leadSource": LEAD_SOURCES},
                "kindsBuilt": ["Postcard", "Calls", "Email"], "partnerOptions": [], "fundersAvailable": False,
                "funderOptions": None, "eventOptions": [], "teamOptions": []}

    @app.get("/campaigns/api/campaigns")
    def campaigns_list():
        return {"campaigns": CAMPAIGNS}

    @app.get("/campaigns/api/prospects/imports")
    def lead_imports():
        return {"batches": [{"name": b, "source": "File", "rowCount": sum(1 for p in LEADS if p["importBatch"] == b),
                             "status": "Applied", "createdAt": _stamp(-30, 9), "appliedAt": _stamp(-30, 10),
                             "result": {"created": sum(1 for p in LEADS if p["importBatch"] == b)}}
                            for b in LEAD_BATCHES]}

    @app.get("/campaigns/api/prospects")
    def leads(request: Request):
        q = dict(request.query_params)
        if q.get("review") in ("1", "true"):
            q["status"], q["exit"] = "Unqualified", "none"
        rows = [p for p in LEADS if _lead_matches(p, q)]
        rows, sort = _sorted_leads(rows, q.get("sort", ""), q.get("dir", ""))
        offset = max(0, int(q.get("offset") or 0))
        limit = min(200, max(1, int(q.get("limit") or 50)))
        return {"prospects": rows[offset:offset + limit], "total": len(rows), "offset": offset, "limit": limit,
                "fit": True, "ladder": True, "multiSort": True, "sort": sort}

    @app.post("/campaigns/api/prospects/bulk/resolve")
    async def leads_resolve(request: Request):
        body = await request.json()
        rows = [p for p in LEADS if _lead_matches(p, body.get("query") or {})]
        return {"items": [{"id": p["id"], "leadStatus": p["leadStatus"], "sideExit": p["sideExit"],
                           "qualificationLevel": p["qualificationLevel"]} for p in rows[:2000]]}

    @app.get("/campaigns/api/prospects/export")
    def leads_export(request: Request):
        rows = [p for p in LEADS if _lead_matches(p, dict(request.query_params))]
        text = "Business,City,ZIP,Lead status\n" + "".join(
            f'"{p["name"]}",{p["mailingAddressCity"]},{p["mailingAddressPostalCode"]},{p["leadStatus"]}\n' for p in rows)
        return HTMLResponse(text, media_type="text/csv",
                            headers={"Content-Disposition": 'attachment; filename="leads.csv"'})

    @app.get("/enrichment/api/status")
    def enrichment_status():
        return {"available": False, "ready": False}

    # --- Client Administration --------------------------------------------------------
    @app.get("/assignments/")
    def assignments_page(request: Request):
        return page(ROOT / "assignments/frontend/index.html", request)

    @app.get("/assignments/api/session")
    def assignments_session():
        return {"userName": ME["userName"], "name": ME["name"], "isAdmin": True, "historyEnabled": False,
                "businessProfileEnabled": False, "mentorMatchEnabled": False,
                "engagementStatuses": list(assign_service.ENGAGEMENT_STATUSES),
                "defaultStatuses": list(assign_service.DEFAULT_FILTER_STATUSES)}

    @app.get("/assignments/api/mentors")
    def assignments_mentors():
        return {"mentors": MENTORS}

    @app.get("/assignments/api/engagements")
    def assignments_engagements(request: Request):
        # As assignments/router.engagements: known statuses only, else the default three.
        asked = [x for x in request.query_params.getlist("status") if x in assign_service.ENGAGEMENT_STATUSES]
        statuses = asked or list(assign_service.DEFAULT_FILTER_STATUSES)
        return {"allTotal": len(ENGAGEMENTS), "engagements": [e for e in ENGAGEMENTS if e["status"] in statuses],
                "allStatuses": assign_service.ENGAGEMENT_STATUSES, "selectedStatuses": statuses, "notesRich": False,
                "declinesAvailable": True}

    @app.get("/assignments/api/engagements/{engagement_id}")
    def assignments_engagement(engagement_id: str):
        e = next((x for x in ENGAGEMENTS if x["id"] == engagement_id), None)
        if e is None:
            return JSONResponse({"detail": "This record does not exist or you do not have access to it."}, status_code=404)
        declines = [d | {"reason": "My schedule is full until spring.", "declinedByName": d["mentorName"]}
                    for d in e.get("declinedBy", [])]
        return e | {"contact": {"name": e["contactName"], "company": e["companyName"]}, "contacts": [],
                    "declines": {"available": True, "list": declines}}

    # --- the real files ------------------------------------------------------------
    app.mount("/shared", StaticFiles(directory=str(ROOT / "frontend/shared")), name="shared")
    app.mount("/news", StaticFiles(directory=str(ROOT / "news/frontend")), name="news")
    app.mount("/campaigns", StaticFiles(directory=str(ROOT / "campaigns/frontend")), name="campaigns")
    app.mount("/assignments", StaticFiles(directory=str(ROOT / "assignments/frontend")), name="assignments")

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
        (f"{base}/news/", "Chapter News: the publishers' list (opens on four of its five statuses)"),
        (f"{base}/campaigns/", "Leads, in Marketing Management (twelve filters; the server filters and counts)"),
        (f"{base}/assignments/", "Client Administration: the engagements (opens on three of twelve statuses)"),
        (f"{base}/news/?status=Draft&importance=Pinned", "Chapter News, opened with filters in its address"),
        (f"{base}/campaigns/#prospects?status=Qualified&place=Lakewood", "Leads, opened with filters in its address"),
        (f"{base}/assignments/?status=Active,On-Hold", "Engagements, opened with a filter in its address"),
        (f"{base}/news/?ui=off", "Chapter News with every UI switch off, as production has them"),
        (f"{base}/campaigns/?ui=off", "Leads with every UI switch off"),
        (f"{base}/assignments/?ui=off", "Engagements with every UI switch off"),
        (f"{base}/news/?ui=on&fresh=1", "Switches on again, and everything remembered forgotten"),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    base = f"http://localhost:{args.port}"
    print("The grid standard's pilot:")
    print(f"  {base}/preview")
    for url, text in _links(base):
        print(f"  {url}   {text}")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
