"""CRM side of the Communications pipeline.

Enumerates the mailboxes to sync (managers = ``CMentorProfile`` with a linked
login User and a ``cbmEmail``) and the ACTIVE records each one owns, with each
record's contact email addresses — the scope that bounds what mail is ever
fetched or stored (plan §5.1). Also owns the ``CConversation`` /
``CCommunication`` entity vocabulary and the upsert/link helpers the sync uses.

All reads/writes here run as the intake API user (like the submission
pipeline); the entities' grants are specified in ``cconversation-entity.md``.
Record volumes are CBM-scale (tens), so the per-record related reads are fine.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

# NOTE: assignments.service is imported lazily inside build_scopes — a
# module-level import here is the root of a circular chain (crm → assignments
# → assignments.router → comms.quicksend → comms.service → comms.sync →
# crm), which broke any process whose FIRST comms import reached this module
# (the worker's gmail cycle via comms.summarize, single-file test
# collection). Live failure 2026-07-23; keep this import lazy.
from core import contact_details
from core.espo import EspoError, is_not_found

log = logging.getLogger("cbm_intake.comms.crm")

CONVERSATION = "CConversation"
COMMUNICATION = "CCommunication"
MENTOR_PROFILE = "CMentorProfile"

# CConversation linkMultiple link per parent entity (read via list_related,
# written via relate/unrelate — [[espo-custom-linkmultiple-is-a-relationship]]).
PARENT_LINKS = {
    "CEngagement": "engagements",
    "CPartnerProfile": "partnerProfiles",
    "CSponsorProfile": "sponsorProfiles",
    # A lead in Marketing Management (prospect marketing ruling 109; the
    # many-to-many of marketing-redesign-crm-handoff.md). A conversation is
    # linked to a lead only through personal outreach to an ASSIGNED lead
    # (ruling 118) — never by matching every lead's address.
    "CProspect": "prospects",
}
LEAD = "CProspect"


def user_mailbox(profile_email: Optional[str], user_email: Optional[str], domain: str) -> Optional[str]:
    """The one rule for whose mailbox a person sends and reads as (prospect
    marketing ruling 120, 10-23-26): their mentor profile's chapter address,
    else their own user address when it is on the chapter's mail domain, else
    none. Lowercased. Pure — the two readers (the compose and send through
    the user's own token, the sync's scope build under the API key) call it
    with what they read."""
    profile = (profile_email or "").strip().lower()
    if profile:
        return profile
    own = (user_email or "").strip().lower()
    wanted = (domain or "").strip().lower()
    if own and wanted and own.rsplit("@", 1)[-1] == wanted:
        return own
    return None
# Link on CConversation for a parent record's Contacts.
CONTACTS_LINK = "contacts"
# hasMany from conversation to its messages; the FK on CCommunication.
MESSAGES_LINK = "communications"
CONVERSATION_FK = "conversationId"

_PAGE = 200


@dataclass
class RecordRef:
    """One active record in a mailbox's scope."""

    entity: str  # CEngagement | CPartnerProfile | CSponsorProfile
    id: str
    name: str
    contact_ids: set[str] = field(default_factory=set)
    addresses: set[str] = field(default_factory=set)  # lowercased contact emails
    # address -> Contact id, for parenting the Email write-back to a recipient
    # (only populated by the targeted single-record build, not the sync sweep).
    contact_by_address: dict[str, str] = field(default_factory=dict)


