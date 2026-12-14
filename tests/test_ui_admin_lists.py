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
    for text in ("controls.insertBefore(search, anchor);", "CBMGrid.filterChips(", "CBMGrid.matches(", "CBMGrid.highlightRow(",
                 "subGrid.saveFilters({ intake:", '"submission|submissions"', '"thread|threads"', 'anchor.classList.add("ui-summary")'):
        assert text in ops, text


def test_event_administration_lists():
    ev = (ROOT / "events" / "frontend" / "app.js").read_text()
    for text in ("controls.insertBefore(search, count);", "CBMGrid.filterChips(", "CBMGrid.matches(uiEventText(e), state.search)",
                 "eventGrid.saveFilters({ scope: state.scope })", "if (state.events.some(needsReview)) { state.scope = \"review\"; }",
                 '"registrant|registrants"', '"Clear search"', '"Clear filters"'):
        assert text in ev, text


def test_filters_have_no_chips():
    # UI-31 revision 0.34 (round B3, 12-12-26): no filter chips; each active
    # filter's control is marked in place; one Clear filters button; the
    # count says "filtered".
    grid = (ROOT / "frontend" / "shared" / "grid.js").read_text()
    assert "cbm-grid__chip\"" not in grid and "cbm-grid__clearfilters" in grid
    assert 'it.el.classList.add("cbm-filter--on")' in grid and '", filtered"' in grid
    assert "Nothing is filtered" in grid
    for rel in ("sessions/frontend/app.js", "directory/frontend/app.js", "ops/frontend/app.js", "events/frontend/app.js"):
        src = (ROOT / rel).read_text()
        assert "CBMGrid.countText(" in src and "el: " in src, rel


def test_analytics_manage_lists():
    """UI-31 on Analytics' Manage view: the metric library and the pages list."""
    src = (ROOT / "analytics" / "frontend" / "app.js").read_text()
    for text in ("CBMGrid.matches(uiRowText(tr), f.search)", "CBMGrid.filterChips(cfg.host, act,",
                 "CBMGrid.countText(shown.length, rows.length, cfg.noun)", "CBMGrid.highlightRow(tr, words)",
                 'noun: "metric|metrics"', 'noun: "page|pages"', "g.saveFilters(f)",
                 'fitGrid(table, "analytics.metrics", uiRestorer(UI_LISTS.metrics))',
                 'fitGrid(table, "analytics.pages", uiRestorer(UI_LISTS.pages))',
                 "bar.insertBefore(search, old);", "onSearchInput(applyMetricFilter)", '"Clear search"'):
        assert text in src, text


def test_my_email_inbox():
    """UI-31 on My Email's inbox: the Show list in place of the buttons."""
    src = (ROOT / "myemail" / "frontend" / "app.js").read_text()
    for text in ('sel.id = "showFilter"', "buttons.hidden = true;", "grid.saveFilters({ show: filter })",
                 "CBMGrid.rowMatches(tr, words)", "CBMGrid.highlightRow(tr, words)",
                 'CBMGrid.countText(seen, rows.length, "conversation|conversations")',
                 'el: $("showFilter")', "CBMGrid.filterChips(", '"Clear search"', "setTimeout(function () { search = box.value"):
        assert text in src, text


def test_marketing_lists_part_one():
    """UI-31 on Marketing Management: Campaigns, Calls, Imports, Links and Responses."""
    piece = (ROOT / "campaigns" / "frontend" / "uilist.js").read_text()
    for text in ("CBMGrid.filterChips(host, act,", "CBMGrid.countText(seen, total, cfg.noun)", "CBMGrid.highlightRow(tr, words)",
                 "g.saveFilters(f)", 'tr.hasAttribute("data-cm-follow")', '"Clear search"', "setTimeout(cfg.onChange, 200)",
                 "closest(\"button, select, textarea\")", "window.CMList = { on: on, setup: setup, simple: simple, labelOf: labelOf, button: button };"):
        assert text in piece, text
    page = (ROOT / "campaigns" / "frontend" / "index.html").read_text()
    assert page.index('src="uilist.js"') < page.index('src="app.js"')
    app = (ROOT / "campaigns" / "frontend" / "app.js").read_text()
    for text in ('noun: "campaign|campaigns"', "if (ui) ui.draw(body, state.campaigns.length);", 'noun: "import|imports"',
                 'CMList.simple($("linksGrid"), "link|links", renderLinks)',
                 'CMList.simple($("responsesGrid"), "response|responses", renderResponses)'):
        assert text in app, text
    calls = (ROOT / "campaigns" / "frontend" / "calls.js").read_text()
    for text in ('noun: "person to call|people to call"', 'fr.setAttribute("data-cm-follow", "")', "onFilters: uiRestore"):
        assert text in calls, text
    imports = (ROOT / "campaigns" / "frontend" / "imports.js").read_text()
    assert "historyUi.draw(body, state.batches.length)" in imports


def test_marketing_lists_part_two():
    """UI-31 on Marketing Management: Leads, the list of lists and a list's members."""
    # Leads is on the one shared toolbar since the grid standard's pilot
    # (12-14-26; tests/test_grid_toolbar.py): its filters are declared.
    app = (ROOT / "campaigns" / "frontend" / "app.js").read_text()
    for text in ("var LEAD_FILTERS = [", 'kind: "steps", dates: true, any: "Any time"', "toolbar: leadsToolbar()",
                 'noun: "lead|leads", server: true'):
        assert text in app, text
    lists = (ROOT / "campaigns" / "frontend" / "listview.js").read_text()
    for text in ('lvSelect("lv_type", "Type"', 'lvSelect("lv_show", "Show"', "CBMGrid.rowMatches(tr, words)",
                 'CBMGrid.countText(seen, whole, "list|lists")', "onFilters: lvUi ? lvRestore : undefined"):
        assert text in lists, text
    members = (ROOT / "campaigns" / "frontend" / "list-members.js").read_text()
    for text in ('sel.id = "lm_channel"', '$("lm_channels").hidden = true;', 'grid.saveFilters({ channel: st.channel || "" })',
                 'CBMGrid.countText(res.total, all, "member|members")', "onFilters: lmUi ? lmRestore : undefined"):
        assert text in members, text
    page = (ROOT / "campaigns" / "frontend" / "list-members.html").read_text()
    assert page.index('src="uilist.js"') < page.index('src="list-members.js"')
