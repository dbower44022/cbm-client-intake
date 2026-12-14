"""Grids, copying and formats, phase 4 (UI_GRIDS; prds/ui-standards-build-plan.md).

The switch injects format.js and copy.js and marks the body; the grid's new
pieces (count, search, selection, keyboard, whole-list loading, member memory)
and the formats run under node against the real modules; the preferences
accept a grid's memory and the member's date format.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core import branding
from core.config import Settings, get_settings
from tests.test_home_v2 import _app, _login

ROOT = Path(__file__).resolve().parents[1]
SHARED = ROOT / "frontend" / "shared"
COPY = (SHARED / "copy.js").read_text()
PAGE = '<html><head><script src="/shared/textsize.js"></script></head><body><p>x</p></body></html>'


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _node(module: str, script: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("no node runtime available")
    prog = f"require({json.dumps(str(SHARED / module))});\n{script}"
    out = subprocess.run([node, "-e", prog], capture_output=True, text=True, timeout=30,
                         env={"TZ": "America/New_York", "PATH": "/usr/bin:/bin"})
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_the_switch_injects_format_and_copy():
    off = branding.render_page(PAGE, Settings())
    on = branding.render_page(PAGE, Settings(ui_grids=True))
    assert "copy.js" not in off and "cbm-ui-grids" not in off
    assert "/shared/format.js" in on and "/shared/copy.js" in on and "cbm-ui-grids" in on
    assert branding.brand_key(Settings()) != branding.brand_key(Settings(ui_grids=True))


def test_formats_follow_ui_32():
    out = _node("format.js", """
      const F = globalThis.CBMFormat;
      console.log(JSON.stringify([
        F.date("2026-12-09"), F.date("2026-12-09", {weekday: true}), F.time("2026-12-09 19:30:00"),
        F.duration(90), F.duration(45), F.number(1234), F.money(12000), F.money(1234.5),
        F.percent(0.453), F.count(1, "client"), F.count(3, "client"), F.phone("216.555.0147"),
        F.phone("+44 20 7946 0958"), F.copyDate("2026-12-09"), F.copyDateTime("2026-12-09 19:30:00"),
      ]));
    """)
    assert out == ["Dec 9, 2026", "Wed, Dec 9, 2026", "2:30 PM", "1 hr 30 min", "45 min", "1,234",
                   "$12,000", "$1,234.50", "45%", "1 client", "3 clients", "(216) 555-0147",
                   "+44 20 7946 0958", "12/09/2026", "12/09/2026 2:30 PM"]


def test_the_members_date_format_changes_the_screen_never_the_copy():
    out = _node("format.js", """
      const F = globalThis.CBMFormat;
      F.setChoice("numeric"); const a = F.date("2026-12-09");
      F.setChoice("iso"); const b = F.date("2026-12-09");
      console.log(JSON.stringify([a, b, F.copyDate("2026-12-09")]));
    """)
    assert out == ["12/09/2026", "2026-12-09", "12/09/2026"]


def test_search_is_forgiving():
    out = _node("grid.js", """
      const G = globalThis.CBMGrid;
      console.log(JSON.stringify([G.matches("José Ramírez Food service", "jose"),
        G.matches("Retail clients in Lakewood", "retail lakewood"),
        G.matches("Retail clients in Akron", "retail lakewood")]));
    """)
    assert out == [True, True, False]


def test_a_whole_list_loads_in_batches_of_200_and_stops_at_the_ceiling():
    out = _node("grid.js", """
      const G = globalThis.CBMGrid;
      const calls = [];
      const fetchPage = (offset, limit) => { calls.push([offset, limit]);
        const total = 450; const n = Math.max(0, Math.min(limit, total - offset));
        return Promise.resolve({ list: Array(n).fill(1), total }); };
      const batches = [];
      G.loadAll(fetchPage, (rows, done, info) => batches.push([rows.length, done, info.loaded]))
        .then(r => {
          const capped = [];
          return G.loadAll((o, l) => Promise.resolve({ list: Array(l).fill(1), total: 5000 }),
                           (rows, done, info) => capped.push(info.capped), { ceiling: 400 })
            .then(() => console.log(JSON.stringify({ calls, batches, r, capped })));
        });
    """)
    assert out["calls"] == [[0, 200], [200, 200], [400, 200]]
    assert out["batches"][-1] == [50, True, 450]
    assert out["r"] == {"total": 450, "loaded": 450}
    assert out["capped"][-1] is True


def test_many_grids_under_one_key_read_the_members_memory_once():
    """System Settings draws one table per group of settings, all under the
    key setup.settings: 14 identical preference requests at page load
    (12-13-26, #122). One read per key per page; each grid gets its own copy;
    a save replaces the answer; a failed read is asked again."""
    out = _node("grid.js", """
      const G = globalThis.CBMGrid;
      const calls = [];
      let fail = false;
      globalThis.fetch = (url, o) => { calls.push(((o && o.method) || "GET") + " " + url);
        if (fail) return Promise.resolve({ ok: false });
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ value: { widths: { a: 100 } } }) }); };
      (async () => {
        const many = await Promise.all(Array.from({ length: 14 }, () => G.loadForMember("setup.settings")));
        many[0].widths.a = 1;                       // one grid changing its copy
        const later = await G.loadForMember("setup.settings");
        const gets = calls.length;
        G.saveForMember("setup.settings", { widths: { a: 222 } });
        const afterSave = await G.loadForMember("setup.settings");
        const other = await G.loadForMember("setup.usedBy");
        fail = true;
        const failed = await G.loadForMember("x.fails");
        fail = false;
        const retried = await G.loadForMember("x.fails");
        console.log(JSON.stringify({ gets, later, afterSave, other, failed, retried,
          calls: calls.filter(c => c.startsWith("GET")) }));
        process.exit(0);
      })();
    """)
    assert out["gets"] == 1
    assert out["later"] == {"widths": {"a": 100}}
    assert out["afterSave"] == {"widths": {"a": 222}}
    assert out["failed"] is None and out["retried"] == {"widths": {"a": 100}}
    assert out["calls"] == [
        "GET /api/portal/preferences/grid.setup.settings",
        "GET /api/portal/preferences/grid.setup.usedBy",
        "GET /api/portal/preferences/grid.x.fails",
        "GET /api/portal/preferences/grid.x.fails",
    ]


def test_preferences_keep_a_grid_and_the_date_format_and_nothing_else(monkeypatch):
    with TestClient(_app(monkeypatch)) as c:
        _login(monkeypatch, c)
        assert c.get("/api/portal/preferences/grid.mentoradmin.roster").status_code == 200
        assert c.get("/api/portal/preferences/ui.dateFormat").status_code == 200
        assert c.get("/api/portal/preferences/grid.bad key").status_code == 404
        assert c.get("/api/portal/preferences/anything").status_code == 404


def test_copy_leaves_edit_mode_grids_and_links_alone():
    for skip in ("input, textarea, select", "table tbody", "[data-cbm-nocopy]"):
        assert skip in COPY
    assert "a link copies through its label" in COPY
    assert "Double-click to copy" in COPY


def test_copy_never_parses_html_from_the_page():
    assert "innerHTML" not in COPY


def test_rows_drawn_after_setup_are_picked_up_and_a_click_selects_one():
    """Client Management draws its rows after the grid is set up; v0.432.2's
    keyboard never reached them (Doug's review, step C3)."""
    js = (SHARED / "grid.js").read_text()
    assert "new root.MutationObserver(function () { keyRows(); })" in js
    assert "makeCurrent(tr, true)" in js and "cbm-grid__current" in js
