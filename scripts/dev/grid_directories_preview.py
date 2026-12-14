"""A local copy of the grids of the Workspace Directories, User Administration,
the email templates and My Email, on the grid standard, for reviewing.

Serves the real ``directory/frontend``, ``users/frontend``,
``myemail/frontend`` and ``frontend/shared`` files, rendered by
``core.branding.render_page``. The lists are answered by the real services
(``directory.service.list_records``, ``users.service.list_users`` through the
real ``users`` router, ``comms.template_editor.list_page``) over in-memory
CRMs, so the server-side filters, search, sort, count and batches behave as
they do against a CRM. No CRM, no database, no sign-in: nothing here touches
a live system.

- The four Directories: 340 companies, 520 contacts, 180 mentors, 45 partners.
  The mentors' CRM lists a staff-only field (Client preferences) in its list
  layout, to show that it never becomes a column.
- A company's record page and a contact's: Events, Contacts, Communications.
- User Administration: 266 accounts (the six of ``user_admin_preview.py`` and
  260 more), Account health, Logins and their Contacts.
- The email templates grid: 130 templates in five categories, twelve of them
  the event emails.
- My Email: 64 conversations.

A member's filters, sort and column widths are kept in memory until the
server stops, so they survive a reload, as the real preferences do.

Start it (from the repository root)::

    uv run python scripts/dev/grid_directories_preview.py

It prints its links; ``/preview`` lists them too. Choices on any page link:

- ``?ui=off``   every UI switch off, as Cleveland's production has them
- ``?ui=on``    every UI switch on again (the default)
- ``?fresh=1``  forget the remembered filters, sort and widths first

Only the grids are canned. Other parts of these pages (saving an edit, sending
an email, a mentor's profile page) answer with little or nothing.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

os.environ.update({"USER_ADMIN": "true", "ESPO_DRY_RUN": "true", "DATABASE_URL": "",
                   "ORGANIZATION_NAME": "Riverside Business Mentors", "ORGANIZATION_ABBREVIATION": "RBM"})

import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

import user_admin_preview  # noqa: E402
from comms import template_editor  # noqa: E402
from core.branding import MODE_JS, render, render_page  # noqa: E402
from core.config import Settings  # noqa: E402
from directory import service as dir_service  # noqa: E402
from directory.config import DIRECTORIES  # noqa: E402

PORT = 9031
ME = {"userName": "pat.admin@rbm.test", "name": "Pat Rivera", "userId": "u-admin"}
PREFS: dict[str, object] = {}
TEAMS = ["Mentor Team", "Marketing Admin Team", "System Management Team"]


def _settings(ui: bool) -> Settings:
    if not ui:
        return Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM")
    return Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM",
                    ui_look=True, ui_popups=True, ui_header=True, ui_grids=True)


def _stamp(days: float = 0.0, hour: int = 14) -> str:
    local = datetime.now().astimezone().replace(hour=hour, minute=0, second=0, microsecond=0)
    return (local + timedelta(days=days)).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


# --- the directories' CRM ------------------------------------------------------------

FIRST = user_admin_preview.FIRST
LAST = user_admin_preview.LAST
CITIES = ["Lakewood", "Parma", "Euclid", "Shaker Heights", "Mentor", "Strongsville", "Westlake", "Solon"]
TRADES = ["Bakery", "Cycles", "Hardware", "Consulting", "Florist", "Print Shop", "Cafe", "Landscaping", "Books",
          "Tailoring", "Auto Repair", "Daycare", "Brewing", "Catering", "Pet Supply", "Fitness", "Accounting"]
PLACES = ["Lakeside", "Riverside", "Hilltop", "Maple Street", "Old Brooklyn", "Harbor", "Cedar", "West Park",
          "Tremont", "North Coast", "Gordon Square", "Ohio City", "Detroit Avenue", "Clark", "Kamm's", "Midtown",
          "Uptown", "Brookside", "Larchmere", "Edgewater"]
INDUSTRIES = ["Accounting", "Advertising", "Agriculture", "Arts", "Automotive", "Banking", "Biotechnology",
              "Construction", "Consulting", "Education", "Energy", "Engineering", "Entertainment", "Fashion",
              "Food and beverage", "Government", "Health care", "Hospitality", "Insurance", "Legal",
              "Logistics", "Manufacturing", "Media", "Nonprofit", "Real estate", "Retail", "Software",
              "Telecommunications", "Transportation", "Wholesale"]
EXPERTISE = ["Business planning", "Cash flow", "Exporting", "Franchising", "Hiring", "Leases", "Marketing",
             "Online sales", "Operations", "Pricing", "Purchasing", "Sales", "Succession", "Taxes"]

FIELDS: dict[str, dict[str, Any]] = {
    "Account": {
        "name": {"type": "varchar"}, "cCompanyType": {"type": "multiEnum", "options": ["Client", "Sponsor", "Partner", "Other"]},
        "website": {"type": "url"}, "phoneNumber": {"type": "phone"}, "billingAddressCity": {"type": "varchar"},
        "industry": {"type": "enum", "options": INDUSTRIES[:8]},
    },
    "Contact": {
        "name": {"type": "personName", "notStorable": True}, "firstName": {"type": "varchar"}, "lastName": {"type": "varchar"},
        "cContactType": {"type": "multiEnum", "options": ["Client", "Mentor", "Partner", "Sponsor", "Prospect"]},
        "emailAddress": {"type": "email"}, "phoneNumber": {"type": "phone"},
        "accountName": {"type": "varchar", "notStorable": True}, "addressCity": {"type": "varchar"},
    },
    "CMentorProfile": {
        "name": {"type": "varchar"}, "mentorStatus": {"type": "enum", "options": ["Active", "Provisional", "On Leave", "Inactive"]},
        "mentorType": {"type": "enum", "options": ["Mentor", "Member", "Subject Matter Expert"]},
        "industryExperience": {"type": "multiEnum", "options": INDUSTRIES},
        "areaOfExpertise": {"type": "multiEnum", "options": EXPERTISE},
        "acceptingNewClients": {"type": "bool"}, "cbmEmail": {"type": "varchar"},
        "clientPreferences": {"type": "text"},
    },
    "CPartnerProfile": {
        "name": {"type": "varchar"}, "partnershipStatus": {"type": "enum", "options": ["Candidate", "Active", "Paused", "Ended"]},
        "partnershipType": {"type": "enum", "options": ["Referral", "Co-delivery", "Funding", "In kind"]},
        "liaisonName": {"type": "varchar", "notStorable": True},
    },
}
LABELS = {
    "name": "Name", "cCompanyType": "Company type", "website": "Website", "phoneNumber": "Phone",
    "billingAddressCity": "City", "industry": "Industry", "cContactType": "Contact type", "emailAddress": "Email",
    "accountName": "Company", "addressCity": "City", "mentorStatus": "Status", "mentorType": "Type",
    "industryExperience": "Industry experience", "areaOfExpertise": "Areas of expertise",
    "acceptingNewClients": "Accepting new clients", "cbmEmail": "Email", "clientPreferences": "Client preferences",
    "partnershipStatus": "Partnership status", "partnershipType": "Partnership type", "liaisonName": "Liaison",
}
LAYOUTS = {
    "Account": ["name", "cCompanyType", "industry", "billingAddressCity", "phoneNumber", "website"],
    "Contact": ["name", "cContactType", "accountName", "emailAddress", "phoneNumber", "addressCity"],
    # The CRM's layout lists a staff-only field: it must never become a column.
    "CMentorProfile": ["name", "mentorStatus", "mentorType", "industryExperience", "areaOfExpertise",
                       "acceptingNewClients", "cbmEmail", "clientPreferences"],
    "CPartnerProfile": ["name", "partnershipStatus", "partnershipType", "liaisonName"],
}


def _records() -> dict[str, list[dict[str, Any]]]:
    rnd = random.Random(11)
    companies = []
    for n in range(340):
        name = f"{PLACES[n % len(PLACES)]} {TRADES[(n * 3 + n // len(PLACES)) % len(TRADES)]}" + ("" if n < 200 else f" {n}")
        kinds = rnd.choices([["Client"], ["Partner"], ["Sponsor"], ["Client", "Partner"], ["Other"]], [0.6, 0.14, 0.1, 0.06, 0.1])[0]
        companies.append({"id": f"a{n:04d}", "name": name, "cCompanyType": kinds,
                          "industry": rnd.choice(INDUSTRIES[:8]), "billingAddressCity": rnd.choice(CITIES),
                          "phoneNumber": f"+1216555{1000 + n}", "website": f"www.{name.lower().replace(' ', '').replace(chr(39), '')}.example.com"})
    contacts = []
    for n in range(520):
        first, last = FIRST[n % len(FIRST)], LAST[(n * 5 + n // len(FIRST)) % len(LAST)]
        co = companies[(n * 7) % len(companies)]
        contacts.append({"id": f"c{n:04d}", "name": f"{first} {last}", "firstName": first, "lastName": last,
                         "cContactType": rnd.choices([["Client"], ["Mentor"], ["Partner"], ["Prospect"], ["Client", "Sponsor"]],
                                                     [0.5, 0.2, 0.1, 0.15, 0.05])[0],
                         "accountName": co["name"], "accountId": co["id"],
                         "emailAddress": f"{first.lower()}.{last.lower()}{n}@example.com",
                         "phoneNumber": f"+1440555{2000 + n}", "addressCity": rnd.choice(CITIES)})
    mentors = []
    for n in range(180):
        first, last = FIRST[(n * 3) % len(FIRST)], LAST[(n * 11 + n // 7) % len(LAST)]
        mentors.append({"id": f"m{n:04d}", "name": f"{first} {last}",
                        "mentorStatus": rnd.choices(["Active", "Provisional", "On Leave", "Inactive"], [0.62, 0.12, 0.08, 0.18])[0],
                        "mentorType": rnd.choices(["Mentor", "Member", "Subject Matter Expert"], [0.75, 0.15, 0.1])[0],
                        "industryExperience": sorted(rnd.sample(INDUSTRIES, rnd.randint(1, 3))),
                        "areaOfExpertise": sorted(rnd.sample(EXPERTISE, rnd.randint(1, 3))),
                        "acceptingNewClients": rnd.random() < 0.6,
                        "cbmEmail": f"{first.lower()}.{last.lower()}@rbm.test",
                        "clientPreferences": "STAFF ONLY: prefers established retailers",
                        "contactRecordId": contacts[n]["id"]})
    partners = []
    for n in range(45):
        partners.append({"id": f"p{n:04d}", "name": f"{PLACES[(n * 3) % len(PLACES)]} {rnd.choice(['Chamber', 'Library', 'Credit Union', 'Development Corp', 'College'])}",
                         "partnershipStatus": rnd.choices(["Candidate", "Active", "Paused", "Ended"], [0.2, 0.55, 0.1, 0.15])[0],
                         "partnershipType": rnd.choice(["Referral", "Co-delivery", "Funding", "In kind"]),
                         "liaisonName": f"{rnd.choice(FIRST)} {rnd.choice(LAST)}"})
    return {"Account": companies, "Contact": contacts, "CMentorProfile": mentors, "CPartnerProfile": partners}


def _matches(row: dict[str, Any], where: Any) -> bool:
    for w in where or []:
        kind, attr, value = w.get("type"), w.get("attribute"), w.get("value")
        have = row.get(attr)
        if kind == "or":
            if not any(_matches(row, [x]) for x in value):
                return False
        elif kind == "contains":
            text = " ".join(map(str, have)) if isinstance(have, list) else str(have or "")
            if str(value).lower() not in text.lower():
                return False
        elif kind == "in":
            if have not in value:
                return False
        elif kind == "arrayAnyOf":
            if not set(have or []) & set(value):
                return False
        elif kind == "equals":
            if have != value:
                return False
        elif kind == "isTrue":
            if not have:
                return False
        elif kind == "isFalse":
            if have:
                return False
    return True


class DirCrm:
    """The slice of EspoClient the directories' list reads, in memory."""

    def __init__(self) -> None:
        self.data = _records()

    async def metadata(self, key: str) -> Any:
        entity = key.split(".")[1]
        return FIELDS.get(entity, {})

    async def i18n(self, scope: str) -> dict[str, Any]:
        return {scope: {"fields": {k: LABELS.get(k, k) for k in FIELDS.get(scope, {})}}}

    async def layout(self, entity: str, name: str = "list") -> Any:
        return [{"name": n, "link": n == "name"} for n in LAYOUTS.get(entity, [])]

    async def list(self, entity: str, **kw: Any) -> dict[str, Any]:
        rows = [r for r in self.data.get(entity, []) if _matches(r, kw.get("where"))]
        key = kw.get("order_by") or "name"
        rows = sorted(rows, key=lambda r: str(r.get(key) if r.get(key) is not None else "").lower(),
                      reverse=kw.get("order") == "desc")
        offset, size = int(kw.get("offset") or 0), int(kw.get("max_size") or 200)
        assert size <= 200, "the CRM refuses a page over 200"
        return {"total": len(rows), "list": copy.deepcopy(rows[offset:offset + size])}

    async def sorted_list(self, entity: str, order: Any, *, where: Any = None, select: Any = None,
                          max_size: int = 50, offset: int = 0) -> dict[str, Any]:
        rows = [r for r in self.data.get(entity, []) if _matches(r, where)]
        for col, d in reversed(list(order)):
            rows.sort(key=lambda r: str(r.get(col) if r.get(col) is not None else "").lower(), reverse=d == "desc")
        return {"list": copy.deepcopy(rows[offset:offset + max_size])}

    def one(self, entity: str, rid: str) -> dict[str, Any]:
        return next((r for r in self.data.get(entity, []) if r["id"] == rid), {})


