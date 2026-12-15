"""A local copy of the other screens that show a contact's lists (#136, task 8).

Serves the real pages of the Workspace Directories (a Contact's page and a
Company's page), Mentor Administration and My Profile, their scripts and the
real server code (``core/contact_detail_lists.py`` and the engine
``core/contact_details.py``) over a CRM kept in memory
(``scripts/dev/contact_details_crm.py``), with ``CONTACT_DETAILS`` on. No CRM,
no database, no sign-in: nothing here touches a live system. What is changed
is kept in memory until the server stops.

Start it (from the repository root)::

    uv run python scripts/dev/contact_details_screens_preview.py

It prints its links. **The same contact, Joe Mentor, is in all four places**:
his page in the Contacts directory, the Contacts tab of his company
(Lakefront Retail Group), his record in Mentor Administration, and My Profile
when he is the one signed in. He has two current emails, two current phones,
two current postal addresses and one current company, and one ended entry of
each. A change made in one place shows in the other three after a reload.

**Who is signed in** is chosen by the link: ``?as=joe`` is Joe Mentor himself
(an ordinary member: Remove is refused in words); ``?as=staff`` is Morgan
Staff of the Mentor Administration Team, not an administrator; ``?as=admin``
is Avery Admin, a staff administrator, whose Remove acts. The choice is kept
in a cookie until a link names another.

``--off`` starts it with ``CONTACT_DETAILS`` off: each screen is today's.

``/preview/actionlog`` lists what the actions recorded.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

PORT = 8984

if "--off" not in sys.argv:
    os.environ.setdefault("CONTACT_DETAILS", "true")

import contact_details_crm as cdcrm  # noqa: E402
import contact_details_form_preview as form  # noqa: E402  (sets the switches, builds the data)
import uvicorn  # noqa: E402
from starlette.middleware.base import BaseHTTPMiddleware  # noqa: E402
from starlette.responses import JSONResponse  # noqa: E402

JOE = dict(form.MEMBER)
STAFF = {"userId": "morgan", "userName": "morgan.staff", "name": "Morgan Staff", "isAdmin": False,
         "token": "preview", "teams": ["Mentor Administration Team", "Mentor Team"],
         "teamsNames": {"t1": "Mentor Team", "t2": "Mentor Administration Team"}, "roles": []}
ADMIN = dict(form.ADMIN)
PEOPLE = {"joe": JOE, "staff": STAFF, "admin": ADMIN}

# What the pages' own reads need beyond the form preview's.
form.FIELDS["Account"].update({
    "phoneNumber": form.base._f("phone"), "emailAddress": form.base._f("email"),
    "billingAddressStreet": form.base._f("text"), "billingAddressCity": form.base._f("varchar"),
    "billingAddressState": form.base._f("varchar"), "billingAddressPostalCode": form.base._f("varchar"),
    "billingAddressCountry": form.base._f("varchar"),
})
DETAIL_LAYOUT = {
    "Contact": [{"label": "How to reach them", "rows": [
        [{"name": "emailAddress"}, {"name": "phoneNumber"}], [{"name": "address"}, {"name": "title"}],
        [{"name": "cPreferredContactMethod"}, {"name": "cContactType"}]]}],
    "Account": [{"label": "The company", "rows": [[{"name": "name"}, {"name": "website"}],
                                                   [{"name": "phoneNumber"}, {"name": "cCompanyType"}]]}],
}


class Crm(form.Crm):
    async def metadata(self, key: str) -> Any:
        # The Contact's postal address is one field of type address.
        if key == "entityDefs.Contact.fields":
            return {**form.FIELDS["Contact"], "address": form.base._f("address")}
        return await super().metadata(key)

    async def layout(self, entity: str, name: str = "list") -> Any:
        if name == "detail":
            return DETAIL_LAYOUT.get(entity, [])
        if entity == "Contact":
            return [{"name": "name", "link": True}, {"name": "emailAddress"}, {"name": "phoneNumber"}]
        return await super().layout(entity, name)

    async def app_user(self) -> dict[str, Any]:
        out = await super().app_user()
        out["acl"]["table"].update({e: {"read": "all", "edit": "all", "create": "yes"}
                                    for e in ("Account", "Contact", "CMentorProfile", "User")})
        return out


def seed() -> Crm:
    crm = Crm()
    first = form.seed()
    crm.records, crm.links = first.records, first.links
    crm._ids, crm._clock = first._ids, first._clock
    for cid, name, site in (("A7", "Lakefront Retail Group", "https://lakefrontretail.example"),
                            ("A8", "Three Loaves Bakery", "")):
        crm.put("Account", {"id": cid, "name": name, "website": site, "cCompanyType": ["Other"]})
    crm.records["Account"]["A7"].update(
        phoneNumber="+12165550190", billingAddressStreet="500 Lake Ave", billingAddressCity="Lakewood",
        billingAddressState="OH", billingAddressPostalCode="44107")

    # Joe Mentor: the same contact on all four screens. The built-in fields
    # hold the current values only, as the engine keeps them.
    joe = crm.records["Contact"]["c-joe"]
    joe.update(cdcrm.contact(
        "Joe Mentor",
        emails=("joe.personal@example.com", "joe@lakefrontretail.example"),
        phones=(("+12165550123", "Mobile"), ("+12165550177", "Home")),
        address={"Street": "1234 Main St", "City": "Lakewood", "State": "OH", "PostalCode": "44107"},
        companies=(("A7", "Consultant", False), ("A8", "Founder", True)), primary_company="A7"))
    joe["accountName"] = "Lakefront Retail Group"
    e = form._entry
    e(crm, "c-joe", "Email", value="joe.personal@example.com", label="Personal", primary=True, start="2021-03-15")
    e(crm, "c-joe", "Email", value="joe@lakefrontretail.example", label="Work", start="2024-02-01")
    e(crm, "c-joe", "Email", value="joe@threeloaves.example", label="Work", start="2009-05-04", end="2020-12-31")
    e(crm, "c-joe", "Phone", value="+12165550123", label="Mobile", primary=True, start=None)
    e(crm, "c-joe", "Phone", value="+12165550177", label="Home", start="2019-07-01")
    e(crm, "c-joe", "Phone", value="+12165550150", label="Office", start="2009-05-04", end="2020-12-31")
    e(crm, "c-joe", "Postal address", address=form._address("1234 Main St", "Lakewood", "OH", "44107"),
      label="Home", primary=True, start="2015-06-01")
    e(crm, "c-joe", "Postal address", address=form._address("9 Harbor Ct\nUnit 2", "Marblehead", "OH", "43440"),
      label="Seasonal", start="2022-05-15")
    e(crm, "c-joe", "Postal address", address=form._address("77 Baker Ln", "Cleveland", "OH", "44113"),
      label="Home", start="2003-09-01", end="2015-05-31")
    e(crm, "c-joe", "Company", company="A7", title="Consultant", primary=True, start="2024-02-01")
    e(crm, "c-joe", "Company", company="A8", title="Founder", start="2009-05-04", end="2020-12-31")

    # Lakefront Retail Group's other people: one current, one former.
    sam = crm.records["Contact"]["C2"]
    sam.update(cdcrm.contact("Sam Lake", emails=("sam@lakeshorecycles.example",), phones=(("+12165550114", "Mobile"),),
                             companies=(("A7", "Buyer", False),), primary_company="A7"))
    e(crm, "C2", "Email", value="sam@lakeshorecycles.example", primary=True, start="2025-01-06")
    e(crm, "C2", "Phone", value="+12165550114", label="Mobile", primary=True, start="2025-01-06")
    e(crm, "C2", "Company", company="A7", title="Buyer", primary=True, start="2025-01-06")
    dana = crm.records["Contact"]["c-dana"]
    dana.update(cdcrm.contact("Dana Okafor", emails=("dana.personal@example.com",),
                              phones=(("+12165550134", "Mobile"),), companies=(("A7", "Controller", True),)))
    e(crm, "c-dana", "Email", value="dana.personal@example.com", primary=True, start="2022-05-01")
    e(crm, "c-dana", "Phone", value="+12165550134", label="Mobile", primary=True, start="2022-05-01")
    e(crm, "c-dana", "Company", company="A7", title="Controller", start="2016-03-01", end="2024-06-30")
    crm.link("Account", "A7", "contacts", "c-joe", "C2", "c-dana")
    return crm


class _Who(BaseHTTPMiddleware):
    """``?as=joe|staff|admin`` on a page is kept in a cookie, so the page's
    own requests are answered as the same person."""

    async def dispatch(self, request, call_next):
        chosen = request.query_params.get("as")
        response = await call_next(request)
        if chosen in PEOPLE:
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
        chosen = request.query_params.get("as") or request.cookies.get("cd_as") or "joe"
        # A fresh stamp, so the application never asks a CRM who this is.
        return dict(PEOPLE.get(chosen, JOE), refreshedAt=time.time())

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

    app.add_route("/preview/actionlog", actionlog)
    app.add_middleware(_Who)
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--off", action="store_true", help="start with CONTACT_DETAILS off")
    args = parser.parse_args()
    root = f"http://localhost:{args.port}"
    print("Joe Mentor's lists in four places" + (" (switch off: today's screens)" if args.off else "") + ".")
    print("As Joe Mentor himself, an ordinary member:")
    print(f"  {root}/mentorprofile/?as=joe                          My Profile")
    print(f"  {root}/directory/contacts/record/c-joe?as=joe         the Directories, his Contact page")
    print(f"  {root}/directory/companies/record/A7?as=joe           the Directories, his company's page (the Contacts tab)")
    print("As Morgan Staff, Mentor Administration Team, not an administrator:")
    print(f"  {root}/mentoradmin/?mentor=mp-joe&as=staff            Mentor Administration")
    print("As Avery Admin, a staff administrator (Remove acts):")
    print(f"  {root}/mentoradmin/?mentor=mp-joe&as=admin            Mentor Administration")
    print(f"  {root}/directory/contacts/record/c-joe?as=admin       the Directories, his Contact page")
    print(f"  {root}/directory/contacts/?as=admin                   the Directories, the Contacts grid")
    print(f"What the actions recorded: {root}/preview/actionlog")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