@dataclass
class MailboxScope:
    """Everything the sync needs for one manager's mailbox."""

    mailbox: str  # the manager's @cbmentors.org address
    manager_name: str
    owner_user_id: Optional[str]  # their login User (for owner-stamping)
    records: list[RecordRef] = field(default_factory=list)
    # Internal email domains: a message whose EVERY participant is at one of
    # these is internal chatter — it never matches RECORD scopes (see the
    # build_scopes note) and ingests only through the member map below. Left
    # empty by the explicit-action scopes (record-page compose write-through,
    # thread include) so a deliberate internal send still shows on its record.
    internal_domains: set[str] = field(default_factory=set)
    # CBM member map: cbmEmail -> the member's own Contact id (from
    # CMentorProfile.contactRecord). Member↔member mail ingests linked to
    # these Contacts (the View Contact page's home for internal
    # correspondence, Doug's ruling 2026-07-23) and to NO record; any
    # ingested message also links the Contacts of its internal participants.
    member_contacts: dict[str, str] = field(default_factory=dict)

    @property
    def all_addresses(self) -> set[str]:
        out: set[str] = set()
        for rec in self.records:
            out |= rec.addresses
        return out

    def records_for(self, addresses: set[str]) -> list[RecordRef]:
        """The records whose contacts include any of ``addresses``."""
        return [r for r in self.records if r.addresses & addresses]

    def member_contact_ids_for(self, addresses: set[str]) -> set[str]:
        """The member Contact ids of every mapped address on the message."""
        return {
            self.member_contacts[a] for a in addresses if a in self.member_contacts
        }

    def has_member_counterpart(self, addresses: set[str]) -> bool:
        """True when a mapped member OTHER than this mailbox's owner is on the
        message — the gate for ingesting an all-internal message (a note to
        self, or mail with only unmapped internal addresses, stays skipped)."""
        return any(
            a != self.mailbox and a in self.member_contacts for a in addresses
        )


# Per-domain: (profile reverse link, contacts link, status attr, mode)
# mode "include" keeps only the listed statuses; "exclude" drops them;
# "all" takes everything. Status lists come from Settings (plan §5.1).
# Each domain twice: the records the person MANAGES (the belongsTo's reverse)
# and the records they are an ADDITIONAL manager on (the many-to-many's
# reverse — co-mentors, and since v0.251.0 partner / funder additional
# managers). A reverse link a CRM does not have yet answers 404 and is
# skipped quietly; any other failure is still a warning.
_DOMAINS = (
    ("CEngagement", "engagements1", "engagementContacts", "engagementStatus", "include"),
    ("CEngagement", "engagements", "engagementContacts", "engagementStatus", "include"),
    ("CPartnerProfile", "managedPartners", "contacts", "partnershipStatus", "exclude"),
    ("CPartnerProfile", "comanagedPartners", "contacts", "partnershipStatus", "exclude"),
    ("CSponsorProfile", "managedSponsors", "sponsorContacts", None, "all"),
    ("CSponsorProfile", "comanagedSponsors", "sponsorContacts", None, "all"),
)


def _contact_addresses(contact: dict[str, Any]) -> set[str]:
    """A contact's addresses (primary + any secondary in emailAddressData)."""
    out = set()
    if contact.get("emailAddress"):
        out.add(str(contact["emailAddress"]).strip().lower())
    for entry in contact.get("emailAddressData") or []:
        addr = (entry or {}).get("emailAddress")
        if addr:
            out.add(str(addr).strip().lower())
    return out


# Every address of a record's contact (CONTACT_ALL_ADDRESSES, #136). A list
# read never returns a contact's full list of addresses, so each contact costs
# one single-record read; the answer is kept per contact and read again only
# when the contact's modified time has changed. An entry is also read again
# once it is a day old, so the cache is right even if some change to an
# address were ever to leave the contact's modified time alone.
# contact id -> (modifiedAt, addresses, monotonic time of the read)
_address_cache: dict[str, tuple[str, frozenset[str], float]] = {}
_ADDRESS_MAX_AGE = 24 * 3600


def reset_address_cache() -> None:
    """Forget every contact's cached addresses (tests; a restart does the same)."""
    _address_cache.clear()


async def _all_addresses(client: Any, row: dict[str, Any], seen: set[str]) -> set[str]:
    """Every address of one record contact: the list row's primary plus the
    full list from a single read, cached by the contact's modified time. A
    failed read falls back to the primary and is tried again next build."""
    contact_id = row["id"]
    seen.add(contact_id)
    stamp = str(row.get("modifiedAt") or "")
    hit = _address_cache.get(contact_id)
    now = time.monotonic()
    if hit and stamp and hit[0] == stamp and now - hit[2] < _ADDRESS_MAX_AGE:
        return set(hit[1]) | _contact_addresses(row)
    try:
        full = await contact_details.read_lists(client, contact_id)
    except EspoError as exc:
        log.warning("scope: contact %s addresses unreadable: %s", contact_id, exc)
        return _contact_addresses(row)
    addresses = _contact_addresses(row) | _contact_addresses(full)
    _address_cache[contact_id] = (stamp, frozenset(addresses), now)
    return addresses


