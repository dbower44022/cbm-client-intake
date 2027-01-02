"""The Workspace Directory engine — one implementation for all three kinds.

Grids are ACL-scoped (every read runs as the signed-in user), server-side
searched + filtered + paginated. Columns and the detail-view arrangement are
read LIVE from the CRM's own layouts so they match the CRM. Editing reuses the
metadata-driven whitelist/gate from :mod:`sessions.details` (only records the
user owns; only editable scalar fields; drifted enum values dropped).
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Any, Optional, Protocol

from core import contact_detail_lists as detail_lists, grid_filters, long_lists, member_kinds, photo_metadata
from core.espo import EspoError
from sessions.details import (
    _acl_edit_levels,
    _editable_for,
    _field_spec,
    _label,
)

from .config import DirectoryConfig

log = logging.getLogger("cbm_intake.directory")

_PAGE = 50


class DirectoryError(Exception):
    """A user-facing, non-CRM directory error."""


class DirClient(Protocol):
    """The slice of ``EspoClient`` this module needs (eases test mocking)."""

    async def get(self, entity: str, record_id: str, select: str | None = ...) -> dict[str, Any]: ...
    async def list(self, entity: str, **kwargs: Any) -> dict[str, Any]: ...
    async def update(self, entity: str, record_id: str, payload: dict[str, Any]) -> dict[str, Any]: ...
    async def metadata(self, key: str) -> Any: ...
    async def layout(self, entity: str, name: str = ...) -> Any: ...
    async def i18n(self, scope: str) -> dict[str, Any]: ...
    async def app_user(self) -> dict[str, Any]: ...
    async def download_attachment(self, attachment_id: str) -> tuple[bytes, str]: ...


# EspoCRM field type -> how the frontend renders the cell / value.
_CELL_TYPE = {
    "varchar": "text", "text": "longtext", "url": "url",
    "email": "email", "phone": "phone",
    "enum": "text", "multiEnum": "array", "array": "array", "checklist": "array",
    "bool": "bool", "int": "int", "float": "int",
    "currency": "currency", "currencyConverted": "currency",
    "date": "date", "datetime": "datetime", "datetimeOptional": "datetime",
    "wysiwyg": "html",
    # A composite postal address (shippingAddress / billingAddress): stored as
    # five sub-fields (<name>Street/City/State/PostalCode/Country), so it reads
    # empty as a single attribute. _detail_panels composes it for display and
    # expands it into editable sub-fields.
    "address": "address",
}
# The sub-field suffixes of an EspoCRM address field, and their editor labels.
_ADDRESS_PARTS = (
    ("Street", "Street"), ("City", "City"), ("State", "State"),
    ("PostalCode", "ZIP / Postal code"), ("Country", "Country"),
)
# The assignment/ownership fields read so the edit gate can check ownership.
_OWNER_FIELDS = ("assignedUserId", "assignedUsersIds")
#: Fields a directory never shows, lists or searches, wherever the CRM's own
#: layouts place them: a mentor's Client Preferences are written for the
#: Client Administration team alone (Doug's ruling 12-13-26, F3). Client
#: Administration's mentor pop-up reads through :func:`detail` with
#: ``staff=True`` and is the one caller that sees them.
STAFF_ONLY_FIELDS: dict[str, frozenset[str]] = {
    "CMentorProfile": frozenset({"clientPreferences"}),
}


def _staff_only(entity: str) -> frozenset[str]:
    return STAFF_ONLY_FIELDS.get(entity, frozenset())


class _Meta:
    """Per-request cache of an entity's field metadata, i18n labels, and its
    list/detail layouts — each fetched at most once."""

    def __init__(self, client: DirClient, entity: str) -> None:
        self._client = client
        self._entity = entity
        self._fields: Optional[dict[str, Any]] = None
        self._labels: Optional[dict[str, str]] = None
        self._layouts: dict[str, Any] = {}

    async def fields(self) -> dict[str, Any]:
        if self._fields is None:
            self._fields = await self._client.metadata(
                f"entityDefs.{self._entity}.fields"
            )
        return self._fields

    async def labels(self) -> dict[str, str]:
        if self._labels is None:
            try:
                data = await self._client.i18n(self._entity)
            except EspoError:
                data = {}
            fields = (data.get(self._entity) or {}).get("fields") or {}
            self._labels = {k: v for k, v in fields.items() if isinstance(v, str) and v}
        return self._labels

    async def layout(self, name: str) -> Any:
        if name not in self._layouts:
            self._layouts[name] = await self._client.layout(self._entity, name)
        return self._layouts[name]

    async def label(self, name: str) -> str:
        return (await self.labels()).get(name) or _label(name)

    async def cell_type(self, name: str) -> str:
        fdef = (await self.fields()).get(name) or {}
        ctype = _CELL_TYPE.get(fdef.get("type", "varchar"), "text")
        # Product rule: an email/phone is always a compose/tel link, even when
        # the CRM stores it as a plain varchar (e.g. CMentorProfile.cbmEmail).
        if ctype == "text":
            low = name.lower()
            if "email" in low:
                return "email"
            if "phone" in low:
                return "phone"
        return ctype


def _compose_address(rec: dict[str, Any], name: str) -> str:
    """A postal address as display lines from its sub-fields:
    street / "City, ST 12345" / country."""
    lines: list[str] = []
    street = rec.get(name + "Street")
    if street:
        lines.append(str(street))
    region = " ".join(
        str(rec[name + k]) for k in ("State", "PostalCode") if rec.get(name + k)
    )
    city_line = ", ".join(p for p in [rec.get(name + "City"), region] if p)
    if city_line:
        lines.append(city_line)
    if rec.get(name + "Country"):
        lines.append(str(rec[name + "Country"]))
    return "\n".join(lines)


def _address_field(
    name: str, label: str, rec: dict[str, Any], editable: bool
) -> dict[str, Any]:
    """A composite-address field for a detail panel: a composed value for the
    view + the editable sub-fields (Street/City/State/ZIP/Country) for edit
    mode. ``prefix`` (Shipping / Billing) disambiguates the sub-field labels."""
    prefix = label.replace("Address", "").strip() or label
    sub = [
        {"key": name + suffix, "label": f"{prefix} {part_label}", "type": "text",
         "value": rec.get(name + suffix), "editable": editable, "options": None,
         "phone": False}
        for suffix, part_label in _ADDRESS_PARTS
    ]
    return {
        "key": name, "label": label, "type": "address",
        "value": _compose_address(rec, name),
        "editable": editable, "options": None, "phone": False,
        "subFields": sub if editable else [],
    }


def _read_cell(rec: dict[str, Any], name: str) -> Any:
    """A layout field's display value from a record. Link/relate fields come back
    under ``<name>Name`` (e.g. ``account`` -> ``accountName``); fall back through
    that then ``<name>Id``."""
    if name in rec and rec[name] is not None:
        return rec[name]
    for suffix in ("Name", "Id"):
        alt = name + suffix
        if rec.get(alt) is not None:
            return rec.get(alt)
    return rec.get(name)


async def _select(meta: _Meta, cfg: DirectoryConfig, extra: tuple[str, ...] = ()) -> str:
    """A select string covering the list-layout fields (+ id/name + ownership).
    Unknown select attrs are ignored by EspoCRM (verified — a bad select returns
    200), so link-field names and the ``Name`` variants are safe to include."""
    layout = await meta.layout("list")
    names = ["id", "name"]
    for item in layout:
        n = item.get("name")
        if n and n not in _staff_only(cfg.entity):
            names.append(n)
            names.append(n + "Name")  # link fields expose <name>Name
    names.extend(_OWNER_FIELDS)
    names.extend(extra)
    return ",".join(dict.fromkeys(names))


async def columns(client: DirClient, cfg: DirectoryConfig) -> list[dict[str, Any]]:
    """The grid columns, straight from the CRM's list layout."""
    meta = _Meta(client, cfg.entity)
    layout = await meta.layout("list")
    cols: list[dict[str, Any]] = []
    for item in layout:
        name = item.get("name")
        if not name or name in _staff_only(cfg.entity):
            continue
        cols.append({
            "key": name,
            "label": await meta.label(name),
            "type": await meta.cell_type(name),
            "link": bool(item.get("link")),
            "sortable": not item.get("notSortable"),
        })
    return cols


