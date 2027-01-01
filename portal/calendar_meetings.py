"""The Calendar Reminder (``CALENDAR_REMINDERS``; task 3 of
prds/178-calendar-meetings-without-a-session-plan.md, rulings CW1 to CW5): a
coming meeting in the member's own Google Calendar with one of their clients,
partners or funders, and no session for it.

The rules are plain functions; :func:`find` is the one read.

**Privacy (CW1).** The calendar is opened only as the member, only for a
member whose work has records to match (:func:`applies`), and never when they
switched it off or their choice cannot be read (:func:`wanted`). An entry that
matches nobody is dropped here: nothing about it is stored, logged or sent to
the CRM, not even its id. Log lines carry counts only. What did match is kept
in this process for at most ``KEEP_SECONDS``, so the home page does not ask
Google at each load, and is checked again against the sessions every time.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Iterable, Optional
from urllib.parse import quote
from zoneinfo import ZoneInfo

from core.session_kinds import is_ambassador
from portal import needs, reminder_rules

log = logging.getLogger("cbm_intake.portal")

#: The words of a row. ``{when}`` is "Tue, Jan 12, 10:00 AM".
BY_GUEST = "In your Google Calendar for {when}, with no session."
BY_TITLE = "Is '{title}' in your Google Calendar, {when}, a meeting with this {what}?"

#: The member's choice: ``{"on": false}`` is off, absent means on.
PREFERENCE = "calendar.reminders"
KEEP_SECONDS = 600
#: A company name shorter than this never matches a title.
SHORTEST_NAME = 4
TITLE_SHOWN = 80
PAGE = 200
#: How many ids one CRM read names, and how many records are read at once.
IDS_PER_READ = 40
AT_ONCE = 6


@dataclass
class Person:
    id: str
    name: str                       # first and last; "" without both
    row: dict[str, Any]             # as the record's list gave it
    addresses: set[str] = field(default_factory=set)


@dataclass
class Record:
    slug: str
    what: str                       # client, partner or funder
    id: str
    name: str                       # as the home page names it
    company: str                    # what a title is searched for
    people: list[Person] = field(default_factory=list)


@dataclass(frozen=True)
class Match:
    """One entry that matched. ``places`` are all the records it fits equally
    well; the first is the one its row opens."""

    entry_id: str
    series: str
    title: str
    start: datetime
    end: datetime
    when: str
    by: str                         # guest or title
    places: tuple[tuple[str, str], ...]     # (slug, record id)
    what: str
    name: str


@dataclass
class Found:
    matches: list[Match]
    whole: bool                     # False: some records could not be read


# --- the rules ------------------------------------------------------------------

def counts(entry: dict[str, Any], now: datetime, until: datetime) -> bool:
    """Whether an entry (``core.gcalendar.meeting``) is a meeting to remind
    about: coming, timed, not cancelled, not marked free, not declined."""
    start, end = needs.parse_stamp(entry["start"]), needs.parse_stamp(entry["end"])
    return bool(entry["id"] and start and end and now < start < until
                and not (entry["cancelled"] or entry["allDay"] or entry["free"] or entry["declined"]))


_ENDING = re.compile(
    r"[\s,]+(incorporated|inc|p?\.?l\.?l\.?c|l\.?l\.?p|l\.?p|ltd|limited|corporation|corp|plc)\.?\s*$", re.I)


def company_words(name: str) -> str:
    """A company's name as a title would hold it: without an ending such as
    Inc or LLC; "" when too little is left to go by."""
    bare = _ENDING.sub("", str(name or "")).strip(" ,")
    return bare if sum(c.isalnum() for c in bare) >= SHORTEST_NAME else ""


def outside_addresses(entry: dict[str, Any], internal: Iterable[str]) -> set[str]:
    """Who else is at the meeting, whoever organizes it included, without the
    chapter's own addresses."""
    people = list(entry["guests"])
    if not entry["organizer"].get("self"):
        people.append(entry["organizer"])
    own = set(internal)
    return {p["email"] for p in people if p["email"] and p["email"].rsplit("@", 1)[-1] not in own}


