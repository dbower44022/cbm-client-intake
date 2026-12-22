"""Long lists of ids or addresses in one CRM read (#162).

EspoCRM's list calls are GETs: every value of an ``in`` filter rides in the
web address, about 50 characters an id once encoded. A web server refuses an
address over about 8,000 characters with HTTP 414, so a read naming more than
about 150 ids fails whole. On Cleveland's CRM that took every awaiting-reply
mark off a grid (12-22-26).

A read whose list can grow with a chapter's data goes through here:

* :func:`split_where` turns one filter into several, each short enough, whose
  results together are the results of the one;
* :func:`over_parts` runs a read for each part, a few at a time;
* :func:`list_all` does both and pages, for the plain case;
* :func:`and_groups` and :func:`fitting` serve a filter long because it has
  many conditions, not many values (a search of several words);
* :func:`batches` cuts a list of values that a caller reads batch by batch.

A list with a fixed bound (statuses, record types) needs none of this.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable, Iterable, Optional
from urllib.parse import quote

from .espo import _encode_where_clause

log = logging.getLogger("cbm_intake.long_lists")

#: The most characters the filters may take in the address. The usual server
#: limit is 8,192 for the whole request line; the rest is room for the path,
#: the ``select`` list and the sort.
SAFE_LENGTH = 5500
#: Values in one batch, however short they are.
MOST_VALUES = 100
#: Reads in flight at once for one question.
AT_ONCE = 4
#: The CRM's own page limit; a larger page is a 403.
PAGE = 200

# A filter that is met by ANY of its values: cutting its list and joining the
# answers changes nothing. ("notIn" is not one: each part would let through
# what another part names.)
_ANY_OF = frozenset({"in", "or", "arrayAnyOf", "linkedWith"})


def _clause_length(clause: dict[str, Any]) -> int:
    return sum(len(quote(k, safe="")) + len(quote(v, safe="")) + 2
               for k, v in _encode_where_clause("where[00]", clause))


def where_length(where: Optional[Iterable[dict[str, Any]]]) -> int:
    """The characters these filters take in the web address."""
    return sum(_clause_length(c) for c in where or [])


def _pack(clause: dict[str, Any], room: int) -> list[dict[str, Any]]:
    """``clause`` cut into clauses of at most ``room`` characters each; a
    single value longer than that stands alone."""
    def of(values: list[Any]) -> dict[str, Any]:
        # An "or" of one alternative is that alternative, which can then be
        # cut in its turn.
        return values[0] if clause["type"] == "or" and len(values) == 1 else {**clause, "value": values}

    empty = _clause_length({**clause, "value": []})
    out: list[dict[str, Any]] = []
    held: list[Any] = []
    length = empty
    for value in clause["value"]:
        # Measured at a two-figure position, the longest a batch reaches.
        size = _clause_length({**clause, "value": [value]}) - empty + 1
        if held and (length + size > room or len(held) >= MOST_VALUES):
            out.append(of(held))
            held, length = [], empty
        held.append(value)
        length += size
    if held:
        out.append(of(held))
    return out


def split_where(where: Optional[list[dict[str, Any]]]) -> list[list[dict[str, Any]]]:
    """``where`` as one or more filters, each safe in a web address. A record
    meets ``where`` exactly when it meets at least one of them; it can meet
    more than one only through a filter on a list-valued field, a link, or an
    "or". A short ``where`` comes back as it is, alone."""
    where = list(where or [])
    total = where_length(where)
    if total <= SAFE_LENGTH:
        return [where]
    cuttable = [i for i, c in enumerate(where)
                if c.get("type") in _ANY_OF and isinstance(c.get("value"), (list, tuple)) and len(c["value"]) > 1]
    if not cuttable:
        return [where]          # nothing here can be cut; the CRM answers for itself
    at = max(cuttable, key=lambda i: _clause_length(where[i]))
    size = _clause_length(where[at])
    # Always less than the clause itself, so every turn makes progress.
    room = min(max(SAFE_LENGTH - (total - size), SAFE_LENGTH // 2), size - 1)
    return [part for piece in _pack(where[at], room)
            for part in split_where([*where[:at], piece, *where[at + 1:]])]


def and_groups(where: Iterable[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """``where`` as groups of conditions: a record meets ``where`` exactly when
    it meets EVERY group. The short conditions ride with every group, so each
    read stays narrow. A group is short enough unless one condition alone is
    too long, which :func:`split_where` then cuts."""
    distinct: list[dict[str, Any]] = []
    for clause in where:
        if clause not in distinct:
            distinct.append(clause)
    if where_length(distinct) <= SAFE_LENGTH:
        return [distinct]
    riders = fitting(distinct, SAFE_LENGTH // 4)
    groups: list[list[dict[str, Any]]] = []
    for clause in distinct:
        if clause in riders:
            continue
        if groups and where_length(groups[-1]) + _clause_length(clause) <= SAFE_LENGTH:
            groups[-1].append(clause)
        else:
            groups.append([*riders, clause])
    return groups


def fitting(where: Iterable[dict[str, Any]], room: int = SAFE_LENGTH) -> list[dict[str, Any]]:
    """As many of the conditions as fit in ``room``, shortest first: one safe
    filter that every record meeting ``where`` also meets."""
    out: list[dict[str, Any]] = []
    for clause in sorted(where, key=_clause_length):
        if where_length(out) + _clause_length(clause) > room:
            break
        out.append(clause)
    return out


def batches(values: Iterable[Any], kind: str = "in", attribute: str = "emailAddress") -> list[list[Any]]:
    """``values`` cut into lists that are each safe as one filter, for a caller
    that works batch by batch. Addresses and names differ in length, so a
    fixed number of them is no guarantee."""
    values = list(values)
    if not values:
        return []
    return [list(c["value"]) for c in _pack({"type": kind, "attribute": attribute, "value": values}, SAFE_LENGTH)]


async def over_parts(
    where: Optional[list[dict[str, Any]]],
    read: Callable[[list[dict[str, Any]]], Awaitable[Any]],
    *, keep_going: str = "",
) -> list[Any]:
    """``read(part)`` for each safe part of ``where``, at most ``AT_ONCE`` at
    a time, in order. A failure is raised, unless ``keep_going`` names the
    work: then it is logged under that name and the other parts' answers are
    returned."""
    parts = split_where(where)
    gate = asyncio.Semaphore(AT_ONCE)

    async def one(part: list[dict[str, Any]]) -> Any:
        async with gate:
            return await read(part)

    answers = await asyncio.gather(*(one(p) for p in parts), return_exceptions=True)
    out = []
    for n, answer in enumerate(answers, start=1):
        if isinstance(answer, BaseException):
            if not keep_going or not isinstance(answer, Exception):
                raise answer
            log.warning("%s: part %d of %d not read: %s", keep_going, n, len(parts), answer)
            continue
        out.append(answer)
    return out


async def list_all(client: Any, entity: str, *, where: list[dict[str, Any]], select: str,
                   keep_going: str = "", **kw: Any) -> list[dict[str, Any]]:
    """Every record that meets ``where``, once each, however long its lists
    are. The records come part by part: a caller that needs an order sorts
    them itself."""
    async def read(part: list[dict[str, Any]]) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        while True:
            page = await client.list(entity, where=part, select=select, max_size=PAGE,
                                     **({"offset": len(rows)} if rows else {}), **kw)
            batch = page.get("list") or []
            rows.extend(batch)
            if len(batch) < PAGE:
                return rows

    found: dict[Any, dict[str, Any]] = {}
    for rows in await over_parts(where, read, keep_going=keep_going):
        for row in rows:
            found.setdefault(row.get("id") or id(row), row)
    return list(found.values())
