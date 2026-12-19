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

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Iterator, Optional

from . import audience, list_fields
from .audience import NO_TYPE, OPERATORS, STEP_CAP, TYPES, AudienceError, _as_list, _date, _number
from .list_fields import (ADDRESS_TABLES, STORE_ADDRESS, STORE_COLUMN, STORE_FLAG, STORE_JSON, STORE_LINK,
                          Catalogue, Field, Hop, Resolved)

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
