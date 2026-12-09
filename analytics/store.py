"""Postgres cache for computed analytics results (Analytics Phase A).

Metrics that sweep the CRM are expensive, so their results are materialized here
and refreshed on a per-metric cadence by the worker; a cache miss recomputes
live and fills the row. Keyed by ``(metric_key, context_key, range_key)``:

  * ``metric_key``  — the registered metric
  * ``context_key`` — ``"system"`` for org-wide metrics; ``"CMentorProfile:<id>"``
                      for a record-scoped metric (Phase C)
  * ``range_key``   — the time-range the result is for (``"all"`` for a
                      non-time-aware metric; ``"last30d"`` / ``"custom:…"`` etc.)

Own ``MetaData`` + engine, like :mod:`comms.store` / :mod:`docs.store`. The table
is created by Alembic migration ``0021_analytics_cache``. Inert
(``make_analytics_store`` → ``None``) without ``DATABASE_URL``, so the app runs
LIVE-ONLY (no materialization) until a database is attached — analytics still
render, just recomputed each view.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    delete,
    select,
)
from sqlalchemy.dialects.postgresql import insert as pg_insert

from core.config import Settings
from core.store import shared_engine

metadata = MetaData()

analytics_cache = Table(
    "analytics_cache",
    metadata,
    Column("metric_key", String(128), primary_key=True),
    Column("context_key", String(160), primary_key=True),
    Column("range_key", String(96), primary_key=True),
    Column("result", Text, nullable=False),  # JSON-encoded panel-result payload
    Column("computed_at", DateTime(timezone=True), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Index("ix_analytics_cache_expires", "expires_at"),
)


# --- definition tables (Phase B) --------------------------------------------
# The reusable metric library. Builder metrics (source='crm') store their
# entity + filters + aggregation in `definition`; panels/pages reference a
# metric by `key`, uniformly with code-registered metrics.
analytics_metric = Table(
    "analytics_metric",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("key", String(128), nullable=False, unique=True),
    Column("name", String(255), nullable=False),
    Column("description", Text),
    Column("source", String(16), nullable=False, server_default="crm"),
    Column("result_shape", String(16), nullable=False),
    Column("default_viz", String(16), nullable=False),
    Column("entity", String(64)),
    Column("definition", Text, nullable=False),          # JSON {filters, aggregation, time_field}
    Column("applies_to", Text, nullable=False, server_default='["system"]'),  # JSON list
    Column("context_param", String(64)),
    Column("cache_mode", String(16), nullable=False, server_default="cached"),
    Column("refresh_seconds", Integer, nullable=False, server_default="0"),
    Column("time_aware", Boolean, nullable=False, server_default="false"),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("created_by", String(128)),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("updated_by", String(128)),
)

# Admin-curated pages. Panels are stored INLINE as a JSON list on the page
# (each = {title, metric_key, viz, width, visibility:[teams], config:{}}) — a
# deliberate simplification over a separate reusable-panel table; metrics are
# the reusable unit, panels are cheap to recreate.
analytics_page = Table(
    "analytics_page",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("key", String(128), nullable=False, unique=True),
    Column("scope", String(64), nullable=False, server_default="system"),
    Column("title", String(255), nullable=False),
    Column("subtitle", Text),
    Column("team_gate", Text, nullable=False, server_default="[]"),   # JSON list
    Column("portal_dashboard", Boolean, nullable=False, server_default="false"),
    Column("default_range", String(32), nullable=False, server_default="last12mo"),
    Column("panels", Text, nullable=False, server_default="[]"),      # JSON list
    # The analytics upgrade: what is stored with a page (default comparison,
    # full-list teams, filters), a JSON object. Migration 0061.
    Column("options", Text, nullable=False, server_default="{}"),     # JSON object
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("created_by", String(128)),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("updated_by", String(128)),
)

# Baselines (the analytics upgrade, AU4; migration 0062). One figure per
# metric per fiscal year (quarter 0) and optional quarter figures (1 to 4),
# keyed by the metric's key so a built-in carries one unchanged.
analytics_baseline = Table(
    "analytics_baseline",
    metadata,
    Column("metric_key", String(128), primary_key=True),
    Column("fiscal_year", Integer, primary_key=True),
    Column("quarter", Integer, primary_key=True),
    Column("value", Float, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("updated_by", String(128)),
)
# Whether higher or lower is better for a metric (AU4).
analytics_metric_goal = Table(
    "analytics_metric_goal",
    metadata,
    Column("metric_key", String(128), primary_key=True),
    Column("higher_is_better", Boolean, nullable=False, server_default="true"),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("updated_by", String(128)),
)


# The Analytics agent (the analytics upgrade, AU9; migration 0063). A
# conversation and its latest draft; what each question cost.
analytics_agent_draft = Table(
    "analytics_agent_draft",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("user_id", String(128), nullable=False),
    Column("user_name", String(255)),
    Column("title", String(255), nullable=False, server_default=""),
    Column("turns", Text, nullable=False, server_default="[]"),     # JSON list
    Column("draft", Text),                                          # JSON object
    Column("status", String(16), nullable=False, server_default="draft"),
    Column("metric_key", String(128)),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Index("ix_analytics_agent_draft_user", "user_id", "updated_at"),
    Index("ix_analytics_agent_draft_status", "status"),
)
analytics_agent_spend = Table(
    "analytics_agent_spend",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("user_id", String(128), nullable=False),
    Column("asked_at", DateTime(timezone=True), nullable=False),
    Column("cost", Float, nullable=False, server_default="0"),
    Index("ix_analytics_agent_spend_at", "asked_at"),
)
_AGENT_JSON = ("turns", "draft")
#: A draft neither suggested nor saved is deleted this long after its last change (AU9).
AGENT_DRAFT_DAYS = 30


def _month_start(now: datetime) -> datetime:
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def baseline_sets(rows: list[dict], goals: list[dict]) -> dict[str, dict]:
    """Baseline rows and goals -> ``{metric_key: {"higher": bool, "yearly":
    {fy: v}, "quarterly": {(fy, q): v}}}``."""
    out: dict[str, dict] = {}
    for g in goals:
        out.setdefault(g["metric_key"], {"higher": True, "yearly": {}, "quarterly": {}})[
            "higher"] = bool(g["higher_is_better"])
    for r in rows:
        b = out.setdefault(r["metric_key"], {"higher": True, "yearly": {}, "quarterly": {}})
        if int(r["quarter"] or 0) == 0:
            b["yearly"][int(r["fiscal_year"])] = float(r["value"])
        else:
            b["quarterly"][(int(r["fiscal_year"]), int(r["quarter"]))] = float(r["value"])
    return out


# The definition columns that carry JSON text (decoded on read).
_METRIC_JSON = ("definition", "applies_to")
_PAGE_JSON = ("team_gate", "panels", "options")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _decode(row: dict, json_cols) -> dict:
    out = dict(row)
    for col in json_cols:
        val = out.get(col)
        if isinstance(val, str):
            try:
                out[col] = json.loads(val)
            except (ValueError, TypeError):
                out[col] = None
    return out


def _encode_metric(values: dict) -> dict:
    out = dict(values)
    for col in _METRIC_JSON:
        if col in out and not isinstance(out[col], str):
            out[col] = json.dumps(out[col])
    return out


def _encode_page(values: dict) -> dict:
    out = dict(values)
    for col in _PAGE_JSON:
        if col in out and not isinstance(out[col], str):
            out[col] = json.dumps(out[col])
    return out


class AnalyticsStore:
    """analytics_cache persistence (one engine, like CommsStore/DocumentStore)."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def create_all(self) -> None:
        async with self._engine.begin() as conn:
            await conn.run_sync(metadata.create_all)

    async def dispose(self) -> None:
        await self._engine.dispose()

    async def get_cached(
        self, metric_key: str, context_key: str, range_key: str
    ) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            row = (
                await conn.execute(
                    select(analytics_cache).where(
                        analytics_cache.c.metric_key == metric_key,
                        analytics_cache.c.context_key == context_key,
                        analytics_cache.c.range_key == range_key,
                    )
                )
            ).mappings().first()
        if row is None:
            return None
        return {
            "result": json.loads(row["result"]),
            "computed_at": row["computed_at"],
            "expires_at": row["expires_at"],
        }

    async def put_cached(
        self,
        metric_key: str,
        context_key: str,
        range_key: str,
        *,
        result: dict[str, Any],
        expires_at: datetime,
    ) -> None:
        now = _now()
        payload = json.dumps(result)
        stmt = (
            pg_insert(analytics_cache)
            .values(
                metric_key=metric_key,
                context_key=context_key,
                range_key=range_key,
                result=payload,
                computed_at=now,
                expires_at=expires_at,
            )
            .on_conflict_do_update(
                index_elements=[
                    analytics_cache.c.metric_key,
                    analytics_cache.c.context_key,
                    analytics_cache.c.range_key,
                ],
                set_={"result": payload, "computed_at": now, "expires_at": expires_at},
            )
        )
        async with self._engine.begin() as conn:
            await conn.execute(stmt)

    async def due(self, *, now: Optional[datetime] = None) -> list[dict[str, str]]:
        """Cache keys whose ``expires_at`` has passed — refresh candidates."""
        now = now or _now()
        async with self._engine.begin() as conn:
            rows = (
                await conn.execute(
                    select(
                        analytics_cache.c.metric_key,
                        analytics_cache.c.context_key,
                        analytics_cache.c.range_key,
                    ).where(analytics_cache.c.expires_at <= now)
                )
            ).all()
        return [
            {"metricKey": r.metric_key, "contextKey": r.context_key, "rangeKey": r.range_key}
            for r in rows
        ]

    async def invalidate(
        self,
        metric_key: str,
        context_key: Optional[str] = None,
        range_key: Optional[str] = None,
    ) -> None:
        conds = [analytics_cache.c.metric_key == metric_key]
        if context_key is not None:
            conds.append(analytics_cache.c.context_key == context_key)
        if range_key is not None:
            conds.append(analytics_cache.c.range_key == range_key)
        async with self._engine.begin() as conn:
            await conn.execute(delete(analytics_cache).where(*conds))


    # --- metric library (Phase B) -------------------------------------------
    async def create_metric(self, values: dict[str, Any]) -> dict[str, Any]:
        now = _now()
        row = _encode_metric(values)
        row.setdefault("id", str(uuid.uuid4()))
        row.setdefault("created_at", now)
        row["updated_at"] = now
        async with self._engine.begin() as conn:
            await conn.execute(analytics_metric.insert().values(**row))
        return await self.get_metric(row["id"])

    async def update_metric(self, metric_id: str, values: dict[str, Any]) -> Optional[dict[str, Any]]:
        row = _encode_metric(values)
        row["updated_at"] = _now()
        async with self._engine.begin() as conn:
            res = await conn.execute(
                analytics_metric.update().where(analytics_metric.c.id == metric_id).values(**row)
            )
            if res.rowcount == 0:
                return None
        return await self.get_metric(metric_id)

    async def get_metric(self, metric_id: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(
                select(analytics_metric).where(analytics_metric.c.id == metric_id)
            )).mappings().first()
        return _decode(dict(r), _METRIC_JSON) if r else None

    async def get_metric_by_key(self, key: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(
                select(analytics_metric).where(analytics_metric.c.key == key)
            )).mappings().first()
        return _decode(dict(r), _METRIC_JSON) if r else None

    async def list_metrics(self) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            rows = (await conn.execute(
                select(analytics_metric).order_by(analytics_metric.c.name)
            )).mappings().all()
        return [_decode(dict(r), _METRIC_JSON) for r in rows]

    async def delete_metric(self, metric_id: str) -> bool:
        async with self._engine.begin() as conn:
            res = await conn.execute(
                delete(analytics_metric).where(analytics_metric.c.id == metric_id)
            )
        return res.rowcount > 0

    # --- pages (Phase B) ----------------------------------------------------
    async def create_page(self, values: dict[str, Any]) -> dict[str, Any]:
        now = _now()
        row = _encode_page(values)
        row.setdefault("id", str(uuid.uuid4()))
        row.setdefault("created_at", now)
        row["updated_at"] = now
        async with self._engine.begin() as conn:
            await conn.execute(analytics_page.insert().values(**row))
        return await self.get_page(row["id"])

    async def update_page(self, page_id: str, values: dict[str, Any]) -> Optional[dict[str, Any]]:
        row = _encode_page(values)
        row["updated_at"] = _now()
        async with self._engine.begin() as conn:
            res = await conn.execute(
                analytics_page.update().where(analytics_page.c.id == page_id).values(**row)
            )
            if res.rowcount == 0:
                return None
        return await self.get_page(page_id)

    async def get_page(self, page_id: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(
                select(analytics_page).where(analytics_page.c.id == page_id)
            )).mappings().first()
        return _decode(dict(r), _PAGE_JSON) if r else None

    async def get_page_by_key(self, key: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(
                select(analytics_page).where(analytics_page.c.key == key)
            )).mappings().first()
        return _decode(dict(r), _PAGE_JSON) if r else None

    async def list_pages(self) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            rows = (await conn.execute(
                select(analytics_page).order_by(analytics_page.c.title)
            )).mappings().all()
        return [_decode(dict(r), _PAGE_JSON) for r in rows]

    async def delete_page(self, page_id: str) -> bool:
        async with self._engine.begin() as conn:
            res = await conn.execute(
                delete(analytics_page).where(analytics_page.c.id == page_id)
            )
        return res.rowcount > 0

    # --- baselines (the analytics upgrade, AU4) ------------------------------
    async def baselines(self, metric_keys: Optional[list[str]] = None) -> dict[str, dict]:
        """Every baseline and goal, or those of some metrics (:func:`baseline_sets`)."""
        qb, qg = select(analytics_baseline), select(analytics_metric_goal)
        if metric_keys is not None:
            qb = qb.where(analytics_baseline.c.metric_key.in_(metric_keys))
            qg = qg.where(analytics_metric_goal.c.metric_key.in_(metric_keys))
        async with self._engine.begin() as conn:
            rows = [dict(r) for r in (await conn.execute(qb)).mappings().all()]
            goals = [dict(r) for r in (await conn.execute(qg)).mappings().all()]
        return baseline_sets(rows, goals)

    async def set_baselines(self, metric_key: str, figures: list[dict], *,
                            higher_is_better: bool, user: str) -> None:
        """Replace one metric's figures and goal in one transaction.
        ``figures``: ``[{"fiscal_year", "quarter" (0 = the year), "value"}]``."""
        now = _now()
        async with self._engine.begin() as conn:
            await conn.execute(delete(analytics_baseline).where(
                analytics_baseline.c.metric_key == metric_key))
            if figures:
                await conn.execute(analytics_baseline.insert(), [
                    {"metric_key": metric_key, "fiscal_year": int(f["fiscal_year"]),
                     "quarter": int(f.get("quarter") or 0), "value": float(f["value"]),
                     "updated_at": now, "updated_by": user} for f in figures])
            stmt = pg_insert(analytics_metric_goal).values(
                metric_key=metric_key, higher_is_better=bool(higher_is_better),
                updated_at=now, updated_by=user).on_conflict_do_update(
                index_elements=[analytics_metric_goal.c.metric_key],
                set_={"higher_is_better": bool(higher_is_better), "updated_at": now,
                      "updated_by": user})
            await conn.execute(stmt)

    # --- the Analytics agent (AU9) ------------------------------------------
    async def agent_save(self, row: dict[str, Any]) -> dict[str, Any]:
        """Create or replace one draft (by id)."""
        now = _now()
        vals = dict(row)
        vals.setdefault("id", str(uuid.uuid4()))
        vals.setdefault("created_at", now)
        vals["updated_at"] = now
        for c in _AGENT_JSON:
            if c in vals and not isinstance(vals[c], str) and vals[c] is not None:
                vals[c] = json.dumps(vals[c])
        stmt = pg_insert(analytics_agent_draft).values(**vals).on_conflict_do_update(
            index_elements=[analytics_agent_draft.c.id],
            set_={k: v for k, v in vals.items() if k not in ("id", "created_at")})
        async with self._engine.begin() as conn:
            await conn.execute(stmt)
        return await self.agent_get(vals["id"])

    async def agent_get(self, draft_id: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(analytics_agent_draft).where(
                analytics_agent_draft.c.id == draft_id))).mappings().first()
        return _decode(dict(r), _AGENT_JSON) if r else None

    async def agent_list(self, user_id: Optional[str] = None,
                         status: Optional[str] = None) -> list[dict[str, Any]]:
        q = select(analytics_agent_draft).order_by(analytics_agent_draft.c.updated_at.desc())
        if user_id is not None:
            q = q.where(analytics_agent_draft.c.user_id == user_id)
        if status is not None:
            q = q.where(analytics_agent_draft.c.status == status)
        async with self._engine.begin() as conn:
            rows = (await conn.execute(q)).mappings().all()
        return [_decode(dict(r), _AGENT_JSON) for r in rows]

    async def agent_delete(self, draft_id: str) -> bool:
        async with self._engine.begin() as conn:
            res = await conn.execute(delete(analytics_agent_draft).where(
                analytics_agent_draft.c.id == draft_id))
        return res.rowcount > 0

    async def agent_prune(self, now: Optional[datetime] = None) -> int:
        """Delete drafts neither suggested nor saved, 30 days after their last change."""
        from datetime import timedelta

        cut = (now or _now()) - timedelta(days=AGENT_DRAFT_DAYS)
        async with self._engine.begin() as conn:
            res = await conn.execute(delete(analytics_agent_draft).where(
                analytics_agent_draft.c.status == "draft",
                analytics_agent_draft.c.updated_at < cut))
        return res.rowcount or 0

    async def agent_spend(self, user_id: str, cost: float) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(analytics_agent_spend.insert().values(
                id=str(uuid.uuid4()), user_id=user_id, asked_at=_now(), cost=float(cost or 0)))

    async def agent_spent_this_month(self, now: Optional[datetime] = None) -> float:
        from sqlalchemy import func

        first = _month_start(now or _now())
        async with self._engine.begin() as conn:
            total = (await conn.execute(select(func.coalesce(func.sum(analytics_agent_spend.c.cost), 0.0))
                                        .where(analytics_agent_spend.c.asked_at >= first))).scalar()
        return float(total or 0.0)

    async def metric_key_in_use(self, key: str) -> list[str]:
        """Page keys whose inline panels reference this metric key (delete guard)."""
        pages = await self.list_pages()
        return [
            p["key"] for p in pages
            if any((pan.get("metric_key") == key) for pan in (p.get("panels") or []))
        ]


