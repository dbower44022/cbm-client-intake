"""A local copy of "ask a client for feedback" (rulings FS1 to FS8), for review.

Runs the real application (its own routers, services, pages and scripts, with
the UI standards switches on) over a small CRM and an application database
kept in memory. Nothing here touches a live system: no CRM, no database, no
sign-in, and **no email is ever sent**. What would be sent is captured and
shown at ``/preview/outbox``, exactly as it would go.

Start it (from the repository root)::

    uv run python scripts/dev/feedback_send_preview.py

It prints its links. The sample engagements, each a case, as Joe Mentor in
Client Management:

- **Riverside Bakery**: one client contact, nothing out.
- **Lakewood Cycles**: several contacts; one opted out of email, one with no
  address, one a member of the organization, one on the training domain.
- **Harbor Street Coffee**: a survey waiting, sent by the mentor, with one
  reminder already gone.
- **Northside Print Shop**: an automatic survey waiting (after the third
  session).
- **Brightline Bakehouse**: answered surveys, one flagged for follow-up and
  not opened yet (the home page's Reminders row), an expired survey and a
  cancelled one.
- **Cedar Lane Books**: a closed engagement whose open survey was replaced
  by the closing survey (ruling FS9).

Mentor Administration, as Sam Staff, has the same pop-up for Joe Mentor from
the shared mailbox. The home page, as Joe Mentor, has the Reminders row.

``?email=off`` on a link shows a system that cannot send email (kept in a
cookie until ``?email=on``). ``/preview/reset`` puts the sample data back.
``--plain`` starts it with the UI standards switches off, which shows this
feature's own pop-up in place of the shared one.
"""
from __future__ import annotations

import argparse
import asyncio
import contextvars
import copy
import html
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

PORT = 8996
EMAIL_OFF: contextvars.ContextVar[bool] = contextvars.ContextVar("fb_preview_email_off", default=False)
OUTBOX: list[dict[str, Any]] = []

JOE = {"userId": "u-joe", "userName": "joe.mentor", "name": "Joe Mentor", "isAdmin": False,
       "token": "preview-joe", "teams": ["Mentor Team"], "teamsNames": {"t1": "Mentor Team"},
       "roles": []}
SAM = {"userId": "u-sam", "userName": "sam.staff", "name": "Sam Staff", "isAdmin": False,
       "token": "preview-sam", "teams": ["Mentor Administration Team"],
       "teamsNames": {"t2": "Mentor Administration Team"}, "roles": []}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _ago(**kw: float) -> str:
    return (_now() - timedelta(**kw)).strftime("%Y-%m-%d %H:%M:%S")


def _f(type_: str, **more: Any) -> dict[str, Any]:
    return {"type": type_, **more}


FIELDS: dict[str, dict[str, dict[str, Any]]] = {
    "CEngagement": {
        "name": _f("varchar"),
        "engagementStatus": _f("enum", options=["Submitted", "Pending Acceptance", "Assigned", "Active",
                                                "On-Hold", "Completed", "Inactive", "Abandoned"]),
        "engagementStartDate": _f("date"), "meetingCadence": _f("enum", options=["", "Monthly"]),
        "mentoringFocusAreas": _f("multiEnum", options=["Marketing", "Finance", "Operations"]),
        "mentoringNeedsDescription": _f("wysiwyg"), "engagementNotes": _f("wysiwyg"),
        "mentorProfile": _f("link"), "assignedUsers": _f("linkMultiple"),
    },
    "Contact": {
        "firstName": _f("varchar"), "lastName": _f("varchar"), "emailAddress": _f("email"),
        "phoneNumber": _f("phone"), "title": _f("varchar"),
        "cContactType": _f("multiEnum", options=["Client", "Mentor", "Partner", "Sponsor"]),
        "assignedUsers": _f("linkMultiple"),
    },
    "CMentorProfile": {
        "name": _f("varchar"), "mentorStatus": _f("enum", options=["Active", "Paused", "Inactive"]),
        "mentorType": _f("enum", options=["Mentor", "Member"]), "cbmEmail": _f("varchar"),
        "recordStatus": _f("enum", options=["Complete", "Incomplete"]),
        "maximumClientCapacity": _f("int"), "assignedUser": _f("link"),
        "assignedUsers": _f("linkMultiple"), "contactRecord": _f("link"),
    },
    "CSurveyResponse": {
        "recommendScore": _f("int"),
        "moment": _f("enum", options=["", "Engagement Closed", "Session Milestone", "Event",
                                      "Evaluation Released", "On Demand"]),
    },
    "Account": {"name": _f("varchar")},
    "CClientProfile": {"name": _f("varchar")},
    "CSession": {"name": _f("varchar"), "status": _f("enum", options=["Scheduled", "Completed"])},
}

