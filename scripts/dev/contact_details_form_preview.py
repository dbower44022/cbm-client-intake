"""A local copy of a contact's form with its four lists (#136, task 4).

Serves the real Client, Partner and Funder Management pages, their scripts
and the real server code (``sessions/details.py``, ``sessions/router.py`` and
the engine ``core/contact_details.py``) over a CRM kept in memory
(``scripts/dev/contact_details_crm.py``), with ``CONTACT_DETAILS`` on. No CRM,
no database, no sign-in: nothing here touches a live system. What is changed
is kept in memory until the server stops.

Start it (from the repository root)::

    uv run python scripts/dev/contact_details_form_preview.py

It prints its links. On each page press **Edit** on Rosa Rivera: under the
form's boxes are her Emails, Phones, Postal addresses and Companies, several
of each, with ended entries listed apart. Luis Rivera has one email and one
phone and nothing else. Each action's pop-up shows its date, set to today,
which the member may change (ruling CD12): Rosa's mobile phone has a start
date that reads "Not known", for Correct to set; her office phone started
Jan 15, 2025, so an end date before that is refused.

**A planned end** (ruling CD13). Rosa's email ``rr109@riversidebakery.example``
has an end date five days ahead: it is listed among her current emails and
reads "Ends" with that date. **End** on any current entry accepts a date
after today; on ``rr109@…`` it changes the planned date, or removes it when
the date box is emptied. A start date after today (Add, Replace, Correct)
and a Replace date after today are refused in words under the field.

``/preview/day?set=YYYY-MM-DD`` moves the copy's own date, so the day of a
planned end can be reached (``/preview/day?set=`` returns to the real date).
``/preview/check`` says what the nightly check would do on that date, and
``/preview/check?apply=1`` does it.

**Who is signed in** is chosen by the link: ``?as=member`` is Joe Mentor, an
ordinary member; ``?as=admin`` is Avery Admin, a staff administrator, whose
Remove acts. The choice is kept in a cookie until a link names the other.

``--off`` starts it with ``CONTACT_DETAILS`` off (today's form; with
``--all-addresses`` as well, task 1's list of other email addresses).
``--plain`` starts it with the UI standards switches off, where the form
opens in the contacts table and each action opens the lists' own pop-up.

``/preview/actionlog`` lists what the actions recorded for the History tab.
"""
from __future__ import annotations

import argparse
import copy
import os
import sys
import time
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

PORT = 8946

if "--off" not in sys.argv:
    os.environ.setdefault("CONTACT_DETAILS", "true")
if "--all-addresses" in sys.argv:
    os.environ.setdefault("CONTACT_ALL_ADDRESSES", "true")
    os.environ.setdefault("GMAIL_SYNC", "true")
if "--plain" in sys.argv:
    for _switch in ("UI_LOOK", "UI_POPUPS", "UI_HEADER", "UI_GRIDS", "UI_PILOT", "UI_SESSIONS"):
        os.environ.setdefault(_switch, "false")

import contact_details_crm as cdcrm  # noqa: E402
import field_additions_preview as base  # noqa: E402
import uvicorn  # noqa: E402
from starlette.middleware.base import BaseHTTPMiddleware  # noqa: E402
from starlette.responses import JSONResponse  # noqa: E402

from core.espo import EspoError  # noqa: E402

MEMBER = {"userId": "joe", "userName": "joe.mentor", "name": "Joe Mentor", "isAdmin": False, "token": "preview",
          "teams": ["Mentor Team", "Partner Management Team", "Sponsor Management Team"],
          "teamsNames": {"t1": "Mentor Team", "t3": "Partner Management Team", "t4": "Sponsor Management Team"},
          "roles": []}
ADMIN = {"userId": "avery", "userName": "avery.admin", "name": "Avery Admin", "isAdmin": True, "token": "preview",
         "teams": [], "teamsNames": {}, "roles": []}