async def build_scopes(client: Any, settings: Any) -> list[MailboxScope]:
    """One :class:`MailboxScope` per manager with a CBM mailbox + active records."""
    from assignments.service import assigned_user_id  # lazy — see the note atop

    # Read once per build (the worker's settings for this pass).
    all_addresses = contact_details.enabled(settings)
    seen_contacts: set[str] = set()

    data = await client.list(
        MENTOR_PROFILE,
        select="name,cbmEmail,assignedUserId,assignedUsersIds,contactRecordId",
        max_size=_PAGE,
    )
    include_eng = set(settings.comms_engagement_statuses_list)
    exclude_partner = set(settings.comms_partner_excluded_statuses_list)
    internal = set(settings.comms_internal_domains_list)

    # The CBM member map (shared by every scope): cbmEmail -> the member's own
    # Contact. This is how member↔member mail finds a home (the View Contact
    # page) without ever entering a RECORD's match scope.
    member_contacts: dict[str, str] = {}
    for profile in data.get("list", []):
        addr = (profile.get("cbmEmail") or "").strip().lower()
        contact_id = profile.get("contactRecordId")
        if addr and contact_id:
            member_contacts[addr] = contact_id

    scopes: list[MailboxScope] = []
    for profile in data.get("list", []):
        mailbox = (profile.get("cbmEmail") or "").strip().lower()
        owner = assigned_user_id(profile)
        if not mailbox or not owner:
            continue  # no mailbox to read, or no login user to own the records
        scope = MailboxScope(
            mailbox=mailbox,
            manager_name=profile.get("name") or "",
            owner_user_id=owner,
            internal_domains=internal,
            member_contacts=member_contacts,
        )
        for entity, reverse_link, contacts_link, status_attr, mode in _DOMAINS:
            try:
                related = await client.list_related(
                    MENTOR_PROFILE, profile["id"], reverse_link,
                    select=f"name,{status_attr}" if status_attr else "name",
                    max_size=_PAGE,
                )
            except EspoError as exc:
                if is_not_found(exc):  # a link this CRM does not have yet
                    log.debug("scope: %s/%s absent on this CRM", mailbox, reverse_link)
                else:
                    log.warning("scope: %s/%s unreadable: %s", mailbox, reverse_link, exc)
                continue
            for rec in related.get("list", []):
                status = rec.get(status_attr) if status_attr else None
                if mode == "include" and status not in include_eng:
                    continue
                if mode == "exclude" and status in exclude_partner:
                    continue
                ref = RecordRef(entity=entity, id=rec["id"], name=rec.get("name") or "")
                try:
                    contacts = await client.list_related(
                        entity, rec["id"], contacts_link,
                        select=("name,emailAddress,modifiedAt" if all_addresses
                                else "name,emailAddress"),
                        max_size=_PAGE,
                    )
                except EspoError as exc:
                    log.warning("scope: %s/%s contacts unreadable: %s", entity, rec["id"], exc)
                    contacts = {}
                for c in contacts.get("list", []) or []:
                    ref.contact_ids.add(c["id"])
                    found = (await _all_addresses(client, c, seen_contacts)
                             if all_addresses else _contact_addresses(c))
                    # Internal (staff) addresses never define the match scope:
                    # a mentor's own Contact linked to an engagement would
                    # otherwise sweep ALL internal mail with that mentor into
                    # the CRM (the cbmentor↔cbmentor noise, 2026-07-21).
                    ref.addresses |= {
                        a
                        for a in found
                        if a.rsplit("@", 1)[-1] not in internal
                    }
                if ref.addresses:
                    scope.records.append(ref)
        scopes.append(scope)
    if all_addresses:
        # A contact no longer on any record leaves the cache.
        for gone in set(_address_cache) - seen_contacts:
            del _address_cache[gone]
    await _add_assigned_leads(client, settings, scopes, data.get("list", []),
                              internal=internal, member_contacts=member_contacts)
    # A manager with no active records still sweeps when other mapped
    # members exist — their member↔member mail is worth capturing now
    # that it has a home (the View Contact page).
    return [s for s in scopes if s.records or s.has_member_counterpart(set(member_contacts))]


