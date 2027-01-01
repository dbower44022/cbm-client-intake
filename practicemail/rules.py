"""What the practice mailbox page may read, and whom it may write to
(prds/156-practice-mailbox-plan.md, ruling 156.7).

Every limit of the page is decided here, on the server. The page exists only
on a training system: it needs its switch (``PRACTICE_MAIL``), its one mailbox
(``PRACTICE_MAILBOX``) and the *Sandbox address domain*, which only a training
system has. The training mail domain is the domain of that mailbox, or the one
in ``PRACTICE_MAIL_DOMAIN``.

With that setting the mailbox may be one that also holds somebody's own mail,
which Google passes the training domain's mail on to. Then the page shows a
conversation only when EVERY message in it is practice mail (:func:`is_private`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Optional

from core.config import get_settings
from core.gmail import ParsedGmailMessage
from core.sandbox_addresses import is_sandbox_address, sandbox_domain

#: Mail older than this is neither listed nor opened.
DAYS_SHOWN = 7

#: The practice people of the courses, by the first part of their address.
#: With a trainee's two initials: riley.js@<the training mail domain>.
PEOPLE: dict[str, tuple[str, str]] = {
    "riley": ("Riley", "Asker"),
    "morgan": ("Morgan", "Baker"),
    "walkup": ("Walk", "Up"),
}

#: The one member whose mailbox the page may open: the testers' standing test
#: member (ruling TR5), who is nobody. A constant and not a setting or a CRM
#: field, so nothing typed on a screen can name a second member. The same
#: address as scripts/tester/set_member_password.py; a test compares them.
TEST_MEMBER = "tess.tester@mentorsassociation.org"

_INITIALS = re.compile(r"[a-z]{2}")
_ADDRESS = re.compile(r"[a-z0-9][a-z0-9._+'-]{0,63}@[a-z0-9-]+(\.[a-z0-9-]+)+")


class Refused(Exception):
    """A limit of the page; the message is for the reader."""


def mailbox(settings: Any = None) -> str:
    """The one mailbox of the page, lower-case, or ``""``."""
    settings = settings or get_settings()
    return (getattr(settings, "practice_mailbox", "") or "").strip().lower()


def active(settings: Any = None) -> bool:
    """Whether the page exists here at all. False answers 404 and names it in no menu."""
    settings = settings or get_settings()
    return bool(getattr(settings, "practice_mail", False) and mailbox(settings) and sandbox_domain(settings))


def domain(settings: Any = None) -> str:
    """The training mail domain: the one in the setting, else the mailbox's own."""
    settings = settings or get_settings()
    named = (getattr(settings, "practice_mail_domain", "") or "").strip().lower().lstrip("@")
    return named or _home(settings)


def _home(settings: Any) -> str:
    """The domain the mailbox itself is on."""
    return mailbox(settings).rpartition("@")[2]


def borrowed(settings: Any = None) -> bool:
    """Whether the mailbox is at another domain, so it holds other mail too."""
    settings = settings or get_settings()
    return domain(settings) != _home(settings)


def is_test_members(settings: Any = None) -> bool:
    """Whether the mailbox is the standing test member's, lent to the page: on a
    training system only, and only with a training mail domain of its own."""
    settings = settings or get_settings()
    return mailbox(settings) == TEST_MEMBER and bool(sandbox_domain(settings)) and borrowed(settings)


def shared_mailbox(settings: Any = None) -> str:
    settings = settings or get_settings()
    return (getattr(settings, "ops_mailbox", "") or "").strip().lower()


def _chapter_domains(settings: Any) -> set[str]:
    named = [settings.mentor_email_domain, *settings.comms_internal_domains_list]
    return {d.strip().lower().lstrip("@") for d in named if d and d.strip()}


def _domain_problem(settings: Any) -> str:
    """Why the training mail domain in the setting is refused, or ``""``. Mail
    may be sent to any address on it, so it is never one where real people are."""
    named, own = domain(settings), _chapter_domains(settings)
    if not _ADDRESS.fullmatch(f"a@{named}"):
        return f"The setting Training mail domain holds {named}, which is not a domain."
    if named in own or named == shared_mailbox(settings).rpartition("@")[2]:
        return f"The setting Training mail domain holds {named}, which is the chapter's own mail domain."
    if is_sandbox_address(f"a@{named}", sandbox_domain(settings)):
        return f"The setting Training mail domain holds {named}, which can never receive mail."
    if not any(named.endswith(f".{d}") for d in own | {_home(settings)}):
        return (f"The setting Training mail domain holds {named}, which is not beneath the chapter's own mail "
                "domain or the practice mailbox's.")
    return ""


def mailbox_problem(settings: Any = None) -> str:
    """Why the address in the setting is refused, or ``""``. The check against
    the members' own records is the service's, which can read the CRM."""
    settings = settings or get_settings()
    address = mailbox(settings)
    if not _ADDRESS.fullmatch(address):
        return f"The setting Practice mailbox holds {address}, which is not an email address."
    others = {shared_mailbox(settings), (settings.alert_email_from or "").strip().lower(),
              *(a.lower() for a in settings.alert_email_to_list)}
    if address in others:
        return f"{address} is a mailbox the chapter itself uses, so this page does not open it."
    if borrowed(settings):
        problem = _domain_problem(settings)
        if problem:
            return problem
    if _home(settings) in _chapter_domains(settings) and not is_test_members(settings):
        return (f"{address} is on the chapter's own mail domain, where members have their mailboxes, "
                "so this page does not open it.")
    if is_sandbox_address(address, sandbox_domain(settings)):
        return f"{address} is an invented address that can never receive mail."
    return ""


@dataclass(frozen=True)
class Person:
    """Someone a trainee writes as."""

    address: str
    name: str