_ORDER = {"client": 0, "partner": 1, "funder": 2}


def match(entry: dict[str, Any], records: Iterable[Record],
          internal: Iterable[str]) -> tuple[str, list[Record]]:
    """``("guest" or "title", the records)``, the one to open first: client,
    partner, funder, then by name. The title counts only when no guest is a
    contact of any record."""
    from sessions.gcal import name_in_title

    records = sorted(records, key=lambda r: (_ORDER[r.what], r.name.casefold(), r.id))
    addresses = outside_addresses(entry, internal)
    found = [r for r in records if any(p.addresses & addresses for p in r.people)]
    if found:
        return "guest", found
    title = entry["title"]
    return "title", [
        r for r in records
        if name_in_title(company_words(r.company), title)
        or any(name_in_title(p.name, title) for p in r.people)]


def series_of(entry: dict[str, Any]) -> str:
    """What a dismissal covers: the whole series. Google starts a new series,
    named after the old one, when a member changes "this and following"."""
    name = re.sub(r"_R\d{8}(T\d{6}Z?)?$", "", entry["seriesId"] or entry["id"])
    return name if re.fullmatch(r"[\x21-\x7e]{1,150}", name) else hashlib.sha256(name.encode()).hexdigest()


def when_words(entry: dict[str, Any], now: datetime) -> str:
    """The time as the member's own calendar shows it: Google answers in the
    calendar's time zone. "Tue, Jan 12, 10:00 AM", with a year that is not
    this one."""
    try:
        at = datetime.fromisoformat(str(entry["startLocal"]).replace("Z", "+00:00"))
    except ValueError:
        at = needs.parse_stamp(entry["start"])
    if not at.utcoffset() and entry["timeZone"]:
        try:
            at = at.astimezone(ZoneInfo(entry["timeZone"]))
        except (KeyError, ValueError, OSError):      # a zone this machine does not know
            pass
    year = f", {at.year}" if at.year != now.year else ""
    return f"{at:%a}, {at:%b} {at.day}{year}, {at:%I:%M %p}".replace(", 0", ", ")


def rows(matches: Iterable[Match], tied: set[str], busy: dict[tuple[str, str], list[tuple[datetime, datetime]]],
         now: datetime) -> list[dict[str, Any]]:
    """One Reminder per series, for its next date with no session: not tied
    to one, and not at the time of a Scheduled session already on a record it
    fits. The soonest first."""
    out, seen = [], set()
    for m in sorted(matches, key=lambda m: m.start):
        if m.start <= now or m.series in seen or m.entry_id in tied:
            continue
        if any(s < m.end and m.start < e for place in m.places for s, e in busy.get(place, ())):
            continue
        seen.add(m.series)
        slug, rid = m.places[0]
        title = m.title if len(m.title) <= TITLE_SHOWN else m.title[:TITLE_SHOWN - 1].rstrip() + "…"
        words = BY_GUEST if m.by == "guest" else BY_TITLE
        out.append(needs._item(
            "calendar", m.name, words.format(when=m.when, title=title, what=m.what),
            {"url": f"/{slug}/record/{rid}?tab=sessions&fromCalendar={quote(m.entry_id, safe='')}",
             "target": f"cbm-rec-{slug}-{rid}"},
            key=f"calendar:{m.series}", age=needs._days(now, m.start)))
    return out


# --- whose calendar is read --------------------------------------------------------

def _applications(user: dict[str, Any], settings: Any) -> list[Any]:
    from assignments.auth import is_member
    from sessions.config import MENTOR, PARTNER, SPONSOR

    return [cfg for cfg in (MENTOR, PARTNER, SPONSOR)
            if is_member(user, getattr(settings, cfg.allowed_teams_attr))]


def applies(user: dict[str, Any], settings: Any) -> bool:
    """Whether this member's calendar is read at all, their own choice aside:
    the switch and every setting it needs, the type on, and a member who may
    open one of the three applications."""
    from sessions.service import calendar_tie_on

    return bool(calendar_tie_on() and reminder_rules.current(settings).on("calendar")
                and _applications(user, settings))