ENGAGEMENTS = (
    ("E1", "Riverside Bakery", "Active", "c-maria", "Maria Lopez"),
    ("E2", "Lakewood Cycles", "Active", "c-dev", "Dev Shah"),
    ("E3", "Harbor Street Coffee", "Active", "c-nora", "Nora Kim"),
    ("E4", "Northside Print Shop", "Active", "c-sam", "Sam Reed"),
    ("E5", "Brightline Bakehouse", "Active", "c-dana", "Dana Whitcomb"),
    ("E6", "Cedar Lane Books", "Completed", "c-ruth", "Ruth Adler"),
)
CONTACTS = (
    ("c-maria", "Maria Lopez", "maria@riversidebakery.example", "E1", {}),
    ("c-dev", "Dev Shah", "dev@lakewoodcycles.example", "E2", {}),
    ("c-priya", "Priya Shah", "priya@lakewoodcycles.example", "E2", {"emailAddressIsOptedOut": True}),
    ("c-tom", "Tom Reed", "", "E2", {}),
    ("c-ann", "Ann Advisor", "ann@samplementors.example", "E2", {"cContactType": ["Mentor"]}),
    ("c-pat", "Pat Trainee", "pat@training.test", "E2", {}),
    ("c-lin", "Lin Park", "lin@lakewoodcycles.example", "E2", {}),
    ("c-nora", "Nora Kim", "nora@harborstreet.example", "E3", {}),
    ("c-sam", "Sam Reed", "sam@northsideprint.example", "E4", {}),
    ("c-dana", "Dana Whitcomb", "dana@brightline.example", "E5", {}),
    ("c-ruth", "Ruth Adler", "ruth@cedarlanebooks.example", "E6", {}),
)


