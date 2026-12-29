"""A group's conditions as one query on the CRM's own database (#141, task 2).

Plan: ``prds/141-list-contact-fields-plan.md`` (rulings LF4, LF9; "The chosen
design" sections 4 and 5). The list engine (``campaigns/audience.py``,
task 3) calls it where the switch ``CAMPAIGN_LIST_QUERY`` is on.

THE TREE (LF9)
==============
A match group's conditions are a tree. A node is ``{"all": [item, …]}`` or
``{"any": [item, …]}``; an item is a condition ``{"field", "op", "value"}`` or
another node, to any depth (held to ``MAX_DEPTH``). A group saved before the
tree existed holds a flat ``conditions`` list and opens as one "all of"
(``tree_of``), so no saved list changes.

THE QUERY
=========
``build`` writes one SELECT of the matching records' ids. What it holds to:

* **No name from a request reaches the query.** A condition's field is looked
  up in ``campaigns.list_fields``; the table and column names written are the
  ones that module worked out from the CRM's metadata, each held to
  ``[a-z][a-z0-9_]*`` again here and written in backticks.
* **No value from a request reaches the query.** Every value is a bound
  parameter (``:p0``, ``:p1``, …), a list one parameter per item.
* **A record the CRM marks deleted is never returned**, and a deleted record
  on the way to a field (a linked record, a row of a joining table, an email
  address) never makes a match.
* **A condition through a link means "at least one linked record matches"**
  (an EXISTS), for a link to one record as for a link to many, as today.

The comparisons are today's (``audience.OPERATORS``) and are written to give
what the CRM gives for today's ``condition_where``, including where that is
surprising: "is not one of" leaves out a record whose value is blank, and the
text of "contains" keeps the database's two wildcards. Two deliberate
differences, both where today's answer is wrong:

* a multiple-choice field is read from the record's own column (opened with
  JSON_TABLE, so MariaDB 10.6 or later), where today's engine reads the CRM's
  index of it (the table ``array_value``), which is empty for a field the CRM
  was not told to index;
* "is empty" on a number is "holds no number". Through the CRM today a number
  that is 0 also counts as empty, because the CRM is asked "blank or equal to
  empty text" and the database reads empty text as 0 (seen on a real database,
  12-16-26). ``scripts/compare_list_engines.py`` reports such a list as a
  difference; this is the cause to look for first.
"""

from __future__ import annotations

import asyncio
import json
import math
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Iterable, Iterator, Optional

from . import audience, list_fields
from .audience import NO_TYPE, OPERATORS, STEP_CAP, TYPES, AudienceError, _as_list, _date, _number
from .list_fields import (ADDRESS_TABLES, BROUGHT_IN, NAME_COLUMN, REACH_COLUMNS, STORE_ADDRESS, STORE_COLUMN,
                          STORE_FLAG, STORE_JSON, STORE_LINK, Catalogue, Column, Field, Hop, Part, Resolved)

ALL, ANY = "all", "any"
#: How deep a tree may nest. "Any depth" for a person; a bound for a program.
MAX_DEPTH = 20
#: How many conditions one group may hold.
MAX_CONDITIONS = 200
#: Ids tested per query when a group is run within a known set of records.
WITHIN_BATCH = 1000

_IDENT = re.compile(r"^[a-z][a-z0-9_]*$")


@dataclass(frozen=True)
class Query:
    """One SELECT and its bound values, as ``core.crm_db.query`` takes them."""
    sql: str
    params: dict[str, Any]


# --- the tree's shape -------------------------------------------------------

def _condition(item: Any) -> Optional[dict[str, Any]]:
    if isinstance(item, dict) and item.get("field") and item.get("op") and ALL not in item and ANY not in item:
        return {"field": str(item["field"]), "op": str(item["op"]), "value": item.get("value")}
    return None


def normalise_tree(node: Any, _depth: int = 1) -> Optional[dict[str, Any]]:
    """Shape only: a node with exactly one of ``all`` / ``any`` holding
    conditions and nodes. Anything else is dropped; None when nothing is
    left or the tree is deeper than ``MAX_DEPTH``."""
    if not isinstance(node, dict) or _depth > MAX_DEPTH:
        return None
    join = ALL if isinstance(node.get(ALL), list) else ANY if isinstance(node.get(ANY), list) else None
    if join is None:
        return None
    items = []
    for item in node[join]:
        made = _condition(item) or normalise_tree(item, _depth + 1)
        if made:
            items.append(made)
    return {join: items} if items else None


def tree_of(group: dict[str, Any]) -> Optional[dict[str, Any]]:
    """A match group's tree: its own, or its flat conditions as one "all of"."""
    if isinstance(group.get("tree"), dict):
        return normalise_tree(group["tree"])
    return normalise_tree({ALL: list(group.get("conditions") or [])})


def conditions_in(node: Optional[dict[str, Any]]) -> Iterator[dict[str, Any]]:
    """Every condition of a tree, outermost first."""
    for item in ((node or {}).get(ALL) or (node or {}).get(ANY) or []):
        if ALL in item or ANY in item:
            yield from conditions_in(item)
        else:
            yield item


# --- looking the fields up ---------------------------------------------------

async def resolve_fields(cat: Catalogue, kind: str, tree: Optional[dict[str, Any]]) -> dict[str, Resolved]:
    """Each field the tree names, looked up in the catalogue. Raises
    ``ListFieldError`` for a field that is not offered (a withheld field sent
    by hand, a name the CRM does not have)."""
    out: dict[str, Resolved] = {}
    for cond in conditions_in(tree):
        if cond["field"] not in out:
            out[cond["field"]] = await cat.resolve(kind, cond["field"])
    return out


