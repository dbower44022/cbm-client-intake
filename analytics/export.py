"""Excel downloads (prds/analytics-upgrade-plan.md, AU6).

Every panel and every drill-down list downloads as an Excel workbook
(.xlsx). Dates are dates, ZIP codes and telephone numbers stay text, the
header row is bold and frozen. A panel's workbook carries its figures as
shown, with the comparison and the baseline, on its first sheet, and the
records behind them on a second, read under AU5: only the rows the viewer
could see. A third sheet says what the workbook holds and when it was made.

Every text cell is written as text, so a value beginning with ``=`` is never
read by Excel as a formula.
"""
from __future__ import annotations

import io
import re
from datetime import date, datetime, timezone
from typing import Any, Optional

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
DATE_FMT = "mmm d, yyyy"
DATETIME_FMT = "mmm d, yyyy h:mm AM/PM"
TEXT_FMT = "@"
#: Field names kept as text whatever their value looks like.
TEXT_NAME = re.compile(r"(zip|postal|phone|mobile|fax|ein|taxid|code)", re.I)
_DT = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2}))?)?$")
SHEET_MAX = 31


def _as_date(value: Any, ftype: str) -> Optional[Any]:
    if not isinstance(value, str):
        return None
    m = _DT.match(value.strip())
    if not m:
        return None
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if m.group(4) is None or ftype == "date":
        return date(y, mo, d)
    # The CRM's datetimes are UTC; Excel has no zone, so the cell holds UTC
    # and the column heading says so.
    return datetime(y, mo, d, int(m.group(4)), int(m.group(5)), int(m.group(6) or 0))


def _put(ws, row: int, col: int, value: Any, *, ftype: str = "", name: str = "") -> None:
    cell = ws.cell(row=row, column=col)
    if value is None or value == "":
        return
    if isinstance(value, (list, tuple)):
        value = ", ".join(str(v) for v in value)
    if isinstance(value, bool):
        cell.value = "Yes" if value else "No"
        return
    if isinstance(value, (int, float)) and not TEXT_NAME.search(name) and ftype not in ("phone", "varchar"):
        cell.value = value
        return
    if ftype in ("date", "datetime", "datetimeOptional") or name in ("createdAt", "modifiedAt"):
        d = _as_date(value, ftype)
        if d is not None:
            cell.value = d
            cell.number_format = DATETIME_FMT if isinstance(d, datetime) else DATE_FMT
            return
    cell.value = str(value)
    cell.data_type = "s"          # never a formula
    if TEXT_NAME.search(name) or ftype == "phone":
        cell.number_format = TEXT_FMT


def _header(ws, labels: list[str]) -> None:
    for i, label in enumerate(labels, start=1):
        c = ws.cell(row=1, column=i, value=str(label))
        c.data_type = "s"
        c.font = Font(bold=True)
    ws.freeze_panes = "A2"


def _widths(ws, labels: list[str]) -> None:
    for i, label in enumerate(labels, start=1):
        width = len(str(label))
        for row in ws.iter_rows(min_row=2, max_row=min(ws.max_row, 200), min_col=i, max_col=i):
            v = row[0].value
            width = max(width, len(v.strftime("%b %d, %Y %I:%M %p")) if isinstance(v, datetime)
                        else 12 if isinstance(v, date) else len(str(v)) if v is not None else 0)
        ws.column_dimensions[get_column_letter(i)].width = min(max(10, width + 2), 60)


def records_sheet(ws, listing: dict[str, Any]) -> None:
    """A drill-down list as a sheet: the CRM's columns, then the rows."""
    cols = listing.get("columns") or []
    labels = [c["label"] + (" (UTC)" if c.get("type") in ("datetime", "datetimeOptional") else "")
              for c in cols]
    _header(ws, labels or ["Records"])
    for r, row in enumerate(listing.get("rows") or [], start=2):
        for c, col in enumerate(cols, start=1):
            _put(ws, r, c, row.get(col["key"]), ftype=col.get("type") or "", name=col["key"])
    _widths(ws, labels or ["Records"])


