"""Spreadsheet exports write text as text (#151): the shared rule, its page-side
twin, and a check that every export uses one of them."""
from __future__ import annotations

import csv
import io
import json
import re
import shutil
import subprocess
from datetime import date
from pathlib import Path

import pytest
from openpyxl import load_workbook

from core import csv_safe

ROOT = Path(__file__).resolve().parents[1]

GUARDED = [
    "=1+1", " =1+1", "   =1+1", "\u00a0=1+1", "\ufeff=1+1", "\n=1+1", "+cmd", "-cmd", "@name", " @name",
    "\tplain", "\rplain", " \tplain", "+", "-", "- met the owner", "+1+1", "-1+1", "-5-5", "--5", "+-5", "-5%",
    "-5\n=1", "-5\n", "+12165550123\n", "+1-216-555-0123", "+1.216.555.0123", "+12165550123 ext 4",
    "+12165550123,=1", "+1 (216) 555-0123*1", "+1234567890123456x", "-1,23", "\uff1d1+1", "\uff0bcmd",
    "-\u0665",                     # a digit of another script is not a number here
]
LEFT = [
    "", "Acme", "Acme = good", "a@b.org", "'=1+1", "2026-12-22", "2026-12-22 14:30:00", "(216) 555-0123",
    "216-555-0123", "+12165550123", " +12165550123", "+442079460958", "+1 (216) 555-0123", "+1(216)555-0123",
    "+1 216 555 0123", "+44 20 7946 0958", "-5", "+5", "-5.25", "-1,234.50", "-5 ", " -5", "+123456", "123456",
    "5f0c1a2b3c4d5e6f7", "44113", "\u0660", "line one\n=two",
]


@pytest.mark.parametrize("value", GUARDED)
def test_text_is_written_as_text(value):
    assert csv_safe.cell(value) == "'" + value


@pytest.mark.parametrize("value", LEFT)
def test_ordinary_text_numbers_dates_and_telephone_numbers_are_unchanged(value):
    assert csv_safe.cell(value) == value


def test_values_that_are_not_text():
    assert csv_safe.cell(None) == ""
    for value in (-5, -5.25, 0, True, date(2026, 12, 22)):
        assert csv_safe.cell(value) is value


def test_a_line_reads_back_as_its_cells():
    got = csv_safe.line(['=A,"b"', None, -5, "+12165550123", "two\nlines"])
    assert got.endswith("\r\n")
    assert next(csv.reader(io.StringIO(got))) == ["'=A,\"b\"", "", "-5", "+12165550123", "two\nlines"]


