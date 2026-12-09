"""Set-password links: made, emailed through Gmail, and used to set a CRM
password (prds/crm-email-elimination-plan.md, E1 = A; phase 0 findings § 5a).

The CRM sends nothing here. The application makes a single-use link, emails
it from the shared mailbox, and when the person chooses a password the
provisioning administrator sets it with ``PUT User/{id}``. Phase 0 showed two
things this module must do because the CRM does not:

* an administrator set skips the CRM's password rules, so they are checked
  here, with a floor of ``MIN_LENGTH`` characters (announced 12-07-26);
* setting a password ends every existing sign-in of the account; for a reset
  that is the intended effect.

No password is ever logged, stored or returned.
"""

from __future__ import annotations

import logging
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Optional

from core.espo import EspoError

from . import mail
from .store import RESET, WELCOME, is_open

log = logging.getLogger("cbm_intake.passwords")

#: The least a chosen password may have, whatever the CRM says (plan § 5a):
#: the default of ``PASSWORD_MIN_LENGTH``, and the lowest it may be set to.
MIN_LENGTH = 10
LOWEST_MIN_LENGTH = 6
MAX_LENGTH = 256
#: Links made for one account in one hour, beyond which no more are made.
MAX_LINKS_PER_HOUR = 3
#: Account types that sign in with a password.
PERSON_TYPES = ("regular", "admin", "portal")

USER = "User"


class Refused(Exception):
    """Said to the person in these words; nothing was changed."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


@dataclass
class Sent:
    user_id: str
    user_name: str
    email: str
    expires_at: datetime


AdminFactory = Callable[[], Awaitable[Any]]
Sender = Callable[[Any, list[str], str, str], Awaitable[None]]


def enabled(settings: Any) -> bool:
    return bool(getattr(settings, "app_password_mail", False))


def lifetime(settings: Any, purpose: str) -> timedelta:
    if purpose == WELCOME:
        return timedelta(days=max(1, int(getattr(settings, "password_welcome_link_days", 7) or 7)))
    return timedelta(minutes=max(10, int(getattr(settings, "password_reset_link_minutes", 120) or 120)))


def min_length(settings: Any) -> int:
    """``PASSWORD_MIN_LENGTH``, never below ``LOWEST_MIN_LENGTH`` (Doug,
    12-07-26: a setting; refused below 6 at System Settings, Doug 12-09-26)."""
    try:
        n = int(getattr(settings, "password_min_length", MIN_LENGTH) or MIN_LENGTH)
    except (TypeError, ValueError):
        n = MIN_LENGTH
    return max(LOWEST_MIN_LENGTH, min(n, MAX_LENGTH))


def link_url(settings: Any, token: str) -> str:
    return f"{(getattr(settings, 'app_base_url', '') or '').strip().rstrip('/')}/password/{token}"


# --- the rules ----------------------------------------------------------------

def _count(data: dict[str, Any], key: str) -> int:
    try:
        return max(0, int(data.get(key) or 0))
    except (TypeError, ValueError):
        return 0


def rules_in_words(crm_settings: dict[str, Any], floor: int = MIN_LENGTH) -> list[str]:
    """The rules the page shows: the floor, then the CRM's own."""
    from mysettings.router import password_rules

    length = max(floor, _count(crm_settings, "passwordStrengthLength"))
    rest = {k: v for k, v in crm_settings.items() if k != "passwordStrengthLength"}
    return [f"at least {length} characters"] + password_rules(rest)


def problems(password: str, crm_settings: dict[str, Any], floor: int = MIN_LENGTH) -> list[str]:
    """What is wrong with a chosen password, in words; empty when it passes."""
    out: list[str] = []
    length = max(floor, _count(crm_settings, "passwordStrengthLength"))
    if len(password) < length:
        out.append(f"it needs at least {length} characters")
    if len(password) > MAX_LENGTH:
        out.append(f"it may have at most {MAX_LENGTH} characters")
    letters = sum(1 for c in password if c.isalpha())
    digits = sum(1 for c in password if c.isdigit())
    others = sum(1 for c in password if not c.isalnum())
    need = _count(crm_settings, "passwordStrengthLetterCount")
    if letters < need:
        out.append(f"it needs at least {need} letter{'s' if need != 1 else ''}")
    need = _count(crm_settings, "passwordStrengthNumberCount")
    if digits < need:
        out.append(f"it needs at least {need} digit{'s' if need != 1 else ''}")
    need = _count(crm_settings, "passwordStrengthSpecialCharacterCount")
    if others < need:
        out.append(f"it needs at least {need} character{'s' if need != 1 else ''} "
                   "that is not a letter or digit")
    if crm_settings.get("passwordStrengthBothCases") and not (
            any(c.isupper() for c in password) and any(c.islower() for c in password)):
        out.append("it needs both capital and small letters")
    return out