def _figures(ws, panel: dict[str, Any]) -> None:
    """A panel's figures as shown, with the comparison and the baseline."""
    res = panel.get("result") or {}
    data = res.get("data") or {}
    shape = res.get("shape")
    cmp = panel.get("comparison") or {}
    has_cmp = bool(cmp.get("available"))
    base = panel.get("baseline") or {}
    has_base = "value" in base
    if res.get("error"):
        _header(ws, ["Note"])
        _put(ws, 2, 1, res["error"])
        return
    if shape == "scalar":
        labels = ["Figure", "Value"]
        values: list[Any] = [panel.get("title") or "", data.get("value")]
        if has_cmp:
            s = cmp.get("summary") or {}
            labels += [f"{cmp.get('modeLabel')} ({cmp.get('earlierSpan')})", "Difference", "Difference %"]
            values += [s.get("earlier"), s.get("diff"), s.get("pct")]
            if cmp.get("partial"):
                labels.append(f"Whole earlier period ({cmp.get('fullSpan')})")
                values.append(cmp.get("fullTotal"))
        if has_base:
            labels += ["Baseline", "Above or below baseline %"]
            values += [base.get("value"), base.get("pct")]
        _header(ws, labels)
        for i, v in enumerate(values, start=1):
            _put(ws, 2, i, v)
        _widths(ws, labels)
        return
    if shape == "series":
        labels = ["Period", "Value"]
        pts = data.get("points") or []
        earlier = cmp.get("points") or [] if has_cmp else []
        if has_cmp:
            labels += ["Earlier period", "Earlier value"]
        if has_base and base.get("points"):
            labels.append("Baseline")
        _header(ws, labels)
        for r, p in enumerate(pts, start=2):
            vals = [p.get("label"), p.get("value")]
            if has_cmp:
                e = earlier[r - 2] if r - 2 < len(earlier) else {}
                vals += [e.get("label"), e.get("value")]
            if has_base and base.get("points"):
                bp = base["points"]
                vals.append(bp[r - 2] if r - 2 < len(bp) else None)
            for c, v in enumerate(vals, start=1):
                _put(ws, r, c, v)
        _widths(ws, labels)
        return
    if shape == "breakdown":
        labels = ["Place"] if any("rank" in i for i in data.get("items") or []) else []
        labels += ["Label", "Value"]
        earlier = cmp.get("items") or {} if has_cmp else {}
        if has_cmp:
            labels += ["Earlier value", "Difference"]
        if data.get("funnel"):
            labels.append("Conversion from the step before %")
        _header(ws, labels)
        for r, it in enumerate(data.get("items") or [], start=2):
            vals = ([it.get("rank")] if labels[0] == "Place" else []) + [it.get("label"), it.get("value")]
            if has_cmp:
                was = earlier.get(str(it.get("id") or it.get("label")))
                vals += [was, None if was is None else (it.get("value") or 0) - was]
            if data.get("funnel"):
                vals.append(it.get("conversion"))
            for c, v in enumerate(vals, start=1):
                _put(ws, r, c, v)
        _widths(ws, labels)
        return
    if shape == "matrix":
        cols = data.get("columns") or []
        _header(ws, [data.get("rowLabel") or ""] + cols)
        for r, row in enumerate(data.get("rows") or [], start=2):
            _put(ws, r, 1, row.get("label"))
            for c, v in enumerate(row.get("values") or [], start=2):
                _put(ws, r, c, v)
        _widths(ws, [data.get("rowLabel") or ""] + cols)
        return
    if shape == "rows":
        cols = data.get("columns") or []
        records_sheet(ws, {"columns": [{"key": c["key"], "label": c["label"]} for c in cols],
                           "rows": data.get("rows") or []})
        return
    _header(ws, ["Note"])
    _put(ws, 2, 1, "This panel has no figures to download.")


def _about(ws, lines: list[tuple[str, Any]]) -> None:
    _header(ws, ["What", "Detail"])
    for r, (k, v) in enumerate(lines, start=2):
        _put(ws, r, 1, k)
        _put(ws, r, 2, v)
    _widths(ws, ["What", "Detail"])


def _title(text: str) -> str:
    return re.sub(r"[\[\]:*?/\\]", " ", text or "Sheet")[:SHEET_MAX] or "Sheet"


def panel_workbook(panel: dict[str, Any], records: Optional[dict[str, Any]], *,
                   page_title: str, range_label: str, who: str, filters: str = "") -> bytes:
    """A panel's figures (sheet 1), its records (sheet 2) and what it holds."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Figures"
    _figures(ws, panel)
    rec = wb.create_sheet("Records")
    if records and records.get("available"):
        records_sheet(rec, records)
    else:
        _header(rec, ["Records"])
        _put(rec, 2, 1, (records or {}).get("reason") or "This panel has no records to list.")
    about = wb.create_sheet("About")
    lines: list[tuple[str, Any]] = [
        ("Panel", panel.get("title") or ""), ("Page", page_title), ("Date range", range_label)]
    cmp = panel.get("comparison") or {}
    if cmp.get("available"):
        lines.append(("Comparison", f"{cmp.get('modeLabel')}: {cmp.get('earlierSpan')}"))
    elif cmp:
        lines.append(("Comparison", cmp.get("reason") or "None"))
    if filters:
        lines.append(("Filters", filters))
    if records and records.get("available"):
        lines.append(("Records", records.get("heading") or ""))
    lines += [("Made by", who), ("Made at (UTC)", datetime.now(timezone.utc).replace(tzinfo=None))]
    _about(about, lines)
    return _bytes(wb)


def list_workbook(listing: dict[str, Any], *, title: str, range_label: str, who: str) -> bytes:
    """A drill-down list (one sheet) and what it holds."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Records"
    records_sheet(ws, listing)
    about = wb.create_sheet("About")
    _about(about, [("Records behind", title), ("Date range", range_label),
                   ("Records", listing.get("heading") or ""), ("Made by", who),
                   ("Made at (UTC)", datetime.now(timezone.utc).replace(tzinfo=None))])
    return _bytes(wb)


def _bytes(wb: Workbook) -> bytes:
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def file_name(title: str) -> str:
    """``<title>-<MM-DD-YY>.xlsx``, safe for a download header."""
    part = re.sub(r"[^A-Za-z0-9]+", "-", title or "analytics").strip("-").lower()[:60] or "analytics"
    return f"{part}-{datetime.now(timezone.utc):%m-%d-%y}.xlsx"
