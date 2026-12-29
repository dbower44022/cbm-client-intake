"""The last contact date moved by email sent from Gmail (#164, ruling DR18).

An email the record's own mentor, co-mentor or manager sent to one of the
record's contacts is contact, whether it left the application or Gmail. This
module holds that rule once, for its two users:

* the mail sync (``comms/sync.py``), while ``CONTACT_DATE_RULES`` is on:
  :func:`note` collects per message, with no CRM call, and :func:`write`
  writes once per record when the mailbox has been read;
* **Bring last contact dates up to date** (System Settings, Operations), for
  email already stored: :func:`job_dry_run` and :func:`job_apply`.

Who sent it is told by the ADDRESS, never by the stored direction: a message
is stored once, from whichever mailbox was read first, so a mentor's email
copied to a co-mentor can be stored as received.

The date only ever moves forward (``sessions.service.advance_last_contact``),
so both are safe to run twice.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import date, datetime, timezone
from statistics import median
from typing import Any, Iterable, Optional

from core.espo import EspoError, is_not_found
from core.long_lists import list_all

from . import crm

log = logging.getLogger("cbm_intake.comms.contact_dates")

#: (record type, record id) -> the newest moment of contact, a CRM stamp (UTC).
Dates = dict[tuple[str, str], str]

_ENTITIES = ("CEngagement", "CPartnerProfile", "CSponsorProfile")


def _domains() -> dict[str, Any]:
    # Lazy: sessions reaches comms through its router.
    from sessions.config import DOMAINS

    return {cfg.parent_entity: cfg for cfg in DOMAINS.values()}


def _moment(stamp: Any) -> Optional[datetime]:
    from sessions.service import _parse_stamp

    return _parse_stamp(stamp)


def written_to(
    scope: crm.MailboxScope, sender: str, recipients: Iterable[str], sent_at: str,
) -> list[crm.RecordRef]:
    """The mailbox owner's records this message is a contact with: the owner
    sent it, and a contact of the record is among the recipients (a former
    contact only while they were one, as in ``records_for``)."""
    if not sent_at or (sender or "").strip().lower() != scope.mailbox:
        return []
    return [r for r in scope.records_for(set(recipients), sent_at) if r.entity in _ENTITIES]


def _keep_newest(dates: Dates, refs: Iterable[crm.RecordRef], sent_at: str,
                 conversation_id: str, excludes: set[tuple[str, str, str]]) -> None:
    for ref in refs:
        # A conversation a member removed from the record is not about it.
        if (ref.entity, ref.id, conversation_id) in excludes:
            continue
        key = (ref.entity, ref.id)
        if sent_at > dates.get(key, ""):
            dates[key] = sent_at


def note(dates: Optional[Dates], scope: crm.MailboxScope, parsed: Any,
         conversation_id: str, excludes: set[tuple[str, str, str]]) -> None:
    """Collect one message. ``dates`` None: the switch is off."""
    if dates is None:
        return
    refs = written_to(scope, parsed.from_address,
                      [*parsed.to_addresses, *parsed.cc_addresses], parsed.sent_at)
    _keep_newest(dates, refs, parsed.sent_at, conversation_id, excludes)


async def write(client: Any, dates: Optional[Dates]) -> None:
    """Move each collected record's date and empty ``dates``: one read per
    record, and one write where the date moves. Never raises."""
    if not dates:
        return
    try:
        from sessions.service import touch_last_contact

        domains = _domains()
        for (entity, record_id), stamp in list(dates.items()):
            await touch_last_contact(domains[entity], client, record_id, _moment(stamp), rules=True)
    except Exception as exc:  # noqa: BLE001 — a date never fails the sync
        log.warning("last contact dates not written: %s", exc)
    dates.clear()


# --- Bring last contact dates up to date --------------------------------------

#: Managers read at once. A page's request ends after a minute, so the reads
#: of a whole chapter cannot go one after another.
_AT_ONCE = 6
#: Per record type: its status field, the statuses a contact reminder is shown
#: for, and the fields the gap starts from while there is no contact date.
_REMINDER = {
    "CEngagement": ("engagementStatus", ("Active", "Assigned", "Pending Acceptance"),
                    ("engagementAssignedDate",)),
    "CPartnerProfile": ("partnershipStatus", ("Active",), ("partnershipStartDate", "createdAt")),
    "CSponsorProfile": ("funderStatus", ("Active",), ("createdAt",)),
}
_WORDS = {"CEngagement": "clients", "CPartnerProfile": "partners", "CSponsorProfile": "funders"}


@dataclass(frozen=True)
class Move:
    entity: str
    id: str
    old: str        # the stored value; "" when there is none
    when: str       # the newest email, a CRM stamp (UTC)
    new_day: date   # the chapter's day of it
    old_day: Optional[date]
    since: Optional[date]   # where the gap starts today: old_day, else the start
    reminded: bool          # its status is one a contact reminder is shown for


def _day(value: Any) -> Optional[date]:
    """The chapter's day of a stored value; a bare date is that day."""
    from sessions.service import _CHAPTER_TZ

    moment = _moment(value)
    if moment is None:
        return None
    return moment.date() if len(str(value)) <= 10 else moment.astimezone(_CHAPTER_TZ).date()


