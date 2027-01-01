"""A local copy of the whole path of #178, for review: the home page's Calendar
Reminders, the session form a row opens, and the switch in My settings
(prds/178-calendar-meetings-without-a-session-plan.md, tasks 2 and 3).

It joins two local copies that already exist: ``home_page_preview.py`` (the
home page and My settings) and ``calendar_entry_preview.py`` (the record pages
over the real session engine). The Calendar rows are chosen, worded and
dismissed by ``portal/calendar_meetings.py`` itself, over one invented Google
Calendar shared by a client, a partner and a funder. Nothing is live: no CRM,
no Google, no database, no sign-in, no email.

Start it (from the repository root)::

    uv run python scripts/dev/calendar_reminders_preview.py --port 9931

``/start`` lists what to look at and puts the sample back.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

PORT = 9931
CALENDAR: dict[str, Any] = {}       # the one calendar, by entry id
DISMISSED: set[str] = set()
MEMBER = {"userId": "u-joe", "userName": "joe", "name": "Joe Mentor", "isAdmin": False,
          "teams": ["Mentor Team", "Partner Management Team", "Sponsor Management Team"]}


def sample(entries: Any) -> dict[str, Any]:
    """Joe Mentor's calendar for the next two weeks."""
    entry, joe = entries._entry, entries.JOE

    def at(day: int, hour: int, minute: int = 0) -> datetime:
        """The day-th working day from today, at a UTC time."""
        ahead = 0
        while day:
            ahead += 1
            day -= (datetime.now(timezone.utc) + timedelta(days=ahead)).weekday() < 5
        return entries._at(ahead, hour, minute)

    rosa = ("Rosa Rivera", "rosa@riversidebakery.example")
    luis = ("Luis Rivera", "luis@riversidebakery.example")
    grace, paul = ("Grace Obi", "grace@lakewoodchamber.example"), ("Paul Nagy", "paul@lakewoodchamber.example")
    marta, dev = ("Marta Lind", "marta@lakewoodchamber.example"), ("Dev Shah", "dev@erieshore.example")
    every = [
        entry("pricing", "Pricing talk", at(1, 15), [rosa, ("Tom Baker", "tom.baker@supplier.example")],
              minutes=45, place=entries.ZOOM),
        entry("chamber", "Autumn programme", at(2, 14), [marta, paul], organizer=marta),
        entry("fund", "Erie Shore Foundation: grant report", at(3, 15), []),
        *({**entry(f"weekly{n}", "Weekly check-in", at(4 + 5 * n, 19), [luis], minutes=30),
           "recurringEventId": "weekly"} for n in range(2)),
        entry("bakery", "Riverside Bakery", at(5, 18, 30), [], minutes=30),
        entry("gracecall", "Call with Grace Obi", at(6, 17), []),
        entry("grant", "Budget questions", at(7, 20), [dev]),
        # None of these gives a row.
        entry("dentist", "Dentist", at(1, 15), [("Front desk", "desk@dentist.example")]),
        {**entry("lunch", "Lunch", at(2, 17), [grace]), "transparency": "transparent"},
        {**entry("declined", "Board dinner", at(3, 22), [grace]),
         "attendees": [{"email": joe, "self": True, "responseStatus": "declined"}, {"email": grace[1]}]},
    ]
    return {e["id"]: e for e in every}