async def wanted(store: Any, user_id: str) -> bool:
    """The member's choice. Off where it cannot be read or understood."""
    if store is None:
        return False
    try:
        value = await store.get_user_preference(user_id, PREFERENCE)
    except Exception as exc:  # noqa: BLE001 — not read means not opened
        log.warning("calendar meetings: a member's choice was not read, so their calendar "
                    "was not opened: %s", type(exc).__name__)
        return False
    return value is None or (isinstance(value, dict) and value.get("on") is True)


# --- the reads ---------------------------------------------------------------------

_kept: dict[tuple[str, int], tuple[float, list[Match]]] = {}


def forget(user_id: Optional[str] = None) -> None:
    """Drop what is kept for one member, or for everyone."""
    for key in [k for k in _kept if user_id in (None, k[0])]:
        del _kept[key]


def _keep(key: tuple[str, int], matches: list[Match]) -> None:
    mine = _kept[key] = (time.monotonic(), matches)

    def drop() -> None:
        if _kept.get(key) is mine:
            del _kept[key]

    asyncio.get_running_loop().call_later(KEEP_SECONDS, drop)


async def find(settings: Any, user: dict[str, Any], client: Any, now: datetime,
               clients: Callable[[], Awaitable[dict[str, Any]]]) -> tuple[list[dict[str, Any]], bool]:
    """``(the member's rows, whether everything was read)``. ``client`` reads
    the CRM as the member; ``clients`` is Client Management's own list for
    them. Raises when the calendar or the sessions cannot be read. The caller
    has asked :func:`applies` and :func:`wanted`."""
    key = (user.get("userId") or "", reminder_rules.current(settings).days["calendar"])
    kept = _kept.get(key)
    if kept and time.monotonic() - kept[0] < KEEP_SECONDS:
        matches, whole = kept[1], True
    else:
        found = await _matches(settings, user, client, now, key[1], clients)
        matches, whole = found.matches, found.whole
        if whole:
            _keep(key, matches)
    matches = [m for m in matches if m.start > now]
    if not matches:
        return [], whole
    tied, busy = await asyncio.gather(_tied(m.entry_id for m in matches), _busy(matches))
    return rows(matches, tied, busy, now), whole


async def _matches(settings: Any, user: dict[str, Any], client: Any, now: datetime, days: int,
                   clients: Callable[[], Awaitable[dict[str, Any]]]) -> Found:
    from sessions import gcal, service

    uid = user.get("userId") or ""
    fields = await client.metadata("entityDefs.CSession.fields") or {}
    if not service.invitation_fields_present(fields):
        return Found([], True)      # the seven fields are not there yet: nothing could be tied
    sa_info, _why = await gcal._calendar_ready(
        settings, {"googleCalendarEventIdFieldExists": gcal.CAL_FIELD in fields})
    if sa_info is None:
        raise RuntimeError("Google Calendar is not set up")
    cal = await gcal._client_for_user(settings, client, uid, sa_info)
    if isinstance(cal, dict):
        return Found([], True)      # no chapter mailbox, or an invented training address
    until = now + timedelta(days=days)
    stamp = "%Y-%m-%dT%H:%M:%SZ"
    listed = await cal.list_meetings(now.strftime(stamp), until.strftime(stamp))
    entries = [e for e in listed if counts(e, now, until)]
    if entries:
        known = await _tied_between(now, until)
        entries = [e for e in entries if e["id"] not in known]
    matches: list[Match] = []
    whole = True
    if entries:
        internal = {*settings.comms_internal_domains_list, cal.mailbox.rsplit("@", 1)[-1]}
        outside = set().union(*(outside_addresses(e, internal) for e in entries))
        records, whole = await _records(settings, user, client, clients, outside)
        for e in entries:
            by, places = match(e, records, internal)
            if places:
                matches.append(Match(
                    e["id"], series_of(e), e["title"], needs.parse_stamp(e["start"]),
                    needs.parse_stamp(e["end"]), when_words(e, now), by,
                    tuple((r.slug, r.id) for r in places), places[0].what, places[0].name))
    log.info("calendar meetings: %d entries read, %d with no session, %d matched%s",
             len(listed), len(entries), len(matches), "" if whole else ", some records not read")
    return Found(matches, whole)


