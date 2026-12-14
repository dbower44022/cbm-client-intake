"""A local copy of "decline an assignment, with a reason", for reviewing it.

Runs the real application (its own routers, services and pages, with the UI
standards switches on) against a small CRM kept in memory. Nothing here
touches a live system: no CRM, no database, no sign-in.

Start it (from the repository root)::

    uv run python scripts/dev/assignment_decline_preview.py

It prints its links. What they show:

- **Client Management** as Joe Mentor, a mentor with one client at Pending
  Acceptance (Riverside Bakery): Accept and Decline, the pop-up, the message
  for an empty reason, and the result.
- **Client Administration** as Sam Staff, with Harbor Street Coffee declined
  twice, by two mentors: the engagement's "Declined by" list, and Available
  Mentors opened from that engagement with the two "Declined" marks.
  Reassign it to a third mentor (right-click the row, Reassign mentor…, Lee
  Chen): the confirmation says the new mentor will be asked to accept, and
  the row then reads Pending Acceptance (ruling D10). Reassign it to Joe
  Mentor instead and it appears in Client Management with Accept and Decline.

``?recordtype=absent`` on either link shows a CRM without the decline record
type (Decline is not offered; every screen is as it is today); the choice is
kept in a cookie until ``?recordtype=present``. ``/reset`` puts the sample
data back. ``--plain`` starts it with the UI standards switches off, which
shows the pages' older pop-ups.
"""
from __future__ import annotations

import argparse
import contextvars
import copy
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

PORT = 8971
ABSENT: contextvars.ContextVar[bool] = contextvars.ContextVar("decline_preview_absent", default=False)

# ``refreshedAt`` far ahead: the application never goes to a CRM to re-read
# these sample people's teams.
JOE = {"userId": "u-joe", "userName": "joe.mentor", "name": "Joe Mentor", "isAdmin": False,
       "token": "preview", "teams": ["Mentor Team"], "roles": [], "refreshedAt": 4102444800}
SAM = {"userId": "u-sam", "userName": "sam.staff", "name": "Sam Staff", "isAdmin": False,
       "token": "preview", "teams": ["Client Administration Team"], "roles": [],
       "refreshedAt": 4102444800}


def _ago(**kw: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(**kw)).strftime("%Y-%m-%d %H:%M:%S")


def _mentor(pid: str, name: str, user: str, cap: int, **kw: Any) -> dict[str, Any]:
    first = name.split()[0].lower()
    return {"id": pid, "name": name, "createdAt": _ago(days=400), "assignedUserId": user,
            "assignedUserName": name, "assignedUsersIds": [user], "assignedUsersNames": {user: name},
            "maximumClientCapacity": cap, "yearsOfExperience": 20, "mentorType": ["Mentor"],
            "mentorStatus": "Active", "recordStatus": "Active", "acceptingNewClients": True,
            "cbmEmail": f"{first}@example.com", "industrySector": "Retail",
            "industryExperience": kw.get("industry", ["Retail"]),
            "mentoringFocusAreas": ["Marketing"], "areaOfExpertise": kw.get("expertise", ["Marketing"]),
            "lastClientAssignedDate": kw.get("last", _ago(days=30)[:10])}


def _engagement(eid: str, name: str, status: str, mentor: tuple[str, str] | None, assigned: str | None,
                **kw: Any) -> dict[str, Any]:
    return {"id": eid, "name": name, "createdAt": kw.get("created", _ago(days=20)),
            "engagementStatus": status, "engagementClientName": name, "engagementClientId": "cp-" + eid,
            "clientOrganizationName": name, "clientOrganizationId": "acc-" + eid,
            "primaryEngagementContactName": kw.get("contact", "Pat Owner"),
            "primaryEngagementContactId": "c-" + eid,
            "mentorProfileId": mentor[0] if mentor else None,
            "mentorProfileName": mentor[1] if mentor else None,
            "engagementAssignedDate": assigned, "lastContactDate": kw.get("last"),
            "engagementStartDate": None, "nextSessionDateTime": None, "description": "",
            "meetingCadence": "Monthly", "mentoringFocusAreas": ["Marketing", "Finance"],
            "mentoringNeedsDescription": kw.get("needs", "<p>Help with a first marketing plan.</p>"),
            "engagementNotes": "", "requestedMentorId": None, "referringPartnerId": None,
            "assignedUserId": None, "assignedUsersIds": kw.get("users", [])}


