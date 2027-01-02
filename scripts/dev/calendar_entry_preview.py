"""A local copy of the session form opened from a calendar entry (#178, task 2,
prds/178-calendar-meetings-without-a-session-plan.md), for review.

The pages, scripts and stylesheets are the application's own, and so is the
session engine: describing an entry, the tied save, a later change and the
words of the pop-ups are the real ``sessions`` code. It runs over a CRM and a
Google Calendar invented here and kept in memory until the server stops. No
CRM, no Google, no database, no sign-in, no email: nothing here touches a live
system.

Start it (from the repository root)::

    uv run python scripts/dev/calendar_entry_preview.py --port 9921

Its first page (``/``) lists every case, for a client, a partner and a funder.
``/reset`` puts the sample back.
"""
from __future__ import annotations

import argparse
import copy
import html
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

for _switch in ("CALENDAR_REMINDERS", "GCAL_EVENTS", "SESSION_INVITATIONS", "HOME_V2",
                "HOME_REMINDER_RULES", "MEMBER_SETTINGS"):
    os.environ[_switch] = "true"
os.environ["ORGANIZATION_NAME"] = "Sample Business Mentors"
os.environ["ORGANIZATION_ABBREVIATION"] = "SBM"

PORT = 9921
YOU = {"userId": "u-joe", "userName": "joe", "name": "Joe Mentor"}
JOE, MIA = "joe.mentor@sbm.example", "mia.membertest@sbm.example"
ZOOM = "https://zoom.us/j/5550123"

RECORDS = {
    "mentorsessions": {
        "name": "Riverside Bakery", "short": "Client",
        "people": [("C1", "Rosa", "Rivera", "rosa@riversidebakery.example"),
                   ("C3", "Luis", "Rivera", "luis@riversidebakery.example"),
                   ("C7", "Kim", "Park", "")],
        "other": ("Ana Rivera", "ana@riversidebakery.example")},
    "partnersessions": {
        "name": "Lakewood Chamber of Commerce", "short": "Partner",
        "people": [("C1", "Grace", "Obi", "grace@lakewoodchamber.example"),
                   ("C3", "Paul", "Nagy", "paul@lakewoodchamber.example"),
                   ("C7", "Ivy", "Stone", "")],
        "other": ("Marta Lind", "marta@lakewoodchamber.example")},
    "sponsorsessions": {
        "name": "Erie Shore Foundation", "short": "Funder",
        "people": [("C1", "Dev", "Shah", "dev@erieshore.example"),
                   ("C3", "Nora", "Kim", "nora@erieshore.example"),
                   ("C7", "Sam", "Reed", "")],
        "other": ("Lee Chen", "lee@erieshore.example")},
}
FIELDS = {k: {"type": "varchar"} for k in (
    "googleCalendarEventId", "calendarOrganizerId", "invitationStatus", "invitationSentAt",
    "invitationSentBy", "invitationNote", "invitationMessage", "meetingTranscribed")}


def _at(days: int, hour: int, minute: int = 0) -> datetime:
    base = datetime.now(timezone.utc).replace(hour=hour, minute=minute, second=0, microsecond=0)
    return base + timedelta(days=days)


def _crm_stamp(when: datetime) -> str:
    return when.strftime("%Y-%m-%d %H:%M:%S")


def _entry(eid: str, title: str, when: datetime, guests: list[tuple[str, str]], *, minutes: int = 60,
           organizer: tuple[str, str] | None = None, place: str = "") -> dict[str, Any]:
    stamp = "%Y-%m-%dT%H:%M:%SZ"
    return {
        "id": eid, "status": "confirmed", "summary": title, "location": place,
        "start": {"dateTime": when.strftime(stamp), "timeZone": "America/New_York"},
        "end": {"dateTime": (when + timedelta(minutes=minutes)).strftime(stamp)},
        "organizer": {"displayName": organizer[0], "email": organizer[1]} if organizer
        else {"email": JOE, "self": True},
        "attendees": [{"email": JOE, "self": True}] + [
            {"displayName": n, "email": e} for n, e in guests]}


