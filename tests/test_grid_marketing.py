"""Marketing Management's grids on the one shared toolbar and filter panel
(UI-STANDARDS.md UI-5, UI-22, UI-31, UI-37; prds/grid-standard-plan.md,
rulings GS1 to GS11).

Leads was converted in the pilot and is checked in
``tests/test_grid_toolbar.py``, whose guard also covers every page here
(``CONVERTED``). This file names each grid's declared filters, the server
parameters they send, the count each grid reports, the starting view where
there is one, and the controls that are gone."""

from __future__ import annotations

import re
from pathlib import Path

from tests.test_grid_toolbar import CONVERTED, _part, _pure

ROOT = Path(__file__).resolve().parent.parent
FRONT = ROOT / "campaigns" / "frontend"
PAGE = (FRONT / "index.html").read_text()
APP = (FRONT / "app.js").read_text()
CALLS = (FRONT / "calls.js").read_text()
LISTS = (FRONT / "listview.js").read_text()
MEMBERS = (FRONT / "list-members.js").read_text()
MEMBERS_PAGE = (FRONT / "list-members.html").read_text()
IMPORTS = (FRONT / "imports.js").read_text()

DECLARED = re.compile(r'\{ key: "(\w+)", label: "([^"]+)", kind: "(\w+)"')


def _declared(name):
    return DECLARED.findall(_part(CONVERTED[name]["js"]))


# --- Review ---------------------------------------------------------------------------

def test_review_declares_its_filters_and_sends_them_to_the_server():
    assert _declared("Review") == [
        ("source", "Lead Source", "several"), ("batch", "Batch", "several"), ("place", "ZIP or city", "typed"),
        ("arrived", "Arrived", "steps"), ("camp", "In a campaign", "several"), ("gate", "Service area", "several"),
        ("fit", "Fit at least", "steps")]
    part = _part(CONVERTED["Review"]["js"])
    # Each filter names the query parameter leads.LeadQuery already reads; the
    # two typed dates and the typed number of the old row are steps.
    for text in ('param: "source"', 'param: "batch"', 'param: "place"', 'param: "inCampaign"', 'param: "gate"',
                 'param: "minFit"', "if (range) return { arrivedFrom: range.from };", "dates: true",
                 'host: $("rf_bar"), noun: "lead waiting|leads waiting", server: true, filters: REVIEW_FILTERS',
                 "q.offset = g.rows.length; q.limit = g.limit; q.review = 1;",
                 "g.grid.bar.drawn({ shown: g.total, total: reviewAll[g.mode] == null ? null : reviewAll[g.mode]"):
        assert text in part, text
    for text in ("else out = reviewQuery();", "toolbar: reviewToolbar() });", "CBMGridBar.scrollLoad($(g.table), loadMoreReview)",
                 'if (px === "pf") leadsAfter(); else reviewAfter();', "leadGridOn(px);"):
        assert text in APP, text


def test_review_keeps_its_mode_switch_and_loses_its_own_filter_row_and_pager():
    panel = _part(CONVERTED["Review"]["html"])
    # The mode switch is not a filter: it stays above the toolbar, as it was.
    assert panel.index('id="rf_modes"') < panel.index('id="rf_bar"') < panel.index('id="reviewGrid"')
    assert 'id="rf_mode_judge"' in panel and 'id="rf_mode_contacts"' in panel and 'id="reviewRefreshBtn"' in panel
    for gone in ('id="rf_filters"', 'id="rf_q"', 'id="rf_source"', 'id="rf_batch"', 'id="rf_from"', 'id="rf_to"', 'id="rf_fit"',
                 'id="rf_clear"', 'id="rf_pager"', 'id="rf_prev"', 'id="rf_next"', 'id="rf_count"', 'id="reviewEmpty"'):
        assert gone not in PAGE, gone
    for gone in ("GRID_FILTERS", "GRID_PARAM", "function renderPager", "function page(px", "rf_count", "reviewEmpty", "rf_batches"):
        assert gone not in APP, gone
    # The mode still rides the address and still asks the server for its own queue.
    for text in ('if (g.review && g.mode && g.mode !== "judge") out.mode = g.mode;', "function setReviewMode(mode)",
                 "reviewBarSpec.empty = REVIEW_EMPTY[g.mode] || REVIEW_EMPTY.judge;",
                 "if (reviewAll[g.mode]) reviewAll[g.mode] -= 1;"):
        assert text in APP, text


def test_the_server_reads_every_parameter_review_sends():
    from campaigns import leads
    lq = leads.LeadQuery.from_params({"source": "List", "batch": "b", "place": "44107", "arrivedFrom": "2026-11-14",
                                      "inCampaign": "yes", "gate": "Passed", "minFit": "70", "q": "bakery",
                                      "offset": "50", "limit": "50", "sort": "createdAt:asc"},
                                     review_queue=True, mode="contacts")
    assert not lq.errors
    assert (lq.source, lq.batch, lq.place, lq.arrived_from, lq.in_campaign, lq.gate, lq.min_fit, lq.q) == (
        ["List"], ["b"], "44107", "2026-11-14", ["yes"], ["Passed"], 70, "bakery")
    assert (lq.offset, lq.limit, lq.mode) == (50, 50, "contacts")
    assert leads.MAX_PAGE == 200, "a batch is never above the CRM's own limit"


# --- Campaigns ------------------------------------------------------------------------