def _system() -> Any:
    """The organization-wide key: a co-mentor's session may be hidden from
    the member. Only ids and times come back."""
    from sessions import service

    system = service.contacts_system()
    if system is None:
        raise RuntimeError("no organization-wide client")
    return system


async def _sessions(where: list[dict[str, Any]], select: str) -> list[dict[str, Any]]:
    system, out = _system(), []
    while True:
        page = (await system.list("CSession", where=where, select=select, max_size=PAGE, offset=len(out),
                                  order_by="dateStart", order="asc")).get("list") or []
        out.extend(page)
        if len(page) < PAGE:
            return out


def _stamp(when: datetime) -> str:
    return when.strftime("%Y-%m-%d %H:%M:%S")


async def _tied_between(now: datetime, until: datetime) -> set[str]:
    """The entries held by any session of these days. It names no entry, so
    an entry that will match nobody never reaches the CRM. :func:`_tied` has
    the last word on those that do match."""
    from sessions.gcal import CAL_FIELD

    rows_ = await _sessions([
        {"type": "after", "attribute": "dateStart", "value": _stamp(now - timedelta(days=1))},
        {"type": "before", "attribute": "dateStart", "value": _stamp(until + timedelta(days=1))},
        {"type": "isNotNull", "attribute": CAL_FIELD}], CAL_FIELD)
    return {r[CAL_FIELD] for r in rows_ if r.get(CAL_FIELD)}


def _chunks(ids: Iterable[str]) -> list[list[str]]:
    every = sorted(set(ids))
    return [every[i:i + IDS_PER_READ] for i in range(0, len(every), IDS_PER_READ)]


async def _tied(entry_ids: Iterable[str]) -> set[str]:
    """Which of these matched entries any session holds, whatever its status
    and day."""
    from sessions.gcal import CAL_FIELD

    found = await asyncio.gather(*(
        _sessions([{"type": "in", "attribute": CAL_FIELD, "value": ids}], CAL_FIELD)
        for ids in _chunks(entry_ids)))
    return {r.get(CAL_FIELD) for rows_ in found for r in rows_}


async def _busy(matches: list[Match]) -> dict[tuple[str, str], list[tuple[datetime, datetime]]]:
    """When the matched records have a Scheduled session, as (start, end)."""
    from sessions.config import MENTOR, PARTNER, SPONSOR

    first, last = min(m.start for m in matches), max(m.end for m in matches)
    out: dict[tuple[str, str], list[tuple[datetime, datetime]]] = {}
    for cfg in (MENTOR, PARTNER, SPONSOR):
        fk = cfg.session_parent_fk
        for ids in _chunks(rid for m in matches for slug, rid in m.places if slug == cfg.slug):
            for s in await _sessions([
                    {"type": "equals", "attribute": "status", "value": "Scheduled"},
                    {"type": "after", "attribute": "dateStart", "value": _stamp(first - timedelta(days=1))},
                    {"type": "before", "attribute": "dateStart", "value": _stamp(last)},
                    {"type": "in", "attribute": fk, "value": ids}],
                    f"status,sessionType,dateStart,dateEnd,{fk}"):
                start, end = needs.parse_stamp(s.get("dateStart")), needs.session_due_end(s)
                if start and end and not is_ambassador(s):
                    out.setdefault((cfg.slug, s.get(fk)), []).append((start, end))
    return out


# --- the member's records and their contacts ------------------------------------------

