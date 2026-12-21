"""The email that carries a new mailbox's temporary password (topic 149).

When ``TEMP_PASSWORD_EMAIL`` is on, Mentor Administration never shows a new
mailbox's temporary password (ruling TP1): it emails it from the shared
mailbox (``OPS_MAILBOX``) to the recovery email it has just set on the mailbox
(TP2), in the words of ruling TP6. The words are written here, with no CRM
template, after ``passwords/mail.py``. Email 2 carries a new password set by
**Send a new temporary password** (task 4), to the recovery email Google holds.

The password is never logged, stored or returned: :func:`send_new_mailbox_password`
gives back only whether the email went, to whom, and the reason when it did not.
It never raises, because a failed send must never fail the run that created the
mailbox.
"""

from __future__ import annotations

import html
import logging
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Optional

from core.branding import render_text

log = logging.getLogger(__name__)

#: A send function with the shape of ``passwords.mail.send_shared``; tests pass a fake.
Sender = Callable[[Any, list[str], str, str], Awaitable[None]]

#: The words that follow every "not emailed" line in the status window (TP1).
NEXT_STEP = "Use Send a new temporary password in Other Actions ▾ once this is fixed."

# Why the email did not go, as the window words it (plan § The status window).
NO_PERSONAL_EMAIL = "no_personal_email"
NO_SHARED_MAILBOX = "no_shared_mailbox"
SANDBOX = "sandbox"
SEND_FAILED = "send_failed"


@dataclass
class PasswordMailResult:
    """What became of the email. Never holds the password."""

    sent: bool
    to: Optional[str] = None
    kind: str = ""          # one of the four reasons above when not sent
    detail: str = ""        # the send's own short reason (SEND_FAILED only)

    def reason(self, who: str = "mentor") -> str:
        """The reason clause of the window's not-sent line."""
        if self.kind == NO_PERSONAL_EMAIL:
            return f"this {who} has no personal email."
        if self.kind == NO_SHARED_MAILBOX:
            return "no shared mailbox is set up for sending."
        if self.kind == SANDBOX:
            return f"{self.to} is a training address."
        return _sentence(self.detail or "the email could not be sent")

    def line(self, who: str = "mentor") -> str:
        """The status window's line: where the password went, or why it did not."""
        if self.sent:
            return f"The temporary password was emailed to {self.to}."
        return f"The temporary password was not emailed: {self.reason(who)} {NEXT_STEP}"

    def log_line(self, who: str = "mentor") -> str:
        """The action log's words (plan § History and the action log)."""
        if self.sent:
            return f"Temporary password emailed to {self.to}"
        return f"Temporary password not emailed: {self.reason(who)}"


def _sentence(text: str, limit: int = 200) -> str:
    """A send's error as one short sentence: its first line, trimmed, ending in a full stop."""
    first = (str(text or "").strip().splitlines() or [""])[0].strip()
    if len(first) > limit:
        first = first[: limit - 1].rstrip() + "…"
    if first and first[-1] not in ".!?…":
        first += "."
    return first


def compose_new_mailbox(settings: Any, *, first_name: str, address: str,
                        password: str) -> tuple[str, str]:
    """Email 1 (ruling TP6): subject and HTML body."""
    e = html.escape
    hello = f"Hello {e(first_name)}," if first_name else "Hello,"
    subject = render_text("Your {{org}} email account", settings)
    body = (
        f"<p>{hello}</p>"
        f"<p>{e(render_text('Your {{org}} email account is ready.', settings))}</p>"
        f"<p>Email address: {e(address)}<br>"
        f"Temporary password: {e(password)}</p>"
        f"<p>Sign in at https://mail.google.com with these. Google will ask you to choose "
        f"your own password the first time, and the temporary one then stops working.</p>"
        f"<p>If you did not expect this email, reply to it and tell us.</p>"
    )
    return subject, body