FIELDS = copy.deepcopy(base.FIELDS)
FIELDS["CPartnerProfile"] = {
    "name": base._f("varchar"),
    "partnershipStatus": base._f("enum", options=["Candidate", "Active", "Paused", "Ended"]),
    "partnershipType": base._f("enum", options=["", "Referral", "Community"]),
    "partnerContactCadence": base._f("enum", options=["", "Monthly", "Quarterly"]),
    "partnershipStartDate": base._f("date"), "partnerNotes": base._f("wysiwyg"),
    "partnerCompany": base._f("link"), "partnerManager": base._f("link"), "assignedUsers": base._f("linkMultiple"),
}
FIELDS["CSponsorProfile"] = {
    "name": base._f("varchar"), "funderStatus": base._f("enum", options=["Prospect", "Active", "Lapsed"]),
    "funderContactCadence": base._f("enum", options=["", "Weekly", "Every 2 weeks", "Monthly", "Every 2 months",
                                                     "Every 3 months", "Every 6 months", "Yearly", "As needed"]),
    "description": base._f("wysiwyg"), "sponsorCompany": base._f("link"), "cBMSponsorManager": base._f("link"),
    "assignedUsers": base._f("linkMultiple"),
}


def days_ahead(days: int) -> str:
    """A date that many days after today (the engine's own date)."""
    from datetime import date, timedelta

    from core import contact_details

    return (date.fromisoformat(contact_details.today_iso()) + timedelta(days=days)).isoformat()


def _address(street: str, city: str, state: str, zip_: str) -> dict[str, str]:
    return {"Street": street, "City": city, "State": state, "PostalCode": zip_, "Country": ""}


def _entry(crm: "Crm", contact_id: str, kind: str, *, start: Optional[str], end: Optional[str] = None,
           primary: bool = False, label: str = "", note: str = "", value: str = "",
           address: Optional[dict[str, str]] = None, company: str = "", title: str = "") -> None:
    row: dict[str, Any] = {"kind": kind, "contactId": contact_id, "isPrimary": primary and not end,
                           "label": label or None, "startDate": start, "endDate": end, "note": note or None}
    if value:
        row["value"] = value
    for part, text in (address or {}).items():
        row["postalAddress" + part] = text or None
    if company:
        row.update(companyId=company, title=title or None)
    crm._names(crm.put(cdcrm.ENTITY, row))


