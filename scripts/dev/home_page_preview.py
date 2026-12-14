"""A local copy of the signed-in home page and My Settings, for reviewing looks.

Serves the real ``portal/frontend``, ``mysettings/frontend`` and
``frontend/shared`` files, rendered by ``core.branding.render_page`` with every
UI switch on, and answers the pages' API calls with canned JSON. No CRM, no
database, no sign-in: nothing here touches a live system.

The answers come from this server, so the pages' own ``fetch`` runs unchanged:
``busy.js`` wraps it as in production, and a cancelled or timed-out request is
rejected by the browser itself.

Start it (from the repository root)::

    uv run python scripts/dev/home_page_preview.py

It prints its links. Three canned members, chosen by ``?as=``:

- ``admin``      an administrator with every application
- ``mentor``     a mentor
- ``marketing``  marketing staff on the Analytics team

Extra choices, added to a home page link:

- ``&settings=off``  My Settings switched off (the Hidden panels drop-down)
- ``&header=off``    the shared header switched off (the page's older menu)
- ``&training=1``    a training sign-in (the amber avatar)
- ``&ack=1``         a Chapter News item that must be confirmed (Hide refuses)
- ``&empty=1``       nothing to show in any panel, an empty week in My Events
                     included (each takes one line)

What a member hides or collapses is kept in memory until the server stops.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import HTMLResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from core.branding import render_page  # noqa: E402
from core.config import Settings  # noqa: E402

PORT = 8931


def _app(title: str, url: str, target: str) -> dict:
    return {"title": title, "url": url, "target": target}


CM = _app("Client Management", "/mentorsessions/", "cbm-mentorsessions")
PROFILE = _app("My Mentor Profile", "/mentorprofile/", "cbm-mentorprofile")
EMAIL = _app("My Email", "/myemail/", "cbm-myemail")
AMBASSADOR = _app("Ambassador Activity", "/ambassador/", "cbm-ambassador")
CALLS = _app("Campaign calls", "/campaigns/#calls", "cbm-campaigns")
CENTRAL_HANDOFF = _app("Central services", "/reporting/open", "cbm-central")
REPORTS = _app("My reports", "/reporting/reports/", "cbm-reporting")
OPS = _app("Submission Admin", "/ops/", "cbm-ops")
EVENTS = _app("Event Administration", "/events/", "cbm-events")
CAMPAIGNS = _app("Marketing Management", "/campaigns/", "cbm-campaigns")
ANALYTICS = _app("Analytics", "/analytics/", "cbm-analytics")
REVIEW = _app("Ambassador Review", "/ambassador/review/", "cbm-ambassador-review")
NEWS = _app("Chapter News", "/news/", "cbm-news")

DIRECTORIES = [
    {"title": "Companies", "url": "/directory/companies/", "target": "cbm-dir-companies"},
    {"title": "Contacts", "url": "/directory/contacts/", "target": "cbm-dir-contacts"},
    {"title": "Mentors", "url": "/directory/mentors/", "target": "cbm-dir-mentors"},
    {"title": "Partners", "url": "/directory/partners/", "target": "cbm-dir-partners"},
]

#: The three canned members. ``apps`` are in the server's own order
#: (``portal.router._apps_for``, then the tiles added after it).
MEMBERS = {
    "admin": {
        "name": "Avery Administrator", "userName": "avery", "email": "avery@example.com",
        "isAdmin": True, "teams": ["System Management Team"],
        "apps": [
            _app("Client Administration", "/assignments/", "cbm-assignments"),
            _app("Mentor Administration", "/mentoradmin/", "cbm-mentoradmin"),
            OPS, EVENTS, CAMPAIGNS, PROFILE, CM,
            _app("Partner Management", "/partnersessions/", "cbm-partnersessions"),
            _app("Funder Management", "/sponsorsessions/", "cbm-sponsorsessions"),
            EMAIL, ANALYTICS,
            _app("Activity", "/activity/", "cbm-activity"),
            _app("Server Administration", "/servers/", "cbm-servers"),
            _app("Central services", "/central/", "cbm-central"),
            AMBASSADOR, REVIEW, NEWS,
            _app("System Settings", "/setup/", "cbm-setup"),
            _app("User Administration", "/users/", "cbm-users"),
            REPORTS,
        ],
        "directories": DIRECTORIES,
        "sections": ["news", "today", "needs", "clients", "chapter", "events", "pages", "analytics"],
        "mentor": True, "analytics": True, "manager": True,
    },
    "mentor": {
        "name": "Joe Mentor", "userName": "joe", "email": "joe@example.com",
        "isAdmin": False, "teams": ["Mentor Team"],
        "apps": [PROFILE, CM, EMAIL, AMBASSADOR, CALLS, CENTRAL_HANDOFF, REPORTS],
        "directories": DIRECTORIES,
        "sections": ["news", "today", "needs", "clients", "chapter", "events", "pages", "analytics"],
        "mentor": True, "analytics": False, "manager": False,
    },
    "marketing": {
        "name": "Mark Marketing-Longername", "userName": "mark", "email": "mark@example.com",
        "isAdmin": False, "teams": ["Marketing Admin Team", "Analytics Admin Team"],
        "apps": [OPS, EVENTS, CAMPAIGNS, ANALYTICS, REVIEW, NEWS, CENTRAL_HANDOFF, REPORTS],
        "directories": [],
        "sections": ["news", "needs", "chapter", "events", "pages", "analytics"],
        "mentor": False, "analytics": True, "manager": True,
    },
}

#: Preferences per member, in memory.
PREFS: dict[tuple[str, str], object] = {}


def _choice(request: Request) -> dict:
    """Who the page was opened as, and with which extras: from the link's own
    query, else from the cookie the page request set."""
    raw = request.cookies.get("preview", "mentor")
    parts = raw.split("|")
    who = parts[0] if parts[0] in MEMBERS else "mentor"
    return {"as": who, "flags": set(parts[1:]), "member": MEMBERS[who]}


def _settings(flags: set[str]) -> Settings:
    return Settings(
        organization_name="Riverside Business Mentors", organization_abbreviation="RBM",
        ui_look=True, ui_popups=True, ui_header="header-off" not in flags, ui_grids=True,
        ui_help=True, ui_pilot=False, ui_sessions=True, ui_courses=True,
    )


def _stamp(days: float = 0, hour: int | None = None) -> str:
    now = datetime.now(timezone.utc) + timedelta(days=days)
    if hour is not None:
        local = datetime.now().astimezone().replace(hour=hour, minute=0, second=0, microsecond=0)
        now = (local + timedelta(days=days)).astimezone(timezone.utc)
    return now.strftime("%Y-%m-%d %H:%M:%S")


def _iso(days: int, hour: int) -> str:
    local = datetime.now().astimezone().replace(hour=hour, minute=0, second=0, microsecond=0)
    return (local + timedelta(days=days)).astimezone(timezone.utc).isoformat()


def build() -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def page(path: Path, request: Request, query: bool) -> HTMLResponse:
        if query:
            q = request.query_params
            who = q.get("as") or _choice(request)["as"]
            who = who if who in MEMBERS else "mentor"
            flags = []
            if q.get("settings") == "off":
                flags.append("settings-off")
            if q.get("header") == "off":
                flags.append("header-off")
            if q.get("training"):
                flags.append("training")
            if q.get("ack"):
                flags.append("ack")
            if q.get("empty"):
                flags.append("empty")
            cookie = "|".join([who] + flags)
        else:
            c = _choice(request)
            cookie = "|".join([c["as"]] + sorted(c["flags"]))
        html = render_page(path.read_text(encoding="utf-8"), _settings(set(cookie.split("|")[1:])))
        resp = HTMLResponse(html, headers={"Cache-Control": "no-store"})
        resp.set_cookie("preview", cookie, path="/")
        return resp

    @app.get("/")
    def home(request: Request):
        return page(ROOT / "portal/frontend/index.html", request, query=True)

    @app.get("/mysettings/")
    def my_settings(request: Request):
        return page(ROOT / "mysettings/frontend/index.html", request, query="as" in request.query_params)

    @app.get("/healthz")
    def healthz():
        return {"version": "preview", "environment": "dev", "releaseTag": None}

    # --- the home page ---------------------------------------------------------
    @app.get("/api/portal/session")
    def session(request: Request):
        c = _choice(request)
        m = c["member"]
        return {
            "user": {"userName": m["userName"], "name": m["name"], "isAdmin": m["isAdmin"]},
            "directories": m["directories"], "apps": m["apps"],
            "docsUrl": "https://docs.example.com/",
            "analyticsEnabled": True, "eventsCalendar": True,
            "forms": [{"title": "Workshops and Webinars", "url": "/webinars/"},
                      {"title": "Request a Mentor", "url": "/client-intake/"},
                      {"title": "Become a Mentor", "url": "/volunteer/"},
                      {"title": "Request Information", "url": "/info-request/"}],
            "homeV2": True,
            "home": {"firstName": m["name"].split()[0], "sections": m["sections"],
                     "newsDigest": True, "memberSettings": "settings-off" not in c["flags"],
                     "trainingCenter": True},
        }

    @app.get("/api/portal/me")
    def me(request: Request):
        c = _choice(request)
        m = c["member"]
        return {"name": m["name"], "userName": m["userName"], "email": m["email"],
                "isAdmin": m["isAdmin"], "teams": m["teams"], "training": "training" in c["flags"],
                "chapter": "Riverside Business Mentors",
                "links": {"docs": "https://docs.example.com/", "trainingCenter": "/courses/",
                          "mySettings": None if "settings-off" in c["flags"] else "/mysettings/"}}

    @app.get("/api/portal/preferences/{key}")
    def get_pref(key: str, request: Request):
        return {"key": key, "value": PREFS.get((_choice(request)["as"], key)), "stored": True}

    @app.put("/api/portal/preferences/{key}")
    async def put_pref(key: str, request: Request):
        body = await request.json()
        PREFS[(_choice(request)["as"], key)] = body.get("value")
        return {"key": key, "value": body.get("value"), "stored": True}

    @app.get("/api/portal/home/mentoring")
    def mentoring(request: Request):
        c = _choice(request)
        if not c["member"]["mentor"]:
            return {"profile": "none", "sessions": [], "clients": []}
        if "empty" in c["flags"]:
            return {"profile": "found", "sessions": [], "clients": []}
        return {
            "profile": "found",
            "sessions": [
                {"dateStart": _stamp(hour=10), "client": "Riverside Bakery", "name": "Monthly check-in",
                 "sessionType": "Video", "videoMeetingLink": "https://meet.example.com/abc", "recordId": "e1"},
                {"dateStart": _stamp(hour=15), "client": "Lakewood Cycles", "name": "Pricing review",
                 "sessionType": "In person", "videoMeetingLink": "", "recordId": "e2"},
                {"dateStart": _stamp(days=2, hour=11), "client": "Northside Print", "name": "Follow-up",
                 "sessionType": "Video", "videoMeetingLink": "", "recordId": "e3"},
            ],
            "clients": [
                {"id": "e1", "name": "Riverside Bakery", "status": "Active", "coMentor": False,
                 "lastContact": _stamp(days=-9), "sessions": [_stamp(hour=10)]},
                {"id": "e2", "name": "Lakewood Cycles", "status": "Pending Acceptance", "coMentor": False,
                 "lastContact": None, "sessions": [_stamp(hour=15)]},
                {"id": "e3", "name": "Northside Print", "status": "On-Hold", "coMentor": True,
                 "lastContact": _stamp(days=-40), "sessions": [_stamp(days=2, hour=11)]},
            ],
        }

    @app.get("/api/portal/home/myevents")
    def myevents(request: Request):
        c = _choice(request)
        m = c["member"]
        if "empty" in c["flags"]:
            return {"from": _stamp(), "to": _stamp(days=7), "sessions": [], "events": [], "unavailable": []}

        def session(n, kind, slug, who, days, hour, name, link=""):
            return {"id": f"s{n}", "kind": kind, "with": who, "name": name, "sessionType": "Video" if link else "In person",
                    "dateStart": _stamp(days=days, hour=hour), "videoMeetingLink": link,
                    "url": f"/{slug}/record/r{n}?tab=sessions", "target": f"cbm-rec-{slug}-r{n}"}

        sessions = []
        if m["mentor"]:
            sessions += [
                session(1, "client", "mentorsessions", "Riverside Bakery", 0, 10, "Monthly check-in",
                        "https://meet.example.com/abc"),
                session(2, "client", "mentorsessions", "Lakewood Cycles", 0, 15, "Pricing review"),
                session(3, "client", "mentorsessions", "Northside Print", 2, 11, "Follow-up",
                        "https://meet.example.com/def"),
            ]
        if m["manager"]:
            sessions += [
                session(4, "partner", "partnersessions", "County Library", 1, 9, "Quarterly review",
                        "https://meet.example.com/ghi"),
                session(5, "funder", "sponsorsessions", "First Harbor Bank", 4, 14, "Grant report"),
            ]
        sessions.sort(key=lambda s: s["dateStart"])
        return {"from": _stamp(), "to": _stamp(days=7), "sessions": sessions, "unavailable": [],
                "events": [{"id": "ev2", "title": "Mentor round table", "startsAtUtc": _iso(3, 12),
                            "status": "Registered", "url": "/portal/events/ev2", "target": "cbm-event-ev2"}]}

    @app.get("/api/portal/home/needs")
    def needs(request: Request):
        m = _choice(request)["member"]
        if "empty" in _choice(request)["flags"]:
            return {"items": [], "unreadTotal": None, "unavailable": []}
        items = []
        if m["mentor"]:
            items += [
                {"kind": "overdue", "tone": "red", "chip": "Overdue", "name": f"Client {n}",
                 "reason": "The session on Dec 1 was never marked held or missed.",
                 "url": "/mentorsessions/record/e1?tab=sessions", "target": "cbm-rec-mentorsessions-e1",
                 "urgent": n == 1}
                for n in range(1, 6)
            ]
            items.append({"kind": "notes", "tone": "amber", "chip": "Notes", "name": "Riverside Bakery",
                          "reason": "The session on Dec 5 has no notes.", "url": "/mentorsessions/record/e1",
                          "target": "cbm-rec-mentorsessions-e1", "urgent": False})
        items.append({"kind": "report", "tone": "navy", "chip": "Report", "name": "Your report was answered",
                      "reason": "The page is slow to open — fixed in the next release.",
                      "url": "/reporting/reports/", "target": "cbm-reporting", "urgent": False,
                      "dismiss": "report:1"})
        if not m["mentor"] or m["isAdmin"]:
            items += [
                {"kind": "staff", "tone": "purple", "chip": "Queue", "name": "Submission Admin",
                 "reason": "4 submissions are waiting.", "url": "/ops/", "target": "cbm-ops", "urgent": False},
                {"kind": "staff", "tone": "purple", "chip": "Queue", "name": "Event Administration",
                 "reason": "2 registrations to confirm.", "url": "/events/", "target": "cbm-events",
                 "urgent": False},
            ]
        items.append({"kind": "course", "tone": "amber", "chip": "Course", "name": "Writing email templates",
                      "reason": "Not started.", "url": "/courses/", "target": "cbm-courses", "urgent": False})
        return {"items": items, "unreadTotal": 3 if m["mentor"] else None, "unavailable": []}

    @app.post("/reporting/api/reminders/dismiss")
    def dismiss():
        return {"ok": True}

    @app.get("/api/portal/home/chapter")
    def chapter(request: Request):
        m = _choice(request)["member"]
        return {"year": datetime.now().year,
                "chapter": {"clients": 184, "sessions": 1260, "hours": 1433},
                "own": {"clients": 7, "sessions": 41, "hours": 52} if m["mentor"] else None,
                "asks": [{"name": "Spring postcard follow-up calls", "reason": "38 calls left; your team is asked.",
                          "url": "/campaigns/#calls", "target": "cbm-campaigns"}],
                "unavailable": []}

    def _news(n: int, importance: str, title: str) -> dict:
        return {"id": f"n{n}", "title": title, "summary": "A short summary of the item.",
                "body": "<p>The full text of the item, as the publisher wrote it.</p>",
                "importance": importance, "publishAt": _stamp(days=-n), "state": "Published"}

    @app.get("/api/portal/home/news")
    def news(request: Request):
        ack = "ack" in _choice(request)["flags"]
        if "empty" in _choice(request)["flags"]:
            return {"available": True, "items": [], "blocksHiding": False}
        items = [_news(1, "Pinned", "Annual meeting moved to the library"),
                 _news(2, "Normal", "New mentors joined in November")]
        if ack:
            items.insert(0, _news(0, "Must acknowledge", "Updated code of conduct"))
        return {"available": True, "items": items, "blocksHiding": ack}

    @app.get("/api/portal/home/news/past")
    def past_news():
        return {"available": True, "items": [_news(9, "Normal", "October's volunteer picnic")]}

    @app.post("/api/portal/home/news/{item}/{action}")
    def news_act(item: str, action: str):
        return {"ok": True}

    @app.get("/api/portal/events")
    def events(request: Request):
        if "empty" in _choice(request)["flags"]:
            return {"windowDays": 30, "events": []}
        def event(n, title, days, hour, word, audience, registration=None):
            when = datetime.now() + timedelta(days=days)
            return {"id": f"ev{n}", "topic": title, "date": when.strftime("%Y-%m-%d"),
                    "day": when.strftime("%d"), "monthShort": when.strftime("%b"), "time": word,
                    "startsAtUtc": _iso(days, hour), "audience": audience, "canRegister": True,
                    "myRegistration": registration, "teamLimited": False}

        return {"windowDays": 30, "events": [
            event(2, "Mentor round table", 3, 12, "12:00 PM", "Internal", {"id": "g1", "status": "Registered"}),
            event(1, "Marketing on a small budget", 5, 18, "6:00 PM", "Public"),
            event(3, "New mentor orientation", 9, 9, "9:00 AM", "Internal"),
            event(4, "Annual meeting", 16, 17, "5:00 PM", "Internal", {"id": "g2", "status": "Waitlisted"}),
            event(5, "Pricing for small shops", 23, 18, "6:00 PM", "Public"),
        ]}

    @app.get("/analytics/api/portal")
    def analytics(request: Request):
        if not _choice(request)["member"]["analytics"]:
            return {"available": False, "panels": []}
        return {"available": True, "crmUrl": "", "panels": [
            {"title": "Active clients", "width": 4, "viz": "stat",
             "result": {"shape": "scalar", "data": {"value": 184}, "cached": False}},
            {"title": "Sessions this month", "width": 4, "viz": "stat",
             "result": {"shape": "scalar", "data": {"value": 96}, "cached": False}},
        ]}

    @app.get("/api/portal/attention")
    def attention():
        return {"items": [{"url": "/ops/", "count": 4, "label": "Open submissions", "kind": None}]}

    @app.get("/myemail/api/unread-count")
    def unread():
        return {"total": 3}

    @app.get("/api/portal/drafts")
    def drafts():
        return {"drafts": []}

    @app.get("/reporting/api/state")
    def reporting_state():
        return {"reports": True, "detail": False, "myReports": True}

    @app.get("/api/help/state")
    def help_state():
        return {"available": False, "words": "The help assistant is not part of this local copy."}

    @app.post("/api/portal/logout")
    def logout():
        return {"ok": True}

    @app.post("/api/client-errors")
    def client_errors():
        return {"ok": True}

    # --- My Settings -------------------------------------------------------------
    @app.get("/mysettings/api/me")
    def settings_me(request: Request):
        c = _choice(request)
        m = c["member"]
        if "settings-off" in c["flags"]:
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        return {
            "user": {"id": m["userName"], "name": m["name"], "userName": m["userName"], "isAdmin": m["isAdmin"]},
            "access": {"teams": m["teams"],
                       "apps": [{"title": a["title"], "url": a["url"], "target": a["target"]} for a in m["apps"]],
                       "directories": [d["title"] for d in m["directories"]]},
            "sections": {"preferencesSaved": True, "homePage": True, "newsDigest": True,
                         "trainingReminders": True},
            "homePanels": m["sections"],
        }

    @app.get("/mysettings/api/password/rules")
    def password_rules():
        return {"known": True, "rules": ["at least 8 characters"]}

    @app.get("/mysettings/api/details")
    def details():
        return {"mode": "mentor", "link": "/mentorprofile/",
                "message": "Your name, phone and photo are kept in My Mentor Profile."}

    @app.get("/api/courses/mine")
    def courses_mine():
        return {"courses": []}

    # --- the real files ------------------------------------------------------------
    app.mount("/shared", StaticFiles(directory=str(ROOT / "frontend/shared")), name="shared")
    app.mount("/portal", StaticFiles(directory=str(ROOT / "portal/frontend")), name="portal")
    app.mount("/mysettings", StaticFiles(directory=str(ROOT / "mysettings/frontend")), name="mysettings")

    @app.middleware("http")
    async def fresh(request: Request, call_next):
        resp = await call_next(request)
        resp.headers["Cache-Control"] = "no-store"
        if resp.status_code == 404 and "/api/" in request.url.path:
            print(f"  (no canned answer for {request.method} {request.url.path})", flush=True)
        return resp

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    base = f"http://localhost:{args.port}"
    print("The home page, as three canned members:")
    for who in MEMBERS:
        print(f"  {base}/?as={who}")
    print("My Settings (its Home page panel), as the mentor:")
    print(f"  {base}/mysettings/?as=mentor")
    print("Extras on a home page link: &settings=off  &header=off  &training=1  &ack=1  &empty=1")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
