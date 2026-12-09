"""Dashboard filters (prds/analytics-upgrade-plan.md, AU7).

A page's author chooses the filters it offers (the page's ``filters``
option): each names a record type and one of its fields, an option list, a
yes-or-no field or a link (for example Industry on Company, Mentor on
Engagement, Referring partner on Engagement). Each appears as a drop-down
list at the top of the page and narrows every panel at once. Viewers cannot
add filters of their own.

**Reach.** A filter reaches a panel's records directly, when they are the
filter's record type, or through one link, when they link to it (a
Sessions panel is filtered by an Engagement field through its engagement), as
rankings do (RK3). A panel it cannot reach, or a figure calculated in code,
says "Not filtered by …".

**Computing.** A filtered figure is computed when viewed, never cached: the
metric's builder row (its own, or a built-in's definition) with the filter's
clauses added. Through a link, the filter first reads the ids of the linked
records it keeps; a short list rides the query, a long one is applied while
the records are read (:class:`NarrowedEspo`). Comparisons still apply; a
baseline is hidden while any filter is set.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field, replace
from typing import Any, Optional

from . import crm
from .builder import RANK_VIA_BATCH, builder_spec
from .registry import MetricContext, MetricSpec

log = logging.getLogger("cbm_intake.analytics.filters")

KINDS = ("enum", "multiEnum", "bool", "link")
OPTIONS_MAX = 200          # link choices read for a filter that offers every record
ID_RE = re.compile(r"^[A-Za-z0-9]{1,32}$")
URL_PREFIX = "f."          # a filter's value rides the address as ?f.<key>=<value>


@dataclass
class Filter:
    key: str
    label: str
    entity: str
    field: str
    kind: str
    values: list[dict[str, str]] = field(default_factory=list)   # narrowed list, or empty
    default: str = ""

    def clause(self, value: str) -> dict[str, Any]:
        """The where clause on the filter's own record type."""
        if self.kind == "link":
            return {"type": "equals", "attribute": self.field + "Id", "value": value}
        if self.kind == "bool":
            return {"type": "isTrue" if value == "true" else "isFalse", "attribute": self.field}
        if self.kind == "multiEnum":
            return {"type": "arrayAnyOf", "attribute": self.field, "value": [value]}
        return {"type": "equals", "attribute": self.field, "value": value}


def parse(raw: Any) -> list[Filter]:
    """A page's stored filters; malformed entries are left out."""
    out = []
    for f in raw or []:
        if not isinstance(f, dict):
            continue
        key, entity, fld, kind = (str(f.get(k) or "") for k in ("key", "entity", "field", "kind"))
        if not (key and entity and fld and kind in KINDS):
            continue
        vals = [{"value": str(v.get("value")), "label": str(v.get("label") or v.get("value"))}
                for v in (f.get("values") or []) if isinstance(v, dict) and v.get("value") not in (None, "")]
        out.append(Filter(key, str(f.get("label") or fld), entity, fld, kind, vals,
                          str(f.get("default") or "")))
    return out


def check(raw: Any, entities: set[str]) -> list[dict[str, Any]]:
    """The page editor's filters, checked for storing. Raises ValueError."""
    out, seen = [], set()
    for i, f in enumerate(raw or [], start=1):
        if not isinstance(f, dict):
            raise ValueError(f"Filter {i} is not readable.")
        entity, fld, kind = str(f.get("entity") or ""), str(f.get("field") or ""), str(f.get("kind") or "")
        label = str(f.get("label") or "").strip()
        if entity not in entities:
            raise ValueError(f"Filter {i} needs a record type.")
        if not fld or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", fld):
            raise ValueError(f"Filter {i} needs a field.")
        if kind not in KINDS:
            raise ValueError(f"Filter {i}: the field must be an option list, a yes-or-no field or a link.")
        if not label:
            raise ValueError(f"Filter {i} needs a label.")
        key = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_") or f"f{i}"
        while key in seen:
            key += "_"
        seen.add(key)
        vals = [{"value": str(v.get("value")), "label": str(v.get("label") or v.get("value"))}
                for v in (f.get("values") or []) if isinstance(v, dict) and str(v.get("value") or "")]
        default = str(f.get("default") or "")
        if default and vals and default not in {v["value"] for v in vals}:
            raise ValueError(f"The default of “{label}” is not one of the values it offers.")
        out.append({"key": key, "label": label, "entity": entity, "field": fld, "kind": kind,
                    "values": vals, "default": default})
    return out


def chosen(filters: list[Filter], asked: dict[str, str], *, use_defaults: bool) -> dict[str, str]:
    """The value each filter takes: what the address asks (an empty value is
    "All"), else its default on a first view."""
    out = {}
    for f in filters:
        if f.key in asked:
            v = asked[f.key]
        elif use_defaults:
            v = f.default
        else:
            v = ""
        if v:
            out[f.key] = v
    return out


def valid_value(f: Filter, value: str, options: list[dict[str, str]]) -> bool:
    if f.values:
        return value in {v["value"] for v in f.values}
    if f.kind == "link":
        return bool(ID_RE.match(value))
    if f.kind == "bool":
        return value in ("true", "false")
    return not options or value in {o["value"] for o in options}