def test_campaigns_declares_its_filters_for_both_sets_of_columns():
    assert _declared("Campaigns") == [
        ("status", "Status", "several"), ("kind", "Kind", "several"), ("channel", "Channel", "several"),
        ("stage", "Stage", "several"), ("event", "Event", "several"), ("partner", "Partner", "several"),
        ("funder", "Funder", "several")]
    # Event, Partner and Funder are declared by `field`, so the toolbar offers
    # "Not set" while a campaign has none (#137, FC4); the rows shown are the same.
    for key in ("events", "partners", "funders"):
        assert f'when: gridListsOnly, field: relationIds("{key}") }}' in _part(CONVERTED["Campaigns"]["js"])
    part = _part(CONVERTED["Campaigns"]["js"])
    for text in ("when: classicGrid", "when: gridListsOnly", 'options: relationChoices("events")',
                 'host: $("campaignBar"), noun: "campaign|campaigns", filters: CAMPAIGN_FILTERS, text: campaignText',
                 "return sortCampaignRows(state.campaigns.filter(function (c) { return !bar || bar.test(c); }));",
                 "campaignGrid.bar.drawn({ shown: rows.length, total: state.campaigns.length, tbody: body });",
                 "campaignGrid.bar.ready.then("):
        assert text in part, text
    for gone in ('id="statusFilter"', 'id="kindFilter"', 'id="stageFilter"', 'id="eventFilter"', 'id="partnerFilter"',
                 'id="funderFilter"', 'id="campaignSearch"', 'id="campaignCount"', 'id="campaignsEmpty"'):
        assert gone not in PAGE, gone
    for gone in ("campaignsUi", "campUi", "fillRelationFilter", "function fillSelect", "hasRelation("):
        assert gone not in APP, gone
    panel = _part(CONVERTED["Campaigns"]["html"])
    assert panel.index('id="campaignBar"') < panel.index('id="newCampaignBtn"') < panel.index('id="campaignGrid"')


# --- Calls ----------------------------------------------------------------------------

def test_calls_declares_one_filter_in_both_layouts():
    assert _declared("Calls") == [("campaign", "Campaign", "several")]
    for text in ('toolbar: callToolbar("cl_callBar", "cl_callActions", render)',
                 'toolbar: callToolbar("cl_panelBar", "cl_panelActions", renderPanel)',
                 'noun: "person to call|people to call", filters: CALL_FILTERS, text: callText',
                 'grid.bar.setOptions("campaign", (d.campaigns || []).map(',
                 "if (panel) panelGridOn(); else callGridOn();",
                 "callGrid.bar.drawn({ shown: rows.length, total: (d.rows || []).length, tbody: body });",
                 "panelGrid.bar.drawn({ shown: rows.length, total: (d.rows || []).length, tbody: body });",
                 # the open call's form row still rides under its call, and is not a counted row
                 "if (state.open === r.touchId) body.appendChild(recordRow(r));"):
        assert text in CALLS, text
    for gone in ('id="cl_campaignFilter"', 'id="cl_callSearch"', 'id="cl_callCount"', 'id="cl_callsEmpty"', 'id="cl_panelEmpty"',
                 'id="cl_doneEmpty"'):
        assert gone not in PAGE, gone
    for gone in ("callsUi", "uiRestore", "cl_callSearch", "cl_campaignFilter", "called today\""):
        assert gone not in CALLS, gone


def test_done_today_takes_the_shared_grid_and_toolbar():
    assert ('M.plainGrid("cl_doneGrid", "marketing.calls.done", { host: "cl_doneBar", noun: "call|calls", search: false'
            in CALLS)
    assert PAGE.index('id="cl_doneBar"') < PAGE.index('id="cl_doneGrid"')
    # The helper every unfiltered grid here uses: the toolbar with no filters.
    for text in ("function plainGrid(id, key, o) {", "g.grid = CBMGrid.enhance(t, { key: key, toolbar: { host: $(o.host), noun: o.noun",
                 "var shown = grid.bar.prune(body);", "grid.bar.drawn({ shown: shown, total: total, tbody: body });",
                 "plainGrid: plainGrid, plainDrawn: plainDrawn,"):
        assert text in APP, text


# --- Lists ----------------------------------------------------------------------------

def test_the_list_of_lists_declares_its_filters_and_opens_on_the_active_lists():
    assert _declared("Lists") == [("type", "Type", "several"), ("cc", "In Constant Contact", "one"), ("status", "Status", "several")]
    part = _part(CONVERTED["Lists"]["js"])
    for text in ('options: ["Active", "Retired"], start: ["Active"]', "when: copyOn",
                 'toolbar: { host: $("lv_bar"), noun: "list|lists", filters: LIST_FILTERS, text: listText, actions: $("lv_actions")'):
        assert text in part, text
    assert "st.grid.bar.drawn({ shown: rows.length, total: st.lists.length, tbody: tb });" in LISTS
    # The preview toggle is a button among the toolbar's actions (UI-37).
    panel = _part(CONVERTED["Lists"]["html"])
    assert re.search(r'id="lv_actions">\s*<button type="button" class="cbm-button cbm-button--secondary" id="lv_previewSwitch"', panel)
    assert 'on ? "Hide preview" : "Show preview"' in LISTS and 'role="switch" id="lv_previewSwitch"' not in PAGE
    for gone in ('id="lv_q"', 'id="lv_matches"', 'id="lv_ccChip"', 'id="lv_retiredChip"', 'id="lv_empty"', 'class="lv__foot"',
                 'data-kind="dynamic" aria-pressed'):
        assert gone not in PAGE, gone
    for gone in ("lvUi", "lvSelect", "toggleChip", "function matches(l)", "lv_matches", "lv_q"):
        assert gone not in LISTS, gone


def test_the_list_of_lists_says_filtered_by_only_while_a_retired_list_is_hidden():
    """OPEN-ITEMS #135 (2): the list opens on Active (GS5), and the label
    follows GS4: "Filtered by: Status" while the starting view hides a row,
    and the count alone where no list is retired, since nothing is hidden.
    The Status declaration is read from the page's own script."""
    start = LISTS.index('{ key: "status", label: "Status", kind: "several"')
    status = LISTS[start:LISTS.index("} },", start) + 3]
    out = _pure("""
      var filters = [%s];
      function line(lists) {
        var m = B.model(filters);
        var shown = lists.filter(function (l) { return m.test(l, l.name); }).length;
        return B.countLine({ shown: shown, total: lists.length, noun: "list|lists", names: m.names(), searching: false });
      }
      console.log(JSON.stringify([
        line([{ name: "a", status: "active" }, { name: "b", status: "retired" }, { name: "c", status: "active" }]),
        line([{ name: "a", status: "active" }, { name: "b", status: "active" }])]));
    """ % status)
    assert out == ["Filtered by: Status · 2 of 3 lists", "2 lists"]


