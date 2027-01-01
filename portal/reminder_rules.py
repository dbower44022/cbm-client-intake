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

:func:`current` is the one way to read the rules in force. A chapter's
administrators change them on System Settings' Reminders tab (rulings DR8 and
DR21); they are kept in one setting, ``HOME_REMINDER_SETTINGS``, as JSON::

    {"types": {"calls": {"on": false}, "notes": {"days": 14}},
     "contact": {"client": [{"id": "first", "percent": 200, "days": 31}]}}

What it does not name keeps its starting value, and a type this release does
not know is left alone, so a release can add one or go back. The same shape
can later hold one member's own rules (DR8). Rules that cannot be read give
the starting rules, never an empty list.
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Mapping, Optional

log = logging.getLogger("cbm_intake.portal")


@dataclass(frozen=True)
class ReminderType:
    key: str
    label: str
    shows: str                    # what it is for, on the settings screen
    on: bool = True               # until an administrator says otherwise
    days: Optional[int] = None    # None: this type has no number of days


#: Every type, in the order the settings screen lists them.
TYPES: tuple[ReminderType, ...] = (
    ReminderType("client", "Client contact", "A client the mentor has not contacted for too long."),
    ReminderType("partner", "Partner contact", "A partner its managers have not contacted for too long.", on=False),
    ReminderType("funder", "Funder contact", "A funder its managers have not contacted for too long.", on=False),
    ReminderType("overdue", "Overdue", "A session whose time has passed and is still marked Scheduled."),
    ReminderType("notes", "Notes", "A completed session with no notes. It shows for this many days after the session.",
                 days=30),
    ReminderType("calendar", "Calendar", "A coming meeting in the member's own Google Calendar with a client, partner "
                                         "or funder, and no session for it. It shows for meetings in the next number "
                                         "of days.", days=14),
    ReminderType("new", "New", "A client newly assigned to the mentor. It shows for this many days after the "
                               "assignment, or until the mentor accepts the client.", days=7),
    ReminderType("feedback", "Feedback", "A client's feedback the mentor has not opened. It shows for this many "
                                         "days after it arrives.", days=30),
    ReminderType("reportq", "Question", "A question waiting for the member's answer, about a report they sent."),
    ReminderType("report", "Report", "News on a report the member sent or follows."),
    ReminderType("review", "Review", "An email template's draft waiting for the member's review."),
    ReminderType("reviewed", "Template", "The member's own draft of an email template, approved or returned."),
    ReminderType("wording", "New wording", "New shared wording of an email template the chapter has its own version of."),
    ReminderType("calls", "Calls", "A call campaign with calls to make, for the teams it names."),
    ReminderType("declined", "Declined", "A client whose assignment a mentor declined, for the Client "
                                         "Administration team."),
    ReminderType("staff", "Staff", "Items waiting in a staff team's queue."),
    ReminderType("course", "Course", "A training course the member has to take."),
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
CONTACT_TYPES: tuple[str, ...] = ("client", "partner", "funder")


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


TYPE_BY_KEY = {t.key: t for t in TYPES}
MOST_DAYS = 3650
MOST_PERCENT = 10_000


class RulesError(ValueError):
    """A refusal, in the words the settings screen shows."""


def _whole(value: Any, what: str, most: int) -> int:
    """``value`` as a whole number from 1 to ``most``; the screen sends the
    text the administrator typed."""
    text = str(value).strip() if isinstance(value, (int, str)) and not isinstance(value, bool) else ""
    if not re.fullmatch(r"[0-9]{1,9}", text) or not 1 <= int(text) <= most:
        raise RulesError(f"{what} must be a whole number from 1 to {most:,}.")
    return int(text)


def _figures(rule: ContactRule) -> str:
    return f"{rule.percent}% or {rule.days} day{'' if rule.days == 1 else 's'}"


def _contact_rules(entries: Any, label: str) -> tuple[ContactRule, ...]:
    if not isinstance(entries, list) or not entries:
        raise RulesError(f"{label} needs at least one rule. To stop these reminders, switch {label} off.")
    out: list[ContactRule] = []
    for e in entries:
        if not isinstance(e, dict) or not re.fullmatch(r"[a-z0-9-]{1,32}", str(e.get("id") or "")):
            raise RulesError(f"A {label} rule has no name of its own.")
        out.append(ContactRule(e["id"], _whole(e.get("percent"), "The percentage", MOST_PERCENT),
                               _whole(e.get("days"), "The number of days", MOST_DAYS)))
    if len({r.id for r in out}) < len(out):
        raise RulesError(f"Two {label} rules have the same name.")
    figures = [(r.percent, r.days) for r in out]
    for r in out:
        if figures.count((r.percent, r.days)) > 1:
            raise RulesError(f"There is already a rule for {_figures(r)}. Give this one other figures.")
    return tuple(out)


def _document(text: str) -> dict[str, Any]:
    """The stored setting as it is; raises :class:`RulesError` when it is not
    one. Empty is a chapter that has changed nothing."""
    if not (text or "").strip():
        return {"types": {}, "contact": {}}
    try:
        doc = json.loads(text)
    except ValueError:
        doc = None
    if not isinstance(doc, dict) or not all(isinstance(doc.get(k, {}), dict) for k in ("types", "contact")):
        raise RulesError("The reminder rules are not in a form the application can read.")
    return {**doc, "types": dict(doc.get("types") or {}), "contact": dict(doc.get("contact") or {})}


def parse(text: str) -> Rules:
    """The rules a stored setting holds; raises :class:`RulesError`."""
    doc = _document(text)
    off, days, contact = set(), {}, {}
    for t in TYPES:
        said = doc["types"].get(t.key, {})
        if not isinstance(said, dict) or not isinstance(said.get("on", t.on), bool):
            raise RulesError(f"{t.label} must be on or off.")
        if not said.get("on", t.on):
            off.add(t.key)
        if t.days is not None:
            days[t.key] = _whole(said.get("days", t.days), "The number of days", MOST_DAYS)
    for k in CONTACT_TYPES:
        contact[k] = (_contact_rules(doc["contact"][k], TYPE_BY_KEY[k].label) if k in doc["contact"]
                      else STARTING_RULES)
    return Rules(frozenset(off), days, contact)


def problem(text: str) -> Optional[str]:
    """Why this is not a value the setting can take, or None."""
    try:
        parse(text)
    except RulesError as exc:
        return str(exc)
    return None


@lru_cache(maxsize=16)
def _read(text: str) -> Rules:
    try:
        return parse(text)
    except Exception as exc:  # noqa: BLE001 — the starting rules, never none
        log.warning("reminders: the stored rules cannot be read, so the starting rules are in force: %s", exc)
        return DEFAULTS


def current(settings: Any) -> Rules:
    """The rules in force on this system."""
    return _read(settings.home_reminder_settings or "")


# --- a change on the settings screen: the new setting, and what changed in words ---

def _editable(text: str) -> dict[str, Any]:
    """The document to change: what is stored, or, where that cannot be
    read, the starting rules that are in force instead."""
    return _document(text if problem(text) is None else "")


def _written(doc: dict[str, Any]) -> str:
    text = json.dumps(doc, separators=(",", ":"), sort_keys=True)
    parse(text)
    return text


def change_type(text: str, key: str, on: bool, days: Any = None) -> tuple[str, str]:
    """Switch one type on or off and set its days."""
    t = TYPE_BY_KEY.get(key)
    if t is None:
        raise RulesError("There is no such reminder. Reload the page.")
    doc, before = _editable(text), _read(text or "")
    said: dict[str, Any] = {"on": bool(on)}
    words = [] if before.on(key) == bool(on) else [f"switched {'on' if on else 'off'}"]
    if t.days is not None:
        said["days"] = _whole(days, "The number of days", MOST_DAYS)
        if said["days"] != before.days[key]:
            words.append(f"{said['days']} days, was {before.days[key]}")
    if not words:
        return text, ""
    doc["types"][key] = said
    return _written(doc), f"{t.label}: {', '.join(words)}."


def change_rule(text: str, kind: str, rule_id: Optional[str], percent: Any, days: Any) -> tuple[str, str]:
    """Add a contact rule (``rule_id`` None) or change one's figures. A
    changed rule keeps its id, so what members dismissed under it stays
    dismissed."""
    label, doc, rules = _contact(text, kind)
    new = ContactRule(rule_id or uuid.uuid4().hex[:12], _whole(percent, "The percentage", MOST_PERCENT),
                      _whole(days, "The number of days", MOST_DAYS))
    if rule_id is None:
        words = f"rule added, {_figures(new)}"
        rules = [*rules, new]
    else:
        old = _found(rules, rule_id)
        if old == new:
            return text, ""
        words = f"rule changed from {_figures(old)} to {_figures(new)}"
        rules = [new if r.id == rule_id else r for r in rules]
    return _with_rules(doc, kind, rules), f"{label}: {words}."


def remove_rule(text: str, kind: str, rule_id: str) -> tuple[str, str]:
    label, doc, rules = _contact(text, kind)
    old = _found(rules, rule_id)
    return (_with_rules(doc, kind, [r for r in rules if r.id != rule_id]),
            f"{label}: rule removed, {_figures(old)}.")


def _contact(text: str, kind: str) -> tuple[str, dict[str, Any], list[ContactRule]]:
    if kind not in CONTACT_TYPES:
        raise RulesError("There are no such rules. Reload the page.")
    return TYPE_BY_KEY[kind].label, _editable(text), list(_read(text or "").contact[kind])


def _found(rules: list[ContactRule], rule_id: str) -> ContactRule:
    for r in rules:
        if r.id == rule_id:
            return r
    raise RulesError("This rule is no longer there. Another administrator may have removed it.")


def _with_rules(doc: dict[str, Any], kind: str, rules: list[ContactRule]) -> str:
    doc["contact"][kind] = [{"id": r.id, "percent": r.percent, "days": r.days} for r in rules]
    return _written(doc)


def _offered(key: str, settings: Any) -> bool:
    """Calendar is not on the tab while ``CALENDAR_REMINDERS``, or a setting
    it needs, is off (#178); nor are an email template's while templates are
    not reviewed (#179)."""
    if key in ("review", "reviewed", "wording"):
        from comms.template_reminders import in_use

        return bool(getattr(settings, "templates_from_central", False)) or (key != "wording" and in_use(settings))
    if key != "calendar":
        return True
    from sessions.service import calendar_tie_on

    return calendar_tie_on()


def screen(settings: Any) -> dict[str, Any]:
    """What the Reminders tab shows."""
    text = settings.home_reminder_settings or ""
    rules = current(settings)
    return {
        "inUse": bool(settings.home_reminder_rules),
        "changed": bool(text.strip()),
        "problem": problem(text),
        "types": [{"key": t.key, "label": t.label, "shows": t.shows, "on": rules.on(t.key),
                   "days": rules.days.get(t.key)} for t in TYPES if _offered(t.key, settings)],
        "contact": [{"key": k, "label": TYPE_BY_KEY[k].label, "on": rules.on(k),
                     "rules": [{"id": r.id, "percent": r.percent, "days": r.days}
                               for r in sorted(rules.contact[k], key=lambda r: (r.percent, r.days))]}
                    for k in CONTACT_TYPES],
    }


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
