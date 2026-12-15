"""A local copy of Central services and of the chapter's My reports page, for
checking their grids on screen after their move to the grid standard.

Serves the real ``central/frontend``, ``reporting/frontend`` and
``frontend/shared`` files, rendered by ``core.branding.render_page``, and
answers the pages' API calls with canned data. No CRM, no database, no
sign-in, no central system: nothing here touches a live system.

The grids (``prds/grid-standard-plan.md`` § 6, *Central services and
reporting*):

- Central services, Reports: about 70 reports from four chapters, with six
  filters (Kind, Status, Chapter, Priority, Owner, Target release).
- Central services, Chapters, People and History: no filter; the count, the
  page's buttons and one drop-down (about 60 people, 240 history entries).
- My reports: the member's own reports (Kind, Status), two of them waiting
  to send.
- Across the network: about 45 triaged reports (Kind, Status, Following).

A member's filters, sort and column widths are kept in memory until the
server stops, so they survive a reload, as the real preferences do. Every
action that would change something answers with a refusal in words.

Start it (from the repository root)::

    uv run python scripts/dev/grid_central_preview.py

It prints its links; ``/preview`` lists them too. Choices on any page link:

- ``?ui=off``   every UI switch off, as Cleveland's production has them
- ``?ui=on``    every UI switch on again (the default)
- ``?fresh=1``  forget the remembered filters, sort and widths first
- ``?empty=1``  the lists with nothing in them (the empty words, UI-29)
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

from core.branding import render_page  # noqa: E402
from core.config import Settings  # noqa: E402

PORT = 9047
PREFS: dict[str, object] = {}
STATE = {"empty": False}
ME = {"userName": "pat.admin", "name": "Pat Rivera", "key": "ch1/u000"}

CHAPTER_NAMES = ["Riverside Business Mentors", "Lakeside Business Mentors", "Harbor City Mentors", "Three Rivers Mentors"]
FIRST = ["Alice", "Bob", "Chandra", "Dwight", "Evelyn", "Farid", "Grace", "Hector", "Imani", "Jonas", "Keiko",
         "Luis", "Maya", "Noel", "Odessa", "Priya", "Quentin", "Rosa", "Stefan", "Tamara"]
LAST = ["Moreno", "Castellano", "Iyer", "Okafor", "Park", "Haddad", "Novak", "Reyes", "Baptiste", "Lindqvist",
        "Tanaka", "Ortega", "Feldman", "Abara", "Whitlock", "Desai"]
STATUS_WORDS = {"new": "New", "confirmed": "Confirmed", "scheduled": "Scheduled", "fixed": "Fixed",
                "cant_reproduce": "Can't reproduce", "as_designed": "As designed", "duplicate": "Duplicate",
                "under_review": "Under review", "approved": "Approved", "planned": "Planned", "built": "Built",
                "declined": "Declined", "needs_info": "Needs information"}
CLOSED = {"fixed", "built", "cant_reproduce", "as_designed", "duplicate", "declined"}
PROBLEM_STATUSES = ["new", "new", "needs_info", "confirmed", "confirmed", "scheduled", "scheduled", "fixed", "fixed",
                    "cant_reproduce", "as_designed", "duplicate"]
IDEA_STATUSES = ["new", "under_review", "under_review", "approved", "planned", "built", "declined"]
PRIORITY_WORDS = {"critical": "Critical", "high": "High", "normal": "Normal", "low": "Low"}
THINGS = ["the session form", "the Documents tab", "the mentor roster", "the home page", "the email composer",
          "the events calendar", "the intake form", "the Training center", "the Leads list", "Analytics",
          "the partner record", "My Profile", "the survey page", "the grid's column widths"]
FAULTS = ["does not save", "shows a blank page", "loses what I typed", "is slow to open", "shows the wrong date",
          "sends the email twice", "cuts off long names", "will not scroll on a tablet"]
WISHES = ["A way to export", "A reminder for", "A shorter path to", "A filter by city on", "Bulk actions on",
          "A printable view of", "Keyboard shortcuts for"]
OWNERS = [("ch1/u000", "Pat Rivera"), ("ch1/u003", "Marcus Bell"), ("ch2/u011", "Ines Duarte"), ("ch3/u020", "Theo Lang")]


def _settings(ui: bool) -> Settings:
    if not ui:
        return Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM")
    return Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM",
                    ui_look=True, ui_popups=True, ui_header=True, ui_grids=True)


def _iso(days: float, minute: int = 0) -> str:
    when = datetime.now(timezone.utc) + timedelta(days=days, minutes=minute)
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def _day(days: int) -> str:
    return (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")


def _sunday(weeks: int) -> str:
    """A release day: the Sunday ``weeks`` from this week's."""
    today = datetime.now()
    return (today + timedelta(days=(6 - today.weekday()) % 7 + 7 * weeks)).strftime("%Y-%m-%d")


