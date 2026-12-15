"""A local copy of the three training grids on the grid standard, for reviewing.

Serves the real ``courses/frontend`` and ``frontend/shared`` files, rendered
by ``core.branding.render_page``, and answers the pages' API calls with canned
data. No CRM, no database, no sign-in: nothing here touches a live system.

The three grids (``prds/grid-standard-plan.md`` § 6, Training):

- The Training center: 14 courses; four filters (Status, Reminder,
  Application, Team), tested in the browser.
- The Training report: about 70 people per course; one Status filter; the
  Course choice above the toolbar; Download follows the Status filter.
- My training record: 9 completions; no filter.

A member's filters, sort and column widths are kept in memory until the
server stops, so they survive a reload, as the real preferences do.

Start it (from the repository root)::

    uv run python scripts/dev/grid_training_preview.py

It prints its links; ``/preview`` lists them too. Choices on any page link:

- ``?ui=off``   every UI switch off, as Cleveland's production has them
- ``?ui=on``    every UI switch on again (the default)
- ``?fresh=1``  forget the remembered filters, sort and widths first
- ``?empty=1``  (the record and the center) the page with nothing to list

``--files <folder>`` reads the page files from another checkout, to compare
two versions side by side on two ports.
"""
from __future__ import annotations

import argparse
import csv
import io
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from fastapi import FastAPI, Query, Request  # noqa: E402
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from core.branding import render_page  # noqa: E402
from core.config import Settings  # noqa: E402

PORT = 9057
FILES = ROOT              # where the page files are read from (--files)
ME = {"id": "u0000000000000001", "name": "Pat Rivera"}
PREFS: dict[str, object] = {}
EMPTY = {"on": False}

APPS = {"mentorsessions": "Client Management", "assignments": "Client Administration",
        "mentoradmin": "Mentor Administration", "events": "Event Administration",
        "campaigns": "Marketing Management", "analytics": "Analytics", "users": "User Administration",
        "servers": "Server Administration", "ops": "Submission Admin"}
STATES = ("completed", "due_again", "in_progress", "dismissed", "not_started")


def _settings(ui: bool) -> Settings:
    if not ui:
        return Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM")
    return Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM",
                    ui_look=True, ui_popups=True, ui_header=True, ui_grids=True)


def _iso(days: float, hour: int = 14) -> str:
    when = datetime.now(timezone.utc).replace(hour=hour, minute=20, second=0, microsecond=0) + timedelta(days=days)
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def _day(iso: str) -> str:
    return datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").strftime("%m-%d-%y")


# --- the Training center: 14 courses -------------------------------------------------

_COURSES = [
    # id, title, applications, teams, minutes, revision, state, done/total, reminder, marker, summary
    ("mentors", "Client Management for mentors", ["Client Management"], ["Mentor Team"], 45, "2.1", "completed", None, "", "",
     "Record a session, keep a client's contacts and documents, and send email from the record."),
    ("assign", "Assigning a client to a mentor", ["Client Administration"], ["Client Administration Team"], 30, "1.4",
     "in_progress", (7, 12), "due", "", "Read an engagement, find a mentor with room, assign, reassign and repair."),
    ("mentoradmin", "Mentor Administration", ["Mentor Administration"], ["Mentor Administration Team"], 40, "1.2",
     "not_started", None, "due", "new", "The roster, a mentor's record, the two stages of setting up a sign-in."),
    ("events", "Running a workshop or webinar", ["Event Administration"], ["Marketing Admin Team"], 50, "3.0",
     "completed", None, "again", "updated", "Create an event, publish it, take registrations and send the reminders."),
    ("marketing", "Marketing Management: leads and campaigns", ["Marketing Management"], ["Marketing Admin Team"], 60,
     "2.0", "in_progress", (3, 18), "off", "", "Review new leads, build a list, run a campaign and read its results."),
    ("news", "Chapter News for publishers", ["Marketing Management", "Event Administration"], ["Marketing Admin Team"],
     15, "1.0", "not_started", None, "", "new", "Write a news item, choose who sees it and publish it."),
    ("analytics-view", "Reading Analytics", ["Analytics"], ["Analytics Admin Team"], 20, "1.1", "completed", None, "", "",
     "Open a dashboard, change its dates, drill into a figure and download its rows."),
    ("analytics-build", "Building a metric and a dashboard", ["Analytics"], ["Analytics Admin Team"], 55, "0.9",
     "not_started", None, "due", "", "Build a metric from a record type, preview it and place it on a page."),
    ("users", "User Administration", ["User Administration"], ["System Management Team"], 35, "1.3", "completed", None,
     "", "", "Examine an account, change its teams, deactivate it and read Account health."),
    ("servers", "Server Administration", ["Server Administration"], ["System Management Team"], 25, "1.0",
     "not_started", None, "off", "", "Read a server's card, run a named action and take a safety copy first."),
    ("evaluation", "Business Evaluation and feedback surveys", ["Client Management", "Analytics"],
     ["Mentor Team", "Analytics Admin Team"], 30, "1.5", "in_progress", (10, 11), "", "updated",
     "Offer a new client the evaluation, read the answers and send the report."),
    ("ambassador", "The Ambassador Program", ["Client Management"], ["Mentor Team"], 10, "1.0", "not_started", None,
     "", "", "Log how you spread the word, and see your referrals credited."),
    ("submission", "Submission Admin", ["Submission Admin"], ["Marketing Admin Team"], 40, "2.2", "completed", None,
     "", "", "Work the queue, answer an enquiry from the shared mailbox and close it."),
    ("templates", "Writing an email template", ["Marketing Management", "Client Management", "Event Administration"],
     ["Marketing Admin Team", "Mentor Team"], 20, "1.0", "not_started", None, "due", "new",
     "Write a template with its fields, test it against a record and share it with a team."),
]
REMINDER_WORDS = {"due": "Due", "again": "Due again", "off": "Off", "": ""}