class _OneManager:
    """The CRM as ``crm.build_scopes`` sees it when there is one manager and
    no leads: the sync's own matching rules, run for several managers at once."""

    def __init__(self, client: Any, profile: dict[str, Any]) -> None:
        self._client, self._profile = client, profile
        self.unread = 0   # reads build_scopes went on without

    def __getattr__(self, name: str) -> Any:
        return getattr(self._client, name)

    async def list(self, entity: str, **kw: Any) -> dict[str, Any]:
        if entity == crm.MENTOR_PROFILE:
            return {"total": 1, "list": [self._profile]}
        if entity == crm.LEAD:
            return {"total": 0, "list": []}
        return await self._client.list(entity, **kw)

    async def list_related(self, *args: Any, **kw: Any) -> dict[str, Any]:
        try:
            return await self._client.list_related(*args, **kw)
        except EspoError as exc:
            if not is_not_found(exc):   # a link this CRM does not have
                self.unread += 1
            raise


def _addresses(value: Any) -> list[str]:
    return [a.strip().lower() for a in str(value or "").split(",") if a.strip()]


async def _newest(client: Any, settings: Any, excludes: set[tuple[str, str, str]]) -> Dates:
    """Every record's newest stored email from its own mentor or manager."""
    profiles = await list_all(
        client, crm.MENTOR_PROFILE, where=[{"type": "isNotNull", "attribute": "cbmEmail"}],
        select="name,cbmEmail,assignedUserId,assignedUsersIds,contactRecordId")
    gate = asyncio.Semaphore(_AT_ONCE)

    async def one(profile: dict[str, Any]) -> Dates:
        dates: Dates = {}
        async with gate:
            view = _OneManager(client, profile)
            scopes = await crm.build_scopes(view, settings)
            if view.unread:
                # The sync goes on without them and reads again; a plan that
                # leaves records out must not be reviewed as if it were whole.
                raise RuntimeError("Some managers' records could not be read from the CRM, so the "
                                   "list would be incomplete. Nothing was changed. Run it again.")
            for scope in scopes:
                if not scope.records:
                    continue
                for row in await list_all(
                    client, crm.COMMUNICATION,
                    where=[{"type": "equals", "attribute": "fromAddress", "value": scope.mailbox}],
                    select=f"fromAddress,toAddresses,ccAddresses,sentAt,{crm.CONVERSATION_FK}",
                    order_by="sentAt", order="desc",
                ):
                    sent_at = str(row.get("sentAt") or "")
                    refs = written_to(
                        scope, row.get("fromAddress") or "",
                        _addresses(row.get("toAddresses")) + _addresses(row.get("ccAddresses")),
                        sent_at)
                    _keep_newest(dates, refs, sent_at, row.get(crm.CONVERSATION_FK) or "", excludes)
        return dates

    out: Dates = {}
    for dates in await asyncio.gather(*(one(p) for p in profiles)):
        for key, stamp in dates.items():
            out[key] = max(stamp, out.get(key, ""))
    return out


async def _stored(client: Any, keys: Iterable[tuple[str, str]]) -> dict[tuple[str, str], dict[str, Any]]:
    """The records themselves, by (type, id)."""
    domains = _domains()
    out: dict[tuple[str, str], dict[str, Any]] = {}
    keys = list(keys)
    for entity in _ENTITIES:
        ids = sorted(i for e, i in keys if e == entity)
        if not ids:
            continue
        status, _shown, starts = _REMINDER[entity]
        for row in await list_all(
            client, entity, where=[{"type": "in", "attribute": "id", "value": ids}],
            select=",".join(("id", domains[entity].last_contact_attr, status, *starts)),
        ):
            out[(entity, row["id"])] = row
    return out


