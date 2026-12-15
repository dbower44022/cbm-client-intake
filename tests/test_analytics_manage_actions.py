"""The Analytics Manage view keeps Doug's action rules (11-15-26, 12-04-26):
actions are buttons with an Other actions menu, every action opens a pop-up
(never the browser's confirm or alert), and the Pages tab has the same search
and filters as the Metric library."""

from __future__ import annotations

from pathlib import Path

FRONT = Path(__file__).resolve().parent.parent / "analytics" / "frontend"


def test_no_browser_dialogs_or_link_buttons():
    js = (FRONT / "app.js").read_text()
    for banned in ("confirm(", "alert(", 'class: "an__link-btn", onClick: function () { openMetricEditor',
                   '"Edit / customize"'):
        assert banned not in js, banned
    assert "Other actions ▾" in js and "function confirmAction(" in js
    # Not even inside the editors: + Add filter, Remove, Up, Down, + Add panel
    # are buttons too (Doug, 12-05-26).
    assert "an__link-btn" not in js


def test_pages_tab_has_search_and_filters():
    # Since the grid standard (12-14-26) the Pages tab's search and filters
    # are the shared toolbar's, declared in app.js as the Metric library's
    # are (tests/test_grid_analytics.py); the page gives each its place.
    html = (FRONT / "index.html").read_text()
    for el_id in ("pageBar", "metricBar", "editorMsg", "manageNotice"):
        assert f'id="{el_id}"' in html, el_id
    js = (FRONT / "app.js").read_text()
    assert "filters: PAGE_FILTERS" in js and "filters: METRIC_FILTERS" in js