async def problems(cat: Catalogue, group: dict[str, Any]) -> list[str]:
    """What is wrong with a match group, in words a staff member can act on;
    empty when it can run. The words for one condition are today's
    (``audience.condition_problems``)."""
    kind = str(group.get("type") or "")
    if kind not in TYPES:
        return ["choose what it selects (leads, contacts, clients, partners or funders)."]
    tree = tree_of(group)
    flat = list(conditions_in(tree))
    if not flat:
        return ["it has no conditions — add at least one."]
    if len(flat) > MAX_CONDITIONS:
        return [f"it holds more than {MAX_CONDITIONS} conditions — split it into two groups."]
    fields: dict[str, dict[str, Any]] = {}
    out: list[str] = []
    for cond in flat:
        if cond["field"] in fields:
            continue
        try:
            fields[cond["field"]] = (await cat.resolve(kind, cond["field"])).entry()
        except AudienceError as exc:
            if str(exc) not in out:
                out.append(str(exc))
    known = [c for c in flat if c["field"] in fields]
    if known:
        out.extend(audience.condition_problems({"type": kind, "conditions": known}, {kind: fields}))
    return out


# --- writing the query ---------------------------------------------------------

def _q(name: str) -> str:
    """A table or column name as the query holds it. The names come from
    ``list_fields``; this is the second gate, not the first."""
    if not isinstance(name, str) or not _IDENT.match(name):
        raise AudienceError("A field of this group cannot be read from the CRM's database.")
    return f"`{name}`"