def test_edit_lists_members_scroll_and_the_server_searches():
    part = _part(CONVERTED["Edit list members"]["js"])
    for text in ('toolbar: { host: $("lv_eMemBar"), noun: "person|people", server: true, actions: $("lv_eMemActions")',
                 "st.memScroll = CBMGridBar.scrollLoad($(\"lv_eMemGrid\"), loadMoreEditMembers);",
                 'return "/lists/" + enc(e.id) + "/members?offset=" + offset + "&limit=" + e.mem.limit +',
                 "st.memGrid.bar.drawn({ shown: m.total, total: m.all == null ? m.total : m.all, tbody: tb });",
                 "var res = await api(memPath(e, m.rows.length));"):
        assert text in part, text
    assert "filters:" not in part, "Edit list's members have no filter: the toolbar has no Filter and no Clear"
    for gone in ('id="lv_eMemQ"', 'id="lv_eMemCount"', 'id="lv_eMemRange"', 'id="lv_eMemPrev"', 'id="lv_eMemNext"', 'id="lv_eMemEmpty"'):
        assert gone not in PAGE, gone
    # Its own tick column and bulk bar stay.
    assert 'id="lv_eAll"' in PAGE and 'id="lv_removeBtn"' in PAGE and "function editMemberRow(r) {" in LISTS


def test_a_lists_members_page_declares_its_filters_and_never_hides_a_column():
    assert _declared("List members") == [("channel", "Reachable by", "several"), ("group", "Brought in by", "several")]
    part = _part(CONVERTED["List members"]["js"])
    for text in ('param: "channel"', 'param: "group"', "when: function () { return isDynamic() && includeGroups().length > 1; }",
                 'host: $("lm_bar"), noun: "member|members", server: true, filters: MEMBER_FILTERS',
                 "var scroll = CBMGridBar.scrollLoad($(\"lm_grid\"), loadMoreMembers);",
                 # Brought in by names a group of one list, so it is not carried to the next
                 'if (CBMGridBar.listOf(grid.bar.get("group")).length && !CBMGridBar.addressValues(location.search).group) grid.bar.set("group", "", true);',
                 'localStorage.removeItem("cbm.listMembers.columns")',
                 "grid.bar.drawn({ shown: st.total, total: st.all, tbody: tb });"):
        assert text in part, text
    # Every column, always (UI-37); no rows-per-page choice and no pager (UI-22).
    assert "return COLUMNS.filter(function (c) { return !c.dynamicOnly || isDynamic(); });" in MEMBERS
    for gone in ("st.hidden", "renderColumnsMenu", "lm_limit", "lm_prev", "lm_next", "lmUi", "lm_channel", "st.offset"):
        assert gone not in MEMBERS, gone
    for gone in ('id="lm_q"', 'id="lm_channels"', 'id="lm_group"', 'id="lm_colsBtn"', 'id="lm_cols"', 'id="lm_limit"',
                 'id="lm_prev"', 'id="lm_next"', 'id="lm_range"', 'id="lm_empty"', "Columns", "Rows <select"):
        assert gone not in MEMBERS_PAGE, gone
    assert MEMBERS_PAGE.index('id="lm_bar"') < MEMBERS_PAGE.index('id="lm_grid"')


# --- Imports --------------------------------------------------------------------------

def test_the_imports_grids_have_the_toolbar_without_filter_and_clear():
    for text in ('plainDrawn(plainGrid("importsGrid", "marketing.imports", { host: "importsBar", noun: "import|imports", actions: "importsActions"',):
        assert text in APP, text
    for text in ('M.plainGrid("im_templates", "marketing.importTemplates", { host: "im_templateBar", noun: "template|templates"',
                 'M.plainGrid("im_history", "marketing.importHistory", { host: "im_historyBar", noun: "import|imports"'):
        assert text in IMPORTS, text
    for gone in ('id="importsCount"', 'id="importsEmpty"', 'id="im_templateCount"', 'id="im_templateEmpty"', 'id="im_historyCount"',
                 'id="im_historyEmpty"'):
        assert gone not in PAGE, gone
    assert "historyUi" not in IMPORTS and "gridify" not in IMPORTS and "importsUi" not in APP
    # Import… serves the plain grid and the import tool alike.
    assert PAGE.count('id="importBtn2"') == 1
    assert "body.cm--import-tool #importsClassic, body.cm--import-tool #importsBar { display: none; }" in (FRONT / "styles.css").read_text()


# --- a campaign's record page ---------------------------------------------------------

def test_links_responses_and_touches_have_the_toolbar():
    for text in ('plainGrid("linksGrid", "marketing.links", { host: "linksBar", noun: "link|links", actions: "linksActions"',
                 'plainGrid("responsesGrid", "marketing.responses", { host: "responsesBar", noun: "response|responses"',
                 'plainGrid("touchGrid", "marketing.touches", { host: "touchBar", noun: "touch|touches"'):
        assert text in APP, text
    for gone in ('id="linksEmpty"', 'id="responsesEmpty"'):
        assert gone not in PAGE, gone
    assert "gridify(" not in APP and "CMList" not in APP


