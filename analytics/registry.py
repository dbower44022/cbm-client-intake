"""Analytics core types + the metric registry (Analytics Phase A).

The whole engine's spine is the RESULT SHAPE taxonomy — a metric produces exactly
one of ``scalar`` / ``series`` / ``breakdown`` / ``rows``, and a panel may only
render a visualization compatible with it. Every metric — builder (Phase B, DB
row) or code (this registry) — is addressable by a stable ``key`` so panels
reference either kind uniformly.

Phase A ships code-registered metrics only (see :mod:`analytics.dashboard`); the
builder + DB-backed metrics arrive in Phase B.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Optional

from .links import add_links

# --- result shapes -----------------------------------------------------------
SHAPE_SCALAR = "scalar"       # one number (+ optional prior for a delta)
SHAPE_SERIES = "series"       # ordered [{bucket,label,value}] over time
SHAPE_BREAKDOWN = "breakdown" # [{label,value}] over categories
SHAPE_ROWS = "rows"           # {columns, rows} record list
# The analytics upgrade (AU8): grouping by two fields.
SHAPE_MATRIX = "matrix"       # {rowLabel, colLabel, columns, rows:[{label, values}]}

# --- metric sources ----------------------------------------------------------
SRC_CRM = "crm"               # EspoCRM entities
SRC_STORE = "store"           # the app's own Postgres operational data (Phase D)
SRC_COMPUTED = "computed"     # cross-source blend (Phase D)

# --- page locations ----------------------------------------------------------
# A page's ``scope`` is where it appears: "system", a record type (its record
# tab), or the member's own home page (Doug's rulings R1 and R2, 12-13-26).
# The home location's record is the signed-in member's own CMentorProfile,
# resolved on the server, never named by the browser.
HOME_SCOPE = "MyHomePage"
HOME_SCOPE_LABEL = "My home page"
HOME_RECORD_ENTITY = "CMentorProfile"


def metric_fits_scope(applies_to, scope: str) -> bool:
    """Whether a metric may be placed on a page of this scope. The home
    location takes its own metrics and a mentor record's, since its record is
    a mentor profile."""
    if scope == HOME_SCOPE:
        return HOME_SCOPE in applies_to or HOME_RECORD_ENTITY in applies_to
    return scope in applies_to


# --- visualization types (a panel's chosen renderer) -------------------------
VIZ_STAT = "stat"
VIZ_LINE = "line"
VIZ_AREA = "area"
VIZ_BAR = "bar"
VIZ_PIE = "pie"
VIZ_TABLE = "table"
VIZ_RANK = "rank"      # a breakdown drawn as a numbered list: place, name, value
# The analytics upgrade (AU8).
VIZ_FUNNEL = "funnel"    # a funnel's steps as narrowing bars, with conversions
VIZ_STACKED = "stacked"  # two-field grouping: stacked bars
VIZ_GROUPED = "grouped"  # two-field grouping: side-by-side bars

# Which viz types each result shape may be rendered with (composer + validation).
COMPATIBLE_VIZ: dict[str, tuple[str, ...]] = {
    SHAPE_SCALAR: (VIZ_STAT,),
    SHAPE_SERIES: (VIZ_LINE, VIZ_AREA, VIZ_BAR),
    SHAPE_BREAKDOWN: (VIZ_BAR, VIZ_PIE, VIZ_RANK, VIZ_FUNNEL),
    SHAPE_ROWS: (VIZ_TABLE,),
    SHAPE_MATRIX: (VIZ_STACKED, VIZ_GROUPED, VIZ_TABLE),
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# --- request context ---------------------------------------------------------
@dataclass
class TimeRange:
    """The window a page's time-aware panels compute over."""

    key: str                    # cache/label key: 'last30d','ytd','all','custom:…'
    label: str                  # human label for the UI
    start: Optional[datetime]   # None => unbounded (all time)
    end: Optional[datetime]     # None => now
    granularity: str            # 'day' | 'week' | 'month'
    # The analytics upgrade (prds/analytics-upgrade-plan.md). Empty while the
    # switch is off, so a range is exactly what it was.
    cache_key: str = ""         # the cache's range key when it differs from ``key``
    period: Any = None          # analytics.fiscal.Period for a fiscal preset
    fiscal_month: int = 0       # the fiscal year's first month; 0 = the upgrade is off

    @property
    def store_key(self) -> str:
        """What the cache keys a result on: the concrete span for a fiscal
        preset, so a new quarter or a changed first month never serves the
        last one's figures."""
        return self.cache_key or self.key