def practice_person(key: str, initials: str, settings: Any = None) -> Person:
    """A person of the fixed list with the trainee's initials, or :class:`Refused`."""
    who = PEOPLE.get((key or "").strip().lower())
    letters = (initials or "").strip().lower()
    if who is None:
        raise Refused("Choose who the message is from.")
    if not _INITIALS.fullmatch(letters):
        raise Refused("Choose your two initials first.")
    return Person(f"{key.strip().lower()}.{letters}@{domain(settings)}", f"{who[0]} {who[1]} {letters.upper()}")


def is_practice_address(address: str, settings: Any = None) -> bool:
    """An address at exactly the training mail domain, other than the mailbox's
    own, and other than its owner's name at that domain."""
    settings = settings or get_settings()
    address = (address or "").strip().lower()
    local, _, at = address.rpartition("@")
    return bool(_ADDRESS.fullmatch(address)) and at == domain(settings) and address != mailbox(settings) \
        and not (borrowed(settings) and local.partition("+")[0] == mailbox(settings).partition("@")[0])


def name_for(address: str, given: str = "", settings: Any = None) -> str:
    """The name shown for a practice address: the fixed person's, else the one
    the email gave, else the address's first part."""
    key, _, letters = (address or "").partition("@")[0].rpartition(".")
    if key in PEOPLE and _INITIALS.fullmatch(letters):
        return practice_person(key, letters, settings).name
    given = (given or "").strip()
    return given if given and "@" not in given else address.partition("@")[0]


def check_recipient(typed: str, settings: Any = None) -> str:
    """The address a NEW message may go to, or :class:`Refused`. One address only."""
    settings = settings or get_settings()
    address = (typed or "").strip().lower()
    if not address:
        raise Refused("Type the address the message goes to.")
    if not _ADDRESS.fullmatch(address):
        raise Refused(f"{typed.strip()[:120]} is not one email address. Type a single address.")
    shared = shared_mailbox(settings)
    if (shared and address == shared) or is_practice_address(address, settings):
        return address
    where = f"{shared} or to " if shared else ""
    raise Refused(f"Not sent. {address} is outside the training. A practice message goes only to "
                  f"{where}an address ending @{domain(settings)}.")


def author(parsed: ParsedGmailMessage, settings: Any = None) -> Optional[Person]:
    """The practice person who wrote this message on the page, or ``None``.

    Google sends every message under the mailbox's own address, so the person
    is in Reply-To. It counts only on a message from the practice mailbox."""
    if not active(settings) or parsed.from_address != mailbox(settings):
        return None
    if not is_practice_address(parsed.reply_to, settings):
        return None
    return Person(parsed.reply_to, name_for(parsed.reply_to, parsed.from_name, settings))


def as_person(parsed: ParsedGmailMessage, settings: Any = None) -> ParsedGmailMessage:
    """``parsed`` with the practice person as its sender, where one wrote it.
    Any other message is returned untouched, and so is every message on a
    system without the page. Submission Admin reads each message through this,
    or every trainee's email would become one contact."""
    who = author(parsed, settings)
    if who is not None:
        parsed.from_address, parsed.from_name = who.address, who.name
    return parsed


def parties(parsed: ParsedGmailMessage, settings: Any = None) -> dict[str, str]:
    """``{address: name}`` of the practice people this message is to or from.
    Empty means the page never shows it: Google's own mail to the mailbox."""
    settings = settings or get_settings()
    found: dict[str, str] = {}
    if is_private(parsed, settings):
        return found
    who = author(parsed, settings)
    if who is not None:
        found[who.address] = who.name
    for given, address in [*parsed.to_named, *parsed.cc_named]:
        if is_practice_address(address, settings):
            found.setdefault(address, name_for(address, given, settings))
    return found


def is_private(parsed: ParsedGmailMessage, settings: Any = None) -> bool:
    """Whether this message, and so its whole conversation, belongs to the
    mailbox's owner. Never so in a mailbox of the page's own.

    Practice mail is one of two things, and anything else is private:

    - written on this page: sent from the mailbox with a practice person in
      Reply-To, and not to the mailbox itself;
    - sent to the training domain: Google's rule passed it on (without that
      mark it came to the owner directly, by To, Cc, Bcc or a list), a
      practice address is in To or Cc, and nobody else at the owner's domain
      is, since that could be the owner by another address or a group."""
    settings = settings or get_settings()
    if not borrowed(settings):
        return False
    passed_on = is_practice_address(parsed.routed_from, settings)
    everyone = {*parsed.to_addresses, *parsed.cc_addresses, *parsed.bcc_addresses}
    if author(parsed, settings) is not None:
        return not ("SENT" in parsed.label_ids or passed_on) or mailbox(settings) in everyone
    if parsed.from_address == mailbox(settings) or not passed_on:
        return True
    if not any(is_practice_address(a, settings) for a in [*parsed.to_addresses, *parsed.cc_addresses]):
        return True
    return any(a.rpartition("@")[2] == _home(settings) and a != shared_mailbox(settings) for a in everyone)


def reply_target(parsed: ParsedGmailMessage, settings: Any = None) -> str:
    """Who an answer to this message goes to: whoever wrote it. A Reply-To is
    followed only to the shared mailbox or a practice person, so an outside
    email can never point an answer at a third party."""
    settings = settings or get_settings()
    who = author(parsed, settings)
    if who is not None:
        return who.address
    wanted = (parsed.reply_to or "").lower()
    if wanted and (wanted == shared_mailbox(settings) or is_practice_address(wanted, settings)):
        return wanted
    if not _ADDRESS.fullmatch(parsed.from_address) or parsed.from_address == mailbox(settings):
        raise Refused("This email has no writer to answer.")
    return parsed.from_address