def test_the_page_side_twin_is_the_same_rule():
    node = shutil.which("node")
    if not node:
        pytest.skip("no node runtime available")
    prog = (f"require({json.dumps(str(ROOT / 'frontend/shared/csvsafe.js'))});"
            "const v = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
            "console.log(JSON.stringify([v.map(CBMCsv.text), CBMCsv.text(-5), CBMCsv.text(null), "
            "CBMCsv.cell('=A,\"b\"')]));")
    values = GUARDED + LEFT
    out = subprocess.run([node, "-e", prog], input=json.dumps(values), capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    texts, number, nothing, quoted = json.loads(out.stdout)
    assert texts == [csv_safe.cell(v) for v in values]
    assert (number, nothing, quoted) == ("-5", "", '"\'=A,""b"""')


def test_an_analytics_workbook_holds_text_as_text():
    from analytics import export

    listing = {"available": True, "columns": [{"key": "n", "label": "=1+1", "type": "varchar"}],
               "rows": [{"n": "=1+1"}, {"n": "@name"}]}
    book = load_workbook(io.BytesIO(export.list_workbook(listing, title="=1+1", range_label="", who="=1+1")))
    for sheet in book:
        for row in sheet.iter_rows():
            assert all(c.data_type != "f" for c in row), sheet.title


def test_the_leads_export_end_to_end(monkeypatch):
    import asyncio

    from campaigns import leads

    async def yes(_client):
        return True

    async def rows(*_a, **_k):
        return [{"businessName": "=1+1", "phone": "+12165550123", "fitScore": -5, "id": "5f0c1a2b3c4d5e6f7"}]

    monkeypatch.setattr(leads, "fit_available", yes)
    monkeypatch.setattr(leads, "ladder_available", yes)
    monkeypatch.setattr(leads, "_all", rows)

    async def read():
        return "".join([part async for part in await leads.export_rows(None, leads.LeadQuery())])

    got = next(csv.DictReader(io.StringIO(asyncio.run(read()).lstrip("\ufeff"))))
    assert (got["Business"], got["Phone"], got["Fit score"]) == ("'=1+1", "+12165550123", "-5")


# --- every export uses it -------------------------------------------------------------

USE_IT = ("Write each line of a spreadsheet file with core.csv_safe.line, or in a page script with CBMCsv.cell "
          "(frontend/shared/csvsafe.js), then add the export here.")
#: The files that hand out a CSV file, and how many each hands out.
SERVER = {"campaigns/lists_router.py": 1, "campaigns/router.py": 2, "courses/router.py": 2}
PAGES = {"activity/frontend/app.js": 1, "sessions/frontend/app.js": 1}
#: Where each of those writes its lines.
WRITERS = {"campaigns/lists_router.py": "csv_safe.line(", "campaigns/router.py": "from core.csv_safe import line",
           "campaigns/leads.py": "csv_safe.line(", "courses/router.py": "csv_safe.line(",
           "sessions/frontend/app.js": "CBMCsv.cell(", "frontend/shared/history.js": "CBMCsv.cell("}


def _sources(suffix: str) -> dict[str, str]:
    out = {}
    for path in ROOT.rglob(f"*{suffix}"):
        rel = path.relative_to(ROOT).as_posix()
        # The vendored scripts, the tests and the local preview pages (invented data) are not exports.
        if rel.startswith((".", "tests/", "scripts/dev/", "prompts/")) or "/vendor/" in rel or "node_modules" in rel:
            continue
        out[rel] = path.read_text(encoding="utf-8")
    return out


def test_every_server_export_goes_through_the_shared_function():
    files = _sources(".py")
    own = [r for r, s in files.items() if r != "core/csv_safe.py"
           and re.search(r"csv\.writer\(|DictWriter\(|\.to_csv\(|from csv import .*writer", s, re.I)]
    assert own == [], USE_IT
    served = {r: len(re.findall(r"""(?:media_type\s*=\s*|content-type["']\s*:\s*)f?["']text/(?:csv|tab-)""", s, re.I))
              for r, s in files.items()}
    assert {r: n for r, n in served.items() if n} == SERVER, USE_IT
    books = [r for r, s in files.items() if re.search(r"\bWorkbook\(|xlsxwriter", s)]
    assert books == ["analytics/export.py"], "A workbook's cells are written as analytics/export.py writes them."


def test_every_page_export_goes_through_the_shared_function():
    files = _sources(".js")
    made = {r: len(re.findall(r"""type:\s*["']text/(?:csv|tab-)|["']data:text/csv""", s)) for r, s in files.items()}
    assert {r: n for r, n in made.items() if n} == PAGES, USE_IT
    own = [r for r, s in files.items() if r != "frontend/shared/csvsafe.js" and """replace(/"/g, '""')""" in s]
    assert own == [], USE_IT
    for page in ("activity/frontend/index.html", "sessions/frontend/index.html"):
        html = (ROOT / page).read_text(encoding="utf-8")
        assert 0 < html.index("/shared/csvsafe.js") < html.index("/shared/history.js") < html.index('src="app.js"')


def test_the_known_exports_name_the_shared_function():
    for rel, call in WRITERS.items():
        assert call in (ROOT / rel).read_text(encoding="utf-8"), f"{rel}: {USE_IT}"
