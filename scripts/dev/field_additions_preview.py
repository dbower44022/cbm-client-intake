"""A local copy of the three screens the 12-13-26 field additions touch.

Runs the real application (``main``-style ``create_app``) with every sign-in
answered as one sample person and every CRM call answered by a small CRM kept
in memory. The pages, their scripts and the server code that decides what a
screen offers and what a save writes are the application's own. No CRM, no
database, no sign-in: nothing here touches a live system.

Start it (from the repository root)::

    uv run python scripts/dev/field_additions_preview.py

It prints its links:

- Client Management, a client engagement's Details tab: Go To Market Date on
  the Client Business Profile card, Birthday on a client contact.
- My Profile for a mentor: Client Preferences in Mentoring preferences.
- Client Administration, Available Mentors: a mentor's Client Preferences in
  the pop-up a mentor's name opens.

``?fields=absent`` on a link shows the same screen on a CRM that has none of
the three fields; ``?fields=present`` puts them back. ``?birthday=refused``
makes the CRM drop a contact's Birthday, as a role's field rule would. What is
saved is kept in memory until the server stops.
"""
from __future__ import annotations

import argparse
import contextvars
import os
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

PORT = 8961

os.environ.setdefault("SESSION_SECRET", "field-additions-preview")
for _switch in ("UI_LOOK", "UI_POPUPS", "UI_HEADER", "UI_GRIDS", "UI_PILOT", "UI_SESSIONS"):
    os.environ.setdefault(_switch, "true")
os.environ.setdefault("ORGANIZATION_NAME", "Sample Business Mentors")
os.environ.setdefault("ORGANIZATION_ABBREVIATION", "SBM")

import uvicorn  # noqa: E402
from starlette.middleware.base import BaseHTTPMiddleware  # noqa: E402

from core.espo import EspoError  # noqa: E402

#: The fields of the three rulings: what ``?fields=absent`` takes away.
NEW_FIELDS = {"CClientProfile": {"goToMarketDate"}, "CMentorProfile": {"clientPreferences"},
              "Contact": {"cBirthday"}}
_absent: contextvars.ContextVar[bool] = contextvars.ContextVar("absent", default=False)
_refused: contextvars.ContextVar[bool] = contextvars.ContextVar("refused", default=False)

USER = {"userId": "joe", "userName": "joe.mentor", "name": "Joe Mentor", "isAdmin": False, "token": "preview",
        "teams": ["Mentor Team", "Client Administration Team", "Mentor Administration Team"],
        "teamsNames": {"t1": "Mentor Team", "t2": "Client Administration Team"}, "roles": []}


def _f(type_: str, **more: Any) -> dict[str, Any]:
    return {"type": type_, **more}


