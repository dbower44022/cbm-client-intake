"""Cancelling an event from Event Administration, in one action.

``prds/events/event-cancellation-plan.md`` (rulings C1 and C2, Doug 12-08-26;
``OPEN-ITEMS.md`` #110 (6)): users never sign in to the CRM, so the status
the CRM alone could set is set here, and everything that follows from it
happens at once, in this order:

1. the event's status becomes ``Cancelled`` (as the signed-in member), which
   already hides it from every page, closes registration and stops the
   reminder sweep;
2. its Zoom event is deleted **without Zoom's own email** (C1: ours is the
   only one a registrant receives, as ruling D3-2 does for the confirmation);
3. every Registered and Waitlisted registrant is sent ``EventCancelled`` from
   the shared identity, recorded on the ``followUpsSent`` ledger after the
   send, so a retry never sends twice.

Steps 2 and 3 are best-effort: a failure is reported in the result and never
undoes the cancellation (decision 2). There is no undo (C2). A past event is
refused (decision 3); it is marked Held or Not Held instead.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

from core.espo import EspoApi

from . import config as cfg
from . import confirm, notify, service

log = logging.getLogger("cbm_intake.events.cancel")

#: The ledger value and the template, exact.
KIND = "Event Cancelled"
TEMPLATE = "EventCancelled"

#: Who is told: a registrant still expecting the event.
TOLD = (cfg.REG_REGISTERED, cfg.REG_WAITLISTED)


class CancelRefused(Exception):
    """The event may not be cancelled; the message says why, for staff."""


def is_on(settings: Any) -> bool:
    return bool(getattr(settings, "event_cancel", False))


def refusal(event: Optional[dict[str, Any]], now: Optional[datetime] = None) -> Optional[str]:
    """Why this event cannot be cancelled, or None."""
    if not event:
        return "That event was not found."
    if event.get("status") == cfg.STATUS_CANCELLED:
        return "This event is already cancelled."
    start = service.parse_crm_datetime(event.get("dateStart"))
    if start is not None and start <= (now or datetime.now(timezone.utc)):
        return ("This event has already started, so it cannot be cancelled. "
                "Mark it Held or Not Held instead.")
    return None


def to_tell(registrations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [r for r in registrations if r.get("attendanceStatus") in TOLD]


def counts(registrations: list[dict[str, Any]]) -> dict[str, int]:
    status = [r.get("attendanceStatus") for r in registrations]
    return {"registered": status.count(cfg.REG_REGISTERED),
            "waitlisted": status.count(cfg.REG_WAITLISTED)}


async def send_one(
    settings: Any, client: EspoApi, event: dict[str, Any], registration: dict[str, Any],
    template: Optional[dict[str, Any]], reason: str,
) -> dict[str, Any]:
    """Tell one registrant. Never raises: ``{"to", "ok", "skipped"|"error"}``."""
    out: dict[str, Any] = {"to": registration.get("email") or "", "ok": False}
    if not (registration.get("email") or "").strip():
        out["skipped"] = "no email address"
        return out
    if notify.already_sent(registration, KIND):
        out["skipped"] = "already sent"
        return out
    if template is None:
        out["error"] = f"no email template named {TEMPLATE!r}"
        return out
    try:
        tokens = confirm.app_tokens(settings, event, registration, kind=confirm.KIND_WAITLISTED)
        tokens["cancelReason"] = reason
        rendered = await confirm._render(client, template["id"], event, registration["email"])
        subject = confirm.apply_app_tokens(
            rendered.get("subject") or f"Cancelled: {event.get('name') or 'event'}",
            tokens, as_html=False)
        body = confirm.apply_app_tokens(rendered.get("bodyHtml") or "", tokens, as_html=True)
        await confirm._send(settings, to=registration["email"], subject=subject,
                            body_html=body, attachments=None)
    except Exception as exc:  # noqa: BLE001 — one registrant never stops the rest
        out["error"] = f"send failed: {exc}"
        return out
    out["ok"] = True
    if not await notify.record_sent(client, registration, KIND):
        out["ledger"] = "not recorded"
    return out


async def cancel_event(
    settings: Any, client: EspoApi, event_id: str, *, reason: str = "",
    now: Optional[datetime] = None, zoom: Any = None,
) -> dict[str, Any]:
    """Cancel one event, as the member ``client`` acts for.

    Raises :class:`CancelRefused` before writing anything when the event may
    not be cancelled. Otherwise returns what happened to each part:
    ``{"status", "before", "zoom", "emails": {"sent", "skipped", "failed",
    "results"}, "counts", "warnings"}``.
    """
    from .zoom_sync import sync_event_webinar

    reason = (reason or "").strip()
    event = await client.get(cfg.EVENT, event_id, select=cfg.PUBLIC_SELECT)
    why = refusal(event, now)
    if why:
        raise CancelRefused(why)
    before = dict(event)
    registrations = await service.list_registrations(client, event_id)
    told = to_tell(registrations)

    await client.update(cfg.EVENT, event_id, {"status": cfg.STATUS_CANCELLED})
    event["status"] = cfg.STATUS_CANCELLED
    warnings: list[str] = []

    zoom_result = await sync_event_webinar(settings, client, event, previous=before,
                                           zoom=zoom, notify_registrants=False)
    if not zoom_result.get("ok"):
        warnings.append("The Zoom event could not be cancelled: "
                        + str(zoom_result.get("error") or zoom_result.get("reason") or "unknown")
                        + ". Cancel it in Zoom.")

    results: list[dict[str, Any]] = []
    if told and not notify.notify_active(settings):
        warnings.append("Email is not set up on this system, so nobody was told. "
                        "Tell the registrants another way.")
    elif told:
        try:
            template = await confirm._find_template(client, TEMPLATE)
        except Exception as exc:  # noqa: BLE001
            template = None
            warnings.append(f"The email templates could not be read: {exc}")
        if template is None:
            warnings.append(f"There is no email template named {TEMPLATE}, so nobody was "
                            "told. Feature readiness can create it; then tell the "
                            "registrants another way.")
        else:
            for reg in told:
                results.append(await send_one(settings, client, event, reg, template, reason))
    sent = sum(1 for r in results if r.get("ok"))
    failed = [r for r in results if r.get("error")]
    if failed:
        warnings.append(f"{len(failed)} email(s) could not be sent; their addresses are listed.")
    if any(r.get("ledger") for r in results):
        warnings.append("Some emails were sent but not recorded on the registration "
                        f"(the CRM lacks the {KIND!r} option); a retry would send them again.")
    log.info("event %s cancelled: zoom=%s told=%d sent=%d failed=%d", event_id,
             zoom_result.get("action"), len(told), sent, len(failed))
    return {
        "status": cfg.STATUS_CANCELLED,
        "before": before.get("status") or "",
        "zoom": zoom_result,
        "counts": counts(registrations),
        "emails": {"sent": sent, "failed": len(failed),
                   "skipped": sum(1 for r in results if r.get("skipped")),
                   "results": results},
        "warnings": warnings,
        "event": event,
    }