class Crm(cdcrm.Crm):
    """The in-memory CRM of the engine's tests, with what the pages' own
    reads need: field metadata, the signed-in person's rights, any related
    list, and a search by a name that contains some text."""

    async def metadata(self, key: str) -> Any:
        if key in (f"entityDefs.{cdcrm.ENTITY}.fields", "entityDefs.Contact.fields.phoneNumber"):
            return await super().metadata(key)
        if key == "scopes":
            return {"CActionLog": {}, **{name: {} for name in FIELDS}}
        parts = key.split(".")
        if len(parts) >= 3 and parts[0] == "entityDefs" and parts[2] == "fields":
            fields = FIELDS.get(parts[1], {})
            return fields if len(parts) == 3 else fields.get(parts[3])
        if len(parts) >= 3 and parts[0] == "entityDefs" and parts[2] == "links":
            links = {n: d for n, d in FIELDS.get(parts[1], {}).items() if d["type"] in ("link", "linkMultiple")}
            return links if len(parts) == 3 else links.get(parts[3])
        return None

    async def metadata_enum_options(self, entity: str, field: str) -> Optional[list[str]]:
        return (FIELDS.get(entity, {}).get(field) or {}).get("options")

    async def app_user(self) -> dict[str, Any]:
        table = {e: {"read": "all", "edit": "all", "create": "yes"} for e in FIELDS}
        return {"user": {"id": "joe", "teamsNames": MEMBER["teamsNames"]}, "acl": {"table": table}}

    async def action(self, method: str, path: str, payload: Any = None) -> Any:
        if path == "App/user":
            return await self.app_user()
        raise EspoError(f"{method} {path} failed: HTTP 404 (not in the preview)")

    async def i18n(self, scope: str) -> dict[str, Any]:
        return {scope: {"fields": {}}}

    async def layout(self, entity: str, name: str = "list") -> Any:
        return [{"name": "name", "link": True}]

    async def list(self, entity: str, **kw: Any) -> dict[str, Any]:
        if (kw.get("max_size") or 0) > 200:
            raise EspoError(f"list {entity} failed: HTTP 403 Max size should not exceed 200.")
        rows = list(self.records.get(entity, {}).values())
        for clause in kw.get("where") or []:
            attr, kind, value = clause.get("attribute"), clause.get("type"), clause.get("value")
            if kind == "equals":
                rows = [r for r in rows if str(r.get(attr) or "").lower() == str(value or "").lower()]
            elif kind == "in":
                rows = [r for r in rows if r.get(attr) in (value or [])]
            elif kind == "isTrue":
                rows = [r for r in rows if r.get(attr)]
            elif kind == "contains":
                rows = [r for r in rows if str(value or "").lower() in str(r.get(attr) or "").lower()]
        order = kw.get("order_by")
        if order:
            rows.sort(key=lambda r: str(r.get(order) or ""), reverse=kw.get("order") == "desc")
        total = len(rows)
        offset = kw.get("offset") or 0
        rows = rows[offset:offset + (kw.get("max_size") or 50)]
        # A list read never returns a contact's lists or its companies.
        page = [{k: v for k, v in copy.deepcopy(r).items() if k not in cdcrm._SINGLE_ONLY} for r in rows]
        return {"list": page, "total": total}

    async def list_related(self, entity: str, record_id: str, link: str, **kw: Any) -> dict[str, Any]:
        ids = self.links.get((entity, record_id, link), [])
        rows = []
        for target in ("Contact", "CMentorProfile"):
            for i in ids:
                rec = self.records.get(target, {}).get(i)
                if rec:
                    rows.append({k: v for k, v in copy.deepcopy(rec).items() if k not in cdcrm._SINGLE_ONLY})
        return {"list": rows, "total": len(rows)}

    async def update(self, entity: str, record_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        out = await super().update(entity, record_id, payload)
        rec = self.records[entity][record_id]
        if entity == "Contact" and ("firstName" in payload or "lastName" in payload):
            rec["name"] = " ".join(x for x in (rec.get("firstName"), rec.get("lastName")) if x)
        return out

    async def relate(self, entity: str, record_id: str, link: str, related_id: str) -> None:
        self.link(entity, record_id, link, related_id)

    async def unrelate(self, entity: str, record_id: str, link: str, related_id: str) -> None:
        key = (entity, record_id, link)
        self.links[key] = [i for i in self.links.get(key, []) if i != related_id]

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)

        async def refused(*args: Any, **kw: Any) -> Any:
            raise EspoError(f"{name} failed: HTTP 403 (not in the preview)")
        return refused