def _panels(entity: str, rec: dict[str, Any]) -> list[dict[str, Any]]:
    """A record's details as the preview pane and the View pop-up read them."""
    fields = []
    for name in LAYOUTS[entity][1:]:
        if name in dir_service.STAFF_ONLY_FIELDS.get(entity, ()):
            continue
        kind = FIELDS[entity][name]["type"]
        ctype = {"multiEnum": "array", "url": "url", "phone": "phone", "email": "email", "bool": "bool"}.get(kind, "text")
        if "email" in name.lower():
            ctype = "email"
        fields.append({"key": name, "label": LABELS.get(name, name), "type": ctype, "value": rec.get(name), "editable": False})
    return [{"title": "Overview", "fields": fields}]


# --- the email templates' CRM --------------------------------------------------------

CATEGORIES = [{"id": "cat-events", "name": "Events"}, {"id": "cat-mentors", "name": "Mentors"},
              {"id": "cat-clients", "name": "Clients"}, {"id": "cat-partners", "name": "Partners"},
              {"id": "cat-funders", "name": "Funders"}]
SUBJECTS = ["Welcome to the chapter", "Your next session", "A reminder about your intake", "Thank you for your support",
            "Workshop details", "We would like your feedback", "Your mentor match", "An update from the chapter"]