FIELDS: dict[str, dict[str, dict[str, Any]]] = {
    "CEngagement": {
        "name": _f("varchar"), "engagementStatus": _f("enum", options=["Submitted", "Assigned", "Active", "On-Hold", "Closed"]),
        "engagementStartDate": _f("date"), "meetingCadence": _f("enum", options=["", "Weekly", "Every two weeks", "Monthly"]),
        "mentoringFocusAreas": _f("multiEnum", options=["Marketing", "Finance", "Operations"]),
        "mentoringNeedsDescription": _f("wysiwyg"), "engagementNotes": _f("wysiwyg"),
        "holdEndDate": _f("date"), "closeDate": _f("date"), "closeReason": _f("enum", options=["", "Goals met"]),
        "mentorProfile": _f("link"), "assignedUsers": _f("linkMultiple"), "referringPartner": _f("link"),
    },
    "Account": {
        "name": _f("varchar"), "website": _f("url"), "phoneNumber": _f("phone"), "emailAddress": _f("email"),
        "industry": _f("enum", options=["", "Food service", "Retail"]),
        "billingAddressStreet": _f("text"), "billingAddressCity": _f("varchar"), "billingAddressState": _f("varchar"),
        "billingAddressPostalCode": _f("varchar"), "billingAddressCountry": _f("varchar"),
        "description": _f("text"), "assignedUsers": _f("linkMultiple"),
    },
    "CClientProfile": {
        "name": _f("varchar"), "legalEntityType": _f("enum", options=["", "LLC", "Sole proprietor", "S corporation"]),
        "stateOfFormation": _f("varchar"), "formationDate": _f("date"), "goToMarketDate": _f("date"),
        "industrySector": _f("enum", options=["", "Food service", "Retail"]), "numberOfEmployees": _f("int"),
        "fiscalYearEndMonth": _f("enum", options=["", "December", "June"]),
        "isHomeBased": _f("bool"), "federalEinOnFile": _f("bool"),
        "annualRevenueRange": _f("enum", options=["", "Under $100,000", "$100,000 to $500,000"]),
        "revenueTrend": _f("enum", options=["", "Growing", "Flat"]),
        "profitabilityStatus": _f("enum", options=["", "Profitable", "Break-even"]),
        "primaryCustomerType": _f("multiEnum", options=["Consumers", "Businesses"]),
        "geographicMarketReach": _f("enum", options=["", "Local", "Regional"]),
        "description": _f("text"), "assignedUsers": _f("linkMultiple"),
    },
    "Contact": {
        "salutationName": _f("enum", options=["", "Mr.", "Ms.", "Dr."]), "firstName": _f("varchar"),
        "lastName": _f("varchar"), "cPreferredName": _f("varchar"), "emailAddress": _f("email"),
        "phoneNumber": _f("phone"), "title": _f("varchar"), "cBirthday": _f("date"), "cSpouseName": _f("varchar"),
        "cContactType": _f("multiEnum", options=["Client", "Mentor", "Partner", "Sponsor"]),
        "addressStreet": _f("text"), "addressCity": _f("varchar"), "addressState": _f("varchar"),
        "addressPostalCode": _f("varchar"), "addressCountry": _f("varchar"),
        "cPreferredContactMethod": _f("enum", options=["", "Email", "Phone", "Text"]),
        "cNotificationPreference": _f("enum", options=["", "Email", "None"]),
        "doNotCall": _f("bool"), "cMarketingOptIn": _f("bool"), "cLinkedInProfile": _f("url"),
        "cEmploymentStatus": _f("enum", options=["", "Employed", "Retired"]), "assignedUsers": _f("linkMultiple"),
        "lastName_required": _f("varchar"),
    },
    "CMentorProfile": {
        "name": _f("varchar"), "mentorStatus": _f("enum", options=["Active", "Paused", "Inactive"]),
        "mentorType": _f("enum", options=["Mentor", "Member"]), "acceptingNewClients": _f("bool"),
        "publicProfile": _f("bool"), "mentorTitle": _f("varchar"), "mentorSummary": _f("text"),
        "areaOfExpertise": _f("multiEnum", options=["Marketing", "Finance", "Operations", "Sales"]),
        "industryExperience": _f("multiEnum", options=["Retail", "Food service", "Manufacturing"]),
        "mentorBusinessStagePref": _f("multiEnum", options=["Idea", "Start-up", "Growing", "Established"]),
        "fluentLanguages": _f("multiEnum", options=["English", "Spanish"]),
        "mentoringFocusAreas": _f("multiEnum", options=["Marketing", "Finance"]),
        "industrySector": _f("enum", options=["", "Retail"]),
        "preferredMeetingProvider": _f("enum", options=["Google Meet", "Zoom Personal Meeting"]),
        "zoomPersonalLink": _f("url"), "aboutMentor": _f("wysiwyg"), "mentorProfessionalBio": _f("wysiwyg"),
        "mentoringWhyInterested": _f("wysiwyg"), "description": _f("text"), "clientPreferences": _f("text"),
        "yearsOfExperience": _f("int"), "maximumClientCapacity": _f("int"), "mentorPauseStartDate": _f("date"),
        "mentorPauseEndDate": _f("date"), "mentorStartDate": _f("date"), "cbmEmail": _f("varchar"),
        "mentorStatusNotes": _f("text"), "totalLifetimeSessions": _f("int"), "totalSessionsLast30Days": _f("int"),
        "totalMentoringHours": _f("float"), "lastClientAssignedDate": _f("date"), "recordStatus": _f("enum", options=["Complete", "Incomplete"]),
        "ethicsAgreementAccepted": _f("bool"), "trainingCompleted": _f("bool"), "termsAccepted": _f("bool"),
        "duesStatus": _f("enum", options=["", "Paid", "Unpaid"]), "profilePhoto": _f("image"),
        "contactRecord": _f("link"), "assignedUser": _f("link"), "assignedUsers": _f("linkMultiple"),
    },
}
FIELDS["Contact"].pop("lastName_required")