async def _add_assigned_leads(
    client: Any, settings: Any, scopes: list[MailboxScope], profiles: list[dict[str, Any]],
    *, internal: set[str], member_contacts: dict[str, str],
) -> None:
    """The lead source (prospect marketing rulings 109, 118, 120): every lead
    with an assignee and an email joins the scope of that assignee's mailbox —
    their mentor profile's chapter address, else their own user address on
    the chapter's mail domain (:func:`user_mailbox`). A marketer whose
    mailbox is on no mentor profile gets a scope of their own, built from
    their leads alone. A user with no mailbox contributes nothing. Only
    ASSIGNED leads are matched, exactly, by the lead's own address: matching
    every lead against every mailbox would attach a stranger's reply to
    whichever lead shared the address. A CRM without the lead record type
    answers 404 and is skipped quietly."""
    from assignments.service import assigned_user_id  # lazy — see the note atop

    leads: list[dict[str, Any]] = []
    offset = 0
    while True:
        try:
            page = await client.list(
                LEAD,
                where=[{"type": "isNotNull", "attribute": "assignedUserId"},
                       {"type": "isNotNull", "attribute": "email"}],
                select="id,name,businessName,email,assignedUserId,assignedUserName",
                max_size=_PAGE, offset=offset,
            )
        except EspoError as exc:
            if is_not_found(exc):
                log.debug("scope: no %s on this CRM", LEAD)
            else:
                log.warning("scope: assigned leads unreadable: %s", exc)
            return
        rows = page.get("list", []) or []
        leads.extend(r for r in rows if r.get("assignedUserId") and r.get("email"))
        if len(rows) < _PAGE:
            break
        offset += _PAGE
    if not leads:
        return
    # The assignee's mailbox: the profile map first (one profile per login),
    # then the user's own address, read once per user under the API key.
    profile_mailbox: dict[str, str] = {}
    for profile in profiles:
        owner = assigned_user_id(profile)
        addr = (profile.get("cbmEmail") or "").strip().lower()
        if owner and addr:
            profile_mailbox.setdefault(owner, addr)
    domain = str(getattr(settings, "mentor_email_domain", "") or "")
    by_mailbox = {s.mailbox: s for s in scopes}
    resolved: dict[str, Optional[str]] = {}
    for lead in leads:
        uid = lead["assignedUserId"]
        if uid not in resolved:
            own = ""
            if uid not in profile_mailbox:
                try:
                    me = await client.get("User", uid, select="emailAddress,name")
                    own = (me or {}).get("emailAddress") or ""
                except EspoError as exc:
                    log.debug("scope: user %s unreadable for a lead mailbox: %s", uid, exc)
            resolved[uid] = user_mailbox(profile_mailbox.get(uid), own, domain)
        mailbox = resolved[uid]
        if not mailbox:
            continue
        address = str(lead["email"]).strip().lower()
        if not address or address.rsplit("@", 1)[-1] in internal:
            continue
        scope = by_mailbox.get(mailbox)
        if scope is None:
            scope = MailboxScope(
                mailbox=mailbox,
                manager_name=lead.get("assignedUserName") or "",
                owner_user_id=uid,
                internal_domains=internal,
                member_contacts=member_contacts,
            )
            by_mailbox[mailbox] = scope
            scopes.append(scope)
        scope.records.append(RecordRef(
            entity=LEAD, id=lead["id"],
            name=lead.get("businessName") or lead.get("name") or "",
            addresses={address},
        ))


# --- conversation / communication persistence --------------------------------


async def find_communication_by_rfc_id(client: Any, rfc_id: str) -> Optional[dict[str, Any]]:
    return await client.find_one(
        COMMUNICATION, "rfcMessageId", rfc_id, select=f"id,{CONVERSATION_FK}"
    )


async def find_conversation_for_thread(
    client: Any, mailbox: str, thread_id: str
) -> Optional[str]:
    """A conversation already holding messages of this Gmail thread (per mailbox)."""
    data = await client.list(
        COMMUNICATION,
        where=[
            {"type": "equals", "attribute": "gmailThreadId", "value": thread_id},
            {"type": "equals", "attribute": "sourceMailbox", "value": mailbox},
        ],
        select=CONVERSATION_FK,
        max_size=1,
    )
    rows = data.get("list", [])
    return rows[0].get(CONVERSATION_FK) if rows else None


