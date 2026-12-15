"""The nightly check of contact details, and the one-time conversion (#136,
``prds/136-contact-details-plan.md``, "The nightly check, and the conversion";
rulings CD6 and CD8).

One piece of code does both. For each contact it reads the CRM's built-in
fields (one single-record read: a list read returns neither the lists of
addresses and numbers nor the companies) and the contact's Contact Detail
entries (one list read per batch of contacts), and compares them **as a
reader would** — ``core.contact_details``' keys, never a bare ``!=``:

- **A built-in value with no current entry** gets a new entry.
- **A current entry with no built-in value** is ended.
- **The primary marks** follow the built-in fields.

So an edit made in the CRM directly is adopted as a Replace (CD8): the old
entry is ended, a new one starts, and the report says what was done.

**A record's contacts** are compared record by record. The link between a
record and a contact is never removed by the application, so a linked contact
whose entries are all ended is a former contact and is left alone — unless
the check itself ended the entry because the link had gone
(``UNLINKED_NOTE``), in which case a link that is back starts a new entry.

**A planned end that has come** (ruling CD13) is settled first, before the
comparison (:func:`settle_planned`): an entry whose end date was set ahead,
whose day is today or earlier, and which the engine marked
(``core.contact_details.PLANNED_NOTE``) has its value taken out of the
contact's built-in fields (a company link is marked inactive), so the
comparison does not adopt the value again as new. Where it was the primary,
the longest-held remaining current entry of that kind becomes the primary
(``core.contact_details.successor``). A record contact whose planned end has
come is a former contact from that day with nothing to write but the mark.

**It writes a Contact in that one case and no other.** Everything else it
does is to Contact Detail records, under the organisation-wide key.

Modes:

- ``check`` — the nightly pass and *Check contact details now*: starts, ends
  and primary marks; a new entry starts today.
- ``convert`` — the conversion: **creates only**, with the start date not
  known. What a check would end or re-mark is counted and left for the
  check. A second run creates nothing.

The report names every contact it changed, so a contact that differs night
after night names itself; the worker's pass (:func:`run_nightly`) counts how
many checks in a row changed each contact and raises an alert at
``ALERT_AFTER``.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from core import contact_details as cd
from core.espo import EspoError, is_not_found

log = logging.getLogger("cbm_intake.contact_details_check")

MODE_CHECK = "check"
MODE_CONVERT = "convert"

START = "start"
END = "end"
PRIMARY = "primary"
TITLE = "title"
PLANNED = "planned"      # a planned end that has come: the entry is settled
BUILTIN = "builtin"      # ... and its value taken out of the contact's own fields

#: Single-record reads of contacts running at once.
_CONCURRENCY = 5
#: The nightly pass runs when the last one is at least this old.
PASS_EVERY = timedelta(hours=20)
#: Every contact is checked when the last full pass is at least this old;
#: between full passes, only the contacts changed since the last pass.
FULL_EVERY = timedelta(days=7)
#: A pass re-reads this much before the last one, so nothing falls between.
_OVERLAP = timedelta(minutes=10)
#: A contact changed by this many checks in a row raises an alert.
ALERT_AFTER = 3
STATE_KEY = "contact_details_check"
SYSTEM_ACTOR = "System: contact details check"
_CRM_TIME = "%Y-%m-%d %H:%M:%S"


@dataclass
class Op:
    """One thing the check does, or would do, to one Contact Detail record."""
    action: str                       # START, END, PRIMARY or TITLE
    kind: str
    contact_id: str
    contact_name: str
    text: str                         # the entry in words
    entry_id: str = ""                # the record updated (END, PRIMARY, TITLE)
    payload: dict[str, Any] = field(default_factory=dict)
    left: bool = False                # seen by the conversion and left for the check
    error: str = ""
    target: str = ""                  # cd.CONTACT when the write is to the Contact itself (BUILTIN)
    needs: Optional["Op"] = None      # not applied when this earlier write failed
    heir: bool = False                # PRIMARY: the new primary after a planned end

    def words(self, done: bool) -> str:
        verb = {
            START: ("started", "would start"), END: ("ended", "would end"),
            PRIMARY: ("primary mark changed on", "would change the primary mark on"),
            TITLE: ("title changed on", "would change the title on"),
            PLANNED: ("planned end reached for", "would record the planned end reached for"),
            BUILTIN: ("took out of the contact's own fields", "would take out of the contact's own fields"),
        }[self.action][0 if done else 1]
        if self.payload.get("endDate") and self.action == START:
            verb = "recorded as ended" if done else "would record as ended"
        return f"{verb} {self.kind} {self.text}".rstrip()


@dataclass
class Report:
    mode: str
    applied: bool
    today: str
    full: bool = True
    contacts: int = 0                 # contacts read
    records: int = 0                  # partner, funder and engagement records read
    builtin: dict[str, int] = field(default_factory=dict)    # built-in values seen, per kind
    existing: dict[str, int] = field(default_factory=dict)   # current entries already there, per kind
    ops: list[Op] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    # -- counting -------------------------------------------------------------
    def _count(self, action: str, kind: Optional[str] = None, *, left: bool = False) -> int:
        return sum(1 for o in self.ops if o.action == action and o.left == left and not o.error
                   and (kind is None or o.kind == kind))

    @property
    def started(self) -> int:
        return self._count(START)

    @property
    def ended(self) -> int:
        return self._count(END)

    @property
    def remarked(self) -> int:
        return self._count(PRIMARY) + self._count(TITLE)

    @property
    def left(self) -> int:
        return sum(1 for o in self.ops if o.left)

    @property
    def planned(self) -> int:
        """Planned ends that came and were settled (or would be)."""
        return self._count(PLANNED)

    def new_primaries(self) -> list[str]:
        """"Name (kind)" for each primary moved because a planned end came."""
        return sorted({f"{o.contact_name or o.contact_id} ({o.kind})" for o in self.ops
                       if o.heir and not o.left and not o.error})

    def changed_contacts(self) -> dict[str, str]:
        """id -> name of every contact the pass changed (or would)."""
        return {o.contact_id: o.contact_name for o in self.ops if not o.left and not o.error}

    def by_contact(self) -> dict[str, list[Op]]:
        out: dict[str, list[Op]] = {}
        for op in self.ops:
            if not op.left:
                out.setdefault(op.contact_id, []).append(op)
        return out

    # -- words ----------------------------------------------------------------
    def summary(self) -> str:
        """The one line the worker logs and the result list opens with."""
        would = "" if self.applied else "would be "
        names = sorted(n or i for i, n in self.changed_contacts().items())
        shown = ", ".join(names[:25]) + (f" and {len(names) - 25} more" if len(names) > 25 else "")
        scope = "every contact" if self.full else "the contacts changed since the last check"
        line = (f"contact details check ({scope}): {self.contacts} contact(s) and {self.records} record(s) "
                f"read; {self.started} entries {would}started, {self.ended} {would}ended, "
                f"{self.remarked} {would}re-marked; {len(self.errors)} error(s)")
        if self.planned:        # said only when there is one (CD13)
            line += f"; {self.planned} planned end(s) {would}reached"
            moved = self.new_primaries()
            if moved:
                line += (f", the primary {would}moved to the longest-held entry for: "
                         + ", ".join(moved))
        return line + (f"; contacts: {shown}" if names else "; nothing differs")

    def lines(self) -> list[str]:
        """The result list: one line per contact changed, in name order, then
        the errors. No time and nothing that varies between two runs over the
        same data, so a dry run's text is its fingerprint."""
        out = []
        rows = sorted(self.by_contact().items(), key=lambda kv: ((kv[1][0].contact_name or "").casefold(), kv[0]))
        for contact_id, ops in rows:
            parts = sorted(o.words(self.applied) + (f" (NOT DONE: {o.error})" if o.error else "") for o in ops)
            out.append(f"{ops[0].contact_name or contact_id}: " + "; ".join(parts))
        out += [f"Error: {e}" for e in sorted(self.errors)]
        return out

    def text(self) -> str:
        head = self.summary()
        body = self.lines()
        return head[0].upper() + head[1:] + "." + ("\n\n" + "\n".join(body) if body else "")