def build() -> Any:
    import calendar_entry_preview as entries
    import home_page_preview as home
    import httpx
    from starlette.responses import HTMLResponse, JSONResponse

    class Shared(entries.World):
        """A record's CRM, with the calendar every application shares."""

        def __init__(self, slug: str, cfg: Any) -> None:
            super().__init__(slug, cfg)
            for eid, event in self.calendar.items():     # the two sessions already tied
                if eid in ("tied", "othertied"):
                    CALENDAR.setdefault(f"{slug}-{eid}", {**event, "id": f"{slug}-{eid}"})
            for (entity, _), row in self.records.items():
                if entity == "CSession":
                    row["googleCalendarEventId"] = f"{slug}-{row['googleCalendarEventId']}"
            self.calendar = CALENDAR

    class Calendar(entries.Calendar):
        async def list_meetings(self, start: str, end: str) -> list[dict[str, Any]]:
            from core.gcalendar import meeting

            await asyncio.sleep(0.8)      # Google takes its time; Reminders does not wait for it
            return [meeting(e) for e in CALENDAR.values()]

    worlds: dict[str, Shared] = {}       # made once; /start fills them afresh
    entries.World = lambda slug, cfg: worlds[slug]
    record_pages = entries.build()
    home_pages = home.build()

    from core.config import get_settings
    from portal import calendar_meetings, needs, reminder_rules
    from sessions import gcal, service
    from sessions.config import MENTOR, PARTNER, SPONSOR

    gcal.CalendarClient = lambda info, mailbox, timeout=20: Calendar(worlds["mentorsessions"], mailbox)
    one_world = service.contacts_system      # the record pages': the application in use
    configs = {c.slug: c for c in (MENTOR, PARTNER, SPONSOR)}
    everyone = False

    class Crm:
        """The three applications' records as one CRM, for the home page."""

        def by(self, test: Any) -> Any:
            return next((w for w in worlds.values() if test(w.cfg)), worlds["mentorsessions"])

        async def metadata(self, key: str) -> Any:
            return await self.by(lambda c: True).metadata(key)

        async def get(self, entity: str, rid: str, select: Any = None) -> dict[str, Any]:
            if entity == "Contact":     # K1-mentorsessions: see list_related
                rid, _, slug = rid.partition("-")
                return await worlds[slug or "mentorsessions"].get(entity, rid)
            return await self.by(lambda c: True).get(entity, rid)

        async def list(self, entity: str, *, where: Any = (), select: str = "", **kw: Any) -> dict[str, Any]:
            if entity != "CSession":
                return await self.by(lambda c: True).list(entity)
            tests = {"equals": lambda a, v: a == v, "in": lambda a, v: a in v, "after": lambda a, v: (a or "") > v,
                     "before": lambda a, v: (a or "9") < v, "isNotNull": lambda a, v: a is not None}
            return {"list": [r for w in worlds.values() for r in (await w.list("CSession"))["list"] if all(
                tests[t["type"]](r.get(t["attribute"]), t.get("value")) for t in where)]}

        async def list_related(self, entity: str, rid: str, link: str, **kw: Any) -> dict[str, Any]:
            if entity == "CMentorProfile":
                w = next((w for w in worlds.values() if w.cfg.manager_owned_link == link), None)
                return {"list": [] if w is None else [{"id": "E1", "name": entries.RECORDS[w.cfg.slug]["name"]}]}
            w = self.by(lambda c: c.parent_entity == entity)
            rows = (await w.list_related(entity, rid, link))["list"]
            return {"list": [{**r, "id": f"{r['id']}-{w.cfg.slug}"} for r in rows]}

    crm = Crm()
    service.contacts_system = lambda: crm if everyone else one_world()

    def reset() -> None:
        CALENDAR.clear()
        CALENDAR.update(sample(entries))
        for slug, cfg in configs.items():
            if slug in worlds:
                worlds[slug].__init__(slug, cfg)
            else:
                worlds[slug] = Shared(slug, cfg)
        DISMISSED.clear()
        home.DISMISSED.clear()
        home.PREFS.clear()
        calendar_meetings.forget()

    async def clients() -> dict[str, Any]:
        return {"records": [{"id": "E1", "status": "Active", "company": entries.RECORDS["mentorsessions"]["name"]}]}

    class Choice:
        async def get_user_preference(self, user_id: str, key: str) -> Any:
            return home.PREFS.get(("mentor", key))

    async def calendar_rows() -> JSONResponse:
        nonlocal everyone
        answer = {"items": [], "after": needs.ranked_before("calendar"), "unavailable": [], "dismissalsUnread": False}
        if not await calendar_meetings.wanted(Choice(), MEMBER["userId"]):
            calendar_meetings.forget()
            return JSONResponse(answer)
        everyone = True
        try:
            items, whole = await calendar_meetings.find(
                get_settings(), MEMBER, crm, datetime.now(timezone.utc), clients)
        finally:
            everyone = False
        answer["items"] = needs.ordered(needs.dismissible(i for i in items if i["key"] not in DISMISSED))
        return JSONResponse({**answer, "unavailable": [] if whole else ["calendar"]})

    async def ask(app: Any, scope: Any, body: bytes) -> httpx.Response:
        url = scope["path"] + ("?" + scope["query_string"].decode() if scope["query_string"] else "")
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://preview") as c:
            return await c.request(scope["method"], url, content=body,
                                   headers=[(k, v) for k, v in scope["headers"] if k != b"host"])

    def start() -> HTMLResponse:
        home_page = "/?as=mentor&rules=1"
        looks = (
            ("The home page with the Calendar rows", home_page),
            ("My settings, its Google Calendar section", "/mysettings/?as=mentor&rules=1"),
            ("The home page with CALENDAR_REMINDERS off: no rows", home_page + "&calendar=off"),
            ("My settings with CALENDAR_REMINDERS off: no section", "/mysettings/?as=mentor&rules=1&calendar=off"))
        items = "".join(f"<li><a href='{u.replace('&', '&amp;')}'>{t}</a></li>" for t, u in looks)
        return HTMLResponse(
            "<!DOCTYPE html><html lang='en'><meta charset='utf-8'><title>Calendar meetings without a session</title>"
            "<body style='font:16px/1.6 system-ui;margin:2rem'><h1>Calendar meetings without a session (#178)</h1>"
            "<p>Invented people and meetings. Nothing is live and nothing is sent. "
            f"Opening this page puts the sample back.</p><ol>{items}</ol>")

    reset()

    async def app(scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            return await home_pages(scope, receive, send)
        path, body, more = scope["path"], b"", True
        while more:
            part = await receive()
            body, more = body + part.get("body", b""), part.get("more_body", False)
        cookies = dict(c.strip().split("=", 1) for h, v in scope["headers"] if h == b"cookie"
                       for c in v.decode().split(";") if "=" in c)
        query = scope["query_string"].decode()
        off = cookies.get("calendar") == "off"
        if path == "/start":
            reset()
            answer: Any = start()
        elif path.strip("/").split("/")[0] in configs:
            answer = await ask(record_pages, scope, body)
        elif path == "/api/portal/home/needs/calendar":
            answer = JSONResponse({"detail": "Not found."}, 404) if off else await calendar_rows()
        else:
            key = json.loads(body).get("key", "") if path.endswith("/reminders/dismiss") and body else ""
            if key.startswith("calendar:"):
                DISMISSED.add(key)
                answer = JSONResponse({"dismissed": key})
            else:
                answer = await ask(home_pages, scope, body)
                if answer.status_code == 404 and not path.startswith("/api/portal/preferences"):
                    answer = await ask(record_pages, scope, body)
        headers = [(k, v) for k, v in getattr(answer, "raw_headers", None) or answer.headers.raw
                   if k.lower() not in (b"content-length", b"content-encoding", b"transfer-encoding")]
        content = answer.body if hasattr(answer, "raw_headers") else answer.content
        if path == "/api/portal/session" and not off:
            data = json.loads(content)
            data["home"]["calendarReminders"] = True
            content = json.dumps(data).encode()
        if path == "/mysettings/api/me":
            data = json.loads(content)
            data["sections"]["calendarDays"] = None if off else reminder_rules.DEFAULTS.days["calendar"]
            content = json.dumps(data).encode()
        if "as=" in query:
            headers.append((b"set-cookie", f"calendar={'off' if 'calendar=off' in query else 'on'}; Path=/".encode()))
        await send({"type": "http.response.start", "status": answer.status_code,
                    "headers": [*headers, (b"content-length", str(len(content)).encode())]})
        await send({"type": "http.response.body", "body": content})

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    import uvicorn

    app = build()
    print(f"Calendar meetings without a session (#178): http://localhost:{args.port}/start", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