class _Builder:
    def __init__(self, now: Optional[datetime]):
        self.params: dict[str, Any] = {}
        self._aliases = 0
        self.now = now or datetime.now(timezone.utc)

    def bind(self, value: Any) -> str:
        name = f"p{len(self.params)}"
        self.params[name] = value
        return ":" + name

    def binds(self, values: Iterable[Any]) -> str:
        return "(" + ", ".join(self.bind(v) for v in values) + ")"

    def alias(self, letter: str) -> str:
        self._aliases += 1
        return f"{letter}{self._aliases}"

    # -- the tree ---------------------------------------------------------

    def node(self, node: dict[str, Any], fields: dict[str, Resolved], alias: str) -> str:
        join = ALL if ALL in node else ANY
        parts = []
        for item in node[join]:
            if ALL in item or ANY in item:
                parts.append(self.node(item, fields, alias))
            else:
                parts.append(self.condition(item, fields[item["field"]], alias))
        if not parts:
            raise AudienceError("A set of conditions is empty — add a condition or remove the set.")
        return "(" + (" AND " if join == ALL else " OR ").join(parts) + ")"

    def condition(self, cond: dict[str, Any], found: Resolved, alias: str) -> str:
        return self._through(found.hops, alias, lambda at: self.leaf(found.field, cond, at))

    def _through(self, hops: tuple[Hop, ...], alias: str, leaf) -> str:
        """The leaf's test, wrapped in one EXISTS per link on the way."""
        if not hops:
            return leaf(alias)
        h, t = hops[0], self.alias("t")
        target = f"{_q(h.target_table)} {t}"
        alive = f"{t}.`deleted` = 0"
        if h.kind == "belongsTo":
            head = f"SELECT 1 FROM {target} WHERE {t}.`id` = {alias}.{_q(h.key)} AND {alive}"
        elif h.kind in ("hasOne", "hasMany"):
            head = f"SELECT 1 FROM {target} WHERE {t}.{_q(h.key)} = {alias}.`id` AND {alive}"
        elif h.kind == "hasChildren":
            head = (f"SELECT 1 FROM {target} WHERE {t}.{_q(h.key)} = {alias}.`id` "
                    f"AND {t}.{_q(h.type_column)} = {self.bind(h.source)} AND {alive}")
        elif h.kind == "manyMany":
            m = self.alias("m")
            fixed = "".join(f" AND {m}.{_q(column)} = {self.bind(value)}" for column, value in h.mid_where)
            head = (f"SELECT 1 FROM {_q(h.mid_table)} {m} JOIN {target} ON {t}.`id` = {m}.{_q(h.mid_far)} "
                    f"AND {alive} WHERE {m}.{_q(h.mid_near)} = {alias}.`id` AND {m}.`deleted` = 0{fixed}")
        else:
            raise AudienceError("A link of this group cannot be followed in the CRM's database.")
        return f"EXISTS ({head} AND {self._through(hops[1:], t, leaf)})"

    # -- one comparison ---------------------------------------------------

    def leaf(self, f: Field, cond: dict[str, Any], alias: str) -> str:
        op, value = cond["op"], cond.get("value")
        if op not in {o for o, _ in OPERATORS[f.family]}:
            raise AudienceError(f"{f.label} cannot use that comparison.")
        if f.store == STORE_ADDRESS:
            return self._address(f, op, value, alias)
        if f.store == STORE_FLAG:
            return self._flag(f, op, alias)
        col = f"{alias}.{_q(f.column)}"
        if f.store == STORE_JSON:
            return self._json(f, col, op, value)
        if f.store == STORE_LINK:
            if op == "isEmpty":
                return f"{col} IS NULL"
            if op == "isNotEmpty":
                return f"{col} IS NOT NULL"
            return self._in(f, col, op, value)
        if f.store != STORE_COLUMN:
            raise AudienceError(f"{f.label} cannot be read from the CRM's database.")
        return self._column(f, col, op, value)

    def _in(self, f: Field, col: str, op: str, value: Any, *, lower: bool = False) -> str:
        values = _as_list(value)
        if not values:
            raise AudienceError(f"{f.label} — tick at least one value.")
        if lower:
            values = [v.lower() for v in values]
        return f"{col} {'IN' if op == 'in' else 'NOT IN'} {self.binds(values)}"

    def _text(self, f: Field, col: str, op: str, value: Any, *, lower: bool = False) -> str:
        """in / contains / startsWith / equals on one text column."""
        if op in ("in", "notIn"):
            return self._in(f, col, op, value, lower=lower)
        text = str(value or "").strip()
        if not text:
            raise AudienceError(f"{f.label} — type the text to match.")
        if lower:
            text = text.lower()
        if op == "contains":
            return f"{col} LIKE {self.bind('%' + text + '%')}"
        if op == "startsWith":
            return f"{col} LIKE {self.bind(text + '%')}"
        if op == "equals":
            return f"{col} = {self.bind(text)}"
        raise AudienceError(f"{f.label} cannot use that comparison.")

    def _column(self, f: Field, col: str, op: str, value: Any) -> str:
        fam = f.family
        if op in ("isEmpty", "isNotEmpty"):
            if fam in ("choice", "text"):
                return f"({col} IS NULL OR {col} = '')" if op == "isEmpty" else f"({col} IS NOT NULL AND {col} <> '')"
            return f"{col} IS NULL" if op == "isEmpty" else f"{col} IS NOT NULL"
        if fam in ("choice", "text"):
            return self._text(f, col, op, value)
        if fam == "date":
            if op in ("after", "before"):
                day = _date(value)
                if not day:
                    raise AudienceError(f"{f.label} — give a date.")
                return f"{col} {'>' if op == 'after' else '<'} {self.bind(day)}"
            days = _number(value)
            if days is None:
                raise AudienceError(f"{f.label} — give a number.")
            cutoff = self.now - timedelta(days=max(int(days), 0))
            return f"{col} {'>' if op == 'lastDays' else '<'} {self.bind(cutoff.strftime('%Y-%m-%d %H:%M:%S'))}"
        if fam == "number":
            number = _number(value)
            if number is None:
                raise AudienceError(f"{f.label} — give a number.")
            return f"{col} {'>=' if op == 'atLeast' else '<='} {self.bind(number)}"
        if fam == "bool":
            return f"{col} = {1 if op == 'isTrue' else 0}"
        raise AudienceError(f"{f.label} cannot use that comparison.")

    def _json(self, f: Field, col: str, op: str, value: Any) -> str:
        """A multiple-choice field: a JSON list kept as text. A blank column,
        an empty one and ``[]`` are all "empty"; ``[""]`` is not (it is the
        "No type" case of the Contact type, with the empty list)."""
        empty = f"({col} IS NULL OR {col} = '' OR {col} = '[]')"
        if op == "isEmpty":
            return empty
        if op == "isNotEmpty":
            return f"NOT {empty}"
        values = _as_list(value)
        if not values:
            raise AudienceError(f"{f.label} — tick at least one value.")

        def holds(item: str) -> str:
            # The list is opened into rows (JSON_TABLE), which reads each value
            # as the CRM wrote it: the CRM writes "/" as "\/" and a letter
            # such as "é" as a code, and JSON_CONTAINS compares neither as
            # typed (found on a real database, 12-16-26). Text that is not
            # JSON holds nothing. Needs MariaDB 10.6 or later.
            j = self.alias("j")
            return (f"EXISTS (SELECT 1 FROM JSON_TABLE(IF(JSON_VALID({col}), {col}, '[]'), '$[*]' "
                    f"COLUMNS (`v` TEXT PATH '$')) {j} WHERE {j}.`v` = {self.bind(item)})")

        real = [v for v in values if v != NO_TYPE]
        no_type = NO_TYPE in values
        parts: list[str] = []
        if op == "anyOf":
            parts += [holds(v) for v in real]
            if no_type:
                parts += [empty, holds("")]
            return "(" + " OR ".join(parts) + ")"
        if real:
            parts.append("NOT (" + " OR ".join(holds(v) for v in real) + ")")
        if no_type:
            parts += [f"NOT {empty}", f"NOT {holds('')}"]
        return "(" + " AND ".join(parts) + ")"

    def _address_rows(self, f: Field, alias: str) -> tuple[str, str, str]:
        """FROM … WHERE for the addresses of the record at ``alias``: the
        joining table's alias, the address table's alias, the SQL."""
        where = ADDRESS_TABLES[f.address]
        e, a = self.alias("e"), self.alias("a")
        sql = (f"SELECT 1 FROM {_q(where.join)} {e} JOIN {_q(where.table)} {a} "
               f"ON {a}.`id` = {e}.{_q(where.key)} AND {a}.`deleted` = 0 "
               f"WHERE {e}.`entity_id` = {alias}.`id` AND {e}.`entity_type` = {self.bind(f.entity)} "
               f"AND {e}.`deleted` = 0")
        return e, a, sql

    def _address(self, f: Field, op: str, value: Any, alias: str) -> str:
        """An email address or phone number: ANY address of the record, not
        only its primary one, as the CRM's own filter reads it."""
        _e, a, rows = self._address_rows(f, alias)
        col = f"{a}.{_q(ADDRESS_TABLES[f.address].value)}"
        if op == "isEmpty":
            return f"NOT EXISTS ({rows} AND {col} <> '')"
        if op == "isNotEmpty":
            return f"EXISTS ({rows} AND {col} <> '')"
        if op == "notIn":
            # "none of the record's addresses is one of these", as the CRM.
            return f"NOT EXISTS ({rows} AND {self._in(f, col, 'in', value, lower=f.address == 'email')})"
        return f"EXISTS ({rows} AND {self._text(f, col, op, value, lower=f.address == 'email')})"

    def _flag(self, f: Field, op: str, alias: str) -> str:
        """Opted out / invalid, of the record's PRIMARY address."""
        e, a, rows = self._address_rows(f, alias)
        marked = f"EXISTS ({rows} AND {e}.`primary` = 1 AND {a}.{_q(f.column)} = 1)"
        return marked if op == "isTrue" else f"NOT {marked}"