def _sample() -> tuple[dict[str, dict[str, dict[str, Any]]], dict[tuple[str, str, str], list[str]]]:
    data: dict[str, dict[str, dict[str, Any]]] = {
        "CEngagement": {}, "Contact": {}, "CSurveyResponse": {}, "CSession": {}, "Account": {},
        "CClientProfile": {}, "Note": {}, "CActionLog": {}, "Email": {},
        "CMentorProfile": {"mp-joe": {
            "id": "mp-joe", "name": "Joe Mentor", "assignedUserId": "u-joe", "assignedUserName": "Joe Mentor",
            "assignedUsersIds": ["u-joe"], "assignedUsersNames": {"u-joe": "Joe Mentor"},
            "mentorType": "Mentor", "mentorStatus": "Active", "recordStatus": "Complete",
            "acceptingNewClients": True, "cbmEmail": "joe.mentor@samplementors.example",
            "contactRecordId": "c-joe", "contactRecordName": "Joe Mentor", "maximumClientCapacity": 6,
            "createdAt": "2021-03-15 14:00:00", "modifiedAt": _ago(days=10)}},
        "User": {"u-joe": {"id": "u-joe", "userName": "joe.mentor", "name": "Joe Mentor",
                           "emailAddress": "joe.mentor@samplementors.example"},
                 "u-sam": {"id": "u-sam", "userName": "sam.staff", "name": "Sam Staff"}},
        "Preferences": {"u-joe": {"id": "u-joe", "signature": (
            "<p>Joe Mentor<br>Volunteer mentor, Sample Business Mentors<br>(216) 555-0123</p>")}},
    }
    related: dict[tuple[str, str, str], list[str]] = {("CMentorProfile", "mp-joe", "engagements1"): []}
    for eid, name, status, contact, contact_name in ENGAGEMENTS:
        data["CEngagement"][eid] = {
            "id": eid, "name": name, "engagementStatus": status, "engagementClientName": name,
            "engagementClientId": "cp-" + eid, "clientOrganizationName": name,
            "clientOrganizationId": "acc-" + eid, "primaryEngagementContactId": contact,
            "primaryEngagementContactName": contact_name, "mentorProfileId": "mp-joe",
            "mentorProfileName": "Joe Mentor", "engagementAssignedDate": _ago(days=120)[:10],
            "engagementStartDate": _ago(days=110)[:10], "lastContactDate": _ago(days=4),
            "createdAt": _ago(days=130), "meetingCadence": "Monthly", "mentoringFocusAreas": ["Marketing"],
            "mentoringNeedsDescription": "<p>Help with a first marketing plan.</p>", "engagementNotes": "",
            "assignedUsersIds": ["u-joe"], "assignedUsersNames": {"u-joe": "Joe Mentor"},
            "totalSessions": 4, "totalSessionHours": 4, "totalSessionsLast30Days": 1}
        data["Account"]["acc-" + eid] = {"id": "acc-" + eid, "name": name}
        data["CClientProfile"]["cp-" + eid] = {"id": "cp-" + eid, "name": name,
                                               "linkedCompanyId": "acc-" + eid}
        related[("CEngagement", eid, "engagementContacts")] = []
        related[("CMentorProfile", "mp-joe", "engagements1")].append(eid)
    for cid, name, email, eid, extra in CONTACTS:
        first, last = name.split(" ", 1)
        data["Contact"][cid] = {"id": cid, "name": name, "firstName": first, "lastName": last,
                                "emailAddress": email, "phoneNumber": "+12165550123", "title": "Owner",
                                "cContactType": ["Client"], "accountId": "acc-" + eid,
                                "assignedUsersIds": ["u-joe"], **extra}
        related[("CEngagement", eid, "engagementContacts")].append(cid)
    data["Contact"]["c-joe"] = {"id": "c-joe", "name": "Joe Mentor", "firstName": "Joe",
                                "lastName": "Mentor", "emailAddress": "joe.personal@example.com",
                                "cContactType": ["Mentor"]}
    return data, related


def _match(row: dict[str, Any], clause: dict[str, Any]) -> bool:
    kind, attr, value = clause.get("type"), clause.get("attribute"), clause.get("value")
    if kind == "or":
        return any(_match(row, c) for c in value or [])
    if kind == "and":
        return all(_match(row, c) for c in value or [])
    have = row.get(attr)
    if kind == "equals":
        return have == value
    if kind == "notEquals":
        return have != value
    if kind == "in":
        return have in (value or [])
    if kind == "notIn":
        return have not in (value or [])
    if kind == "isTrue":
        return bool(have)
    if kind == "isFalse":
        return not have
    if kind == "isNull":
        return have in (None, "")
    if kind == "isNotNull":
        return have not in (None, "")
    if kind in ("after", "greaterThan", "greaterThanOrEquals"):
        return bool(have) and str(have) > str(value)
    if kind in ("before", "lessThan", "lessThanOrEquals"):
        return bool(have) and str(have) < str(value)
    return True


