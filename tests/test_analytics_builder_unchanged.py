"""The richer builder changes nothing that existed (prds/analytics-upgrade-plan.md,
part 7): every built-in metric's definition and every kind of saved metric
computes exactly as it did before the upgrade (the builder of v0.411.0, kept
in tests/fixtures/analytics_builder_v0411.py)."""
from __future__ import annotations

import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from analytics import builder as new
from analytics.registry import METRIC_REGISTRY, MetricContext
from analytics.service import build_time_range
from core.config import get_settings
from tests.where_match import where_rows

_spec = importlib.util.spec_from_file_location(
    "analytics_builder_v0411", Path(__file__).parent / "fixtures" / "analytics_builder_v0411.py")
old = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(old)


# One clock reading for every fake, so two fakes made a second apart hold
# the same dates (a list ordered by date would otherwise differ).
_NOW = datetime.now(timezone.utc)


def _iso(days):
    return (_NOW - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")


class Fake:
    def __init__(self):
        statuses = ["Active", "Assigned", "Submitted", "Completed", None]
        self.data = {
            "CEngagement": [{"id": f"e{i}", "name": f"E{i}", "engagementStatus": statuses[i % 5],
                             "mentorProfileId": f"m{i % 4}", "mentorProfileName": f"Mentor {i % 4}",
                             "createdAt": _iso(i * 9), "hours": i % 7}
                            for i in range(60)],
            "CSession": [{"id": f"s{i}", "name": f"S{i}", "engagementId": f"e{i % 60}",
                          "sessionType": "Mentoring", "createdAt": _iso(i * 3), "duration": 30 + i % 3}
                         for i in range(120)],
            "CMentorProfile": [{"id": f"m{i}", "name": f"Mentor {i}", "mentorStatus": "Active",
                                "mentorType": "Mentor" if i else "Member"} for i in range(4)],
        }

    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0, order_by=None, order=None):
        rows = where_rows(self.data.get(entity, []), where)
        if order_by:
            rows.sort(key=lambda r: r.get(order_by) or "", reverse=(order == "desc"))
        return {"total": len(rows), "list": rows[offset:offset + max_size]}

    async def metadata(self, key):
        return None

    async def list_related(self, *a, **k):
        return {"list": []}


SAMPLES = [
    ("CEngagement", {"aggregation": {"kind": "count"},
                     "filters": [{"type": "relativeAfter", "attribute": "createdAt", "value": 90, "unit": "day"}]}),
    ("CEngagement", {"aggregation": {"kind": "sum", "field": "hours"}}),
    ("CEngagement", {"aggregation": {"kind": "avg", "field": "hours"}}),
    ("CEngagement", {"aggregation": {"kind": "group_by", "field": "engagementStatus"}}),
    ("CEngagement", {"aggregation": {"kind": "group_by", "field": "engagementStatus", "topN": 2}}),
    ("CEngagement", {"aggregation": {"kind": "bucket"}, "time_field": "createdAt"}),
    ("CSession", {"aggregation": {"kind": "bucket"}, "time_field": "createdAt"}),
    ("CEngagement", {"aggregation": {"kind": "list", "limit": 5}}),
    ("CEngagement", {"aggregation": {"kind": "rank", "by": ["mentorProfile"], "topN": 3}}),
    ("CEngagement", {"aggregation": {"kind": "rank", "by": ["mentorProfile"], "field": "hours",
                                     "time_field": "createdAt", "time_field_type": "datetime"}}),
    ("CSession", {"aggregation": {"kind": "rank", "by": ["engagement", "mentorProfile"],
                                  "via_entity": "CEngagement"}}),
    ("CMentorProfile", {"aggregation": {"kind": "count"}}),
]


def _definitions():
    out = []
    for spec in METRIC_REGISTRY.values():
        d = spec.builder_definition
        if d and d.get("entity"):
            out.append((spec.key, d["entity"], {"filters": d.get("filters", []),
                                                  "aggregation": d.get("aggregation", {}),
                                                  "time_field": d.get("time_field")}))
    out += [(f"sample{i}", e, d) for i, (e, d) in enumerate(SAMPLES)]
    return out


@pytest.mark.asyncio
@pytest.mark.parametrize("key,entity,defn", _definitions(), ids=[k for k, _, _ in _definitions()])
@pytest.mark.parametrize("range_key", ["all", "last12mo", "last30d"])
async def test_every_existing_metric_computes_exactly_as_before(key, entity, defn, range_key):
    get_settings.cache_clear()
    row = {"key": key, "name": key, "entity": entity, "definition": defn, "result_shape": "scalar"}
    for fiscal in (None, 7):      # the upgrade on or off changes nothing either
        tr = build_time_range(range_key, fiscal_first_month=fiscal)
        a = await old.execute(dict(row), MetricContext(settings=get_settings(), espo=Fake(), time_range=tr))
        b = await new.execute(dict(row), MetricContext(settings=get_settings(), espo=Fake(), time_range=tr))
        assert (a.shape, a.data, a.error) == (b.shape, b.data, b.error), key
