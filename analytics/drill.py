"""Drill-down: the records behind a figure, a bar or a slice
(prds/analytics-upgrade-plan.md, AU5).

**Whose access.** An organisation-wide figure is computed with the
organisation-wide key, but the records behind it are read with the VIEWER's
own CRM access, and the list says how many records lie outside it ("14
records; none are within your access"). A page's author may name teams that
see full lists on that page (the page's ``full_list_teams`` option), read
with the organisation-wide key; CRM administrators always see full lists. A
record tab's drill-down is always read as the viewer, as its figures are.

**Which records.** A builder metric's records are its own where clauses
(``builder.base_filters``, the very ones its figure uses) narrowed to what
was clicked: a bar's value, a trend point's days, a ranked person. A built-in
metric with a builder definition reads through that definition. A figure
calculated in code that cannot name its records still answers the click, in
words (:data:`CANNOT_NAME`), never a missing control.

**What a row shows.** The CRM's own list layout for the record type, read
live; each row opens the record's page in the applications
(``analytics/links.py``), never the CRM.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any, Optional

from core.espo import EspoError, is_forbidden

from . import baselines, crm
from .builder import RANK_VIA_BATCH, _range_filters, base_filters
from .links import add_links, parent_fields
from .registry import MetricContext, MetricSpec, TimeRange

log = logging.getLogger("cbm_intake.analytics.drill")

PAGE_SIZE = 100       # rows per page of a drill-down list (the CRM allows 200)
CANNOT_NAME = ("This figure is calculated in code from several sources, so it cannot "
               "list the records behind it. Ask an analytics author for a metric "
               "built in the metric builder if you need the records.")
COMENTOR_NOTE = ("This ranking also credits co-mentors. The list shows the records where "
                 "this person is the lead mentor.")
NO_CRM = "The records cannot be read on this deployment: it has no CRM connection."


class CannotDrill(Exception):
    """The figure cannot name its records; the message says why."""


@dataclass
class Query:
    entity: str
    where: list[dict[str, Any]]
    # Ids the records' links must be among, when a ranking follows two links
    # or a filter reaches through a link: [(attribute, ids)]. A request line
    # has a limit, so they are read in batches (one list) or narrowed while
    # reading (more than one).
    id_sets: list[tuple[str, list[str]]] = field(default_factory=list)
    note: str = ""
    subtitle: str = ""


async def _field_type(espo, entity: str, field_name: str) -> str:
    try:
        d = await espo.metadata(f"entityDefs.{entity}.fields.{field_name}")
    except Exception:  # noqa: BLE001 — assume a datetime
        return "datetime"
    return (d or {}).get("type") or "datetime" if isinstance(d, dict) else "datetime"


async def query_for(spec: MetricSpec, item: dict[str, Any], ctx: MetricContext,
                    *, meta_espo=None) -> Query:
    """The records behind one click on a panel of ``spec``. Raises
    :class:`CannotDrill` when the figure cannot name them."""
    row = spec.drill_row()
    if row is None:
        raise CannotDrill(CANNOT_NAME)
    defn = row.get("definition") or {}
    agg = defn.get("aggregation") or {}
    kind = agg.get("kind")
    if kind in ("ratio", "funnel"):
        # A ratio opens its numerator's records, a funnel step its own metric's
        # (AU8); the caller, which knows the library, resolves them.
        raise CannotDrill(kind)
    entity = row.get("entity")
    where = base_filters(row, ctx)
    q = Query(entity, where)
    meta_espo = meta_espo or ctx.espo
    tr = ctx.time_range
    item = item or {}

    if kind == "group_by" and agg.get("field2"):
        # A cell of a grouping by two fields (AU8): its row and its column.
        for fld, val in ((agg.get("field"), item.get("label")), (agg.get("field2"), item.get("col"))):
            if val is None:
                continue
            q.where.append({"type": "isNull", "attribute": fld} if val == "(none)"
                           else {"type": "equals", "attribute": fld, "value": str(val)})
        q.subtitle = " · ".join(str(v) for v in (item.get("label"), item.get("col")) if v is not None)
    elif kind == "group_by":
        fld = agg.get("field")
        if item.get("label") is not None:
            label = str(item["label"])
            if label == "Other" and item.get("shown"):
                shown = [s for s in item["shown"] if s not in ("Other", "(none)")]
                q.where.append({"type": "notIn", "attribute": fld, "value": shown})
                q.subtitle = "Other"
            elif label == "(none)":
                q.where.append({"type": "isNull", "attribute": fld})
                q.subtitle = "(none)"
            else:
                q.where.append({"type": "equals", "attribute": fld, "value": label})
                q.subtitle = label
    elif kind == "bucket":
        tf = row.get("time_field") or defn.get("time_field") or "createdAt"
        ftype = await _field_type(meta_espo, entity, tf)
        if item.get("bucket") or item.get("start"):
            span = baselines.point_span(item, tr) if tr is not None else None
            if span is not None:
                sub = TimeRange("drill", "", _day(span.start), _last(span.end), "day")
                q.where += _range_filters(tf, "date" if ftype == "date" else "datetime", sub)
                q.subtitle = item.get("label") or span.label()
        elif tr is not None:
            q.where += _range_filters(tf, "date" if ftype == "date" else "datetime", tr)
    elif kind == "rank":
        by = agg.get("by") or []
        by = [by] if isinstance(by, str) else list(by)
        tf = agg.get("time_field")
        if tf:
            q.where += _range_filters(tf, agg.get("time_field_type") or "datetime", tr)
        pid = item.get("id")
        if pid:
            q.subtitle = item.get("label") or ""
            if len(by) == 1:
                q.where.append({"type": "equals", "attribute": by[0] + "Id", "value": pid})
            else:
                via = agg.get("via_entity")
                recs = await crm.sweep(ctx.espo, via, "id",
                                       where=[{"type": "equals", "attribute": by[1] + "Id",
                                               "value": pid}])
                q.id_sets.append((by[0] + "Id", [r["id"] for r in recs if r.get("id")]))
            if agg.get("credit_comentors"):
                q.note = COMENTOR_NOTE
    elif kind == "list":
        pass
    # count / sum / avg: the metric's own where clauses are the records.
    return q


def _day(d):
    from . import fiscal
    return fiscal.day_start(d)


def _last(d):
    from . import fiscal
    return fiscal.day_last_moment(d)


# --- reading -------------------------------------------------------------------------

async def _all(espo, q: Query, select: str) -> list[dict[str, Any]]:
    """Every record of a query with id lists: the first list in batches, the
    rest applied while reading."""
    attr, ids = q.id_sets[0]
    rest = [(a, set(i)) for a, i in q.id_sets[1:]]
    sel = ",".join(dict.fromkeys(select.split(",") + [a for a, _ in rest]))
    rows: list[dict[str, Any]] = []
    for i in range(0, len(ids), RANK_VIA_BATCH):
        rows += await crm.sweep(espo, q.entity, sel, where=q.where + [
            {"type": "in", "attribute": attr, "value": ids[i:i + RANK_VIA_BATCH]}])
    return [r for r in rows if all(r.get(a) in s for a, s in rest)]


async def _count(espo, q: Query) -> int:
    if not q.id_sets:
        return await crm.count(espo, q.entity, q.where)
    if len(q.id_sets) == 1:
        attr, ids = q.id_sets[0]
        n = 0
        for i in range(0, len(ids), RANK_VIA_BATCH):
            n += await crm.count(espo, q.entity, q.where + [
                {"type": "in", "attribute": attr, "value": ids[i:i + RANK_VIA_BATCH]}])
        return n
    return len(await _all(espo, q, "id"))


async def _page(espo, q: Query, select: str, offset: int, limit: int,
                order_by: str) -> tuple[list[dict[str, Any]], int]:
    """One page of records and the total, read with ``espo``."""
    if not q.id_sets:
        env = await espo.list(q.entity, where=q.where, select=select, max_size=limit,
                              offset=offset, order_by=order_by, order="desc")
        return env.get("list") or [], int(env.get("total") or 0)
    rows = await _all(espo, q, select)
    rows.sort(key=lambda r: r.get(order_by) or "", reverse=True)
    return rows[offset:offset + limit], len(rows)


async def columns_for(espo, entity: str) -> tuple[list[dict[str, Any]], str]:
    """The CRM's list layout for the record type, as table columns, and the
    select that reads them. Falls back to the name and created date."""
    try:
        layout = await espo.layout(entity, "list") or []
    except Exception as exc:  # noqa: BLE001 — the name column always works
        log.warning("drill: list layout of %s unreadable: %s", entity, exc)
        layout = []
    try:
        labels = ((await espo.i18n(entity)) or {}).get(entity, {}).get("fields") or {}
    except Exception:  # noqa: BLE001
        labels = {}
    try:
        defs = await espo.metadata(f"entityDefs.{entity}.fields") or {}
    except Exception:  # noqa: BLE001
        defs = {}
    names = [i.get("name") for i in layout if isinstance(i, dict) and i.get("name")]
    if "name" not in names:
        names = ["name"] + names
    if len(names) == 1:
        names.append("createdAt")
    cols = []
    select = ["id", "name"]
    for n in names:
        d = defs.get(n) if isinstance(defs.get(n), dict) else {}
        ftype = d.get("type") or ("datetime" if n in ("createdAt", "modifiedAt") else "varchar")
        cols.append({"key": n, "label": labels.get(n) or _humanize(n), "type": ftype,
                     "link": "record" if n == "name" else None})
        select += [n, n + "Name"]
        if ftype in ("currency",):
            select.append(n + "Currency")
    select += parent_fields(entity)
    return cols, ",".join(dict.fromkeys(select))


def _humanize(name: str) -> str:
    import re

    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name).replace("_", " ").strip()
    return s[:1].upper() + s[1:] if s else name


def _cell(rec: dict[str, Any], name: str) -> Any:
    if rec.get(name) is not None:
        return rec[name]
    for suffix in ("Name",):
        if rec.get(name + suffix) is not None:
            return rec[name + suffix]
    return None


@dataclass
class Listing:
    entity: str
    columns: list[dict[str, Any]]
    rows: list[dict[str, Any]]
    total: int                    # records in the list the viewer sees
    outside: Optional[int]        # records behind the figure the viewer cannot see
    read_as: str                  # "viewer" | "full"
    offset: int
    next_offset: Optional[int]
    note: str = ""
    subtitle: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def heading(self) -> str:
        n = self.total + (self.outside or 0)
        words = f"{n} record{'s' if n != 1 else ''}"
        if self.read_as == "full" or not self.outside:
            return words
        if self.total == 0:
            return f"{words}; none are within your access"
        return f"{words}; {self.total} within your access"

    def payload(self) -> dict[str, Any]:
        return {"entity": self.entity, "columns": self.columns, "rows": self.rows,
                "total": self.total, "outside": self.outside, "readAs": self.read_as,
                "offset": self.offset, "nextOffset": self.next_offset,
                "heading": self.heading(), "note": self.note, "subtitle": self.subtitle}


async def read(q: Query, *, reader, org_espo, full: bool, offset: int = 0,
               limit: int = PAGE_SIZE, all_rows: bool = False) -> Listing:
    """Read a query's records with ``reader`` (the viewer's client, or the
    organisation-wide one for a full list), and count those outside the
    viewer's access with ``org_espo``. ``all_rows`` reads every record, for an
    export."""
    cols, select = await columns_for(reader, q.entity)
    order_by = "createdAt"
    try:
        if all_rows:
            if q.id_sets:
                rows, total = await _page(reader, q, select, 0, crm.SWEEP_PAGE * crm.SWEEP_MAX_PAGES,
                                          order_by)
            else:
                rows = await crm.sweep(reader, q.entity, select, where=q.where,
                                       order_by=order_by, order="desc")
                total = len(rows)
        else:
            rows, total = await _page(reader, q, select, offset, limit, order_by)
    except EspoError as exc:
        if not is_forbidden(exc):
            raise
        rows, total = [], 0      # none of these records is within the viewer's access
    outside = None
    if not full and org_espo is not None:
        try:
            outside = max(0, await _count(org_espo, q) - total)
        except Exception as exc:  # noqa: BLE001 — the list still shows
            log.warning("drill: the full count failed: %s", exc)
    out = []
    for r in rows:
        item = {c["key"]: _cell(r, c["key"]) for c in cols}
        item["entity"] = q.entity
        item["recordId"] = r.get("id")
        item.update({f: r.get(f) for f in parent_fields(q.entity) if r.get(f)})
        out.append(item)
    add_links(out)
    nxt = None if all_rows or offset + len(rows) >= total else offset + len(rows)
    return Listing(q.entity, cols, out, total, outside, "full" if full else "viewer",
                   offset, nxt, q.note, q.subtitle)