async def filters(client: DirClient, cfg: DirectoryConfig) -> list[dict[str, Any]]:
    """The grid's filter definitions, declared by the page to the shared
    filter panel (UI-31): each configured filter field resolved to enum
    options / bool from live metadata. A field that isn't a filterable type is
    dropped, and so is one named in :data:`STAFF_ONLY_FIELDS`."""
    if not cfg.filters:
        return []
    meta = _Meta(client, cfg.entity)
    fields = await meta.fields()
    all_labels = dict(cfg.filter_all_labels)
    out: list[dict[str, Any]] = []
    for name in cfg.filters:
        fdef = fields.get(name)
        if not isinstance(fdef, dict) or name in _staff_only(cfg.entity):
            continue
        ftype = fdef.get("type")
        label = await meta.label(name)
        # The drop-down list's first entry, which shows every record.
        all_label = all_labels.get(name) or f"All: {label}"
        if ftype in ("enum", "multiEnum", "array"):
            opts = [o for o in (fdef.get("options") or []) if o != ""]
            if opts:
                out.append({
                    "key": name, "label": label, "allLabel": all_label,
                    "type": "multi" if ftype in ("multiEnum", "array") else "enum",
                    "options": opts,
                })
        elif ftype == "bool":
            out.append({"key": name, "label": label, "allLabel": all_label, "type": "bool"})
    return out


# EspoCRM field types a free-text ``contains`` can match (all stored as, or
# alongside, a text column). multiEnum/array are stored as JSON text, so a
# ``contains`` matches a value within them.
_SEARCHABLE_TYPES = frozenset({
    "varchar", "text", "email", "phone", "url", "enum", "multiEnum", "array",
})