class Crm:
    """The slice of the CRM these screens read and write, in memory. A call
    the preview has no answer for is refused, and the page degrades as it
    would on a refused read."""

    def __init__(self) -> None:
        self.data, self.related = _sample()
        self.seq = 100

    async def metadata(self, key: str) -> Any:
        parts = key.split(".")
        if len(parts) >= 3 and parts[0] == "entityDefs" and parts[2] == "fields":
            fields = FIELDS.get(parts[1])
            if fields is None:
                return None
            return fields if len(parts) == 3 else fields.get(parts[3])
        if len(parts) >= 3 and parts[0] == "entityDefs" and parts[2] == "links":
            links = {n: d for n, d in FIELDS.get(parts[1], {}).items()
                     if d["type"] in ("link", "linkMultiple")}
            return links if len(parts) == 3 else links.get(parts[3])
        return None

    async def metadata_enum_options(self, entity: str, field: str) -> Any:
        return (FIELDS.get(entity, {}).get(field) or {}).get("options")

    async def app_user(self) -> dict[str, Any]:
        table = {e: {"read": "all", "edit": "all", "create": "yes"} for e in FIELDS}
        return {"user": {"id": JOE["userId"], "teamsNames": JOE["teamsNames"]}, "acl": {"table": table}}

    async def action(self, method: str, path: str, payload: Any = None) -> Any:
        from core.espo import EspoError

        if path == "App/user":
            return await self.app_user()
        raise EspoError(f"{method} {path} failed: HTTP 404 (not in the preview)")

    async def i18n(self, scope: str) -> dict[str, Any]:
        return {scope: {"fields": {}}}

    async def layout(self, entity: str, name: str = "list") -> Any:
        return [{"name": "name", "link": True}]

    async def get(self, entity: str, record_id: str, select: Any = None, **kw: Any) -> dict[str, Any]:
        from core.espo import EspoError

        row = self.data.get(entity, {}).get(record_id)
        if row is None:
            raise EspoError(f"GET {entity}/{record_id} failed: HTTP 404")
        return copy.deepcopy(row)

    async def list(self, entity: str, where: Any = None, select: Any = None, max_size: int = 200,
                   offset: int = 0, order_by: Any = None, order: Any = None, **kw: Any) -> dict[str, Any]:
        rows = [copy.deepcopy(r) for r in self.data.get(entity, {}).values()
                if all(_match(r, c) for c in (where or []))]
        if order_by:
            rows.sort(key=lambda r: str(r.get(order_by) or ""), reverse=(order == "desc"))
        return {"list": rows[offset:offset + max_size], "total": len(rows)}

    async def list_related(self, entity: str, record_id: str, link: str, **kw: Any) -> dict[str, Any]:
        rows = []
        for rid in self.related.get((entity, record_id, link), []):
            for table in self.data.values():
                if rid in table:
                    rows.append(copy.deepcopy(table[rid]))
                    break
        return {"list": rows, "total": len(rows)}

    async def create(self, entity: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.seq += 1
        rid = f"n{self.seq}"
        row = {"id": rid, **copy.deepcopy(payload)}
        if entity == "CSurveyResponse":
            for field, source in (("contact", "Contact"), ("engagement", "CEngagement"),
                                  ("mentorProfile", "CMentorProfile")):
                linked = self.data.get(source, {}).get(payload.get(field + "Id") or "")
                if linked:
                    row[field + "Name"] = linked.get("name")
        self.data.setdefault(entity, {})[rid] = row
        return {"id": rid}

    async def update(self, entity: str, record_id: str, payload: dict[str, Any], **kw: Any) -> dict[str, Any]:
        self.data[entity][record_id].update(copy.deepcopy(payload))
        return {"id": record_id}

    async def relate(self, *a: Any, **kw: Any) -> bool:
        return True

    async def unrelate(self, *a: Any, **kw: Any) -> bool:
        return True

    def __getattr__(self, name: str) -> Any:
        async def refused(*args: Any, **kw: Any) -> Any:
            from core.espo import EspoError

            raise EspoError(f"{name} failed: HTTP 403 (not in the preview)")
        return refused


CRM = Crm()


async def _seed(store: Any, links: Any) -> None:
    """The surveys already sent, and their answers, for each sample case."""
    from feedback import config as cfg
    from feedback.purpose import surveys
    from surveys.answers import answers_json
    from surveys.definitions import latest

    loaded = surveys()

    async def link(eid: str, contact: str, *, days_ago: float, moment: str, by: str = "",
                   survey_key: str = cfg.SURVEY_MENTORING, created_by: str = "feedback sweep",
                   key: str = "") -> dict[str, Any]:
        at = _now() - timedelta(days=days_ago)
        c = CRM.data["Contact"][contact]
        data = {"engagement_id": eid, "mentor_profile_id": "mp-joe", "survey_key": survey_key,
                "moment": moment, "contact_id": contact, "email": c["emailAddress"], "name": c["name"]}
        if by:
            data.update(sent_by=by, sent_by_name="Joe Mentor" if by == "mentor" else "Sam Staff")
        key = key or f"seed:{eid}:{contact}:{days_ago}"
        await store.claim(key, moment=moment, survey_key=survey_key, entity_type="CEngagement",
                          record_id=eid, email=c["emailAddress"], contact_id=contact,
                          created_by=created_by, now=at)
        made = await links.create_link(
            purpose=cfg.PURPOSE, entity_type="CEngagement", record_id=eid, data=data,
            display_name=CRM.data["CEngagement"][eid]["name"], created_by=created_by, days=30,
            surveys=[(survey_key, latest(loaded, survey_key).ref, None)], now=at)
        await store.finish(key, "sent", link_id=made["id"], now=at)
        return made

    async def answer(made: dict[str, Any], *, days_ago: float, answers: dict[str, Any],
                     rid: str) -> None:
        at = _now() - timedelta(days=days_ago)
        data = made["data"]
        survey = latest(loaded, data["survey_key"])
        await links.set_consent(made["id"], at)
        await links.submit(made["id"], data["survey_key"], answers, "seed-" + rid, at)
        score = answers.get("recommend")
        CRM.data["CSurveyResponse"][rid] = {
            "id": rid, "name": f"{cfg.survey_title(survey.key)} — {data['name']}",
            "surveyKey": survey.key, "surveyVersion": survey.ref, "moment": data["moment"],
            "recommendScore": score, "needsFollowUp": bool(cfg.follow_up_reasons(answers)),
            "followUpDone": False, "submittedAt": at.strftime("%Y-%m-%d %H:%M:%S"),
            "contactId": data["contact_id"], "contactName": data["name"],
            "engagementId": made["record_id"],
            "engagementName": CRM.data["CEngagement"][made["record_id"]]["name"],
            "mentorProfileId": "mp-joe", "mentorProfileName": "Joe Mentor",
            "answers": answers_json(survey, answers), "assignedUsersIds": ["u-joe"]}

    # Harbor Street Coffee: waiting, sent by the mentor, one reminder gone.
    mine = await link("E3", "c-nora", days_ago=6, moment=cfg.MOMENT_ON_DEMAND, by="mentor",
                      created_by="joe.mentor")
    at = _now() - timedelta(days=2)
    await store.claim("remind:seed", moment=cfg.MOMENT_REMINDER, survey_key=cfg.SURVEY_MENTORING,
                      entity_type="CEngagement", record_id="E3", email="nora@harborstreet.example",
                      contact_id="c-nora", created_by="joe.mentor", now=at)
    await store.finish("remind:seed", "sent", link_id=mine["id"], now=at)
    # Northside Print Shop: an automatic survey waiting.
    await link("E4", "c-sam", days_ago=3, moment=cfg.MOMENT_SESSIONS, key="sessions:E4")
    # Brightline Bakehouse: answered (one flagged, not opened yet), expired, cancelled.
    good = await link("E5", "c-dana", days_ago=70, moment=cfg.MOMENT_SESSIONS, key="sessions:E5")
    await answer(good, days_ago=68, rid="r-good", answers={
        "recommend": 9, "mentor_responsive": "Yes", "mentor_understands": "Yes",
        "made_progress": "Yes", "most_helpful": "Joe helped me price my wholesale orders."})
    await link("E5", "c-dana", days_ago=45, moment=cfg.MOMENT_ON_DEMAND, created_by="joe.mentor")
    gone = await link("E5", "c-dana", days_ago=12, moment=cfg.MOMENT_ON_DEMAND, by="staff",
                      created_by="sam.staff")
    await links.end_link(gone["id"], _now() - timedelta(days=11))
    # Cedar Lane Books: the engagement closed while the mentor's survey was
    # still open, so the closing survey replaced it (ruling FS9).
    earlier = await link("E6", "c-ruth", days_ago=5, moment=cfg.MOMENT_ON_DEMAND, by="mentor",
                         created_by="joe.mentor")
    closing = await link("E6", "c-ruth", days_ago=1, moment=cfg.MOMENT_CLOSED, key="closed:E6")
    await links.end_link(earlier["id"], _now() - timedelta(days=1))
    await links.extend_link(earlier["id"], {**earlier["data"], "replaced_by": "closing",
                                            "replaced_by_link": closing["id"]})
    low = await link("E5", "c-dana", days_ago=9, moment=cfg.MOMENT_ON_DEMAND, by="mentor",
                     created_by="joe.mentor")
    await answer(low, days_ago=1, rid="r-low", answers={
        "recommend": 4, "mentor_responsive": "No", "made_progress": "Yes",
        "do_better": "I waited two weeks for an answer to my last email.", "contact_me": "Yes"})


def build(plain: bool = False):
    os.environ.setdefault("SESSION_SECRET", "feedback-send-preview")
    os.environ.setdefault("SESSION_COOKIE_SECURE", "false")
    os.environ.setdefault("ORGANIZATION_NAME", "Sample Business Mentors")
    os.environ.setdefault("ORGANIZATION_ABBREVIATION", "SBM")
    os.environ.setdefault("MENTOR_EMAIL_DOMAIN", "samplementors.example")
    os.environ.setdefault("SANDBOX_ADDRESS_DOMAIN", "training.test")
    os.environ.setdefault("OPS_MAILBOX", "info@samplementors.example")
    os.environ.setdefault("APP_BASE_URL", f"http://localhost:{os.environ.get('FB_PREVIEW_PORT', PORT)}")
    for name in ("FEEDBACK_SURVEYS", "HOME_V2"):
        os.environ.setdefault(name, "true")
    if not plain:
        for name in ("UI_LOOK", "UI_POPUPS", "UI_HEADER", "UI_GRIDS", "UI_SESSIONS"):
            os.environ.setdefault(name, "true")

    from fastapi import Request
    from fastapi.responses import HTMLResponse, RedirectResponse

    import feedback.runtime as fb_runtime
    from assignments import auth, espo_user
    from core.app import create_app
    from core.config import get_settings
    from feedback import channels, flow, sending
    from forms import info_request
    from tests.feedback_fakes import MemoryFeedbackStore
    from tests.survey_fakes import MemoryStore

    get_settings.cache_clear()
    app = create_app([info_request.SPEC])

    def fresh() -> None:
        CRM.__init__()
        OUTBOX.clear()
        store, links = MemoryFeedbackStore(), MemoryStore()
        fb_runtime.use(feedback=store, surveys=links)
        app.state.survey_store = links
        asyncio.run(_seed(store, links))

    fresh()
    app.state.evaluation_client = lambda: CRM      # a submitted survey is written to the sample CRM

    def who(request: Any, key: Any = None) -> dict[str, Any]:
        # A fresh stamp, so the application never asks a CRM who this is.
        # Mentor Administration, and what its pages ask for, is Sam Staff;
        # everything else is Joe Mentor.
        path = getattr(getattr(request, "url", None), "path", "") or ""
        headers = getattr(request, "headers", None) or {}
        came_from = headers.get("referer", "") if hasattr(headers, "get") else ""
        staff = path.startswith("/mentoradmin") or "/mentoradmin/" in came_from
        person = SAM if staff else JOE
        return dict(person, refreshedAt=time.time())

    def client(settings: Any, user: Any) -> Crm:
        return CRM

    real_user, real_client = auth.current_user, espo_user.client_for
    for module in list(sys.modules.values()):
        for attr, real, fake in (("current_user", real_user, who), ("client_for", real_client, client)):
            if getattr(module, attr, None) is real:
                setattr(module, attr, fake)

    # The home page re-reads a member's teams from the CRM when it opens;
    # here it keeps the sample person's.
    async def same_membership(settings: Any, user: dict[str, Any]) -> dict[str, Any]:
        return user

    real_refresh = auth.refresh_membership
    for module in list(sys.modules.values()):
        if getattr(module, "refresh_membership", None) is real_refresh:
            setattr(module, "refresh_membership", same_membership)

    # No email leaves this computer: both channels write to the outbox.
    def capture(kind: str, sender: str, to: str, subject: str, body: str) -> None:
        OUTBOX.append({"at": _now(), "kind": kind, "from": sender, "to": to, "subject": subject,
                       "body": body})

    async def mentor_channel(settings: Any, crm: Any, user: dict[str, Any], **kw: Any) -> flow.Channel:
        mailbox = "joe.mentor@samplementors.example"

        async def send(to: str, subject: str, body: str) -> None:
            capture("The mentor's own mailbox", f"{user['name']} <{mailbox}>", to, subject, body)

        prefs = CRM.data["Preferences"].get(user["userId"], {})
        return flow.Channel(flow.MENTOR, user, send, mailbox=mailbox,
                            signature_html=prefs.get("signature", ""),
                            unavailable=channels.render_text(channels.NO_EMAIL) if EMAIL_OFF.get() else "")

    async def shared(settings: Any, to: list[str], subject: str, body: str) -> None:
        capture("The shared mailbox", f"{settings.sender_display_name} <{settings.ops_mailbox}>",
                to[0], subject, body)

    real_staff = channels.staff_channel

    async def staff_channel(settings: Any, user: dict[str, Any]) -> flow.Channel:
        ch = await real_staff(settings, user)
        if EMAIL_OFF.get():
            ch.unavailable = channels.NO_SHARED
        return ch

    channels.mentor_channel = mentor_channel
    channels.staff_channel = staff_channel
    sending.send_shared = shared

    @app.middleware("http")
    async def choices(request: Request, call_next):
        choice = request.query_params.get("email")
        off = (choice == "off") if choice in ("on", "off") else (
            request.cookies.get("fb_preview_email") == "off")
        token = EMAIL_OFF.set(off)
        try:
            response = await call_next(request)
        finally:
            EMAIL_OFF.reset(token)
        if choice in ("on", "off"):
            response.set_cookie("fb_preview_email", choice, path="/")
        response.headers["Cache-Control"] = "no-store"
        return response

    async def reset() -> RedirectResponse:
        await asyncio.to_thread(fresh)
        return RedirectResponse("/preview")

    def page(title: str, body: str) -> str:
        return ("<!doctype html><meta charset='utf-8'><title>" + html.escape(title) + "</title>"
                "<body style='font:16px/1.6 sans-serif;margin:2rem;color:#0F172A'>"
                f"<h1>{html.escape(title)}</h1>{body}</body>")

    async def index(request: Request) -> str:
        base = str(request.base_url).rstrip("/")
        rows = "".join(f'<li><a href="{html.escape(u)}">{html.escape(t)}</a></li>'
                       for t, u in links(base=base))
        return page("Ask a client for feedback: local copy", f"<ul>{rows}</ul>")

    async def outbox() -> str:
        if not OUTBOX:
            return page("Outbox: what would have been sent",
                        "<p>Nothing has been sent in this local copy yet. No email ever leaves "
                        "this computer.</p><p><a href='/preview'>The list of links</a></p>")
        parts = ["<p>No email ever leaves this computer. Newest first. Each message is shown "
                 "exactly as it would go; its link opens the client's survey page in this local "
                 "copy.</p><p><a href='/preview'>The list of links</a></p>"]
        for m in reversed(OUTBOX):
            doc = ("<!doctype html><body style='font:15px/1.5 Arial,Helvetica,sans-serif;margin:14px'>"
                   + m["body"] + "</body>")
            parts.append(
                "<section style='border:1px solid #CBD5E1;border-radius:8px;margin:0 0 1.5rem;padding:1rem'>"
                f"<p style='margin:0'><b>Sent</b> {m['at']:%b %d, %H:%M:%S} UTC · {html.escape(m['kind'])}</p>"
                f"<p style='margin:0'><b>From</b> {html.escape(m['from'])}</p>"
                f"<p style='margin:0'><b>To</b> {html.escape(m['to'])}</p>"
                f"<p style='margin:0 0 .75rem'><b>Subject</b> {html.escape(m['subject'])}</p>"
                f"<iframe title='The message' sandbox='allow-popups allow-top-navigation-by-user-activation' "
                f"style='width:100%;height:24rem;border:1px solid #E2E8F0' srcdoc=\"{html.escape(doc, quote=True)}\">"
                "</iframe>"
                f"<details><summary>The message's HTML</summary><pre style='white-space:pre-wrap'>"
                f"{html.escape(m['body'])}</pre></details></section>")
        return page("Outbox: what would have been sent", "".join(parts))

    async def outbox_json() -> list[dict[str, Any]]:
        return [{**m, "at": m["at"].isoformat()} for m in OUTBOX]

    async def state() -> dict[str, Any]:
        """For checking the copy by script: the links and the send rows."""
        store, survey_store = fb_runtime.feedback_store(None), app.state.survey_store
        return json.loads(json.dumps({"links": list(survey_store.links.values()),
                                      "sends": list(store.sends.values()),
                                      "seen": [list(k) for k in store.seen_rows]}, default=str))

    # Ahead of the application's own routes, whose last one answers every path.
    extra = (("/preview/reset", reset, None), ("/preview", index, HTMLResponse),
             ("/preview/outbox", outbox, HTMLResponse), ("/preview/outbox.json", outbox_json, None),
             ("/preview/state.json", state, None))
    for path, fn, cls in extra:
        kw = {"response_class": cls} if cls else {}
        app.add_api_route(path, fn, methods=["GET"], **kw)
    for _ in extra:
        app.router.routes.insert(0, app.router.routes.pop())
    return app


def links(port: int = PORT, base: str = "") -> list[tuple[str, str]]:
    base = base or f"http://localhost:{port}"
    cm = f"{base}/mentorsessions/record"
    return [
        ("Client Management as Joe Mentor: Riverside Bakery (one contact, nothing out)",
         f"{cm}/E1?tab=feedback&email=on"),
        ("Lakewood Cycles (several contacts; opted out, no address, a member, a training address)",
         f"{cm}/E2?tab=feedback&email=on"),
        ("Harbor Street Coffee (a survey waiting, sent by the mentor, one reminder gone)",
         f"{cm}/E3?tab=feedback&email=on"),
        ("Northside Print Shop (an automatic survey waiting)", f"{cm}/E4?tab=feedback&email=on"),
        ("Brightline Bakehouse (answered, one flagged; expired; cancelled)",
         f"{cm}/E5?tab=feedback&email=on"),
        ("Cedar Lane Books (closed: the mentor's survey replaced by the closing survey)",
         f"{cm}/E6?tab=feedback&email=on"),
        ("Riverside Bakery on a system that cannot send email", f"{cm}/E1?tab=feedback&email=off"),
        ("Mentor Administration as Sam Staff: Joe Mentor's Feedback tab (the staff send)",
         f"{base}/mentoradmin/?mentor=mp-joe&tab=feedback&email=on"),
        ("The home page as Joe Mentor (Reminders: New feedback from Dana Whitcomb)", f"{base}/?email=on"),
        ("Outbox: every email that would have been sent, exactly as it would go", f"{base}/preview/outbox"),
        ("The client's survey page and thanks page: send a survey, then open its link from the Outbox",
         f"{base}/preview/outbox"),
        ("This list of links", f"{base}/preview"),
        ("Put the sample data back", f"{base}/preview/reset"),
    ]


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--plain", action="store_true", help="UI standards switches off")
    args = parser.parse_args()
    os.environ["FB_PREVIEW_PORT"] = str(args.port)
    app = build(plain=args.plain)
    print("\nAsk a client for feedback: local copy. No email is ever sent.\n")
    for title, url in links(args.port):
        print(f"  {title}\n    {url}\n")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