def build(kind: str, tree: dict[str, Any], fields: dict[str, Resolved], *, now: Optional[datetime] = None,
          limit: Optional[int] = None, within: Optional[Iterable[str]] = None) -> Query:
    """The SELECT for one match group. Pure: no reading, no clock but ``now``.

    ``limit`` bounds the rows returned; ``within`` tests only those record ids
    (a Leave out group tests the records the Include groups found)."""
    if kind not in TYPES:
        raise AudienceError("Choose what the group selects (leads, contacts, clients, partners or funders).")
    table = list_fields.table_of(TYPES[kind]["entity"])
    if not list_fields.readable_table(table):
        raise AudienceError("This kind of record cannot be read from the CRM's database.")
    if not tree or not list(conditions_in(tree)):
        raise AudienceError("The group has no conditions — add at least one.")
    for found in fields.values():
        if found.type != kind:
            raise AudienceError("A field of this group belongs to another kind of record.")
    b = _Builder(now)
    where = b.node(tree, fields, "t0")
    sql = f"SELECT t0.`id` AS id FROM {_q(table)} t0 WHERE t0.`deleted` = 0 AND {where}"
    if within is not None:
        ids = [str(i) for i in within if i]
        if not ids:
            sql += " AND 1 = 0"
        else:
            sql += f" AND t0.`id` IN {b.binds(ids)}"
    sql += " ORDER BY t0.`id`"
    if limit is not None:
        sql += f" LIMIT {b.bind(int(limit))}"
    return Query(sql, b.params)


async def compile_group(cat: Catalogue, group: dict[str, Any], *, now: Optional[datetime] = None,
                        limit: Optional[int] = None, within: Optional[Iterable[str]] = None) -> Query:
    """A match group as its query: the fields looked up, then ``build``."""
    kind = str(group.get("type") or "")
    tree = tree_of(group)
    fields = await resolve_fields(cat, kind, tree)
    return build(kind, tree or {}, fields, now=now, limit=limit, within=within)


async def group_ids(cat: Catalogue, group: dict[str, Any], *, settings: Any = None, now: Optional[datetime] = None,
                    cap: int = STEP_CAP, within: Optional[Iterable[str]] = None) -> list[str]:
    """The ids of the records a match group selects, read from the CRM's
    database. More than ``cap`` is refused, in today's words. Raises
    ``core.crm_db.CrmDbError`` when the database cannot answer: the caller
    says so and never falls back to another engine (the plan, section 8)."""
    from core import crm_db

    if within is not None:
        ids = list(dict.fromkeys(str(i) for i in within if i))
        out: list[str] = []
        for start in range(0, len(ids), WITHIN_BATCH):
            q = await compile_group(cat, group, now=now, within=ids[start:start + WITHIN_BATCH])
            out.extend(str(r["id"]) for r in await crm_db.query(q.sql, q.params, settings=settings))
        return out
    q = await compile_group(cat, group, now=now, limit=cap + 1)
    rows = await crm_db.query(q.sql, q.params, settings=settings)
    if len(rows) > cap:
        raise AudienceError(f"This group matches more than {cap:,} records — narrow it.")
    return [str(r["id"]) for r in rows]


# --- a list's columns (task 5; the plan, sections 6 and 7) -----------------------
#
# WHO is on a list is in the application's own database; WHAT a member's
# columns hold is in the CRM's. So every query below is asked about a known
# set of record ids, a batch at a time. The filters and the search are tested
# there. The values a sort needs are read from there and put in order here,
# one way for every kind of member, because one list may mix five kinds and the
# columns the application itself holds.

#: Members asked about in one query, and how many such queries run at once.
MEMBER_BATCH = 2000
QUERIES_AT_ONCE = 3
#: Different linked records a filter offers as tick boxes; above this it is a typed box.
LINKED_CHOICES = 200
#: The one value of "Not set" (frontend/shared/gridbar.js, NOT_SET).
NOT_SET = "__cbm_not_set__"
NOT_IN_CRM = "(no longer in the CRM)"
_REACH_FAMILY = "reach"


def _like(text: str) -> str:
    """``text`` as part of a LIKE pattern with "!" as the escape, so that a
    typed % or _ is only itself."""
    return re.sub(r"([!%_])", r"!\1", text)


@dataclass(frozen=True)
class ColumnFilter:
    """One filter on a column, checked. ``test`` is one of: values (choices,
    linked records' ids, yes/no), text, days (from, to), numbers (from, below)."""
    column: Column
    test: str
    values: tuple[Any, ...]
    not_set: bool = False