async def _search_fields(meta: _Meta, cfg: DirectoryConfig) -> list[str]:
    """The field name(s) the top-center search box matches. With
    ``search_all_fields`` set, that's every STORED text-ish scalar on the entity
    (so a free-text search spans the whole record); otherwise just
    ``cfg.search_attr``. Non-stored computed/foreign fields are excluded — a
    ``contains`` on one would error and break the whole search."""
    if not cfg.search_all_fields:
        return [cfg.search_attr]
    fields = await meta.fields()
    names = [
        name
        for name, fdef in fields.items()
        if isinstance(fdef, dict)
        and fdef.get("type") in _SEARCHABLE_TYPES
        and not fdef.get("notStorable")
        and not fdef.get("disabled")
        and name not in _staff_only(cfg.entity)
    ]
    return names or [cfg.search_attr]


async def _shown_search_fields(meta: _Meta, cfg: DirectoryConfig, cols: list[dict[str, Any]]) -> list[str]:
    """UI-31: the search covers every column the grid shows — each stored
    text-ish column, the name, and every stored text-ish field when the
    grid searches the whole record (``search_all_fields``)."""
    fields = await meta.fields()
    names = list(await _search_fields(meta, cfg))
    for c in cols:
        fdef = fields.get(c["key"])
        if (isinstance(fdef, dict) and fdef.get("type") in _SEARCHABLE_TYPES
                and not fdef.get("notStorable") and not fdef.get("disabled") and c["key"] not in names):
            names.append(c["key"])
    return names


def _word_where(words: list[str], search_fields: list[str]) -> list[dict[str, Any]]:
    """Every word must match somewhere: an AND of one OR per word."""
    out = []
    for w in words:
        ors = [{"type": "contains", "attribute": f, "value": w} for f in search_fields]
        out.append(ors[0] if len(ors) == 1 else {"type": "or", "value": ors})
    return out


def _where(
    cfg: DirectoryConfig, q: str, applied: dict[str, Any],
    filter_types: dict[str, str], search_fields: list[str],
    words: bool = False,
) -> list[dict[str, Any]]:
    """The CRM conditions of a search and the declared filters that are on.

    "Not set" (#137, ruling FC4): the reserved value ``grid_filters.NOT_SET``
    among a declared filter's values asks for the records whose value is
    empty, alone or beside the real values."""
    where: list[dict[str, Any]] = []
    q = (q or "").strip()
    if words and q:
        where.extend(_word_where([w for w in q.split() if w], search_fields))
    elif len(q) >= 2:
        if len(search_fields) == 1:
            where.append({"type": "contains", "attribute": search_fields[0], "value": q})
        else:
            # Match the query in ANY of the searchable fields.
            where.append({
                "type": "or",
                "value": [
                    {"type": "contains", "attribute": f, "value": q}
                    for f in search_fields
                ],
            })
    for name, value in applied.items():
        ftype = filter_types.get(name)
        if ftype is None:
            # Only a filter this grid declares is ever applied: a name sent by
            # hand (a staff-only field, say) never reaches the CRM.
            continue
        if ftype == "bool":
            where.append({"type": "isTrue" if value else "isFalse", "attribute": name})
        elif value:
            values = value if isinstance(value, list) else [value]
            values = [v for v in values if v]
            values, blank = grid_filters.split(values)
            if not values and not blank:
                continue
            chosen = {
                "type": "arrayAnyOf" if ftype == "multi" else "in",
                "attribute": name, "value": values,
            } if values else None
            empty = None
            if blank:
                empty = grid_filters.empty_list(name) if ftype == "multi" else grid_filters.empty_value(name)
            where.append(grid_filters.either(chosen, empty))
    return where


#: The most columns one directory sort may name (the shared grid's
#: multi-column sort; prds/shared-grid-plan.md § 12).
SORT_KEYS_MAX = 4


