"""A local copy of a contact's form with its other email addresses (#136, task 1).

Runs the real application over the small in-memory CRM of
``scripts/dev/field_additions_preview.py``, with ``CONTACT_ALL_ADDRESSES`` on.
The in-memory CRM here behaves as the real one is read to behave
(``prds/136-contact-details-plan.md``, live facts 1 and 3): a list read never
returns a contact's full list of addresses, and a write of the email address
alone replaces the primary and drops the old one. No CRM, no database, no
sign-in: nothing here touches a live system.

Start it (from the repository root)::

    uv run python scripts/dev/contact_all_addresses_preview.py

It prints its link: Client Management, a client engagement's Details tab.
Press **Edit** on Rosa Rivera: the form ends with *Other email addresses* and
*Add an email address*. Change her Email Address and save, then open the form
again: the old address is listed. ``--off`` starts it with the switch off,
which shows today's form.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

PORT = 8967

if "--off" not in sys.argv:
    os.environ.setdefault("CONTACT_ALL_ADDRESSES", "true")
os.environ.setdefault("GMAIL_SYNC", "true")     # the Add endpoint answers only with email on

import field_additions_preview as base  # noqa: E402
import uvicorn  # noqa: E402


def _entry(address: str, primary: bool = False) -> dict[str, Any]:
    return {"emailAddress": address, "lower": address.lower(), "primary": primary,
            "optOut": False, "invalid": False}


# Rosa sends from a second address, the case that raised #136.
LISTS: dict[str, list[dict[str, Any]]] = {
    "C1": [_entry("rosa@riversidebakery.example", True), _entry("rr109@riversidebakery.example")],
}


class Crm(base.Crm):
    """The base CRM, with a contact's list of email addresses kept as the
    real CRM keeps it."""

    def _list(self, rec: dict[str, Any]) -> list[dict[str, Any]]:
        rows = LISTS.get(rec["id"])
        if rows is None and rec.get("emailAddress"):
            rows = LISTS[rec["id"]] = [_entry(rec["emailAddress"], True)]
        return rows or []

    async def get(self, entity: str, record_id: str, select: str | None = None) -> dict[str, Any]:
        rec = await super().get(entity, record_id, select)
        if entity == "Contact":
            rec["emailAddressData"] = [dict(r) for r in self._list(rec)]   # a single read only
        return rec

    async def update(self, entity: str, record_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        if entity == "Contact":
            rec = base.RECORDS["Contact"][record_id]
            payload = dict(payload)
            if "emailAddressData" in payload:
                rows = [dict(r) for r in payload.pop("emailAddressData")]
                LISTS[record_id] = rows
                primary = next((r for r in rows if r.get("primary")), rows[0] if rows else None)
                payload["emailAddress"] = primary["emailAddress"] if primary else None
            elif "emailAddress" in payload:
                # The address alone: the old primary leaves the contact.
                rows = [r for r in self._list(rec) if not r.get("primary")]
                if payload["emailAddress"]:
                    rows.insert(0, _entry(payload["emailAddress"], True))
                LISTS[record_id] = rows
            payload.pop("phoneNumberData", None)
        return await super().update(entity, record_id, payload)


def build() -> Any:
    from comms import service as comms_service

    base.Crm = Crm
    comms_service.get_store = lambda settings: object()   # the Add endpoint only asks that one exists
    return base.build()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--off", action="store_true", help="start with CONTACT_ALL_ADDRESSES off")
    args = parser.parse_args()
    print("A contact's other email addresses, as Joe Mentor"
          + (" (switch off: today's form):" if args.off else ":"))
    print(f"  http://localhost:{args.port}/mentorsessions/record/E1?tab=details")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