class MemoryAnalyticsStore:
    """In-memory AnalyticsStore for tests (mirrors the async interface)."""

    def __init__(self) -> None:
        # (metric_key, context_key, range_key) -> {result, computed_at, expires_at}
        self._rows: dict[tuple[str, str, str], dict[str, Any]] = {}
        self._metrics: dict[str, dict[str, Any]] = {}   # id -> decoded metric
        self._pages: dict[str, dict[str, Any]] = {}     # id -> decoded page
        self._baselines: list[dict[str, Any]] = []      # AU4 figures
        self._goals: dict[str, dict[str, Any]] = {}     # metric_key -> goal
        self._drafts: dict[str, dict[str, Any]] = {}    # AU9 conversations
        self._spend: list[tuple[datetime, float]] = []

    async def create_all(self) -> None:  # parity, no-op
        return None

    async def dispose(self) -> None:  # parity, no-op
        return None

    async def get_cached(self, metric_key, context_key, range_key):
        row = self._rows.get((metric_key, context_key, range_key))
        return dict(row) if row else None

    async def put_cached(self, metric_key, context_key, range_key, *, result, expires_at):
        self._rows[(metric_key, context_key, range_key)] = {
            "result": json.loads(json.dumps(result)),  # decouple from caller's dict
            "computed_at": _now(),
            "expires_at": expires_at,
        }

    async def due(self, *, now: Optional[datetime] = None):
        now = now or _now()
        return [
            {"metricKey": k[0], "contextKey": k[1], "rangeKey": k[2]}
            for k, v in self._rows.items()
            if v["expires_at"] <= now
        ]

    async def invalidate(self, metric_key, context_key=None, range_key=None):
        for key in list(self._rows):
            if key[0] != metric_key:
                continue
            if context_key is not None and key[1] != context_key:
                continue
            if range_key is not None and key[2] != range_key:
                continue
            self._rows.pop(key, None)

    # --- metric library ------------------------------------------------------
    async def create_metric(self, values):
        now = _now()
        row = dict(values)
        row.setdefault("id", str(uuid.uuid4()))
        row.setdefault("created_at", now)
        row["updated_at"] = now
        self._metrics[row["id"]] = row
        return dict(row)

    async def update_metric(self, metric_id, values):
        row = self._metrics.get(metric_id)
        if row is None:
            return None
        row.update(values)
        row["updated_at"] = _now()
        return dict(row)

    async def get_metric(self, metric_id):
        row = self._metrics.get(metric_id)
        return dict(row) if row else None

    async def get_metric_by_key(self, key):
        for row in self._metrics.values():
            if row.get("key") == key:
                return dict(row)
        return None

    async def list_metrics(self):
        return [dict(r) for r in sorted(self._metrics.values(), key=lambda r: r.get("name") or "")]

    async def delete_metric(self, metric_id):
        return self._metrics.pop(metric_id, None) is not None

    # --- pages ---------------------------------------------------------------
    async def create_page(self, values):
        now = _now()
        row = dict(values)
        row.setdefault("id", str(uuid.uuid4()))
        row.setdefault("created_at", now)
        row["updated_at"] = now
        self._pages[row["id"]] = row
        return dict(row)

    async def update_page(self, page_id, values):
        row = self._pages.get(page_id)
        if row is None:
            return None
        row.update(values)
        row["updated_at"] = _now()
        return dict(row)

    async def get_page(self, page_id):
        row = self._pages.get(page_id)
        return dict(row) if row else None

    async def get_page_by_key(self, key):
        for row in self._pages.values():
            if row.get("key") == key:
                return dict(row)
        return None

    async def list_pages(self):
        return [dict(r) for r in sorted(self._pages.values(), key=lambda r: r.get("title") or "")]

    async def delete_page(self, page_id):
        return self._pages.pop(page_id, None) is not None

    # --- the Analytics agent ---------------------------------------------------
    async def agent_save(self, row):
        now = _now()
        vals = dict(row)
        vals.setdefault("id", str(uuid.uuid4()))
        old = self._drafts.get(vals["id"]) or {}
        vals.setdefault("created_at", old.get("created_at") or now)
        vals["updated_at"] = now
        self._drafts[vals["id"]] = json.loads(json.dumps({**old, **vals}, default=str))
        self._drafts[vals["id"]]["updated_at"] = now
        self._drafts[vals["id"]]["created_at"] = vals["created_at"]
        return dict(self._drafts[vals["id"]])

    async def agent_get(self, draft_id):
        r = self._drafts.get(draft_id)
        return dict(r) if r else None

    async def agent_list(self, user_id=None, status=None):
        rows = [dict(r) for r in self._drafts.values()
                if (user_id is None or r["user_id"] == user_id) and (status is None or r.get("status") == status)]
        return sorted(rows, key=lambda r: r["updated_at"], reverse=True)

    async def agent_delete(self, draft_id):
        return self._drafts.pop(draft_id, None) is not None

    async def agent_prune(self, now=None):
        from datetime import timedelta

        cut = (now or _now()) - timedelta(days=AGENT_DRAFT_DAYS)
        gone = [k for k, r in self._drafts.items() if r.get("status", "draft") == "draft" and r["updated_at"] < cut]
        for k in gone:
            self._drafts.pop(k)
        return len(gone)

    async def agent_spend(self, user_id, cost):
        self._spend.append((_now(), float(cost or 0)))

    async def agent_spent_this_month(self, now=None):
        first = _month_start(now or _now())
        return sum(c for at, c in self._spend if at >= first)

    async def baselines(self, metric_keys=None):
        rows = [r for r in self._baselines if metric_keys is None or r["metric_key"] in metric_keys]
        goals = [g for g in self._goals.values() if metric_keys is None or g["metric_key"] in metric_keys]
        return baseline_sets(rows, goals)

    async def set_baselines(self, metric_key, figures, *, higher_is_better, user):
        self._baselines = [r for r in self._baselines if r["metric_key"] != metric_key]
        self._baselines += [{"metric_key": metric_key, "fiscal_year": int(f["fiscal_year"]),
                             "quarter": int(f.get("quarter") or 0), "value": float(f["value"])}
                            for f in figures]
        self._goals[metric_key] = {"metric_key": metric_key,
                                   "higher_is_better": bool(higher_is_better)}

    async def metric_key_in_use(self, key):
        return [
            p["key"] for p in self._pages.values()
            if any(pan.get("metric_key") == key for pan in (p.get("panels") or []))
        ]


def make_analytics_store(settings: Settings) -> Optional[AnalyticsStore]:
    """An AnalyticsStore when a database is configured, else None (live-only)."""
    if not settings.store_enabled:
        return None
    return AnalyticsStore(settings.database_url)