def parse_sort(raw: str, cols: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """``name:asc,emailAddress:desc`` → ``[("name","asc"), …]``. Only the
    grid's own sortable columns are kept, each once, at most
    :data:`SORT_KEYS_MAX`; anything else is dropped."""
    allowed = {c["key"] for c in cols if c.get("sortable")}
    out: list[tuple[str, str]] = []
    for piece in (raw or "").split(","):
        col, _, d = piece.strip().partition(":")
        col = col.strip()
        if col in allowed and col not in [c for c, _ in out]:
            out.append((col, "desc" if d.strip().lower() == "desc" else "asc"))
    return out[:SORT_KEYS_MAX]


#: The most reads one search may need before it is refused in words.
SEARCH_READS_MAX = 40
TOO_LONG = "This search is too long to run. Use fewer or shorter words, then search again."


async def _matching_ids(client: DirClient, entity: str, where: list[dict[str, Any]]) -> Optional[set[str]]:
    """The ids that meet every condition of a filter too long for one web
    address (#162): each group of conditions is read alone and only the ids
    in all of them are kept. None when even that is too long."""
    groups = long_lists.and_groups(where)
    parts = [p for g in groups for p in long_lists.split_where(g)]
    if len(parts) > SEARCH_READS_MAX or any(long_lists.where_length(p) > long_lists.SAFE_LENGTH for p in parts):
        return None
    found: Optional[set[str]] = None
    for group in groups:
        rows = await long_lists.list_all(client, entity, where=group, select="id",
                                         order_by="createdAt", order="asc")
        ids = {r["id"] for r in rows}
        found = ids if found is None else found & ids
        if not found:
            break
    return found or set()


async def list_records(
    client: DirClient,
    cfg: DirectoryConfig,
    *,
    q: str = "",
    applied_filters: Optional[dict[str, Any]] = None,
    page: int = 1,
    page_size: int = _PAGE,
    order_by: Optional[str] = None,
    order: Optional[str] = None,
    sort: str = "",
    words: bool = False,
) -> dict[str, Any]:
    """One page of the directory grid: ACL-scoped, searched, filtered, sorted.
    Returns ``{columns, rows, total, page, pageSize, hasMore, sort,
    multiSort}``.

    ``sort`` (``col:dir,col:dir``) sorts on several columns through the CRM's
    ``SortedList`` endpoint; a CRM without it — or one that refuses a column
    — sorts by the first column only, and ``multiSort`` is then false with
    ``sort`` naming the order actually used. ``order_by``/``order`` is the
    old one-column form and still works.

    A search too long for one web address (#162) gives the same rows, order
    and total by more reads: the matching ids first, then the list itself in
    the CRM's own order, of which the matching records are kept. One too long
    even for that comes back empty with ``message`` saying so."""
    meta = _Meta(client, cfg.entity)
    cols = await columns(client, cfg)
    filter_defs = {f["key"]: f["type"] for f in await filters(client, cfg)}
    # UI-31 (UI_GRIDS): each word matched in any column shown.
    search_fields = (await _shown_search_fields(meta, cfg, cols)) if words else await _search_fields(meta, cfg)
    where = _where(cfg, q, applied_filters or {}, filter_defs, search_fields, words=words)
    if cfg.mentoring_only:
        where.append(member_kinds.where_mentoring_profile())

    page = max(1, page)
    page_size = max(1, min(page_size, 200))
    keys = parse_sort(sort, cols)
    if not keys and order_by:
        keys = [(order_by, "desc" if (order or "").lower() == "desc" else "asc")]
    extra = (cfg.contact_ref_attr,) if cfg.contact_ref_attr else ()
    select = await _select(meta, cfg, extra=extra)
    offset = (page - 1) * page_size

    fell_back = False

    async def read(where: list[dict[str, Any]], size: int, start: int, count: bool = True) -> dict[str, Any]:
        """One page in the order asked for."""
        nonlocal keys, fell_back
        multi = len(keys) > 1
        if multi and hasattr(client, "sorted_list"):
            try:
                sorted_page = await client.sorted_list(  # type: ignore[attr-defined]
                    cfg.entity, keys, where=where or None, select=select,
                    max_size=size, offset=start,
                )
            except EspoError as exc:
                # A column the endpoint cannot sort (a link, say): one column.
                log.info("directory %s: several-column sort refused (%s); first column only", cfg.entity, exc)
                sorted_page = None
            if sorted_page is not None:
                if not count:
                    return sorted_page
                counted = await client.list(cfg.entity, select="id", where=where or None, max_size=1)
                return {"list": sorted_page.get("list", []), "total": counted.get("total")}
        if multi:
            keys = keys[:1]
            fell_back = True
        ob, od = keys[0] if keys else (cfg.default_order, "asc")
        return await client.list(
            cfg.entity,
            select=select,
            where=where or None,
            max_size=size,
            offset=start,
            order_by=ob,
            order=od,
        )

    message = ""
    if long_lists.where_length(where) <= long_lists.SAFE_LENGTH:
        data = await read(where, page_size, offset)
    else:
        matching = await _matching_ids(client, cfg.entity, where)
        if matching is None:
            matching, message = set(), TOO_LONG
        # Only the CRM knows its own order, so the list is walked in that
        # order until every matching record has been met.
        narrowed, left, kept, start = long_lists.fitting(where), set(matching), [], 0
        while left:
            batch = (await read(narrowed, long_lists.PAGE, start, count=False)).get("list") or []
            for r in batch:
                if r["id"] in left:
                    left.discard(r["id"])
                    kept.append(r)
            if len(batch) < long_lists.PAGE:
                break
            start += len(batch)
        data = {"list": kept[offset:offset + page_size], "total": len(kept)}
    raw = data.get("list", [])
    rows = []
    for r in raw:
        row = {"id": r["id"]}
        if cfg.contact_ref_attr:
            # The row's linked Contact — lets the grid open the View Contact
            # page for e.g. a mentor row (null when no contact is linked).
            row["contactId"] = r.get(cfg.contact_ref_attr)
        for c in cols:
            row[c["key"]] = _read_cell(r, c["key"])
        rows.append(row)
    total = data.get("total")
    if not isinstance(total, int) or total < 0:
        total = offset + len(raw)
    # The whole list's size, for "12 of 184 companies" while a search or a
    # filter is on (UI-31).
    all_total = total
    if words and ((q or "").strip() or any(v not in (None, "", []) for v in (applied_filters or {}).values())):
        base = [member_kinds.where_mentoring_profile()] if cfg.mentoring_only else None
        try:
            counted_all = await client.list(cfg.entity, select="id", where=base, max_size=1)
            if isinstance(counted_all.get("total"), int):
                all_total = counted_all["total"]
        except EspoError:
            all_total = None
    return {
        "allTotal": all_total,
        "columns": cols,
        "rows": rows,
        "total": total,
        "page": page,
        "pageSize": page_size,
        "hasMore": offset + len(raw) < total,
        "sort": ",".join(f"{c}:{d}" for c, d in keys),
        "multiSort": not fell_back,
        "message": message,
    }


async def _detail_panels(
    meta: _Meta, rec: dict[str, Any], spec_by_name: dict[str, dict[str, Any]],
    record_editable: bool, hidden: frozenset[str] = frozenset(),
) -> list[dict[str, Any]]:
    """The pop-up's field arrangement, straight from the CRM detail layout. Each
    field carries its view value + type + label AND, when it's an editable scalar
    the user may change, ``editable`` + ``options`` so the same panel switches to
    an edit form. Fields the detail layout doesn't place are not shown (that IS
    the CRM's own "all fields" view)."""
    layout = await meta.layout("detail")
    panels: list[dict[str, Any]] = []
    seen: set[str] = set(hidden)   # a hidden field is never drawn
    for panel in layout:
        if not isinstance(panel, dict):
            continue
        title = (
            panel.get("customLabel") or panel.get("tabLabel")
            or panel.get("label") or ""
        )
        fields: list[dict[str, Any]] = []
        for row in panel.get("rows", []):
            for cell in row or []:
                if not isinstance(cell, dict):
                    continue  # `false` = an empty layout slot
                name = cell.get("name")
                if not name or name in seen:
                    continue
                seen.add(name)
                ftype = await meta.cell_type(name)
                if ftype == "address":
                    fields.append(_address_field(
                        name, await meta.label(name), rec, record_editable
                    ))
                    continue
                spec = spec_by_name.get(name)
                fields.append({
                    "key": name,
                    "label": await meta.label(name),
                    "type": ftype,
                    "value": _read_cell(rec, name),
                    "editable": bool(spec and record_editable),
                    "options": (spec or {}).get("options"),
                    "phone": bool((spec or {}).get("phone")),
                })
        if fields:
            panels.append({"title": title, "fields": fields})
    return panels


# Field types the "Other fields" sweep can render as a scalar value. The
# composite ``address`` parent is excluded (an unplaced one's sub-fields are
# plain varchars and appear individually); links, attachments and images are
# relationships, not values. ``foreign`` is a read-only mirror of a linked
# record's field — a value worth showing, rendered as text.
_UNPLACED_TYPES = (set(_CELL_TYPE) - {"address"}) | {"foreign"}
# Plumbing names that ARE stored scalars but never worth a row. createdAt /
# modifiedAt are deliberately NOT here — "all field values" includes them.
_UNPLACED_SKIP = {"id", "deleted", "versionNumber", "streamUpdatedAt"}


async def _unplaced_names(meta: _Meta, placed: set[str]) -> list[str]:
    """Stored scalar field names the detail layout does not place.

    What makes ``include_unplaced`` literal: anything scalar the CRM admin left
    off the layout is swept into one final panel rather than silently missing.
    A computed (``notStorable``) field is skipped — a plain select can't honestly
    report it — EXCEPT ``foreign`` mirrors, which selects do return.
    """
    fields = await meta.fields()
    out: list[str] = []
    for name, fdef in fields.items():
        if not isinstance(fdef, dict) or name in placed or name in _UNPLACED_SKIP:
            continue
        ftype = fdef.get("type", "varchar")
        if ftype not in _UNPLACED_TYPES or fdef.get("disabled"):
            continue
        if fdef.get("notStorable") and ftype != "foreign":
            continue
        out.append(name)
    return sorted(out)


async def _unplaced_panel(
    meta: _Meta, rec: dict[str, Any], names: list[str]
) -> Optional[dict[str, Any]]:
    """The read-only "Other fields" panel from :func:`_unplaced_names` (or None
    when the layout already places everything). ``key: "unplaced"`` marks it so
    a caller can position other panels relative to it."""
    if not names:
        return None
    fields = [
        {
            "key": name, "label": await meta.label(name),
            "type": await meta.cell_type(name), "value": _read_cell(rec, name),
            "editable": False, "options": None, "phone": False,
        }
        for name in names
    ]
    fields.sort(key=lambda f: str(f["label"]).lower())
    return {"key": "unplaced", "title": "Other fields", "fields": fields}


def _type_panel_type(title: str, type_words: list[str]) -> Optional[str]:
    """If ``title`` is a "<Type> Profile" panel, the matching type word, else
    None. So "Client Profile" -> "Client"; "Identification"/"Social Media" -> None
    (never filtered). Requires the "Profile" suffix so a coincidental prefix like
    "Partnership Details" isn't treated as a type panel."""
    t = (title or "").strip()
    if not t.lower().endswith("profile"):
        return None
    lead = t.split()[0].lower()
    for w in type_words:
        if w and w.lower() == lead:
            return w
    return None


def _filter_type_panels(
    panels: list[dict[str, Any]], type_words: list[str], record_types: Any
) -> list[dict[str, Any]]:
    """Drop "<Type> Profile" panels whose type isn't among the record's types."""
    if isinstance(record_types, (list, tuple, set)):
        have = {str(v) for v in record_types}
    elif record_types:
        have = {str(record_types)}
    else:
        have = set()
    out = []
    for p in panels:
        mt = _type_panel_type(p.get("title", ""), type_words)
        if mt is not None and mt not in have:
            continue
        out.append(p)
    return out


async def _company_contacts(
    client: DirClient, cfg: DirectoryConfig, record_id: str
) -> list[dict[str, Any]]:
    """The record's related contacts (name/email/phone) for the pop-up's contacts
    list. Best-effort: a forbidden/failed read just yields an empty list."""
    if not cfg.contacts_link:
        return []
    try:
        data = await client.list_related(
            cfg.entity, record_id, cfg.contacts_link,
            select="name,emailAddress,phoneNumber", max_size=200,
        )
    except EspoError as exc:
        log.warning("could not read %s contacts for %s: %s", cfg.entity, record_id, exc)
        return []
    return [
        {"id": c["id"], "name": c.get("name"),
         "email": c.get("emailAddress"), "phone": c.get("phoneNumber")}
        for c in data.get("list", [])
    ]


async def company_people(
    client: DirClient, cfg: DirectoryConfig, record_id: str
) -> dict[str, Any]:
    """A company's people for its page (#136, task 8): ``contacts`` (current)
    and ``former`` (each with the dates they started and ended). Where
    contact details with a history are kept, both come from the engine, with
    each person's title at the company; elsewhere ``contacts`` is the
    company's own contacts link, as before, and ``former`` is None."""
    if cfg.contacts_link and cfg.entity == "Account":
        try:
            people = await detail_lists.company_contacts(client, detail_lists.detail_system(), record_id)
        except EspoError as exc:
            log.warning("could not read %s people for %s through the engine: %s", cfg.entity, record_id, exc)
            people = None
        if people is not None:
            def row(p: dict[str, Any]) -> dict[str, Any]:
                return {"id": p["id"], "name": p.get("name"), "email": p.get("email"),
                        "phone": p.get("phone"), "title": p.get("title") or "",
                        "startDate": p.get("startDate") or "", "endDate": p.get("endDate") or ""}
            return {"contacts": [row(p) for p in people["current"]],
                    "former": [row(p) for p in people["former"]]}
    return {"contacts": await _company_contacts(client, cfg, record_id), "former": None}


async def _with_contact_lists(client: DirClient, cfg: DirectoryConfig, record_id: str,
                              panels: list[dict[str, Any]]) -> bool:
    """Where a contact's details are kept as lists (#136, task 8): the one
    email, phone, postal address and title leave the Edit form (the lists
    take their place), and the other current values and the ended ones are
    added for reading. Returns whether the lists are kept here."""
    if cfg.entity != "Contact":
        return False
    system = detail_lists.detail_system()
    if not await detail_lists.lists_on(system):
        return False
    for panel in panels:
        for f in panel["fields"]:
            if f.get("key") in detail_lists.REPLACED_FIELDS:
                f["editable"] = False
                f["subFields"] = []
    try:
        view = await detail_lists.contact_lists(client, system, record_id)
    except EspoError as exc:
        log.warning("contact %s: details unavailable for reading: %s", record_id, exc)
        return True
    panels.extend(detail_lists.history_panels(view))
    return True


async def detail(
    client: DirClient, cfg: DirectoryConfig, record_id: str,
    user_id: Optional[str] = None, *, include_unplaced: bool = False,
    staff: bool = False,
) -> dict[str, Any]:
    """The record detail payload for BOTH the preview pane and the pop-up: name,
    the CRM-arranged panels (view value + edit metadata per field), and whether
    this user may edit / owns this record.

    ``include_unplaced=True`` appends one final read-only **"Other fields"**
    panel holding every stored scalar the detail layout does NOT place — the
    layout shows only what a CRM admin arranged, and Client Administration's
    mentor popup promises *all* field values (``prds/mentor-detail-popup-plan
    .md``). Default ``False``: the directory pop-up stays exactly the CRM's own
    arrangement.

    ``staff=True`` (Client Administration's mentor pop-up alone) also reads
    the entity's :data:`STAFF_ONLY_FIELDS`; every other caller never reads
    or draws them, even where the CRM's detail layout places them.
    """
    hidden = frozenset() if staff else _staff_only(cfg.entity)
    meta = _Meta(client, cfg.entity)
    editable_spec = _field_spec(await meta.fields(), cfg.entity)
    spec_by_name = {f["name"]: f for f in editable_spec if f.get("editable")}

    # Read the detail-layout fields + editable-spec fields + ownership (+ the
    # type field, so profile panels can be filtered to the company's type).
    layout = await meta.layout("detail")
    names: set[str] = {"id", "name", *_OWNER_FIELDS}
    placed: set[str] = set()   # bare layout-placed field names
    if cfg.type_field:
        names.add(cfg.type_field)
    for panel in layout:
        for row in (panel.get("rows", []) if isinstance(panel, dict) else []):
            for cell in row or []:
                if isinstance(cell, dict) and cell.get("name"):
                    n = cell["name"]
                    names.add(n)
                    names.add(n + "Name")
                    placed.add(n)
    names.update(spec_by_name)
    unplaced: list[str] = []
    if include_unplaced:
        unplaced = [n for n in await _unplaced_names(meta, placed) if n not in hidden]
        names.update(unplaced)
    names -= hidden | {n + "Name" for n in hidden}
    rec = await client.get(cfg.entity, record_id, select=",".join(names))

    levels = await _acl_edit_levels(client, {cfg.entity})
    is_own = _editable_for("own", rec, user_id)
    record_editable = cfg.editable and _editable_for(levels.get(cfg.entity), rec, user_id)

    panels = await _detail_panels(meta, rec, spec_by_name, record_editable, hidden)
    if cfg.type_field:
        type_words = [
            o for o in ((await meta.fields()).get(cfg.type_field, {}).get("options") or [])
            if o
        ]
        panels = _filter_type_panels(panels, type_words, rec.get(cfg.type_field))
    if include_unplaced:
        extra = await _unplaced_panel(meta, rec, unplaced)
        if extra:
            panels.append(extra)
    contact_lists = await _with_contact_lists(client, cfg, record_id, panels)
    people = await company_people(client, cfg, record_id)
    return {
        "id": record_id,
        "entity": cfg.entity,
        "name": rec.get("name"),
        "panels": panels,
        "contacts": people["contacts"],
        # A company's former people, apart (None where no history is kept).
        "formerContacts": people["former"],
        # A contact's emails, phones, postal addresses and companies are
        # kept as lists here: the page offers them in their own pop-up.
        "contactLists": contact_lists,
        "editable": record_editable,   # inline edit allowed (owned + ACL + kind)
        "isOwn": is_own,               # for the mentor edit-handoff decision
        "editHandoff": cfg.edit_handoff,
    }


async def save(
    client: DirClient, cfg: DirectoryConfig, record_id: str, changes: dict[str, Any],
) -> dict[str, Any]:
    """Save whitelisted changes to a directory record (Contacts/Companies only).

    Reuses the sessions Details whitelist: only editable scalar fields on this
    entity are written, drifted enum values are dropped, phone fields normalized
    — so one stale option can't 400 the whole save. Editing is refused for a kind
    whose records are handed off elsewhere (Mentors)."""
    if not cfg.editable:
        raise DirectoryError("Records in this directory are edited in their own tool.")
    from sessions.details import save_details

    # #136, task 8: a contact's email, phone and postal address are changed
    # through the engine, which keeps the old value as ended. Where no
    # history is kept nothing is taken out and the save is today's.
    fields: dict[str, Any] = {}
    if cfg.entity == "Contact":
        changes, fields = await detail_lists.save_single_values(
            client, detail_lists.detail_system(), record_id, changes)
    result = await save_details(client, cfg.entity, record_id, changes) if changes or not fields else {
        "entity": cfg.entity, "id": record_id, "saved": []}
    if fields:
        result["detailFields"] = fields
    return result


# --- the rich mentor profile page -------------------------------------------
#
# A curated, read-only "get to know this colleague" view (directory.config
# mentor_page). Unlike the CRM-layout pop-up, the shape here is hand-composed:
# a header, a Professional lane, a Personal lane, and a Contact block. All
# reads run as the signed-in user, so EspoCRM enforces their ACL; the linked
# Contact read is best-effort (a mentor may be readable while their Contact is
# not). Editing lives in My Profile — nothing here writes.

MENTOR_ENTITY = "CMentorProfile"
_MENTOR_CONTACT_ENTITY = "Contact"

_MENTOR_PROFILE_SELECT = ",".join([
    "name", "mentorTitle", "mentorStatus", "mentorType", "acceptingNewClients",
    "areaOfExpertise", "industryExperience", "fluentLanguages",
    "mentorBusinessStagePref", "yearsOfExperience", "mentorStartDate",
    "maximumClientCapacity", "aboutMentor", "mentorProfessionalBio",
    "description", "cbmEmail", "profilePhotoId", "contactRecordId",
])
_MENTOR_CONTACT_SELECT = ",".join([
    "firstName", "lastName", "emailAddress", "phoneNumber",
    "cLinkedInProfile", "cBirthday", "cSpouseName", "addressCity",
])


def _as_list(value: Any) -> list[str]:
    """A multiEnum stored value as a clean list of strings."""
    if isinstance(value, (list, tuple)):
        return [str(v) for v in value if str(v).strip()]
    if value is None or str(value).strip() == "":
        return []
    return [str(value)]


def _years_since(iso: Any) -> Optional[int]:
    """Whole years from an ISO ``YYYY-MM-DD`` date to today; None if unparseable."""
    if not iso:
        return None
    try:
        y, m, d = (int(x) for x in str(iso)[:10].split("-"))
        start = date(y, m, d)
    except (ValueError, TypeError):
        return None
    today = date.today()
    years = today.year - start.year - ((today.month, today.day) < (start.month, start.day))
    return years if years >= 0 else None


async def mentor_profile(client: DirClient, mentor_id: str) -> dict[str, Any]:
    """The rich read-only profile payload for ONE mentor (CMentorProfile id)."""
    rec = await client.get(MENTOR_ENTITY, mentor_id, select=_MENTOR_PROFILE_SELECT)
    contact: dict[str, Any] = {}
    contact_id = rec.get("contactRecordId")
    if contact_id:
        try:
            contact = await client.get(
                _MENTOR_CONTACT_ENTITY, contact_id, select=_MENTOR_CONTACT_SELECT
            )
        except EspoError as exc:  # readable to us, their Contact may not be
            log.debug("mentor %s contact %s unreadable: %s", mentor_id, contact_id, exc)
            contact = {}

    first = str(contact.get("firstName") or "").strip()
    last = str(contact.get("lastName") or "").strip()
    name = (first + " " + last).strip() or rec.get("name") or "(no name)"
    start = rec.get("mentorStartDate")

    return {
        "id": mentor_id,
        "name": name,
        "headline": rec.get("mentorTitle") or "",
        "status": rec.get("mentorStatus") or "",
        "mentorType": rec.get("mentorType") or "",
        "acceptingNewClients": bool(rec.get("acceptingNewClients")),
        "hasPhoto": bool(rec.get("profilePhotoId")),
        "professional": {
            "expertise": _as_list(rec.get("areaOfExpertise")),
            "industries": _as_list(rec.get("industryExperience")),
            "languages": _as_list(rec.get("fluentLanguages")),
            "businessStages": _as_list(rec.get("mentorBusinessStagePref")),
            "mentoringSince": start,
            "yearsMentoring": _years_since(start),
            "yearsExperience": rec.get("yearsOfExperience"),
            "maxCapacity": rec.get("maximumClientCapacity"),
            "about": rec.get("aboutMentor") or "",
            "bio": rec.get("mentorProfessionalBio") or "",
        },
        "personal": {
            # description is repurposed as "Personal interests" (Doug's ruling
            # 2026-07-26) — see mentorprofile PROFILE_FIELDS.
            "interests": rec.get("description") or "",
            "birthday": contact.get("cBirthday"),
            "spouse": contact.get("cSpouseName") or "",
            "city": contact.get("addressCity") or "",
        },
        # Availability (openings) is attached by the router under the org-wide
        # API key — a peer mentor can't read others' engagements as themselves.
        "availability": None,
        "contact": {
            "cbmEmail": rec.get("cbmEmail") or "",
            "personalEmail": contact.get("emailAddress") or "",
            "phone": contact.get("phoneNumber") or "",
            "linkedIn": contact.get("cLinkedInProfile") or "",
        },
    }


async def mentor_photo(
    client: DirClient, mentor_id: str
) -> Optional[tuple[bytes, str]]:
    """A mentor's profile photo bytes + content type, or None when none set."""
    rec = await client.get(MENTOR_ENTITY, mentor_id, select="profilePhotoId")
    attachment_id = rec.get("profilePhotoId")
    if not attachment_id:
        return None
    return await photo_metadata.download(client, attachment_id)


async def mentor_availability(
    system_client: Any, mentor_id: str, max_capacity: Any
) -> Optional[dict[str, Any]]:
    """A mentor's current mentoring openings (max capacity − active clients).

    Must run under the ORG-WIDE API key: a peer mentor can't read another
    mentor's engagements as themselves, but the whole point is that everyone
    browsing the directory can see whether a mentor is fully committed. The
    number is a non-sensitive aggregate (no client identities). Active clients
    are counted through the CMentorProfile's ``engagements1`` reverse link (the
    assigned engagements) rather than a ``where`` on the link attribute (which
    prod's ACL can reject). Best-effort — any failure returns None (the panel
    then just shows the stated capacity / accepting status).
    """
    from assignments.service import ACTIVE_CLIENT_STATUSES

    try:
        data = await system_client.list_related(
            MENTOR_ENTITY, mentor_id, "engagements1",
            select="engagementStatus", max_size=200,
        )
    except EspoError as exc:
        log.debug("mentor %s availability unavailable: %s", mentor_id, exc)
        return None
    rows = data.get("list", [])
    active = sum(1 for r in rows if r.get("engagementStatus") in ACTIVE_CLIENT_STATUSES)
    try:
        cap = int(max_capacity)
    except (TypeError, ValueError):
        cap = None
    unlimited = cap is None or cap < 0
    available = None if unlimited else max(0, cap - active)
    return {
        "active": active,
        "max": None if unlimited else cap,
        "available": available,
        "unlimited": unlimited,
    }
