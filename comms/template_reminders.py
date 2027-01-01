"""Telling people about a review (prds/179-review-email-templates-plan.md,
task 3; RT7): the Reminders on the home page, and the email to the people the
author names.

- **Everyone who may approve** has a Reminder for each draft in review that
  they did not write, until it is approved, returned or taken back. The draft's
  own state decides; nothing is stored here.
- **Its authors** have one when it is approved, until it is released, and one
  when it is returned, until it is sent again.
- **Only the people the author names get an email**, once, as the draft is
  sent, at their chapter address (``comms.service.sender_mailbox``: their
  mentor profile's, else their own on the chapter's mail domain). Nobody named,
  no email. An invented training address is never written to. An email that
  cannot be sent never stops the review: the author is told whom it did not
  reach.

The rules of who may approve are ``template_review.py``'s. The wording of a
Reminder's row is ``portal.needs.template_items``.
"""

from __future__ import annotations

import html
import logging
from datetime import timezone
from typing import Any, Awaitable, Callable, Iterable, Optional

from core.branding import render_text
from core.config import Settings
from core.espo import EspoError
from core.sandbox_addresses import is_sandbox_address

from . import template_review as review
from .template_drafts import draft_store

log = logging.getLogger("cbm_intake.comms.template_reminders")

#: The browser tab the editor opens in, as every door to it does.
TARGET = "cbm-email-templates"
NO_MAILBOX = "No email was sent, because no shared mailbox is set here. They see it under Reminders on their home page."

Send = Callable[[Any, list[str], str, str], Awaitable[None]]


def draft_path(draft_id: str) -> str:
    return f"/shared/template-editor.html?draft={draft_id}"


# --- the Reminders ------------------------------------------------------------


def _row(kind: str, d: dict[str, Any], step: str) -> dict[str, Any]:
    """``key`` names the one sending or the one decision it is about, so a
    draft sent again is a new Reminder."""
    at = d[f"{step}_at"]
    mark = at.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S") if at else "none"
    return {"kind": kind, "state": d["state"], "name": d["name"], "by": d[f"{step}_by_name"] or "", "at": at,
            "url": draft_path(d["id"]), "target": TARGET, "key": f"{d['id']}:{mark}"}


def rows_of(drafts: Iterable[dict[str, Any]], who: review.Person) -> list[dict[str, Any]]:
    out = []
    for d in drafts:
        mine = review.is_author(d, who)
        if d["state"] == review.REVIEW and who.reviewer and not mine:
            out.append(_row("review", d, "submitted"))
        elif mine and d["state"] in (review.APPROVED, review.RETURNED):
            out.append(_row("reviewed", d, d["state"]))
    return out


def in_use(settings: Settings) -> bool:
    return bool(getattr(settings, "email_template_editor", False) and getattr(settings, "template_review", False))


async def rows(settings: Settings, user: dict[str, Any]) -> list[dict[str, Any]]:
    """This member's Reminders: about the chapter's own templates, and about
    the shared ones (``template_sync.reminders``)."""
    from .template_editor_router import allowed

    from .template_sync import reminders as shared

    editor = allowed(user, settings)
    who = review.person(user, settings)
    store = draft_store(settings) if in_use(settings) and editor else None
    own = rows_of(await store.open_all(), who) if store is not None else []
    return own + await shared(settings, user, chooses=editor and who.reviewer)


# --- the people an author may name --------------------------------------------


async def team(reader: Any, settings: Settings) -> list[dict[str, str]]:
    """The active members of the teams that approve, by name. Read under the
    chapter's own key: a member may not be able to list a team."""
    found: dict[str, dict[str, str]] = {}
    for name in review.reviewer_teams(settings):
        page = await reader.list("Team", where=[{"type": "equals", "attribute": "name", "value": name}],
                                 select="id,name", max_size=5)
        for t in page.get("list") or []:
            if t.get("name") != name:
                continue
            users = await reader.list_related("Team", t["id"], "users", select="id,name,isActive", max_size=200)
            for u in users.get("list") or []:
                if u.get("isActive", True):
                    found[u["id"]] = {"id": u["id"], "name": u.get("name") or ""}
    return sorted(found.values(), key=lambda p: p["name"].casefold())


# --- the email ----------------------------------------------------------------


def compose(settings: Settings, *, template: str, by: str, url: str, shared: bool = False, system: str = "") -> tuple[str, str]:
    """Subject and HTML body. No word of the draft is in it. ``system`` names
    the central system where this application has two."""
    e, what = html.escape, "shared email template" if shared else "email template"
    return (f"{system + ': ' if system else ''}Please review the {what} “{template}”",
            f"<p>{e(by)} asks you to review the {what} <strong>{e(template)}</strong>"
            f"{'' if shared else e(render_text(' of {{org}}', settings))}.</p>"
            f'<p><a href="{e(url)}">Open the draft</a></p>'
            f"<p>Or paste this address into your browser:<br>{e(url)}</p>"
            "<p>You can comment on it, mark up a picture of it, approve it, or return it with comments. Someone else may "
            "have done so by the time you open it.</p>")


async def address(reader: Any, settings: Settings, user_id: str) -> str:
    """Where this person is written to; raises ``CommsError`` in words."""
    from .service import sender_mailbox

    return await sender_mailbox(reader, {"userId": user_id}, settings)


async def mail(settings: Settings, reader: Any, person: dict[str, str], *, template: str, by: str, url: str,
               shared: bool = False, system: str = "", send: Optional[Send] = None) -> str:
    """Email one person: ``sent``, or ``training``, ``no-address`` or
    ``failed``. Never raises."""
    from passwords.mail import send_shared

    from .service import CommsError

    try:
        to = await address(reader, settings, person["id"])
    except (CommsError, EspoError) as exc:
        log.info("template review: no chapter address for %s: %s", person["id"], exc)
        return "no-address"
    if is_sandbox_address(to):
        log.info("template review: %s has a training address, not written to", person["id"])
        return "training"
    try:
        await (send or send_shared)(settings, [to], *compose(settings, template=template, by=by, url=url, shared=shared,
                                                           system=system))
    except Exception as exc:  # noqa: BLE001 — the review goes on, and the author is told
        log.warning("template review: the email to %s was not sent: %s", person["id"], exc)
        return "failed"
    return "sent"


_WHY = {"no-address": "{names}: no chapter email address is known for them.",
        "training": "{names}: a training address is never written to.",
        "failed": "{names}: the email could not be sent."}


async def tell(settings: Settings, reader: Any, people: list[dict[str, str]], *, template: str, by: str, draft_id: str,
               send: Optional[Send] = None) -> list[str]:
    """Email the people named; what to tell the author, one line each."""
    if not (settings.ops_mailbox or "").strip():
        return [NO_MAILBOX]
    url = (settings.app_base_url or "").rstrip("/") + draft_path(draft_id)
    got: dict[str, list[str]] = {}
    for p in people:
        got.setdefault(await mail(settings, reader, p, template=template, by=by, url=url, send=send), []).append(p["name"])
    out = [f"Emailed: {', '.join(got['sent'])}."] if got.get("sent") else []
    missed = [_WHY[k].format(names=", ".join(v)) for k, v in got.items() if k != "sent"]
    if missed:
        out += ["Not emailed. They see it under Reminders on their home page.", *missed]
    return out