class World:
    """One application's CRM and the calendars, in memory. Both start again
    from here at ``/reset``."""

    def __init__(self, slug: str, cfg: Any) -> None:
        self.cfg, spec = cfg, RECORDS[slug]
        self.seq, self.vanished = 0, set()
        self.people = [{"id": i, "name": f"{f} {n}", "firstName": f, "lastName": n, "emailAddress": e or None}
                       for i, f, n, e in spec["people"]]
        self.records: dict[tuple[str, str], dict[str, Any]] = {
            ("CMentorProfile", "mp-joe"): {"name": "Joe Mentor", "cbmEmail": JOE, "contactRecordId": "c-joe"},
            ("CMentorProfile", "mp-mia"): {"name": "Mia Membertest", "cbmEmail": MIA, "contactRecordId": "c-mia"},
            (cfg.parent_entity, "E1"): {"name": spec["name"], f"{cfg.parent_manager_link}Id": "mp-joe"},
            ("Contact", "c-joe"): {"name": "Joe Mentor", "emailAddress": "joe.home@example.com"},
            ("Contact", "c-mia"): {"name": "Mia Membertest", "emailAddress": "mia.home@example.com"},
            **{("Contact", p["id"]): p for p in self.people}}
        self.attendees: dict[str, list[str]] = {}
        rosa, luis = [(p["name"], p["emailAddress"]) for p in self.people[:2]]
        tom, other = ("Tom Baker", "tom.baker@supplier.example"), spec["other"]
        first = rosa[0]
        entries = [
            _entry("guest", f"{spec['name'].split()[0]} monthly", _at(4, 15), [rosa, tom], minutes=45, place=ZOOM),
            _entry("title", f"Call with {first}", _at(6, 18, 30), [], minutes=30, place="Lakewood Library, Room 4"),
            _entry("other", "Quarterly review", _at(8, 14), [other, luis], organizer=other),
            _entry("vanishes", "Budget talk", _at(9, 16), [luis]),
            _entry("tied", "Coffee and numbers", _at(11, 15), [rosa, luis, tom]),
            _entry("othertied", "Planning day", _at(12, 15), [other, rosa], organizer=other)]
        self.calendar = {e["id"]: e for e in entries}
        for sid, name, eid, who, mark in (("S1", "Coffee and numbers", "tied", ["C1", "C3", "c-joe"], ""),
                                          ("S2", "Planning day", "othertied", ["C1", "c-joe"], "other:")):
            when = datetime.strptime(self.calendar[eid]["start"]["dateTime"], "%Y-%m-%dT%H:%M:%SZ")
            self.records[("CSession", sid)] = {
                "id": sid, "name": name, "status": "Scheduled", "dateStart": _crm_stamp(when),
                "dateEnd": _crm_stamp(when + timedelta(hours=1)), "sessionType": cfg.default_session_type,
                "googleCalendarEventId": eid, "calendarOrganizerId": mark + YOU["userId"],
                cfg.session_parent_fk: "E1"}
            self.attendees[sid] = who

    # --- the CRM's side ---
    async def metadata(self, key: str) -> Any:
        return FIELDS if key == "entityDefs.CSession.fields" else {}

    async def app_user(self) -> dict[str, Any]:
        return {"acl": {"table": {}}}

    async def get(self, entity: str, rid: str, select: Any = None) -> dict[str, Any]:
        return dict(self.records.get((entity, rid), {}), id=rid)

    async def list(self, entity: str, *, where: Any = None, **kw: Any) -> dict[str, Any]:
        if entity == "CMentorProfile":
            return {"list": [{"id": "mp-joe", "assignedUserId": "u-joe"}, {"id": "mp-mia", "assignedUserId": "u-mia"}]}
        rows = [dict(r, id=i) for (e, i), r in self.records.items() if e == entity]
        for w in where or []:
            if w.get("type") == "equals":
                rows = [r for r in rows if r.get(w["attribute"]) == w["value"]]
        return {"list": rows, "total": len(rows)}

    async def list_related(self, entity: str, rid: str, link: str, **kw: Any) -> dict[str, Any]:
        if link == "sessionAttendees":
            return {"list": [dict(self.records[("Contact", c)], id=c) for c in self.attendees.get(rid, [])]}
        if link == self.cfg.parent_contacts_link:
            return {"list": [dict(p) for p in self.people]}
        if link == self.cfg.parent_sessions_link:
            return await self.list("CSession")
        if link == self.cfg.comanager_link:
            return {"list": [dict(self.records[("CMentorProfile", "mp-mia")], id="mp-mia")]}
        return {"list": []}

    async def create(self, entity: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.seq += 1
        self.records[(entity, f"N{self.seq}")] = dict(payload, id=f"N{self.seq}")
        return {"id": f"N{self.seq}"}

    async def update(self, entity: str, rid: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.records.setdefault((entity, rid), {"id": rid}).update(payload)
        return {"id": rid}

    async def relate(self, entity: str, rid: str, link: str, other: str) -> None:
        if link == "sessionAttendees" and other not in self.attendees.setdefault(rid, []):
            self.attendees[rid].append(other)

    async def unrelate(self, entity: str, rid: str, link: str, other: str) -> None:
        if link == "sessionAttendees" and other in self.attendees.get(rid, []):
            self.attendees[rid].remove(other)


class Calendar:
    """Joe Mentor's calendar, or Mia's empty one. Nothing is sent anywhere."""

    def __init__(self, world: World, mailbox: str) -> None:
        self.world, self.mailbox = world, mailbox

    def _find(self, eid: str) -> dict[str, Any]:
        from core.gcalendar import KIND_NOT_FOUND, CalendarError

        if self.mailbox != JOE or eid not in self.world.calendar:
            raise CalendarError("not found", kind=KIND_NOT_FOUND, status=404, mailbox=self.mailbox)
        return self.world.calendar[eid]

    async def get_meeting(self, eid: str) -> dict[str, Any]:
        from core.gcalendar import meeting

        found = meeting(self._find(eid))
        if eid == "vanishes":     # there when the form opens, gone at the save
            del self.world.calendar[eid]
        return found

    async def get_event(self, eid: str) -> dict[str, Any]:
        return copy.deepcopy(self._find(eid))

    async def get_replies(self, eid: str) -> dict[str, str]:
        from core.gcalendar import attendee_replies

        return attendee_replies(self._find(eid))

    async def create_event(self, body: dict[str, Any], *, send_updates: str = "all") -> dict[str, Any]:
        self.world.seq += 1
        eid = f"ev{self.world.seq}"
        self.world.calendar[eid] = dict(body, id=eid, hangoutLink="https://meet.google.com/abc-defg-hij",
                                        organizer={"email": JOE, "self": True})
        return copy.deepcopy(self.world.calendar[eid])

    async def patch_event(self, eid: str, body: dict[str, Any], *, send_updates: str = "all") -> dict[str, Any]:
        self._find(eid).update(body)
        return copy.deepcopy(self.world.calendar[eid])

    async def delete_event(self, eid: str, *, send_updates: str = "all") -> None:
        self.world.calendar.pop(eid, None)


CASES = (
    ("Matched by a guest", "?tab=sessions&fromCalendar=guest"),
    ("Matched by the title, no guests", "?tab=sessions&fromCalendar=title"),
    ("An entry somebody else organizes", "?tab=sessions&fromCalendar=other"),
    ("An entry removed while the form is open (press Save session)", "?tab=sessions&fromCalendar=vanishes"),
    ("An entry already gone", "?tab=sessions&fromCalendar=nothere"),
    ("An entry that already has a session", "?tab=sessions&fromCalendar=tied"),
    ("Send update: open the session Coffee and numbers, press Edit, change the title and untick a person",
     "?tab=sessions"),
    ("A change to a meeting somebody else organizes: open Planning day, press Edit, change the time",
     "?tab=sessions"),
)


def build(plain: bool = False) -> Any:
    import grid_sessions_preview as grids
    from starlette.responses import HTMLResponse, JSONResponse, PlainTextResponse
    from starlette.applications import Starlette
    from starlette.routing import Route

    inner = grids.build(plain)

    import comms.service as comms_service
    from core.config import get_settings
    from core.espo import EspoError
    from sessions import gcal, service
    from sessions.config import MENTOR, PARTNER, SPONSOR

    get_settings.cache_clear()
    configs = {"mentorsessions": MENTOR, "partnersessions": PARTNER, "sponsorsessions": SPONSOR}
    worlds: dict[str, World] = {}
    now: dict[str, World] = {}     # the application this request is for (one person uses this copy)

    def world(request: Any) -> World:
        slug = request.path_params["slug"]
        now["it"] = worlds.setdefault(slug, World(slug, configs[slug]))
        return now["it"]

    comms_service._sa_info = {"client_email": "local-copy@example.com"}
    gcal.CalendarClient = lambda info, mailbox, timeout=20: Calendar(now["it"], mailbox)
    service.contacts_system = lambda: now.get("it")

    async def from_inner(request: Any, path: str) -> Any:
        import httpx

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=inner), base_url="http://preview",
                                     cookies=request.cookies) as client:
            return (await client.get(path)).json()

    def refused(exc: Exception) -> JSONResponse:
        if isinstance(exc, service.CalendarEntryRefused):    # as sessions/router.py answers
            return JSONResponse({"detail": {"calendarEntry": exc.code, "message": str(exc)}}, 409)
        return JSONResponse({"detail": str(exc)}, 400)

    async def config(request: Any) -> JSONResponse:
        slug = request.path_params["slug"]
        return JSONResponse({**await from_inner(request, f"/{slug}/api/session"), "gcalEnabled": True})

    async def fields(request: Any) -> JSONResponse:
        out = await from_inner(request, f"/{request.path_params['slug']}/api/fields")
        out.setdefault("options", {}).setdefault("status", ["Scheduled", "Completed", "Cancelled", "No Show"])
        if not out["options"]["status"]:
            out["options"]["status"] = ["Scheduled", "Completed", "Cancelled", "No Show"]
        return JSONResponse(out)

    async def record(request: Any) -> JSONResponse:
        w, slug = world(request), request.path_params["slug"]
        out = await from_inner(request, f"/{slug}/api/records/E1")
        out["name"] = RECORDS[slug]["name"]
        out["contacts"] = [{"id": p["id"], "name": p["name"], "email": p["emailAddress"], "phone": None, "title": None}
                           for p in w.people]
        out["cbmContacts"] = [{"contactId": "c-joe", "name": "Joe Mentor"}, {"contactId": "c-mia", "name": "Mia Membertest"}]
        out["sessions"] = sorted(({**{k: r.get(k) for k in ("id", "name", "status", "sessionType", "dateStart", "dateEnd")},
                                   "participants": [w.records[("Contact", c)]["name"] for c in w.attendees.get(i, [])]}
                                  for (e, i), r in w.records.items() if e == "CSession"),
                                 key=lambda r: r["dateStart"] or "", reverse=True)
        return JSONResponse(out)

    async def answer(work: Any) -> JSONResponse:
        try:
            return JSONResponse(await work)
        except (service.CalendarEntryRefused, service.SessionError, EspoError) as exc:
            return refused(exc)

    async def entry(request: Any) -> JSONResponse:
        w = world(request)
        return await answer(gcal.describe_entry(get_settings(), w.cfg, w, YOU["userId"], "E1", request.path_params["eid"]))

    async def marked(w: World, work: Any) -> dict[str, Any]:
        return await service.mark_attendees(w.cfg, w, await work, parent_id="E1", user_id=YOU["userId"])

    async def create(request: Any) -> JSONResponse:
        w, body = world(request), await request.json()
        return await answer(marked(w, service.create_session(
            w.cfg, w, "E1", body["changes"], body.get("attendees"), owner_user_id=YOU["userId"],
            settings=get_settings(), skip_calendar=bool(body.get("skipCalendar")),
            invitation=body.get("invitation"), invitation_message=body.get("invitationMessage"),
            actor_name=YOU["name"], calendar_entry=body.get("calendarEntryId"))))

    async def session(request: Any) -> JSONResponse:
        w, sid = world(request), request.path_params["sid"]
        if request.method == "GET":
            return await answer(marked(w, service.get_session(w, sid)))
        body = await request.json()
        return await answer(marked(w, service.update_session(
            w.cfg, w, sid, body["changes"], body.get("attendees"), user_id=YOU["userId"],
            settings=get_settings(), invitation=body.get("invitation"),
            invitation_message=body.get("invitationMessage"), actor_name=YOU["name"])))

    async def preview(request: Any) -> JSONResponse:
        w, body = world(request), await request.json()
        return await answer(gcal.invitation_preview(
            get_settings(), w.cfg, w, YOU["userId"], session_id=body.get("sessionId"), parent_id=body.get("parentId"),
            changes=body.get("changes"), attendees=body.get("attendees"), message=body.get("invitationMessage"),
            actor_name=YOU["name"], time_zone=body.get("timeZone") or ""))

    async def state(request: Any) -> JSONResponse:
        w = world(request)
        return await answer(gcal.invitation_state(get_settings(), w.cfg, w, YOU["userId"], request.path_params["sid"]))

    async def send(request: Any) -> JSONResponse:
        w, body = world(request), await request.json()
        return await answer(marked(w, service.send_invitation(
            w.cfg, w, request.path_params["sid"], user_id=YOU["userId"], settings=get_settings(),
            message=body.get("invitationMessage"), actor_name=YOU["name"])))

    async def index(request: Any) -> HTMLResponse:
        worlds.clear()    # each look at this page starts the sample again
        parts = ["<!DOCTYPE html><html lang='en'><meta charset='utf-8'><title>Session from a calendar entry</title>"
                 "<body style='font:16px/1.6 system-ui;margin:2rem'><h1>Session from a calendar entry (#178)</h1>"
                 "<p>Invented entries. Nothing is live and nothing is sent. Opening this page puts the sample back.</p>"]
        for slug, spec in RECORDS.items():
            parts.append(f"<h2>{spec['short']}: {html.escape(spec['name'])}</h2><ol>")
            parts += [f"<li><a href='/{slug}/record/E1{html.escape(q)}'>{html.escape(t)}</a></li>" for t, q in CASES]
            parts.append("</ol>")
        return HTMLResponse("".join(parts))

    async def reset(request: Any) -> PlainTextResponse:
        worlds.clear()
        return PlainTextResponse("The sample is back.\n")

    async def calendar(request: Any) -> JSONResponse:
        return JSONResponse(world(request).calendar)     # what "Google" holds now, for the tests

    api = "/{slug}/api"
    routes = Starlette(routes=[
        Route("/", index), Route("/reset", reset), Route(api + "/session", config), Route(api + "/fields", fields),
        Route(api + "/records/{rid}", record), Route(api + "/records/{rid}/sessions", create, methods=["POST"]),
        Route(api + "/records/{rid}/calendarentry/{eid}", entry),
        Route(api + "/sessions/invitation/preview", preview, methods=["POST"]),
        Route(api + "/sessions/{sid}/invitation/send", send, methods=["POST"]),
        Route(api + "/sessions/{sid}/invitation", state),
        Route(api + "/sessions/{sid}", session, methods=["GET", "PUT"]), Route("/{slug}/calendar.json", calendar)])

    async def outer(scope: Any, receive: Any, send_: Any) -> None:
        parts = scope.get("path", "").strip("/").split("/")
        mine = scope["type"] == "http" and (parts[0] in ("", "reset") or (parts[0] in RECORDS and (
            parts[1:] == ["calendar.json"] or (len(parts) > 2 and parts[1] == "api" and (
                parts[2] in ("session", "fields", "sessions") or (
                    parts[2] == "records" and (len(parts) == 4 or (
                        len(parts) > 4 and parts[4] in ("sessions", "calendarentry")))
                    and parts[3] != "unread"))))))
        await (routes if mine else inner)(scope, receive, send_)

    return outer


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--plain", action="store_true", help="UI standards switches off")
    args = parser.parse_args()
    import uvicorn

    app = build(args.plain)
    print(f"A session from a calendar entry (#178), as Joe Mentor: http://localhost:{args.port}/", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