async def find_conversation_by_refs(client: Any, ref_ids: list[str]) -> Optional[str]:
    """Cross-mailbox merge: a referenced RFC Message-ID already stored anywhere
    (e.g. the co-mentor's copy) puts this message in that conversation."""
    for rid in ref_ids[:5]:
        row = await find_communication_by_rfc_id(client, rid)
        if row and row.get(CONVERSATION_FK):
            return row[CONVERSATION_FK]
    return None


async def create_conversation(client: Any, *, subject: str, sent_at: str) -> str:
    created = await client.create(
        CONVERSATION,
        {
            "name": (subject or "(no subject)")[:250],
            "conversationStatus": "Open",
            "firstMessageAt": sent_at or None,
            "lastMessageAt": sent_at or None,
            "messageCount": 0,
        },
    )
    return created["id"]


PARTICIPANTS_MAX = 500  # the CRM field's varchar length


def _clean_name(name: str) -> str:
    """A display name safe for the flat comma-separated participants field."""
    return " ".join((name or "").replace(",", " ").replace("<", " ").replace(">", " ").split())


def _participant_key(entry: str) -> str:
    """Dedup key for a stored entry: the email address when one is present,
    else the (legacy, name-only) text itself."""
    if "<" in entry and entry.endswith(">"):
        addr = entry[entry.rindex("<") + 1 : -1].strip().lower()
        if addr:
            return addr
    if "@" in entry and " " not in entry:
        return entry.lower()
    return "name:" + entry.lower()


def participants_contain(existing: str, address: str) -> bool:
    """True when the stored participants display string contains ``address``
    (case-insensitive), using the same entry parser the merge uses. Legacy
    name-only entries (pre-v0.55.0 senders-only format) never match an
    address — callers filtering "my conversations" accept that gap."""
    addr = (address or "").strip().lower()
    if not addr:
        return False
    for token in (existing or "").split(","):
        token = token.strip()
        if token and _participant_key(token) == addr:
            return True
    return False


def merge_participants(existing: str, additions: Iterable[tuple[str, str]]) -> str:
    """Fold ``(display name, address)`` pairs into the participants display
    string, deduping by email address so the same person never appears twice.

    Entries are stored as ``Name <address>`` (bare address when no name is
    known). A bare-address entry is upgraded in place once a later message
    supplies the display name; a legacy name-only entry (the pre-v0.55.0
    senders-only format) is upgraded once its address is learned. Existing
    entry order is preserved; the result is clamped to whole entries within
    the CRM field length.
    """
    order: list[str] = []
    by_key: dict[str, str] = {}
    for token in (existing or "").split(","):
        token = token.strip()
        if not token:
            continue
        key = _participant_key(token)
        if key not in by_key:
            order.append(key)
            by_key[key] = token
    for name, address in additions:
        addr = (address or "").strip().lower()
        clean = _clean_name(name)
        entry = f"{clean} <{addr}>" if clean and addr else (addr or clean)
        if not entry:
            continue
        key = addr or ("name:" + clean.lower())
        legacy = "name:" + clean.lower() if (addr and clean) else ""
        if key in by_key:
            if addr and clean and "<" not in by_key[key]:
                by_key[key] = entry  # bare address → named form
            # The same person may also sit in the list as a legacy name-only
            # entry (address learned bare-first, name later) — drop it.
            if legacy and legacy in by_key:
                order.remove(legacy)
                del by_key[legacy]
            continue
        if legacy and legacy in by_key:
            order[order.index(legacy)] = key
            del by_key[legacy]
            by_key[key] = entry
            continue
        order.append(key)
        by_key[key] = entry
    out: list[str] = []
    used = 0
    for key in order:
        token = by_key[key]
        extra = len(token) + (2 if out else 0)
        if used + extra > PARTICIPANTS_MAX:
            break
        out.append(token)
        used += extra
    return ", ".join(out)


