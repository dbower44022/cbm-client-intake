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

It prints its links. Four canned members, chosen by ``?as=``:

- ``admin``      an administrator with every application: Chapter Analytics
                 with every panel, the table of unassigned engagements included
- ``mentor``     a mentor: My Analytics (their own figures, with last year's
                 same period) and Chapter Analytics without the table or the
                 way into the application
- ``marketing``  marketing staff on the Analytics team: Chapter Analytics and
                 Open Analytics, no My Analytics
- ``member``     a member of the mentor team with no mentor profile: My
                 Analytics leaves the page

Extra choices, added to a home page link:

- ``&settings=off``  My Settings switched off (the Hidden panels drop-down)
- ``&header=off``    the shared header switched off (the page's older menu)
- ``&training=1``    a training sign-in (the amber avatar)
- ``&noopen=1``      the CRM cannot record an opening yet (#172): as before
- ``&openfails=1``   an opening is refused: the item is marked Unread again
- ``&ack=1``         a Chapter News item that must be confirmed (Hide refuses)
- ``&empty=1``       nothing to show in any panel, an empty week in My Events
                     included (each takes one line)
- ``&analytics=off`` Analytics switched off: the earlier At the chapter panel
                     stands in for both analytics panels (the fallback)
- ``&rules=1``      Reminders by rules (HOME_REMINDER_RULES, #164): the rows
                     are worded by ``portal/needs.py`` itself and every one can
                     be dismissed; ``&reset=1`` brings them back
- ``&nodb=1``        with rules: an application with no database
- ``&grown=1``       with rules: a staff queue that grew since the page opened
- ``&unread=1``      with rules: the dismissed reminders could not be read
- ``&minefail=1``    the My Analytics read fails (its line and Try again)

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
#: My Profile: every member's own page, in the menu under their name and
#: never among the applications (prds/my-profile-plan.md, MP7). The page
#: itself is served by ``scripts/dev/my_profile_preview.py``.
MY_PROFILE = _app("My Profile", "/mentorprofile/", "cbm-mentorprofile")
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
            OPS, EVENTS, CAMPAIGNS, CM,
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
        "sections": ["news", "today", "needs", "clients", "mine", "events", "pages", "analytics"],
        # An administrator passes every team gate, but has no mentor profile.
        "mentor": True, "profile": False, "analytics": True, "manager": True, "assigns": True,
    },
    "mentor": {
        "name": "Joe Mentor", "userName": "joe", "email": "joe@example.com",
        "isAdmin": False, "teams": ["Mentor Team"],
        "apps": [CM, EMAIL, AMBASSADOR, CALLS, CENTRAL_HANDOFF, REPORTS],
        "directories": DIRECTORIES,
        "sections": ["news", "today", "needs", "clients", "mine", "events", "pages", "analytics"],
        "mentor": True, "profile": True, "analytics": False, "manager": False, "assigns": False,
    },
    "marketing": {
        "name": "Mark Marketing-Longername", "userName": "mark", "email": "mark@example.com",
        "isAdmin": False, "teams": ["Marketing Admin Team", "Analytics Admin Team"],
        "apps": [OPS, EVENTS, CAMPAIGNS, ANALYTICS, REVIEW, NEWS, CENTRAL_HANDOFF, REPORTS],
        "directories": [],
        "sections": ["news", "today", "needs", "events", "pages", "analytics"],
        "mentor": False, "profile": False, "analytics": True, "manager": True, "assigns": False,
    },
    "member": {
        "name": "Morgan Member", "userName": "morgan", "email": "morgan@example.com",
        "isAdmin": False, "teams": ["Mentor Team"],
        "apps": [EMAIL, AMBASSADOR, REPORTS],
        "directories": DIRECTORIES,
        "sections": ["news", "today", "needs", "clients", "mine", "events", "pages", "analytics"],
        "mentor": False, "profile": False, "analytics": False, "manager": False, "assigns": False,
    },
}


def _sections(member: dict, flags: set[str]) -> list[str]:
    """The member's panels, by the server's own rule (``_home_sections``):
    with Analytics off, At the chapter stands in for both analytics panels."""
    if "analytics-off" not in flags:
        return member["sections"]
    out = [k for k in member["sections"] if k not in ("mine", "analytics")]
    out.insert(out.index("events"), "chapter")
    return out


def _stat(key: str, title: str, value: int, unit: str, *, width: int = 3, earlier: int | None = None,
          ranged: bool = False, cached: bool = False) -> dict:
    """One figure as the engine answers it; ``earlier`` adds last year's same
    period, as the analytics upgrade does for a figure that follows the range."""
    panel = {"key": key, "title": title, "viz": "stat", "width": width, "config": {},
             "result": {"shape": "scalar", "data": {"value": value, "prior": None, "unit": unit,
                                                    "format": "number"},
                        "computedAt": datetime.now(timezone.utc).isoformat(), "cached": cached,
                        "error": None}}
    if earlier is not None:
        year = datetime.now().year
        today = datetime.now().strftime("%b %-d")
        diff = value - earlier
        panel["comparison"] = {
            "available": True, "mode": "year", "modeLabel": "Same period last year",
            "label": f"Compared with Jan 1 to {today}, {year - 1}",
            "currentSpan": f"Jan 1 to {today}, {year}", "earlierSpan": f"Jan 1 to {today}, {year - 1}",
            "partial": True, "fullTotal": round(earlier * 1.04), "fullSpan": f"Jan 1 to Dec 31, {year - 1}",
            "summary": {"current": value, "earlier": earlier, "diff": diff,
                        "pct": round(100.0 * diff / earlier, 1) if earlier else None}}
    elif not ranged:
        panel["comparison"] = {"available": False, "reason": "This figure does not follow the date range, "
                               "so it has no earlier period to compare with."}
    return panel


def _my_analytics() -> list[dict]:
    """The starter My home page dashboard (``analytics/home.py``)."""
    return [
        _stat("current_clients", "Current clients", 7, "clients"),
        _stat("clients_year", "Clients this year", 11, "clients", earlier=9),
        _stat("sessions_year", "Sessions held this year", 41, "sessions", earlier=36),
        _stat("hours_year", "Hours mentored this year", 52, "hours", earlier=55),
        _stat("clients_all", "Total clients served", 38, "clients"),
        _stat("hours_all", "Hours mentored, all time", 214, "hours"),
        _stat("no_recent", "Clients with no session in the last 30 days", 2, "clients"),
        # A two-field table: on the home page a plain list (ruling GS12).
        {"key": "my_sessions_by_kind", "title": "My sessions by client and kind", "viz": "table", "width": 6,
         "config": {},
         "result": {"shape": "matrix", "data": {"format": "number", "columns": ["In person", "Video", "Phone"], "rows": [
             {"label": label, "values": values, "total": sum(values)} for label, values in [
                 ("Harbor Street Coffee", [4, 7, 1]), ("Tidewater Framing", [0, 9, 2]),
                 ("Juniper Bookkeeping", [3, 3, 0]), ("Riverside Bakery", [6, 1, 1])]]},
             "computedAt": datetime.now(timezone.utc).isoformat(), "cached": False, "error": None}},
    ]


def _chapter_analytics(member: dict) -> list[dict]:
    """The starter Chapter Analytics page (``analytics/dashboard.py``), as
    this member sees it: counts and charts for everyone, the one table of
    engagements by name only for the team that assigns mentors."""
    now = datetime.now()
    months = []
    for back in range(11, -1, -1):
        y, m = now.year, now.month - back
        while m < 1:
            y, m = y - 1, m + 12
        if y == now.year:
            months.append((y, m))
    counts = [9, 12, 8, 14, 11, 16, 13, 10, 15, 12, 17, 6]
    points = [{"bucket": f"{y:04d}-{m:02d}", "label": datetime(y, m, 1).strftime("%b %Y"),
               "value": counts[m - 1]} for y, m in months]
    panels = [
        _stat("chapter_clients", "Clients served this year", 184, "clients", width=4, ranged=True, cached=True),
        _stat("chapter_sessions", "Sessions held this year", 1260, "sessions", width=4, ranged=True, cached=True),
        _stat("chapter_hours", "Hours mentored this year", 1433, "hours", width=4, ranged=True, cached=True),
        _stat("active_mentors", "Total Active Mentors", 62, "mentors", ranged=True),
        _stat("active_engagements", "Active Client Engagements", 97, "engagements", ranged=True),
        {"key": "engagements_per_month", "title": "New client engagements per month", "viz": "line",
         "width": 6, "config": {},
         "result": {"shape": "series", "data": {"points": points, "unit": None, "format": "number"},
                    "computedAt": datetime.now(timezone.utc).isoformat(), "cached": True, "error": None}},
        {"key": "engagements_by_status", "title": "Engagements by status", "viz": "bar", "width": 6,
         "config": {},
         "result": {"shape": "breakdown", "format": "number", "data": {"format": "number", "items": [
             {"label": "Active", "value": 71}, {"label": "Completed", "value": 58},
             {"label": "Assigned", "value": 14}, {"label": "On-Hold", "value": 8},
             {"label": "Submitted", "value": 5}, {"label": "Pending Acceptance", "value": 4}]},
             "computedAt": datetime.now(timezone.utc).isoformat(), "cached": True, "error": None}},
    ]
    # A ranked list: on the home page a plain list (ruling GS12).
    panels.append({
        "key": "partner_referrals", "title": "Partners by referrals this year", "viz": "rank", "width": 6,
        "config": {},
        "result": {"shape": "breakdown", "data": {"format": "number", "items": [
            {"label": "Lakeshore Community Bank", "value": 23}, {"label": "Riverside Library", "value": 17},
            {"label": "Northside Chamber of Commerce", "value": 17}, {"label": "City Economic Development", "value": 9},
            {"label": "Harbor Credit Union", "value": 4}]},
            "computedAt": datetime.now(timezone.utc).isoformat(), "cached": True, "error": None}})
    if member["assigns"]:
        panels.append({
            "key": "oldest_unassigned", "title": "Oldest unassigned engagements", "viz": "table",
            "width": 6, "config": {},
            "result": {"shape": "rows", "data": {
                "columns": [{"key": "name", "label": "Engagement", "link": "record"},
                            {"key": "created", "label": "Created"},
                            {"key": "days", "label": "Days waiting", "align": "right"}],
                "rows": [{"name": n, "created": (now - timedelta(days=d)).strftime("%b %-d, %Y"), "days": d,
                          "entity": "CEngagement", "recordId": f"e{d}", "href": f"/assignments/?engagement=e{d}"}
                         for n, d in (("Harbor Street Coffee — Mentoring", 19), ("Tidewater Framing — Mentoring", 12),
                                      ("Juniper Bookkeeping — Mentoring", 6))]},
                "computedAt": datetime.now(timezone.utc).isoformat(), "cached": True, "error": None}})
    return panels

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


#: Who dismissed what, until the server stops (``&reset=1`` clears one member).
DISMISSED: dict[str, set[str]] = {}
#: What each member did with a news item, by item id (``&reset=1`` forgets it).
NEWS_DONE: dict[str, dict[str, str]] = {}
#: Every opening sent, in order (``GET /dev/news-opens``).
NEWS_OPENS: list[str] = []
_DAY = datetime.now(timezone.utc).replace(microsecond=0)


def _rules_answer(c: dict) -> dict:
    """The Reminders with HOME_REMINDER_RULES on: canned records, worded and
    ordered by the application's own rules."""
    from portal import needs, reminder_rules as rr

    def ago(days: float) -> str:
        return (_DAY - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")

    now, m, rules, items = datetime.now(timezone.utc), c["member"], rr.DEFAULTS, []
    if m["mentor"]:
        def client(cid, name, last, cadence=None, status="Active", assigned=200.0):
            return {"id": cid, "name": name, "status": status, "cadence": cadence,
                    "lastContact": ago(last) if last else None, "assignedDate": ago(assigned)}
        clients = [
            client("e1", "Riverside Bakery", 62, "Monthly"), client("e2", "Lakewood Cycles", 33),
            client("e3", "Northside Print", 90, "Every 6 months"), client("e4", "Harbor Catering", 95, "Monthly"),
            client("e5", "Elm Street Yoga", None, assigned=45), client("e6", "Fern Hill Farm", 15, "Weekly"),
            client("e7", "Old Mill Pottery", None, status="Pending Acceptance", assigned=3),
            client("e8", "Bright Path Tutoring", None, status="Assigned", assigned=2),
        ]
        names = {x["id"]: x["name"] for x in clients}
        items += needs.contact_items(clients, now, rules.contact["client"])
        items += needs.new_items(clients, now, rules.days["new"])
        items += needs.overdue_items(
            [{"id": f"s{n}", "recordId": "e1", "name": f"Monthly check-in {n}", "status": "Scheduled",
              "dateStart": ago(5 + n)} for n in range(1, 6)],
            {"e1": {"name": "Riverside Bakery", "slug": "mentorsessions"}}, now)
        items += needs.session_items(
            [{"id": "s9", "engagementId": "e2", "name": "Pricing review", "status": "Completed",
              "dateStart": ago(6)}], names, now, summary_field=None, summaries=False)
        items += needs.feedback_items([{"id": "f1", "engagementId": "e3", "contactName": "Dana Ruiz",
                                        "surveyKey": "mentoring-feedback", "submittedAt": ago(2)}], names, now)
        items += needs.call_items([{"id": "c1", "name": "Spring postcard follow-up calls",
                                    "reason": "38 calls to make", "calls": 38, "url": "/campaigns/#calls",
                                    "target": "cbm-campaigns"}])
    if m["manager"]:
        def managed(rid, name, last, cadence=None):
            return {"id": rid, "name": name, "status": "Active", "cadence": cadence,
                    "lastContact": ago(last)[:10] if last else None, "startedDate": ago(400)[:10],
                    "createdAt": ago(90)}
        items += needs.contact_items([managed("p1", "County Library", 200, "Quarterly"),
                                      managed("p2", "Lakeshore Chamber", None)], now, rules.contact["partner"], "partner")
        items += needs.contact_items([{**managed("f1", "First Harbor Bank", 63, "Monthly"), "startedDate": None},
                                      {**managed("f2", "Harrow Family Trust", None), "startedDate": None}],
                                     now, rules.contact["funder"], "funder")
    items += needs.report_items([
        {"kind": "reportq", "key": "q:r1", "name": "The calendar shows the wrong day", "reason":
         "We need your answer: which browser do you use?", "url": "/reporting/reports/", "target": "cbm-reporting"},
        {"kind": "report", "key": "m:r2", "name": "The page is slow to open", "reason":
         "Your report was answered.", "url": "/reporting/reports/", "target": "cbm-reporting"}])
    if not m["mentor"] or m["isAdmin"]:
        items += needs.declined_items([{"id": "e9", "name": "Cedar Point Books", "mentorName": "Pat Lee",
                                        "declinedAt": ago(3), "declineId": "d1"}], now)
        items += needs.staff_items([
            {"queue": "mentors", "url": "/mentoradmin/", "label": "New mentor applications", "count": 4},
            {"queue": "ops", "url": "/ops/", "label": "Open submissions", "count": 12},
            {"queue": "partners", "url": "/partnersessions/", "label": "New partner applications", "count": 1}])
    items += needs.course_items([{"id": "email-templates", "title": "Writing email templates", "minutes": 20,
                                  "url": "/courses/email-templates", "revision": "2.1", "reminder": {}}])
    gone = set() if "unread" in c["flags"] else DISMISSED.get(c["as"], set())
    return {"items": needs.ordered(needs.dismissible(i for i in items if i["key"] not in gone)),
            "unreadTotal": 3 if m["mentor"] else None, "unavailable": [],
            "dismissalsUnread": "unread" in c["flags"]}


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
            if q.get("analytics") == "off":
                flags.append("analytics-off")
            if q.get("minefail"):
                flags.append("minefail")
            for extra in ("rules", "nodb", "grown", "unread", "noopen", "openfails"):
                if q.get(extra) == "1":
                    flags.append(extra)
            if q.get("reset") == "1":
                DISMISSED.pop(who, None)
                NEWS_DONE.pop(who, None)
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
            "directories": m["directories"], "apps": m["apps"], "myProfile": MY_PROFILE,
            "docsUrl": "https://docs.example.com/",
            "analyticsEnabled": "analytics-off" not in c["flags"], "eventsCalendar": True,
            "forms": [{"title": "Workshops and Webinars", "url": "/webinars/"},
                      {"title": "Request a Mentor", "url": "/client-intake/"},
                      {"title": "Become a Mentor", "url": "/volunteer/"},
                      {"title": "Request Information", "url": "/info-request/"}],
            "homeV2": True,
            "home": {"firstName": m["name"].split()[0], "sections": _sections(m, c["flags"]),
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
                          "myProfile": MY_PROFILE["url"],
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
        if "rules" in _choice(request)["flags"]:
            return _rules_answer(_choice(request))
        items = []
        if m["mentor"]:
            items += [
                {"kind": "overdue", "tone": "red", "chip": "Overdue", "name": f"Client {n}",
                 "reason": f"Session of Dec {n}: still marked Scheduled",
                 "url": "/mentorsessions/record/e1?tab=sessions", "target": "cbm-rec-mentorsessions-e1",
                 "urgent": n == 1}
                for n in range(1, 6)
            ]
            items.append({"kind": "notes", "tone": "amber", "chip": "Notes", "name": "Riverside Bakery",
                          "reason": "Session of Dec 5: no notes yet", "url": "/mentorsessions/record/e1",
                          "target": "cbm-rec-mentorsessions-e1", "urgent": False})
        if m["mentor"] or m["teams"] == ["Mentor Team"]:
            # The call campaigns that name the member's team (was "Where
            # you're needed" on At the chapter).
            items.append({"kind": "calls", "tone": "navy", "chip": "Calls",
                          "name": "Spring postcard follow-up calls", "reason": "38 calls to make",
                          "url": "/campaigns/#calls", "target": "cbm-campaigns", "urgent": False})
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

    @app.post("/api/portal/home/reminders/dismiss")
    async def dismiss_by_rules(request: Request):
        c = _choice(request)
        body = await request.json()
        if "nodb" in c["flags"]:
            from portal.router import _NO_DATABASE

            return JSONResponse({"detail": _NO_DATABASE}, status_code=503)
        if "grown" in c["flags"] and body.get("count") == 4:
            return {"dismissed": None, "count": 5, "reason": "5 waiting"}
        DISMISSED.setdefault(c["as"], set()).add(body["key"])
        return {"dismissed": body["key"]}

    @app.post("/reporting/api/reminders/dismiss")
    def dismiss():
        return {"ok": True}

    @app.get("/api/portal/home/chapter")
    def chapter(request: Request):
        m = _choice(request)["member"]
        return {"year": datetime.now().year,
                "chapter": {"clients": 184, "sessions": 1260, "hours": 1433},
                "own": {"clients": 7, "sessions": 41, "hours": 52} if m["profile"] else None,
                # Always null since 12-13-26: the call campaigns are Reminders.
                "asks": None,
                "unavailable": []}

    @app.get("/api/portal/home/mine")
    def mine(request: Request):
        c = _choice(request)
        if "analytics-off" in c["flags"]:
            return {"available": False, "reason": "off"}
        if "minefail" in c["flags"]:
            return {"available": False, "reason": "error"}
        if not c["member"]["profile"]:
            return {"available": False, "reason": "no-profile"}
        return {"available": True, "heading": "My Analytics",
                "page": {"key": "my-home", "title": "My Analytics", "scope": "MyHomePage",
                         "subtitle": "Your own mentoring figures.", "defaultRange": "ytd"},
                "panels": _my_analytics()}

    def _news(n: int, importance: str, title: str) -> dict:
        return {"id": f"n{n}", "title": title, "summary": "A short summary of the item.",
                "body": "<p>The full text of the item, as the publisher wrote it.</p>",
                "importance": importance, "publishAt": _stamp(days=-n), "state": "Unread"}

    def _live_news(request: Request) -> list[dict]:
        """The live items, each with how it stands for this member."""
        items = [_news(1, "Pinned", "Annual meeting moved to the library"),
                 _news(2, "Normal", "New mentors joined in November")]
        if "ack" in _choice(request)["flags"]:
            items.insert(0, _news(0, "Must acknowledge", "Updated code of conduct"))
        done = NEWS_DONE.get(_choice(request)["as"], {})
        return [{**i, "state": done.get(i["id"], "Unread"),
                 "onHome": done.get(i["id"], "Opened") == "Opened"} for i in items]

    @app.get("/api/portal/home/news")
    def news(request: Request):
        if "empty" in _choice(request)["flags"]:
            return {"available": True, "items": [], "blocksHiding": False}
        items = [i for i in _live_news(request) if i["state"] in ("Unread", "Opened")]
        return {"available": True, "items": items,
                "recordsOpening": "noopen" not in _choice(request)["flags"],
                "blocksHiding": any(i["importance"] == "Must acknowledge" for i in items)}

    @app.get("/dev/news-opens")
    def news_opens():
        return NEWS_OPENS

    @app.get("/api/portal/home/news/past")
    def past_news(request: Request):
        old = {**_news(9, "Normal", "October's volunteer picnic"), "state": "Dismissed"}
        return {"available": True, "items": [*_live_news(request), old]}

    @app.post("/api/portal/home/news/{item}/{action}")
    def news_act(item: str, action: str, request: Request):
        done = NEWS_DONE.setdefault(_choice(request)["as"], {})
        if action == "open":
            NEWS_OPENS.append(item)
            if "openfails" in _choice(request)["flags"]:
                return {"id": item, "recorded": False}
            done.setdefault(item, "Opened")
            return {"id": item, "recorded": True}
        done[item] = "Acknowledged" if action == "acknowledge" else "Dismissed"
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
        # Every signed-in member sees Chapter Analytics (ruling R4); only a
        # member who can open the application is offered the way in.
        m = _choice(request)["member"]
        return {"available": True, "crmUrl": "", "heading": "Chapter Analytics",
                "canOpen": bool(m["analytics"] or m["isAdmin"]), "panels": _chapter_analytics(m)}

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
            "homePanels": _sections(m, c["flags"]),
        }

    @app.get("/mysettings/api/password/rules")
    def password_rules():
        return {"known": True, "rules": ["at least 8 characters"]}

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
    print("The home page, as four canned members:")
    for who in MEMBERS:
        print(f"  {base}/?as={who}")
    print("My Settings (its Home page panel), as the mentor:")
    print(f"  {base}/mysettings/?as=mentor")
    print("Analytics switched off (the earlier At the chapter panel), as the mentor:")
    print(f"  {base}/?as=mentor&analytics=off")
    print("Extras on a home page link: &settings=off  &header=off  &training=1  &ack=1  &empty=1")
    print("  &analytics=off  &minefail=1  &rules=1 (with &reset=1, &nodb=1, &grown=1 or &unread=1)")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
