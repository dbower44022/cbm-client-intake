"""The fiscal calendar (prds/analytics-upgrade-plan.md, AU2 and AU3): every
fiscal date comes from analytics/fiscal.py, and these tests pin it."""
from datetime import date, datetime, timezone

import pytest

from analytics import fiscal
from analytics.service import build_time_range, fiscal_month, range_payload


@pytest.mark.parametrize("fm", range(1, 13))
def test_quarters_tile_the_fiscal_year_for_every_first_month(fm):
    for fy in (2024, 2025, 2027, 2028):
        start = fiscal.year_start(fy, fm)
        assert start.day == 1 and start.month == fm
        # Named by the year it ends in (AU2).
        assert (fiscal.year_end(fy, fm) - fiscal.timedelta(days=1)).year == fy
        edges = [fiscal.quarter_start(fy, q, fm) for q in fiscal.QUARTERS] + [fiscal.year_end(fy, fm)]
        assert edges[0] == start
        for q in fiscal.QUARTERS:
            assert fiscal.quarter_end(fy, q, fm) == edges[q]
            # Every day of the quarter maps back to it.
            d = edges[q - 1]
            while d < edges[q]:
                assert fiscal.quarter_of(d, fm) == (fy, q)
                d += fiscal.timedelta(days=1)


def test_the_plans_worked_example_july_start():
    # AU2: with a July start, December 8, 2026 is Q2 FY2027.
    assert fiscal.fiscal_year(date(2026, 12, 8), 7) == 2027
    assert fiscal.quarter_of(date(2026, 12, 8), 7) == (2027, 2)
    assert fiscal.year_start(2027, 7) == date(2026, 7, 1)
    assert fiscal.year_end(2027, 7) == date(2027, 7, 1)
    assert fiscal.quarter_of(date(2026, 6, 30), 7) == (2026, 4)
    assert fiscal.quarter_of(date(2026, 7, 1), 7) == (2027, 1)


def test_january_start_is_the_calendar_year():
    assert fiscal.fiscal_year(date(2026, 12, 31), 1) == 2026
    assert fiscal.quarter_of(date(2026, 4, 1), 1) == (2026, 2)
    assert fiscal.year_start(2026, 1) == date(2026, 1, 1)


def test_a_bad_first_month_is_january():
    for bad in (0, 13, None, "x", -3):
        assert fiscal.valid_month(bad) == 1
    assert fiscal.valid_month("7") == 7


def test_leap_years():
    # A fiscal year holding February 29 has 366 days, and its quarter too.
    assert fiscal.days_in_year(2028, 1) == 366
    assert fiscal.days_in_year(2027, 1) == 365
    assert fiscal.days_in_year(2028, 7) == 366        # July 2027 to June 2028
    assert fiscal.days_in_quarter(2028, 1, 1) == 91
    assert fiscal.days_in_quarter(2027, 1, 1) == 90
    assert fiscal.shift_years(date(2028, 2, 29), -1) == date(2027, 2, 28)


def test_previous_quarter_crosses_the_year():
    assert fiscal.previous_quarter(2027, 1) == (2026, 4)
    assert fiscal.previous_quarter(2027, 3) == (2027, 2)


def test_same_days_counts_days_and_stops_at_the_earlier_end():
    q1 = fiscal.Span(date(2026, 7, 1), date(2026, 10, 1))    # 92 days
    assert fiscal.same_days(q1, 69) == fiscal.Span(date(2026, 7, 1), date(2026, 9, 8))
    assert fiscal.same_days(q1, 200).end == date(2026, 10, 1)
    # Across a leap day the rule counts days, not dates.
    leap_q1 = fiscal.Span(date(2028, 1, 1), date(2028, 4, 1))
    prior_q1 = fiscal.Span(date(2027, 1, 1), date(2027, 4, 1))
    n = fiscal.days_run(leap_q1.start, date(2028, 3, 1))     # day 61
    assert n == 61
    assert fiscal.same_days(prior_q1, n).end == date(2027, 3, 3)   # through March 2