def seed() -> Crm:
    crm = Crm()
    for entity, rows in copy.deepcopy(base.RECORDS).items():
        for row in rows.values():
            crm.put(entity, row)
    for (entity, record_id, link), pairs in base.RELATED.items():
        crm.link(entity, record_id, link, *[i for _e, i in pairs])
    for cid, name, site in (
        ("A2", "Lakewood Chamber of Commerce", "https://lakewoodchamber.example"),
        ("A3", "Old Mill Bread Co.", ""),
        ("A4", "Riverside Bakery Supply", "https://riversidesupply.example"),
        ("A5", "Harbor Foods", "https://harborfoods.example"),
        ("A6", "Harbor Foods", "https://harbor-foods-ohio.example"),
    ):
        crm.put("Account", {"id": cid, "name": name, "website": site})
    crm.put("CPartnerProfile", {
        "id": "P1", "name": "Lakewood Chamber of Commerce", "partnershipStatus": "Active",
        "partnershipType": "Community", "partnerCompanyId": "A2", "partnerCompanyName": "Lakewood Chamber of Commerce",
        "primaryPartnercontactId": "C1", "primaryPartnercontactName": "Rosa Rivera",
        "partnerManagerId": "mp-joe", "partnerManagerName": "Joe Mentor", "partnershipStartDate": "2025-03-01",
        "partnerNotes": "<p>Hosts our spring workshop.</p>", "createdAt": "2025-02-20 13:00:00",
        "assignedUsersIds": ["joe"]})
    crm.put("CSponsorProfile", {
        "id": "S1", "name": "Riverside Bakery", "funderStatus": "Active", "funderContactCadence": "Every 3 months", "sponsorCompanyId": "A1",
        "sponsorCompanyName": "Riverside Bakery LLC", "sponsorContactId": "C1", "sponsorContactName": "Rosa Rivera",
        "cBMSponsorManagerId": "mp-joe", "cBMSponsorManagerName": "Joe Mentor",
        "description": "<p>Sponsors the autumn fair.</p>", "createdAt": "2025-06-11 13:00:00",
        "assignedUsersIds": ["joe"]})
    crm.link("CPartnerProfile", "P1", "contacts", "C1", "C3")
    crm.link("CSponsorProfile", "S1", "sponsorContacts", "C1", "C3")

    # Rosa Rivera: several of each, with ended entries. The built-in fields
    # hold the current values only, as the engine keeps them.
    rosa = crm.records["Contact"]["C1"]
    rosa.update(cdcrm.contact(
        "Rosa Rivera",
        emails=("rosa@riversidebakery.example", "rr109@riversidebakery.example"),
        phones=(("+12165550112", "Mobile"), ("+12165550140", "Office")),
        address={"Street": "410 River Rd", "City": "Lakewood", "State": "OH", "PostalCode": "44107"},
        companies=(("A1", "Owner", False), ("A2", "Board member", False), ("A3", "Baker", True)),
        primary_company="A1"))
    rosa["accountName"] = "Riverside Bakery LLC"
    _entry(crm, "C1", "Email", value="rosa@riversidebakery.example", label="Work", primary=True, start="2018-01-08")
    # A planned end five days ahead (CD13): still current, and reads "Ends".
    from core import contact_details

    _entry(crm, "C1", "Email", value="rr109@riversidebakery.example", label="Sends from", start="2026-11-02",
           end=days_ahead(5),
           note="The address her ordering system sends from.\n" + contact_details.PLANNED_NOTE)
    _entry(crm, "C1", "Email", value="rosa.rivera@oldmill.example", label="Work", start="2012-04-02", end="2017-12-22")
    _entry(crm, "C1", "Email", value="rosa1979@mailbox.example", label="Personal", start=None, end="2024-02-29")
    _entry(crm, "C1", "Phone", value="+12165550112", label="Mobile", primary=True, start=None)
    _entry(crm, "C1", "Phone", value="+12165550140", label="Office", start="2025-01-15")
    _entry(crm, "C1", "Phone", value="+12165550199", label="Home", start="2012-04-02", end="2023-09-30")
    _entry(crm, "C1", "Postal address", address=_address("410 River Rd", "Lakewood", "OH", "44107"),
           label="Work", primary=True, start="2018-01-08")
    _entry(crm, "C1", "Postal address", address=_address("88 Shore Dr\nApt 4", "Rocky River", "OH", "44116"),
           label="Home", start="2023-10-01")
    _entry(crm, "C1", "Postal address", address=_address("12 Mill St", "Cleveland", "OH", "44113"),
           label="Home", start="2012-04-02", end="2023-09-30")
    _entry(crm, "C1", "Company", company="A1", title="Owner", primary=True, start="2018-01-08")
    _entry(crm, "C1", "Company", company="A2", title="Board member", start="2025-03-01")
    _entry(crm, "C1", "Company", company="A3", title="Baker", start="2012-04-02", end="2017-12-22")

    # Luis Rivera: one email and one phone, no postal address, no company entry.
    luis = crm.records["Contact"]["C3"]
    luis.update(cdcrm.contact("Luis Rivera", emails=("luis@riversidebakery.example",),
                              phones=(("+12165550113", "Mobile"),)))
    for key in ("addressCity", "addressState", "accountId", "accountName", "title"):
        luis.pop(key, None)
    rosa.pop("title", None)
    _entry(crm, "C3", "Email", value="luis@riversidebakery.example", primary=True, start="2026-08-20")
    _entry(crm, "C3", "Phone", value="+12165550113", label="Mobile", primary=True, start="2026-08-20")
    return crm


