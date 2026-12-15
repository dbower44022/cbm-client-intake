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
        ("source", "Lead Source", "one"), ("batch", "Batch", "one"), ("place", "ZIP or city", "typed"),
        ("arrived", "Arrived", "steps"), ("camp", "In a campaign", "one"), ("gate", "Service area", "one"),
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
        "List", "b", "44107", "2026-11-14", "yes", "Passed", 70, "bakery")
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
    assert _declared("Campaign recipients") == [("status", "Status", "one")]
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
        body = src[:src.index('id="ls_listsView"')] + src[src.index('<!-- ============================ CALLS'):] if 'id="ls_listsView"' in src else src
        assert ">Previous<" not in body and ">Next<" not in body, "a converted grid scrolls (UI-22)"
    for name in ("app.js", "calls.js", "listview.js", "list-members.js", "imports.js"):
        src = (FRONT / name).read_text()
        assert "This is the last page." not in src, name
        assert "statusAfter" not in src, name


def test_the_old_lists_screens_are_left_as_they_were():
    """Superseded by the list view (CAMPAIGN_LIST_SCREENS) and due to be
    retired: not converted, and still served while that switch is off."""
    old = (FRONT / "lists.js").read_text()
    assert "s.listScreensOn && window.CBMListView" in old and 'id="ls_prevBtn"' in PAGE and "toolbar" not in old


def test_every_marketing_grid_scrolls_sideways_in_its_own_box():
    """UI-37: a grid wider than the window scrolls inside its own box, never
    the page. Each table sits directly in a box that scrolls sideways, and
    the boxes around those may be narrower than a table."""
    for table in ("campaignGrid", "reviewGrid", "cl_callGrid", "cl_panelGrid", "cl_doneGrid", "importsGrid", "im_templates",
                  "im_history", "linksGrid", "rcGrid", "responsesGrid", "touchGrid"):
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
