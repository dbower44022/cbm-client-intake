"""The fiscal calendar: every fiscal date the analytics compute comes from here
(prds/analytics-upgrade-plan.md, rulings AU2 and AU3).

**AU2.** A fiscal year is set by its first month (``ANALYTICS_FISCAL_YEAR_START_MONTH``,
1 to 12, default 1) and always starts on the 1st. It is named by the calendar
year in which it ENDS: with a July start, July 2026 to June 2027 is FY2027, and
December 8, 2026 is Q2 FY2027. Quarters Q1 to Q4 count from the first month.
With the default January start the fiscal year is the calendar year.

**AU3.** A period not yet over is compared with the SAME DAYS of the earlier
period: the earlier span starts at the earlier period's first day and runs for
as many days as the current period has run, never past the earlier period's
end. Day 69 of Q2 is compared with day 69 of Q1. The rule counts days, not
calendar dates, so across February 29 the earlier span can end one date
later than the same calendar date: day 61 of 2028 is March 1, and day 61 of
2027 is March 2.

Every date here is a calendar day in UTC, the zone the CRM stores datetimes
in. A span is ``[start, end)``: the first day included, the end day excluded.
Nothing else in the application computes a fiscal date.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Optional

QUARTERS = (1, 2, 3, 4)
#: Earlier quarters offered in the picker: back to Q1 of the fiscal year two
#: before this one (AU2, "each earlier quarter back two fiscal years").
QUARTER_YEARS_BACK = 2
#: Earlier fiscal years offered in the picker (AU2, "any earlier fiscal year").
FISCAL_YEARS_BACK = 8


def valid_month(first_month) -> int:
    """The first month as 1 to 12; anything else is January (the default)."""
    try:
        m = int(first_month)
    except (TypeError, ValueError):
        return 1
    return m if 1 <= m <= 12 else 1


def _add_months(d: date, months: int) -> date:
    """The 1st of the month ``months`` after ``d``'s month."""
    idx = d.year * 12 + (d.month - 1) + months
    return date(idx // 12, idx % 12 + 1, 1)


# --- years and quarters ---------------------------------------------------------

def fiscal_year(d: date, first_month) -> int:
    """The fiscal year a day falls in, named by the year in which it ends."""
    fm = valid_month(first_month)
    if fm == 1:
        return d.year
    return d.year + 1 if d.month >= fm else d.year


def year_start(fy: int, first_month) -> date:
    """The first day of fiscal year ``fy``."""
    fm = valid_month(first_month)
    return date(fy, 1, 1) if fm == 1 else date(fy - 1, fm, 1)


def year_end(fy: int, first_month) -> date:
    """The day after fiscal year ``fy`` ends (exclusive)."""
    return year_start(fy + 1, first_month)


def quarter_of(d: date, first_month) -> tuple[int, int]:
    """``(fiscal year, quarter 1 to 4)`` of a day."""
    fy = fiscal_year(d, first_month)
    start = year_start(fy, first_month)
    months = (d.year - start.year) * 12 + (d.month - start.month)
    return fy, months // 3 + 1


def quarter_start(fy: int, q: int, first_month) -> date:
    return _add_months(year_start(fy, first_month), 3 * (q - 1))


def quarter_end(fy: int, q: int, first_month) -> date:
    """The day after the quarter ends (exclusive)."""
    return _add_months(year_start(fy, first_month), 3 * q)


def previous_quarter(fy: int, q: int) -> tuple[int, int]:
    return (fy, q - 1) if q > 1 else (fy - 1, 4)


def quarter_label(fy: int, q: int) -> str:
    return f"Q{q} FY{fy}"


def year_label(fy: int) -> str:
    return f"FY{fy}"


def days_in_year(fy: int, first_month) -> int:
    return (year_end(fy, first_month) - year_start(fy, first_month)).days


def days_in_quarter(fy: int, q: int, first_month) -> int:
    return (quarter_end(fy, q, first_month) - quarter_start(fy, q, first_month)).days


# --- spans -------------------------------------------------------------------------

@dataclass(frozen=True)
class Span:
    """A run of whole days, ``[start, end)``."""

    start: date
    end: date

    @property
    def days(self) -> int:
        return (self.end - self.start).days

    def label(self) -> str:
        last = self.end - timedelta(days=1)
        return f"{fmt_day(self.start)} to {fmt_day(last)}"


def fmt_day(d: date) -> str:
    return f"{d:%b} {d.day}, {d.year}"


def same_days(earlier: Span, elapsed_days: int) -> Span:
    """AU3's day-count rule: the first ``elapsed_days`` days of an earlier
    period, never past its end."""
    n = max(0, min(int(elapsed_days), earlier.days))
    return Span(earlier.start, earlier.start + timedelta(days=n))


def days_run(period_start: date, today: date) -> int:
    """How many days a period has run, today included."""
    return max(0, (today - period_start).days + 1)


def shift_years(d: date, years: int) -> date:
    """The same calendar date ``years`` earlier or later; February 29 lands
    on February 28 in a year without one."""
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        return d.replace(year=d.year + years, day=28)


# --- datetimes, as the engine's TimeRange holds them ---------------------------------

def day_start(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=timezone.utc)


def day_last_moment(end_exclusive: date) -> datetime:
    """The last second before ``end_exclusive``: a range's inclusive end."""
    return day_start(end_exclusive) - timedelta(seconds=1)


def to_day(dt: Optional[datetime]) -> Optional[date]:
    if dt is None:
        return None
    return dt.astimezone(timezone.utc).date()


# --- the picker ----------------------------------------------------------------------

@dataclass(frozen=True)
class Period:
    """A fiscal period the picker offers, resolved for one day."""

    key: str             # 'fq', 'fq-1', 'fq:2026:3', 'fytd', 'fy-1', 'fy:2024'
    label: str
    kind: str            # 'quarter' | 'year'
    fy: int
    q: Optional[int]     # quarter number, or None for a year
    full: Span           # the whole period
    current: bool        # the period contains today (it is not over)


def _quarter_period(key: str, fy: int, q: int, fm: int, today: date, label: str) -> Period:
    full = Span(quarter_start(fy, q, fm), quarter_end(fy, q, fm))
    return Period(key, label, "quarter", fy, q, full, full.start <= today < full.end)


def _year_period(key: str, fy: int, fm: int, today: date, label: str) -> Period:
    full = Span(year_start(fy, fm), year_end(fy, fm))
    return Period(key, label, "year", fy, None, full, full.start <= today < full.end)


def resolve(key: str, today: date, first_month) -> Optional[Period]:
    """A fiscal preset key resolved on ``today``, or None if it is not one."""
    fm = valid_month(first_month)
    fy, q = quarter_of(today, fm)
    if key == "fq":
        return _quarter_period(key, fy, q, fm, today, f"This quarter ({quarter_label(fy, q)})")
    if key == "fq-1":
        pfy, pq = previous_quarter(fy, q)
        return _quarter_period(key, pfy, pq, fm, today, f"Last quarter ({quarter_label(pfy, pq)})")
    if key == "fytd":
        return _year_period(key, fy, fm, today, f"Fiscal year to date ({year_label(fy)})")
    if key == "fy-1":
        return _year_period(key, fy - 1, fm, today, f"Last fiscal year ({year_label(fy - 1)})")
    parts = key.split(":")
    try:
        if parts[0] == "fq" and len(parts) == 3:
            kfy, kq = int(parts[1]), int(parts[2])
            if kq in QUARTERS and 1900 < kfy < 3000:
                return _quarter_period(key, kfy, kq, fm, today, quarter_label(kfy, kq))
        if parts[0] == "fy" and len(parts) == 2:
            kfy = int(parts[1])
            if 1900 < kfy < 3000:
                return _year_period(key, kfy, fm, today, year_label(kfy))
    except ValueError:
        return None
    return None


def picker(today: date, first_month) -> list[dict[str, str]]:
    """The fiscal choices, in the order the picker shows them (AU2): this
    quarter, last quarter, each earlier quarter back two fiscal years, fiscal
    year to date, last fiscal year and the earlier fiscal years."""
    fm = valid_month(first_month)
    fy, q = quarter_of(today, fm)
    out = [{"key": "fq", "label": resolve("fq", today, fm).label, "group": "Fiscal quarters"},
           {"key": "fq-1", "label": resolve("fq-1", today, fm).label, "group": "Fiscal quarters"}]
    cfy, cq = previous_quarter(*previous_quarter(fy, q))
    while cfy >= fy - QUARTER_YEARS_BACK:
        out.append({"key": f"fq:{cfy}:{cq}", "label": quarter_label(cfy, cq),
                    "group": "Fiscal quarters"})
        cfy, cq = previous_quarter(cfy, cq)
    out.append({"key": "fytd", "label": resolve("fytd", today, fm).label, "group": "Fiscal years"})
    out.append({"key": "fy-1", "label": resolve("fy-1", today, fm).label, "group": "Fiscal years"})
    for back in range(2, FISCAL_YEARS_BACK + 1):
        out.append({"key": f"fy:{fy - back}", "label": year_label(fy - back), "group": "Fiscal years"})
    return out


# --- AU3: the earlier period ------------------------------------------------------------

COMPARE_NONE = "none"
COMPARE_PREVIOUS = "previous"
COMPARE_YEAR = "year"
COMPARE_MODES = (COMPARE_NONE, COMPARE_PREVIOUS, COMPARE_YEAR)
COMPARE_LABELS = {COMPARE_NONE: "Nothing", COMPARE_PREVIOUS: "Previous period",
                  COMPARE_YEAR: "Same period last year"}


@dataclass(frozen=True)
class Earlier:
    """The earlier span a range is compared with, and the earlier period's
    whole span (for "hover shows the earlier period's full total")."""

    span: Span
    full: Span
    partial: bool        # the current period is not over, so span < full


def earlier_for_period(p: Period, mode: str, today: date, first_month) -> Optional[Earlier]:
    """The earlier span for a fiscal period: the previous quarter or year, or
    the same quarter or year one fiscal year before. A period not over is
    compared day for day (AU3); a completed one whole to whole."""
    fm = valid_month(first_month)
    if mode == COMPARE_PREVIOUS:
        if p.kind == "quarter":
            efy, eq = previous_quarter(p.fy, p.q)
            full = Span(quarter_start(efy, eq, fm), quarter_end(efy, eq, fm))
        else:
            full = Span(year_start(p.fy - 1, fm), year_end(p.fy - 1, fm))
    elif mode == COMPARE_YEAR:
        if p.kind == "quarter":
            full = Span(quarter_start(p.fy - 1, p.q, fm), quarter_end(p.fy - 1, p.q, fm))
        else:
            full = Span(year_start(p.fy - 1, fm), year_end(p.fy - 1, fm))
    else:
        return None
    if p.current:
        span = same_days(full, days_run(p.full.start, today))
        return Earlier(span, full, span.end < full.end)
    return Earlier(full, full, False)


def earlier_for_span(current: Span, mode: str) -> Optional[Earlier]:
    """The earlier span for a rolling or custom range: the equal span just
    before it, or the same dates one year earlier. Whole to whole."""
    if mode == COMPARE_PREVIOUS:
        span = Span(current.start - timedelta(days=current.days), current.start)
    elif mode == COMPARE_YEAR:
        span = Span(shift_years(current.start, -1), shift_years(current.end, -1))
    else:
        return None
    return Earlier(span, span, False)


# --- AU4: a baseline spread by days ----------------------------------------------------

def spread(yearly: dict[int, float], quarterly: dict[tuple[int, int], float],
           span: Span, first_month) -> Optional[float]:
    """The baseline for a span: each day carries its fiscal year's figure
    divided by that year's days, or its quarter's figure divided by that
    quarter's days where the quarter has one (quarter figures win, AU4). A
    fiscal year with no figure carries the last earlier year's figures
    forward, quarters included. None when no day of the span has a figure."""
    fm = valid_month(first_month)
    if span.days <= 0:
        return None
    total, any_day = 0.0, False
    d = span.start
    while d < span.end:
        fy, q = quarter_of(d, fm)
        src = carried_year(yearly, quarterly, fy)
        # Walk the rest of this quarter at once, to the span's end.
        q_end = min(quarter_end(fy, q, fm), span.end)
        n = (q_end - d).days
        if src is not None:
            if (src, q) in quarterly:
                total += quarterly[(src, q)] * n / days_in_quarter(fy, q, fm)
                any_day = True
            elif src in yearly:
                total += yearly[src] * n / days_in_year(fy, fm)
                any_day = True
        d = q_end
    return round(total, 2) if any_day else None


def carried_year(yearly: dict[int, float], quarterly: dict[tuple[int, int], float],
                 fy: int) -> Optional[int]:
    """The fiscal year whose figures apply to ``fy``: itself, or the last
    earlier year with any figure (AU4, "an unset year carries the last figure
    forward")."""
    years = {y for y in yearly} | {y for (y, _) in quarterly}
    earlier = [y for y in years if y <= fy]
    return max(earlier) if earlier else None


def as_written(yearly: dict[int, float], quarterly: dict[tuple[int, int], float],
               day: date, first_month) -> Optional[float]:
    """A current-state metric's or a percentage's baseline: the figure as
    written for the quarter or fiscal year containing ``day``, never spread
    (AU4). A quarter figure wins."""
    fm = valid_month(first_month)
    fy, q = quarter_of(day, fm)
    src = carried_year(yearly, quarterly, fy)
    if src is None:
        return None
    if (src, q) in quarterly:
        return quarterly[(src, q)]
    return yearly.get(src)


# --- AU8: a trend's interval ----------------------------------------------------------

INTERVALS = ("day", "week", "month", "quarter", "fiscal_year")


def bucket_start(d: date, interval: str, first_month) -> date:
    """The first day of the bucket a day falls in. Weeks start on Monday;
    quarters and years are fiscal (AU2)."""
    fm = valid_month(first_month)
    if interval == "day":
        return d
    if interval == "week":
        return d - timedelta(days=d.weekday())
    if interval == "quarter":
        fy, q = quarter_of(d, fm)
        return quarter_start(fy, q, fm)
    if interval == "fiscal_year":
        return year_start(fiscal_year(d, fm), fm)
    return date(d.year, d.month, 1)


def bucket_next(start: date, interval: str) -> date:
    if interval == "day":
        return start + timedelta(days=1)
    if interval == "week":
        return start + timedelta(days=7)
    if interval == "quarter":
        return _add_months(start, 3)
    if interval == "fiscal_year":
        return _add_months(start, 12)
    return _add_months(start, 1)


def bucket_label(start: date, interval: str, first_month) -> str:
    fm = valid_month(first_month)
    if interval == "day":
        return fmt_day(start)
    if interval == "week":
        return f"Week of {start:%b} {start.day}, {start.year}"
    if interval == "quarter":
        return quarter_label(*quarter_of(start, fm))
    if interval == "fiscal_year":
        return year_label(fiscal_year(start, fm))
    return f"{start:%b} {start.year}"


def buckets(first: date, last: date, interval: str, first_month) -> list[Span]:
    """Every bucket from the one holding ``first`` to the one holding
    ``last``, in order."""
    out = []
    s = bucket_start(first, interval, first_month)
    while s <= last:
        n = bucket_next(s, interval)
        out.append(Span(s, n))
        s = n
    return out