def column_filter(column: Column, values: Iterable[str]) -> ColumnFilter:
    """What a page sent for one column, or ``AudienceError`` in words. The
    column decides what is accepted."""
    sent = [str(v) for v in values if str(v).strip()]
    not_set = NOT_SET in sent
    given = [v for v in sent if v != NOT_SET]
    refused = AudienceError(f"{column.label} cannot be filtered by that value.")
    if column.family in ("choice", "multi"):
        return ColumnFilter(column, "values", tuple(given), not_set)
    if column.family == "link":
        # An id, or typed text where the list holds too many different records.
        if len(given) == 1 and given[0].startswith("~"):
            return ColumnFilter(column, "text", (given[0][1:].strip(),))
        return ColumnFilter(column, "values", tuple(given), not_set)
    if len(given) + not_set != 1:
        raise refused
    if not_set:
        return ColumnFilter(column, "values", (), True)
    if column.family == "text":
        return ColumnFilter(column, "text", (given[0].strip()[:200],))
    if column.family == "bool":
        if given[0] not in ("yes", "no"):
            raise refused
        return ColumnFilter(column, "values", (given[0],))
    low, sep, high = given[0].partition("~")
    if column.family == "date":
        try:
            days = (date.fromisoformat(low), date.fromisoformat(high))
        except ValueError:
            raise refused from None
        return ColumnFilter(column, "days", days)
    if column.family == "number" and sep:
        bounds = (_number(low), _number(high))
        if None not in bounds and all(math.isfinite(b) for b in bounds):
            return ColumnFilter(column, "numbers", bounds)
    raise refused


