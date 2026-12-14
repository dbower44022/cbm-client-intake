"""A local copy of the History panel, the activity page, Mentor
Administration's grids and Client Administration's Available Mentors, for
checking them on screen after their move to the grid standard.

Serves the real ``activity/frontend``, ``mentoradmin/frontend``,
``assignments/frontend`` and ``frontend/shared`` files, rendered by
``core.branding.render_page``, and answers the pages' API calls with canned
data. No CRM, no database, no sign-in: nothing here touches a live system.

The grids (``prds/grid-standard-plan.md`` § 6):

- The activity page: about 2,600 changes over two years by eleven people and
  the application's own jobs. This server filters by ``person``, ``since``
  and ``until`` as the real one does, refuses a request with neither a person
  nor both dates, and stops at 1,000 lines with the "most recent" notice.
- Mentor Administration: a roster of about 90 mentors and members (Status,
  Record and Type filters), Update Mentor Status results, Login faults (an
  Acknowledged filter), and on a mentor's record the Documents tab (Include
  archived asks this server again), the Ambassador tab and the History tab.
- Client Administration: Available Mentors, opened from an engagement (members
  left out; a "Declined" mark on the first mentor for a declined engagement)
  and from Review Mentors (members listed); and an engagement's History tab.

A member's filters, sort and column widths are kept in memory until the
server stops, so they survive a reload, as the real preferences do.

Start it (from the repository root)::

    uv run python scripts/dev/grid_history_preview.py

It prints its links; ``/preview`` lists them too. Choices on any page link:

- ``?ui=off``   every UI switch off, as Cleveland's production has them
- ``?ui=on``    every UI switch on again (the default)
- ``?fresh=1``  forget the remembered filters, sort and widths first

``--files <folder>`` reads the page files from another checkout of the
repository, to put two versions of a page side by side on two ports.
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

PORT = 9041
FILES = ROOT              # where the page files are read from (--files)
ME = {"userName": "pat.admin", "name": "Pat Rivera"}
PREFS: dict[str, object] = {}
MAX_LINES = 1000          # as core/history.MAX_ROWS

FIRST = ["Alice", "Bob", "Chandra", "Dwight", "Evelyn", "Farid", "Grace", "Hector", "Imani", "Jonas", "Keiko",
         "Luis", "Maya", "Noel", "Odessa", "Priya", "Quentin", "Rosa", "Stefan", "Tamara", "Uma", "Victor"]
LAST = ["Moreno", "Castellano", "Iyer", "Okafor", "Park", "Haddad", "Novak", "Reyes", "Baptiste", "Lindqvist",
        "Tanaka", "Ortega", "Feldman", "Abara", "Whitlock", "Desai"]
STATUSES = ["Active", "Active", "Active", "Active", "Provisional", "Accepted-Provisional", "Approved", "Paused",
            "Inactive", "Departed", "Submitted"]
INDUSTRIES = ["Retail", "Food service", "Manufacturing", "Construction", "Health care", "Professional services",
              "Technology", "Hospitality", "Transportation", "Real estate", "Agriculture", "Arts and media",
              "Education", "Finance", "Nonprofit", "Wholesale", "Personal services", "Energy"]
EXPERTISE = ["Marketing", "Finance", "Operations", "Human resources", "Sales", "Legal", "Technology",
             "Business planning", "Accounting", "Exporting", "Franchising", "Government contracting",
             "E-commerce", "Succession planning", "Pricing", "Customer service"]
STAFF = ["Pat Rivera", "Jane Staff", "Marcus Bell", "Ines Duarte", "Theo Lang", "Wanda Cho", "Rahul Mehta",
         "Sofia Marin", "Ed Nowak", "Lena Fischer", "Omar Said"]
PEOPLE = [{"id": "__system__", "name": "System (the application's own jobs)", "active": True}] + [
    {"id": f"6a2b8368418e4{n:04x}", "name": name, "active": n not in (8, 10)} for n, name in enumerate(STAFF)]
APPS = ["Mentor Administration", "Client Administration", "Partner Management", "Funder Management",
        "Event Administration", "In the CRM directly", "In the CRM directly"]
KINDS = ["Record Edit", "Assignment", "Provisioning", "Document", "Email", "Created", "Status"]


def _settings(ui: bool) -> Settings:
    if not ui:
        return Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM")
    return Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM",
                    ui_look=True, ui_popups=True, ui_header=True, ui_grids=True)


def _stamp(days: float = 0.0, hour: int = 14) -> str:
    """A CRM stamp (UTC), ``days`` from today, at ``hour`` local time."""
    local = datetime.now().astimezone().replace(hour=hour, minute=0, second=0, microsecond=0)
    return (local + timedelta(days=days)).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _iso(days: float, minute: int = 0) -> str:
    when = datetime.now(timezone.utc) + timedelta(days=days, minutes=minute)
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def _day(days: float = 0.0) -> str:
    return (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")


# --- the roster: about 90 mentors and members ---------------------------------------

def _mentors() -> list[dict]:
    rnd = random.Random(11)
    out, seen = [], set()
    while len(out) < 92:
        first, last = rnd.choice(FIRST), rnd.choice(LAST)
        if (first, last) in seen:
            continue
        seen.add((first, last))
        n = len(out)
        member = n % 9 == 4
        status = rnd.choice(STATUSES)
        cap = rnd.choice([2, 3, 4, 5, 6, None]) if not member else None
        active = rnd.randint(0, cap) if cap else (0 if member else rnd.randint(0, 3))
        out.append({
            "id": f"m{n:03d}", "name": f"{first} {last}", "status": status,
            "recordStatus": rnd.choices(["Complete", "Incomplete", "Duplicate"], [0.7, 0.27, 0.03])[0],
            "mentorType": "Member" if member else rnd.choices(["Mentor", "Co-Mentor", "Subject Matter Expert"], [0.8, 0.1, 0.1])[0],
            "cbmEmail": f"{first}.{last}@example.org".lower() if status in ("Active", "Provisional", "Paused") else "",
            "createdAt": _stamp(-rnd.randint(5, 900), 10),
            "acceptingNewClients": status == "Active" and rnd.random() < 0.8,
            "activeClients": active, "coMentorClients": rnd.randint(0, 2), "maxCapacity": cap,
            "availableCapacity": (cap - active) if cap else None,
            "assignedLast30": rnd.randint(0, 2), "lastClientAssigned": _day(-rnd.randint(3, 300)) if active else None,
            "lifetimeClients": active + rnd.randint(0, 30),
            "industryExperience": rnd.sample(INDUSTRIES, rnd.randint(1, 3)),
            "expertise": rnd.sample(EXPERTISE, rnd.randint(1, 4)), "focusAreas": [],
        })
    out[0]["availableCapacity"] = -1          # one mentor with no limit
    out.sort(key=lambda m: m["name"])
    return out


MENTORS = _mentors()
ACTIVE_FOR_ASSIGN = [m for m in MENTORS if m["status"] == "Active" and m["mentorType"] != "Member"]


# --- changes: the activity page and every History tab --------------------------------

def _changes(n: int, span_days: int, seed: int, record: bool) -> list[dict]:
    rnd = random.Random(seed)
    out = []
    for i in range(n):
        days = -(rnd.random() ** 1.7) * span_days
        system = rnd.random() < 0.12
        who = "System" if system else rnd.choice(STAFF)
        kind = rnd.choice(KINDS)
        where = "The application" if system else rnd.choice(APPS)
        fields = rnd.sample(["Mentor Status", "Maximum clients", "Accepting new clients", "Chapter email",
                             "Assigned user", "Engagement status", "Notes", "Dues status"], rnd.randint(0, 3))
        line = {
            "at": _iso(days, i % 50), "who": who, "job": "nightly clean-up" if system else None, "where": where,
            "what": {"Record Edit": "Saved the record", "Assignment": "Assigned a mentor", "Provisioning": "Set up the sign-in",
                     "Document": "Uploaded a document", "Email": "Sent an email", "Created": "Created the record",
                     "Status": "Changed the status"}[kind] + (": " + ", ".join(fields) if fields else "."),
            "kind": kind, "outcome": "Failed" if rnd.random() < 0.03 else "Success",
            "valuesRecorded": rnd.random() < 0.8, "source": "crm" if where == "In the CRM directly" else "app",
            "changes": [{"field": f, "from": rnd.choice(["", "Active", "3", "Yes"]), "hasFrom": True,
                         "to": rnd.choice(["Paused", "5", "No", "Provisional"])} for f in fields],
        }
        if record:
            rtype = rnd.choice(["Mentor Profile", "Engagement", "Contact", "Company", "Event", "Partner Profile"])
            line["record"] = f"{rtype}: {rnd.choice(FIRST)} {rnd.choice(LAST)}"
        out.append(line)
    out.sort(key=lambda ln: ln["at"], reverse=True)
    return out


ACTIVITY = _changes(2600, 730, 5, True)
RECORD_HISTORY = _changes(64, 500, 9, False)


def _activity(person: str, since: str, until: str) -> dict | JSONResponse:
    if not person and not (since and until):
        return JSONResponse({"detail": "Choose a person, or both a From and a To date."}, status_code=400)
    name = next((p["name"] for p in PEOPLE if p["id"] == person), None)
    if person and name is None:
        return JSONResponse({"detail": "That person was not found."}, status_code=400)
    rows = ACTIVITY
    if person == "__system__":
        rows = [ln for ln in rows if ln["who"] == "System"]
    elif person:
        rows = [ln for ln in rows if ln["who"] == name]
    as_iso = lambda stamp: stamp.replace(" ", "T") + "Z"  # noqa: E731
    if since:
        rows = [ln for ln in rows if ln["at"] > as_iso(since)]
    if until:
        rows = [ln for ln in rows if ln["at"] < as_iso(until)]
    return {"lines": rows[:MAX_LINES], "actionHistory": True, "crmNotes": True,
            "truncated": len(rows) > MAX_LINES, "notice": None}


# --- Mentor Administration's other grids ----------------------------------------------

def _verify() -> dict:
    rnd = random.Random(3)
    rows = []
    for m in MENTORS:
        has = bool(m["cbmEmail"])
        rows.append({
            "id": m["id"], "name": m["name"], "mentorStatus": m["status"], "recordStatus": m["recordStatus"],
            "needsEmailAccount": m["status"] == "Accepted-Provisional",
            "user": {"exists": has, "userName": m["cbmEmail"], "active": True} if has or rnd.random() < 0.8
            else {"exists": None, "detail": "could not verify"},
            "mailbox": {"status": "exists" if has else "no-email", "email": m["cbmEmail"]},
            "group": {"status": ("member" if rnd.random() < 0.9 else "missing") if has else "no-email",
                      "group": "allmembers@example.org"},
        })
    return {"mentors": rows, "mailboxCheckEnabled": True, "groupCheckEnabled": True}


def _faults() -> list[dict]:
    rnd = random.Random(4)
    labels = ["Login on the profile, not on the Contact", "Two profiles share one login", "Chapter email differs from the login",
              "Login is deactivated", "Contact has a different login"]
    out = []
    for n in range(23):
        m = rnd.choice(MENTORS)
        ack = n % 3 == 0
        out.append({
            "id": f"f{n:02d}", "condition": n % 5 + 1, "conditionLabel": labels[n % 5], "isNew": n in (1, 2),
            "summary": f"{m['name']}'s profile and its Contact do not agree about the login.",
            "mentors": [{"id": m["id"], "name": m["name"]}], "login": m["cbmEmail"], "firstSeen": _iso(-rnd.randint(1, 60)),
            "acknowledged": {"by": rnd.choice(STAFF), "at": _iso(-rnd.randint(0, 20)), "note": "Being fixed in the CRM this week."} if ack else None,
        })
    return out


FAULTS = _faults()
DOCS = [
    {"id": "d1", "filename": "Signed code of conduct.pdf", "docType": "Agreement", "uploadedBy": "Jane Staff",
     "uploadedAt": _iso(-40), "status": "active", "webViewLink": "https://drive.example.com/d1"},
    {"id": "d2", "filename": "Resume.docx", "docType": "Resume", "uploadedBy": "Pat Rivera", "uploadedAt": _iso(-200),
     "status": "active", "webViewLink": "", "changedInDrive": True},
    {"id": "d3", "filename": "Background check 2026.pdf", "docType": "Compliance", "uploadedBy": "Jane Staff",
     "uploadedAt": _iso(-12), "status": "active", "webViewLink": "https://drive.example.com/d3"},
    {"id": "d4", "filename": "Old resume.doc", "docType": "Resume", "uploadedBy": "Marcus Bell", "uploadedAt": _iso(-700),
     "status": "archived", "webViewLink": "https://drive.example.com/d4"},
    {"id": "d5", "filename": "Background check 2024.pdf", "docType": "Compliance", "uploadedBy": "Marcus Bell",
     "uploadedAt": _iso(-650), "status": "archived", "webViewLink": "https://drive.example.com/d5"},
]


def _ambassador() -> list[dict]:
    rnd = random.Random(6)
    kinds = ["Spoke at an event", "Referred someone", "Met a partner", "Handed out materials"]
    out = []
    for n in range(34):
        kind = rnd.choice(kinds)
        out.append({"activityDate": _day(-rnd.randint(1, 400)), "activityType": kind,
                    "contactName": f"{rnd.choice(FIRST)} {rnd.choice(LAST)}",
                    "organization": rnd.choice(["Lakewood Chamber", "Rotary Club", "Parma Library", "Credit union", ""]),
                    "followUpRequested": rnd.random() < 0.4, "followUpDone": rnd.random() < 0.5,
                    "referralOutcome": rnd.choice(["", "Became a client", "Became a partner"]),
                    "note": rnd.choice(["", "Wants a workshop in spring.", "Asked for brochures.", "Introduced by a client."])})
    return out


AMBASSADOR = _ambassador()


# --- Client Administration: engagements, a few of them declined -----------------------

def _engagements() -> list[dict]:
    rnd = random.Random(23)
    out = []
    for n in range(60):
        status = rnd.choice(["Submitted", "Submitted", "Assignment Declined", "Assignment Dormant", "Active", "Completed"])
        first, last = rnd.choice(FIRST), rnd.choice(LAST)
        company = f"{rnd.choice(['Riverside', 'Lakeside', 'North Coast', 'Erie'])} {rnd.choice(['Bakery', 'Cycles', 'Landscaping', 'Print Shop'])}"
        unassigned = status in ("Submitted", "Assignment Dormant")
        mentor = None if unassigned else rnd.choice(ACTIVE_FOR_ASSIGN)
        e = {"id": f"e{n:04d}", "name": f"{company} — {first} {last}", "createdAt": _stamp(-rnd.randint(1, 300), 10),
             "status": status, "contactName": f"{first} {last}", "clientName": f"{first} {last}", "companyName": company,
             "mentorId": mentor["id"] if mentor else None, "mentorName": mentor["name"] if mentor else None,
             "assignedDate": _stamp(-rnd.randint(1, 30), 15) if mentor else None, "lastContactDate": None, "notes": ""}
        if status == "Assignment Declined":
            who = ACTIVE_FOR_ASSIGN[0]
            e["declinedBy"] = [{"mentorId": who["id"], "mentorName": who["name"], "declinedAt": _stamp(-3, 11)}]
        out.append(e)
    out.sort(key=lambda e: e["createdAt"], reverse=True)
    return out


ENGAGEMENTS = _engagements()


def build() -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def page(path: Path, request: Request) -> HTMLResponse:
        q = request.query_params
        ui = (q.get("ui") or request.cookies.get("gridhistory_ui") or "on") != "off"
        if q.get("fresh"):
            PREFS.clear()
        html = render_page(path.read_text(encoding="utf-8"), _settings(ui))
        resp = HTMLResponse(html, headers={"Cache-Control": "no-store"})
        resp.set_cookie("gridhistory_ui", "on" if ui else "off", path="/")
        return resp

    @app.get("/")
    def root():
        return RedirectResponse("/preview")

    @app.get("/preview")
    def preview(request: Request):
        base = str(request.base_url).rstrip("/")
        rows = "".join(f'<li><a href="{url}">{text}</a></li>' for url, text in _links(""))
        return HTMLResponse(
            "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><title>Grid standard: History and mentors</title>"
            "<style>body{font:16px/1.5 system-ui,sans-serif;margin:2rem;color:#111827}"
            "li{margin:.3rem 0}code{background:#eef3f9;padding:1px 4px;border-radius:4px}</style></head><body>"
            "<h1>The grid standard: the History panel, the activity page, Mentor Administration, Available Mentors</h1>"
            f"<ul>{rows}</ul>"
            "<p>In Mentor Administration, click a mentor's name for the Documents, Ambassador and History tabs; "
            "<strong>Update Mentor Status</strong> opens the results pop-up; <strong>Login faults</strong> opens the fault list. "
            "In Client Administration, <strong>Review Mentors</strong> opens Available Mentors with members listed; "
            "an engagement row's mentor list, <em>Browse the full mentor list…</em>, opens it for that engagement, "
            "with members left out. A double-click on an engagement opens its pop-up, with the History tab.</p>"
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
                "isAdmin": True, "teams": ["Mentor Administration Team", "Client Administration Team"], "training": False,
                "chapter": "Riverside Business Mentors",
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

    # --- the activity page ----------------------------------------------------------
    @app.get("/activity/")
    def activity_page(request: Request):
        return page(FILES / "activity/frontend/index.html", request)

    @app.get("/activity/api/session")
    def activity_session():
        return {"userName": ME["userName"], "name": ME["name"], "isAdmin": True}

    @app.get("/activity/api/people")
    def activity_people():
        return {"people": PEOPLE}

    @app.get("/activity/api/changes")
    def activity_changes(person: str = "", since: str = "", until: str = ""):
        return _activity(person, since, until)

    # --- Mentor Administration -------------------------------------------------------
    @app.get("/mentoradmin/")
    def mentoradmin_page(request: Request):
        return page(FILES / "mentoradmin/frontend/index.html", request)

    @app.get("/mentoradmin/api/session")
    def mentoradmin_session():
        return {"userName": ME["userName"], "name": ME["name"], "isAdmin": True, "docsEnabled": True,
                "analyticsEnabled": False, "historyEnabled": True, "feedbackEnabled": False,
                "ambassadorEnabled": True, "integrityFaults": True}

    @app.get("/mentoradmin/api/fields")
    def mentoradmin_fields():
        return {"fields": [{"name": "mentorStatus", "label": "Mentor status", "type": "enum", "group": "Status"},
                           {"name": "cbmEmail", "label": "Chapter email", "type": "varchar", "group": "Contact"}],
                "options": {"mentorStatus": sorted(set(STATUSES))}}

    @app.get("/mentoradmin/api/mentors")
    def mentoradmin_mentors():
        return {"mentors": MENTORS, "metricsAvailable": True,
                "mentorTypeOptions": ["Mentor", "Co-Mentor", "Subject Matter Expert", "Member"]}

    @app.post("/mentoradmin/api/mentors/status-check")
    def mentoradmin_verify():
        return _verify()

    @app.get("/mentoradmin/api/integrity/faults")
    def mentoradmin_faults():
        return {"faults": FAULTS}

    @app.post("/mentoradmin/api/integrity/faults/{fault_id}/acknowledge")
    async def mentoradmin_ack(fault_id: str, request: Request):
        body = await request.json()
        f = next(x for x in FAULTS if x["id"] == fault_id)
        f["acknowledged"] = {"by": ME["name"], "at": _iso(0), "note": body.get("note") or ""}
        return {"fault": f}

    @app.get("/mentoradmin/api/mentors/{mentor_id}/history")
    def mentoradmin_history(mentor_id: str):
        return {"lines": RECORD_HISTORY, "actionHistory": True, "crmNotes": True, "tracked": True, "truncated": False}

    @app.get("/mentoradmin/api/mentors/{mentor_id}/documents")
    def mentoradmin_docs(mentor_id: str, includeArchived: bool = False):
        return {"documents": [d for d in DOCS if includeArchived or d["status"] != "archived"],
                "docTypes": ["Agreement", "Resume", "Compliance", "Other"], "maxFileMb": 25}

    @app.post("/mentoradmin/api/mentors/{mentor_id}/documents/refresh")
    def mentoradmin_docs_refresh(mentor_id: str, includeArchived: bool = False):
        return mentoradmin_docs(mentor_id, includeArchived)

    @app.get("/mentoradmin/api/mentors/{mentor_id}/teams")
    def mentoradmin_teams(mentor_id: str):
        return {"teams": [], "assignedTeamIds": [], "provisioned": False, "available": True}

    @app.get("/mentoradmin/api/mentors/{mentor_id}")
    def mentoradmin_mentor(mentor_id: str):
        m = next((x for x in MENTORS if x["id"] == mentor_id), None)
        if m is None:
            return JSONResponse({"detail": "This record does not exist or you do not have access to it."}, status_code=404)
        return {"id": m["id"], "name": m["name"], "mentorStatus": m["status"], "recordStatus": m["recordStatus"],
                "cbmEmail": m["cbmEmail"], "acceptingNewClients": m["acceptingNewClients"], "assignedUserName": m["name"],
                "clientCounts": {k: m[k] for k in ("activeClients", "maxCapacity", "availableCapacity", "assignedLast30", "lifetimeClients")}}

    @app.get("/ambassador/api/mentor/{mentor_id}")
    def ambassador_mentor(mentor_id: str):
        return {"available": True, "rows": AMBASSADOR}

    # --- Client Administration --------------------------------------------------------
    @app.get("/assignments/")
    def assignments_page(request: Request):
        return page(FILES / "assignments/frontend/index.html", request)

    @app.get("/assignments/api/session")
    def assignments_session():
        return {"userName": ME["userName"], "name": ME["name"], "isAdmin": True, "historyEnabled": True,
                "businessProfileEnabled": False, "mentorMatchEnabled": False,
                "engagementStatuses": list(assign_service.ENGAGEMENT_STATUSES),
                "defaultStatuses": list(assign_service.DEFAULT_FILTER_STATUSES)}

    @app.get("/assignments/api/mentors")
    def assignments_mentors(all: bool = False):  # noqa: A002 — the page's own parameter name
        if all:
            return {"mentors": MENTORS, "metricsAvailable": True,
                    "mentorTypeOptions": ["Mentor", "Co-Mentor", "Subject Matter Expert", "Member"]}
        return {"mentors": [m for m in ACTIVE_FOR_ASSIGN if m["acceptingNewClients"]]}

    @app.get("/assignments/api/engagements")
    def assignments_engagements(request: Request):
        asked = [x for x in request.query_params.getlist("status") if x in assign_service.ENGAGEMENT_STATUSES]
        statuses = asked or list(assign_service.DEFAULT_FILTER_STATUSES)
        return {"allTotal": len(ENGAGEMENTS), "engagements": [e for e in ENGAGEMENTS if e["status"] in statuses],
                "allStatuses": assign_service.ENGAGEMENT_STATUSES, "selectedStatuses": statuses, "notesRich": False,
                "declinesAvailable": True}

    @app.get("/assignments/api/engagements/{engagement_id}/history")
    def assignments_history(engagement_id: str):
        return {"lines": RECORD_HISTORY[:40], "actionHistory": True, "crmNotes": True, "tracked": True, "truncated": False}

    @app.get("/assignments/api/engagements/{engagement_id}")
    def assignments_engagement(engagement_id: str):
        e = next((x for x in ENGAGEMENTS if x["id"] == engagement_id), None)
        if e is None:
            return JSONResponse({"detail": "This record does not exist or you do not have access to it."}, status_code=404)
        declines = [d | {"reason": "My schedule is full until spring.", "declinedByName": d["mentorName"]}
                    for d in e.get("declinedBy", [])]
        return e | {"contact": {"name": e["contactName"], "company": e["companyName"]}, "contacts": [],
                    "declines": {"available": True, "list": declines}}

    # --- the History panel inside the two applications this copy does not serve ----
    # Partner and Funder Management and Event Administration mount the same
    # shared panel. Their pages need far more canned data than a History tab
    # shows, so this serves the panel alone inside each page's own stylesheets
    # and container, which is what could make it look different there.
    HOSTS = {
        "sessions": ("sessions/frontend/index.html", '<main class="cbm-container sx"><section id="detailView">'
                     '<div class="sx__dpanel" data-dpanel="history" id="h"></div></section></main>', "partner.history"),
        "events": ("events/frontend/index.html", '<main class="ev"><div class="ev__tabpanel" data-panel="history" id="h"></div></main>',
                   "events.history"),
    }

    @app.get("/preview/history/{host}")
    def history_in(host: str, request: Request):
        import re as _re
        rel, body, key = HOSTS[host]
        src = (FILES / rel).read_text(encoding="utf-8")
        links = "\n".join(_re.findall(r'<link rel="stylesheet"[^>]*>', src)).replace('href="styles.css"', f'href="/{host}-files/styles.css"')
        scripts = "".join(f'<script src="/shared/{n}"></script>' for n in ("busy.js", "textsize.js", "dropmenu.js", "gridbar.js", "grid.js", "history.js"))
        html = (f'<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><meta name="cbm-org" content="{{{{org}}}}" />'
                f'<meta name="viewport" content="width=device-width, initial-scale=1.0" /><title>History in {host}</title>{links}</head>'
                f'<body>{body}{scripts}<script>CBMHistory.mount(document.getElementById("h"), {{ key: "{key}" }})'
                f'.load("/mentoradmin/api/mentors/m000/history", true);</script></body></html>')
        q = request.query_params
        ui = (q.get("ui") or request.cookies.get("gridhistory_ui") or "on") != "off"
        return HTMLResponse(render_page(html, _settings(ui)), headers={"Cache-Control": "no-store"})

    app.mount("/sessions-files", StaticFiles(directory=str(FILES / "sessions/frontend")), name="sessions-files")
    app.mount("/events-files", StaticFiles(directory=str(FILES / "events/frontend")), name="events-files")

    # --- the real files ------------------------------------------------------------
    app.mount("/shared", StaticFiles(directory=str(FILES / "frontend/shared")), name="shared")
    app.mount("/activity", StaticFiles(directory=str(FILES / "activity/frontend")), name="activity")
    app.mount("/mentoradmin", StaticFiles(directory=str(FILES / "mentoradmin/frontend")), name="mentoradmin")
    app.mount("/assignments", StaticFiles(directory=str(FILES / "assignments/frontend")), name="assignments")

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
        (f"{base}/activity/", "The activity page (opens on the last 7 days for everyone; the server filters)"),
        (f"{base}/activity/?period=30&kind=Assignment", "The activity page, opened with filters in its address"),
        (f"{base}/mentoradmin/", "Mentor Administration: the roster (Status, Record, Type), and from it the other grids"),
        (f"{base}/mentoradmin/?faults=1", "Mentor Administration: Login faults (the Acknowledged filter)"),
        (f"{base}/mentoradmin/?mentor=m000", "Mentor Administration: one mentor's record (Documents, Ambassador, History)"),
        (f"{base}/assignments/", "Client Administration: Available Mentors and an engagement's History"),
        (f"{base}/preview/history/sessions", "The History panel inside Partner and Funder Management's stylesheets (the panel alone)"),
        (f"{base}/preview/history/events", "The History panel inside Event Administration's stylesheets (the panel alone)"),
        (f"{base}/activity/?ui=off", "The activity page with every UI switch off, as production has them"),
        (f"{base}/mentoradmin/?ui=off", "Mentor Administration with every UI switch off"),
        (f"{base}/assignments/?ui=off", "Client Administration with every UI switch off"),
        (f"{base}/activity/?ui=on&fresh=1", "Switches on again, and everything remembered forgotten"),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--files", default="", help="read the page files from another checkout, to compare two versions")
    args = parser.parse_args()
    if args.files:
        global FILES
        FILES = Path(args.files).resolve()
    base = f"http://localhost:{args.port}"
    print("The grid standard: History, activity, Mentor Administration, Available Mentors:")
    print(f"  {base}/preview")
    for url, text in _links(base):
        print(f"  {url}   {text}")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
