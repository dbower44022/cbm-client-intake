"""Excel downloads (prds/analytics-upgrade-plan.md, AU6)."""
from __future__ import annotations

import io
from datetime import date, datetime

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from analytics import export
from tests.test_analytics_drill import _ADMIN, _VIEWER, Fake, _app, _clear  # noqa: F401


def _wb(data: bytes):
    return load_workbook(io.BytesIO(data))


def test_dates_are_dates_codes_and_phones_stay_text_and_no_formulas():
    listing = {"columns": [
        {"key": "name", "label": "Name", "type": "varchar"},
        {"key": "createdAt", "label": "Created", "type": "datetime"},
        {"key": "startDate", "label": "Start", "type": "date"},
        {"key": "billingAddressPostalCode", "label": "ZIP", "type": "varchar"},
        {"key": "phoneNumber", "label": "Phone", "type": "phone"},
        {"key": "hours", "label": "Hours", "type": "int"}],
        "rows": [{"name": "=HYPERLINK(\"x\")", "createdAt": "2026-12-08 15:30:00",
                  "startDate": "2026-12-01", "billingAddressPostalCode": "01234",
                  "phoneNumber": "2165550100", "hours": 3}], "heading": "1 record"}
    ws = _wb(export.list_workbook(listing, title="T", range_label="R", who="W"))["Records"]
    assert ws["A1"].font.bold and ws.freeze_panes == "A2"
    assert ws["B1"].value == "Created (UTC)"
    assert ws["A2"].data_type == "s" and ws["A2"].value.startswith("=HYPERLINK")
    assert ws["B2"].value == datetime(2026, 12, 8, 15, 30)
    assert ws["C2"].value in (date(2026, 12, 1), datetime(2026, 12, 1))
    assert ws["D2"].value == "01234" and ws["D2"].number_format == "@"
    assert ws["E2"].value == "2165550100" and ws["E2"].data_type == "s"
    assert ws["F2"].value == 3


def test_a_panel_carries_its_comparison_and_baseline():
    panel = {"title": "New clients", "result": {"shape": "scalar", "data": {"value": 60}},
             "comparison": {"available": True, "modeLabel": "Same period last year",
                            "earlierSpan": "Oct 1, 2025 to Dec 8, 2025", "partial": False,
                            "summary": {"earlier": 50, "diff": 10, "pct": 20.0}},
             "baseline": {"value": 57, "pct": 5.3}}
    wb = _wb(export.panel_workbook(panel, {"available": False, "reason": "why"},
                                   page_title="P", range_label="Q2 FY2027", who="Ana"))
    assert wb.sheetnames == ["Figures", "Records", "About"]
    ws = wb["Figures"]
    heads = [c.value for c in ws[1]]
    assert heads[:2] == ["Figure", "Value"] and "Baseline" in heads
    assert [c.value for c in ws[2]][:5] == ["New clients", 60, 50, 10, 20]
    assert wb["Records"]["A2"].value == "why"


def test_the_endpoints_download_only_what_the_viewer_sees(monkeypatch):
    logged = []

    async def fake_log(**kw):
        logged.append(kw)
        return True

    monkeypatch.setattr("core.action_log.log_action", fake_log)
    org, viewer = Fake(), Fake(visible={"e2"})
    body = {"page": "system-overview", "panel": "engagements_by_status", "item": {"label": "Submitted"}}
    with TestClient(_app(monkeypatch, user=_VIEWER, org=org, viewer=viewer)) as c:
        r = c.post("/analytics/api/export/drill", json=body)
        assert r.status_code == 200, r.text
        assert r.headers["content-type"].startswith(export.XLSX)
        ws = _wb(r.content)["Records"]
        assert [ws.cell(row=i, column=1).value for i in range(2, ws.max_row + 1)] == ["Bravo"]
        r = c.post("/analytics/api/export/panel", json=dict(body, item={}))
        assert r.status_code == 200, r.text
        wb = _wb(r.content)
        assert wb["Figures"]["A1"].value == "Label"
        assert wb["Records"].max_row == 2       # only e2 is within the viewer's access
    assert [k["action"] for k in logged] == ["Analytics Exported", "Analytics Exported"]


def test_a_download_is_recorded_naming_no_crm_record(monkeypatch):
    """The CRM refuses a row whose record is not one of its record types, as
    "Analytics" is not, so no download was ever recorded (#168)."""
    from core import action_log

    stored = []

    class Crm:
        async def create(self, entity, payload):
            if payload.get("recordType", "CEngagement") not in ("CEngagement", "CMentorProfile"):
                raise RuntimeError("HTTP 400 field: record, type: valid")
            stored.append((entity, payload))
            return {"id": "L1"}

    async def available(client):
        return True

    monkeypatch.setattr(action_log, "_actionlog_client", Crm)
    monkeypatch.setattr(action_log, "_entity_available", available)
    body = {"page": "system-overview", "panel": "engagements_by_status", "item": {}}
    with TestClient(_app(monkeypatch, user=_VIEWER, org=Fake(), viewer=Fake(visible={"e2"}))) as c:
        r = c.post("/analytics/api/export/panel", json=body)
    assert r.status_code == 200, r.text
    (entity, row), = stored
    assert entity == "CActionLog" and row["actionType"] == "Analytics Exported"
    assert not {"recordType", "recordId", "parentType", "parentId"} & row.keys()
    assert '"key": "system-overview"' in row["details"] and '"rows"' in row["details"]