def _mentor(mid: str, name: str, user: str, contact: str, **more: Any) -> dict[str, Any]:
    return {"id": mid, "name": name, "assignedUserId": user, "assignedUserName": name,
            "assignedUsersIds": [user], "assignedUsersNames": {user: name}, "mentorType": "Mentor",
            "mentorStatus": "Active", "recordStatus": "Complete", "acceptingNewClients": True,
            "publicProfile": True, "contactRecordId": contact, "contactRecordName": name,
            "cbmEmail": f"{user}@example.com", "profilePhotoId": None, "createdAt": "2021-03-15 14:00:00",
            "modifiedAt": "2026-12-01 14:00:00", "ethicsAgreementAccepted": True, "trainingCompleted": True,
            "termsAccepted": True, **more}


RECORDS: dict[str, dict[str, dict[str, Any]]] = {
    "CEngagement": {
        "E1": {"id": "E1", "name": "Riverside Bakery", "engagementStatus": "Active", "meetingCadence": "Every two weeks",
               "engagementClientId": "CP1", "engagementClientName": "Riverside Bakery",
               "clientOrganizationId": "A1", "clientOrganizationName": "Riverside Bakery LLC",
               "primaryEngagementContactId": "C1", "primaryEngagementContactName": "Rosa Rivera",
               "mentorProfileId": "mp-joe", "mentorProfileName": "Joe Mentor", "engagementStartDate": "2026-09-02",
               "lastContactDate": "2026-12-08 15:00:00", "totalSessions": 6, "totalSessionHours": 7,
               "totalSessionsLast30Days": 2, "mentoringFocusAreas": ["Marketing"],
               "mentoringNeedsDescription": "<p>A second shop, and how to pay for it.</p>",
               "engagementNotes": "", "createdAt": "2026-08-20 13:00:00", "assignedUsersIds": ["joe"],
               "assignedUsersNames": {"joe": "Joe Mentor"}},
        "E2": {"id": "E2", "name": "Lakeshore Cycles", "engagementStatus": "Submitted",
               "engagementClientId": None, "engagementClientName": "Lakeshore Cycles",
               "primaryEngagementContactId": "C2", "primaryEngagementContactName": "Sam Lake",
               "mentorProfileId": None, "mentorProfileName": None, "createdAt": "2026-12-10 13:00:00",
               "mentoringFocusAreas": ["Finance"], "mentoringNeedsDescription": "<p>Pricing repairs.</p>"},
    },
    "Account": {
        "A1": {"id": "A1", "name": "Riverside Bakery LLC", "website": "https://riversidebakery.example",
               "phoneNumber": "+12165550111", "emailAddress": "hello@riversidebakery.example",
               "industry": "Food service", "billingAddressStreet": "410 River Rd", "billingAddressCity": "Lakewood",
               "billingAddressState": "OH", "billingAddressPostalCode": "44107", "assignedUsersIds": ["joe"]},
    },
    "CClientProfile": {
        "CP1": {"id": "CP1", "name": "Riverside Bakery", "linkedCompanyId": "A1", "linkedCompanyName": "Riverside Bakery LLC",
                "legalEntityType": "LLC", "stateOfFormation": "Ohio", "formationDate": "2018-01-01",
                "goToMarketDate": "2018-04-14", "industrySector": "Food service", "numberOfEmployees": 9,
                "isHomeBased": False, "federalEinOnFile": True, "annualRevenueRange": "$100,000 to $500,000",
                "revenueTrend": "Growing", "profitabilityStatus": "Profitable", "primaryCustomerType": ["Consumers"],
                "geographicMarketReach": "Local", "description": "Open a second shop.", "assignedUsersIds": ["joe"]},
    },
    "Contact": {
        "C1": {"id": "C1", "name": "Rosa Rivera", "salutationName": "Ms.", "firstName": "Rosa", "lastName": "Rivera",
               "emailAddress": "rosa@riversidebakery.example", "phoneNumber": "+12165550112", "title": "Owner",
               "cBirthday": "1979-06-14", "cContactType": ["Client"], "addressCity": "Lakewood", "addressState": "OH",
               "cPreferredContactMethod": "Email", "accountId": "A1", "accountName": "Riverside Bakery LLC",
               "assignedUsersIds": ["joe"]},
        "C3": {"id": "C3", "name": "Luis Rivera", "firstName": "Luis", "lastName": "Rivera",
               "emailAddress": "luis@riversidebakery.example", "phoneNumber": "+12165550113", "title": "Head baker",
               "cBirthday": None, "cContactType": ["Client"], "addressCity": "Cleveland", "addressState": "OH",
               "cPreferredContactMethod": "Phone", "accountId": "A1", "assignedUsersIds": ["joe"]},
        "C2": {"id": "C2", "name": "Sam Lake", "firstName": "Sam", "lastName": "Lake",
               "emailAddress": "sam@lakeshorecycles.example", "phoneNumber": "+12165550114",
               "accountName": "Lakeshore Cycles", "title": "Owner"},
        "c-joe": {"id": "c-joe", "name": "Joe Mentor", "firstName": "Joe", "lastName": "Mentor",
                  "emailAddress": "joe.personal@example.com", "phoneNumber": "+12165550123",
                  "addressStreet": "1234 Main St", "addressCity": "Lakewood", "addressState": "OH",
                  "addressPostalCode": "44107", "cBirthday": "1958-06-14", "cSpouseName": "Pat",
                  "cContactType": ["Mentor"], "assignedUsersIds": ["joe"]},
        "c-dana": {"id": "c-dana", "name": "Dana Okafor", "firstName": "Dana", "lastName": "Okafor",
                   "emailAddress": "dana.personal@example.com", "phoneNumber": "+12165550134",
                   "addressCity": "Shaker Heights", "addressState": "OH", "cContactType": ["Mentor"]},
        "c-lee": {"id": "c-lee", "name": "Lee Park", "firstName": "Lee", "lastName": "Park",
                  "emailAddress": "lee.personal@example.com", "phoneNumber": "+12165550135",
                  "addressCity": "Cleveland", "addressState": "OH", "cContactType": ["Mentor"]},
    },
    "CMentorProfile": {
        "mp-joe": _mentor(
            "mp-joe", "Joe Mentor", "joe", "c-joe", mentorTitle="Retail and marketing mentor",
            mentorSummary="Thirty years of running and growing neighbourhood shops.",
            areaOfExpertise=["Marketing", "Sales"], industryExperience=["Retail", "Food service"],
            aboutMentor="<p>Joe ran three bakeries before he joined us.</p>", yearsOfExperience=30,
            maximumClientCapacity=4, mentorBusinessStagePref=["Start-up", "Growing"], fluentLanguages=["English"],
            preferredMeetingProvider="Zoom Personal Meeting", zoomPersonalLink="https://zoom.example/j/5550123",
            mentorStatusNotes="Prefers to meet in the afternoon.", totalLifetimeSessions=48,
            totalSessionsLast30Days=3, totalMentoringHours=52.5, mentorStartDate="2021-03-15",
            mentorProfessionalBio="<p>Founder, then area manager.</p>",
            mentoringWhyInterested="<p>Someone did it for me.</p>",
            description="Sailing on the lake, two grandchildren, slow bread.",
            clientPreferences=("Shops and food businesses with a storefront.\n"
                               "Owners in their first three years.\n"
                               "Not franchises, and not more than one client at a time in the same trade."),
            lastClientAssignedDate="2026-09-02"),
        "mp-dana": _mentor(
            "mp-dana", "Dana Okafor", "dana", "c-dana", mentorTitle="Finance mentor",
            areaOfExpertise=["Finance"], industryExperience=["Manufacturing"], yearsOfExperience=22,
            maximumClientCapacity=3, clientPreferences="Manufacturers and trades.\nHappy to take a turnaround.",
            mentorStartDate="2022-05-01", mentorPauseStartDate="2027-02-01", mentorPauseEndDate="2027-03-15"),
        "mp-lee": _mentor(
            "mp-lee", "Lee Park", "lee", "c-lee", mentorTitle="Operations mentor",
            areaOfExpertise=["Operations"], industryExperience=["Retail"], yearsOfExperience=15,
            maximumClientCapacity=2, clientPreferences=None, mentorStartDate="2023-02-10"),
    },
    "User": {
        "joe": {"id": "joe", "userName": "joe.mentor", "name": "Joe Mentor", "firstName": "Joe", "lastName": "Mentor",
                "cLinkedContactId": "c-joe", "teamsNames": {"t1": "Mentor Team"}},
    },
}
RELATED: dict[tuple[str, str, str], list[tuple[str, str]]] = {
    ("CEngagement", "E1", "engagementContacts"): [("Contact", "C1"), ("Contact", "C3")],
    ("CEngagement", "E2", "engagementContacts"): [("Contact", "C2")],
    ("CMentorProfile", "mp-joe", "engagements1"): [("CEngagement", "E1")],
}