@dataclass
class RecordRef:
    """The current record for a record-scoped panel (Phase C)."""

    entity: str
    record_id: str
    value: str


@dataclass
class MetricContext:
    """Everything a metric's ``compute`` needs. ``store`` is the analytics CACHE
    (managed by the engine — metrics never read it); ``submission_store`` feeds
    store-domain metrics (Phase D)."""

    settings: Any
    espo: Any                                  # EspoApi (system: API key; record: as-user) or None
    store: Any = None                          # AnalyticsStore | None (cache)
    submission_store: Any = None               # SubmissionStore | None (Phase D)
    time_range: Optional[TimeRange] = None
    record: Optional[RecordRef] = None
    # The analytics upgrade: the dashboard filters in force, as (Filter,
    # value) pairs (AU7), and the metric library, for a ratio or a funnel
    # built from other metrics (AU8).
    filters: list = field(default_factory=list)
    lookup: Any = None
    # One page render's shared reads: every panel of a render gets the SAME
    # dict, so metrics that need the same rows read them once (the home
    # page's My Analytics and the chapter's three figures). Never kept past
    # the render, so it is not a cache.
    shared: dict = field(default_factory=dict)


# --- results -----------------------------------------------------------------
@dataclass
class MetricResult:
    shape: str
    data: Any
    error: Optional[str] = None

    def as_payload(self, *, computed_at: datetime, cached: bool) -> dict[str, Any]:
        """The JSON-safe panel payload (also what the cache stores)."""
        return {
            "shape": self.shape,
            "data": self.data,
            "computedAt": computed_at.isoformat(),
            "cached": cached,
            "error": self.error,
        }


def scalar(value, *, prior=None, unit=None, fmt: str = "number") -> MetricResult:
    return MetricResult(SHAPE_SCALAR, {"value": value, "prior": prior, "unit": unit, "format": fmt})


def series(points: list[dict[str, Any]], *, unit=None, fmt: str = "number") -> MetricResult:
    """points: [{"bucket": "2026-01", "label": "Jan 2026", "value": n}, ...]"""
    return MetricResult(SHAPE_SERIES, {"points": points, "unit": unit, "format": fmt})


def breakdown(items: list[dict[str, Any]], *, fmt: str = "number") -> MetricResult:
    """items: [{"label": ..., "value": ...}, ...] (author-sorted)."""
    return MetricResult(SHAPE_BREAKDOWN, {"items": items, "format": fmt})


def rows(columns: list[dict[str, Any]], rows_: list[dict[str, Any]]) -> MetricResult:
    """columns: [{"key","label","link"?,"align"?}], rows: [{col->value, recordId?, entity?}]

    Each row naming a record gets its link to the applications here
    (``analytics/links.py``), never to the CRM (#110 (9))."""
    return MetricResult(SHAPE_ROWS, {"columns": columns, "rows": add_links(rows_)})


def unavailable(shape: str, message: str) -> MetricResult:
    """A metric that couldn't compute (CRM down, no data source, forbidden). The
    panel renders the message instead of a value — never a 500."""
    return MetricResult(shape, None, error=message)


# --- what a figure's lines name (rulings 133, AA3 and AA7) ------------------
# A figure written in code declares what its lines name on its MetricSpec;
# ``analytics/named.py`` decides who receives it. Nothing declared: the lines
# name nothing (a builder metric is still judged by its definition).
NAMES_NOTHING = ""
NAMES_PEOPLE = "people"        # names people: the Analytics team only (133)
NAMES_MENTORS = "mentors"      # also Mentor Administration teams (AA3, AA7)
NAMES_EVENTS = "events"        # also Event Administration teams (AA7)
NAMES_WORK_LIST = "work-list"  # records waiting for work, not a ranking (AA7)
NAMES_KINDS = (NAMES_NOTHING, NAMES_PEOPLE, NAMES_MENTORS, NAMES_EVENTS, NAMES_WORK_LIST)


