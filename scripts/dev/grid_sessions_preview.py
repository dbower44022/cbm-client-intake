"""A local copy of Client, Partner and Funder Management's grids on the one
shared toolbar (UI-31, rulings GS1 to GS11; ``prds/grid-standard-plan.md`` § 6).

The pages, their scripts and stylesheets are the application's own, served
by the real application. A record's Overview and Details come from the real
server code over the small CRM that ``field_additions_preview.py`` keeps in
memory. Every list a grid shows (the record list, and each tab's rows) is
canned here, with enough rows to make a filter and a search mean something.
The member's grid memory is kept in this process, so a reload shows it. No
CRM, no database, no sign-in: nothing here touches a live system.

Start it (from the repository root)::

    uv run python scripts/dev/grid_sessions_preview.py

It prints its links. ``--plain`` starts it with the UI standards switches
off: a converted grid has one version either way. ``?list=empty`` on a list
link shows a list with no records; ``?list=blank`` one where every status is
blank and no record has unread mail, so no filter has a choice.
``?list=nomine`` on a partner or funder link signs in as a person who manages
none of the records (Filter, then My partners), ``?list=noprofile`` as one
with no member profile.
"""
from __future__ import annotations

import argparse
import copy
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

PORT = 8983
SLUGS = ("mentorsessions", "partnersessions", "sponsorsessions")


def _ago(**kw: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(**kw)).strftime("%Y-%m-%d %H:%M:%S")


def _day(**kw: float) -> str:
    return _ago(**kw)[:10]


NAMES = ["Riverside Bakery", "Lakewood Cycles", "Harbor Street Coffee", "Northside Print Shop", "Cedar Point Florist",
         "Tremont Tailors", "Ohio City Books", "Detroit Avenue Dental", "Shaker Square Yoga", "Euclid Hardware",
         "Parma Pet Supply", "Westlake Catering", "Rocky River Kayaks", "Collinwood Ceramics", "Slavic Village Bakery",
         "Old Brooklyn Brewing", "Glenville Garden Center", "Hough Home Health", "Kamm's Corner Cafe",
         "University Circle Tutors", "Flats Fitness", "Gordon Square Gallery", "Midtown Movers", "Café José"]
PEOPLE = ["Rosa Rivera", "Dev Shah", "Nora Kim", "Sam Reed", "Ana Flores", "Lee Chen", "Maya Patel", "Omar Haddad"]

SESSION = {
    "partnersessions": {
        "title": "Partner Management", "subtitle": "", "parentLabel": "Partner", "parentEntity": "CPartnerProfile",
        "columns": [{"key": "name", "label": "Partner", "type": "text"}, {"key": "status", "label": "Status", "type": "text"},
                    {"key": "company", "label": "Company", "type": "text"}, {"key": "contact", "label": "Primary contact", "type": "text"},
                    {"key": "mentor", "label": "Partner Manager", "type": "text"}, {"key": "lastContact", "label": "Last Contact", "type": "date"}],
        "statusAccept": None, "emptyMessage": "No partners found.",
        "contacts": {"label": "Partner Contacts", "showRole": False, "showAgreements": False, "primarySettable": True},
        "tabs": ["overview", "details", "sessions", "referredClients", "sponsoredEvents", "sponsoredCampaigns",
                 "communications", "documents"],
        "createRecord": {"label": "+ Add partner"}, "statuses": ["Candidate", "Active", "MOU Signed", "Inactive"],
    },
    "sponsorsessions": {
        "title": "Funder Management", "subtitle": "", "parentLabel": "Funder", "parentEntity": "CSponsorProfile",
        "columns": [{"key": "name", "label": "Funder", "type": "text"}, {"key": "status", "label": "Status", "type": "text"},
                    {"key": "company", "label": "Company", "type": "text"}, {"key": "contact", "label": "Primary contact", "type": "text"},
                    {"key": "mentor", "label": "Funder Manager", "type": "text"}, {"key": "lastContact", "label": "Last Contact", "type": "date"}],
        "statusAccept": None, "emptyMessage": "No funders found.",
        "contacts": {"label": "Funder Contacts", "showRole": False, "showAgreements": False, "primarySettable": True},
        "tabs": ["overview", "details", "sessions", "contributions", "grants", "sponsoredEvents", "sponsoredCampaigns",
                 "communications", "documents"],
        "createRecord": {"label": "+ Add funder"}, "statuses": ["Prospect", "Committed", "Current", "Lapsed"],
    },
}
TAB_LABELS = {"overview": "Overview", "details": "Details", "sessions": "Sessions", "evaluations": "Evaluations",
              "feedback": "Feedback", "events": "Events", "referredClients": "Referred Clients",
              "sponsoredEvents": "Events", "sponsoredCampaigns": "Campaigns", "contributions": "Contributions",
              "grants": "Grants", "communications": "Communications", "documents": "Documents"}