async def options_for(f: Filter, espo) -> list[dict[str, str]]:
    """What the filter's drop-down offers: the author's narrowed list, else
    every option, Yes and No, or the linked records (first 200 by name)."""
    if f.values:
        return list(f.values)
    if f.kind == "bool":
        return [{"value": "true", "label": "Yes"}, {"value": "false", "label": "No"}]
    if espo is None:
        return []
    try:
        if f.kind == "link":
            spec = await espo.metadata(f"entityDefs.{f.entity}.links.{f.field}")
            target = spec.get("entity") if isinstance(spec, dict) else None
            if not target:
                return []
            env = await espo.list(target, select="id,name", max_size=OPTIONS_MAX,
                                  order_by="name", order="asc")
            return [{"value": r["id"], "label": r.get("name") or r["id"]}
                    for r in env.get("list") or [] if r.get("id")]
        d = await espo.metadata(f"entityDefs.{f.entity}.fields.{f.field}")
        opts = (d or {}).get("options") if isinstance(d, dict) else None
        return [{"value": str(o), "label": str(o)} for o in opts or [] if str(o)]
    except Exception as exc:  # noqa: BLE001 — a filter with no choices still shows
        log.warning("analytics filter %s: options unreadable: %s", f.key, exc)
        return []


# --- reaching a panel -----------------------------------------------------------------

async def link_to(espo, entity: str, target: str) -> Optional[str]:
    """The one belongsTo link on ``entity`` that reaches ``target``, or None
    when there is none or more than one (an ambiguous reach is not guessed)."""
    try:
        links = await espo.metadata(f"entityDefs.{entity}.links") or {}
    except Exception:  # noqa: BLE001
        return None
    hits = [name for name, d in links.items()
            if isinstance(d, dict) and d.get("type") == "belongsTo" and d.get("entity") == target]
    return hits[0] if len(hits) == 1 else None


@dataclass
class Narrowing:
    """How the active filters narrow one panel's records."""

    clauses: list[dict[str, Any]] = field(default_factory=list)
    id_sets: list[tuple[str, list[str]]] = field(default_factory=list)   # long lists of ids
    applied: list[str] = field(default_factory=list)
    missed: list[str] = field(default_factory=list)


async def narrowing(entity: Optional[str], active: list[tuple[Filter, str]], espo) -> Narrowing:
    """The clauses that narrow ``entity``'s records by every active filter,
    and the labels of the filters that cannot reach them."""
    n = Narrowing()
    for f, value in active:
        if not entity:
            n.missed.append(f.label)
            continue
        if entity == f.entity:
            n.clauses.append(f.clause(value))
            n.applied.append(f.label)
            continue
        link = await link_to(espo, entity, f.entity)
        if link is None:
            n.missed.append(f.label)
            continue
        ids = [r["id"] for r in await crm.sweep(espo, f.entity, "id", where=[f.clause(value)])
               if r.get("id")]
        if len(ids) <= RANK_VIA_BATCH:
            # An empty list matches nothing: no linked record has the value.
            n.clauses.append({"type": "in", "attribute": link + "Id", "value": ids or ["-none-"]})
        else:
            n.id_sets.append((link + "Id", ids))
        n.applied.append(f.label)
    return n


class NarrowedEspo:
    """A CRM client whose reads of one record type keep only the records whose
    link is one of a long list of ids. The records are read once, narrowed,
    and served a page at a time, so a count and a sweep both see the narrowed
    set. Every other read passes through."""

    def __init__(self, inner, entity: str, id_sets: list[tuple[str, list[str]]]):
        self._inner = inner
        self._entity = entity
        self._sets = [(a, set(ids)) for a, ids in id_sets]
        self._memo: dict[str, list[dict[str, Any]]] = {}

    def __getattr__(self, name):
        return getattr(self._inner, name)

    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0,
                   order_by=None, order=None, **kw):
        if entity != self._entity:
            return await self._inner.list(entity, where=where, select=select, max_size=max_size,
                                          offset=offset, order_by=order_by, order=order, **kw)
        import json

        extra = [a for a, _ in self._sets]
        sel = ",".join(dict.fromkeys((select or "id").split(",") + extra + ["id"]))
        k = json.dumps([where, sel, order_by, order], sort_keys=True, default=str)
        if k not in self._memo:
            rows = await crm.sweep(self._inner, entity, sel, where=where, order_by=order_by, order=order)
            self._memo[k] = [r for r in rows if all(r.get(a) in ids for a, ids in self._sets)]
        rows = self._memo[k]
        return {"total": len(rows), "list": rows[offset:offset + max_size]}


async def narrow_spec(spec: MetricSpec, ctx: MetricContext, active: list[tuple[Filter, str]],
                      lookup=None) -> tuple[Optional[MetricSpec], MetricContext, Narrowing]:
    """The spec and context that compute ``spec`` narrowed by the active
    filters, live. ``None`` when no filter reaches it (the panel keeps its
    own figure and says "Not filtered by …")."""
    row = spec.drill_row()
    agg = ((row or {}).get("definition") or {}).get("aggregation") or {}
    if row is not None and agg.get("kind") in ("ratio", "funnel"):
        # Built from other metrics (AU8): each part is narrowed on its own.
        n = Narrowing(applied=[f.label for f, _ in active])
        return replace(spec, cache_mode="live"), replace(ctx, filters=active, lookup=lookup), n
    entity = (row or {}).get("entity")
    n = await narrowing(entity, active, ctx.espo)
    if row is None or not n.applied:
        return None, ctx, n
    narrowed = dict(row)
    defn = dict(narrowed.get("definition") or {})
    defn["filters"] = list(defn.get("filters") or []) + n.clauses
    narrowed["definition"] = defn
    narrowed.setdefault("result_shape", spec.shape)
    narrowed["time_aware"] = spec.time_aware
    narrowed["cache_mode"] = "live"
    out = builder_spec(narrowed)
    out.key = spec.key
    out.definition_row = narrowed
    espo = NarrowedEspo(ctx.espo, entity, n.id_sets) if n.id_sets else ctx.espo
    return out, replace(ctx, espo=espo), n
