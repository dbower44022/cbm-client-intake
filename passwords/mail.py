"""The two emails: a password reset and a new sign-in. Sent from the shared
mailbox (``OPS_MAILBOX``), the staff-tool sender, through Gmail."""

from __future__ import annotations

import html
from datetime import timedelta
from typing import Any

from core.branding import render_text

from .store import WELCOME


def _when(life: timedelta) -> str:
    if life >= timedelta(days=1):
        days = life.days
        return f"{days} day{'s' if days != 1 else ''}"
    hours = int(life.total_seconds() // 3600)
    if hours >= 1:
        return f"{hours} hour{'s' if hours != 1 else ''}"
    minutes = int(life.total_seconds() // 60)
    return f"{minutes} minutes"


def compose(settings: Any, *, purpose: str, user_name: str, first_name: str, url: str,
            lifetime: timedelta) -> tuple[str, str]:
    """Subject and HTML body."""
    e = html.escape
    hello = f"Hello {e(first_name)}," if first_name else "Hello,"
    button = (f'<p><a href="{e(url)}" style="display:inline-block;padding:10px 18px;'
              f'background:#1f3a5f;color:#ffffff;text-decoration:none;border-radius:4px">'
              f'Choose your password</a></p>'
              f'<p>Or paste this address into your browser:<br>{e(url)}</p>')
    if purpose == WELCOME:
        subject = render_text("Your {{org}} sign-in", settings)
        body = (f"<p>{hello}</p>"
                f"<p>{e(render_text('A sign-in has been made for you at {{org}}.', settings))} "
                f"Your user name is <strong>{e(user_name)}</strong>.</p>"
                f"<p>Choose your password with the link below. It works once, for "
                f"{_when(lifetime)}.</p>{button}")
    else:
        subject = render_text("Choose a new {{org}} password", settings)
        body = (f"<p>{hello}</p>"
                f"<p>A new password was asked for the sign-in <strong>{e(user_name)}</strong>. "
                f"Choose it with the link below. It works once, for {_when(lifetime)}.</p>"
                f"{button}"
                f"<p>If you did not ask for this, ignore this email. Your password has not "
                f"changed.</p>")
    return subject, body


async def send_shared(settings: Any, to: list[str], subject: str, body_html: str) -> None:
    """Send from the shared mailbox, as the feedback surveys do."""
    from comms import service as comms_service

    gmail = await comms_service.gmail_for_shared_mailbox(settings, settings.ops_mailbox)
    try:
        await comms_service.send_quick_message(
            gmail=gmail, to=to, subject=subject, body_html=body_html,
            sender_name=settings.sender_display_name)
    finally:
        await gmail.aclose()