async def refresh_participants(
    client: Any, conversation_id: str, participants: Iterable[tuple[str, str]]
) -> None:
    """Fold participants into an EXISTING conversation without touching the
    counters/stamps — the dedup/replay path (an already-stored message seen
    again, e.g. a GMAIL_RESYNC pass), which is how pre-v0.55.0 senders-only
    conversations backfill their recipients. Best-effort."""
    try:
        conv = await client.get(CONVERSATION, conversation_id, select="participants")
        current = (conv.get("participants") or "").strip()
        merged = merge_participants(current, participants)
        if merged and merged != current:
            await client.update(CONVERSATION, conversation_id, {"participants": merged})
    except EspoError as exc:
        log.warning("conversation %s participants update failed: %s", conversation_id, exc)


async def refresh_conversation_aggregates(
    client: Any, conversation_id: str, *, sent_at: str,
    participants: Iterable[tuple[str, str]],
) -> None:
    """Bump counters/stamps after a new message and fold everyone on it
    (From/To/Cc, as (name, address) pairs) into the participants list; null
    summarizedAt so the optional AI layer re-summarizes. Best-effort."""
    try:
        conv = await client.get(
            CONVERSATION, conversation_id,
            select="messageCount,firstMessageAt,lastMessageAt,participants",
        )
        payload: dict[str, Any] = {
            "messageCount": int(conv.get("messageCount") or 0) + 1,
            "summarizedAt": None,
        }
        if sent_at:
            if not conv.get("firstMessageAt") or sent_at < conv["firstMessageAt"]:
                payload["firstMessageAt"] = sent_at
            if not conv.get("lastMessageAt") or sent_at > conv["lastMessageAt"]:
                payload["lastMessageAt"] = sent_at
        merged = merge_participants(conv.get("participants") or "", participants)
        if merged and merged != (conv.get("participants") or "").strip():
            payload["participants"] = merged
        await client.update(CONVERSATION, conversation_id, payload)
    except EspoError as exc:
        log.warning("conversation %s aggregate update failed: %s", conversation_id, exc)


async def link_records(
    client: Any,
    conversation_id: str,
    records: list[RecordRef],
    excludes: set[tuple[str, str, str]],
    member_contact_ids: Optional[set[str]] = None,
) -> None:
    """Relate the conversation to each matched record (+ its matched contacts),
    honoring exclusions. ``member_contact_ids`` — the Contacts of the CBM
    members on the message — link via the same contacts many-to-many (never a
    record link), so the thread shows on their View Contact pages. Relates are
    idempotent; failures are logged, not fatal."""
    for cid in member_contact_ids or ():
        if ("Contact", cid, conversation_id) in excludes:
            continue
        try:
            await client.relate(CONVERSATION, conversation_id, CONTACTS_LINK, cid)
        except EspoError as exc:
            log.warning(
                "member contact link %s -> Contact/%s failed: %s",
                conversation_id, cid, exc,
            )
    for rec in records:
        if (rec.entity, rec.id, conversation_id) in excludes:
            continue
        link = PARENT_LINKS.get(rec.entity)
        if not link and rec.entity != "Contact":
            continue
        if link:
            try:
                await client.relate(CONVERSATION, conversation_id, link, rec.id)
            except EspoError as exc:
                log.warning(
                    "link %s->%s/%s failed: %s", conversation_id, rec.entity, rec.id, exc
                )
        for cid in rec.contact_ids:
            # A contact-level exclude (a View Contact page "Remove") must hold
            # against re-linking, whichever record scope matched the contact.
            if ("Contact", cid, conversation_id) in excludes:
                continue
            try:
                await client.relate(CONVERSATION, conversation_id, CONTACTS_LINK, cid)
            except EspoError as exc:
                # The record link above is what matters, but a silently missing
                # contact link still surprises in the CRM UI — log it.
                log.warning(
                    "contact link %s -> Contact/%s failed: %s",
                    conversation_id, cid, exc,
                )


async def stamp_owners(client: Any, conversation_id: str, owner_ids: set[str]) -> None:
    """Merge the owning managers into assignedUsers so read-own roles can see
    the conversation (the CSession owner-stamp pattern). Best-effort."""
    if not owner_ids:
        return
    try:
        conv = await client.get(CONVERSATION, conversation_id, select="assignedUsersIds")
        current = set(conv.get("assignedUsersIds") or [])
        merged = current | owner_ids
        if merged != current:
            await client.update(
                CONVERSATION, conversation_id, {"assignedUsersIds": sorted(merged)}
            )
    except EspoError as exc:
        log.warning("owner stamp on %s failed: %s", conversation_id, exc)