class TemplateCrm:
    def __init__(self) -> None:
        rnd = random.Random(5)
        events = list(template_editor.set_names(template_editor.SET_EVENTS) or ())
        self.rows = []
        for n, name in enumerate(events[:-1]):          # one event email is not in the CRM yet
            self.rows.append({"id": f"t-e{n:02d}", "name": name, "subject": "[[eventName]]: " + name.lower(),
                              "categoryId": "cat-events", "categoryName": "Events",
                              "modifiedAt": _stamp(-rnd.randint(1, 200)), "modifiedByName": "Pat Rivera"})
        for n in range(130 - len(self.rows)):
            cat = CATEGORIES[1 + n % 4] if n % 9 else None
            self.rows.append({"id": f"t{n:03d}", "name": f"{rnd.choice(['Client', 'Mentor', 'Partner', 'Funder'])} "
                              f"{rnd.choice(['welcome', 'follow-up', 'reminder', 'thank you', 'check-in', 'renewal'])} {n + 1}",
                              "subject": rnd.choice(SUBJECTS), "categoryId": cat["id"] if cat else "",
                              "categoryName": cat["name"] if cat else "",
                              "modifiedAt": _stamp(-rnd.randint(1, 400)), "modifiedByName": rnd.choice(["Pat Rivera", "Dana Whitfield", "Mark Bell"])})

    async def metadata(self, key: str) -> Any:
        return {"category": {}, "attachments": {}, "assignedUser": {}}

    async def list(self, entity: str, **kw: Any) -> dict[str, Any]:
        rows = [r for r in self.rows if _matches(r, kw.get("where"))]
        key = kw.get("order_by") or "name"
        rows = sorted(rows, key=lambda r: str(r.get(key) or "").lower(), reverse=kw.get("order") == "desc")
        offset, size = int(kw.get("offset") or 0), int(kw.get("max_size") or 200)
        assert size <= 200, "the CRM refuses a page over 200"
        return {"total": len(rows), "list": copy.deepcopy(rows[offset:offset + size])}


