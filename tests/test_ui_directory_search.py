"""The Workspace Directories' search, filters and count (UI-31, UI_GRIDS;
v0.442.0): every word must match in some column shown; the whole list's size
comes back for "12 of 184 companies"; chips, memory and UI-29 on the page."""

from __future__ import annotations

import asyncio
from pathlib import Path

from directory import service
from directory.config import COMPANIES

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "directory" / "frontend" / "app.js").read_text()


def test_every_word_must_match_in_some_column():
    w = service._word_where(["retail", "lakewood"], ["name", "addressCity"])
    assert w == [
        {"type": "or", "value": [{"type": "contains", "attribute": "name", "value": "retail"},
                                 {"type": "contains", "attribute": "addressCity", "value": "retail"}]},
        {"type": "or", "value": [{"type": "contains", "attribute": "name", "value": "lakewood"},
                                 {"type": "contains", "attribute": "addressCity", "value": "lakewood"}]},
    ]
    where = service._where(COMPANIES, "a b", {}, {}, ["name"], words=True)
    assert where == [{"type": "contains", "attribute": "name", "value": "a"},
                     {"type": "contains", "attribute": "name", "value": "b"}]


def test_the_search_covers_the_stored_text_columns_shown():
    class Meta:
        async def fields(self):
            return {"name": {"type": "varchar"}, "website": {"type": "url"},
                    "accountName": {"type": "link", "notStorable": True},
                    "phoneNumber": {"type": "phone"}}
    cols = [{"key": "name"}, {"key": "website"}, {"key": "accountName"}, {"key": "phoneNumber"}]
    got = asyncio.run(service._shown_search_fields(Meta(), COMPANIES, cols))
    assert got == ["name", "website", "phoneNumber"]


def test_the_page_follows_ui_31():
    for text in ('params.set("words", "1")', "CBMGrid.filterChips(", "CBMGrid.highlightRow(",
                 "grid.saveFilters(state.applied)", "onFilters: uiOn()", '"company|companies"',
                 '"Clear search"', '"Clear filters"', "state.allTotal"):
        assert text in APP, text