def _center_courses() -> list[dict]:
    out = []
    for n, (cid, title, apps, teams, minutes, rev, state, prog, rem, marker, summary) in enumerate(_COURSES):
        history = []
        if state == "completed":
            first = _iso(-200 + n * 9)
            history = [{"revision": rev, "attempt": 1, "completedAt": first, "date": _day(first)}]
            if n % 4 == 0:
                again = _iso(-20 - n)
                history.insert(0, {"revision": rev, "attempt": 2, "completedAt": again, "date": _day(again)})
        words = {"completed": "Completed", "not_started": "Not started"}.get(state) or f"In progress, {prog[0]} of {prog[1]}"
        out.append({
            "id": cid, "title": title, "url": f"/courses/{cid}", "summary": summary,
            "applicationNames": apps, "teams": teams, "minutes": minutes, "revision": rev, "draft": rev.startswith("0."),
            "status": {"state": state, "words": words, "retake": False,
                       "done": prog[0] if prog else 0, "total": prog[1] if prog else 12},
            "reminder": {"key": rem, "words": REMINDER_WORDS[rem]}, "dismissed": rem == "off",
            "new": marker == "new", "updated": marker == "updated",
            "change": "Two new steps on sending the reminders." if marker == "updated" else "",
            "history": history,
        })
    return out


CENTER = _center_courses()


# --- the Training report: the people of each course ---------------------------------

FIRST = ["Alice", "Bob", "Chandra", "Dwight", "Evelyn", "Farid", "Grace", "Hector", "Imani", "Jonas", "Keiko",
         "Luis", "Maya", "Noel", "Odessa", "Priya", "Quentin", "Rosa", "Stefan", "Tamara", "Uma", "Victor"]
LAST = ["Moreno", "Castellano", "Iyer", "Okafor", "Park", "Haddad", "Novak", "Reyes", "Baptiste", "Lindqvist",
        "Tanaka", "Ortega", "Feldman", "Abara", "Whitlock", "Desai"]
TEAMS = ["Mentor Team", "Client Administration Team", "Marketing Admin Team", "Mentor Administration Team",
         "Analytics Admin Team", "System Management Team"]


def _people(seed: int, revision: str) -> list[dict]:
    rnd = random.Random(seed)
    rows, seen = [], set()
    while len(rows) < 72:
        name = f"{rnd.choice(FIRST)} {rnd.choice(LAST)}"
        if name in seen:
            continue
        seen.add(name)
        state = rnd.choices(STATES, [0.38, 0.1, 0.2, 0.07, 0.25])[0]
        done = rnd.randint(1, 11)
        last_at = None if state == "not_started" else _iso(-rnd.randint(1, 220), rnd.randint(13, 22))
        words = {"completed": f"Completed {revision} on {_day(last_at) if last_at else ''}",
                 "due_again": "Due again", "in_progress": f"In progress, {done} of 12",
                 "dismissed": "Dismissed" + (f", {done} of 12" if rnd.random() < 0.5 else ""),
                 "not_started": "Not started"}[state]
        rows.append({
            "userId": f"u{len(rows):04d}", "name": name, "teams": sorted(rnd.sample(TEAMS, rnd.randint(1, 2))),
            "state": state, "words": words, "rank": STATES.index(state),
            "last": _day(last_at) if last_at else "", "lastAt": last_at or "",
            "revision": revision if state == "completed" else "",
            "completedOn": _day(last_at) if state == "completed" and last_at else "",
            "note": "Administrator" if len(rows) % 23 == 5 else "",
        })
    rows.sort(key=lambda r: r["name"])
    return rows