CHAPTERS = [{
    "id": f"ch{n + 1}", "name": name, "abbreviation": "".join(w[0] for w in name.split()),
    "shortName": name.split()[0].lower(), "status": status, "statusWords": words,
    "appUrl": f"https://apps.{name.split()[0].lower()}.example.org", "crmUrl": "", "supportContacts": [],
    "createdAt": _iso(-200 + n), "createdBy": "Pat Rivera", "updatedAt": _iso(-3), "enrolled": status == "active",
    "enrolledAt": _iso(-190 + n) if status == "active" else None, "codeWaiting": status == "enrolling",
    "codeExpiresAt": _iso(2) if status == "enrolling" else None, "revokedAt": None, "revokedBy": "",
    "enrollmentWords": "Enrolled" if status == "active" else "A code is waiting, valid for 2 more days"
    if status == "enrolling" else "Suspended: every request is refused",
    "lastVersion": version, "lastReleaseTag": "v" + version if status == "active" and n != 2 else "",
    "lastApiVersion": "1.4", "apiRelation": "same", "lastHeardAt": _iso(0, -4 - n) if status != "enrolling" else None,
} for n, (name, status, words, version) in enumerate([
    (CHAPTER_NAMES[0], "active", "Active", "0.473.1"), (CHAPTER_NAMES[1], "active", "Active", "0.461.0"),
    (CHAPTER_NAMES[2], "suspended", "Suspended", "0.461.0"), (CHAPTER_NAMES[3], "enrolling", "Enrolling", "")])]


def _people() -> list[dict]:
    rnd = random.Random(3)
    out, seen = [], set()
    while len(out) < 62:
        first, last = rnd.choice(FIRST), rnd.choice(LAST)
        if (first, last) in seen:
            continue
        seen.add((first, last))
        n = len(out)
        chapter = CHAPTERS[n % 3]
        roles = ["administrator", "support"] if n == 0 else rnd.choice([[], [], [], [], ["support"], ["committee"],
                                                                        ["support", "committee"]])
        words = [{"administrator": "Administrator", "support": "Support team", "committee": "Committee"}[r]
                 for r in roles] or ["Member"]
        name = "Pat Rivera" if n == 0 else f"{first} {last}"
        out.append({"chapterId": chapter["id"], "chapterName": chapter["name"], "userId": f"u{n:03d}",
                    "userName": name.lower().replace(" ", "."), "name": name,
                    "email": name.lower().replace(" ", ".") + "@example.org", "roles": roles, "roleWords": words,
                    "firstSeenAt": _iso(-rnd.randint(30, 200)), "lastSeenAt": _iso(-rnd.random() * 40),
                    "rolesChangedAt": _iso(-rnd.randint(1, 60)) if roles else None,
                    "rolesChangedBy": "Pat Rivera" if roles else ""})
    return out


PEOPLE = _people()


def _history() -> list[dict]:
    rnd = random.Random(8)
    out = []
    for i in range(240):
        person = rnd.choice(PEOPLE)["name"]
        chapter = rnd.choice(CHAPTER_NAMES)
        category, action, summary, fields = rnd.choice([
            ("People", "Grant role", f"Pat Rivera granted Support team to {person}",
             {"roles": {"from": [], "to": ["support"]}}),
            ("People", "Remove role", f"Pat Rivera removed Committee from {person}",
             {"roles": {"from": ["committee"], "to": []}}),
            ("Chapters", "Issue enrollment code", f"Pat Rivera issued an enrollment code for {chapter}", {}),
            ("Chapters", "Suspend chapter", f"Pat Rivera suspended {chapter}",
             {"status": {"from": "active", "to": "suspended"}}),
            ("Chapters", "Edit chapter", f"Pat Rivera edited {chapter}",
             {"app_url": {"from": "", "to": "https://apps.example.org"}}),
            ("The deployment's console", "Issue administrator code", "An administrator code was issued from the console", {}),
        ])
        out.append({"at": _iso(-(rnd.random() ** 1.6) * 180, i % 40),
                    "who": "The deployment's console" if category.startswith("The") else "Pat Rivera",
                    "category": category, "action": action, "summary": summary, "fields": fields})
    out.sort(key=lambda r: r["at"], reverse=True)
    return out