class _Columns(_Builder):
    """Column values, filters and the search, as SQL."""

    def __init__(self, tz_minutes: int = 0):
        super().__init__(None)
        #: Minutes the member's clock is behind UTC (JavaScript's own sign):
        #: the CRM keeps a date and time in UTC, the page shows the local day.
        self.tz = tz_minutes

    def hop(self, h: Hop, near: str, t: str) -> str:
        """The test that joins the one record at the end of a link."""
        if h.kind == "belongsTo":
            return f"{t}.`id` = {near}.{_q(h.key)} AND {t}.`deleted` = 0"
        if h.kind == "hasOne":
            return f"{t}.{_q(h.key)} = {near}.`id` AND {t}.`deleted` = 0"
        raise AudienceError("A column cannot be read through a link to many records.")

    def through(self, hops: tuple[Hop, ...], leaf: Callable[[str], str]) -> str:
        """A value at the end of a run of links, as one value."""
        if not hops:
            return leaf("t0")
        near, tables, first = "t0", "", ""
        for h in hops:
            t = self.alias("t")
            on = self.hop(h, near, t)
            if tables:
                tables += f" JOIN {_q(h.target_table)} {t} ON {on}"
            else:
                tables, first = f"{_q(h.target_table)} {t}", on
            near = t
        # Two records may claim one hasOne link; the same one is always read.
        order = f" ORDER BY {near}.`id`" if any(h.kind == "hasOne" for h in hops) else ""
        return f"(SELECT {leaf(near)} FROM {tables} WHERE {first}{order} LIMIT 1)"

    def shown(self, part: Part, at: str) -> str:
        """The value of a part on the record that holds it."""
        if part.names:
            forms = []
            for cols in part.names:
                cells = [f"{at}.{_q(c)}" for c in cols]
                forms.append(cells[0] if len(cells) == 1 else
                             "TRIM(CONCAT(" + ", ' ', ".join(f"COALESCE({c}, '')" for c in cells) + "))")
            return forms[0] if len(forms) == 1 else \
                "COALESCE(" + ", ".join(f"NULLIF({f}, '')" for f in forms) + ")"
        f = part.field
        if f.store == STORE_ADDRESS:
            e, a, rows = self._address_rows(f, at)
            return f"(SELECT {a}.`name`{rows.removeprefix('SELECT 1')} AND {e}.`primary` = 1 LIMIT 1)"
        if f.store == STORE_FLAG:
            return f"CASE WHEN {self._flag(f, 'isTrue', at)} THEN 1 ELSE 0 END"
        return f"{at}.{_q(f.column)}"

    @staticmethod
    def road(part: Part) -> tuple[Hop, ...]:
        return part.hops + ((part.target,) if part.target else ())

    def value(self, part: Part) -> str:
        return self.through(self.road(part), lambda at: self.shown(part, at))

    def linked_id(self, part: Part) -> str:
        return self.through(self.road(part), lambda at: f"{at}.`id`")

    def met(self, part: Part, leaf: Callable[[str], str]) -> str:
        """``leaf`` of the record that holds the value; not met when a link
        on the way is empty."""
        return self._through(self.road(part), "t0", leaf)

    # -- tests -------------------------------------------------------------

    def filled(self, column: Column, part: Part) -> str:
        def leaf(at: str) -> str:
            x = self.shown(part, at)
            if part.field is not None and part.field.store == STORE_JSON:
                return self._json(part.field, x, "isNotEmpty", None)
            if column.family in ("text", "choice", "link"):
                return f"({x} IS NOT NULL AND {x} <> '')"
            return f"{x} IS NOT NULL"
        return self.met(part, leaf)

    def contains(self, column: Column, part: Part, text: str) -> str:
        def leaf(at: str) -> str:
            x = self.shown(part, at)
            if part.field is not None and part.field.address == "phone":
                # A phone number is kept as +12165550123 and typed in many ways.
                digits = re.sub(r"\D", "", text)
                if digits and not re.search(r"[A-Za-z]", text):
                    return f"{x} LIKE {self.bind('%' + digits + '%')}"
            return f"{x} LIKE {self.bind('%' + _like(text) + '%')} ESCAPE '!'"
        return self.met(part, leaf)

    def filter(self, f: ColumnFilter, kind: str) -> Optional[str]:
        """The filter for one kind of member; None when no member of that
        kind can pass. A kind without the column is blank there."""
        part = f.column.parts.get(kind)
        if part is None:
            return "1 = 1" if f.not_set else None
        ways: list[str] = []
        if f.not_set:
            ways.append(f"NOT {self.filled(f.column, part)}")
        if f.test == "text":
            ways.append(self.contains(f.column, part, f.values[0]))
        elif f.test == "days":
            start, end = f.values
            stamp = f.column.format == "datetime"

            def days(at: str) -> str:
                x = self.shown(part, at)
                if not stamp:
                    return f"({x} >= {self.bind(start.isoformat())} AND {x} <= {self.bind(end.isoformat())})"
                edge = lambda d: (datetime(d.year, d.month, d.day) + timedelta(minutes=self.tz)).strftime("%Y-%m-%d %H:%M:%S")  # noqa: E731
                return f"({x} >= {self.bind(edge(start))} AND {x} < {self.bind(edge(end + timedelta(days=1)))})"
            ways.append(self.met(part, days))
        elif f.test == "numbers":
            low, below = f.values
            ways.append(self.met(part, lambda at: f"({self.shown(part, at)} >= {self.bind(low)} "
                                                  f"AND {self.shown(part, at)} < {self.bind(below)})"))
        elif f.values:
            values = list(f.values)
            if part.target:
                ways.append(self.met(part, lambda at: f"{at}.`id` IN {self.binds(values)}"))
            elif part.field is not None and part.field.store == STORE_JSON:
                ways.append(self.met(part, lambda at: self._json(part.field, self.shown(part, at), "anyOf", values)))
            elif f.column.family == "bool":
                ways.append(self.met(part, lambda at: f"{self.shown(part, at)} = {1 if values == ['yes'] else 0}"))
            else:
                ways.append(self.met(part, lambda at: f"{self.shown(part, at)} IN {self.binds(values)}"))
        return "(" + " OR ".join(ways) + ")" if ways else None

    def word(self, column: Column, part: Part, word: str) -> Optional[str]:
        """Does what the grid shows in this column hold the word? None when
        it never can."""
        if column.family in ("text", "choice", "link"):
            return self.contains(column, part, word)
        if column.family == "multi":
            def held(at: str) -> str:
                x, j = self.shown(part, at), self.alias("j")
                return (f"EXISTS (SELECT 1 FROM JSON_TABLE(IF(JSON_VALID({x}), {x}, '[]'), '$[*]' "
                        f"COLUMNS (`v` TEXT PATH '$')) {j} WHERE {j}.`v` LIKE {self.bind('%' + _like(word) + '%')} ESCAPE '!')")
            return self.met(part, held)
        if column.family == "bool":
            # Two letters inside another word would find every "No".
            if word not in ("yes", "no"):
                return None
            return self.met(part, lambda at: f"{self.shown(part, at)} = {1 if word == 'yes' else 0}")
        if column.family == "number":
            digits = word.lstrip("$").replace(",", "")
            if not re.fullmatch(r"-?\d*\.?\d+|-?\d+\.", digits):
                return None
            return self.met(part, lambda at: f"CAST({self.shown(part, at)} AS CHAR) LIKE {self.bind('%' + digits + '%')}")
        if column.family == "date":
            def day(at: str) -> str:
                x = self.shown(part, at)
                if column.format == "datetime" and self.tz:
                    sign, off = ("-", self.tz) if self.tz > 0 else ("", -self.tz)
                    x = f"ADDTIME({x}, {self.bind(f'{sign}{off // 60:02d}:{off % 60:02d}:00')})"
                return f"DATE_FORMAT({x}, '%b %e, %Y') LIKE {self.bind('%' + _like(word) + '%')} ESCAPE '!'"
            return self.met(part, day)
        return None


def _members_from(kind: str) -> str:
    table = list_fields.table_of(TYPES[kind]["entity"])
    if not list_fields.readable_table(table):
        raise AudienceError("This kind of record cannot be read from the CRM's database.")
    return _q(table)


def member_query(kind: str, ids: Iterable[str], *, read: Iterable[Column] = (), filters: Iterable[ColumnFilter] = (),
                 words: Iterable[str] = (), searched: Iterable[Column] = (), tz_minutes: int = 0) -> Optional[Query]:
    """The members of one kind that pass the filters: ``id``, the values of
    ``read`` as ``v0``, ``v1``, …, and for each word whether a searched column
    holds it as ``w0``, …. None when no member of this kind can pass."""
    b = _Columns(tz_minutes)
    cells = ["t0.`id` AS id"]
    for i, column in enumerate(read):
        part = column.parts.get(kind)
        if part:
            cells.append(f"{b.value(part)} AS v{i}")
    searched = list(searched)
    for i, word in enumerate(words):
        tests = [t for c in searched if c.parts.get(kind) for t in [b.word(c, c.parts[kind], word)] if t]
        cells.append(f"CASE WHEN {' OR '.join(tests) or '1 = 0'} THEN 1 ELSE 0 END AS w{i}")
    where = []
    for f in filters:
        test = b.filter(f, kind)
        if test is None:
            return None
        where.append(test)
    where.append(f"t0.`id` IN {b.binds(ids)}")
    return Query(f"SELECT {', '.join(cells)} FROM {_members_from(kind)} t0 WHERE t0.`deleted` = 0 AND "
                 + " AND ".join(where), b.params)


