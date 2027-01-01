"""What the practice mailbox page may read, and whom it may write to
(prds/156-practice-mailbox-plan.md, ruling 156.7).

Every limit of the page is decided here, on the server. The page exists only
on a training system: it needs its switch (``PRACTICE_MAIL``), its one mailbox
(``PRACTICE_MAILBOX``) and the *Sandbox address domain*, which only a training
system has. The training mail domain is the domain of that mailbox, so the two
can never disagree.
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
    """The training mail domain: the mailbox's own."""
    return mailbox(settings).rpartition("@")[2]


def shared_mailbox(settings: Any = None) -> str:
    settings = settings or get_settings()
    return (getattr(settings, "ops_mailbox", "") or "").strip().lower()


def _chapter_domains(settings: Any) -> set[str]:
    named = [settings.mentor_email_domain, *settings.comms_internal_domains_list]
    return {d.strip().lower().lstrip("@") for d in named if d and d.strip()}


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
    if domain(settings) in _chapter_domains(settings):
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
    """An address at exactly the training mail domain, other than the mailbox's own."""
    address = (address or "").strip().lower()
    return bool(_ADDRESS.fullmatch(address)) and address.rpartition("@")[2] == domain(settings) \
        and address != mailbox(settings)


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
    who = author(parsed, settings)
    if who is not None:
        found[who.address] = who.name
    for given, address in [*parsed.to_named, *parsed.cc_named]:
        if is_practice_address(address, settings):
            found.setdefault(address, name_for(address, given, settings))
    return found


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
