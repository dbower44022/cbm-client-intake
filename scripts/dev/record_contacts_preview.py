"""A local copy of a record's contacts with their history (#136, task 5).

Serves the real Client, Partner and Funder Management pages, their scripts
and the real server code over the CRM kept in memory by
``scripts/dev/contact_details_form_preview.py``, with ``CONTACT_DETAILS`` on
and a few more people on each record. No CRM, no database, no sign-in:
nothing here touches a live system. What is changed is kept in memory until
the server stops.

Start it (from the repository root)::

    uv run python scripts/dev/record_contacts_preview.py

It prints its links. On each page, on the Details tab:

- the contacts table lists the active contacts: Rosa Rivera (the primary
  contact), Luis Rivera and Marcus Bell. Marcus has a planned end five days
  ahead (ruling CD13): he is still an active contact and his row reads
  "Ends" with that date; **End on this record** on him changes the date, or
  removes it when the date box is emptied. A row's **Other Actions ▾** holds
  **End on this record** in place of Remove;
- under it, **Former Partner Contacts** (Client, Funder) lists Dana
  Whitfield, who started Feb 1, 2023 and ended Jun 30, 2025, with **Make
  active again**;
- ending Rosa on a partner or a funder asks who becomes the primary contact;
  on the client it says she is still shown as the primary contact;
- **Edit** on Rosa, then **End** on her company Lakewood Chamber of Commerce
  (Companies, Other Actions ▾), lists that company's records: the partner
  Lakewood Chamber of Commerce with a tick, and Lakewood Chamber Youth
  Programme, which Joe Mentor may not change, left as it is.

**Who is signed in** is chosen by the link, as in the form's local copy:
``?as=member`` is Joe Mentor, ``?as=admin`` is Avery Admin.

``--off`` starts it with ``CONTACT_DETAILS`` off: Remove unlinks, as today,
and there is no former list. ``--plain`` starts it with the UI standards
switches off.

``/preview/actionlog`` lists what the actions recorded for the History tab.
``/preview/entries`` lists the record-contact entries, and
``/preview/links`` the contacts each record is still linked to.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

PORT = 8958

import contact_details_form_preview as form  # noqa: E402  (reads --off and --plain itself)
import contact_details_crm as cdcrm  # noqa: E402
import uvicorn  # noqa: E402
from starlette.responses import JSONResponse  # noqa: E402

RECORD_LINK = {"CPartnerProfile": ("partnerProfile", "contacts"),
               "CSponsorProfile": ("sponsorProfile", "sponsorContacts"),
               "CEngagement": ("engagement", "engagementContacts")}


class Crm(form.Crm):
    """Joe Mentor may edit a partner only where he is an assigned user, so
    one partner in the copy is a record he may not change."""

    async def app_user(self) -> dict[str, Any]:
        who = await super().app_user()
        who["acl"]["table"]["CPartnerProfile"] = {"read": "all", "edit": "own", "create": "yes"}
        return who


def _on_record(crm: Crm, contact_id: str, entity: str, record_id: str, *, start: Optional[str],
               end: Optional[str] = None, note: Optional[str] = None) -> None:
    link, contacts = RECORD_LINK[entity]
    if contact_id not in crm.links.get((entity, record_id, contacts), []):
        crm.link(entity, record_id, contacts, contact_id)
    crm._names(crm.put(cdcrm.ENTITY, {            # noqa: SLF001
        "kind": "Record contact", "contactId": contact_id, link + "Id": record_id,
        "isPrimary": False, "startDate": start, "endDate": end, "note": note}))


_form_seed = form.seed


def form_planned_note() -> str:
    from core import contact_details

    return contact_details.PLANNED_NOTE


def seed() -> Crm:
    form.Crm = Crm                     # the form's seed builds this class
    crm = _form_seed()
    crm.put("Contact", {"id": "C4", "name": "Dana Whitfield", "firstName": "Dana", "lastName": "Whitfield",
                        **cdcrm.contact("Dana Whitfield", emails=("dana.whitfield@lakewoodchamber.example",),
                                        phones=(("+12165550171", "Office"),)),
                        "cContactType": ["Partner"], "assignedUsersIds": ["joe"]})
    crm.put("Contact", {"id": "C5", "name": "Marcus Bell", "firstName": "Marcus", "lastName": "Bell",
                        **cdcrm.contact("Marcus Bell", emails=("marcus.bell@lakewoodchamber.example",),
                                        phones=(("+12165550172", "Mobile"),)),
                        "cContactType": ["Partner"], "addressCity": "Lakewood", "addressState": "OH",
                        "assignedUsersIds": ["joe"]})
    crm.put("CPartnerProfile", {
        "id": "P2", "name": "Lakewood Chamber Youth Programme", "partnershipStatus": "Active",
        "partnerCompanyId": "A2", "partnerCompanyName": "Lakewood Chamber of Commerce",
        "partnerManagerId": "mp-lee", "partnerManagerName": "Lee Park", "assignedUsersIds": ["lee"],
        "createdAt": "2025-08-01 13:00:00"})
    for entity, record_id, started in (("CPartnerProfile", "P1", "2025-03-01"),
                                       ("CSponsorProfile", "S1", "2025-06-11"),
                                       ("CEngagement", "E1", "2026-08-20")):
        _on_record(crm, "C1", entity, record_id, start=started)
        _on_record(crm, "C3", entity, record_id, start="2026-08-20")
        # A planned end five days ahead (CD13): still an active contact.
        _on_record(crm, "C5", entity, record_id, start="2024-01-10", end=form.days_ahead(5),
                   note=form_planned_note())
        _on_record(crm, "C4", entity, record_id, start="2023-02-01", end="2025-06-30")
    _on_record(crm, "C1", "CPartnerProfile", "P2", start="2025-09-01")
    return crm


def build():
    form.seed = seed
    app = form.build()
    from core import contact_details

    crm = contact_details.system_client()

    async def entries(request: Any) -> JSONResponse:
        rows = [r for r in crm.records.get(cdcrm.ENTITY, {}).values() if r.get("kind") == "Record contact"]
        return JSONResponse([{k: r.get(k) for k in (
            "contactName", "partnerProfileName", "sponsorProfileName", "engagementName",
            "startDate", "endDate")} for r in rows])

    async def links(request: Any) -> JSONResponse:
        names = crm.records.get("Contact", {})
        return JSONResponse({f"{entity}/{record_id}": [names.get(i, {}).get("name") for i in ids]
                             for (entity, record_id, link), ids in crm.links.items()
                             if link in ("contacts", "sponsorContacts", "engagementContacts")})

    app.add_route("/preview/entries", entries)
    app.add_route("/preview/links", links)
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--off", action="store_true", help="start with CONTACT_DETAILS off")
    parser.add_argument("--plain", action="store_true", help="the UI standards switches off")
    args = parser.parse_args()
    root = f"http://localhost:{args.port}"
    pages = (("Client Management", "mentorsessions/record/E1"), ("Partner Management", "partnersessions/record/P1"),
             ("Funder Management", "sponsorsessions/record/S1"))
    print("A record's contacts with their history" + (" (switch off: Remove unlinks, as today)" if args.off else "") + ".")
    print("As Joe Mentor, an ordinary member:")
    for title, path in pages:
        print(f"  {root}/{path}?tab=details&as=member   {title}")
    print("As Avery Admin, a staff administrator:")
    for title, path in pages:
        print(f"  {root}/{path}?tab=details&as=admin   {title}")
    print(f"What the actions recorded: {root}/preview/actionlog")
    print(f"The record-contact entries: {root}/preview/entries")
    print(f"Who each record is still linked to: {root}/preview/links")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