def compose_new_password(settings: Any, *, first_name: str, address: str,
                         password: str) -> tuple[str, str]:
    """Email 2 (ruling TP6): subject and HTML body."""
    e = html.escape
    hello = f"Hello {e(first_name)}," if first_name else "Hello,"
    subject = render_text("A new password for your {{org}} email account", settings)
    body = (
        f"<p>{hello}</p>"
        f"<p>{e(render_text('A new temporary password has been set for your {{org}} email account.', settings))} "
        f"Your previous password no longer works.</p>"
        f"<p>Email address: {e(address)}<br>"
        f"Temporary password: {e(password)}</p>"
        f"<p>Sign in at https://mail.google.com with these. Google will ask you to choose "
        f"your own password the first time.</p>"
        f"<p>If you did not ask for this, reply to this email and tell us.</p>"
    )
    return subject, body


async def _deliver(settings: Any, *, to: Optional[str], address: str,
                   compose: Callable[[], tuple[str, str]], sender: Optional[Sender],
                   what: str) -> PasswordMailResult:
    """Email a temporary password to ``to`` from the shared mailbox.

    Checks, before any send: a recovery address exists, a shared mailbox is set,
    and the address is not on the Sandbox address domain (the Gmail send's own
    guard is the second net). ``compose`` is called only after the checks. Any
    failure of the send becomes a not-sent result with the send's own short
    reason; nothing here raises.
    """
    to = (to or "").strip() or None
    if not to:
        return PasswordMailResult(False, None, NO_PERSONAL_EMAIL)
    if not (getattr(settings, "ops_mailbox", "") or "").strip():
        return PasswordMailResult(False, to, NO_SHARED_MAILBOX)
    from core.sandbox_addresses import is_sandbox_address, sandbox_domain

    if is_sandbox_address(to, sandbox_domain(settings)):
        return PasswordMailResult(False, to, SANDBOX)
    subject, body = compose()
    if sender is None:
        from passwords.mail import send_shared as sender
    try:
        await sender(settings, [to], subject, body)
    except Exception as exc:  # noqa: BLE001 — a failed send never fails the caller
        from core.gmail import SandboxAddressRefused

        cause: Optional[BaseException] = exc
        while cause is not None:
            if isinstance(cause, SandboxAddressRefused):
                return PasswordMailResult(False, to, SANDBOX)
            cause = cause.__cause__
        # The exception's text only: the body (and so the password) is never in it.
        log.warning("%s %s: the temporary password email to %s failed: %s",
                    what, address, to, exc)
        return PasswordMailResult(False, to, SEND_FAILED, str(exc))
    return PasswordMailResult(True, to)


async def send_new_mailbox_password(
    settings: Any, *, to: Optional[str], first_name: str, address: str, password: str,
    sender: Optional[Sender] = None,
) -> PasswordMailResult:
    """Email 1: the new mailbox's temporary password, to ``to``, from the
    shared mailbox (see :func:`_deliver` for the checks). Never raises."""
    return await _deliver(
        settings, to=to, address=address, sender=sender, what="new mailbox",
        compose=lambda: compose_new_mailbox(
            settings, first_name=first_name, address=address, password=password))


async def send_new_password(
    settings: Any, *, to: Optional[str], first_name: str, address: str, password: str,
    sender: Optional[Sender] = None,
) -> PasswordMailResult:
    """Email 2: a new temporary password set by **Send a new temporary
    password**, to Google's recovery email ``to`` (ruling TP2), from the shared
    mailbox. Never raises."""
    return await _deliver(
        settings, to=to, address=address, sender=sender, what="mailbox",
        compose=lambda: compose_new_password(
            settings, first_name=first_name, address=address, password=password))


def mailer(settings: Any, sender: Optional[Sender] = None):
    """The callable ``provision_mentor_mailbox_steps`` takes as ``password_mail``."""

    async def _send(*, to: Optional[str], first_name: str, address: str,
                    password: str) -> PasswordMailResult:
        return await send_new_mailbox_password(
            settings, to=to, first_name=first_name, address=address, password=password,
            sender=sender)

    return _send