async def make_plan(client: Any, settings: Any, excludes: set[tuple[str, str, str]]) -> list[Move]:
    """The records whose newest such email is on a later day than the stored
    last contact date. Reads only."""
    newest = await _newest(client, settings, excludes)
    domains = _domains()
    now = datetime.now(timezone.utc)
    moves = []
    for (entity, record_id), row in (await _stored(client, newest)).items():
        when = newest[(entity, record_id)]
        moment, new_day = _moment(when), _day(when)
        old = str(row.get(domains[entity].last_contact_attr) or "")
        old_day = _day(old)
        if moment is None or new_day is None or moment > now or (old_day and new_day <= old_day):
            continue
        status, shown, starts = _REMINDER[entity]
        start = next((d for d in (_day(row.get(f)) for f in starts) if d), None)
        moves.append(Move(entity=entity, id=record_id, old=old, when=when, new_day=new_day,
                          old_day=old_day, since=old_day or start,
                          reminded=row.get(status) in shown))
    return sorted(moves, key=lambda m: (_ENTITIES.index(m.entity), m.id))


def cleared(moves: Iterable[Move], days: int, today: date) -> int:
    """The records past ``days`` without contact today that would not be."""
    return sum(1 for m in moves if m.reminded and m.since
               and (today - m.since).days > days >= (today - m.new_day).days)


async def _grant_lines(client: Any) -> list[str]:
    """Whether the application's own CRM key may change the dates."""
    domains = _domains()
    try:
        acl = (await client.app_user()).get("acl") or {}
        table, fields = acl.get("table") or {}, acl.get("fieldTable") or {}
        out = []
        for entity in _ENTITIES:
            attr = domains[entity].last_contact_attr
            level = (table.get(entity) or {}).get("edit", "no")
            locked = ((fields.get(entity) or {}).get(attr) or {}).get("edit") == "no"
            answer = "yes" if level == "all" and not locked else (
                "NO, the field is locked" if locked else f"NO, its edit level is {level}")
            out.append(f"The application's key may change {_WORDS[entity]}: {answer}")
        return out
    except Exception as exc:  # noqa: BLE001 — information for the reader only
        log.warning("contact dates: the key's own access could not be read: %s", exc)
        return ["The application's key: its access could not be read."]


def _line(m: Move) -> str:
    return f"  {m.entity}/{m.id}: {m.old or '(empty)'} -> {m.new_day.isoformat()} (email sent {m.when} UTC)"


def plan_text(moves: list[Move], settings: Any, today: date, grants: list[str]) -> str:
    """The plan in words: no person's name, and the same text for the same
    plan on the same day (the job's fingerprint is taken from it)."""
    threshold = int(getattr(settings, "home_no_contact_days", 0) or 0)
    out = [f"{len(moves)} record(s) would move to a later last contact date.",
           "Contact date rules: " + ("on" if getattr(settings, "contact_date_rules", False) else "off"),
           *grants]
    for entity in _ENTITIES:
        mine = [m for m in moves if m.entity == entity]
        out += ["", f"{_WORDS[entity].capitalize()}: {len(mine)}"]
        if not mine:
            continue
        jumps = [(m.new_day - m.old_day).days for m in mine if m.old_day]
        out.append(f"  had no last contact date: {len(mine) - len(jumps)}")
        for label, low, high in (("1 to 7 days", 1, 7), ("8 to 30 days", 8, 30),
                                 ("31 to 90 days", 31, 90), ("more than 90 days", 91, 10 ** 6)):
            out.append(f"  would move {label}: {sum(low <= j <= high for j in jumps)}")
        if jumps:
            out.append(f"  middle move: {median(jumps):g} days; largest: {max(jumps)} days")
        if entity == "CEngagement" and threshold > 0:
            out.append(f"  No contact reminders cleared, at today's {threshold} days: "
                       f"{cleared(mine, threshold, today)}")
        out.append("  would no longer be past 31 days without contact: "
                   f"{cleared(mine, 31, today)}; past 60 days: {cleared(mine, 60, today)}")
    if moves:
        out += ["", "A client with a co-mentor counts once here, though both see the reminder.",
                "", "Every record, old date -> new date (the old dates are what an undo needs):",
                *(_line(m) for m in moves)]
    return "\n".join(out)