def test_recipients_declares_status_without_counts_and_scrolls():
    assert _declared("Campaign recipients") == [("status", "Status", "several")]
    part = _part(CONVERTED["Campaign recipients"]["js"])
    for text in ('param: "status"', 'host: $("rcBar"), noun: "recipient|recipients", server: true, filters: RECIPIENT_FILTERS',
                 "rc.scroll = CBMGridBar.scrollLoad($(\"rcGrid\"), loadMoreRecipients);",
                 # the choices are the statuses alone: the counts are gone (GS8)
                 'rc.grid.bar.setOptions("status", Object.keys(res.statusCounts || {}).sort());',
                 "rc.grid.bar.drawn({ shown: rc.total, total: res.all, tbody: body });",
                 "query.offset = rc.rows.length; query.limit = rc.limit;"):
        assert text in part, text
    assert '" (" + res.statusCounts[k] + ")"' not in APP
    for gone in ('id="rcSearch"', 'id="rcStatus"', 'id="rcCount"', 'id="rcPrev"', 'id="rcNext"', 'id="rcEmpty"'):
        assert gone not in PAGE, gone
    assert "rc.offset" not in APP and "rcPrev" not in APP


def test_the_recipients_route_answers_a_batch_and_both_totals():
    src = (ROOT / "campaigns" / "router.py").read_text()
    assert '"total": len(found), "all": len(rows)' in src and "limit = max(1, min(limit, 200))" in src


# --- the members route: the unfiltered total -----------------------------------------

def test_the_members_route_names_the_whole_list_beside_the_filtered_total():
    src = (ROOT / "campaigns" / "lists_router.py").read_text()
    assert "whole = len(keyed)" in src
    assert src.index("whole = len(keyed)") < src.index("if channel:"), "counted before any filter"
    assert '"total": total, "all": whole' in src
    assert "limit = max(1, min(limit, 200))" in src


# --- the page as a whole --------------------------------------------------------------

def test_every_marketing_grid_keeps_filter_values_out_of_the_shared_address():
    """Many grids share one page. Only Leads and Review read the address
    (after the #); every other grid says address: false, so a query string
    never sets a filter on a grid it was not meant for."""
    for src, n in ((APP, 3), (CALLS, 1), (LISTS, 2)):
        assert src.count("address: false") >= n
    assert 'address: h.section === "review" ? leadsAddress(h.params) : {}' in APP


def test_no_marketing_grid_pages_or_draws_below_itself():
    for src in (PAGE, MEMBERS_PAGE):
        body = src
        assert ">Previous<" not in body and ">Next<" not in body, "a converted grid scrolls (UI-22)"
    for name in ("app.js", "calls.js", "listview.js", "list-members.js", "imports.js", "lists.js"):
        src = (FRONT / name).read_text()
        assert "This is the last page." not in src, name
        assert "statusAfter" not in src, name


OLD = (FRONT / "lists.js").read_text()


def test_the_old_lists_screens_still_serve_the_tab_while_the_newer_ones_are_off():
    """Doug, 12-17-26 (#129): the three older Lists screens are converted to
    the grid standard, not left to retire. They still take the tab only
    while CAMPAIGN_LIST_SCREENS is off."""
    assert "s.listScreensOn && window.CBMListView" in OLD


def test_the_old_list_of_lists_declares_type_and_status_and_opens_on_the_active_lists():
    assert _declared("Old lists") == [("type", "Type", "several"), ("status", "Status", "several")]
    part = _part(CONVERTED["Old lists"]["js"])
    for text in ('options: ["Active", "Retired"], start: ["Active"]',
                 'field: function (l) { return l.status === "retired" ? "Retired" : "Active"; }',
                 'field: function (l) { return l.kind === "static" ? "Static" : "Dynamic"; }',
                 'toolbar: { host: $("ls_listBar"), noun: "list|lists", filters: OLD_LIST_FILTERS, text: listText,',
                 'listGrid.bar.drawn({ shown: rows.length, total: state.lists.length, tbody: tb });'):
        assert text in part, text
    # Show retired became the Status filter; the count and the empty line are the toolbar's.
    for gone in ('id="ls_showRetired"', 'id="ls_listCount"', 'id="ls_listsEmpty"'):
        assert gone not in PAGE, gone
    assert re.search(r'id="ls_listActions"><button type="button" class="cbm-button" id="ls_newListBtn">', PAGE)


def test_the_old_used_by_has_the_count_and_options_and_nothing_below():
    part = _part(CONVERTED["Old list used by"]["js"])
    assert 'M.plainDrawn(M.plainGrid("ls_usedGrid", "lists.oldUsedBy", { host: "ls_usedBar", noun: "campaign|campaigns", search: false,' in part
    assert "filters:" not in part
    assert 'id="ls_usedEmpty"' not in PAGE
    # Versions stand in a card of their own, so nothing sits below the grid.
    html = _part(CONVERTED["Old list used by"]["html"])
    assert "ls_versions" not in html


def test_the_old_members_scroll_and_the_server_searches_and_sorts():
    part = _part(CONVERTED["Old list members"]["js"])
    for text in ('search: { placeholder: "Search by name" }', "server: true", "serverSort: true",
                 'memberScroll = CBMGridBar.scrollLoad($("ls_memberGrid"), loadMoreMembers);',
                 'var sort = memberGrid ? memberGrid.sortParam() : "", q = memberGrid ? memberGrid.bar.view().search : "";',
                 "memberGrid.bar.drawn({ shown: state.total, total: state.all, tbody: $(\"ls_memberRows\") });",
                 "var res = await api(membersPath(state.members.length));"):
        assert text in part, text
    assert "filters:" not in part, "the old members grid has no filter: no Filter and no Clear"
    for gone in ('id="ls_memberSearch"', 'id="ls_memberCount"', 'id="ls_prevBtn"', 'id="ls_nextBtn"', 'id="ls_membersEmpty"'):
        assert gone not in PAGE, gone
    for gone in ("This is the last page.", "This is the first page.", "state.offset", "function sortHead("):
        assert gone not in OLD, gone
    # Export is one of the toolbar's actions.
    assert re.search(r'id="ls_memberActions"><button type="button" class="cbm-button cbm-button--secondary" id="ls_exportBtn">', PAGE)