def _sample() -> dict[str, dict[str, dict[str, Any]]]:
    joe, ann, ravi, lee = (("mp-joe", "Joe Mentor"), ("mp-ann", "Ann Advisor"),
                           ("mp-ravi", "Ravi Patel"), ("mp-lee", "Lee Chen"))
    return {
        "CMentorProfile": {
            "mp-joe": _mentor("mp-joe", "Joe Mentor", "u-joe", 4),
            "mp-ann": _mentor("mp-ann", "Ann Advisor", "u-ann", 3, industry=["Food service"], expertise=["Finance"]),
            "mp-ravi": _mentor("mp-ravi", "Ravi Patel", "u-ravi", 2, expertise=["Operations"]),
            "mp-lee": _mentor("mp-lee", "Lee Chen", "u-lee", 5, industry=["Manufacturing"], expertise=["Strategy"]),
        },
        "CEngagement": {
            "E1": _engagement("E1", "Riverside Bakery", "Pending Acceptance", joe, _ago(days=2),
                              users=["u-joe"], contact="Maria Lopez"),
            "E2": _engagement("E2", "Lakewood Cycles", "Active", joe, _ago(days=90), users=["u-joe"],
                              last=_ago(days=6), contact="Dev Shah"),
            "E3": _engagement("E3", "Harbor Street Coffee", "Assignment Declined", ravi, _ago(days=3),
                              users=["u-ravi"], contact="Nora Kim",
                              needs="<p>Opening a second location and needs help with the lease and cash flow.</p>"),
            "E4": _engagement("E4", "Northside Print Shop", "Submitted", None, None, contact="Sam Reed",
                              created=_ago(days=1)),
        },
        "CAssignmentDecline": {
            "d1": {"id": "d1", "name": "Harbor Street Coffee — declined by Ann Advisor",
                   "engagementId": "E3", "engagementName": "Harbor Street Coffee",
                   "mentorProfileId": "mp-ann", "mentorProfileName": "Ann Advisor",
                   "declinedById": "u-ann", "declinedByName": "Ann Advisor", "declinedAt": _ago(days=6),
                   "reason": "I know the owner of the coffee shop across the street well, and I would not "
                             "be able to give this client impartial advice about competing with them."},
            "d2": {"id": "d2", "name": "Harbor Street Coffee — declined by Ravi Patel",
                   "engagementId": "E3", "engagementName": "Harbor Street Coffee",
                   "mentorProfileId": "mp-ravi", "mentorProfileName": "Ravi Patel",
                   "declinedById": "u-ravi", "declinedByName": "Ravi Patel", "declinedAt": _ago(days=1),
                   "reason": "I am travelling for most of January and February and could not meet this "
                             "client before March.\n\nThey need someone who can start on the lease now."},
        },
        "Contact": {f"c-E{i}": {"id": f"c-E{i}", "name": n, "emailAddress": f"{n.split()[0].lower()}@example.com",
                                "phoneNumber": "+12165550123", "accountName": c, "title": "Owner"}
                    for i, n, c in ((1, "Maria Lopez", "Riverside Bakery"), (2, "Dev Shah", "Lakewood Cycles"),
                                    (3, "Nora Kim", "Harbor Street Coffee"), (4, "Sam Reed", "Northside Print Shop"))},
    }


class Crm:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.data = _sample()
        self.seq = 100

    def client(self, who: str) -> "Client":
        return Client(self, who)


CRM = Crm()


def _match(row: dict[str, Any], clause: dict[str, Any]) -> bool:
    kind, attr, value = clause.get("type"), clause.get("attribute"), clause.get("value")
    have = row.get(attr)
    if kind == "equals":
        return have == value
    if kind == "in":
        return have in (value or [])
    if kind == "isTrue":
        return bool(have)
    if kind == "isNull":
        return have in (None, "")
    if kind == "isNotNull":
        return have not in (None, "")
    return True


class Client:
    """The few CRM calls the two pages make, answered from memory."""

    def __init__(self, crm: Crm, who: str) -> None:
        self.crm, self.who = crm, who

    def _table(self, entity: str) -> dict[str, dict[str, Any]]:
        from core.espo import EspoError

        if entity == "CAssignmentDecline" and ABSENT.get():
            raise EspoError(f"list {entity} failed: HTTP 404")
        return self.crm.data.setdefault(entity, {})

    async def metadata(self, key: str) -> Any:
        if key == "entityDefs.CAssignmentDecline.fields":
            return None if ABSENT.get() else {"reason": {"type": "text"}, "declinedAt": {"type": "datetime"}}
        if key == "entityDefs.CEngagement.fields":
            return {"engagementStatus": {"type": "enum", "options": [
                "Submitted", "Declined", "Pending Acceptance", "Assigned", "Assignment Declined",
                "Assignment Dormant", "Active", "On-Hold", "Dormant", "Inactive", "Abandoned", "Completed"]},
                "description": {"type": "text"}}
        if key == "entityDefs.CMentorProfile.fields":
            return {"lastClientAssignedDate": {"type": "date"},
                    "mentorType": {"type": "multiEnum", "options": ["Mentor", "Member"]}}
        if key == "scopes":
            return {}
        return {}

    async def get(self, entity: str, record_id: str, select: Any = None, **kw: Any) -> dict[str, Any]:
        from core.espo import EspoError

        row = self._table(entity).get(record_id)
        if row is None:
            raise EspoError(f"GET {entity}/{record_id} failed: HTTP 404")
        return copy.deepcopy(row)

    async def list(self, entity: str, where: Any = None, select: Any = None, max_size: int = 200,
                   offset: int = 0, order_by: Any = None, order: Any = None, **kw: Any) -> dict[str, Any]:
        rows = [copy.deepcopy(r) for r in self._table(entity).values()
                if all(_match(r, c) for c in (where or []))]
        if order_by:
            rows.sort(key=lambda r: str(r.get(order_by) or ""), reverse=(order == "desc"))
        return {"list": rows[offset:offset + max_size], "total": len(rows)}

    async def list_related(self, entity: str, record_id: str, link: str, **kw: Any) -> dict[str, Any]:
        if entity == "CMentorProfile" and link == "engagements1":
            return {"list": [copy.deepcopy(r) for r in self.crm.data["CEngagement"].values()
                             if r.get("mentorProfileId") == record_id]}
        return {"list": [], "total": 0}

    async def create(self, entity: str, payload: dict[str, Any]) -> dict[str, Any]:
        if entity in ("Note", "CActionLog"):
            return {"id": "x"}
        self.crm.seq += 1
        rid = f"n{self.crm.seq}"
        row = {"id": rid, **payload}
        if entity == "CAssignmentDecline":
            mp = self.crm.data["CMentorProfile"].get(payload.get("mentorProfileId") or "", {})
            row["mentorProfileName"] = mp.get("name", "")
            row["declinedByName"] = mp.get("name", "")
        self._table(entity)[rid] = row
        return {"id": rid}

    async def update(self, entity: str, record_id: str, payload: dict[str, Any], **kw: Any) -> dict[str, Any]:
        row = self._table(entity)[record_id]
        row.update(payload)
        if entity == "CEngagement" and payload.get("mentorProfileId"):
            row["mentorProfileName"] = self.crm.data["CMentorProfile"][payload["mentorProfileId"]]["name"]
        return copy.deepcopy(row)

    async def relate(self, *a: Any, **kw: Any) -> bool:
        return True

    async def unrelate(self, *a: Any, **kw: Any) -> bool:
        return True