HISTORY = _history()


def _reports() -> list[dict]:
    rnd = random.Random(21)
    out = []
    for n in range(72):
        kind = "idea" if n % 4 == 3 else "problem"
        status = rnd.choice(IDEA_STATUSES if kind == "idea" else PROBLEM_STATUSES)
        thing = rnd.choice(THINGS)
        title = (f"{rnd.choice(WISHES)} {thing}" if kind == "idea"
                 else f"{thing[0].upper()}{thing[1:]} {rnd.choice(FAULTS)}")
        owner = rnd.choice(OWNERS) if status != "new" and rnd.random() < 0.8 else ("", "")
        priority = rnd.choice(list(PRIORITY_WORDS)) if kind == "problem" and status != "new" else ""
        target = ""
        if status in ("scheduled", "planned", "fixed", "built", "confirmed") and rnd.random() < 0.8:
            target = _sunday(rnd.choice([-2, -1, 1, 1, 2, 3]))
        closed = status in CLOSED
        chapter = CHAPTERS[rnd.choice([0, 0, 1, 1, 2])]
        reporter = rnd.choice(PEOPLE)
        out.append({
            "id": f"r{n:03d}", "reference": f"{'I' if kind == 'idea' else 'P'}-{1000 + n}", "kind": kind,
            "kindWords": "Idea" if kind == "idea" else "Problem", "title": title,
            "status": status, "statusWords": STATUS_WORDS[status], "closed": closed,
            "summary": "" if status == "new" else f"{title}, reported from {chapter['abbreviation']}.",
            "priority": priority, "priorityWords": PRIORITY_WORDS.get(priority, ""),
            "chapterId": chapter["id"], "chapterName": chapter["name"],
            "owner": owner[0], "ownerName": owner[1], "targetDate": target,
            "outOfTurn": bool(target) and priority == "critical",
            "targetWords": ("Target " + target) if target else "",
            "missedTarget": bool(target) and not closed and target < _day(0),
            "shippedVersion": "0.47%d.0" % rnd.randint(0, 3) if status in ("fixed", "built") else "",
            "urgency": "", "urgencyWords": rnd.choice(["", "It stops my work", "It slows me down", "It is an annoyance"]),
            "supportCount": 1 + (rnd.randint(0, 9) if status != "new" else 0), "followerCount": rnd.randint(0, 6),
            "receivedAt": _iso(-rnd.random() * 120, n), "reporterName": reporter["name"],
            "reporterKey": f"{reporter['chapterId']}/{reporter['userId']}",
        })
    out.sort(key=lambda r: r["receivedAt"], reverse=True)
    return out


REPORTS = _reports()
ALERTS = [{"id": r["id"], "reference": r["reference"], "title": r["title"], "kind": "missed",
           "words": "Its target release has passed."}
          for r in REPORTS if r["owner"] == ME["key"] and r["missedTarget"]][:2]


def _member(r: dict, n: int) -> dict:
    live = "Live at your chapter" if r["shippedVersion"] and n % 2 else ""
    return {"id": r["id"], "reference": r["reference"], "kind": r["kind"], "kindWords": r["kindWords"],
            "status": r["status"], "statusWords": r["statusWords"], "targetDate": r["targetDate"],
            "targetWords": ("Planned for the release of " + r["targetDate"]) if r["targetDate"] else "",
            "shippedVersion": r["shippedVersion"], "liveWords": live, "summary": r["summary"]}


def _mine() -> dict:
    own = []
    for n, r in enumerate(REPORTS[3:60:4]):
        row = _member(r, n) | {
            "title": r["title"], "trying": "I was working on a client's record.", "happened": "It did not do what I expected.",
            "expected": "The change to be kept.", "filedAt": r["receivedAt"], "receivedAt": r["receivedAt"],
            "waitingOnYou": r["status"] == "needs_info",
            "conversation": [{"id": "m1", "at": _iso(-2), "from": "support", "question": r["status"] == "needs_info",
                              "text": "Which browser were you using?"}] if n % 3 == 0 else []}
        if r["status"] == "new":
            row["summary"] = ""
        own.append(row)
    waiting = [{"id": f"w{n}", "waiting": True, "reference": "Not sent yet", "kind": kind,
                "kindWords": "Idea" if kind == "idea" else "Problem", "status": "waiting", "statusWords": "Waiting to send",
                "title": title, "trying": "", "happened": "", "expected": "", "filedAt": _iso(0, -20 * (n + 1)),
                "waitingWords": "This report is saved here and is sent as soon as the central system answers.",
                "summary": "", "conversation": []}
               for n, (kind, title) in enumerate([("problem", "The session form will not save a long note"),
                                                  ("idea", "A way to print a client's sessions")])]
    return {"waiting": waiting, "reports": own, "unavailable": None, "features": {"follow": True}}