def test_every_marketing_grid_scrolls_sideways_in_its_own_box():
    """UI-37: a grid wider than the window scrolls inside its own box, never
    the page. Each table sits directly in a box that scrolls sideways, and
    the boxes around those may be narrower than a table."""
    for table in ("campaignGrid", "reviewGrid", "cl_callGrid", "cl_panelGrid", "cl_doneGrid", "importsGrid", "im_templates",
                  "im_history", "linksGrid", "rcGrid", "responsesGrid", "touchGrid", "ls_listGrid", "ls_usedGrid", "ls_memberGrid"):
        assert re.search(r'<div class="cm__gridwrap"[^>]*>\s*<table class="cm__grid" id="%s">' % table, PAGE), table
    for table in ("lv_grid", "lv_eMemGrid"):
        assert re.search(r'<div class="lv__tablebox">\s*<table class="[^"]*" id="%s">' % table, PAGE), table
    assert re.search(r'<div class="lm__gridbox" id="lm_gridbox">\s*<table class="lm__grid" id="lm_grid">', MEMBERS_PAGE)
    css = (FRONT / "styles.css").read_text()
    assert ".cm__gridwrap { overflow-x: auto; }" in css
    assert ".cm__importtool, .cm__importtool > .cm__block, #cl_classicWrap, #lv_root { min-width: 0; }" in css


# --- "Not set": the leads with no status or no source (#137, ruling FC4) --------------

def test_leads_turn_not_set_into_an_is_empty_condition():
    """Lead status and Lead Source: the reserved value reaches the CRM as
    "is null or empty text", on the Leads list and in the Review queue, with
    no setting (#137, task 3). A parameter the query does not read is dropped
    as before."""
    from campaigns import leads
    from core import grid_filters
    ns = grid_filters.NOT_SET

    def empty(attr):
        return {"type": "or", "value": [{"type": "isNull", "attribute": attr},
                                        {"type": "equals", "attribute": attr, "value": ""}]}
    where = leads.build_where(leads.LeadQuery.from_params({"status": ns, "source": ns, "bogus": ns, "place": "44107"}))
    assert empty("leadStatus") in where and empty("leadSource") in where
    assert ns not in repr(where) and "bogus" not in repr(where)
    review = leads.build_where(leads.LeadQuery.from_params({"source": ns}, review_queue=True))
    assert empty("leadSource") in review
    assert {"type": "equals", "attribute": "leadStatus", "value": "Unqualified"} in review, "the queue's own status stands"
    mixed = leads.build_where(leads.LeadQuery.from_params({"status": "Qualified", "source": ns}))
    assert {"type": "equals", "attribute": "leadStatus", "value": "Qualified"} in mixed and empty("leadSource") in mixed
    assert not hasattr(grid_filters, "on") and not hasattr(leads.LeadQuery(), "blanks")


def test_leads_and_review_ask_the_server_which_filters_have_a_blank_lead():
    assert '["status", "source"].forEach(function (key) {' in APP
    assert "bar.askNotSet(key, function (blank) {" in APP
    assert 'bar.askNotSet("source", function (blank) {' in APP, "the Review queue, once for each mode"
    assert "__cbm_not_set__" not in APP, "the page never writes the reserved value itself"


def test_campaigns_event_partner_and_funder_show_the_same_campaigns_and_offer_not_set():
    """#137, FC4: the three relation filters were declared with a test of
    their own, which the toolbar does not watch. Declared by `field` (the ids
    a campaign holds) each shows exactly the campaigns the old test showed,
    and offers "Not set", last, while a campaign has none."""
    js = (ROOT / "campaigns/frontend/app.js").read_text()
    fn = re.search(r"  function relationIds\(key\) \{.*?\}; \}\n", js).group(0)
    out = _pure(fn + """
      const old = (key) => (c, chosen) => (c[key] || []).some(r => chosen.indexOf(r.id) >= 0);   // the test before the change
      const f = { key: "event", label: "Event", kind: "several", field: relationIds("events"),
                  options: () => [{ value: "e1", label: "Expo" }, { value: "e2", label: "Fair" }] };
      const m = B.model([f]);
      const rows = [{ n: 1, events: [{ id: "e1", name: "Expo" }] }, { n: 2, events: [{ id: "e1" }, { id: "e2" }] },
                    { n: 3, events: [] }, { n: 4 }, { n: 5, events: [{ id: "e2" }] }];
      const shown = () => { const s = rows.filter(r => m.passes(r)).map(r => r.n); m.swept(rows.length); return s; };
      shown();
      const same = [["e1"], ["e2"], ["e1", "e2"], ["e9"]].map(v => { m.set("event", v);
        return JSON.stringify(shown()) === JSON.stringify(rows.filter(r => old("events")(r, v)).map(r => r.n)); });
      m.set("event", []);
      const choices = B.choicesOf(f, []).map(o => o.label);
      m.set("event", [B.NOT_SET]); const none = shown();
      m.set("event", [B.NOT_SET, "e2"]); const either = shown();
      rows[2].events = rows[3].events = [{ id: "e1" }]; m.set("event", []); shown();
      console.log(JSON.stringify({ same, choices, none, either, after: B.choicesOf(f, []).map(o => o.label) }));
    """)
    assert out["same"] == [True, True, True, True], "every choice shows the campaigns it showed before"
    assert out["choices"] == ["Expo", "Fair", "Not set"]
    assert out["none"] == [3, 4] and out["either"] == [2, 3, 4, 5]
    assert out["after"] == ["Expo", "Fair"], "every campaign has an event: no Not set"


# --- filters that take several values (#139, task 4: Leads, Review, Recipients) -------
#
# The declarations are read from the page script itself and run under node,
# with the setting FILTER_SEVERAL off and on. Off, each marked filter is the
# one-value filter it was at v0.486.0: one text, the same parameters. On, it
# holds a list, and the request, the export, the body of "select all matching"
# and the address after "#" repeat the parameter's name once for each value.