class _Who(BaseHTTPMiddleware):
    """``?as=member|admin`` on a page is kept in a cookie, so the page's own
    requests are answered as the same person."""

    async def dispatch(self, request, call_next):
        chosen = request.query_params.get("as")
        response = await call_next(request)
        if chosen in ("member", "admin"):
            response.set_cookie("cd_as", chosen, path="/")
        response.headers["Cache-Control"] = "no-store"
        return response


def build():
    from assignments import auth, espo_user
    from core import action_log, contact_details
    from core import espo as core_espo
    from core.app import create_app
    from core.config import get_settings
    from forms import info_request

    get_settings.cache_clear()
    app = create_app([info_request.SPEC])
    crm = seed()

    def who(request: Any, key: Any = None) -> dict[str, Any]:
        chosen = request.query_params.get("as") or request.cookies.get("cd_as") or "member"
        # A fresh stamp, so the application never asks a CRM who this is.
        return dict(ADMIN if chosen == "admin" else MEMBER, refreshedAt=time.time())

    def client(settings: Any, user: Any) -> Crm:
        return crm

    real_user, real_client = auth.current_user, espo_user.client_for
    for module in list(sys.modules.values()):
        for attr, real, fake in (("current_user", real_user, who), ("client_for", real_client, client)):
            if getattr(module, attr, None) is real:
                setattr(module, attr, fake)
    # The organisation-wide key's client (Contact Detail, a new company, the
    # action history) is the same CRM kept in memory.
    contact_details.system_client = lambda settings=None: crm
    core_espo.DryRunEspoClient = lambda *a, **kw: crm
    action_log._actionlog_client = lambda: crm      # noqa: SLF001

    async def actionlog(request: Any) -> JSONResponse:
        rows = sorted(crm.records.get("CActionLog", {}).values(), key=lambda r: r["createdAt"], reverse=True)
        return JSONResponse([{k: r.get(k) for k in ("app", "actionType", "actorName", "summary", "details",
                                                    "recordType", "recordId")} for r in rows])

    # The copy's own date, so the day of a planned end can be reached (CD13).
    from starlette.responses import PlainTextResponse

    from core import contact_details_check as check

    real_today, moved = contact_details.today_iso, {"day": ""}
    contact_details.today_iso = lambda: moved["day"] or real_today()

    async def day(request: Any) -> PlainTextResponse:
        if "set" in request.query_params:
            moved["day"] = request.query_params["set"].strip()[:10]
        return PlainTextResponse(f"The copy's date is {contact_details.today_iso()}"
                                 + (" (moved)." if moved["day"] else " (the real date)."))

    async def check_now(request: Any) -> PlainTextResponse:
        apply = request.query_params.get("apply") == "1"
        report = await check.run(crm, mode=check.MODE_CHECK, apply=apply, today=contact_details.today_iso())
        if apply:
            await check.record_history(report, actor_name="System: Check contact details now")
        return PlainTextResponse(report.text())

    app.add_route("/preview/actionlog", actionlog)
    app.add_route("/preview/day", day)
    app.add_route("/preview/check", check_now)
    app.add_middleware(_Who)
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--off", action="store_true", help="start with CONTACT_DETAILS off")
    parser.add_argument("--all-addresses", action="store_true", help="with --off: CONTACT_ALL_ADDRESSES on")
    parser.add_argument("--plain", action="store_true", help="the UI standards switches off")
    args = parser.parse_args()
    root = f"http://localhost:{args.port}"
    pages = (("Client Management", "mentorsessions/record/E1"), ("Partner Management", "partnersessions/record/P1"),
             ("Funder Management", "sponsorsessions/record/S1"))
    print("A contact's four lists" + (" (switch off: today's form)" if args.off else "") + ".")
    print("As Joe Mentor, an ordinary member:")
    for title, path in pages:
        print(f"  {root}/{path}?tab=details&as=member   {title}")
    print("As Avery Admin, a staff administrator (Remove acts):")
    for title, path in pages:
        print(f"  {root}/{path}?tab=details&as=admin   {title}")
    print(f"What the actions recorded: {root}/preview/actionlog")
    print(f"Move the copy's date (a planned end arrives): {root}/preview/day?set={days_ahead(5)}")
    print(f"What the nightly check would do on that date: {root}/preview/check   (do it: ?apply=1)")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
