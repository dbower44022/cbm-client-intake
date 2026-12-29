"""Baselines (prds/analytics-upgrade-plan.md, AU4)."""
from __future__ import annotations

from datetime import date, datetime, timezone

import pytest
from fastapi.testclient import TestClient

from analytics import baselines as bl
from analytics import fiscal
from analytics.service import build_time_range
from analytics.store import MemoryAnalyticsStore
from core.app import create_app
from core.config import get_settings
from forms import info_request

NOW = datetime(2026, 12, 8, 15, 0, tzinfo=timezone.utc)
_ADMIN = {"userName": "an", "name": "Ana", "isAdmin": True, "userId": "u", "token": "t",
          "teams": [], "roles": []}


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_the_plans_example_300_a_year_gives_about_57():
    span = fiscal.Span(date(2026, 10, 1), date(2026, 12, 9))       # 69 days of FY2027
    assert fiscal.spread({2027: 300.0}, {}, span, 7) == pytest.approx(300 * 69 / 365, abs=0.01)
    assert round(fiscal.spread({2027: 300.0}, {}, span, 7)) == 57


def test_quarter_figures_win_and_days_so_far_apply_inside_a_quarter():
    span = fiscal.Span(date(2026, 10, 1), date(2026, 12, 9))
    # Q2 FY2027 (October to December, 92 days) has its own figure of 120.
    got = fiscal.spread({2027: 300.0}, {(2027, 2): 120.0}, span, 7)
    assert got == pytest.approx(120 * 69 / 92, abs=0.01)
    # A span over two quarters takes each quarter's own rule.
    both = fiscal.Span(date(2026, 9, 1), date(2026, 11, 1))
    expect = 300 * 30 / 365 + 120 * 31 / 92
    assert fiscal.spread({2027: 300.0}, {(2027, 2): 120.0}, both, 7) == pytest.approx(expect, abs=0.01)


def test_an_unset_year_carries_the_last_figure_forward():
    span = fiscal.Span(date(2028, 1, 1), date(2028, 2, 1))
    assert fiscal.spread({2026: 365.0}, {}, span, 1) == pytest.approx(365 * 31 / 366, abs=0.01)
    # Before the first year with a figure there is none.
    assert fiscal.spread({2026: 365.0}, {}, fiscal.Span(date(2024, 1, 1), date(2024, 2, 1)), 1) is None


def test_as_written_for_a_current_state_metric():
    assert fiscal.as_written({2027: 40.0}, {(2027, 2): 45.0}, date(2026, 12, 8), 7) == 45.0
    assert fiscal.as_written({2027: 40.0}, {(2027, 2): 45.0}, date(2027, 2, 1), 7) == 40.0


def _tr():
    return build_time_range("fq", now=NOW, fiscal_first_month=7)


def test_compute_spread_for_a_count_that_builds_up():
    bset = {"higher": True, "yearly": {2027: 300.0}, "quarterly": {}}
    res = {"shape": "scalar", "data": {"value": 60}, "error": None}
    b = bl.compute(res, bset, _tr(), time_aware=True)
    assert b["value"] == pytest.approx(56.71, abs=0.01)
    assert b["side"] == "good" and b["pct"] == pytest.approx(5.8, abs=0.1)
    lower = dict(bset, higher=False)
    assert bl.compute(res, lower, _tr(), time_aware=True)["side"] == "bad"


def test_a_current_state_metric_and_a_percentage_take_it_as_written():
    bset = {"higher": True, "yearly": {2027: 40.0}, "quarterly": {}}
    res = {"shape": "scalar", "data": {"value": 38}, "error": None}
    assert bl.compute(res, bset, _tr(), time_aware=False)["value"] == 40.0
    pct = {"shape": "scalar", "data": {"value": 38, "format": "percent"}, "error": None}
    b = bl.compute(pct, bset, _tr(), time_aware=True)
    assert b["value"] == 40.0 and b["asWritten"] and b["side"] == "bad"


def test_a_trend_draws_the_baseline_per_point():
    bset = {"higher": True, "yearly": {2027: 365.0}, "quarterly": {}}
    res = {"shape": "series", "error": None, "data": {"points": [
        {"bucket": "2026-10", "label": "Oct", "value": 30},
        {"bucket": "2026-11", "label": "Nov", "value": 30},
        {"bucket": "2026-12", "label": "Dec", "value": 8}]}}
    b = bl.compute(res, bset, _tr(), time_aware=True)
    assert b["points"] == [31.0, 30.0, 8.0]      # December clipped to the 8 days so far


def test_hidden_while_a_filter_is_set_and_none_for_a_list():
    panel = {"result": {"shape": "scalar", "data": {"value": 1}}}
    bl.attach(panel, {"higher": True, "yearly": {2027: 1.0}, "quarterly": {}}, _tr(),
              time_aware=True, filtered=True)
    assert panel["baseline"] == {"hidden": True, "reason": bl.HIDDEN_FILTERED}
    rows = {"shape": "rows", "data": {"rows": []}}
    assert bl.compute(rows, {"yearly": {2027: 1.0}}, _tr(), time_aware=True) is None


def test_check_figures():
    assert bl.check_figures([{"fiscal_year": "2027", "quarter": 0, "value": "300"}]) == [
        {"fiscal_year": 2027, "quarter": 0, "value": 300.0}]
    for bad in ([{"fiscal_year": 2027, "quarter": 5, "value": 1}],
                [{"fiscal_year": 2027, "value": "x"}],
                [{"fiscal_year": 2027, "value": 1}, {"fiscal_year": 2027, "quarter": 0, "value": 2}]):
        with pytest.raises(ValueError):
            bl.check_figures(bad)


def _app(monkeypatch, store):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("ANALYTICS_ENABLED", "true")
    monkeypatch.setenv("ANALYTICS_UPGRADE", "true")
    monkeypatch.setenv("ANALYTICS_FISCAL_YEAR_START_MONTH", "7")
    get_settings.cache_clear()
    app = create_app([info_request.SPEC])
    app.state.analytics_store = store
    monkeypatch.setattr("analytics.router.current_user", lambda request: _ADMIN)
    return app


def test_saving_a_baseline_records_from_and_to(monkeypatch):
    logged = []

    async def fake_log(**kw):
        logged.append(kw)
        return True

    monkeypatch.setattr("core.action_log.log_action", fake_log)
    store = MemoryAnalyticsStore()
    with TestClient(_app(monkeypatch, store)) as c:
        r = c.put("/analytics/api/admin/baselines/active_mentors",
                  json={"higher_is_better": True, "figures": [{"fiscal_year": 2027, "quarter": 0, "value": 40}]})
        assert r.status_code == 200, r.text
        got = c.get("/analytics/api/admin/baselines/active_mentors").json()
        assert got["figures"] == [{"fiscal_year": 2027, "quarter": 0, "value": 40.0}]
        r = c.put("/analytics/api/admin/baselines/oldest_unassigned_engagements",
                  json={"higher_is_better": True, "figures": []})
        assert r.status_code == 422
    assert logged[0]["details"] == {"key": "active_mentors",
                                    "fields": {"FY2027": {"from": "", "to": "year 40"},
                                               "better": {"from": "", "to": "higher"}}}


def test_baseline_endpoints_404_while_the_upgrade_is_off(monkeypatch):
    store = MemoryAnalyticsStore()
    app = _app(monkeypatch, store)
    monkeypatch.setenv("ANALYTICS_UPGRADE", "false")
    get_settings.cache_clear()
    with TestClient(app) as c:
        assert c.get("/analytics/api/admin/baselines/active_mentors").status_code == 404