async def _ask(queries: Iterable[Optional[Query]], settings: Any) -> list[list[dict[str, Any]]]:
    """Run queries, a few at once. When the database does not answer, the
    list says so (``ListUnavailable``); nothing falls back to the CRM's API."""
    from core import crm_db

    gate = asyncio.Semaphore(QUERIES_AT_ONCE)

    async def one(q: Optional[Query]) -> list[dict[str, Any]]:
        if q is None:
            return []
        async with gate:
            return await crm_db.query(q.sql, q.params, settings=settings)
    try:
        return list(await asyncio.gather(*(one(q) for q in queries)))
    except crm_db.CrmDbError as exc:
        raise audience.ListUnavailable(
            audience.MEMBERS_UNAVAILABLE.format(reason=str(exc).rstrip(".") + ".")) from None


def _by_kind(keys: Iterable[str]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for key in keys:
        kind, rid = audience.split_key(key)
        if kind in TYPES and rid:
            out.setdefault(kind, []).append(rid)
    return out


def _batches(keys: Iterable[str]) -> list[tuple[str, list[str]]]:
    return [(kind, ids[i:i + MEMBER_BATCH]) for kind, ids in _by_kind(keys).items()
            for i in range(0, len(ids), MEMBER_BATCH)]


def _cell(column: Column, value: Any) -> Any:
    """A database value as the page and the export take it: text, a number,
    True or False, a list, or None for a blank."""
    if value is None or value == "":
        return None
    if column.family == "multi":
        try:
            items = json.loads(value) if isinstance(value, str) else value
        except ValueError:
            return None
        return [str(v) for v in items if v not in (None, "")] or None if isinstance(items, list) else None
    if column.format == "bool":
        return bool(int(value))
    if column.family == "number":
        number = float(value)
        return int(number) if number.is_integer() else number
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.isoformat()
    text = str(value)
    if column.format == "html":
        from html import unescape

        text = unescape(re.sub(r"<[^>]*>", " ", re.sub(r"(?is)<(style|script)\b.*?</\1>", " ", text)))
        text = " ".join(text.split())
    return text or None


async def member_cells(keys: Iterable[str], columns: list[Column], *, settings: Any = None) -> dict[str, dict[str, Any]]:
    """key -> {column id: value} for the columns the CRM holds. A member the
    CRM no longer holds is not in the answer."""
    read = [c for c in columns if not c.app]
    batches = _batches(keys)
    answers = await _ask([member_query(kind, ids, read=read) for kind, ids in batches], settings)
    return {f"{kind}:{row['id']}": {c.id: _cell(c, row.get(f"v{i}")) for i, c in enumerate(read)}
            for (kind, _ids), rows in zip(batches, answers) for row in rows}


def _folded(text: Any) -> str:
    out = unicodedata.normalize("NFD", str(text))
    return "".join(ch for ch in out if not unicodedata.combining(ch)).casefold()


def _order_value(value: Any) -> Any:
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return _folded(", ".join(value))
    return value if isinstance(value, (int, float)) else _folded(value)


@dataclass(frozen=True)
class Members:
    """Who is on a list, as the application's own database holds it."""
    keyed: dict[str, Optional[int]]           # key -> the Include group that brought it in
    reach: dict[str, Optional[str]]
    sentences: dict[int, str]                 # the Include groups, in words

    def app_value(self, column: Column, key: str) -> Any:
        """The value of a column the application holds itself."""
        if column.key == BROUGHT_IN:
            return self.sentences.get(self.keyed.get(key) or 0)
        if column.key in REACH_COLUMNS:
            letters = self.reach.get(key)
            return None if letters is None else REACH_COLUMNS[column.key] in letters
        return TYPES.get(audience.split_key(key)[0], {}).get("one")


async def members_in_order(who: Members, columns: list[Column], *, sort: Iterable[tuple[str, str]] = (),
                           search: str = "", filters: Iterable[ColumnFilter] = (), tz_minutes: int = 0,
                           settings: Any = None) -> list[str]:
    """The keys the filters and the search leave, in the order asked for:
    by the sort, blanks last either way, then by key as the page always was.
    The database is asked only for what the filters, the search and the sort
    need, and not at all without them."""
    by_id = {c.id: c for c in columns}
    order = [(by_id[c], d) for c, d in sort]
    words = [w for w in _folded(search).split() if w][:10]
    filters = list(filters)
    kinds = [f for f in filters if f.column.key == "type"]
    asked = [f for f in filters if not f.column.app]
    keys = [k for k in sorted(who.keyed) if all(audience.split_key(k)[0] in f.values for f in kinds)]
    read = [c for c, _d in order if not c.app]
    values: dict[str, dict[str, Any]] = {}
    if words or asked or read:
        # A word may also be in a column the application holds.
        app_columns = [c for c in columns if c.key in ("type", BROUGHT_IN)]
        batches = _batches(keys)
        searched = [c for c in columns if not c.app]
        answers = await _ask([member_query(kind, ids, read=read, filters=asked, words=words, searched=searched,
                                           tz_minutes=tz_minutes) for kind, ids in batches], settings)
        said: dict[tuple[str, Any], str] = {}
        for (kind, _ids), rows in zip(batches, answers):
            for row in rows:
                key = f"{kind}:{row['id']}"
                if words and not all(row[f"w{i}"] for i in range(len(words))):
                    at = (kind, who.keyed.get(key))
                    if at not in said:
                        said[at] = _folded(" ".join(str(who.app_value(c, key) or "") for c in app_columns))
                    if not all(row[f"w{i}"] or word in said[at] for i, word in enumerate(words)):
                        continue
                values[key] = {c.id: _cell(c, row.get(f"v{i}")) for i, c in enumerate(read)}
        if words or asked:
            keys = [k for k in keys if k in values]
    for column, direction in reversed(order):       # stable, the least significant first
        held = {k: who.app_value(column, k) if column.app else values.get(k, {}).get(column.id) for k in keys}
        blank = [k for k in keys if held[k] is None]
        filled = [k for k in keys if held[k] is not None]
        if column.family == _REACH_FAMILY:
            filled.sort(key=lambda k: not held[k], reverse=direction == "desc")      # reachable first going up
        else:
            filled.sort(key=lambda k: _order_value(held[k]), reverse=direction == "desc")
        keys = filled + blank
    return keys


# --- what the filters offer ---------------------------------------------------------

def number_steps(low: float, high: float, *, money: bool = False, commas: bool = True) -> list[dict[str, str]]:
    """A few round ranges over the numbers a list holds. A value is
    "<from>~<below>"."""
    whole = float(low).is_integer() and float(high).is_integer() and not money
    size = max((high - low) / 5, 1 if whole else 1e-9)
    if high == low:
        step = 1.0
    else:
        ten = 10 ** math.floor(math.log10(size))
        step = next(m * ten for m in (1, 2, 5, 10) if m * ten >= size - 1e-12)
    say = lambda n: ("-" if n < 0 else "") + ("$" if money else "") + format(abs(n), ",.10g" if commas else ".10g")  # noqa: E731
    out, i = [], math.floor(low / step)
    while round(i * step, 9) <= high:
        a, b = round(i * step, 9), round((i + 1) * step, 9)
        words = f"{say(a)} to under {say(b)}" if not whole else say(a) if step == 1 else f"{say(a)} to {say(b - 1)}"
        out.append({"value": f"{a:.10g}~{b:.10g}", "label": words})
        i += 1
    return out


async def filter_choices(who: Members, columns: list[Column], *, settings: Any = None) -> dict[str, dict[str, Any]]:
    """What the panel cannot know from the columns alone, per column id:
    ``blank`` (some member has no value, so "Not set" is offered), ``options``
    (the ranges of a number, the records of a link) and ``many`` (too many
    different linked records for tick boxes). Type offers the kinds on the list."""
    asked = [c for c in columns if not c.app and c.family in ("choice", "multi", "number", "link")]
    batches = _batches(who.keyed)
    out: dict[str, dict[str, Any]] = {c.id: {"blank": any(kind not in c.parts for kind, _ids in batches)} for c in asked}
    here = _by_kind(who.keyed)
    out["type"] = {"options": [{"value": t, "label": TYPES[t]["one"]} for t in TYPES if t in here]}
    if not asked or not batches:
        return out
    queries: list[Query] = []
    links: list[Column] = []
    for kind, ids in batches:
        b = _Columns()
        cells = []
        for i, c in enumerate(asked):
            part = c.parts.get(kind)
            if part:
                cells.append(f"MAX(CASE WHEN {b.filled(c, part)} THEN 0 ELSE 1 END) AS b{i}")
                if c.family == "number":
                    cells += [f"MIN({b.value(part)}) AS n{i}", f"MAX({b.value(part)}) AS x{i}"]
        if cells:
            queries.append(Query(f"SELECT {', '.join(cells)} FROM {_members_from(kind)} t0 WHERE t0.`deleted` = 0 "
                                 f"AND t0.`id` IN {b.binds(ids)}", b.params))
    figures = len(queries)
    for kind, ids in batches:
        for c in asked:
            part = c.parts.get(kind)
            if part and part.target:
                b = _Columns()
                queries.append(Query(f"SELECT DISTINCT {b.linked_id(part)} AS id, {b.value(part)} AS name "
                                     f"FROM {_members_from(kind)} t0 WHERE t0.`deleted` = 0 AND "
                                     f"t0.`id` IN {b.binds(ids)} LIMIT {LINKED_CHOICES + 2}", b.params))
                links.append(c)
    answers = await _ask(queries, settings)
    for i, c in enumerate(asked):
        got = [row for rows in answers[:figures] for row in rows]
        out[c.id]["blank"] = out[c.id]["blank"] or any(row.get(f"b{i}") for row in got)
        if c.family == "number":
            low = [float(row[f"n{i}"]) for row in got if row.get(f"n{i}") is not None]
            high = [float(row[f"x{i}"]) for row in got if row.get(f"x{i}") is not None]
            out[c.id]["options"] = number_steps(min(low), max(high), money=c.format == "money",
                                                   commas=c.format != "plain") if low else []
    named: dict[str, dict[str, str]] = {}
    for c, rows in zip(links, answers[figures:]):
        named.setdefault(c.id, {}).update({row["id"]: row["name"] for row in rows if row["id"] and row["name"]})
    for c in asked:
        if c.family == "link":
            found = named.get(c.id, {})
            out[c.id]["many"] = len(found) > LINKED_CHOICES
            out[c.id]["options"] = [] if out[c.id]["many"] else [
                {"value": v, "label": n} for v, n in sorted(found.items(), key=lambda x: _folded(x[1]))]
    return out
