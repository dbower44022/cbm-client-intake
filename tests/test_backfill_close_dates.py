"""Ruling 136: closed engagements get their close date from the CRM's
status-change notes (scripts/backfill_close_dates.py)."""
import asyncio

import pytest

from core import history
from scripts import backfill_close_dates as bf

SF = "engagementStatus"


def status_note(at: str, value: str) -> dict:
    """EspoCRM 9's status change: an Update note carrying ``value``."""
    return {"type": "Update", "createdAt": at, "data": {"field": SF, "value": value}}


def field_note(at: str, value: str) -> dict:
    """A tracked-field change: was/became attributes."""
    return {"type": "Update", "createdAt": at,
            "data": {"fields": [SF], "attributes": {"was": {SF: "Active"}, "became": {SF: value}}}}


def test_the_closing_date_is_the_note_date():
    assert bf.closed_on([status_note("2025-03-04 15:00:00", "Completed")], SF) == "2025-03-04"


def test_tracked_field_notes_count_too():
    assert bf.closed_on([field_note("2025-05-06 09:00:00", "Abandoned")], SF) == "2025-05-06"


def test_closed_to_closed_keeps_the_first_closing():
    notes = [status_note("2025-03-04 10:00:00", "Completed"),
             status_note("2025-06-01 10:00:00", "Inactive")]
    assert bf.closed_on(notes, SF) == "2025-03-04"


def test_reopened_and_closed_again_takes_the_last_closing():
    notes = [status_note("2025-01-10 10:00:00", "Completed"),
             status_note("2025-02-10 10:00:00", "Active"),
             status_note("2025-04-20 10:00:00", "Abandoned")]
    assert bf.closed_on(list(reversed(notes)), SF) == "2025-04-20"  # stream order is newest first


def test_no_closing_note_or_ending_open_gives_none():
    assert bf.closed_on([], SF) is None
    assert bf.closed_on([{"type": "Create", "createdAt": "2025-01-01 00:00:00", "data": {}}], SF) is None
    # The last note shows it open; the move to closed was never recorded.
    assert bf.closed_on([status_note("2025-01-10 10:00:00", "Completed"),
                         status_note("2025-02-10 10:00:00", "Active")], SF) is None


class FakeCRM:
    def __init__(self, rows, readonly=False):
        self.rows = {r["id"]: dict(r) for r in rows}
        self.readonly = readonly
        self.updates = []

    async def metadata(self, key):
        if key == "scopes.CEngagement":
            return {"statusField": SF, "stream": True}
        return {SF: {"type": "enum"}, "closeDate": {"type": "date", "readOnly": self.readonly}}

    async def list(self, entity, **kw):
        page = [dict(r) for r in self.rows.values() if not r.get("closeDate")]
        return {"list": page, "total": len(page)}

    async def get(self, entity, rid, select=None):
        return dict(self.rows[rid])

    async def update(self, entity, rid, changes):
        self.updates.append((rid, changes))
        self.rows[rid].update(changes)


@pytest.fixture
def streams(monkeypatch):
    notes = {}

    async def fake(client, entity, rid):
        return notes.get(rid, []), False
    monkeypatch.setattr(history, "_stream_notes", fake)
    return notes


def test_dry_run_writes_nothing(streams):
    crm = FakeCRM([{"id": "e1", "name": "A", SF: "Completed"}])
    streams["e1"] = [status_note("2025-03-04 15:00:00", "Completed")]
    assert asyncio.run(bf.run(crm, apply=False)) == 0
    assert crm.updates == []


def test_apply_writes_found_dates_and_leaves_the_rest_empty(streams, capsys):
    crm = FakeCRM([{"id": "e1", "name": "A", SF: "Completed"},
                   {"id": "e2", "name": "B", SF: "Inactive"}])
    streams["e1"] = [status_note("2025-03-04 15:00:00", "Completed")]
    assert asyncio.run(bf.run(crm, apply=True)) == 0
    assert crm.updates == [("e1", {"closeDate": "2025-03-04"})]
    out = capsys.readouterr().out
    assert "with none (keep the created-date fallback): 1" in out
    assert "B [e2]" in out


def test_a_date_set_meanwhile_is_never_overwritten(streams):
    crm = FakeCRM([{"id": "e1", "name": "A", SF: "Completed"}])
    streams["e1"] = [status_note("2025-03-04 15:00:00", "Completed")]

    async def get(entity, rid, select=None):
        return {"id": rid, "closeDate": "2025-09-09"}
    crm.get = get
    assert asyncio.run(bf.run(crm, apply=True)) == 0
    assert crm.updates == []


def test_apply_refuses_a_read_only_close_date(streams):
    crm = FakeCRM([{"id": "e1", "name": "A", SF: "Completed"}], readonly=True)
    streams["e1"] = [status_note("2025-03-04 15:00:00", "Completed")]
    assert asyncio.run(bf.run(crm, apply=True)) == 2
    assert crm.updates == []
