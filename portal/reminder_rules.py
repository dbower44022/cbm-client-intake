"""The rules behind the home page's Reminders (``HOME_REMINDER_RULES``;
prds/164-dismiss-reminders-plan.md, rulings DR1 to DR22).

- **The types**: which Reminders there are, whether each is on, and the
  number of days of the types that have one. Email and Summary are not here:
  they left the home page (DR3, DR4).
- **The contact rules** (DR7): each has a percentage of the record's agreed
  cadence and a number of days for a record with no cadence. A rule has an
  ``id`` of its own, so changing its figures never brings back what a member
  dismissed under it.
- **The cadence in days** (DR17): the CRM's own words, matched without regard
  to capitals, hyphens or spaces. A word the application does not know counts
  as no cadence, and is logged once.

:func:`current` is the one way to read the rules in force.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional

log = logging.getLogger("cbm_intake.portal")


@dataclass(frozen=True)
class ReminderType:
    key: str
    label: str
    on: bool = True               # until an administrator says otherwise
    days: Optional[int] = None    # None: this type has no number of days


#: Every type, in the order the settings screen lists them.
TYPES: tuple[ReminderType, ...] = (
    ReminderType("client", "Client contact"),
    ReminderType("overdue", "Overdue"),
    ReminderType("notes", "Notes", days=30),
    ReminderType("new", "New", days=7),
    ReminderType("feedback", "Feedback", days=30),
    ReminderType("reportq", "Question"),
    ReminderType("report", "Report"),
    ReminderType("calls", "Calls"),
    ReminderType("declined", "Declined"),
    ReminderType("staff", "Staff"),
    ReminderType("course", "Course"),
)


@dataclass(frozen=True)
class ContactRule:
    id: str
    percent: int      # of the record's cadence
    days: int         # for a record with no cadence


#: A chapter starts with these two, for each kind of record (DR7, DR22).
STARTING_RULES: tuple[ContactRule, ...] = (
    ContactRule("first", 200, 31),
    ContactRule("second", 300, 60),
)
#: The types whose Reminders come from contact rules.
CONTACT_TYPES: tuple[str, ...] = ("client",)


@dataclass(frozen=True)
class Rules:
    off: frozenset[str] = frozenset(t.key for t in TYPES if not t.on)
    days: Mapping[str, int] = field(
        default_factory=lambda: {t.key: t.days for t in TYPES if t.days is not None})
    contact: Mapping[str, tuple[ContactRule, ...]] = field(
        default_factory=lambda: {k: STARTING_RULES for k in CONTACT_TYPES})

    def on(self, key: str) -> bool:
        return key not in self.off


DEFAULTS = Rules()


def current(settings: Any) -> Rules:
    """The rules in force on this system."""
    return DEFAULTS


# --- the cadence ------------------------------------------------------------------

#: The CRM's words for a cadence, squeezed (:func:`_squeeze`), in days. None
#: is a cadence that sets no interval: the rules use their days.
CADENCE_DAYS: dict[str, Optional[int]] = {
    "weekly": 7,
    "biweekly": 14,
    "every2weeks": 14,
    "monthly": 30,
    "every2months": 61,
    "quarterly": 91,
    "every3months": 91,
    "semiannually": 182,
    "every6months": 182,
    "annually": 365,
    "yearly": 365,
    "asneeded": None,
}
_unknown: set[str] = set()


def _squeeze(value: Any) -> str:
    return re.sub(r"[\s\-\u2010-\u2015]+", "", str(value or "")).lower()


def cadence_days(value: Any) -> Optional[int]:
    """The interval a cadence sets, in days; None when it sets none."""
    word = _squeeze(value)
    if not word:
        return None
    if word not in CADENCE_DAYS:
        if word not in _unknown:
            _unknown.add(word)
            log.warning("reminders: the cadence %r is not known, so it counts as no cadence", value)
        return None
    return CADENCE_DAYS[word]


def reached(rules: tuple[ContactRule, ...], days: float,
            interval: Optional[int]) -> Optional[ContactRule]:
    """The highest rule a gap of ``days`` has reached, or None. Highest is
    the one that takes longest to reach for THIS record, so the order the
    rules are listed in never matters."""
    def after(rule: ContactRule) -> float:
        return rule.percent * interval / 100 if interval else float(rule.days)

    met = [r for r in rules if days >= after(r)]
    return max(met, key=lambda r: (after(r), r.percent, r.days, r.id)) if met else None