# --- My Email -------------------------------------------------------------------------

def _inbox() -> list[dict[str, Any]]:
    rnd = random.Random(3)
    out = []
    for n in range(64):
        who = f"{rnd.choice(FIRST)} {rnd.choice(LAST)}"
        out.append({
            "id": f"conv{n:03d}", "subject": rnd.choice(["Pricing for the spring menu", "Lease renewal questions",
                                                         "Our next session", "Loan paperwork", "Website launch",
                                                         "Hiring a second baker", "Thank you", "Quarterly numbers"]),
            "participants": who, "summary": rnd.choice(["Thanks, that helps. One more question about the numbers.",
                                                        "Can we move Thursday's meeting to Friday?",
                                                        "Attached is the draft plan for your comments.", ""]),
            "records": [{"id": f"e{n}", "name": f"{PLACES[n % len(PLACES)]} {TRADES[n % len(TRADES)]}"}],
            "lastMessageAt": _stamp(-n * 0.7 - rnd.random(), rnd.randint(8, 17)), "messageCount": rnd.randint(1, 9),
            "unread": n % 5 == 0, "awaitingReply": n % 7 == 2, "bounced": n == 9, "status": "Open",
        })
    return out


# --- User Administration: the two reports ------------------------------------------------

def _health(crm: user_admin_preview.Crm) -> dict[str, Any]:
    users = list(crm.users.values())

    def row(u: dict[str, Any], detail: str, kind: str = "Person") -> dict[str, Any]:
        return {"id": u["id"], "name": u["name"], "userName": u["userName"], "kind": kind, "isActive": u["isActive"],
                "lastSignIn": None, "detail": detail}
    return {
        "checked": len(users), "at": datetime.now(timezone.utc).isoformat(), "notes": [],
        "sections": [
            {"key": "never", "title": "Active accounts that have never signed in", "fix": "Deactivate the account, or send its owner the sign-in instructions.",
             "rows": [row(u, "Created more than 30 days ago") for u in users if u["isActive"] and u["type"] == "regular"][:14]},
            {"key": "noteam", "title": "Accounts in no team", "fix": "Add the account to its team on its own page.",
             "rows": [row(u, "No team") for u in users if not u["teamsIds"] and u["type"] == "regular"][:6]},
            {"key": "left", "title": "Members who have left with an active login", "fix": "Deactivate the login.", "rows": []},
            {"key": "admins", "title": "Administrators", "fix": "Check that each of these should be an administrator.",
             "rows": [row(u, "Administrator", "Person" if "@" in u["userName"] else "A program's sign-in") for u in users if u["type"] == "admin"]},
        ],
    }