import json

from tests.test_grid_toolbar import SEVERAL_ON

#: The seven Leads filters, the three Review filters and the one Recipients
#: filter task 4 marks, and In a campaign on Leads and Review, marked by
#: task 5; every other filter of the three grids is untouched.
MARKED = {
    "Leads": ["assigned", "level", "status", "exit", "source", "batch", "gate", "camp"],
    "Review": ["source", "batch", "gate", "camp"],
    "Campaign recipients": ["status"],
}
COMMA = "Chamber, Spring 2026"


def _between(src, start, end):
    return src[src.index(start):src.index(end)]


#: The page's own code for the three grids: the query, the address after "#",
#: and the declarations, with stand-ins for what they reach on the page.
PAGE_JS = (
    "var state = { fields: { prospectOptions: { leadSource: ['Import', 'Website', 'Event'] } }, campaigns: [] };\n"
    "var written = [];\n"
    "globalThis.history = { replaceState: function (a, b, url) { written.push(url); } };\n"
    "globalThis.location = { hash: '' };\n"
    "function api() { return Promise.resolve({ batches: [] }); }\n"
    "function $() { return null; }\n"
    + _between(APP, "  var grids = {", "  async function loadGrid(px) {")
    + _part(CONVERTED["Leads"]["js"]) + _part(CONVERTED["Review"]["js"])
    + _part(CONVERTED["Campaign recipients"]["js"])
    + r"""
  var CBMGridBar = B;
  function copies(list) { return list.map(function (f) { var c = {}; Object.keys(f).forEach(function (k) { c[k] = f[k]; }); return c; }); }
  // A grid's toolbar as the page reads it: the model the shared toolbar makes.
  function mount(px, filters) {
    var m = B.model(copies(filters), new Date(2026, 11, 15));
    grids[px].grid = { bar: { params: function () { return m.params(); }, view: function () { return { search: "" }; },
                              fromAddress: function (a) { return m.fromAddress(a); } },
                       sortParam: function () { return ""; } };
    grids[px].sort = px === "pf" ? "createdAt:desc" : "createdAt:asc";
    return m;
  }
"""
)


def _lead_page(script: str, on: bool):
    return _pure((SEVERAL_ON if on else "") + PAGE_JS + script)


def test_task_4_marks_its_filters_and_leaves_the_others():
    declared = re.compile(r'\{ key: "(\w+)", label: "[^"]+", kind: "(\w+)"(?:, (was|why): "([\w-]+)")?')
    for name, marked in MARKED.items():
        found = {k: (kind, mark, what) for k, kind, mark, what in declared.findall(_part(CONVERTED[name]["js"]))}
        for key in marked:
            assert found[key] == ("several", "was", "one"), (name, key)
        for key, (kind, mark, what) in found.items():
            if key not in marked:
                assert kind != "several" and mark != "was", (name, key)
    leads_found = {k: (kind, mark, what) for k, kind, mark, what in declared.findall(_part(CONVERTED["Leads"]["js"]))}
    # Replied, not yet converted has one choice, so it keeps one value and says why.
    assert leads_found["replied"] == ("one", "why", "one-choice")
    # In a campaign is marked by its own task (task 5); the steps are steps.
    assert leads_found["camp"] == ("several", "was", "one") and leads_found["arrived"][0] == leads_found["fit"][0] == "steps"
    review = {k: (kind, mark, what) for k, kind, mark, what in declared.findall(_part(CONVERTED["Review"]["js"]))}
    assert review["camp"] == ("several", "was", "one")


def test_with_the_setting_off_every_marked_filter_is_the_one_value_filter_it_was():
    """Off: a remembered single choice loads unchanged, the value is one
    text, and the request, the export and the address are what they were."""
    out = _lead_page(r"""
      var memory = { bar: 1, values: { assigned: "me", level: "Contactable", status: "Qualified", exit: "none",
                                        source: "Import", batch: "Chamber, Spring 2026", gate: "Passed", replied: "1" } };
      var m = mount("pf", LEAD_FILTERS);
      m.fromMemory(memory);
      var values = m.values(), params = m.params();
      var request = qs(gridQuery("pf"));
      writeHash("pf");
      var body = JSON.stringify({ query: gridQuery("pf"), review: false });
      // One filter at a time, as a member with one remembered choice has it.
      var each = {};
      Object.keys(memory.values).forEach(function (k) {
        var one = B.model(copies(LEAD_FILTERS)), mem = { bar: 1, values: {} };
        mem.values[k] = memory.values[k]; one.fromMemory(mem);
        each[k] = [one.get(k), one.params(), one.names()];
      });
      // A remembered list (made with the setting on) loads as its first value.
      var back = B.model(copies(LEAD_FILTERS));
      back.fromMemory({ bar: 1, values: { status: ["Qualified", "Disqualified"], batch: ["A, B", "C"] } });
      var r = mount("rf", REVIEW_FILTERS);
      r.fromMemory({ bar: 1, values: { source: "Website", batch: "Chamber, Spring 2026", gate: "Out of area" } });
      var rc = B.model(copies(RECIPIENT_FILTERS)); rc.fromMemory({ bar: 1, values: { status: "Delivered" } });
      console.log(JSON.stringify({ values: values, params: params, request: request, hash: written[0], body: JSON.parse(body),
        each: each, back: back.params(), review: [r.values(), qs(gridQuery("rf"))], recipients: [rc.get("status"), qs(rc.params())] }));
    """, on=False)
    assert out["values"]["status"] == "Qualified" and out["values"]["batch"] == COMMA and out["values"]["assigned"] == "me"
    assert out["params"] == {"assigned": "me", "level": "Contactable", "replied": "1", "status": "Qualified", "exit": "none",
                             "source": "Import", "batch": COMMA, "gate": "Passed"}
    # One name for each filter, the comma inside the batch's one value.
    assert out["request"] == ("assigned=me&level=Contactable&replied=1&status=Qualified&exit=none&source=Import"
                              "&batch=Chamber%2C+Spring+2026&gate=Passed&sort=createdAt%3Adesc")
    assert out["hash"] == "#prospects?" + out["request"]
    assert out["body"]["query"]["status"] == "Qualified" and out["body"]["query"]["batch"] == COMMA
    param = {"assigned": "assigned", "level": "level", "status": "status", "exit": "exit", "source": "source",
             "batch": "batch", "gate": "gate", "replied": "replied"}
    label = {"assigned": "Assigned to", "level": "Level", "status": "Lead status", "exit": "Stopped because",
             "source": "Lead Source", "batch": "Batch", "gate": "Service area", "replied": "Replied, not yet converted"}
    for key, (value, params, names) in out["each"].items():
        assert isinstance(value, str) and params == {param[key]: value} and names == [label[key]], key
    assert out["back"] == {"status": "Qualified", "batch": "A, B"}
    assert out["review"] == [{"source": "Website", "batch": COMMA, "place": "", "arrived": "", "camp": "", "gate": "Out of area", "fit": ""},
                             "source=Website&batch=Chamber%2C+Spring+2026&gate=Out+of+area&sort=createdAt%3Aasc"]
    assert out["recipients"] == ["Delivered", "status=Delivered"]
    # The server reads that request as it always did.
    from urllib.parse import parse_qs

    from campaigns import leads
    lq = leads.LeadQuery.from_params({k: v[0] for k, v in parse_qs(out["request"]).items()}, me="user0001")
    assert not lq.errors and lq.batch == [COMMA] and lq.status == ["Qualified"] and lq.assigned == ["user0001"]