REPORT_COURSES = [{"id": c["id"], "title": c["title"], "revision": c["revision"], "draft": c["draft"]} for c in CENTER]
PEOPLE = {c["id"]: _people(n + 3, c["revision"]) for n, c in enumerate(CENTER)}
PEOPLE["ambassador"] = []                    # a course nobody can open yet: the empty message


def _record_rows() -> list[dict]:
    rows = []
    for c in CENTER:
        for h in c["history"]:
            rows.append({"courseId": c["id"], "title": c["title"], "revision": h["revision"], "attempt": h["attempt"],
                         "completedAt": h["completedAt"], "date": h["date"],
                         "note": "Draft revision" if c["draft"] else ""})
    rows.append({"courseId": "gone", "title": "Onboarding (2025)", "revision": "1.0", "attempt": 1,
                 "completedAt": _iso(-400), "date": _day(_iso(-400)), "note": "No longer offered"})
    rows.sort(key=lambda r: r["completedAt"], reverse=True)
    return rows


RECORD = _record_rows()


def build() -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def page(name: str, request: Request) -> HTMLResponse:
        q = request.query_params
        ui = (q.get("ui") or request.cookies.get("gridtraining_ui") or "on") != "off"
        if q.get("fresh"):
            PREFS.clear()
        EMPTY["on"] = bool(q.get("empty"))
        html = render_page((FILES / "courses/frontend" / name).read_text(encoding="utf-8"), _settings(ui))
        resp = HTMLResponse(html, headers={"Cache-Control": "no-store"})
        resp.set_cookie("gridtraining_ui", "on" if ui else "off", path="/")
        return resp

    @app.get("/")
    def root():
        return RedirectResponse("/preview")

    @app.get("/preview")
    def preview(request: Request):
        base = str(request.base_url).rstrip("/")
        rows = "".join(f'<li><a href="{url}">{text}</a></li>' for url, text in _links(""))
        return HTMLResponse(
            "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><title>Grid standard: Training</title>"
            "<style>body{font:16px/1.5 system-ui,sans-serif;margin:2rem;color:#111827}"
            "li{margin:.3rem 0}code{background:#eef3f9;padding:1px 4px;border-radius:4px}</style></head><body>"
            "<h1>The grid standard: the Training center, the Training report, My training record</h1>"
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
        return {"name": ME["name"], "userName": "pat.admin", "email": "pat.rivera@example.com",
                "isAdmin": True, "teams": ["Mentor Team", "Marketing Admin Team"], "training": False,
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

    @app.post("/api/client-errors")
    def client_errors():
        return {}

    @app.post("/api/portal/logout")
    def logout():
        return {}

    # --- the pages ---------------------------------------------------------------
    @app.get("/courses/")
    def center_page(request: Request):
        return page("center.html", request)

    @app.get("/courses/report")
    def report_page(request: Request):
        return page("report.html", request)

    @app.get("/courses/record")
    def record_page(request: Request):
        return page("record.html", request)

    # --- the Training center -----------------------------------------------------
    @app.get("/api/courses/mine")
    def mine():
        return {"courses": []}

    @app.get("/api/courses/center")
    def center(app: str = ""):          # noqa: A002  (the page's own parameter name)
        route = app.strip("/")
        return {"user": ME, "reportAllowed": True, "appName": APPS.get(route, ""),
                "courses": [] if EMPTY["on"] else CENTER}

    @app.get("/api/courses/record")
    def record():
        return {"user": ME, "rows": [] if EMPTY["on"] else RECORD}

    @app.get("/api/courses/record.csv")
    def record_csv():
        buf = io.StringIO()
        out = csv.writer(buf)
        out.writerow(["Course", "Revision", "Attempt", "Completed", "Note"])
        for r in RECORD:
            out.writerow([r["title"], r["revision"], r["attempt"], r["completedAt"], r["note"]])
        return Response(buf.getvalue(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="training-record.csv"'})

    # --- the Training report -----------------------------------------------------
    @app.get("/api/courses/report/courses")
    def report_courses():
        return {"user": ME, "courses": REPORT_COURSES}

    @app.get("/api/courses/report/people")
    def report_people(course: str):
        rows = PEOPLE.get(course)
        if rows is None:
            return JSONResponse({"detail": "That course is not offered."}, status_code=404)
        return {"course": next(c for c in REPORT_COURSES if c["id"] == course), "people": rows,
                "counts": {s: sum(1 for r in rows if r["state"] == s) for s in STATES}}

    @app.get("/api/courses/report/answers")
    def report_answers(course: str, user: str):
        person = next((p for p in PEOPLE.get(course, []) if p["userId"] == user), None)
        if not person or person["state"] == "not_started":
            return {"current": None, "completions": []}
        answers = [{"section": "1", "question": "Which record did you open?", "answer": "Riverside Bakery"},
                   {"section": "2", "question": "What did the status read after you saved?", "answer": ""}]
        if person["state"] == "completed":
            return {"current": None, "completions": [{"revision": person["revision"], "date": person["completedOn"],
                                                      "answers": answers}]}
        return {"current": {"revision": "1.0", "answers": answers}, "completions": []}

    @app.get("/api/courses/report/help")
    def report_help(course: str):
        if course != "assign":
            return {"steps": []}
        return {"steps": [{"label": "2.3", "questions": [
            {"date": "12-10-26", "revision": "1.4", "status": "answered",
             "question": "The mentor list is empty. What did I miss?",
             "answer": "Open the engagement first; the list reads the engagement's needs."}]}]}

    @app.get("/api/courses/report/download")
    def report_download(course: str, state: list[str] = Query(default_factory=list)):
        wanted = {s for s in state if s}
        rows = [r for r in PEOPLE.get(course, []) if not wanted or r["state"] in wanted]
        buf = io.StringIO()
        out = csv.writer(buf)
        out.writerow(["Name", "Teams", "Status", "Revision completed", "Completed on", "Last activity", "Note"])
        for r in rows:
            out.writerow([r["name"], ", ".join(r["teams"]), r["words"], r["revision"], r["completedOn"], r["last"], r["note"]])
        return Response(buf.getvalue(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="training-{course}.csv"'})

    # --- one course (after the report's routes, which it would otherwise take) ------
    @app.get("/api/courses/{course_id}/outline")
    def outline(course_id: str):
        return {"sections": [{"title": "1. Before you start", "steps": ["1.1 Open a private window", "1.2 Sign in"]},
                             {"title": "2. The main task", "steps": ["2.1 Open the record", "2.2 Make the change",
                                                                     "2.3 Check the result"]},
                             {"title": "3. Checkpoint", "steps": ["3.1 Report back"]}],
                "changes": [{"revision": "1.1", "date": "12-01-26", "change": "Step 2.2 follows the new Edit pop-up."},
                            {"revision": "1.0", "date": "11-02-26", "change": "First version."}]}

    @app.post("/api/courses/{course_id}/restart")
    def restart(course_id: str):
        return {"restarted": True}

    @app.post("/api/courses/{course_id}/remind")
    def remind(course_id: str):
        for c in CENTER:
            if c["id"] == course_id:
                c["dismissed"] = False
                c["reminder"] = {"key": "due", "words": "Due"}
        return {"removed": 1}

    # --- the real files ----------------------------------------------------------
    app.mount("/shared", StaticFiles(directory=str(FILES / "frontend/shared")), name="shared")
    app.mount("/courses/assets", StaticFiles(directory=str(FILES / "courses/frontend/assets")), name="courses-assets")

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
        (f"{base}/courses/", "The Training center: four filters (Status, Reminder, Application, Team)"),
        (f"{base}/courses/?app=events", "The Training center opened from Event Administration's Training button"),
        (f"{base}/courses/?empty=1", "The Training center with no course to list"),
        (f"{base}/courses/report", "The Training report: the Course choice, one Status filter, Download"),
        (f"{base}/courses/report?course=ambassador", "The Training report for a course nobody can open yet"),
        (f"{base}/courses/record", "My training record: the count, Print, Download CSV, Options"),
        (f"{base}/courses/record?empty=1", "My training record with nothing completed"),
        (f"{base}/courses/?ui=off", "The Training center with every UI switch off, as production has them"),
        (f"{base}/courses/report?ui=off", "The Training report with every UI switch off"),
        (f"{base}/courses/record?ui=off", "My training record with every UI switch off"),
        (f"{base}/courses/?ui=on&fresh=1", "Switches on again, and everything remembered forgotten"),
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
    print("The grid standard: the Training center, the Training report, My training record:")
    print(f"  {base}/preview")
    for url, text in _links(base):
        print(f"  {url}   {text}")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