def test_resolve_and_picker_july_start():
    today = date(2026, 12, 8)
    p = fiscal.resolve("fq", today, 7)
    assert (p.fy, p.q, p.current) == (2027, 2, True)
    assert p.label == "This quarter (Q2 FY2027)"
    last = fiscal.resolve("fq-1", today, 7)
    assert (last.fy, last.q, last.current) == (2027, 1, False)
    assert fiscal.resolve("fytd", today, 7).full.start == date(2026, 7, 1)
    assert fiscal.resolve("fy-1", today, 7).label == "Last fiscal year (FY2026)"
    assert fiscal.resolve("fq:2026:3", today, 7).full == fiscal.Span(date(2026, 1, 1), date(2026, 4, 1))
    assert fiscal.resolve("fy:2024", today, 7).full.start == date(2023, 7, 1)
    assert fiscal.resolve("nonsense", today, 7) is None
    assert fiscal.resolve("fq:2026:9", today, 7) is None
    keys = [o["key"] for o in fiscal.picker(today, 7)]
    assert keys[:3] == ["fq", "fq-1", "fq:2026:4"]
    # Earlier quarters back two fiscal years: the last is Q1 FY2025.
    assert keys[keys.index("fytd") - 1] == "fq:2025:1"
    assert keys[keys.index("fytd"):keys.index("fytd") + 3] == ["fytd", "fy-1", "fy:2025"]
    assert keys[-1] == f"fy:{2027 - fiscal.FISCAL_YEARS_BACK}"


class _S:
    def __init__(self, on, month=1):
        self.analytics_upgrade = on
        self.analytics_fiscal_year_start_month = month


def test_fiscal_month_is_none_while_the_switch_is_off():
    assert fiscal_month(_S(False, 7)) is None
    assert fiscal_month(_S(True, 7)) == 7
    assert fiscal_month(_S(True, 99)) == 1


NOW = datetime(2026, 12, 8, 15, 30, tzinfo=timezone.utc)


def test_switch_off_ranges_are_unchanged():
    tr = build_time_range("quarter", now=NOW)
    assert tr.key == "quarter" and tr.start == datetime(2026, 10, 1, tzinfo=timezone.utc)
    assert tr.store_key == "quarter" and tr.fiscal_month == 0
    assert "options" not in range_payload(tr)


def test_fiscal_ranges():
    tr = build_time_range("fq", now=NOW, fiscal_first_month=7)
    assert tr.start == datetime(2026, 10, 1, tzinfo=timezone.utc) and tr.end == NOW
    assert tr.label == "This quarter (Q2 FY2027)"
    assert tr.store_key == "fq@2026-10-01:2026-12-08"
    last = build_time_range("fq-1", now=NOW, fiscal_first_month=7)
    assert last.start == datetime(2026, 7, 1, tzinfo=timezone.utc)
    assert last.end == datetime(2026, 9, 30, 23, 59, 59, tzinfo=timezone.utc)
    # A page saved with a calendar preset opens on its fiscal twin.
    assert build_time_range("quarter", now=NOW, fiscal_first_month=7).key == "fq"
    assert build_time_range("ytd", now=NOW, fiscal_first_month=7).start == datetime(2026, 7, 1, tzinfo=timezone.utc)
    # Rolling ranges stay; an unknown key falls back to the default.
    assert build_time_range("last30d", now=NOW, fiscal_first_month=7).key == "last30d"
    assert build_time_range("zzz", now=NOW, fiscal_first_month=7).key == "last12mo"
    body = range_payload(tr)
    assert body["fiscalFirstMonth"] == 7
    assert [o["key"] for o in body["options"]][-1] == "custom"


def test_a_custom_range_includes_its_end_day():
    tr = build_time_range("custom", custom_from="2025-01-01", custom_to="2025-03-31",
                          now=NOW, fiscal_first_month=1)
    assert tr.end == datetime(2025, 3, 31, 23, 59, 59, tzinfo=timezone.utc)
    assert tr.label == "Jan 1, 2025 to Mar 31, 2025"