def test_with_the_setting_on_ticked_values_repeat_the_name_in_the_request_the_export_and_the_address():
    out = _lead_page(r"""
      var m = mount("pf", LEAD_FILTERS);
      // A choice remembered before the setting was on arrives as one ticked box.
      m.fromMemory({ bar: 1, values: { status: "Qualified", batch: "Chamber, Spring 2026", assigned: "me" } });
      var remembered = m.values();
      m.set("status", ["Qualified", "Disqualified"]); m.set("source", ["Import", "Event"]);
      m.set("batch", ["Chamber, Spring 2026", "County filings"]); m.set("exit", ["none", "Stale"]);
      m.set("assigned", ["me", "none"]); m.set("level", ["Identified", "Referred"]); m.set("gate", ["Passed", "Out of area"]);
      var params = m.params(), names = m.names();
      var request = qs(gridQuery("pf"));                        // the list's request, and the export's
      writeHash("pf");                                           // the address after "#"
      var body = JSON.parse(JSON.stringify({ query: gridQuery("pf"), review: false }));   // select all matching
      // The address read back: a new visit holds the same ticks.
      location.hash = written[0];
      var h = hashParams(), again = B.model(copies(LEAD_FILTERS));
      again.fromAddress(leadsAddress(h.params));
      // Every box ticked. Level's list is whole, so it is no filter; Assigned
      // to's is not (a lead may be another member's), so both ticks are sent.
      var all = B.model(copies(LEAD_FILTERS));
      all.set("level", ["Identified", "Contactable", "Referred"]); all.set("gate", ["Passed", "Location unknown", "Out of area"]);
      all.set("assigned", ["me", "none"]);
      // One box ticked is the single choice.
      var single = B.model(copies(LEAD_FILTERS)); single.set("status", ["Qualified"]);
      var r = mount("rf", REVIEW_FILTERS);
      r.set("source", ["Import", "Website"]); r.set("batch", ["Chamber, Spring 2026", "County filings"]); r.set("gate", ["Passed", "Out of area"]);
      grids.rf.mode = "contacts"; writeHash("rf");
      var rc = B.model(copies(RECIPIENT_FILTERS)); rc.filter("status")._options = [{ value: "Delivered", label: "Delivered" },
        { value: "Returned", label: "Returned" }, { value: "Planned", label: "Planned" }];
      rc.set("status", ["Delivered", "Returned"]); var two = qs(rc.params());
      rc.set("status", ["Delivered", "Returned", "Planned"]);
      console.log(JSON.stringify({ remembered: remembered, params: params, names: names, request: request, hash: written[0],
        body: body, section: h.section, again: again.values(), all: [all.names(), all.params()],
        single: [single.params(), qs(single.params())], review: [qs(gridQuery("rf")), written[1]],
        recipients: [two, rc.names(), qs(rc.params())] }));
    """, on=True)
    assert out["remembered"]["status"] == ["Qualified"] and out["remembered"]["batch"] == [COMMA]
    assert out["remembered"]["assigned"] == ["me"] and out["remembered"]["replied"] == ""
    assert out["params"]["batch"] == [COMMA, "County filings"] and out["params"]["assigned"] == ["me", "none"]
    assert out["names"] == ["Assigned to", "Level", "Lead status", "Stopped because", "Lead Source", "Batch", "Service area"]
    assert out["request"] == (
        "assigned=me&assigned=none&level=Identified&level=Referred&status=Qualified&status=Disqualified"
        "&exit=none&exit=Stale&source=Import&source=Event&batch=Chamber%2C+Spring+2026&batch=County+filings"
        "&gate=Passed&gate=Out+of+area&sort=createdAt%3Adesc")
    assert out["hash"] == "#prospects?" + out["request"], "the address after # carries what the request carries"
    assert out["body"]["query"]["batch"] == [COMMA, "County filings"], "select all matching sends the list in its body"
    assert out["body"]["query"]["status"] == ["Qualified", "Disqualified"]
    assert out["section"] == "prospects"
    for key in ("assigned", "level", "status", "exit", "source", "batch", "gate"):
        assert out["again"][key] == out["params"][key], key
    assert out["all"] == [["Assigned to"], {"assigned": ["me", "none"]}]
    assert out["single"] == [{"status": ["Qualified"]}, "status=Qualified"]
    assert out["review"][0] == ("source=Import&source=Website&batch=Chamber%2C+Spring+2026&batch=County+filings"
                                "&gate=Passed&gate=Out+of+area&mode=contacts&sort=createdAt%3Aasc")
    assert out["review"][1] == "#review?" + out["review"][0]
    assert out["recipients"] == ["status=Delivered&status=Returned", [], ""], "every status ticked is no filter"
    # The server reads the request the page sends: the same values, whole.
    from urllib.parse import parse_qs

    from campaigns import leads
    lq = leads.LeadQuery.from_params(parse_qs(out["request"]), me="user0001")
    assert not lq.errors
    assert lq.batch == [COMMA, "County filings"] and lq.assigned == ["user0001", "none"]
    assert lq.status == ["Qualified", "Disqualified"] and lq.exit == ["none", "Stale"]
    assert leads.LeadQuery.from_params(out["body"]["query"], me="user0001").params() == lq.params()