MENTOR_TABS = ["overview", "details", "sessions", "evaluations", "feedback", "events", "communications", "documents"]
MENTOR_STATUSES = ["Pending Acceptance", "Assigned", "Active", "On-Hold", "Completed"]


def records(slug: str) -> list[dict[str, Any]]:
    statuses = MENTOR_STATUSES if slug == "mentorsessions" else SESSION[slug]["statuses"]
    rows = []
    for i, name in enumerate(NAMES):
        rows.append({"id": "E1" if i == 0 else f"R{i + 1}", "createdAt": _ago(days=200 - i), "name": name,
                     "status": "Active" if i == 0 else statuses[i % len(statuses)],
                     "contact": PEOPLE[i % len(PEOPLE)], "contactId": f"C{i}", "nextSession": None,
                     "startDate": _day(days=180 - i * 3), "lastContact": _ago(days=i * 2 + 1),
                     "company": name + " LLC", "client": name, "mentor": "Joe Mentor", "mentorId": "mp-joe",
                     "upcomingSessions": ([{"id": "s-up", "status": "Scheduled", "dateStart": _ago(days=-2)}] if i % 5 == 0 else [])})
    return rows


def sessions_rows() -> list[dict[str, Any]]:
    out = []
    for i in range(7):
        start = datetime.now(timezone.utc) - timedelta(days=14 * i + 3)
        out.append({"id": f"s{i}", "name": f"Session {7 - i}: " + ["Cash flow", "Marketing plan", "Hiring", "Lease", "Pricing",
                                                                 "Second location", "Kick-off"][i],
                    "status": "Completed" if i else "Scheduled", "sessionType": "Client Session",
                    "dateStart": start.strftime("%Y-%m-%d %H:%M:%S"),
                    "dateEnd": (start + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S"),
                    "participants": ["Rosa Rivera", "Luis Rivera"] if i % 2 else ["Rosa Rivera"]})
    return out


def documents(archived: bool) -> dict[str, Any]:
    docs = [{"id": f"d{i}", "filename": n, "docType": t, "uploadedBy": "Joe Mentor", "uploadedAt": _ago(days=i * 9 + 1),
             "status": "active", "webViewLink": "https://drive.example/" + n, "changedInDrive": i == 1}
            for i, (n, t) in enumerate([("Business plan 2026.pdf", "Business Plan"), ("Cash flow forecast.xlsx", "Financials"),
                                        ("Lease draft.docx", "Legal"), ("Menu photos.zip", "Other")])]
    if archived:
        docs.append({"id": "d9", "filename": "Old business plan 2024.pdf", "docType": "Business Plan",
                     "uploadedBy": "Joe Mentor", "uploadedAt": _ago(days=400), "status": "archived", "webViewLink": ""})
    return {"docTypes": ["Business Plan", "Financials", "Legal", "Other"], "maxFileMb": 25, "documents": docs}


def conversations() -> dict[str, Any]:
    subj = ["Next session agenda", "Lease questions", "Thank you", "Bank introduction", "Draft marketing plan",
            "Rescheduling Thursday"]
    return {"conversations": [
        {"id": f"cv{i}", "status": "Open" if i < 4 else "Closed", "participants": PEOPLE[i % 3] + ", Joe Mentor",
         "subject": s, "messageCount": i + 1, "summary": "A short summary of the conversation about " + s.lower() + ".",
         "lastMessageAt": _ago(days=i * 3, hours=2), "unread": i < 2, "awaitingReply": i == 2, "bounced": i == 5}
        for i, s in enumerate(subj)]}


def referred() -> dict[str, Any]:
    return {"records": [
        {"id": f"RC{i}", "name": n, "status": MENTOR_STATUSES[i % len(MENTOR_STATUSES)], "startDate": _day(days=300 - i * 20),
         "lastContact": _day(days=i * 4 + 2), "mentorName": ["Joe Mentor", "Ann Advisor", "Ravi Patel"][i % 3],
         "mentorId": "mp-joe", "contactName": PEOPLE[i % len(PEOPLE)], "contactId": f"C{i}", "totalSessions": (i * 3) % 11, "canOpen": i % 3 == 0}   # two in three are other mentors' clients
        for i, n in enumerate(NAMES[:14])]}


def events() -> dict[str, Any]:
    titles = [("Marketing on a small budget", "Marketing"), ("Reading a balance sheet", "Finance"),
              ("Hiring your first employee", "Operations"), ("Selling to the city", "Sales"),
              ("QuickBooks basics", "Finance")]
    return {"events": [{"id": f"ev{i}", "startsAtUtc": _ago(days=30 * i + 5), "dateLabel": _day(days=30 * i + 5),
                        "title": t, "category": c, "attendees": ["Rosa Rivera", "Luis Rivera"][: 1 + i % 2]}
                       for i, (t, c) in enumerate(titles)]}


def evaluations() -> dict[str, Any]:
    return {"available": True, "areas": [{"key": "finance", "title": "Finance"}], "advisedMax": 3, "rounds": [
        {"round": 2, "link": {"state": "open", "expiresAt": _day(days=-10)}, "records": [
            {"id": "ev21", "area": "Marketing", "status": "Sent", "sentAt": _ago(days=4), "submittedAt": None},
            {"id": "ev22", "area": "Operations", "status": "Submitted", "sentAt": _ago(days=4), "submittedAt": _ago(days=1)}]},
        {"round": 1, "link": {"state": "ended", "endedAt": _day(days=60)}, "records": [
            {"id": "ev11", "area": "Finance", "status": "Released", "sentAt": _ago(days=90), "submittedAt": _ago(days=80)},
            {"id": "ev12", "area": "Strategy", "status": "Released", "sentAt": _ago(days=90), "submittedAt": _ago(days=82)}]}]}


def action_items() -> dict[str, Any]:
    return {"available": True, "items": [
        {"id": "ai1", "title": "Open a business savings account", "owner": "Rosa Rivera", "dueDate": _day(days=-14),
         "evaluation": "Round 1 · Finance", "status": "Open", "reason": ""},
        {"id": "ai2", "title": "Write a one-page marketing plan", "owner": "Rosa Rivera", "dueDate": _day(days=-30),
         "evaluation": "Round 1 · Strategy", "status": "Open", "reason": ""},
        {"id": "ai3", "title": "Price the catering menu", "owner": "Luis Rivera", "dueDate": _day(days=10),
         "evaluation": "Round 1 · Finance", "status": "Done", "reason": ""}]}


def sponsored_events() -> dict[str, Any]:
    rows = [{"id": f"se{i}", "startsAtUtc": _ago(days=40 * i + 9), "dateLabel": _day(days=40 * i + 9), "title": t,
             "status": "Completed" if i else "Scheduled", "registered": 20 + i * 7, "attended": None if i == 0 else 12 + i * 5,
             "clients": None if i == 0 else i}
            for i, t in enumerate(["Access to capital fair", "Marketing on a small budget", "Selling to the city",
                                   "Women in business breakfast"])]
    return {"available": True, "events": rows,
            "totals": {"events": len(rows), "registered": 122, "attended": 66, "clients": 6}}


def attendance(event: str | None) -> dict[str, Any]:
    rows = [{"companyId": f"a{i}", "company": n + " LLC", "attended": 1 + i % 3, "events": ["Marketing on a small budget"],
             "names": PEOPLE[i % 4: i % 4 + 1 + i % 3]} for i, n in enumerate(NAMES[:9])]
    rows.append({"companyId": None, "company": "No company given", "attended": 4, "events": [], "names": PEOPLE[4:8]})
    evs = [{"title": "Marketing on a small budget", "dateLabel": _day(days=49)}]
    if not event:
        evs.append({"title": "Selling to the city", "dateLabel": _day(days=9)})
    return {"available": True, "companies": len(rows) - 1, "people": sum(r["attended"] for r in rows), "events": evs, "rows": rows}


def campaigns() -> dict[str, Any]:
    return {"available": True, "canOpen": False, "campaigns": [
        {"id": "cm1", "name": "Spring postcard, Lakewood", "kind": "Postcard", "status": "Sent", "startDate": _day(days=200),
         "endDate": _day(days=170), "links": 2, "visits": 148, "submissions": 9},
        {"id": "cm2", "name": "Access to capital fair", "kind": "Email", "status": "Draft", "startDate": None,
         "endDate": None, "links": 1, "visits": None, "submissions": None}]}


def contributions() -> dict[str, Any]:
    rows = [{"id": f"cb{i}", "name": f"Gift {2026 - i // 2}-{i + 1}", "contributionType": "Sponsorship" if i % 2 else "Donation",
             "status": "Received" if i else "Pledged", "amount": 2500 * (i + 1), "expectedPaymentDate": _day(days=90 * i - 30),
             "receivedDate": _day(days=90 * i) if i else None, "giftType": "Check", "acknowledgmentSent": i > 1}
            for i in range(5)]
    halves = [{"start": _day(days=180 * (i + 1)), "end": _day(days=180 * i), "count": 2 if i != 1 else 0,
               "total": 7500 if i != 1 else 0} for i in range(4)]
    return {"records": rows, "parentName": "Lakewood Cycles Foundation", "summary": {
        "totalCount": 4, "totalAmount": 35000, "last12MonthsAmount": 22500, "scheduledAmount": 2500, "scheduledCount": 1,
        "lastReceived": {"amount": 5000, "date": _day(days=90), "monthsAgo": 3},
        "nextExpected": {"amount": 2500, "date": _day(days=-30)}, "periods": {"half": halves, "year": halves[:2]}}}


def grants() -> dict[str, Any]:
    rows = [{"id": f"g{i}", "name": n, "grantStatus": s, "awardAmount": 25000 * (i + 1), "periodStart": _day(days=300),
             "periodEnd": _day(days=-65), "reportDue": _day(days=-20 * (i + 1)), "deliverableCount": 3, "deliverablesMet": i}
            for i, (n, s) in enumerate([("Small business resilience 2026", "Active"), ("Women founders cohort", "Active"),
                                        ("Neighborhood retail study", "Closed")])]
    return {"available": True, "records": rows, "parentName": "Lakewood Cycles Foundation", "summary": {
        "activeCount": 2, "totalCount": 3, "awardedAmount": 75000, "deliverablesTotal": 9, "deliverablesMet": 3,
        "nextReportDue": _day(days=-20), "overdueReports": 0}}


def feedback() -> dict[str, Any]:
    responses = [{"id": f"fr{i}", "submittedAt": _ago(days=20 * i + 2), "survey": "Client feedback", "moment": m,
                  "score": sc, "contactName": PEOPLE[i % 3], "engagementName": "Riverside Bakery",
                  "needsFollowUp": sc is not None and sc < 7, "followUpDone": False}
                 for i, (m, sc) in enumerate([("After the third session", 9), ("Six months in", 6), ("On request", 10),
                                              ("At closing", None)])]
    sent = [{"linkId": "l1", "engagementId": "E1", "toName": "Rosa Rivera", "toAddress": "rosa@riversidebakery.example",
             "sentAt": _ago(days=3), "survey": "Client feedback", "why": "On request", "state": "waiting",
             "until": _ago(days=-11), "reminders": []},
            {"linkId": "l2", "engagementId": "E1", "toName": "Luis Rivera", "toAddress": "luis@riversidebakery.example",
             "sentAt": _ago(days=40), "survey": "Client feedback", "why": "Six months in", "state": "answered",
             "answeredAt": _ago(days=38), "responseId": "fr1", "reminders": [_ago(days=39)]}]
    return {"available": True, "responses": responses, "sent": sent}


def form_spec(which: str) -> dict[str, Any]:
    """The application's own fields for the contribution form, or for the
    grant and deliverable forms, with two choices in every list."""
    from sessions import config as c

    def spec(fields: list[dict], required: list[str]) -> dict[str, Any]:
        return {"fields": fields, "required": required,
                "options": {f["name"]: ["Received", "In-Kind"] for f in fields if f["type"] in ("enum", "multiEnum")}}

    if which == "contributionfields":
        return spec(c.CONTRIBUTION_FIELDS, ["name", "status"])
    return {"available": True, **spec(c.GRANT_FIELDS, ["name"]),
            "deliverable": spec(c.DELIVERABLE_FIELDS, ["name"])}


def build(plain: bool = False):
    for switch in ("UI_LOOK", "UI_POPUPS", "UI_HEADER", "UI_GRIDS", "UI_PILOT", "UI_SESSIONS"):
        os.environ[switch] = "false" if plain else "true"
    for switch in ("BUSINESS_EVALUATION", "FEEDBACK_SURVEYS"):
        os.environ.setdefault(switch, "true")
    import httpx
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse, Response
    from starlette.routing import Mount, Route

    import field_additions_preview as base

    inner = base.build()
    memory: dict[str, Any] = {}

    async def real(path: str) -> Any:
        """A read answered by the real application, as Joe Mentor."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=inner), base_url="http://preview") as client:
            res = await client.get(path)
            res.raise_for_status()
            return res.json()

    def slug_of(request) -> str:
        return request.path_params["slug"]

    async def session(request):
        slug = slug_of(request)
        out = await real("/mentorsessions/api/session")
        tabs = MENTOR_TABS
        if slug != "mentorsessions":
            spec = SESSION[slug]
            tabs = spec["tabs"]
            out.update({k: spec[k] for k in ("title", "subtitle", "parentLabel", "parentEntity", "columns", "statusAccept",
                                             "emptyMessage", "contacts", "createRecord")})
            out.update({"domain": slug, "statusDecline": None, "supportsComentor": False})
            # The status key is the domain's own, never the mentor session's:
            # copying that one hid a missing key in Funder Management (#137).
            from sessions import config as domains
            cfg = {"partnersessions": domains.PARTNER, "sponsorsessions": domains.SPONSOR}[slug]
            out["statusKey"] = cfg.list_status_key
            out["mine"] = {"label": cfg.list_mine_label, "managerLabel": cfg.manager_role_label}
        out["detailTabs"] = [{"key": k, "label": TAB_LABELS[k]} for k in tabs]
        out.update({"commsEnabled": True, "docsEnabled": True})
        return JSONResponse(out)

    async def record_list(request):
        slug = slug_of(request)
        mode = request.cookies.get("gs_list")
        rows = [] if mode == "empty" else records(slug)
        if mode == "blank":     # every status blank (as Funder Management on 12-14-26)
            rows = [dict(r, status="") for r in rows]
        out = {"records": rows, "profileFound": True, "profileId": "mp-joe"}
        if slug != "mentorsessions":     # the Manager filter (#154), marked by the application's own code
            from sessions import service
            for i, r in enumerate(rows):
                if i % 4 or mode == "nomine":
                    r.update(mentor="Ann Advisor", mentorId="mp-ann")
            helped = frozenset() if mode == "nomine" else frozenset({"R2", "R7"})
            service.mark_mine(out, service.Mine(service.MINE_NO_PROFILE) if mode == "noprofile"
                              else service.Mine(service.MINE_OK, "mp-joe", helped))
        return JSONResponse(out)

    async def unread(request):
        rows = records(slug_of(request))
        none = request.cookies.get("gs_list") == "blank"     # and no unread mail
        return JSONResponse({"records": {r["id"]: {"unread": 0 if none else (2 if i % 4 == 0 else 0), "awaiting": i % 6 == 1}
                                         for i, r in enumerate(rows)}})

    async def record(request):
        slug, rid = slug_of(request), request.path_params["rid"]
        out = await real("/mentorsessions/api/records/E1")
        row = next((r for r in records(slug) if r["id"] == rid), None)
        out["id"] = rid
        if row:
            out["name"] = row["name"]
        if slug != "mentorsessions":
            out["parentLabel"] = SESSION[slug]["parentLabel"]
            out["clientProfileId"] = None
        out["sessions"] = sessions_rows()
        return JSONResponse(out)

    async def details(request):
        out = await real("/mentorsessions/api/details/E1")
        out["id"] = request.path_params["rid"]
        return JSONResponse(out)

    async def passthrough(request):
        return JSONResponse(await real("/mentorsessions/api/" + request.path_params["name"]))

    def canned(make):
        async def view(request):
            return JSONResponse(copy.deepcopy(make(request)))
        return view

    async def prefs(request):
        key = request.path_params["key"]
        if request.method == "PUT":
            body = await request.json()
            memory[key] = body.get("value") if isinstance(body, dict) and "value" in body else body
            return JSONResponse({"key": key, "value": memory[key], "stored": True})
        return JSONResponse({"key": key, "value": memory.get(key), "stored": key in memory})

    async def choice(request):
        """``?list=empty`` is kept in a cookie; the page itself is the application's."""
        res = Response(status_code=307, headers={"Location": request.url.path})
        res.set_cookie("gs_list", request.query_params.get("list", ""), path="/")
        return res

    rec = "/{slug}/api/records/{rid}"
    routes = [
        Route("/api/portal/preferences/{key}", prefs, methods=["GET", "PUT"]),
        Route("/{slug}/api/session", session),
        Route("/{slug}/api/records", record_list),
        Route("/{slug}/api/records/unread", unread, methods=["POST"]),
        Route("/{slug}/api/details/{rid}", details),
        Route("/{slug}/api/{name:str}", passthrough),
        Route(rec, record),
        Route(rec + "/documents", canned(lambda r: documents(r.query_params.get("includeArchived") == "true"))),
        Route(rec + "/documents/refresh", canned(lambda r: documents(r.query_params.get("includeArchived") == "true")),
              methods=["POST"]),
        Route(rec + "/conversations", canned(lambda r: conversations())),
        Route(rec + "/referredclients", canned(lambda r: referred())),
        Route(rec + "/events", canned(lambda r: events())),
        Route(rec + "/evaluations", canned(lambda r: evaluations())),
        Route(rec + "/actionitems", canned(lambda r: action_items())),
        Route(rec + "/sponsoredevents", canned(lambda r: sponsored_events())),
        Route(rec + "/sponsoredevents/attendance", canned(lambda r: attendance(r.query_params.get("event")))),
        Route(rec + "/sponsoredcampaigns", canned(lambda r: campaigns())),
        Route(rec + "/contributions", canned(lambda r: contributions())),
        Route(rec + "/grants", canned(lambda r: grants())),
        Route(rec + "/feedback", canned(lambda r: feedback())),
    ]

    class Outer:
        """The canned lists for the three applications; everything else is
        the real application's."""

        def __init__(self) -> None:
            self.canned = Starlette(routes=routes)

        async def __call__(self, scope, receive, send):
            if scope["type"] == "http":
                path, query = scope["path"], scope.get("query_string", b"").decode()
                parts = path.strip("/").split("/")
                api = len(parts) >= 3 and parts[0] in SLUGS and parts[1] == "api"
                known = api and (parts[2] in ("session", "records", "details")
                                 or parts[2] in ("fields", "mailbox", "contributionfields", "grantfields"))
                if path.startswith("/api/portal/preferences/grid.") or known:
                    if api and parts[2] in ("contributionfields", "grantfields"):
                        res = JSONResponse(form_spec(parts[2]))
                        await res(scope, receive, send)
                        return
                    await self.canned(scope, receive, send)
                    return
                if parts[0] in SLUGS and "list=" in query:
                    await Starlette(routes=[Route("/{rest:path}", choice)])(scope, receive, send)
                    return
            await inner(scope, receive, send)

    return Outer()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--plain", action="store_true", help="UI standards switches off")
    args = parser.parse_args()
    app = build(args.plain)
    import uvicorn

    base = f"http://localhost:{args.port}"
    print("Client, Partner and Funder Management on the shared toolbar, as Joe Mentor:")
    for slug, name in zip(SLUGS, ("Client Management", "Partner Management", "Funder Management")):
        print(f"  {base}/{slug}/                      {name}, the record list")
        print(f"  {base}/{slug}/record/E1?tab=sessions  {name}, a record (every tab)")
    print(f"  {base}/mentorsessions/?list=empty        a list with no records (?list=full puts them back)")
    print(f"  {base}/sponsorsessions/?list=blank       every status blank and no unread mail: Status offers Not set alone")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
