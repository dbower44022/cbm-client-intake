"""Invented training addresses never leave the system.

A deployment that holds invented training data names the domain its invented
addresses sit on in ``SANDBOX_ADDRESS_DOMAIN`` (System Settings →
Platform → Training sandbox). The domain has no mailboxes, so a mentor's own
send already fails at Google. This module stops the paths that do NOT go out as the mentor's own address: a send
as the shared mailbox, a Drive share, a Google group membership and the
mailing service's lists. Each of those four calls :func:`is_sandbox_address`
at the last step before it reaches outside. A session's calendar event,
which does go out as the mentor's own address, checks it too
(``sessions/gcal._client_for_user``), so a trainee reads a plain note rather
than Google's raw ``invalid_grant`` and advice to retry.

Why a setting and not the CRM's address: the Business Mentors Association's
system is a real chapter AND the training system (Association rulings 72 and
77), so its shared mailbox, Drive and group stay switched on, and only the
invented addresses must be kept in. Empty (the default) changes nothing.

Read per call through :func:`core.config.get_settings`, so a change at
``/setup`` applies at once.
"""

from __future__ import annotations

from email.utils import getaddresses
from typing import Iterable, Optional


def sandbox_domain(settings: Optional[object] = None) -> str:
    """The configured sandbox address domain, lower-case, or ``""``."""
    if settings is None:
        from .config import get_settings

        settings = get_settings()
    return (getattr(settings, "sandbox_address_domain", "") or "").strip().lower().lstrip("@.")


def is_sandbox_address(address: str, domain: Optional[str] = None) -> bool:
    """True when ``address`` is on the sandbox domain or one of its subdomains.

    ``domain`` defaults to the live setting. An empty setting matches nothing.
    """
    domain = sandbox_domain() if domain is None else domain.strip().lower().lstrip("@.")
    if not domain:
        return False
    _, _, host = (address or "").strip().lower().rpartition("@")
    host = host.rstrip(">").strip()
    return bool(host) and (host == domain or host.endswith("." + domain))


def sandbox_recipients(headers: Iterable[str], domain: Optional[str] = None) -> list[str]:
    """Every address in the given To/Cc/Bcc header values that is a sandbox address."""
    domain = sandbox_domain() if domain is None else domain
    if not domain:
        return []
    found = []
    for _, address in getaddresses([h for h in headers if h]):
        if address and is_sandbox_address(address, domain):
            found.append(address)
    return found


def setting_place() -> str:
    """Where the setting is, in the words of the System Settings page this
    deployment shows: its sub-tab and heading, or its older group while
    ``SETTINGS_AREAS`` is off. Read from the page's own tables, so moving the
    setting moves the message with it."""
    from .config import get_settings
    from .settings_areas import PLACEMENT
    from .settings_registry import spec_for

    if not get_settings().settings_areas:
        return f"System Settings → {spec_for('sandbox_address_domain').group} → Sandbox address domain"
    area, heading = PLACEMENT["sandbox_address_domain"]
    return f"System Settings → {area} → {heading} → Sandbox address domain"


def refusal(address: str, domain: Optional[str] = None) -> str:
    """The one sentence every refusal uses, so the four places read alike."""
    domain = sandbox_domain() if domain is None else domain
    return (f"{address} is an invented training address (on {domain}), and this system "
            f"never sends to, shares with or lists one. {setting_place()}.")


# --- Training mentors (topic 146, rulings TM1 to TM4) -------------------------
#
# A mentor is a TRAINING mentor when the switch ``TRAINING_MENTORS`` is on, the
# Sandbox address domain is set, and the mentor's personal email (the linked
# Contact's ``emailAddress``, which ``CMentorProfile.personalEmail`` mirrors)
# is on that domain. Mentor Administration then makes no Google mailbox for
# them, gives them firstname.lastname@ the sandbox domain, and creates their CRM
# login with no welcome email. Off, or with the domain empty, nothing changes.
# One rule for every caller: Mentor Administration's provisioning and status
# sweep, and User Administration's account view.


def training_domain(settings: Optional[object] = None) -> str:
    """The sandbox domain while ``TRAINING_MENTORS`` is on, else ``""``."""
    if settings is None:
        from .config import get_settings

        settings = get_settings()
    if not getattr(settings, "training_mentors", False):
        return ""
    return sandbox_domain(settings)


def is_training_mentor(personal_email: str, settings: Optional[object] = None) -> bool:
    """True when ``personal_email`` makes its mentor a training mentor: the
    switch is on, the Sandbox address domain is set, and the address is on it."""
    domain = training_domain(settings)
    return bool(domain) and is_sandbox_address(personal_email, domain)


def is_training_account(address: str, settings: Optional[object] = None) -> bool:
    """True when a login or mentor address is a training one: on the sandbox
    domain while ``TRAINING_MENTORS`` is on. Same test as
    :func:`is_training_mentor`, named for the caller that holds a login's user
    name rather than a personal email."""
    return is_training_mentor(address, settings)