def test_the_address_after_the_hash_reads_one_value_or_several_and_drops_junk():
    script = r"""
      function visit(hash) {
        location.hash = hash;
        var h = hashParams(), m = B.model(copies(LEAD_FILTERS));
        m.fromAddress(leadsAddress(h.params));
        return [h.section, m.params(), h.params.mode === undefined ? null : h.params.mode, h.params.sort || null];
      }
      console.log(JSON.stringify({
        // the Imports tab's link to one batch, its name holding a comma
        batch: visit("#prospects?batch=" + encodeURIComponent("Chamber, Spring 2026")),
        plus: visit("#prospects?batch=Chamber%2C+Spring+2026&status=Qualified"),
        two: visit("#prospects?batch=A%2C+B&batch=C&status=Qualified&status=Disqualified"),
        mine: visit("#prospects?assigned=me"),
        member: visit("#prospects?assigned=abc123def"),
        junk: visit("#prospects?assigned=not+an+id!&status=Qualified"),
        mixed: visit("#prospects?assigned=me&assigned=%3Cb%3E&assigned=none"),
        // a name that takes one value (the mode) keeps its last, as before;
        // In a campaign takes several (task 5)
        mode: visit("#review?mode=judge&mode=contacts&sort=name%3Aasc&inCampaign=yes&inCampaign=no"),
        camp: visit("#prospects?inCampaign=no"),
        none: visit("#prospects"),
      }));
    """
    off, on = _lead_page(script, on=False), _lead_page(script, on=True)
    # Off: one text, as at v0.486.0. The Imports link opens Leads on that one batch.
    assert off["batch"] == ["prospects", {"batch": COMMA}, None, None]
    assert off["plus"][1] == {"batch": COMMA, "status": "Qualified"}
    assert off["two"][1] == {"batch": "A, B", "status": "Qualified"}, "off, a repeated name is its first value"
    assert off["mine"][1] == {"assigned": "me"} and off["member"][1] == {"assigned": "abc123def"}
    assert off["junk"][1] == {"status": "Qualified"}, "a value that is no choice and no id is dropped, as before"
    assert off["mixed"][1] == {"assigned": "me"}
    assert off["mode"] == ["review", {"inCampaign": "yes"}, "contacts", "name:asc"], "off, a repeated name is its first value"
    assert off["camp"][1] == {"inCampaign": "no"}
    assert off["none"] == ["prospects", {}, None, None]
    # On: the same link is one ticked box; a repeated name is several.
    assert on["batch"] == ["prospects", {"batch": [COMMA]}, None, None], "never split at its comma"
    assert on["plus"][1] == {"batch": [COMMA], "status": ["Qualified"]}
    assert on["two"][1] == {"batch": ["A, B", "C"], "status": ["Qualified", "Disqualified"]}
    assert on["mine"][1] == {"assigned": ["me"]} and on["member"][1] == {"assigned": ["abc123def"]}
    assert on["junk"][1] == {"status": ["Qualified"]}
    assert on["mixed"][1] == {"assigned": ["me", "none"]}
    # Yes with No, every choice this list has, is no filter (UI-31); the mode keeps its last value.
    assert on["mode"] == ["review", {}, "contacts", "name:asc"]
    assert on["camp"][1] == {"inCampaign": ["no"]}
    # The Imports tab still links to one batch by its whole name.
    assert 'location.hash = "#prospects?batch=" + encodeURIComponent(batchName);' in IMPORTS


def test_the_page_builds_every_lead_and_recipient_request_with_the_shared_helper():
    assert "function qs(obj) { return CBMGridBar.query(obj).toString(); }" in APP
    assert "encodeURIComponent(obj[k])" not in APP, "no joining by hand: a list would be joined by commas"
    for text in ('api("/prospects?" + qs(q))', 'var s = qs(gridQuery("pf"));', 'body: { query: gridQuery(px), review: g.review }',
                 'return "/campaigns/" + encodeURIComponent(c.id) + "/recipients?" + qs(query);',
                 '"/recipients.csv?" + qs(query);', "var read = CBMGridBar.addressValues(h.slice(i + 1));"):
        assert text in APP, text
    # The server reads a repeated name on every route the page calls.
    src = (ROOT / "campaigns" / "router.py").read_text()
    assert src.count("leads.LeadQuery.from_params(_lead_params(request)") == 2 and "params = _lead_params(request)" in src
    assert "dict(request.query_params)" not in _between(src, "# --- prospects (§ 3.8)", '@api_router.get("/prospects/imports")')
    assert src.count("status: list[str] = Query(default=[])") == 2
    assert json.dumps(sorted(MARKED)) == '["Campaign recipients", "Leads", "Review"]'