async def crm_settings(admin: Any) -> dict[str, Any]:
    data = await admin.action("GET", "Settings")
    return data if isinstance(data, dict) else {}


# --- making and sending a link ------------------------------------------------

async def _account(admin: Any, user_id: str) -> dict[str, Any]:
    rec = await admin.get(USER, user_id, select="id,name,userName,type,isActive,emailAddress")
    if not rec or rec.get("deleted"):
        raise Refused("This account no longer exists.", status=404)
    return rec


def _check_account(rec: dict[str, Any], purpose: str, crm: dict[str, Any]) -> str:
    """The address to send to, or a refusal in words."""
    if (rec.get("type") or "") not in PERSON_TYPES:
        raise Refused("An API user signs in with a key, not a password.")
    if not rec.get("isActive"):
        raise Refused("This account is inactive. Activate it first; an inactive account "
                      "cannot sign in.")
    email = (rec.get("emailAddress") or "").strip()
    if not email:
        raise Refused("This account has no email address, so there is nowhere to send the "
                      "link. Add one with Edit first.")
    if purpose == RESET and rec.get("type") == "admin" and crm.get("passwordRecoveryForAdminDisabled"):
        raise Refused("The CRM's settings do not allow password recovery for an administrator "
                      "account.")
    return email


async def send_link(*, store: Any, admin: Any, settings: Any, user_id: str, purpose: str,
                    created_by: str, sender: Optional[Sender] = None,
                    now: Optional[datetime] = None) -> Sent:
    """Make a link for one account and email it. Raises ``Refused`` in words,
    ``EspoError`` when the CRM cannot be read, and the sender's own error when
    the email cannot go (the link then stays made but unsent, and the next
    link replaces it)."""
    if store is None:
        raise Refused("Set-password links need the application database, which this "
                      "deployment does not have.", status=503)
    now = now or datetime.now(timezone.utc)
    rec = await _account(admin, user_id)
    crm = await crm_settings(admin)
    email = _check_account(rec, purpose, crm)
    if await store.count_since(user_id, now - timedelta(hours=1)) >= MAX_LINKS_PER_HOUR:
        raise Refused("Three links were sent to this account in the last hour. Wait an hour "
                      "before sending another.", status=429)
    life = lifetime(settings, purpose)
    token = await store.create(user_id=user_id, user_name=rec.get("userName") or "",
                               purpose=purpose, email=email, created_by=created_by,
                               lifetime=life, now=now)
    subject, body = mail.compose(settings, purpose=purpose, user_name=rec.get("userName") or "",
                                 first_name=(rec.get("name") or "").split(" ")[0],
                                 url=link_url(settings, token), lifetime=life)
    await (sender or mail.send_shared)(settings, [email], subject, body)
    log.info("passwords: %s link sent for %s by %s", purpose, rec.get("userName"), created_by)
    return Sent(user_id=user_id, user_name=rec.get("userName") or "", email=email,
                expires_at=now + life)


async def generate_and_send(*, store: Any, admin: Any, settings: Any, user_id: str,
                            created_by: str, sender: Optional[Sender] = None) -> Sent:
    """User Administration's *Generate password* with the switch on: the old
    password stops working at once (an unusable random one is set, never
    shown), then a link to choose a new one is emailed. No password is
    emailed. Every refusal comes before the password is touched."""
    if store is None:
        raise Refused("Set-password links need the application database, which this "
                      "deployment does not have.", status=503)
    rec = await _account(admin, user_id)
    _check_account(rec, RESET, await crm_settings(admin))
    if await store.count_since(user_id, datetime.now(timezone.utc) - timedelta(hours=1)) \
            >= MAX_LINKS_PER_HOUR:
        raise Refused("Three links were sent to this account in the last hour. Wait an hour "
                      "before sending another. The password was not changed.", status=429)
    unusable = secrets.token_urlsafe(48)
    await admin.update(USER, user_id, {"password": unusable, "passwordConfirm": unusable})
    return await send_link(store=store, admin=admin, settings=settings, user_id=user_id,
                           purpose=RESET, created_by=created_by, sender=sender)