class Crm:
    """The slice of the CRM the three screens read and write, in memory. A
    call the preview has no answer for is refused, and the page degrades as
    it would on a refused read."""

    def _fields(self, entity: str) -> dict[str, Any]:
        fields = dict(FIELDS.get(entity, {}))
        if _absent.get():
            for name in NEW_FIELDS.get(entity, ()):
                fields.pop(name, None)
        return fields

    def _shown(self, entity: str, rec: dict[str, Any]) -> dict[str, Any]:
        gone = NEW_FIELDS.get(entity, set()) if _absent.get() else set()
        return {k: v for k, v in rec.items() if k not in gone}

    async def metadata(self, key: str) -> Any:
        parts = key.split(".")
        if len(parts) >= 3 and parts[0] == "entityDefs" and parts[2] == "fields":
            fields = self._fields(parts[1])
            return fields if len(parts) == 3 else fields.get(parts[3])
        if len(parts) >= 3 and parts[0] == "entityDefs" and parts[2] == "links":
            links = {n: d for n, d in FIELDS.get(parts[1], {}).items() if d["type"] in ("link", "linkMultiple")}
            return links if len(parts) == 3 else links.get(parts[3])
        return None

    async def metadata_enum_options(self, entity: str, field: str) -> list[str] | None:
        return (self._fields(entity).get(field) or {}).get("options")

    async def app_user(self) -> dict[str, Any]:
        table = {e: {"read": "all", "edit": "all", "create": "yes"} for e in FIELDS}
        return {"user": {"id": USER["userId"], "teamsNames": USER["teamsNames"]}, "acl": {"table": table}}

    async def action(self, method: str, path: str, payload: Any = None) -> Any:
        if path == "App/user":
            return await self.app_user()
        raise EspoError(f"{method} {path} failed: HTTP 404 (not in the preview)")

    async def i18n(self, scope: str) -> dict[str, Any]:
        return {scope: {"fields": {"clientPreferences": "Client Preferences", "goToMarketDate": "Go To Market Date"}}}

    async def layout(self, entity: str, name: str = "list") -> Any:
        if entity == "CMentorProfile" and name == "detail":
            return [{"customLabel": "Overview", "rows": [[{"name": "name"}, {"name": "mentorStatus"}],
                                                          [{"name": "areaOfExpertise"}, {"name": "industryExperience"}]]}]
        return [{"name": "name", "link": True}]

    async def get(self, entity: str, record_id: str, select: str | None = None) -> dict[str, Any]:
        rec = RECORDS.get(entity, {}).get(record_id)
        if rec is None:
            raise EspoError(f"GET {entity}/{record_id} failed: HTTP 404")
        return self._shown(entity, dict(rec))

    async def list(self, entity: str, **kw: Any) -> dict[str, Any]:
        rows = [self._shown(entity, dict(r)) for r in RECORDS.get(entity, {}).values()]
        for clause in kw.get("where") or []:
            attr, kind, value = clause.get("attribute"), clause.get("type"), clause.get("value")
            if kind == "equals":
                rows = [r for r in rows if r.get(attr) == value]
            elif kind == "in":
                rows = [r for r in rows if r.get(attr) in (value or [])]
            elif kind == "isTrue":
                rows = [r for r in rows if r.get(attr)]
        rows = rows[kw.get("offset", 0) or 0:]
        return {"list": rows, "total": len(rows)}

    async def list_related(self, entity: str, record_id: str, link: str, **kw: Any) -> dict[str, Any]:
        rows = [self._shown(e, dict(RECORDS[e][i])) for e, i in RELATED.get((entity, record_id, link), [])]
        return {"list": rows, "total": len(rows)}

    async def update(self, entity: str, record_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        rec = RECORDS.get(entity, {}).get(record_id)
        if rec is None:
            raise EspoError(f"PUT {entity}/{record_id} failed: HTTP 404")
        kept = dict(payload)
        if _refused.get() and entity == "Contact":
            kept.pop("cBirthday", None)      # a role's field rule: HTTP 200, nothing stored
        rec.update(kept)
        if entity == "Contact" and ("firstName" in kept or "lastName" in kept):
            rec["name"] = " ".join(x for x in (rec.get("firstName"), rec.get("lastName")) if x)
        return {"id": record_id}

    async def create(self, entity: str, payload: dict[str, Any]) -> dict[str, Any]:
        rid = f"new{len(RECORDS.setdefault(entity, {})) + 1}"
        RECORDS[entity][rid] = {"id": rid, **payload}
        return {"id": rid}

    async def relate(self, entity: str, record_id: str, link: str, related_id: str) -> None:
        RELATED.setdefault((entity, record_id, link), []).append(("Contact", related_id))

    async def unrelate(self, entity: str, record_id: str, link: str, related_id: str) -> None:
        RELATED[(entity, record_id, link)] = [p for p in RELATED.get((entity, record_id, link), [])
                                              if p[1] != related_id]

    def __getattr__(self, name: str) -> Any:
        async def refused(*args: Any, **kw: Any) -> Any:
            raise EspoError(f"{name} failed: HTTP 403 (not in the preview)")
        return refused


class _Choices(BaseHTTPMiddleware):
    """``?fields=absent|present`` and ``?birthday=refused|kept`` on a page are
    kept in a cookie, so the page's own requests see the same CRM."""

    async def dispatch(self, request, call_next):
        q, cookies = request.query_params, request.cookies
        fields = q.get("fields") or cookies.get("fa_fields") or "present"
        birthday = q.get("birthday") or cookies.get("fa_birthday") or "kept"
        _absent.set(fields == "absent")
        _refused.set(birthday == "refused")
        response = await call_next(request)
        if "fields" in q:
            response.set_cookie("fa_fields", fields, path="/")
        if "birthday" in q:
            response.set_cookie("fa_birthday", birthday, path="/")
        response.headers["Cache-Control"] = "no-store"
        return response


def build():
    from assignments import auth, espo_user
    from core.app import create_app
    from core.config import get_settings
    from forms import info_request

    get_settings.cache_clear()
    app = create_app([info_request.SPEC])
    crm = Crm()

    def who(request: Any, key: Any = None) -> dict[str, Any]:
        # A fresh stamp, so the application never asks a CRM who this is.
        return dict(USER, refreshedAt=time.time())

    def client(settings: Any, user: Any) -> Crm:
        return crm

    # Every module that took the sign-in check or the as-the-user client by
    # name gets the preview's.
    real_user, real_client = auth.current_user, espo_user.client_for
    for module in list(sys.modules.values()):
        for attr, real, fake in (("current_user", real_user, who), ("client_for", real_client, client)):
            if getattr(module, attr, None) is real:
                setattr(module, attr, fake)
    app.add_middleware(_Choices)
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    base = f"http://localhost:{args.port}"
    print("The three field additions, as Joe Mentor (also on the Client Administration Team):")
    print(f"  {base}/mentorsessions/record/E1?tab=details&fields=present   Client Management, the Details tab")
    print(f"  {base}/mentorprofile/?fields=present                         My Profile, Mentoring preferences")
    print(f"  {base}/assignments/?fields=present                           Client Administration, Review Mentors")
    print("On a CRM without the three fields:")
    print(f"  {base}/mentorsessions/record/E1?tab=details&fields=absent")
    print(f"  {base}/mentorprofile/?fields=absent")
    print(f"  {base}/assignments/?fields=absent")
    print("A contact's Birthday dropped by the CRM, as a role's field rule would:")
    print(f"  {base}/mentorsessions/record/E1?tab=details&fields=present&birthday=refused")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