# --- metric registry ---------------------------------------------------------
@dataclass
class MetricSpec:
    key: str
    name: str
    compute: Callable[[MetricContext], Awaitable[MetricResult]]
    shape: str
    source: str = SRC_CRM
    default_viz: str = VIZ_STAT
    applies_to: tuple[str, ...] = ("system",)
    cache_mode: str = "live"          # 'live' | 'cached'
    refresh_seconds: int = 0          # 0 => inherit analytics_default_cache_ttl_seconds
    time_aware: bool = False          # honors the page time range (else caches under 'all')
    description: str = ""
    # When set, this built-in can be "customized" — materialized into an editable
    # builder DB metric (entity + filters + aggregation). Code metrics whose logic
    # can't be expressed by the builder (store/computed) leave this None.
    builder_definition: Optional[dict] = None
    # The stored row a builder metric runs (set by ``builder.builder_spec``);
    # the drill-down reads its records from it (AU5).
    definition_row: Optional[dict] = None
    # What this figure's lines name (``NAMES_KINDS``): nothing, people, the
    # records of a kind (mentors, events), or a work list. Read only by
    # ``analytics/named.py`` (rulings 133, AA3 and AA7).
    names: str = NAMES_NOTHING

    def drill_row(self) -> Optional[dict]:
        """The builder row whose records lie behind this metric's figure: its
        own, or one made from a built-in's builder definition. None for a
        figure calculated in code that cannot name its records."""
        if self.definition_row is not None:
            return self.definition_row
        d = self.builder_definition
        if not d or not d.get("entity"):
            return None
        return {"key": self.key, "entity": d["entity"], "context_param": d.get("context_param"),
                "definition": {"filters": d.get("filters", []),
                               "aggregation": d.get("aggregation", {}),
                               "time_field": d.get("time_field")}}


METRIC_REGISTRY: dict[str, MetricSpec] = {}


def register_metric(spec: MetricSpec) -> MetricSpec:
    METRIC_REGISTRY[spec.key] = spec
    return spec


def metric(**kw) -> Callable[[Callable], MetricSpec]:
    """Decorator: register the decorated async fn as a metric's ``compute``."""

    def deco(fn: Callable) -> MetricSpec:
        return register_metric(MetricSpec(compute=fn, **kw))

    return deco


def get_metric(key: str) -> Optional[MetricSpec]:
    return METRIC_REGISTRY.get(key)


# --- panels + pages (Phase A: code-seeded; Phase B: DB-backed, same shape) ---
@dataclass
class PanelSpec:
    key: str                             # unique within the page
    title: str
    metric_key: str
    viz: str
    width: int = 4                       # grid columns out of 12
    config: dict = field(default_factory=dict)
    # None => the panel inherits the page gate; a team list => per-panel gate on
    # top of the page (Doug's per-panel visibility model). Empty tuple = same.
    visibility: Optional[tuple[str, ...]] = None


@dataclass
class PageSpec:
    key: str
    title: str
    scope: str = "system"                # 'system' | a record entity type (Phase C)
    subtitle: str = ""
    # Teams allowed to VIEW this page; empty => the app's analytics_view gate.
    team_gate: tuple[str, ...] = ()
    portal_dashboard: bool = False       # render on the portal home (Phase D)
    default_range: str = "last12mo"
    panels: list[PanelSpec] = field(default_factory=list)
    # A Settings attribute that must be on for this built-in page to exist
    # (feedback surveys: FEEDBACK_SURVEYS). Empty => always.
    switch: str = ""
    # The analytics upgrade: the page's default comparison ("compare"), its
    # full-list teams ("full_list_teams") and its filters ("filters").
    options: dict = field(default_factory=dict)


PAGE_REGISTRY: dict[str, PageSpec] = {}

#: Built-in metrics that exist only while a Settings switch is on (metric key
#: -> Settings attribute). Off, the metric is out of the library and its
#: panels are left off every page, so the page looks exactly as before.
SWITCHED_METRICS: dict[str, str] = {}


def switched_off(metric_key: str, settings: Any) -> bool:
    switch = SWITCHED_METRICS.get(metric_key)
    return bool(switch) and not getattr(settings, switch, False)


def page_switched_off(page: "PageSpec", settings: Any) -> bool:
    return bool(page.switch) and not getattr(settings, page.switch, False)


def register_page(page: PageSpec) -> PageSpec:
    PAGE_REGISTRY[page.key] = page
    return page


def get_page(key: str) -> Optional[PageSpec]:
    return PAGE_REGISTRY.get(key)