def _job_client(settings: Any) -> Any:
    if settings.espo_dry_run or not settings.espo_api_key:
        raise RuntimeError("This deployment has no CRM credential (dry-run mode or no API key).")
    from core.espo import EspoClient

    return EspoClient(settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds)


async def _excludes(settings: Any) -> set[tuple[str, str, str]]:
    from .store import make_comms_store

    store = make_comms_store(settings)
    return await store.all_excludes() if store is not None else set()


#: The plan the last dry run made, and when. Applying makes the plan again and
#: compares it with the reviewed one, then runs; it runs THAT plan, not a third.
_planned: Optional[tuple[float, list[Move]]] = None
_PLAN_SECONDS = 300


async def job_dry_run(settings: Any) -> str:
    global _planned
    client = _job_client(settings)
    moves = await make_plan(client, settings, await _excludes(settings))
    _planned = (time.monotonic(), moves)
    today = _day(datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"))
    text = plan_text(moves, settings, today, await _grant_lines(client))
    log.info("contact dates dry run: %s would move", _counts(moves))
    return text


def _counts(moves: Iterable[Move]) -> str:
    moves = list(moves)
    return ", ".join(f"{sum(m.entity == e for m in moves)} {_WORDS[e]}" for e in _ENTITIES)


async def job_apply(settings: Any) -> str:
    global _planned
    client = _job_client(settings)
    held, _planned = _planned, None
    if held and time.monotonic() - held[0] < _PLAN_SECONDS:
        moves = held[1]
    else:
        moves = await make_plan(client, settings, await _excludes(settings))
    return await apply_plan(client, moves)


async def apply_plan(client: Any, moves: list[Move]) -> str:
    """Write the plan, forward only: each record is read again first, so one
    that has moved on since is left. Each write is logged with its old and new
    value as it is made, so a run that is stopped has still recorded it."""
    from sessions.service import advance_last_contact

    domains = _domains()
    gate = asyncio.Semaphore(_AT_ONCE)

    async def one(m: Move) -> tuple[Move, Any]:
        async with gate:
            try:
                return m, await advance_last_contact(
                    domains[m.entity], client, m.id, _moment(m.when), rules=True)
            except Exception as exc:  # noqa: BLE001 — one record never stops the rest
                log.warning("contact dates: %s/%s not written: %s", m.entity, m.id, exc)
                return m, exc

    results = await asyncio.gather(*(one(m) for m in moves))
    failed = [(m, str(r)) for m, r in results if isinstance(r, Exception)]
    wrote = [(m, r) for m, r in results if isinstance(r, tuple)]
    # A field locked for the key answers 200 and stores nothing: read back.
    note = ""
    try:
        stored = await _stored(client, [(m.entity, m.id) for m, _ in wrote])
    except Exception as exc:  # noqa: BLE001 — what was written must still be reported
        log.warning("contact dates: the read back failed: %s", exc)
        note = " The dates were not read back, so they are listed as the CRM accepted them."
        stored = {(m.entity, m.id): {domains[m.entity].last_contact_attr: r[1]} for m, r in wrote}
    done = []
    for m, (old, new) in wrote:
        now = str((stored.get((m.entity, m.id)) or {}).get(domains[m.entity].last_contact_attr) or "")
        if now[:10] >= new[:10]:
            done.append((m, old, new))
        else:
            failed.append((m, "the CRM accepted the change and did not store it"))
    left = len(moves) - len(done) - len(failed)
    log.info("contact dates applied: %s moved, %d left as they were, %d failed",
             _counts(m for m, *_ in done), left, len(failed))
    out = [f"{len(done)} record(s) moved ({_counts(m for m, *_ in done)}); "
           f"{left} already on a later date and left; {len(failed)} not written.{note}"]
    if failed:
        out += ["", "Not written (run the job again once the cause is put right):",
                *(f"  {m.entity}/{m.id}: {why}" for m, why in failed)]
    if done:
        out += ["", "Moved, old value -> new value:",
                *(f"  {m.entity}/{m.id}: {old or '(empty)'} -> {new}" for m, old, new in done)]
    return "\n".join(out)