# --- the plan for one contact: pure, no CRM ------------------------------------------------

def _current(entries: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    return [e for e in entries if e["kind"] == kind and e["current"]]


def _start(kind: str, contact: dict[str, Any], item: dict[str, Any], *, today: str, mode: str,
           ended: bool = False) -> Op:
    entry = dict(item)
    entry["startDate"] = "" if (mode == MODE_CONVERT or ended) else today
    if ended:       # a company link already inactive: the end date is the day it was recorded
        entry.update({"endDate": today, "note": cd.END_UNKNOWN_NOTE, "primary": False})
    payload = cd.entry_payload(contact["id"], kind, entry, contact.get("name") or "")
    return Op(START, kind, contact["id"], contact.get("name") or "",
              cd.describe({**entry, "kind": kind}) or "", payload=payload)


def _end(kind: str, contact: dict[str, Any], entry: dict[str, Any], *, today: str, mode: str,
         note: str = "") -> Op:
    payload: dict[str, Any] = {"endDate": today, "isPrimary": False}
    kept = cd.plain_note(entry.get("note"))       # a planned end overtaken: its mark goes
    if kept != str(entry.get("note") or ""):
        payload["note"] = kept or None
    if note and note not in kept:
        payload["note"] = (kept + "\n" + note).strip() if kept else note
    return Op(END, kind, contact["id"], contact.get("name") or "", cd.describe(entry) or "",
              entry_id=entry["id"], payload=payload, left=mode == MODE_CONVERT)


def _primary(kind: str, contact: dict[str, Any], entry: dict[str, Any], value: bool, *, mode: str) -> Op:
    return Op(PRIMARY, kind, contact["id"], contact.get("name") or "",
              f"{cd.describe(entry)} ({'now' if value else 'no longer'} the primary)",
              entry_id=entry["id"], payload={"isPrimary": value}, left=mode == MODE_CONVERT)


def _rows_with_primary(contact: dict[str, Any], data_key: str, value_key: str) -> list[dict[str, Any]]:
    """The contact's built-in list of emails or phones, each row as the CRM
    returned it. A primary returned with no list is one row."""
    rows = cd._rows(contact, data_key, value_key)
    primary = str(contact.get(value_key) or "").strip()
    if not rows and primary:
        row: dict[str, Any] = {value_key: primary, "primary": True}
        if value_key == cd.EMAIL:
            row.update(lower=primary.lower(), optOut=bool(contact.get("emailAddressIsOptedOut")),
                       invalid=bool(contact.get("emailAddressIsInvalid")))
        rows = [row]
    return rows


def _take_out(kind: str, contact: dict[str, Any], entries: list[dict[str, Any]],
              arrived: list[dict[str, Any]], today: str
              ) -> tuple[Optional[dict[str, Any]], Optional[dict[str, Any]]]:
    """The Contact fields to send so the built-in fields no longer hold the
    values of ``arrived`` (entries of ``kind`` whose planned end has come),
    and the entry that becomes the primary where the built-in primary was
    one of them. ``(None, None)`` when the built-in fields hold none of
    them. Nothing else in the built-in fields is touched: a value that
    differs for another reason is the comparison's to adopt. Pure."""
    current = [e for e in entries if e["kind"] == kind and e["current"]]
    held = {cd.value_key(kind, e) for e in current}
    gone = {cd.value_key(kind, e) for e in arrived} - held
    if kind in (cd.KIND_EMAIL, cd.KIND_PHONE):
        data_key, field, key = ((cd.EMAIL_DATA, cd.EMAIL, cd.email_key) if kind == cd.KIND_EMAIL
                                else (cd.PHONE_DATA, cd.PHONE, cd.phone_key))
        rows = _rows_with_primary(contact, data_key, field)
        kept = [r for r in rows if key(r[field]) not in gone]
        if len(kept) == len(rows):
            return None, None
        first = key(contact.get(field)) or next((key(r[field]) for r in rows if r.get("primary")), "")
        if first not in gone:           # the primary stays where it is
            return {data_key: kept}, None
        kept_keys = {key(r[field]) for r in kept}
        heir = cd.successor([e for e in current if cd.value_key(kind, e) in kept_keys], kind, today)
        chosen = cd.value_key(kind, heir) if heir else (key(kept[0][field]) if kept else "")
        for r in kept:
            r["primary"] = key(r[field]) == chosen
        value = next((r[field] for r in kept if r["primary"]), None)
        return {field: value, data_key: kept}, heir
    if kind == cd.KIND_ADDRESS:
        if cd.address_key(cd.address_of(contact, cd._CONTACT_ADDRESS)) not in gone:
            return None, None
        heir = cd.successor(current, kind, today)
        address = (heir or {}).get("address") or {}
        return ({cd._CONTACT_ADDRESS + p: str(address.get(p) or "").strip() or None
                 for p in cd.ADDRESS_PARTS}, heir)
    # Companies: the link stays, marked inactive.
    links = {c["companyId"]: c for c in cd.builtin_companies(contact)}
    closing = [cid for cid in gone if cid in links and not links[cid]["inactive"]]
    if not closing:
        return None, None
    old = contact.get("accountsColumns") if isinstance(contact.get("accountsColumns"), dict) else {}
    columns = {}
    for company_id in links:
        before = old.get(company_id) if isinstance(old.get(company_id), dict) else {}
        columns[company_id] = {"role": before.get("role"),
                               "isInactive": bool(before.get("isInactive")) or company_id in closing}
    payload: dict[str, Any] = {"accountId": contact.get("accountId") or None,
                               "accountsIds": list(links), "accountsColumns": columns}
    heir = None
    if payload["accountId"] in closing:
        heir = cd.successor([e for e in current if e["companyId"] in links
                             and not columns[e["companyId"]]["isInactive"]], kind, today)
        payload["accountId"] = heir["companyId"] if heir else None
    return payload, heir


def settle_planned(contact: dict[str, Any], entries: list[dict[str, Any]], *, today: str,
                   mode: str = MODE_CHECK) -> tuple[list[Op], dict[str, Any], list[dict[str, Any]]]:
    """The check's first step (ruling CD13): every planned end of this
    contact that has come. Returns what is done, and the contact and its
    entries **as they stand afterwards**, which is what the comparison then
    reads, so a value just taken out is not adopted again as new.

    Per kind: one write to the Contact that takes the values out (only when
    the built-in fields still hold one); each entry loses the engine's mark
    and its primary mark; and, where the built-in primary was taken out,
    the longest-held remaining current entry becomes the primary (drafted
    with CD13, not ruled; the rule itself is ``cd.successor``). An entry is
    touched only after the Contact was written, so a refused write is tried
    again the next night. The conversion sees all of it and leaves it."""
    left = mode == MODE_CONVERT
    contact = dict(contact)
    entries = [{**e, "current": cd.is_current(e, today)} for e in entries]
    name = contact.get("name") or ""
    ops: list[Op] = []
    for kind in cd.PRIMARY_KINDS:
        arrived = [e for e in entries if e["kind"] == kind and cd.awaiting_check(e, today)]
        if not arrived:
            continue
        payload, heir = _take_out(kind, contact, entries, arrived, today)
        write = None
        if payload is not None:
            words = ", ".join(cd.describe({**e, "label": ""}) or "" for e in arrived)
            if kind == cd.KIND_COMPANY:
                words += " (the link is marked inactive)"
            write = Op(BUILTIN, kind, contact["id"], name, words, payload=payload,
                       target=cd.CONTACT, left=left)
            ops.append(write)
            contact.update(payload)
        for entry in arrived:
            ops.append(Op(PLANNED, kind, contact["id"], name,
                          f"{cd.describe(entry)}, ended {entry['endDate']}", entry_id=entry["id"],
                          payload={"note": cd.plain_note(entry["note"]) or None, "isPrimary": False},
                          left=left, needs=write))
            entry["note"], entry["primary"] = cd.plain_note(entry["note"]), False
        if heir is not None and not heir["primary"]:
            ops.append(Op(PRIMARY, kind, contact["id"], name,
                          f"{cd.describe(heir)} (now the primary: held the longest, after a planned end)",
                          entry_id=heir["id"], payload={"isPrimary": True}, left=left, needs=write,
                          heir=True))
            heir["primary"] = True
    return ops, contact, entries


def plan_contact(contact: dict[str, Any], entries: list[dict[str, Any]], *, today: str,
                 mode: str = MODE_CHECK) -> list[Op]:
    """What the check does for one contact: first its planned ends that have
    come (:func:`settle_planned`), then its built-in fields (a single-record
    read) against its entries."""
    ops, contact, entries = settle_planned(contact, entries, today=today, mode=mode)
    # Emails and phones: the built-in lists hold exactly the current values.
    for kind, builtin in ((cd.KIND_EMAIL, cd.builtin_emails(contact)),
                          (cd.KIND_PHONE, cd.builtin_phones(contact))):
        current = _current(entries, kind)
        have = {cd.value_key(kind, e): e for e in reversed(current)}       # the oldest wins
        want = {cd.value_key(kind, b): b for b in builtin}
        for key, item in want.items():
            if key not in have:
                ops.append(_start(kind, contact, item, today=today, mode=mode))
            elif have[key]["primary"] != item["primary"]:
                ops.append(_primary(kind, contact, have[key], item["primary"], mode=mode))
        for entry in current:
            if cd.value_key(kind, entry) not in want:
                ops.append(_end(kind, contact, entry, today=today, mode=mode))
    # The postal address: the built-in field holds the primary current one only.
    kind = cd.KIND_ADDRESS
    current = _current(entries, kind)
    builtin = cd.builtin_address(contact)
    if builtin:
        key = cd.value_key(kind, builtin[0])
        match = next((e for e in current if cd.value_key(kind, e) == key), None)
        if match is None:
            ops.append(_start(kind, contact, builtin[0], today=today, mode=mode))
            # CD8: the address was changed in the CRM, so the old primary is ended.
            ops += [_end(kind, contact, e, today=today, mode=mode) for e in current if e["primary"]]
        else:
            for entry in current:
                if entry["primary"] != (entry is match):
                    ops.append(_primary(kind, contact, entry, entry is match, mode=mode))
    else:
        ops += [_end(kind, contact, e, today=today, mode=mode) for e in current if e["primary"]]
    # Companies: an active link is a current entry, an inactive link an ended one.
    kind = cd.KIND_COMPANY
    mine = [e for e in entries if e["kind"] == kind]
    current = [e for e in mine if e["current"]]
    have = {e["companyId"]: e for e in reversed(current)}
    links = {c["companyId"]: c for c in cd.builtin_companies(contact)}
    for company_id, link in links.items():
        entry = have.get(company_id)
        if link["inactive"]:
            if entry is not None:
                ops.append(_end(kind, contact, entry, today=today, mode=mode))
            elif not any(e["companyId"] == company_id for e in mine):
                ops.append(_start(kind, contact, link, today=today, mode=mode, ended=True))
            continue
        if entry is None:
            ops.append(_start(kind, contact, link, today=today, mode=mode))
            continue
        if cd.text_key(entry["title"]) != cd.text_key(link["title"]):
            ops.append(Op(TITLE, kind, contact["id"], contact.get("name") or "",
                          f"{cd.describe(entry)} (title now {link['title'] or 'empty'})",
                          entry_id=entry["id"], payload={"title": link["title"][:cd.TITLE_MAX] or None},
                          left=mode == MODE_CONVERT))
        if entry["primary"] != link["primary"]:
            ops.append(_primary(kind, contact, entry, link["primary"], mode=mode))
    for entry in current:
        if entry["companyId"] not in links:
            ops.append(_end(kind, contact, entry, today=today, mode=mode))
    return ops


def plan_record(entity: str, record: dict[str, Any], linked: list[dict[str, Any]],
                entries: list[dict[str, Any]], *, today: str, mode: str = MODE_CHECK) -> list[Op]:
    """What the check does for one partner, funder or client engagement: the
    contacts on its own link against its record-contact entries."""
    ops: list[Op] = []
    by_contact: dict[str, list[dict[str, Any]]] = {}
    entries = [{**e, "current": cd.is_current(e, today)} for e in entries]
    for entry in entries:
        by_contact.setdefault(entry["contactId"], []).append(entry)
        if cd.awaiting_check(entry, today):
            # A planned end that has come (CD13): a former contact from that
            # day. The link stays; only the engine's mark is taken off.
            ops.append(Op(PLANNED, cd.KIND_RECORD, entry["contactId"], entry.get("contactName") or "",
                          f"{record.get('name') or record['id']}, a former contact from {entry['endDate']}",
                          entry_id=entry["id"],
                          payload={"note": cd.plain_note(entry["note"]) or None, "isPrimary": False},
                          left=mode == MODE_CONVERT))
            entry["note"] = cd.plain_note(entry["note"])
    item = {"recordType": entity, "recordId": record["id"], "recordName": record.get("name") or ""}
    linked_ids = set()
    for row in linked:
        linked_ids.add(row["id"])
        contact = {"id": row["id"], "name": row.get("name") or ""}
        mine = by_contact.get(row["id"], [])
        if any(e["current"] for e in mine):
            continue
        if not mine:
            ops.append(_start(cd.KIND_RECORD, contact, item, today=today, mode=mode))
            continue
        last = max(mine, key=lambda e: (e["endDate"], e["createdAt"]))
        if cd.UNLINKED_NOTE in last["note"]:
            # Ended only because the link had gone, and the link is back.
            ops.append(_start(cd.KIND_RECORD, contact, item, today=today, mode=mode))
        # else: a former contact, ended on purpose and still linked. Left alone.
    for contact_id, mine in by_contact.items():
        if contact_id in linked_ids:
            continue
        for entry in mine:
            if entry["current"]:
                contact = {"id": contact_id, "name": entry.get("contactName") or ""}
                ops.append(_end(cd.KIND_RECORD, contact, entry, today=today, mode=mode,
                                note=cd.UNLINKED_NOTE))
    return ops


# --- the pass ------------------------------------------------------------------------------

async def _pages(system: Any, entity: str, *, where: Optional[list[dict[str, Any]]] = None,
                 select: str = "id,name"):
    """Every record of ``entity``, a page of at most 200 at a time, oldest
    first so a record created during the pass cannot shift a page."""
    offset = 0
    while True:
        page = await system.list(entity, where=where, select=select, max_size=cd.PAGE,
                                 offset=offset, order_by="createdAt", order="asc")
        rows = page.get("list") or []
        if rows:
            yield rows
        offset += len(rows)
        if len(rows) < cd.PAGE:
            return


async def _apply(system: Any, op: Op) -> None:
    if op.needs is not None and op.needs.error:
        op.error = "left for the next check, because the contact itself could not be changed"
        return
    try:
        if op.action == START:
            await system.create(cd.ENTITY, op.payload)
        elif op.target == cd.CONTACT:
            await system.update(cd.CONTACT, op.contact_id, op.payload)
        else:
            await system.update(cd.ENTITY, op.entry_id, op.payload)
    except Exception as exc:  # noqa: BLE001 — one refusal never stops the pass
        op.error = str(exc)


async def run(system: Any, *, mode: str = MODE_CHECK, apply: bool = False,
              since: Optional[str] = None, today: Optional[str] = None) -> Report:
    """One pass. ``since`` (a CRM time) limits the contacts to those changed
    at or after it; the records are always all read, because linking a
    contact to a record does not change the contact. Raises
    :class:`core.contact_details.ContactDetailsUnavailable` where the CRM has
    no Contact Detail record type."""
    if not await cd.available(system):
        raise cd.ContactDetailsUnavailable(
            "This CRM does not have the Contact Detail record type yet (contact-detail-crm-handoff.md).")
    today = today or cd.today_iso()
    report = Report(mode=mode, applied=apply, today=today, full=since is None)
    gate = asyncio.Semaphore(_CONCURRENCY)

    async def read_one(contact_id: str) -> Optional[dict[str, Any]]:
        async with gate:
            try:
                contact = await cd.read_builtin(system, contact_id)
            except EspoError as exc:
                if not is_not_found(exc):       # gone is a fact, not an error
                    report.errors.append(f"contact {contact_id} could not be read: {exc}")
                return None
        return None if contact.get("deleted") else contact

    where = [{"type": "after", "attribute": "modifiedAt", "value": since}] if since else None
    seen: set[str] = set()
    async for rows in _pages(system, cd.CONTACT, where=where, select="id,name,modifiedAt"):
        # A contact is planned once, even if two pages were ever to hold it
        # (planning it twice would start its entries twice).
        ids = [r["id"] for r in rows if r["id"] not in seen]
        seen.update(ids)
        entries = await cd.entries_for(system, ids)
        contacts = await asyncio.gather(*(read_one(i) for i in ids))
        for contact in contacts:
            if contact is None:
                continue
            report.contacts += 1
            mine = entries.get(contact["id"], [])
            for kind, items in ((cd.KIND_EMAIL, cd.builtin_emails(contact)),
                                (cd.KIND_PHONE, cd.builtin_phones(contact)),
                                (cd.KIND_ADDRESS, cd.builtin_address(contact)),
                                (cd.KIND_COMPANY, cd.builtin_companies(contact))):
                report.builtin[kind] = report.builtin.get(kind, 0) + len(items)
                report.existing[kind] = report.existing.get(kind, 0) + len(
                    [e for e in mine if e["kind"] == kind])
            report.ops += plan_contact(contact, mine, today=today, mode=mode)

    seen_records: set[tuple[str, str]] = set()
    for entity, (_link, contacts_link) in cd.RECORD_LINKS.items():
        try:
            async for rows in _pages(system, entity):
                by_record: dict[str, list[dict[str, Any]]] = {}
                rows = [r for r in rows if (entity, r["id"]) not in seen_records]
                seen_records.update((entity, r["id"]) for r in rows)
                ids = [r["id"] for r in rows]
                for n in range(0, len(ids), cd.ID_BATCH):
                    for entry in await cd.list_entries(system, cd._record_where(entity, ids[n:n + cd.ID_BATCH])):
                        by_record.setdefault(entry["recordId"], []).append(entry)

                async def linked_of(record: dict[str, Any]) -> Optional[list[dict[str, Any]]]:
                    async with gate:
                        try:
                            page = await system.list_related(entity, record["id"], contacts_link,
                                                             select="id,name", max_size=cd.PAGE)
                        except EspoError as exc:
                            report.errors.append(f"{entity} {record.get('name') or record['id']}: "
                                                 f"its contacts could not be read: {exc}")
                            return None
                    return page.get("list") or []

                for record, linked in zip(rows, await asyncio.gather(*(linked_of(r) for r in rows))):
                    if linked is None:      # unread is not "no contacts": nothing is ended on it
                        continue
                    report.records += 1
                    mine = by_record.get(record["id"], [])
                    report.builtin[cd.KIND_RECORD] = report.builtin.get(cd.KIND_RECORD, 0) + len(linked)
                    report.existing[cd.KIND_RECORD] = report.existing.get(cd.KIND_RECORD, 0) + len(mine)
                    report.ops += plan_record(entity, record, linked, mine, today=today, mode=mode)
        except EspoError as exc:
            # A record type this CRM does not have, or may not list: reported, never fatal.
            report.errors.append(f"{entity} could not be listed: {exc}")

    if apply:
        for op in report.ops:
            if not op.left:
                await _apply(system, op)
        report.errors += [f"{o.contact_name or o.contact_id}: {o.words(False)} failed: {o.error}"
                          for o in report.ops if o.error]
    return report


# --- History -------------------------------------------------------------------------------

async def record_history(report: Report, *, actor_name: str = SYSTEM_ACTOR) -> int:
    """One action-history row per contact the check changed, with old and
    new values as ``{"from", "to"}``. Best-effort; returns how many."""
    from core.action_log import ACT_CONTACT_DETAILS_ADOPTED, APP_SYSTEM, CAT_CONTACT, log_action

    written = 0
    for contact_id, ops in report.by_contact().items():
        done = [o for o in ops if not o.error]
        if not done:
            continue
        fields: dict[str, dict[str, Any]] = {}
        for n, op in enumerate(done):
            key = op.kind if not any(o.kind == op.kind for o in done[:n]) else f"{op.kind} ({n + 1})"
            if op.action == START:
                fields[key] = {"from": None, "to": op.text}
            elif op.action == END:
                fields[key] = {"from": op.text, "to": f"ended {report.today}"}
            elif op.action == PLANNED:
                fields[key] = {"from": "planned end", "to": op.text}
            elif op.action == BUILTIN:
                fields[key] = {"from": op.text, "to": "taken out of the contact's own fields"}
            else:
                fields[key] = {"from": None, "to": op.text}
        name = done[0].contact_name or contact_id
        if await log_action(
                app=APP_SYSTEM, category=CAT_CONTACT, action=ACT_CONTACT_DETAILS_ADOPTED,
                parent_type=cd.CONTACT, parent_id=contact_id, actor_name=actor_name,
                summary=f"Contact details of {name} brought in line with the CRM: "
                        + "; ".join(sorted(o.words(True) for o in done)),
                details={"fields": fields}):
            written += 1
    return written


# --- System Settings: Check contact details now ---------------------------------------

def _job_client(settings: Any) -> Any:
    if not cd.on(settings):
        raise RuntimeError("Contact details are switched off here (the setting Contact details). "
                           "Switch it on first; the check does not run while it is off.")
    system = cd.system_client(settings)
    if system is None:
        raise RuntimeError("This deployment has no CRM credential (dry-run mode or no API key).")
    return system


async def job_dry_run(settings: Any) -> str:
    """What *Check contact details now* would start, end and re-mark."""
    try:
        return (await run(_job_client(settings), mode=MODE_CHECK, apply=False)).text()
    except cd.ContactDetailsUnavailable as exc:
        raise RuntimeError(str(exc)) from exc


async def job_apply(settings: Any) -> str:
    """Run the check over every contact now, and list what it did."""
    try:
        report = await run(_job_client(settings), mode=MODE_CHECK, apply=True)
    except cd.ContactDetailsUnavailable as exc:
        raise RuntimeError(str(exc)) from exc
    await record_history(report, actor_name="System: Check contact details now")
    return report.text()


# --- the worker ----------------------------------------------------------------------------

_memory_state: dict[str, Any] = {}


def _parse(value: Any) -> Optional[datetime]:
    try:
        return datetime.strptime(str(value), _CRM_TIME).replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


async def _load_state(store: Any) -> dict[str, Any]:
    if store is not None:
        try:
            return dict(await store.get_json(STATE_KEY) or {})
        except Exception as exc:  # noqa: BLE001 — the memory copy serves
            log.warning("contact details check: its saved state is unreadable (%s)", exc)
    return dict(_memory_state)


async def _save_state(store: Any, state: dict[str, Any]) -> None:
    _memory_state.clear()
    _memory_state.update(state)
    if store is not None:
        try:
            await store.set_json(STATE_KEY, state)
        except Exception as exc:  # noqa: BLE001
            log.warning("contact details check: its state could not be saved (%s)", exc)


def next_streaks(streaks: dict[str, int], report: Report, checked_all: bool) -> dict[str, int]:
    """How many checks in a row changed each contact. A contact the pass
    changed counts one more; on a full pass a contact it did not change is
    forgotten (it agreed); on a partial pass a contact not changed keeps its
    count, because it may simply not have been read."""
    changed = report.changed_contacts()
    out = {} if checked_all else dict(streaks)
    for contact_id in changed:
        out[contact_id] = int(streaks.get(contact_id, 0)) + 1
    return out


async def run_nightly(settings: Any, *, system: Any = None, store: Any = None,
                      now: Optional[datetime] = None, alert: Any = None) -> Optional[Report]:
    """The worker's pass. None when it does not run: the switch is off (read
    from the settings handed in, the worker's own for this pass), there is no
    CRM credential, the CRM has no Contact Detail record type, or the last
    pass is under ``PASS_EVERY`` old. Never raises."""
    if not cd.on(settings):
        return None
    try:
        system = system or cd.system_client(settings)
        if system is None or not await cd.available(system):
            return None
        if store is None:
            from core.app_config import make_app_config_store

            store = make_app_config_store(settings)
        now = now or datetime.now(timezone.utc)
        state = await _load_state(store)
        last = _parse(state.get("lastPass"))
        if last is not None and now - last < PASS_EVERY:
            return None
        last_full = _parse(state.get("lastFull"))
        full = last is None or last_full is None or now - last_full >= FULL_EVERY
        since = None if full else (last - _OVERLAP).strftime(_CRM_TIME)
        report = await run(system, mode=MODE_CHECK, apply=True, since=since,
                           today=now.date().isoformat())
        await record_history(report)
        streaks = next_streaks(state.get("streaks") or {}, report, full)
        again = {i: n for i, n in streaks.items() if n >= 2}
        names = report.changed_contacts()
        log.info("%s%s", report.summary(),
                 ("; changed again, checks in a row: "
                  + ", ".join(f"{names.get(i) or i} ({n})" for i, n in sorted(again.items())))
                 if again else "")
        for line in report.lines():
            log.info("contact details check: %s", line)
        stuck = sorted((names.get(i) or i) for i, n in streaks.items()
                       if n >= ALERT_AFTER and (n - ALERT_AFTER) % 7 == 0 and i in names)
        if stuck or report.errors:
            if alert is None:
                from core.monitoring import send_alert as alert
            parts = []
            if stuck:
                parts.append(
                    f"The nightly check of contact details changed {len(stuck)} contact(s) for the "
                    f"{ALERT_AFTER}rd check in a row or more, which means their contact details in the "
                    f"CRM and their Contact Detail entries never come to agree: {', '.join(stuck[:20])}. "
                    "Open System Settings, Operations, Check contact details now, and read what it lists "
                    "for them.")
            if report.errors:
                parts.append(f"The nightly check of contact details met {len(report.errors)} error(s): "
                             + "; ".join(report.errors[:5]))
            await alert(settings, "\n\n".join(parts))
        await _save_state(store, {
            "lastPass": now.strftime(_CRM_TIME),
            "lastFull": now.strftime(_CRM_TIME) if full else state.get("lastFull"),
            "streaks": streaks,
        })
        return report
    except Exception as exc:  # noqa: BLE001 — never crashes delivery
        log.warning("contact details check failed: %s", exc)
        return None
