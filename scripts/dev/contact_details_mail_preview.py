"""A local copy of the composer's choice of address (#136, task 7).

Serves the real Client, Partner and Funder Management pages, the shared
composer (``frontend/shared/compose.js``) and the real server code
(``comms/service.py``, ``sessions/router.py``, the engine
``core/contact_details.py``) over the CRM kept in memory by
``scripts/dev/record_contacts_preview.py``, with ``CONTACT_DETAILS`` and
email on. No CRM, no mailbox, no database, no sign-in: nothing here touches
a live system, and nothing is sent anywhere. A "sent" message is kept in
memory and listed at ``/preview/sent``.

Start it (from the repository root)::

    uv run python scripts/dev/contact_details_mail_preview.py

It prints its links. On the partner Lakewood Chamber of Commerce, on the
Communications tab, press **New email**:

- **Rosa Rivera** holds two current addresses, so her row has a choice:
  ``rosa@riversidebakery.example (Work, primary)``, chosen at first, and
  ``rr109@riversidebakery.example (Sends from)``. Her ended address,
  ``rosa.rivera@oldmill.example``, is not offered;
- **Luis Rivera** and **Marcus Bell** hold one address each: their rows are
  as they always were;
- **Dana Whitfield** is a former contact of the partner and is not listed;
- type ``rosa.rivera@oldmill.example`` into **Other recipients**, write a
  subject and a message, and press **Send**: the composer refuses in words,
  in its own message place, and nothing is sent;
- choose ``rr109@…`` for Rosa and send: ``/preview/sent`` lists the message
  with that address.

``--off`` starts it with ``CONTACT_DETAILS`` off: every row is one contact at
their primary address, Dana is listed again, and an ended address is only an
address that is not a contact's. ``--plain`` starts it with the UI standards
switches off.
"""
from __future__ import annotations

import argparse
import base64
import os
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

PORT = 8991
MAILBOX = "joe.mentor@cbmentors.org"

os.environ.setdefault("GMAIL_SYNC", "true")      # the composer sends only with email on

import record_contacts_preview as records  # noqa: E402  (reads --off and --plain itself)
import contact_details_crm as cdcrm  # noqa: E402
import uvicorn  # noqa: E402
from starlette.responses import JSONResponse  # noqa: E402

SENT: list[dict[str, Any]] = []


class Mailbox:
    """A mailbox kept in memory: a send is recorded, never delivered."""

    mailbox = MAILBOX

    async def send(self, mime: Any, thread_id: Any = None) -> dict[str, Any]:
        number = len(SENT) + 1
        SENT.append({"id": f"sent{number}", "threadId": thread_id or f"thread{number}",
                     "to": mime["To"], "cc": mime["Cc"], "bcc": mime["Bcc"], "subject": mime["Subject"],
                     "from": mime["From"]})
        return {"id": f"sent{number}", "threadId": SENT[-1]["threadId"]}

    async def get_message(self, message_id: str) -> dict[str, Any]:
        sent = next(m for m in SENT if m["id"] == message_id)
        headers = [{"name": name, "value": sent[key]} for name, key in
                   (("From", "from"), ("To", "to"), ("Cc", "cc"), ("Subject", "subject")) if sent[key]]
        headers.append({"name": "Message-ID", "value": f"<{message_id}@preview>"})
        return {"id": message_id, "threadId": sent["threadId"], "internalDate": str(int(time.time() * 1000)),
                "snippet": "", "payload": {"mimeType": "text/plain", "headers": headers, "body": {
                    "data": base64.urlsafe_b64encode(b"(a message sent in the local copy)").decode()}}}

    async def aclose(self) -> None:
        return None


def build():
    app = records.build()
    from comms import service as comms_service
    from comms.store import MemoryCommsStore
    from core import contact_details
    from sessions import service as sessions_service

    crm = contact_details.system_client()
    # Rosa Rivera: two current addresses and exactly one ended one.
    for entry in crm.entries(kind="Email", contactId="C1", value="rosa1979@mailbox.example"):
        del crm.records[cdcrm.ENTITY][entry["id"]]

    store = MemoryCommsStore()

    async def gmail_for_user(settings: Any, client: Any, user: Any) -> Mailbox:
        return Mailbox()

    async def mailbox(client: Any, user_id: str) -> str:
        return MAILBOX

    async def signature(client: Any, user_id: str) -> str:
        return ""

    comms_service.get_store = lambda settings: store
    comms_service.gmail_for_user = gmail_for_user
    comms_service.user_signature = signature
    sessions_service.resolve_user_mailbox = mailbox

    async def sent(request: Any) -> JSONResponse:
        return JSONResponse(SENT)

    app.add_route("/preview/sent", sent)
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--off", action="store_true", help="start with CONTACT_DETAILS off")
    parser.add_argument("--plain", action="store_true", help="the UI standards switches off")
    args = parser.parse_args()
    root = f"http://localhost:{args.port}"
    print("The composer's choice of address"
          + (" (switch off: one address per contact, as today)" if args.off else "") + ", as Joe Mentor:")
    print(f"  {root}/partnersessions/record/P1?tab=communications&as=member   Partner Management")
    print(f"  {root}/sponsorsessions/record/S1?tab=communications&as=member   Funder Management")
    print(f"  {root}/mentorsessions/record/E1?tab=communications&as=member   Client Management")
    print(f"What was \"sent\" (kept in memory, delivered nowhere): {root}/preview/sent")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(build(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