def _network() -> dict:
    mine_ids = {r["id"] for r in _mine()["reports"]}
    rows = []
    for n, r in enumerate([x for x in REPORTS if x["status"] != "new"][:46]):
        yours = r["id"] in mine_ids
        rows.append(_member(r, n) | {"yours": yours, "following": not yours and n % 5 in (1, 2),
                                     "supporting": not yours and n % 5 == 2})
    return {"reports": rows, "unavailable": None, "features": {"follow": True}}


MINE = _mine()
NETWORK = _network()
REFUSED = JSONResponse({"detail": "This local copy holds canned data, so nothing is changed here."}, status_code=400)


def build() -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def page(path: Path, request: Request) -> HTMLResponse:
        q = request.query_params
        ui = (q.get("ui") or request.cookies.get("gridcentral_ui") or "on") != "off"
        if q.get("fresh"):
            PREFS.clear()
        STATE["empty"] = bool(q.get("empty"))
        html = render_page(path.read_text(encoding="utf-8"), _settings(ui))
        resp = HTMLResponse(html, headers={"Cache-Control": "no-store"})
        resp.set_cookie("gridcentral_ui", "on" if ui else "off", path="/")
        return resp

    @app.get("/")
    def root():
        return RedirectResponse("/preview")

    @app.get("/preview")
    def preview():
        rows = "".join(f'<li><a href="{url}">{text}</a></li>' for url, text in _links(""))
        return HTMLResponse(
            "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><title>Grid standard: Central services and My reports</title>"
            "<style>body{font:16px/1.5 system-ui,sans-serif;margin:2rem;color:#111827}"
            "li{margin:.3rem 0}code{background:#eef3f9;padding:1px 4px;border-radius:4px}</style></head><body>"
            "<h1>The grid standard: Central services and My reports</h1>"
            f"<ul>{rows}</ul>"
            "<p>Add <code>?ui=off</code> to a link to see the page with every UI switch off, as production has them; "
            "<code>?ui=on</code> turns them on again. Add <code>?fresh=1</code> to forget the remembered filters, sort "
            "and column widths, and <code>?empty=1</code> to see each list with nothing in it.</p>"
            "<p>This copy holds canned data. Nothing here reaches a live system, and every action that would change "
            "something is refused in words.</p></body></html>")

    @app.get("/healthz")
    def healthz():
        return {"version": "preview", "environment": "dev", "releaseTag": None}

    # --- what every page asks ----------------------------------------------------
    @app.get("/api/portal/me")
    def me():
        return {"name": ME["name"], "userName": ME["userName"], "email": "pat.rivera@example.com", "isAdmin": True,
                "teams": ["System Management Team"], "training": False, "chapter": "Riverside Business Mentors",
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

    @app.get("/api/help/state")
    def help_state():
        return {"available": False, "words": "The help assistant is not part of this local copy."}

    @app.get("/api/courses/mine")
    def courses_mine():
        return {"courses": []}

    # --- Central services --------------------------------------------------------
    @app.get("/central/")
    def central_page(request: Request):
        return page(ROOT / "central/frontend/index.html", request)

    @app.get("/central/api/session")
    def central_session():
        return {"userName": ME["userName"], "name": ME["name"], "email": "pat.rivera@example.com",
                "chapterName": CHAPTER_NAMES[0], "via": "chapter", "bootstrap": False,
                "roles": ["administrator", "support"], "roleWords": ["Administrator", "Support team"],
                "isAdministrator": True, "endsAt": _iso(0, 110), "seesReports": True, "claimOffered": False,
                "codeHours": 72, "apiVersion": "1.4"}

    @app.get("/central/api/chapters")
    def central_chapters():
        return {"chapters": [] if STATE["empty"] else CHAPTERS}

    @app.get("/central/api/people")
    def central_people():
        return {"people": [] if STATE["empty"] else PEOPLE,
                "roles": [{"key": "administrator", "label": "Administrator"}, {"key": "support", "label": "Support team"},
                          {"key": "committee", "label": "Committee"}]}

    @app.get("/central/api/history")
    def central_history():
        return {"history": [] if STATE["empty"] else HISTORY}

    @app.get("/central/api/reports")
    def central_reports():
        return {"reports": [] if STATE["empty"] else REPORTS, "seesAll": True, "me": ME["key"],
                "alerts": [] if STATE["empty"] else ALERTS}

    @app.get("/central/api/review")
    def central_review():
        return {}

    @app.get("/central/api/reports/{report_id}")
    def central_report(report_id: str):
        r = next((x for x in REPORTS if x["id"] == report_id), None)
        if r is None:
            return JSONResponse({"detail": "This report does not exist or you do not have access to it."}, status_code=404)
        return {"report": r | {"trying": "I was working on a client's record.", "happened": "It did not do what I expected.",
                               "expected": "The change to be kept.", "context": {}, "liveAt": []},
                "events": [], "moves": [], "myRoles": ["administrator", "support"], "people": []}

    # --- My reports --------------------------------------------------------------
    @app.get("/reporting/reports/")
    def reports_page(request: Request):
        return page(ROOT / "reporting/frontend/index.html", request)

    @app.get("/reporting/api/state")
    def reporting_state():
        return {"reports": False, "detail": False, "myReports": True}

    @app.get("/reporting/api/mine")
    def reporting_mine():
        return MINE | ({"waiting": [], "reports": []} if STATE["empty"] else {})

    @app.get("/reporting/api/network")
    def reporting_network():
        return NETWORK | ({"reports": []} if STATE["empty"] else {})

    @app.post("/reporting/api/reports/{report_id}/seen")
    def reporting_seen(report_id: str):
        r = next((x for x in MINE["reports"] if x["id"] == report_id), None)
        return {"report": r} if r else JSONResponse({"detail": "Not found."}, status_code=404)

    # --- the real files ------------------------------------------------------------
    app.mount("/shared", StaticFiles(directory=str(ROOT / "frontend/shared")), name="shared")
    app.mount("/central", StaticFiles(directory=str(ROOT / "central/frontend")), name="central")
    app.mount("/reporting/reports", StaticFiles(directory=str(ROOT / "reporting/frontend")), name="reporting")

    @app.middleware("http")
    async def fresh(request: Request, call_next):
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and "/api/portal/preferences/" not in request.url.path \
                and not request.url.path.endswith("/seen") and "/api/client-errors" not in request.url.path:
            return REFUSED
        resp = await call_next(request)
        resp.headers["Cache-Control"] = "no-store"
        if resp.status_code == 404 and "/api/" in request.url.path:
            print(f"  (no canned answer for {request.method} {request.url.path})", flush=True)
        return resp

    return app


def _links(base: str) -> list[tuple[str, str]]:
    return [
        (f"{base}/central/?view=reports", "Central services: Reports (six filters)"),
        (f"{base}/central/?view=reports&status=open&priority=high", "Central services: Reports, opened with filters in its address"),
        (f"{base}/central/", "Central services: it opens on Reports; click Chapters (no filter; two buttons and Other Actions)"),
        (f"{base}/central/?view=people", "Central services: People (no filter; a search, Grant a role and Other Actions)"),
        (f"{base}/central/?view=history", "Central services: History (no filter; a search and Options)"),
        (f"{base}/reporting/reports/", "My reports (Kind, Status)"),
        (f"{base}/reporting/reports/?view=network", "Across the network (Kind, Status, Following)"),
        (f"{base}/central/?view=reports&empty=1", "Central services with nothing in its lists"),
        (f"{base}/reporting/reports/?empty=1", "My reports with nothing in its lists"),
        (f"{base}/central/?view=reports&ui=off", "Central services with every UI switch off, as production has them"),
        (f"{base}/reporting/reports/?ui=off", "My reports with every UI switch off"),
        (f"{base}/central/?view=reports&ui=on&fresh=1", "Switches on again, and everything remembered forgotten"),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    base = f"http://localhost:{args.port}"
    print("The grid standard: Central services and My reports:")
    print(f"  {base}/preview")
    for url, text in _links(base):
        print(f"  {url}   {text}")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
