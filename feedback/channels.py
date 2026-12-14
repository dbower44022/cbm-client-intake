"""How a feedback survey sent by hand leaves the building (ruling FS2,
``prds/feedback-send-plan.md``): the two ``flow.Channel`` makers.

* ``mentor_channel``: the mentor's **own mailbox**, through the project's one
  send path for mentor-to-client mail, ``comms.service.send_message``. So the
  message is cleaned as outbound, written back as an Email record, and shown
  on the engagement's Communications tab like any other message the mentor
  sends. The mentor's signature (their CRM preference) ends it.
* ``staff_channel``: the **shared mailbox**, as the automatic surveys go.

Each says, before anything is typed, whether email can be sent at all
(``Channel.unavailable``, in words). Nothing here creates anything.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

from core.branding import render_text

from .flow import MENTOR, STAFF, Channel

log = logging.getLogger("cbm_intake.feedback")

NO_EMAIL = ("Email cannot be sent from the {{abbr}} applications on this system, so a survey "
            "cannot be sent from here. Tell {{abbr}} staff.")
NO_MAILBOX = ("Your profile has no {{abbr}} email address, so a survey cannot be sent from your "
              "mailbox. Ask {{abbr}} staff to add one.")
NO_SHARED = ("This system has no shared mailbox, so a survey cannot be sent from here. An "
             "administrator sets one in System Settings.")


async def mentor_channel(settings: Any, client: Any, user: dict[str, Any], *, cfg: Any,
                         parent_id: str, api_client: Any) -> Channel:
    """The signed-in mentor's own mailbox, for one engagement."""
    from comms import service as comms_service
    from core.espo import EspoError
    from sessions import service as sessions_service

    async def nothing(to: str, subject: str, body_html: str) -> Optional[str]:
        raise RuntimeError("email is not available")

    store = comms_service.get_store(settings) if settings.gmail_sync else None
    if not settings.gmail_sync or store is None:
        return Channel(MENTOR, user, nothing, unavailable=render_text(NO_EMAIL))
    try:
        mailbox = await sessions_service.resolve_user_mailbox(client, user["userId"])
    except EspoError as exc:
        log.warning("feedback: mailbox of %s not read: %s", user.get("userName"), exc)
        mailbox = ""
    if not mailbox:
        return Channel(MENTOR, user, nothing, unavailable=render_text(NO_MAILBOX))
    signature = await comms_service.user_signature(client, user["userId"])

    async def send(to: str, subject: str, body_html: str) -> Optional[str]:
        gmail = await comms_service.gmail_for_user(settings, client, user)
        try:
            result = await comms_service.send_message(
                settings=settings, api_client=api_client, store=store, gmail=gmail, cfg=cfg,
                parent_id=parent_id, user=user, to=[to], subject=subject, body_html=body_html,
                # The address was checked against the engagement's contacts,
                # or is the one an open survey already went to.
                allow_unknown_recipients=True, user_client=client)
        finally:
            close = getattr(gmail, "aclose", None)
            if close is not None:
                await close()
        # An email from this record is a contact with the client: the same
        # best-effort step the composer's send takes.
        await sessions_service.touch_last_contact(cfg, client, parent_id,
                                                  datetime.now(timezone.utc))
        notes = []
        if not (result.get("writeBack") or {}).get("ok", True):
            notes.append("The email was sent, but recording it in the CRM failed.")
        if result.get("ingestWarning"):
            notes.append(result["ingestWarning"])
        return " ".join(notes) or None

    return Channel(MENTOR, user, send, mailbox=mailbox, signature_html=signature)


async def staff_channel(settings: Any, user: dict[str, Any]) -> Channel:
    """The shared mailbox, in the organization's name."""
    from .sending import send_shared

    mailbox = (getattr(settings, "ops_mailbox", "") or "").strip()

    async def send(to: str, subject: str, body_html: str) -> Optional[str]:
        await send_shared(settings, [to], subject, body_html)
        return None

    return Channel(STAFF, user, send, mailbox=mailbox,
                   unavailable="" if mailbox else NO_SHARED)