def _contact_links(crm: user_admin_preview.Crm) -> dict[str, Any]:
    rows, counts = [], {"linked": 0, "to_link": 0, "differs": 0}
    for n, u in enumerate(crm.users.values()):
        if u["type"] not in ("regular", "admin"):
            continue
        state = "linked" if n % 4 else ("to_link" if n % 8 == 0 else "none")
        diffs = [{"label": "Phone", "login": "", "contact": "(216) 555-01%02d" % (n % 100)}] if state == "linked" and n % 6 == 1 else []
        counts["linked"] += state == "linked"
        counts["to_link"] += state == "to_link"
        counts["differs"] += bool(diffs)
        rows.append({"id": u["id"], "name": u["name"], "userName": u["userName"], "type": u["type"],
                     "contactId": f"c{n:04d}" if state == "linked" else None,
                     "contactName": u["name"] if state == "linked" else None, "state": state,
                     "reason": "" if state != "none" else "No mentor profile names this login", "differences": diffs})
    return {"field": True, "rows": rows, "counts": counts, "copying": False}


# --- the application -----------------------------------------------------------------------

def build() -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    dir_crm, tpl_crm, inbox = DirCrm(), TemplateCrm(), _inbox()
    user_crm = user_admin_preview.Crm(260)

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
        rows = "".join(f'<li><a href="{url}">{text}</a></li>' for url, text in _links(""))
        return HTMLResponse(
            "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><title>Grid standard: directories</title>"
            "<style>body{font:16px/1.5 system-ui,sans-serif;margin:2rem;color:#111827}"
            "li{margin:.3rem 0}code{background:#eef3f9;padding:1px 4px;border-radius:4px}</style></head><body>"
            "<h1>The grid standard: the Workspace Directories, User Administration, the email templates and My Email</h1>"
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

    # --- the Workspace Directories ---------------------------------------------------
    @app.get("/directory/{kind}/")
    def directory_page(kind: str, request: Request):
        return page(ROOT / "directory/frontend/index.html", request)

    dir_files = ROOT / "directory/frontend"

    def directory_file(name: str):
        # The directories' pages name their files relative to the page.
        path = dir_files / Path(name).name
        if not path.is_file():
            return Response(status_code=404)
        if path.suffix == ".js":
            return Response(render(path.read_text(encoding="utf-8"), _settings(True), MODE_JS), media_type="text/javascript")
        return FileResponse(path)

    @app.get("/directory/{kind}/record/{rid}")
    def directory_record(kind: str, rid: str, request: Request):
        if "." in rid:
            return directory_file(rid)
        return page(ROOT / "directory/frontend/record.html", request)

    @app.get("/directory/{kind}/api/session")
    async def directory_session(kind: str):
        cfg = DIRECTORIES[kind]
        return {"userName": ME["userName"], "name": ME["name"], "isAdmin": True, "kind": cfg.slug, "title": cfg.title,
                "entity": cfg.entity, "editable": cfg.editable, "editHandoff": cfg.edit_handoff,
                "filters": await dir_service.filters(dir_crm, cfg), "contactPage": cfg.contact_page,
                "companyPage": cfg.company_page, "viewScreen": False, "commsEnabled": True,
                "analyticsEnabled": False, "eventsEnabled": True, "leadCodeAdmin": False}

    @app.get("/directory/{kind}/api/records")
    async def directory_records(kind: str, q: str = "", page: int = 1, pageSize: int = 50, filters: str = "",
                                sort: str = "", words: int = 0):
        try:
            applied = json.loads(filters) if filters else {}
        except ValueError:
            applied = {}
        return await dir_service.list_records(dir_crm, DIRECTORIES[kind], q=q, applied_filters=applied, page=page,
                                              page_size=pageSize, sort=sort, words=bool(words))

    @app.get("/directory/{kind}/api/records/{rid}")
    def directory_detail(kind: str, rid: str):
        cfg = DIRECTORIES[kind]
        rec = dir_crm.one(cfg.entity, rid)
        out: dict[str, Any] = {"id": rid, "name": rec.get("name"), "panels": _panels(cfg.entity, rec) if rec else [],
                               "editable": False, "isOwn": False, "editHandoff": cfg.edit_handoff}
        if kind == "companies":
            n = int(rid[1:]) % 9
            out["contacts"] = [{"id": c["id"], "name": c["name"], "phone": c["phoneNumber"], "email": c["emailAddress"]}
                               for c in dir_crm.data["Contact"] if c.get("accountId") == rid][: n + 1] if n != 4 else []
        return out

    @app.get("/directory/{kind}/api/contactdetail/{rid}")
    def directory_contact_detail(kind: str, rid: str):
        rec = dir_crm.one("Contact", rid)
        return {"id": rid, "name": rec.get("name"), "panels": _panels("Contact", rec) if rec else []}

    @app.get("/directory/{kind}/api/records/{rid}/events")
    def directory_events(kind: str, rid: str):
        n = int(rid[1:]) % 5
        rows = [{"dateLabel": (datetime.now() - timedelta(days=30 * i + 3)).strftime("%b %-d, %Y"),
                 "startsAtUtc": _stamp(-30 * i - 3), "title": t, "person": "Ada Alvarez", "category": c,
                 "status": s, "minutesAttended": m}
                for i, (t, c, s, m) in enumerate([("Reading a balance sheet", "Workshop", "Attended", 58),
                                                  ("Pricing for profit", "Webinar", "Registered", None),
                                                  ("Hiring your first employee", "Workshop", "Attended", 44),
                                                  ("Selling online", "Webinar", "Cancelled", None)])]
        return {"events": rows[:n], "byPerson": kind == "companies"}

    @app.get("/directory/{kind}/api/records/{rid}/conversations")
    def directory_conversations(kind: str, rid: str):
        n = int(rid[1:]) % 4
        return {"conversations": [dict(c, participants=c["participants"]) for c in inbox[: n * 5]]}

    @app.get("/directory/{kind}/api/mailbox")
    def directory_mailbox(kind: str):
        return {"mailbox": "pat.rivera@rbm.test", "signature": ""}

    # --- User Administration -------------------------------------------------------------
    import users.router as users_router
    from core.config import get_settings

    get_settings.cache_clear()
    users_router.current_user = lambda request, key=None: dict(user_admin_preview.ADMIN)
    users_router.client_for = lambda settings, user: user_crm

    @app.get("/users/")
    def users_page(request: Request):
        return page(ROOT / "users/frontend/index.html", request)

    @app.get("/users/health.html")
    def users_health_page(request: Request):
        return page(ROOT / "users/frontend/health.html", request)

    @app.get("/users/contact-links.html")
    def users_links_page(request: Request):
        return page(ROOT / "users/frontend/contact-links.html", request)

    @app.get("/users/api/health")
    def users_health():
        return _health(user_crm)

    @app.get("/users/api/contact-links")
    def users_links():
        return _contact_links(user_crm)

    app.include_router(users_router.router)

    # --- the email templates ---------------------------------------------------------------
    @app.get("/shared/template-editor.html")
    def templates_page(request: Request):
        return page(ROOT / "frontend/shared/template-editor.html", request)

    @app.get("/email-templates/api/session")
    def templates_session():
        return {"userName": ME["userName"], "name": ME["name"], "isAdmin": True,
                "eventNames": list(template_editor.set_names(template_editor.SET_EVENTS) or ())}

    @app.get("/email-templates/api/categories")
    def templates_categories():
        return {"categories": CATEGORIES, "available": True}

    @app.get("/email-templates/api/templates")
    async def templates_list(q: str = "", category: str = "", set: str = "", offset: int = 0,  # noqa: A002
                             limit: int = template_editor.PAGE_SIZE, orderBy: str = "name", order: str = "asc"):
        return await template_editor.list_page(tpl_crm, q=q, category_id=category, which=set, offset=offset,
                                               limit=min(limit, template_editor.MAX_PAGE), order_by=orderBy, order=order,
                                               settings=_settings(True))

    # --- My Email --------------------------------------------------------------------------
    @app.get("/myemail/")
    def myemail_page(request: Request):
        return page(ROOT / "myemail/frontend/index.html", request)

    @app.get("/myemail/api/session")
    def myemail_session():
        return {"userName": ME["userName"], "name": ME["name"], "isAdmin": True, "commsEnabled": True}

    @app.get("/myemail/api/inbox")
    def myemail_inbox():
        return {"conversations": inbox, "profileFound": True}

    @app.post("/myemail/api/markallread")
    def myemail_markall():
        return {"ok": True}      # nothing is kept: a reload shows the unread ones again

    # --- the real files ------------------------------------------------------------
    app.mount("/shared", StaticFiles(directory=str(ROOT / "frontend/shared")), name="shared")
    app.mount("/users", StaticFiles(directory=str(ROOT / "users/frontend")), name="users")
    app.mount("/myemail", StaticFiles(directory=str(ROOT / "myemail/frontend")), name="myemail")

    @app.get("/directory/{kind}/{name:path}")
    def directory_static(kind: str, name: str):
        return directory_file(name)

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
        (f"{base}/directory/companies/", "Companies (340; Company type is tick boxes)"),
        (f"{base}/directory/contacts/", "Contacts (520; scroll to load further batches)"),
        (f"{base}/directory/mentors/", "Mentors (180; five filters of three kinds; a staff-only field stays out)"),
        (f"{base}/directory/partners/", "Partners (45; two single-choice filters)"),
        (f"{base}/directory/mentors/?mentorStatus=Active&industryExperience=Retail,Software", "Mentors, opened with filters in the address"),
        (f"{base}/directory/companies/record/a0003", "A company's record page: Events, Contacts"),
        (f"{base}/directory/contacts/record/c0003", "A contact's record page: Events, Communications"),
        (f"{base}/users/", "User Administration: the accounts (opens on the active ones; Status and Type)"),
        (f"{base}/users/?user=u-joe", "An account's page: the Permissions tab's table"),
        (f"{base}/users/health.html", "Account health"),
        (f"{base}/users/contact-links.html", "Logins and their Contacts (opens on those that differ)"),
        (f"{base}/shared/template-editor.html", "Email templates (130)"),
        (f"{base}/shared/template-editor.html?set=events", "Email templates, opened from Event Administration (starts on the event emails)"),
        (f"{base}/myemail/", "My Email: the inbox (one Show filter)"),
        (f"{base}/myemail/?ui=off", "My Email with every UI switch off, as production has them"),
        (f"{base}/directory/mentors/?ui=off", "Mentors with every UI switch off"),
        (f"{base}/users/?ui=off", "The accounts with every UI switch off"),
        (f"{base}/shared/template-editor.html?ui=off", "Email templates with every UI switch off"),
        (f"{base}/directory/companies/?ui=on&fresh=1", "Switches on again, and everything remembered forgotten"),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    base = f"http://localhost:{args.port}"
    print("The grid standard: the Workspace Directories, User Administration, the email templates and My Email:")
    print(f"  {base}/preview")
    for url, text in _links(base):
        print(f"  {url}   {text}")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
