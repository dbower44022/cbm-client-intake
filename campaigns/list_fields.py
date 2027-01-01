"""The fields a marketing list may use, read from the CRM's own description of
its records, and where the CRM's database keeps each one (#141, task 2).

Plan: ``prds/141-list-contact-fields-plan.md`` (rulings LF2, LF7, LF8; "The
chosen design" sections 3 and 4). The list engine (``campaigns/audience.py``,
task 3) calls it where the switch ``CAMPAIGN_LIST_QUERY`` is on.

WHAT IS OFFERED
===============
Every stored field of the five kinds of member (lead, Contact, client,
partner, funder) and of the records each links to, up to ``MAX_LINKS`` links
away. There is no curated list: a field the CRM gains appears by itself. A
field is named by the CRM's own label and grouped by its record; the internal
name is the key a saved condition holds, never what a staff member reads.

NEVER OFFERED, each with its reason (``Record.hidden``):

* a field named in the setting "Campaign list withheld fields" (LF7), wherever
  it is reached from; a withheld link field also closes the link it names;
* a field the CRM does not store (it works the value out when asked);
* an internal identifier;
* a field or a record the database user is not granted
  (``scripts/crm_db_reader.py``; ``tests/test_campaign_list_fields.py`` holds
  this module's three rules equal to that script's);
* a field of a type a list has no comparison for.

WHERE THE DATABASE KEEPS A FIELD
================================
Every table and column name is worked out here, from the CRM's metadata, by
the rule EspoCRM itself uses (``underscore``; the link rules are in ``_hop``).
No name is ever taken from a request: a request's field name is only ever
LOOKED UP in what this module built, and a name that is not there is refused.
Every name is also held to ``[a-z][a-z0-9_]*`` before it is used.

What was proven against a real database, and what only by reading EspoCRM's
code, is in the report of task 2 and in ``tests/test_campaign_list_fields.py``.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import time
from dataclasses import dataclass, field as dc_field, replace
from typing import Any, Iterable, Optional

from core import espo
from core.crm_upsert import CONTACT_TYPE_FIELD

from . import audience
from .audience import TYPES, TYPES_BUILT, AudienceError

log = logging.getLogger("cbm_intake.campaigns.list_fields")

#: How many links a field may be away from the member's own record (LF8).
MAX_LINKS = 3

#: How many descriptions are asked of the CRM at once.
READS_AT_ONCE = 8
#: How long the descriptions are kept between requests. A field the CRM gains
#: or loses shows within this time.
KEEP_SECONDS = 600

#: The comparisons a field type takes: today's table, and the stored types
#: today's curated list never named.
FAMILY_OF_TYPE: dict[str, str] = {
    **audience.FAMILY_OF_TYPE,
    "wysiwyg": "text", "barcode": "text", "number": "text",
    "autoincrement": "number", "decimal": "number", "enumInt": "number", "enumFloat": "number",
    "urlMultiple": "multi",
}

# --- how a field is kept ----------------------------------------------------
#: One column of the record's own table.
STORE_COLUMN = "column"
#: A list of values kept as JSON text in one column (a multiple-choice field).
STORE_JSON = "json"
#: An email address or a phone number: a table of its own, joined to the
#: record through a second table.
STORE_ADDRESS = "address"
#: "Opted out" and "invalid" of an email address or a phone number: a column
#: of that same table, read on the record's primary one.
STORE_FLAG = "flag"
#: A link to one record: the ``<link>_id`` column.
STORE_LINK = "link"

_JSON_TYPES = frozenset({"multiEnum", "array", "checklist", "urlMultiple"})


@dataclass(frozen=True)
class AddressTable:
    """Where an email address or a phone number is kept."""
    table: str      # the addresses themselves
    join: str       # which record holds which address
    key: str        # the joining table's column naming the address
    value: str      # the column a comparison reads


ADDRESS_TABLES: dict[str, AddressTable] = {
    # EspoCRM compares an email address in its lower-case column and a phone
    # number as typed (Email.php and Phone.php of its field converters).
    "email": AddressTable("email_address", "entity_email_address", "email_address_id", "lower"),
    "phone": AddressTable("phone_number", "entity_phone_number", "phone_number_id", "name"),
}
#: The two companions of an email or phone field -> the address table's column.
FLAG_COLUMNS = {"IsOptedOut": "opt_out", "IsInvalid": "invalid"}

# --- what the database user is not granted ---------------------------------
# COPIES of scripts/crm_db_reader.py's rules. That script runs alone on a CRM
# server and cannot be imported there, so the rules live twice; a test fails
# when the two differ.
NEVER_TABLES = frozenset({
    "auth_token", "auth_log_record", "password_change_request", "two_factor_code", "user_data",
    "email_account", "inbound_email", "integration", "external_account", "o_auth_account",
    "o_auth_provider", "authentication_provider", "app_secret", "webhook", "unique_id",
    "portal_user",
    # The CRM's own machinery and message stores.
    "action_history_record", "app_log_record", "bpmn_flow_node", "bpmn_flowchart", "bpmn_process",
    "bpmn_signal_listener", "bpmn_user_task", "c_action_log", "c_intake_submission", "email",
    "email_filter", "email_queue_item", "export", "extension", "import", "import_error", "job",
    "lead_capture_log_record", "mass_action", "note", "notification", "preferences",
    "scheduled_job_log_record", "sms", "system_data", "webhook_event_queue_item", "webhook_queue_item",
    "workflow", "workflow_log_record",
})
SECRET_COLUMN = re.compile(
    r"(password|passwd|secret|token|api_key|private_key|salt|(^|_)hash($|_))", re.IGNORECASE)
SECRET_TABLE = re.compile(r"(^o_auth_|secret|token|password)", re.IGNORECASE)

# --- why a field is not offered -------------------------------------------
HIDDEN_WITHHELD = "withheld"          # named in the setting (LF7)
HIDDEN_NOT_STORED = "not stored"      # the CRM works it out; no column holds it
HIDDEN_IDENTIFIER = "identifier"      # an internal identifier
HIDDEN_NOT_GRANTED = "not granted"    # the database user may not read it
HIDDEN_TYPE = "type"                  # no comparison exists for its type
HIDDEN_NAME = "name"                  # a name this module will not write

_CRM_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9]*$")
_IDENT = re.compile(r"^[a-z][a-z0-9_]*$")
_IDENTIFIER_FIELD = re.compile(r"(^id$|[a-z0-9]Ids?$)")
#: Joining tables with fixed columns: the far column, per relationship name
#: (EspoCRM's EntityTeam, EntityUser and EntityCollaborator link converters).
_ENTITY_JOINS = {"entityTeam": "team_id", "entityUser": "user_id", "entityCollaborator": "user_id"}


class ListFieldError(AudienceError):
    """A field a list cannot use; the message says so in words."""


# --- EspoCRM's naming rule --------------------------------------------------

def underscore(name: str) -> Optional[str]:
    """A CRM name as the database writes it: the first letter lowered, then
    every capital as an underscore and its lower-case letter (EspoCRM's
    ``Util::toUnderScore``). ``cBMSponsorManager`` is ``c_b_m_sponsor_manager``.
    None for a name this module will not write."""
    if not isinstance(name, str) or not _CRM_NAME.match(name):
        return None
    out = re.sub(r"[A-Z]", lambda m: "_" + m.group(0).lower(), name[:1].lower() + name[1:])
    return out if _IDENT.match(out) else None


def table_of(entity: str) -> Optional[str]:
    return underscore(entity)


def readable_table(table: Optional[str]) -> bool:
    """May the database user read this table at all?"""
    return bool(table) and table not in NEVER_TABLES and not SECRET_TABLE.search(table)


def readable_column(column: Optional[str]) -> bool:
    return bool(column) and not SECRET_COLUMN.search(column)


def _lcfirst(name: str) -> str:
    return name[:1].lower() + name[1:]


def _joining_name(left: str, right: str) -> str:
    """The joining table's CRM name when the link names none: the two record
    names, first letters lowered, sorted, joined (EspoCRM's ManyMany link
    converter)."""
    a, b = sorted((_lcfirst(left), _lcfirst(right)))
    return a + b[:1].upper() + b[1:]


# --- what this module hands out --------------------------------------------

@dataclass(frozen=True)
class Field:
    """One offered field of one record, with where the database keeps it."""
    entity: str
    name: str
    label: str
    type: str                  # the CRM's field type
    family: str                # which comparisons it takes (audience.OPERATORS)
    store: str                 # STORE_*
    table: str                 # the record's own table
    column: str = ""           # STORE_COLUMN, STORE_JSON, STORE_LINK; the flag's column for STORE_FLAG
    address: str = ""          # "email" or "phone" for STORE_ADDRESS and STORE_FLAG
    target: str = ""           # the linked record, for STORE_LINK
    options: tuple[str, ...] = ()
    no_type: bool = False      # offers the "No type" choice (the Contact type field)

    def entry(self) -> dict[str, Any]:
        """The field as a page reads it."""
        out: dict[str, Any] = {
            "field": self.name, "label": self.label, "family": self.family, "type": self.type,
            "operators": [{"op": o, "label": lab} for o, lab in audience.OPERATORS[self.family]],
        }
        if self.family in ("choice", "multi"):
            out["options"] = list(self.options) + ([audience.NO_TYPE] if self.no_type else [])
            if self.no_type:
                out["noTypeLabel"] = "No type"
        if self.target:
            out["target"] = self.target
        return out


@dataclass(frozen=True)
class Hop:
    """One link from a record to another, with the columns that join them.

    ``kind``: ``belongsTo`` (the key is on this record), ``hasOne`` and
    ``hasMany`` (the key is on the linked record), ``hasChildren`` (the key and
    a column naming this record's type are on the linked record), ``manyMany``
    (a joining table holds one row per pair).
    """
    link: str
    label: str
    source: str
    target: str
    kind: str
    many: bool
    source_table: str
    target_table: str
    key: str = ""                       # belongsTo: on the source; hasOne/hasMany/hasChildren: on the target
    type_column: str = ""               # hasChildren: the target's column naming the source's record type
    mid_table: str = ""                 # manyMany
    mid_near: str = ""
    mid_far: str = ""
    mid_where: tuple[tuple[str, Any], ...] = ()   # fixed columns of the joining table (a value from the metadata)

    def entry(self) -> dict[str, Any]:
        return {"link": self.link, "label": self.label, "entity": self.target, "many": self.many}


@dataclass(frozen=True)
class Record:
    entity: str
    label: str
    table: str
    fields: dict[str, Field] = dc_field(default_factory=dict)
    links: dict[str, Hop] = dc_field(default_factory=dict)
    #: name -> why it is not offered (HIDDEN_*). Fields and links together.
    hidden: dict[str, str] = dc_field(default_factory=dict)

    def entry(self) -> dict[str, Any]:
        return {"entity": self.entity, "label": self.label,
                "fields": [f.entry() for f in self.fields.values()],
                "links": [h.entry() for h in self.links.values()]}


@dataclass(frozen=True)
class Resolved:
    """A condition's field as a saved group names it (``a.b.field``): the
    links to walk from the member's record and the field at the end."""
    type: str
    name: str
    hops: tuple[Hop, ...]
    field: Field

    @property
    def many(self) -> bool:
        """Reached through a link to many records: "at least one matches"."""
        return any(h.many for h in self.hops)

    @property
    def label(self) -> str:
        return " → ".join([*(h.label for h in self.hops), self.field.label])

    def entry(self) -> dict[str, Any]:
        """Shaped as ``audience.catalogue`` shapes a field, so that the words
        made from it (``describe_group``) read the same."""
        return {**self.field.entry(), "field": self.name, "label": self.label,
                "leaf": self.field.name, "leafEntity": self.field.entity, "many": self.many,
                "hops": [{"link": h.link, "from": h.source, "to": h.target, "kind": h.kind} for h in self.hops]}


# --- a list's columns (task 5; LF1, LF8, LF10) -------------------------------
# A column's KEY is what the list stores: one of STANDARD, or an added field as
# "<kind>:<field>" ("lead:industry", "contact:account.cIndustrySector"). Its ID
# is what the page and its requests use. Both are only ever looked up here.

#: How many columns one list may have.
MAX_COLUMNS = 40
NAME_COLUMN = "name"
BROUGHT_IN = "broughtInBy"
#: The reach columns, each with its letter in a member's stored reach.
REACH_COLUMNS = {"reachEmail": "e", "reachText": "t", "reachPostcard": "p"}
#: The columns the application answers itself; no query reads them.
APP_COLUMNS = frozenset({"type", BROUGHT_IN, *REACH_COLUMNS})

#: The standard set, in its order: key -> (heading, family, how it is shown).
#: The headings are the members page's (rulings 129 and 139).
STANDARD: dict[str, tuple[str, str, str]] = {
    NAME_COLUMN: ("Name", "text", "text"),
    "company": ("Company", "text", "text"),
    "type": ("Type", "choice", "text"),
    "status": ("Status", "choice", "text"),
    "email": ("Email address", "text", "text"),
    "phone": ("Phone", "text", "text"),
    "city": ("City", "text", "text"),
    "reachEmail": ("Email", "reach", "reach"),
    "reachText": ("Text", "reach", "reach"),
    "reachPostcard": ("Post", "reach", "reach"),
    BROUGHT_IN: ("Brought in by", "group", "text"),
    "activity": ("Last changed", "date", "datetime"),
}
#: The standard columns' fields are today's (``audience.DETAIL_FIELDS``); the
#: CRM's API names a linked record "accountName", the catalogue "account".
_STANDARD_FIELDS = {kind: {column: {"accountName": "account"}.get(name, name) for column, name in fields.items()}
                    for kind, fields in audience.DETAIL_FIELDS.items()}
_FORMAT_OF_TYPE = {"date": "date", "datetime": "datetime", "datetimeOptional": "datetime", "bool": "bool",
                   "currency": "money", "text": "long", "wysiwyg": "html"}


@dataclass(frozen=True)
class Part:
    """Where one kind of member keeps a column's value: the links to walk
    (each to one record), then a stored field, or a record's name."""
    hops: tuple[Hop, ...] = ()
    field: Optional[Field] = None
    #: A record's name: the first of these that is not blank, each made of the
    #: database's columns joined by a space. For a link field these belong to
    #: the record at the end of ``target``.
    names: tuple[tuple[str, ...], ...] = ()
    target: Optional[Hop] = None


@dataclass(frozen=True)
class Column:
    key: str
    id: str
    label: str
    family: str                # audience.OPERATORS' families, "reach", "group"
    format: str                # how a value is shown: text, long, html, bool, number, plain, money, date, datetime, reach
    parts: dict[str, Part] = dc_field(default_factory=dict)
    options: tuple[str, ...] = ()

    @property
    def app(self) -> bool:
        return self.key in APP_COLUMNS

    def entry(self) -> dict[str, Any]:
        """The column as a page reads it."""
        return {"key": self.key, "id": self.id, "label": self.label, "family": self.family, "format": self.format,
                "options": list(self.options), "standard": self.key in STANDARD}


def standard_keys(*, dynamic: bool) -> list[str]:
    """The set a list starts with; Brought in by is a dynamic list's only."""
    return [k for k in STANDARD if dynamic or k != BROUGHT_IN]


def column_id(key: str) -> str:
    """A short name for a column that is safe in a request and in a member's
    remembered widths, and stays the same when the order changes."""
    return key if key in STANDARD else "f" + hashlib.sha256(key.encode()).hexdigest()[:10]


# --- the setting "Campaign list withheld fields" (LF7) ----------------------

def parse_withheld(text: str) -> dict[str, list[str]]:
    """``lead: notes; contact: description, account.cPrivate`` -> per kind of
    member. The same form as "Campaign list fields"."""
    return audience.parse_field_setting(text or "")


# --- the descriptions kept between requests ---------------------------------

class _Kept:
    """One CRM's descriptions of its records and its words for them, as read
    under the organisation-wide key. Field descriptions only: no record, no
    person, nothing a setting decides (a withheld field is worked out per
    request, so naming one takes effect at once)."""

    def __init__(self) -> None:
        self.read_at = time.monotonic()
        self.defs: dict[str, dict[str, Any]] = {}
        self.words: Optional[dict[str, Any]] = None


_kept: dict[str, _Kept] = {}      # the CRM's address -> what it said


def forget_kept() -> None:
    """Read every description again at the next request."""
    _kept.clear()


def _kept_for(client: Any) -> _Kept:
    """What is kept for this client's CRM, or a fresh one of the caller's own.

    Shared only where the CRM client itself keeps descriptions between
    requests (``core.espo``: the web process and the worker; a script reads
    the CRM exactly) and only under an API key: a person's own sign-in may be
    told less, and must neither fill nor read what others use."""
    base, headers = getattr(client, "_base", ""), getattr(client, "_headers", None) or {}
    ttl = espo._metadata_ttl()
    if not base or "X-Api-Key" not in headers or ttl <= 0:
        return _Kept()
    kept = _kept.get(base)
    if kept is None or time.monotonic() - kept.read_at >= max(ttl, KEEP_SECONDS):
        kept = _kept[base] = _Kept()
    return kept


class _Described:
    """The CRM client as ``audience._curated_catalogue`` uses it, with the
    descriptions and the words answered from a ``Catalogue``. Records are
    still read from the CRM. (The CRM answers every record's words whatever
    record is asked for, so one reading of them answers each.)"""

    def __init__(self, catalogue: "Catalogue"):
        self._catalogue = catalogue
        self.list = catalogue._client.list

    async def metadata(self, key: str) -> Any:
        _defs, entity, part = key.split(".")
        return (await self._catalogue._defs(entity)).get(part)

    async def i18n(self, _scope: str) -> dict[str, Any]:
        await self._catalogue._labels("Global")
        return self._catalogue._words or {}


# --- reading the CRM's description ------------------------------------------

class Catalogue:
    """One reading of the CRM's description of its records, shared by every
    lookup of one request. Build one, use it, drop it. The descriptions
    themselves are read together, ``READS_AT_ONCE`` at a time, and kept for
    ``KEEP_SECONDS`` (``_kept_for``); a description that could not be read is
    kept for this request only, so the next one asks again."""

    def __init__(self, client: Any, settings: Any = None):
        self._client = client
        self._settings = settings
        self._kept = _kept_for(client)
        self._unread: dict[str, dict[str, Any]] = {}      # could not be read; this request only
        self._words: Optional[dict[str, Any]] = None
        self._warmed = False
        self._records: dict[str, Optional[Record]] = {}
        self._withheld: Optional[frozenset[tuple[str, str]]] = None

    # -- raw metadata -----------------------------------------------------

    async def _defs(self, entity: str) -> dict[str, Any]:
        """The CRM's whole description of one record, read once."""
        for known in (self._kept.defs, self._unread):
            if entity in known:
                return known[entity]
        if not _CRM_NAME.match(str(entity)):
            return {}
        try:
            defs = await self._client.metadata(f"entityDefs.{entity}")
        except Exception:  # noqa: BLE001 — an unreadable record is simply not offered
            return self._unread.setdefault(entity, {})
        self._kept.defs[entity] = defs if isinstance(defs, dict) else {}
        return self._kept.defs[entity]

    async def _warm(self) -> None:
        """Read together what the lookups below would ask for one by one:
        the five kinds' records, then the records those link to, and so on as
        far as a field may be, and one step more (a link is offered only when
        the record at its end can be read)."""
        if self._warmed:
            return
        self._warmed = True
        gate = asyncio.Semaphore(READS_AT_ONCE)

        async def read(what: Any, *args: Any) -> None:
            async with gate:
                await what(*args)

        reading = [read(self._labels, "Global")]
        level = [TYPES[t]["entity"] for t in TYPES]
        seen = set(level)
        for _step in range(MAX_LINKS + 2):
            await asyncio.gather(*reading, *(read(self._defs, entity) for entity in level))
            reading, following = [], []
            for entity in level:
                for link in (await self.raw_links(entity)).values():
                    target = link.get("entity") if isinstance(link, dict) and not link.get("disabled") else None
                    if isinstance(target, str) and target not in seen and readable_table(table_of(target)):
                        seen.add(target)
                        following.append(target)
            level = following

    async def described(self) -> _Described:
        """This reading, for the code that makes the short field list."""
        await self._warm()
        return _Described(self)

    async def raw_fields(self, entity: str) -> dict[str, Any]:
        fields = (await self._defs(entity)).get("fields")
        return fields if isinstance(fields, dict) else {}

    async def raw_links(self, entity: str) -> dict[str, Any]:
        links = (await self._defs(entity)).get("links")
        return links if isinstance(links, dict) else {}

    async def kept_as_rows(self, entity: str) -> bool:
        """Is the record kept as one row a record, with the CRM's deleted
        mark? A few of the CRM's own records are not (a user's preferences are
        one block of text; a currency has no deleted mark), and a list cannot
        read them."""
        defs = await self._defs(entity)
        return bool(defs.get("fields")) and not defs.get("noDeletedAttribute") and not defs.get("modifierClassName")

    async def _labels(self, entity: str) -> dict[str, Any]:
        """The CRM's words for one record: ``{"fields": {...}, "links": {...}}``.
        The CRM answers every record's words in one reply whatever is asked
        for, so one read serves them all."""
        if self._words is None:
            self._words = self._kept.words
        if self._words is None:
            i18n = getattr(self._client, "i18n", None)
            data: Any = None
            if i18n:
                try:
                    data = await i18n("Global")
                except Exception:  # noqa: BLE001 — labels made from the names, this request only
                    data = None
            self._words = data if isinstance(data, dict) else {}
            self._kept.words = self._words or None
        words = self._words.get(entity)
        return words if isinstance(words, dict) else {}

    async def _record_label(self, entity: str) -> str:
        names = (await self._labels("Global")).get("scopeNames")
        label = names.get(entity) if isinstance(names, dict) else None
        return audience.label_text(label) if label else audience._humanize(entity)

    async def _label(self, entity: str, name: str, *, link: bool = False) -> str:
        words = await self._labels(entity)
        for part in (("links", "fields") if link else ("fields",)):
            found = words.get(part)
            if isinstance(found, dict) and found.get(name):
                return audience.label_text(found[name])
        return audience._humanize(name)

    # -- the withheld fields ----------------------------------------------

    async def locate(self, entity: str, name: str) -> Optional[tuple[str, str]]:
        """A setting's field name, possibly through links, as the record and
        the field (or link) it names; None when the CRM has no such thing.
        This follows the CRM's description only: it applies no rule about
        what is offered, because a setting may name a field that is not."""
        parts = [p for p in str(name or "").split(".")]
        if not parts or any(not _CRM_NAME.match(p) for p in parts):
            return None
        current = entity
        for link in parts[:-1]:
            target = ((await self.raw_links(current)).get(link) or {}).get("entity")
            if not isinstance(target, str) or not _CRM_NAME.match(target):
                return None
            current = target
        leaf = parts[-1]
        if leaf in await self.raw_fields(current) or leaf in await self.raw_links(current):
            return current, leaf
        return None

    async def withheld(self) -> frozenset[tuple[str, str]]:
        """(record, field) for every field the setting names. A name the CRM
        does not have withholds nothing; System Settings refuses it on Save."""
        if self._withheld is None:
            found: set[tuple[str, str]] = set()
            text = getattr(self._settings, "campaign_list_withheld_fields", "") or ""
            for kind, names in parse_withheld(text).items():
                if kind not in TYPES:
                    continue
                for name in names:
                    place = await self.locate(TYPES[kind]["entity"], name)
                    if place:
                        found.add(place)
                    else:
                        log.warning("list fields: the withheld field %s: %s is not in the CRM", kind, name)
            self._withheld = frozenset(found)
        return self._withheld

    # -- one record -----------------------------------------------------------

    async def record(self, entity: str) -> Optional[Record]:
        """What a list may use of one record, or None when the record itself
        cannot be read (the CRM does not describe it, or the database user is
        not granted its table)."""
        if entity in self._records:
            return self._records[entity]
        self._records[entity] = None   # a record that links to itself, mid-build
        table = table_of(entity) if isinstance(entity, str) else None
        raw = await self.raw_fields(entity) if table else {}
        if not table or not raw or not readable_table(table) or not await self.kept_as_rows(entity):
            return None
        withheld = await self.withheld()
        raw_links = await self.raw_links(entity)
        fields: dict[str, Field] = {}
        links: dict[str, Hop] = {}
        hidden: dict[str, str] = {}
        for name, d in raw.items():
            if not isinstance(d, dict):
                continue
            made = await self._field(entity, table, name, d, raw, raw_links)
            if isinstance(made, Field) and (entity, name) in withheld:
                made = HIDDEN_WITHHELD
            if isinstance(made, Field):
                fields[name] = made
            else:
                hidden[name] = made
        for name, d in raw_links.items():
            if not isinstance(d, dict):
                continue
            if (entity, name) in withheld:
                hidden[name] = HIDDEN_WITHHELD
                continue
            hop = await self._hop(entity, table, name, d)
            if hop is not None:
                links[name] = hop
        await self._name_twins(links, raw_links)
        rec = Record(entity=entity, label=await self._record_label(entity), table=table,
                     fields=fields, links=links, hidden=hidden)
        self._records[entity] = rec
        return rec

    async def _name_twins(self, links: dict[str, Hop], raw_links: dict[str, Any]) -> None:
        """Links of one record with one label and one record at their end (a
        company's two to Partner Profile, #180) say which is which: what this
        record is called at the far end, else one or several, else the link's name."""
        groups: dict[tuple[str, str], list[str]] = {}
        for name, hop in links.items():
            groups.setdefault((hop.label.casefold(), hop.target), []).append(name)
        for names in (g for g in groups.values() if len(g) > 1):
            far = []
            for name in names:
                back = raw_links[name].get("foreign")
                known = isinstance(back, str) and back in await self.raw_links(links[name].target)
                far.append("as " + await self._label(links[name].target, back, link=True) if known else "")
            ways = (far, ["several" if links[n].many else "one" for n in names], [audience._humanize(n) for n in names])
            marks = next((w for w in ways if all(w) and len({x.casefold() for x in w}) == len(w)), ways[-1])
            for name, mark in zip(names, marks):
                links[name] = replace(links[name], label=f"{links[name].label} ({mark})")

    async def _options(self, d: dict[str, Any]) -> tuple[str, ...]:
        options = d.get("options")
        ref = d.get("optionsReference")
        if not options and isinstance(ref, str) and ref.count(".") == 1:
            other, name = ref.split(".")
            options = ((await self.raw_fields(other)).get(name) or {}).get("options")
        return tuple(str(o) for o in (options or []) if o not in (None, ""))

    async def _field(self, entity: str, table: str, name: str, d: dict[str, Any],
                     raw: dict[str, Any], raw_links: dict[str, Any]) -> Any:
        """The field as offered, or the reason (HIDDEN_*) it is not."""
        ftype = str(d.get("type") or "varchar")
        column = underscore(name)
        if column is None:
            return HIDDEN_NAME
        if d.get("disabled"):
            return HIDDEN_NOT_STORED
        label = await self._label(entity, name)
        # "Opted out" and "invalid" of an email address or phone number: not
        # a column of the record, and still stored (with the address).
        for suffix, flag in FLAG_COLUMNS.items():
            base = name[: -len(suffix)] if name.endswith(suffix) else ""
            kind = str((raw.get(base) or {}).get("type") or "") if base else ""
            if ftype == "bool" and kind in ADDRESS_TABLES:
                return Field(entity, name, label, ftype, "bool", STORE_FLAG, table, column=flag, address=kind)
        if ftype in ADDRESS_TABLES and not d.get("utility"):
            # An email address or phone number is never a column of the
            # record, and a custom one says so itself ("notStorable"); it is
            # stored all the same, in the address tables.
            return Field(entity, name, label, ftype, FAMILY_OF_TYPE[ftype], STORE_ADDRESS, table, address=ftype)
        if d.get("notStorable") or d.get("utility"):
            return HIDDEN_NOT_STORED
        if _IDENTIFIER_FIELD.search(name):
            return HIDDEN_IDENTIFIER
        family = FAMILY_OF_TYPE.get(ftype)
        if not family:
            return HIDDEN_TYPE
        if ftype == "link":
            ld = raw_links.get(name)
            target = ld.get("entity") if isinstance(ld, dict) else None
            key = underscore(name + "Id")
            if not isinstance(ld, dict) or ld.get("type") != "belongsTo" or not isinstance(target, str) \
                    or not _CRM_NAME.match(target) or key is None:
                return HIDDEN_NOT_STORED
            if not readable_column(key):
                return HIDDEN_NOT_GRANTED
            return Field(entity, name, label, ftype, family, STORE_LINK, table, column=key, target=target)
        if not readable_column(column):
            return HIDDEN_NOT_GRANTED
        store = STORE_JSON if ftype in _JSON_TYPES else STORE_COLUMN
        options = await self._options(d) if family in ("choice", "multi") else ()
        return Field(entity, name, label, ftype, family, store, table, column=column, options=options,
                     no_type=(entity == TYPES["contact"]["entity"] and name == CONTACT_TYPE_FIELD))

    async def _hop(self, entity: str, table: str, name: str, d: dict[str, Any]) -> Optional[Hop]:
        """A link as the columns that join the two records, by the rule of
        EspoCRM's link converters; None for a link a list cannot follow."""
        kind = d.get("type")
        target = d.get("entity")
        foreign = d.get("foreign")
        if d.get("disabled") or not isinstance(target, str) or not _CRM_NAME.match(name) \
                or not _CRM_NAME.match(target):
            return None
        target_table = table_of(target)
        if not readable_table(target_table) or not await self.kept_as_rows(target):
            return None
        label = await self._label(entity, name, link=True)
        base = dict(link=name, label=label, source=entity, target=target,
                    source_table=table, target_table=target_table)
        relation = d.get("relationName")

        def far_key(attribute: Any) -> Optional[str]:
            key = underscore(attribute) if isinstance(attribute, str) else None
            return key if readable_column(key) else None

        if kind == "belongsTo":
            key = far_key(name + "Id")
            return Hop(kind="belongsTo", many=False, key=key, **base) if key else None
        if kind in ("hasOne", "hasMany") and isinstance(relation, str) and _lcfirst(relation) in _ENTITY_JOINS:
            mid = underscore(_lcfirst(relation))
            if not readable_table(mid):
                return None
            return Hop(kind="manyMany", many=True, mid_table=mid, mid_near="entity_id",
                       mid_far=_ENTITY_JOINS[_lcfirst(relation)], mid_where=(("entity_type", entity),), **base)
        if kind == "hasOne":
            key = far_key(foreign + "Id") if isinstance(foreign, str) else None
            return Hop(kind="hasOne", many=False, key=key, **base) if key else None
        if kind == "hasChildren":
            key = far_key(foreign + "Id") if isinstance(foreign, str) else None
            type_column = far_key(foreign + "Type") if isinstance(foreign, str) else None
            if not key or not type_column:
                return None
            return Hop(kind="hasChildren", many=True, key=key, type_column=type_column, **base)
        if kind != "hasMany":
            return None            # a link to a record of any type, and anything unknown
        fd = (await self.raw_links(target)).get(foreign) if isinstance(foreign, str) else None
        fd = fd if isinstance(fd, dict) else {}
        if fd.get("type") != "hasMany":
            if relation or not isinstance(foreign, str):
                return None        # EspoCRM itself drops such a link
            key = far_key(foreign + "Id")
            return Hop(kind="hasMany", many=True, key=key, **base) if key else None
        # Many to many: a joining table.
        relation = relation or fd.get("relationName")
        relation = _lcfirst(relation) if isinstance(relation, str) and relation else _joining_name(entity, target)
        mid = underscore(relation)
        keys = d.get("midKeys")
        if isinstance(keys, list) and len(keys) == 2 and all(isinstance(k, str) for k in keys):
            near, far = keys
        else:
            near, far = _lcfirst(entity) + "Id", _lcfirst(target) + "Id"
            if near == far:
                near, far = ("leftId", "rightId") if name > str(foreign) else ("rightId", "leftId")
        near, far = far_key(near), far_key(far)
        where: list[tuple[str, Any]] = []
        for side in (d.get("conditions"), fd.get("conditions")):
            for attribute, value in (side.items() if isinstance(side, dict) else ()):
                column = far_key(attribute)
                if column is None or not isinstance(value, (str, int, bool)):
                    return None
                if column not in dict(where):
                    where.append((column, value))
        if not readable_table(mid) or not near or not far:
            return None
        return Hop(kind="manyMany", many=True, mid_table=mid, mid_near=near, mid_far=far,
                   mid_where=tuple(where), **base)

    # -- a condition's field --------------------------------------------------

    async def resolve(self, kind: str, name: str) -> Resolved:
        """The field a condition names, or ``ListFieldError`` in words. The
        name is only looked up: nothing of it is ever written into a query."""
        if kind not in TYPES:
            raise ListFieldError("Choose what the group selects (leads, contacts, clients, partners or funders).")
        noun = TYPES[kind]["label"].lower()
        refused = ListFieldError(f"The field {str(name)[:80]!r} is not offered for {noun} — edit or remove the condition.")
        parts = str(name or "").split(".")
        if len(parts) - 1 > MAX_LINKS:
            raise ListFieldError(f"A field may be at most {MAX_LINKS} links away from the {TYPES[kind]['one'].lower()}.")
        await self._warm()
        rec = await self.record(TYPES[kind]["entity"])
        hops: list[Hop] = []
        for link in parts[:-1]:
            hop = rec.links.get(link) if rec else None
            if hop is None:
                raise refused
            hops.append(hop)
            rec = await self.record(hop.target)
        found = rec.fields.get(parts[-1]) if rec else None
        if found is None:
            raise refused
        return Resolved(type=kind, name=".".join(parts), hops=tuple(hops), field=found)

    # -- a list's columns -------------------------------------------------------

    async def _name_columns(self, entity: str) -> tuple[str, ...]:
        """The database's columns that make a record's name; empty when the
        record has no name a query can read. A person's name is not stored:
        the CRM joins the first and the last name."""
        raw = await self.raw_fields(entity)
        d = raw.get("name")
        if not isinstance(d, dict) or d.get("disabled"):
            return ()
        if d.get("type") == "personName":
            return tuple(c for n, c in (("firstName", "first_name"), ("lastName", "last_name")) if n in raw)
        return () if d.get("notStorable") else ("name",)

    async def _name_part(self, kind: str) -> Optional[Part]:
        """The member's own name, as every list screen shows it: a lead's
        business name first. The name is shown whatever is withheld."""
        entity = TYPES[kind]["entity"]
        names = [("business_name",)] if kind == "lead" and "businessName" in await self.raw_fields(entity) else []
        own = await self._name_columns(entity)
        names += [own] if own else []
        return Part(names=tuple(names)) if names and await self.record(entity) else None

    async def column_part(self, kind: str, name: str) -> tuple[Resolved, Part]:
        """A field as a column, or ``ListFieldError`` in words. It is looked
        up as a condition's field is, so a withheld one is refused alike."""
        found = await self.resolve(kind, name)
        if found.many:
            raise ListFieldError(f"{found.label} is reached through a link to many records, so it cannot be a column.")
        if not found.field.target:
            return found, Part(hops=found.hops, field=found.field)
        target = found.field.target
        rec = await self.record(found.field.entity)
        hop = rec.links.get(found.field.name) if rec else None
        names = await self._name_columns(target)
        if hop is None or not names or (target, "name") in await self.withheld():
            raise ListFieldError(f"{found.label} cannot be a column: the names of its records cannot be read.")
        return found, Part(hops=found.hops, field=found.field, names=(names,), target=hop)

    async def _standard(self, key: str) -> Optional[Column]:
        """A standard column, over the kinds whose field is offered; None
        when it reads the CRM and every field of it is withheld."""
        label, family, shown = STANDARD[key]
        parts: dict[str, Part] = {}
        options: list[str] = []
        if key == NAME_COLUMN:
            for kind in TYPES:
                part = await self._name_part(kind)
                if part:
                    parts[kind] = part
        elif key not in APP_COLUMNS:
            for kind, fields in _STANDARD_FIELDS.items():
                try:
                    found, parts[kind] = await self.column_part(kind, fields[key])
                except ListFieldError:
                    continue
                options += found.field.options if family == "choice" else ()
            if not parts:
                return None
        return Column(key, key, label, family, shown, parts, tuple(dict.fromkeys(options)))

    async def columns(self, keys: Optional[Iterable[str]], *, dynamic: bool) -> tuple[list[Column], list[str]]:
        """A list's columns in order, and the stored keys that are no longer
        offered (withheld since, or gone from the CRM). ``None``: the standard
        set. The name is always there, and first (UI-37 pins it)."""
        await self._warm()
        wanted = list(dict.fromkeys(keys)) if keys is not None else standard_keys(dynamic=dynamic)
        out: list[Column] = []
        gone: list[str] = []
        added: list[tuple[int, Resolved]] = []
        for key in [NAME_COLUMN, *(k for k in wanted if k != NAME_COLUMN)]:
            if key in STANDARD:
                column = await self._standard(key) if dynamic or key != BROUGHT_IN else None
                if column:
                    out.append(column)
                elif key != BROUGHT_IN and keys is not None:
                    gone.append(key)
                continue
            kind, _, name = str(key).partition(":")
            try:
                found, part = await self.column_part(kind, name)
            except ListFieldError:
                gone.append(key)
                continue
            f = found.field
            shown = _FORMAT_OF_TYPE.get(f.type) or ("number" if f.family == "number" else "text")
            if shown == "number" and (await self.raw_fields(f.entity))[f.name].get("disableFormatting"):
                shown = "plain"          # a year or a code: the CRM shows it with no comma
            added.append((len(out), found))
            out.append(Column(key, column_id(key), f.label, f.family, shown, {kind: part}, f.options))
        self._tell_apart(out, added)
        return out, gone

    @staticmethod
    def _tell_apart(columns: list[Column], added: list[tuple[int, Resolved]]) -> None:
        """Headings: a field's own label; where it was reached through a link,
        with that link; and with its kind of member where two would read alike."""
        for i, found in added:
            if found.hops:
                columns[i] = replace(columns[i], label=f"{found.field.label} ({' → '.join(h.label for h in found.hops)})")
        seen: dict[str, int] = {}
        for column in columns:
            seen[column.label.casefold()] = seen.get(column.label.casefold(), 0) + 1
        for i, found in added:
            if seen[columns[i].label.casefold()] > 1:
                road = " → ".join([TYPES[found.type]["one"], *(h.label for h in found.hops)])
                columns[i] = replace(columns[i], label=f"{found.field.label} ({road})")

    async def not_columns(self, entities: Iterable[str]) -> list[str]:
        """``<record>.<field>`` for each offered field that can be a
        condition and not a column: a link whose records' names cannot be read."""
        out: list[str] = []
        withheld = await self.withheld()
        for entity in entities:
            rec = await self.record(entity)
            for f in (rec.fields.values() if rec else ()):
                if f.target and (f.name not in rec.links or (f.target, "name") in withheld
                                 or not await self._name_columns(f.target)):
                    out.append(f"{entity}.{f.name}")
        return out

    # -- the whole catalogue --------------------------------------------------

    async def describe(self, types: Iterable[str] = TYPES_BUILT) -> dict[str, Any]:
        """Everything a list may use, for a page: each kind of member with its
        record, and every record within ``MAX_LINKS`` links, each once, with
        its fields and its links. A page walks from a kind's record along the
        links, so a record reached by many roads is still sent once."""
        await self._warm()
        types = [t for t in types if t in TYPES]
        records: dict[str, Any] = {}
        frontier = []
        for t in types:
            entity = TYPES[t]["entity"]
            if entity not in frontier:
                frontier.append(entity)
        for _depth in range(MAX_LINKS + 1):
            following: list[str] = []
            for entity in frontier:
                if entity in records:
                    continue
                rec = await self.record(entity)
                if rec is None:
                    continue
                records[entity] = rec.entry()
                following.extend(h.target for h in rec.links.values())
            frontier = [e for e in dict.fromkeys(following) if e not in records]
        # A link is shown only when the record at its end is here.
        for entry in records.values():
            entry["links"] = [ln for ln in entry["links"] if ln["entity"] in records]
        return {
            "maxLinks": MAX_LINKS,
            "types": {t: {"label": TYPES[t]["label"], "entity": TYPES[t]["entity"],
                          "available": TYPES[t]["entity"] in records} for t in types},
            "records": records,
        }


async def catalogue(client: Any, settings: Any = None, *, types: Iterable[str] = TYPES_BUILT) -> dict[str, Any]:
    """The catalogue of fields a list may use (``Catalogue.describe``)."""
    return await Catalogue(client, settings).describe(types)


async def check_withheld(client: Any, text: str) -> list[str]:
    """What is wrong with a value of "Campaign list withheld fields", in
    words; empty when every name is a field of the CRM. Read-only."""
    problems: list[str] = []
    cat = Catalogue(client)
    for kind, names in parse_withheld(text).items():
        if kind not in TYPES:
            problems.append(f"unknown record type {kind} — use {' or '.join(TYPES)}")
            continue
        for name in names:
            if await cat.locate(TYPES[kind]["entity"], name) is None:
                problems.append(f"{kind}: {name} is not a field in the CRM (or a link on its path is not a link)")
    return problems