def build(plain: bool = False):
    os.environ.setdefault("SESSION_SECRET", "preview-only")
    os.environ.setdefault("SESSION_COOKIE_SECURE", "false")
    if not plain:
        for name in ("UI_LOOK", "UI_POPUPS", "UI_GRIDS", "UI_SESSIONS"):
            os.environ.setdefault(name, "true")

    from fastapi import Request
    from fastapi.responses import HTMLResponse, RedirectResponse

    import assignments.auth
    import assignments.router
    import sessions.router
    from core import assignment_declines
    from core.app import create_app
    from core.config import get_settings
    from forms import info_request

    get_settings.cache_clear()
    assignments.auth.current_user = lambda request, key=None: SAM
    assignments.router.client_for = lambda settings, user: CRM.client(user["userId"])
    sessions.router.current_user = lambda request, key=None: JOE
    sessions.router.client_for = lambda settings, user: CRM.client(user["userId"])
    assignment_declines.key_client = lambda settings=None: CRM.client("key")

    app = create_app([info_request.SPEC])

    @app.middleware("http")
    async def record_type(request: Request, call_next):
        choice = request.query_params.get("recordtype")
        absent = (choice == "absent") if choice in ("absent", "present") else (
            request.cookies.get("decline_preview") == "absent")
        token = ABSENT.set(absent)
        try:
            response = await call_next(request)
        finally:
            ABSENT.reset(token)
        if choice in ("absent", "present"):
            response.set_cookie("decline_preview", choice)
        return response

    async def reset() -> RedirectResponse:
        CRM.reset()
        return RedirectResponse("/preview")

    async def index() -> str:
        rows = "".join(f'<li><a href="{u}">{t}</a></li>' for t, u in links())
        return ("<!doctype html><title>Decline an assignment: local copy</title>"
                "<body style='font:16px/1.6 sans-serif;margin:2rem'>"
                f"<h1>Decline an assignment: local copy</h1><ul>{rows}</ul></body>")

    # Ahead of the application's own routes, whose last one answers every path.
    app.add_api_route("/reset", reset, methods=["GET"])
    app.add_api_route("/preview", index, methods=["GET"], response_class=HTMLResponse)
    app.router.routes.insert(0, app.router.routes.pop())
    app.router.routes.insert(0, app.router.routes.pop())
    return app


def links(port: int = PORT) -> list[tuple[str, str]]:
    base = f"http://localhost:{port}"
    return [
        ("Client Management as Joe Mentor (Accept and Decline on Riverside Bakery)",
         f"{base}/mentorsessions/?recordtype=present"),
        ("Client Administration as Sam Staff (Harbor Street Coffee, declined twice)",
         f"{base}/assignments/?recordtype=present&engagement=E3"),
        ("Client Management, record type absent", f"{base}/mentorsessions/?recordtype=absent"),
        ("Client Administration, record type absent", f"{base}/assignments/?recordtype=absent&engagement=E3"),
        ("This list of links", f"{base}/preview"),
        ("Put the sample data back", f"{base}/reset"),
    ]


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--plain", action="store_true", help="UI standards switches off")
    args = parser.parse_args()
    app = build(plain=args.plain)
    print("\nDecline an assignment: local copy\n")
    for title, url in links(args.port):
        print(f"  {title}\n    {url}\n")
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