async def _records(settings: Any, user: dict[str, Any], client: Any,
                   clients: Callable[[], Awaitable[dict[str, Any]]],
                   outside: set[str]) -> tuple[list[Record], bool]:
    """The records the member manages or co-manages, in the statuses the
    email sync uses, each with its current contacts. One application's
    failure leaves out that application alone."""
    from sessions import service
    from sessions.config import MENTOR

    profile_id, _ = await service.resolve_manager_profile_detail(client, user.get("userId") or "")
    if not profile_id:
        return [], True
    me = (await client.get("CMentorProfile", profile_id, select="contactRecordId")).get("contactRecordId")
    gate = asyncio.Semaphore(AT_ONCE)

    async def one(cfg: Any) -> tuple[list[Record], bool]:
        try:
            if cfg is MENTOR:
                found = _clients(await clients(), settings)
            else:
                found = await _managed(cfg, client, profile_id, settings)
            read = await asyncio.gather(*(_people(cfg, client, r, me, gate) for r in found))
            return found, all(read)
        except Exception as exc:  # noqa: BLE001 — this application only
            log.warning("calendar meetings: %s records not read: %s", cfg.slug, type(exc).__name__)
            return [], False

    done = await asyncio.gather(*(one(cfg) for cfg in _applications(user, settings)))
    records = [r for found, _ in done for r in found]
    whole = all(ok for _, ok in done)
    people = {p.id: p for r in records for p in r.people}
    if outside - set().union(*(p.addresses for p in people.values())):
        # A list read gives the primary address only. The others cost a read
        # each, made only while a guest is still unknown.
        from comms.crm import _all_addresses     # the email sync's own read, kept by contact

        async def every(p: Person) -> tuple[str, set[str]]:
            async with gate:
                return p.id, await _all_addresses(client, p.row, set())

        held = dict(await asyncio.gather(*(every(p) for p in people.values())))
        for r in records:
            for p in r.people:
                p.addresses = held[p.id]
    return records, whole


def _clients(result: dict[str, Any], settings: Any) -> list[Record]:
    statuses = set(settings.comms_engagement_statuses_list)
    return [Record("mentorsessions", "client", r["id"],
                   r.get("company") or r.get("client") or r.get("name") or "(unnamed)",
                   r.get("company") or r.get("client") or "")
            for r in result.get("records") or [] if r.get("id") and r.get("status") in statuses]


async def _managed(cfg: Any, client: Any, profile_id: str, settings: Any) -> list[Record]:
    """The partners or the funders: one path for both."""
    from core.espo import EspoError, is_not_found
    from sessions.config import PARTNER

    status = cfg.status_edit_attr if cfg is PARTNER else None     # every funder, as the email sync
    left_out = set(settings.comms_partner_excluded_statuses_list)
    company = f"{cfg.company_fk.removesuffix('Id')}Name"
    out: dict[str, Record] = {}
    for link in (cfg.manager_owned_link, cfg.manager_comentor_link):
        try:
            data = await client.list_related(
                "CMentorProfile", profile_id, link,
                select=",".join(filter(None, ("name", company, status))), max_size=PAGE)
        except EspoError as exc:
            if link == cfg.manager_comentor_link and is_not_found(exc):
                continue      # a CRM with no additional managers
            raise
        for r in data.get("list") or []:
            if r.get("id") and not (status and r.get(status) in left_out):
                name = r.get("name") or "(unnamed)"
                out[r["id"]] = Record(cfg.slug, "partner" if cfg is PARTNER else "funder", r["id"],
                                      name, r.get(company) or name)
    return list(out.values())


async def _people(cfg: Any, client: Any, record: Record, me: Optional[str],
                  gate: asyncio.Semaphore) -> bool:
    """Fill in the record's current contacts, the member's own Contact left
    out. A record whose contacts the member may not read keeps its company
    name; False when they could not be read just now."""
    from core.espo import EspoError, is_forbidden
    from sessions import service

    async with gate:
        try:
            found = await service.record_contacts(
                cfg, client, record.id, select="name,firstName,lastName,emailAddress,modifiedAt")
        except EspoError as exc:
            return is_forbidden(exc)
    for c in found:
        if c["id"] == me:
            continue
        first, last = str(c.get("firstName") or "").strip(), str(c.get("lastName") or "").strip()
        address = str(c.get("emailAddress") or "").strip().lower()
        record.people.append(
            Person(str(c["id"]), f"{first} {last}" if first and last else "", c, {address} - {""}))
    return True