async def forgot(*, store: Any, admin: Any, settings: Any, user_name: str, email: str,
                 sender: Optional[Sender] = None) -> str:
    """"Forgot your password?" with the switch on. Sends a link only when the
    user name and the email address belong to the same active sign-in and the
    CRM allows recovery for it. Never raises and never says which: the caller
    answers in the same words either way (plan E1). Returns one word for the
    log: sent, nomatch, refused, disabled or failed."""
    name, address = (user_name or "").strip(), (email or "").strip().lower()
    if not name or not address or store is None:
        return "nomatch"
    try:
        rec = await admin.find_one(USER, "userName", name, select="id,userName,type,emailAddress")
        if not rec or (rec.get("emailAddress") or "").strip().lower() != address:
            return "nomatch"
        crm = await crm_settings(admin)
        if crm.get("passwordRecoveryDisabled") or crm.get("passwordRecoveryEnabled") is False \
                or (crm.get("passwordRecoveryForInternalUsersDisabled")
                    and rec.get("type") in ("regular", "admin")):
            return "disabled"
        await send_link(store=store, admin=admin, settings=settings, user_id=rec["id"],
                        purpose=RESET, created_by="Forgot your password", sender=sender)
        return "sent"
    except Refused as exc:
        log.info("passwords: forgot for %s refused: %s", name, exc)
        return "refused"
    except Exception as exc:  # noqa: BLE001 — never said to the asker; logged
        log.warning("passwords: forgot for %s failed: %s", name, exc)
        return "failed"


# --- using a link -------------------------------------------------------------

async def open_link(store: Any, token: str) -> Optional[dict[str, Any]]:
    """The link's row when it can still be used, else None."""
    if store is None:
        return None
    row = await store.find(token)
    return row if is_open(row) else None


async def set_password(*, store: Any, admin: Any, token: str, password: str,
                       floor: int = MIN_LENGTH) -> dict[str, Any]:
    """Check the password, close the link, set it in the CRM. Raises
    ``Refused`` in words; the link is reopened when the CRM refuses."""
    row = await open_link(store, token)
    if row is None:
        raise Refused("This link is no longer valid.", status=404)
    rec = await _account(admin, row["user_id"])
    if (rec.get("type") or "") not in PERSON_TYPES or not rec.get("isActive"):
        raise Refused("This account can no longer sign in. Ask an administrator.", status=409)
    wrong = problems(password, await crm_settings(admin), floor)
    if wrong:
        raise Refused("The password was not set: " + "; ".join(wrong) + ".")
    if not await store.use(token):
        raise Refused("This link is no longer valid.", status=404)
    try:
        await admin.update(USER, row["user_id"], {"password": password, "passwordConfirm": password})
    except EspoError:
        await store.reopen(token)
        raise
    return {"userId": row["user_id"], "userName": row["user_name"], "purpose": row["purpose"]}


# --- for the callers that have no administrator of their own ------------------

#: What "Forgot your password?" says with the switch on, whatever happened (E1).
FORGOT_SENT = ("If that user name and email address belong to a sign-in here, an email "
               "with a link to choose a new password is on its way. The link works once. "
               "If nothing arrives within a few minutes, check your spam folder, then ask "
               "an administrator.")


async def forgot_in_background(store: Any, settings: Any, user_name: str, email: str) -> None:
    """``forgot`` as the provisioning administrator, run after the answer has
    gone, so the time taken says nothing about whether the sign-in exists."""
    from core.admin_client import admin_client_factory

    factory = admin_client_factory(settings)
    if factory is None:
        log.warning("passwords: forgot for %s: no provisioning sign-in", user_name)
        return
    try:
        admin = await factory()
    except Exception as exc:  # noqa: BLE001 — logged; the asker was already answered
        log.warning("passwords: forgot for %s: provisioning sign-in failed: %s", user_name, exc)
        return
    outcome = await forgot(store=store, admin=admin, settings=settings, user_name=user_name,
                           email=email)
    log.info("passwords: forgot for %s: %s", user_name, outcome)
