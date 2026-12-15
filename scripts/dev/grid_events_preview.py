"""A local copy of Event Administration's grids on the grid standard, for reviewing.

Serves the real ``events/frontend`` and ``frontend/shared`` files, rendered by
``core.branding.render_page``, and answers the page's API calls with canned
data. No CRM, no database, no sign-in: nothing here touches a live system.

The grids (``prds/grid-standard-plan.md`` § 6, Event Administration):

- The events list: about 60 events, most shown, some hidden, three waiting
  for review (a recording link with the website tick off). One filter, Show.
  ``?review=0`` on the page's link serves a list with nothing to review.
- Registrants, on an event: the search and one filter, Status.
- An event's Campaigns: no filter; the count, Refresh and Options.
- Reports: attendee-to-client conversion, with one filter, Period, a list of
  steps. This server filters by ``start`` and ``end`` as the real one does.

A member's filters, sort and column widths are kept in memory until the
server stops, so they survive a reload, as the real preferences do.

Start it (from the repository root)::

    uv run python scripts/dev/grid_events_preview.py

It prints its links; ``/preview`` lists them too. Choices on any page link:

- ``?ui=off``    every UI switch off, as Cleveland's production has them
- ``?ui=on``     every UI switch on again (the default)
- ``?fresh=1``   forget the remembered filters, sort and widths first
- ``?review=0``  no event needs review (``?review=1`` puts them back)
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
from fastapi.responses import HTMLResponse, RedirectResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from core.branding import render_page  # noqa: E402
from core.config import Settings  # noqa: E402

PORT = 9063
FILES = ROOT
PREFS: dict[str, object] = {}
STATE = {"review": True}

TITLES = ["Pricing for Profit", "Reading Your Financial Statements", "Marketing on a Small Budget",
          "Hiring Your First Employee", "Selling to Government", "Cash Flow Basics", "Writing a Business Plan",
          "Protecting Your Brand", "Getting Found Online", "Succession Planning", "Exporting 101",
          "Bookkeeping Without Tears", "Negotiating a Lease", "Social Media That Sells", "Franchising: Is It for You?"]
TOPICS = ["Finance", "Marketing", "Operations", "Human resources", "Legal", "Technology"]
FIRST = ["Alice", "Bob", "Chandra", "Dwight", "Evelyn", "Farid", "Grace", "Hector", "Imani", "Jonas", "Keiko",
         "Luis", "Maya", "Noel", "Odessa", "Priya", "Quentin", "Rosa", "Stefan", "Tamara", "Uma", "Victor"]
LAST = ["Moreno", "Castellano", "Iyer", "Okafor", "Park", "Haddad", "Novak", "Reyes", "Baptiste", "Lindqvist",
        "Tanaka", "Ortega", "Feldman", "Abara", "Whitlock", "Desai"]
REG_STATUSES = ["Registered", "Registered", "Registered", "Attended", "Attended", "Attended", "No-Show",
                "Waitlisted", "Cancelled"]
SOURCES = ["Online", "Online", "Online", "Staff", "Walk-In", "Import"]


def _settings(ui: bool) -> Settings:
    if not ui:
        return Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM")
    return Settings(organization_name="Riverside Business Mentors", organization_abbreviation="RBM",
                    ui_look=True, ui_popups=True, ui_header=True, ui_grids=True)


def _events() -> list[dict]:
    rng = random.Random(7)
    now = datetime.now(timezone.utc)
    out = []
    for n in range(60):
        days = rng.randint(-700, 120)
        when = (now + timedelta(days=days)).replace(hour=rng.choice([15, 17, 22]), minute=0, second=0, microsecond=0)
        past = days < 0
        hidden = n % 9 == 4
        review = n in (3, 17, 31) and STATE["review"]
        registered = rng.randint(4, 80)
        attended = rng.randint(1, registered) if past else None
        title = TITLES[n % len(TITLES)] + ("" if n < len(TITLES) else f" ({n // len(TITLES) + 1})")
        shown = not hidden and not review
        out.append({
            "id": f"ev{n:03d}", "topic": title, "summary": "A practical session for owners of small businesses.",
            "category": TOPICS[n % len(TOPICS)], "categories": [TOPICS[n % len(TOPICS)]] + ([TOPICS[(n + 2) % len(TOPICS)]] if n % 4 == 0 else []),
            "status": "Held" if past else "Planned", "format": ["Virtual", "In-Person", "Hybrid"][n % 3],
            "location": "Riverside Library" if n % 3 else "",
            "date": when.strftime("%Y-%m-%d"), "monthShort": when.strftime("%b"), "day": str(when.day),
            "time": when.strftime("%-I:%M %p"), "startsAtUtc": when.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "publishToWebsite": shown,
            "state": {"key": "hidden" if not shown else "public", "label": "Hidden" if not shown else ("Internal" if n % 7 == 0 else "Public")},
            "recordingUrl": "https://youtu.be/example" if (review or (shown and past and n % 2 == 0)) else "",
            "summary_counts": {"registered": registered, "attended": attended,
                               "showRate": (attended / registered) if attended is not None else None},
        })
    return out


def _registrations(event_id: str) -> list[dict]:
    seed = int(event_id[2:] or 0)
    rng = random.Random(100 + seed)
    count = 0 if seed % 10 == 9 else rng.randint(12, 70)
    rows = []
    for n in range(count):
        first, last = rng.choice(FIRST), rng.choice(LAST)
        status = rng.choice(REG_STATUSES)
        rows.append({
            "id": f"{event_id}r{n:03d}", "firstName": first, "lastName": last,
            "email": f"{first}.{last}{n}@example.com".lower(), "attendanceStatus": status,
            "registrationSource": rng.choice(SOURCES),
            "minutesAttended": rng.randint(20, 90) if status == "Attended" else None,
            "confirmationSentAt": "2026-11-02 15:04:00" if n % 3 else None,
            "followUpsSent": (["Reminder"] if n % 2 else []) + (["Recording Available"] if status == "Attended" and n % 4 == 0 else []),
        })
    return rows


def _conversions() -> list[dict]:
    rng = random.Random(21)
    now = datetime.now(timezone.utc)
    rows = []
    for n in range(46):
        first = now - timedelta(days=rng.randint(3, 800))
        became = first + timedelta(days=rng.randint(2, 60))
        rows.append({
            "engagement": f"{rng.choice(LAST)} {rng.choice(['Bakery', 'Consulting', 'Auto Repair', 'Design', 'Landscaping', 'Catering'])}",
            "status": rng.choice(["Active", "Active", "Assigned", "Pending Acceptance", "Closed"]),
            "firstAttendedUtc": first.strftime("%Y-%m-%d %H:%M:%S"),
            "engagementCreatedUtc": became.strftime("%Y-%m-%d %H:%M:%S"),
        })
    return rows


def _in_period(stamp: str, start: str, end: str) -> bool:
    day = stamp[:10]
    return not (start and day < start) and not (end and day > end)


def build() -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/")
    def root():
        return RedirectResponse("/preview")

    @app.get("/preview")
    def preview(request: Request):
        base = str(request.base_url).rstrip("/")
        rows = "".join(f'<li><a href="{url}">{text}</a></li>' for url, text in _links(""))
        return HTMLResponse(
            "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><title>Grid standard: Event Administration</title>"
            "<style>body{font:16px/1.5 system-ui,sans-serif;margin:2rem;color:#111827}"
            "li{margin:.3rem 0}code{background:#eef3f9;padding:1px 4px;border-radius:4px}</style></head><body>"
            "<h1>The grid standard: Event Administration</h1>"
            f"<ul>{rows}</ul>"
            "<p>Click an event for its <strong>Registrants</strong> and <strong>Campaigns</strong> tabs; "
            "<strong>Reports</strong> opens the attendee-to-client conversion grid.</p>"
            "<p>Add <code>?ui=off</code> to a link to see the page with every UI switch off, as production has "
            "them; <code>?ui=on</code> turns them on again. Add <code>?fresh=1</code> to forget the remembered "
            "filters, sort and column widths.</p>"
            f"<p>This copy is served from <code>{base}</code> with canned data. Nothing here reaches a live system.</p>"
            "</body></html>")

    @app.get("/healthz")
    def healthz():
        return {"version": "preview", "environment": "dev", "releaseTag": None}

    @app.get("/api/portal/me")
    def me():
        return {"name": "Pat Rivera", "userName": "pat.admin", "email": "pat.rivera@example.com",
                "isAdmin": True, "teams": ["Marketing Admin Team"], "training": False,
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

    # --- Event Administration ---------------------------------------------------------
    @app.get("/events/")
    def events_page(request: Request):
        q = request.query_params
        ui = (q.get("ui") or request.cookies.get("gridevents_ui") or "on") != "off"
        if q.get("fresh"):
            PREFS.clear()
        if q.get("review") in ("0", "1"):
            STATE["review"] = q.get("review") == "1"
        html = render_page((FILES / "events/frontend/index.html").read_text(encoding="utf-8"), _settings(ui))
        resp = HTMLResponse(html, headers={"Cache-Control": "no-store"})
        resp.set_cookie("gridevents_ui", "on" if ui else "off", path="/")
        return resp

    @app.get("/events/api/session")
    def session():
        return {"userName": "pat.admin", "name": "Pat Rivera", "websiteLive": True, "promote": True,
                "historyEnabled": False, "feedbackEnabled": False, "cancelEnabled": False}

    @app.get("/events/api/fields")
    def fields():
        return {"fields": [], "links": [], "presenters": {"enabled": False, "available": False},
                "options": {}, "optionLabels": {}, "hosting": None, "chapterKey": "rbm"}

    @app.get("/events/api/events")
    def events():
        return {"events": _events()}

    @app.get("/events/api/followups")
    def followups():
        return {"kinds": [], "enabled": False}

    @app.get("/events/api/reports/program")
    def program(start: str = "", end: str = ""):
        held = [e for e in _events() if e["status"] == "Held" and _in_period(e["date"], start, end)]
        attendances = sum(e["summary_counts"]["attended"] or 0 for e in held)
        unique = int(attendances * 0.8)
        return {"eventsHeld": len(held), "uniqueAttendees": unique, "totalAttendances": attendances,
                "repeatAttendees": int(unique * 0.2), "repeatRate": 0.2 if unique else None}

    @app.get("/events/api/reports/conversion")
    def conversion(start: str = "", end: str = ""):
        rows = [r for r in _conversions() if _in_period(r["firstAttendedUtc"], start, end)]
        attendees = len(rows) * 6
        return {"attendees": attendees, "converted": len(rows),
                "conversionRate": (len(rows) / attendees) if attendees else None, "rows": rows}

    @app.get("/events/api/events/{event_id}/campaigns")
    def campaigns(event_id: str):
        if int(event_id[2:] or 0) % 5 == 1:
            return {"rows": [], "noCampaign": {"registered": 14, "attended": 6}, "creditAvailable": True}
        return {"rows": [
            {"campaignId": "c1", "name": "Autumn workshops email", "channel": "Email", "status": "Sent",
             "reached": 412, "registered": 23, "attended": 11, "linked": True},
            {"campaignId": "c2", "name": "Autumn workshops postcard", "channel": "Postcard", "status": "Sent",
             "reached": 900, "registered": 8, "attended": 5, "linked": True},
            {"campaignId": "c3", "name": "Partner newsletter", "channel": "Email", "status": "Draft",
             "reached": None, "registered": 2, "attended": 0, "linked": False},
        ], "noCampaign": {"registered": 9, "attended": 4}, "creditAvailable": True}

    @app.get("/events/api/events/{event_id}/campaigns/people")
    def campaign_people(event_id: str):
        return {"people": [{"name": "Alice Moreno", "email": "alice.moreno@example.com", "detail": "Attended"},
                           {"name": "Bob Iyer", "email": "bob.iyer@example.com", "detail": "Registered"}]}

    @app.get("/events/api/events/{event_id}/followups")
    def event_followups(event_id: str):
        return {"kinds": []}

    @app.get("/events/api/events/{event_id}")
    def event(event_id: str):
        found = [e for e in _events() if e["id"] == event_id]
        ev = dict(found[0]) if found else {"id": event_id, "topic": "(unknown)"}
        ev["raw"] = {"id": event_id, "status": ev.get("status")}
        ev["visibility"] = {"outsideHost": False}
        regs = _registrations(event_id)
        return {"event": ev, "registrations": regs,
                "counts": {"registered": len(regs), "attended": sum(1 for r in regs if r["attendanceStatus"] == "Attended"),
                           "showRate": None, "waitlisted": sum(1 for r in regs if r["attendanceStatus"] == "Waitlisted"),
                           "seatsRemaining": None}}

    @app.post("/api/client-errors")
    def client_errors():
        return {}

    # --- the real files ------------------------------------------------------------
    app.mount("/shared", StaticFiles(directory=str(FILES / "frontend/shared")), name="shared")
    app.mount("/events", StaticFiles(directory=str(FILES / "events/frontend")), name="events")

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
        (f"{base}/events/?review=1&fresh=1", "The events list, with three events waiting for review (it opens on Needs review)"),
        (f"{base}/events/?review=0&fresh=1", "The events list with nothing to review (it opens on Shown or scheduled)"),
        (f"{base}/events/?event=ev000", "One event: its Registrants (search and Status) and Campaigns tabs"),
        (f"{base}/events/?event=ev009", "An event nobody has registered for"),
        (f"{base}/events/?event=ev001", "An event no campaign promotes (the Campaigns tab)"),
        (f"{base}/events/?ui=off", "The events list with every UI switch off, as production has them"),
        (f"{base}/events/?ui=on&fresh=1", "Switches on again, and everything remembered forgotten"),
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
    print("The grid standard: Event Administration:")
    print(f"  {base}/preview")
    for url, text in _links(base):
        print(f"  {url}   {text}")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
