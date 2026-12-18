"""Mentor Administration's roster and the other lists not yet on the shared
toolbar follow the earlier UI-31 under UI_GRIDS (v0.443.0): filters first, chips with Clear
filters, a forgiving search with highlighting and Clear, a named count, the
member's memory, and UI-29's nothing-found line."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSIGN = (ROOT / "assignments" / "frontend" / "app.js").read_text()
MA = (ROOT / "mentoradmin" / "frontend" / "app.js").read_text()
ROUTER = (ROOT / "assignments" / "router.py").read_text()


def test_client_administration_list():
    # Since the grid standard's pilot (12-14-26) the engagement list is on the
    # one shared toolbar (tests/test_grid_toolbar.py); the page keeps what the
    # search reads, its noun and the count of every engagement.
    for text in ("text: engHaystack", '"engagement|engagements"', "toolbar: {", "engGrid.bar.ready.then(loadData)"):
        assert text in ASSIGN, text
    assert '"allTotal": all_total' in ROUTER


def test_mentor_administration_roster():
    # Converted to the grid standard (tests/test_grid_history_group.py): the
    # roster declares its filters to the shared toolbar and keeps none of the
    # controls this test once pinned.
    for gone in ("controls.appendChild(search);", "CBMGrid.filterChips(", "CBMGrid.rowMatches(", "rosterGrid.saveFilters(",
                 '"Clear search"', '"Clear filters"'):
        assert gone not in MA, gone
    assert 'noun: "mentor|mentors", filters: rosterFilters()' in MA


def test_available_mentors_list():
    # Converted to the grid standard (tests/test_grid_history_group.py).
    for gone in ('"Capacity: Any"', "controls.appendChild(search);", "mentorGrid.saveFilters(", "CBMGrid.rowMatches(",
                 "Capacity: Has capacity", "mfAfterRows"):
        assert gone not in ASSIGN, gone
    assert 'noun: "mentor|mentors", filters: mentorFilters()' in ASSIGN


def test_submission_admin_lists():
    ops = (ROOT / "ops" / "frontend" / "app.js").read_text()
    # Since 12-14-26 the queue and Other correspondence are on the one shared
    # toolbar (tests/test_grid_toolbar.py); the page keeps its nouns and what
    # the search reads.
    for text in ('noun: "submission|submissions"', 'noun: "thread|threads"', "text: queueText", "toolbar: {"):
        assert text in ops, text


def test_event_administration_lists():
    ev = (ROOT / "events" / "frontend" / "app.js").read_text()
    # Event Administration is on the grid standard (tests/test_grid_events.py):
    # the shared toolbar draws the filter, the search, the count and the ways
    # out, and the page's own UI_GRIDS versions are gone.
    for text in ('noun: "event|events", filters: EVENT_FILTERS', 'noun: "registrant|registrants", filters: REG_FILTERS',
                 'if (state.events.some(needsReview)) eventGrid.bar.visit("show", "review");'):
        assert text in ev, text
    for gone in ("CBMGrid.filterChips(", "CBMGrid.countText(", "saveFilters(", "uiOn()", '"Clear search"', '"Clear filters"'):
        assert gone not in ev, gone


def test_filters_have_no_chips():
    # UI-31 revision 0.34 (round B3, 12-12-26): no filter chips; each active
    # filter's control is marked in place; one Clear filters button; the
    # count says "filtered".
    # The page-drawn pieces (filterChips, countText, multiFilter) left grid.js
    # once every grid was on the shared toolbar, which draws Clear and the
    # count itself (#129, prds/grid-standard-plan.md § 6).
    grid = (ROOT / "frontend" / "shared" / "grid.js").read_text()
    assert "cbm-grid__chip\"" not in grid
    for gone in ("function filterChips(", "function countText(", "function multiFilter(", "cbm-grid__multi"):
        assert gone not in grid, gone
    # The pages that drew their own count line here have all left: Event
    # Administration and Client, Partner and Funder Management are on the
    # one shared toolbar (tests/test_grid_events.py, tests/test_grid_sessions.py).
    for rel in ("events/frontend/app.js", "sessions/frontend/app.js"):
        src = (ROOT / rel).read_text()
        assert "CBMGrid.countText(" not in src, rel


def test_analytics_manage_lists():
    """UI-31 on Analytics' Manage view: the metric library and the pages list
    declare their filters to the shared toolbar (the grid standard, 12-14-26);
    tests/test_grid_analytics.py."""
    src = (ROOT / "analytics" / "frontend" / "app.js").read_text()
    for text in ('noun: "metric|metrics", filters: METRIC_FILTERS', 'noun: "page|pages", filters: PAGE_FILTERS',
                 'key: "analytics.metrics"', 'key: "analytics.pages"'):
        assert text in src, text
    for gone in ("CBMGrid.filterChips(", "CBMGrid.countText(", "saveFilters(", '"Clear search"', "uiRestorer"):
        assert gone not in src, gone


def test_my_email_inbox():
    """UI-31 on My Email's inbox: one Show filter, declared to the shared
    toolbar (the grid standard, 12-14-26); tests/test_grid_directories.py."""
    src = (ROOT / "myemail" / "frontend" / "app.js").read_text()
    for text in ('key: "show", label: "Show", kind: "several", was: "one"', "grid.bar.prune(body)",
                 'noun: "conversation|conversations"'):
        assert text in src, text
    for gone in ('sel.id = "showFilter"', "CBMGrid.filterChips(", "CBMGrid.countText(", '"Clear search"'):
        assert gone not in src, gone


def test_marketing_management_left_the_switched_list_piece():
    """Marketing Management's grids are on the one shared toolbar (the grid
    standard, 12-14-26; tests/test_grid_toolbar.py and
    tests/test_grid_marketing.py). The piece that gave them the 12-12-26
    controls behind UI_GRIDS, ``uilist.js``, is gone with its last user."""
    front = ROOT / "campaigns" / "frontend"
    assert not (front / "uilist.js").exists()
    for path in sorted(front.glob("*.js")) + sorted(front.glob("*.html")):
        src = path.read_text()
        assert "uilist.js" not in src and "CMList" not in src, path.name
        if path.name != "lists.js":      # the old Lists screens are not converted
            for gone in ("CBMGrid.filterChips(", "CBMGrid.countText(", "saveFilters(", "onFilters"):
                assert gone not in src, f"{path.name}: {gone}"
