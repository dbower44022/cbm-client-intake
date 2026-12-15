"""Leads' and Review's *In a campaign* takes several values (#139, ruling
FM4; ``prds/139-filter-multi-select-plan.md``, task 5).

What these prove. One value, as the setting ``FILTER_SEVERAL`` off sends it,
reads the CRM exactly as before. Two campaigns ticked show the leads of
either, each lead once, in the grid's order. A campaign beside *No campaign
yet* shows both kinds as one list in the grid's order, batch after batch with
no lead repeated or skipped, without reading every lead that has no campaign.
*Yes, any campaign* with *No campaign yet* is no filter. The cap on a
campaign's leads is still said in words. The export and *select all matching*
give the leads the grid gives for the same ticks. A list read is never above
the CRM's limit of 200, and the number of CRM reads is pinned for one, two
and five campaigns.
"""

from __future__ import annotations

import csv
import io
from urllib.parse import urlencode

import pytest

from campaigns import config as cfg
from campaigns import ladder, leads
from campaigns.service import CampaignError
from tests.test_campaign_leads import _match as _match_linked
from tests.test_campaign_leads_ladder import run

A, B, C = "camp0001", "camp0002", "camp0003"
ME, HER = "user0001", "user0002"
YES, NO = leads.IN_CAMPAIGN_YES, leads.IN_CAMPAIGN_NO
LINKED = {"type": "isLinked", "attribute": "touches"}
NOT_LINKED = {"type": "isNotLinked", "attribute": "touches"}


def _match(row: dict, clause: dict) -> bool:
    t = clause["type"]
    if t == "or":
        return any(_match(row, c) for c in clause["value"])
    if t == "notEquals":
        return (row.get(clause["attribute"]) or "") != (clause["value"] or "")
    if t == "isTrue":
        return bool(row.get(clause["attribute"]))
    if t == "equals":
        return (row.get(clause["attribute"]) or "") == (clause["value"] or "")
    return _match_linked(row, clause)


class FakeCrm:
    """Leads and touches, with the ladder's fields. Every list read is kept
    as ``(entity, where, max_size, offset)``."""

    def __init__(self, *, sorted_list: bool = False):
        self.rows: dict[str, dict[str, dict]] = {cfg.PROSPECT: {}, cfg.TOUCH: {}}
        self.lists: list[tuple[str, list, int, int]] = []
        self.sorted_calls = 0
        self._n = 0
        if sorted_list:
            self.sorted_list = self._sorted_list

    def lead(self, **row) -> dict:
        self._n += 1
        row.setdefault("id", f"lead{self._n:05d}")
        row.setdefault("leadStatus", cfg.LEAD_QUALIFIED)
        row.setdefault("name", row.get("businessName") or f"Lead {self._n}")
        row.setdefault("createdAt", f"2026-{1 + self._n % 12:02d}-{1 + self._n % 28:02d} 12:00:{self._n % 60:02d}")
        self.rows[cfg.PROSPECT][row["id"]] = row
        return row

    def touch(self, campaign: str, lead_id: str, status: str = cfg.TOUCH_SENT) -> None:
        self._n += 1
        tid = f"touch{self._n:05d}"
        self.rows[cfg.TOUCH][tid] = {"id": tid, "outreachCampaignId": campaign, "prospectId": lead_id,
                                     "touchStatus": status}
        self.rows[cfg.PROSPECT][lead_id]["_touches"] = True

    async def metadata(self, key):
        if key.endswith(".links"):
            return {l: {} for l in ladder.LINKS}
        return {f: {} for f in ladder.FIELDS}

    def _found(self, entity, where):
        return [r for r in self.rows.get(entity, {}).values() if all(_match(r, c) for c in (where or []))]

    async def list(self, entity, select="", where=None, max_size=50, offset=0, order_by=None, order=None, **_):
        assert max_size <= 200, "the CRM refuses a page over 200"
        self.lists.append((entity, where or [], max_size, offset))
        rows = self._found(entity, where)
        if order_by:
            rows = leads.sort_rows(rows, [(order_by, order or "asc")])
        return {"list": [dict(r) for r in rows[offset:offset + max_size]], "total": len(rows)}

    async def _sorted_list(self, entity, order, *, where=None, select=None, max_size=50, offset=0):
        assert max_size <= 200
        self.sorted_calls += 1
        rows = leads.sort_rows(self._found(entity, where), order)
        return {"list": [dict(r) for r in rows[offset:offset + max_size]]}

    def reads(self, entity) -> int:
        return sum(1 for c in self.lists if c[0] == entity)


def _crm(**kw) -> FakeCrm:
    """Twelve leads: three in campaign A, three in B (one of them in both),
    one whose only touch in A was cancelled, one in a third campaign, and
    four with no campaign."""
    crm = FakeCrm(**kw)
    names = ["Acme", "Birch", "Cedar", "Dune", "Elm", "Fir", "Gorse", "Holly", "Ivy", "Juniper", "Kelp", "Larch"]
    made = {n: crm.lead(businessName=n, importBatch="Spring" if i % 2 else "Fall",
                        assignedUserId=ME if n in ("Acme", "Ivy") else (HER if n == "Dune" else None))
            for i, n in enumerate(names)}
    for n in ("Acme", "Birch", "Cedar"):
        crm.touch(A, made[n]["id"])
    for n in ("Cedar", "Dune", "Elm"):
        crm.touch(B, made[n]["id"])
    crm.touch(A, made["Cedar"]["id"])                        # a second touch in the same campaign
    crm.touch(A, made["Fir"]["id"], cfg.TOUCH_CANCELLED)     # cancelled: not in A, yet not "no campaign"
    crm.touch(C, made["Gorse"]["id"])
    made["Elm"]["leadStatus"] = cfg.LEAD_UNQUALIFIED
    made["Holly"]["leadStatus"] = cfg.LEAD_UNQUALIFIED
    return crm


IN_A = ["Acme", "Birch", "Cedar"]
IN_B = ["Cedar", "Dune", "Elm"]
FREE = ["Holly", "Ivy", "Juniper", "Kelp", "Larch"]
EVERY = ["Acme", "Birch", "Cedar", "Dune", "Elm", "Fir", "Gorse", "Holly", "Ivy", "Juniper", "Kelp", "Larch"]


def _shown(crm, params, **kw) -> list[str]:
    lq = leads.LeadQuery.from_params({"limit": "200", **params}, **kw)
    res = run(leads.search(crm, lq))
    names = [p["businessName"] for p in res["prospects"]]
    assert res["total"] == len(names) == len(set(names)), "the count is the rows, each lead once"
    return names


def _in_grid_order(crm, names, sort="createdAt", direction="desc") -> list[str]:
    rows = [r for r in crm.rows[cfg.PROSPECT].values() if r["businessName"] in names]
    return [r["businessName"] for r in leads.sort_rows(rows, [(sort, direction)])]


# --- the query ---------------------------------------------------------------------------------------

def test_one_value_is_read_as_it_was_and_several_are_all_read():
    for sent in (YES, [YES]):
        lq = leads.LeadQuery.from_params({"inCampaign": sent})
        assert lq.in_campaign == [YES] and leads.build_where(lq) == [LINKED] and lq.params()["inCampaign"] == YES
    for sent in (NO, [NO]):
        lq = leads.LeadQuery.from_params({"inCampaign": sent})
        assert leads.build_where(lq) == [NOT_LINKED] and lq.params()["inCampaign"] == NO
    for sent in (A, [A]):
        lq = leads.LeadQuery.from_params({"inCampaign": sent})
        # A campaign is never a condition on the lead: it is found through the campaign.
        assert lq.in_campaign == [A] and leads.build_where(lq) == [] and lq.params()["inCampaign"] == A
    lq = leads.LeadQuery.from_params({"inCampaign": [A, NO, B, A, ""]})
    assert lq.in_campaign == [A, NO, B] and not lq.errors
    assert lq.params()["inCampaign"] == [A, NO, B], "several values are sent back as the list"
    assert leads.LeadQuery.from_params(lq.params()).in_campaign == [A, NO, B]
    for sent in ("", [], None):
        lq = leads.LeadQuery.from_params({"inCampaign": sent})
        assert lq.in_campaign == [] and "inCampaign" not in lq.params()
    assert ("in_campaign", "inCampaign") in leads.SEVERAL


def test_a_value_that_is_no_choice_and_no_campaign_is_still_refused():
    for bad in ("x y", "<b>", "Yes", "abc"):
        assert leads.LeadQuery.from_params({"inCampaign": bad}).errors == ["Unknown campaign."], bad
        assert leads.LeadQuery.from_params({"inCampaign": [A, bad, NO]}).errors == ["Unknown campaign."], bad
    with pytest.raises(CampaignError, match="Unknown campaign"):
        run(leads.search(_crm(), leads.LeadQuery.from_params({"inCampaign": [A, "x y"]})))


def test_what_the_ticks_come_to():
    kind = lambda v: leads._campaign_kind(leads.LeadQuery(in_campaign=v))  # noqa: E731
    assert kind([]) == "" and kind([YES, NO]) == "" and kind([NO, A, YES, B]) == ""
    assert kind([YES]) == kind([YES, A]) == kind([A, B, YES]) == leads.CAMPAIGN_ANY
    assert kind([NO]) == leads.CAMPAIGN_NONE
    assert kind([A]) == kind([A, B]) == leads.CAMPAIGN_IDS
    assert kind([NO, A]) == kind([A, B, NO]) == leads.CAMPAIGN_MIXED


# --- one campaign: the reads are what they were --------------------------------------------------

def test_one_campaign_reads_the_crm_exactly_as_before():
    crm = _crm()
    assert sorted(_shown(crm, {"inCampaign": A})) == IN_A
    touches, found = crm.lists
    assert touches == (cfg.TOUCH, [{"type": "equals", "attribute": "outreachCampaignId", "value": A},
                                   {"type": "isNotNull", "attribute": "prospectId"}], 200, 0)
    assert found[0] == cfg.PROSPECT and found[1][-1]["type"] == "in" and found[1][-1]["attribute"] == "id"
    assert len(found[1][-1]["value"]) == 3 and len(found[1]) == 1
    # A list of one is the single choice.
    again = _crm()
    assert _shown(again, {"inCampaign": [A]}) == _shown(_crm(), {"inCampaign": A})
    assert again.lists == crm.lists


# --- two campaigns: the union, each lead once, in the grid's order ---------------------------

def test_two_campaigns_show_the_leads_of_either_each_once_in_the_grids_order():
    crm = _crm()
    both = _shown(crm, {"inCampaign": [A, B]})
    assert sorted(both) == ["Acme", "Birch", "Cedar", "Dune", "Elm"], "Cedar is in both and shown once"
    assert both == _in_grid_order(crm, both), "newest first, as the grid opens"
    one, other = _shown(_crm(), {"inCampaign": A}), _shown(_crm(), {"inCampaign": B})
    assert len(both) == len(one) + len(other) - len(set(one) & set(other)) == 5
    assert set(_shown(_crm(), {"inCampaign": [B, A]})) == set(both)
    # The member's own sort, and a second key.
    by_name = _shown(_crm(), {"inCampaign": [A, B], "sort": "businessName", "dir": "desc"})
    assert by_name == ["Elm", "Dune", "Cedar", "Birch", "Acme"]
    two_keys = _shown(_crm(), {"inCampaign": [A, B], "sort": "importBatch:asc,businessName:desc"})
    assert two_keys == ["Elm", "Cedar", "Acme", "Dune", "Birch"]
    # The touches of both campaigns are one read; a lead cancelled out of A is not in it.
    touch_reads = [c for c in crm.lists if c[0] == cfg.TOUCH]
    assert len(touch_reads) == 1 and touch_reads[0][1][0] == {"type": "in", "attribute": "outreachCampaignId", "value": [A, B]}
    assert "Fir" not in both and "Gorse" not in both


def test_two_campaigns_narrow_with_the_other_filters_and_page_in_order():
    crm = _crm()
    assert sorted(_shown(crm, {"inCampaign": [A, B], "status": cfg.LEAD_QUALIFIED})) == ["Acme", "Birch", "Cedar", "Dune"]
    assert sorted(_shown(crm, {"inCampaign": [A, B], "assigned": ["me", HER]}, me=ME)) == ["Acme", "Dune"]
    assert sorted(_shown(crm, {"inCampaign": [A, B], "batch": "Spring"})) == ["Birch", "Dune"]
    whole = _shown(crm, {"inCampaign": [A, B]})
    pages = []
    for offset in (0, 2, 4):
        res = run(leads.search(crm, leads.LeadQuery.from_params({"inCampaign": [A, B], "offset": str(offset), "limit": "2"})))
        assert res["total"] == 5
        pages += [p["businessName"] for p in res["prospects"]]
    assert pages == whole


def test_the_review_queue_still_forces_its_own_status_with_two_campaigns_ticked():
    crm = _crm()
    sent = {"inCampaign": [A, B], "status": [cfg.LEAD_QUALIFIED, cfg.LEAD_DISQUALIFIED], "exit": "Stale"}
    assert _shown(crm, sent, review_queue=True) == ["Elm"], "Judge: Unqualified only"
    assert _shown(crm, {"inCampaign": [B, NO]}, review_queue=True) == _in_grid_order(crm, ["Elm", "Holly"], direction="asc")
    lq = leads.LeadQuery.from_params(sent, review_queue=True)
    assert (lq.status, lq.exit, lq.dir) == ([cfg.LEAD_UNQUALIFIED], ["none"], "asc")


# --- a campaign beside No campaign yet ---------------------------------------------------------

def test_a_campaign_with_no_campaign_yet_shows_both_as_one_list_in_the_grids_order():
    crm = _crm()
    shown = _shown(crm, {"inCampaign": [A, NO]})
    assert sorted(shown) == sorted(IN_A + FREE)
    assert shown == _in_grid_order(crm, shown)
    assert set(shown) == set(_shown(_crm(), {"inCampaign": A})) | set(_shown(_crm(), {"inCampaign": NO}))
    # Fir's only touch was cancelled: in no ticked campaign, and not without a campaign.
    # Gorse is in a campaign that is not ticked.
    assert "Fir" not in shown and "Gorse" not in shown
    both = _shown(_crm(), {"inCampaign": [NO, B, A]})
    assert sorted(both) == sorted(set(IN_A + IN_B + FREE)) and both == _in_grid_order(crm, both)
    by_name = _shown(_crm(), {"inCampaign": [A, NO], "sort": "businessName", "dir": "asc"})
    assert by_name == sorted(IN_A + FREE)
    # The other filters narrow both kinds.
    assert sorted(_shown(_crm(), {"inCampaign": [A, NO], "assigned": "me"}, me=ME)) == ["Acme", "Ivy"]
    assert sorted(_shown(_crm(), {"inCampaign": [B, NO], "status": cfg.LEAD_UNQUALIFIED})) == ["Elm", "Holly"]
    # The leads with no campaign are a condition on the lead, sorted by the CRM.
    free_reads = [c for c in crm.lists if c[0] == cfg.PROSPECT and NOT_LINKED in c[1]]
    assert len(free_reads) == 1 and free_reads[0][2] == 200


def test_a_campaign_with_no_campaign_yet_loads_in_batches_with_no_lead_repeated_or_skipped():
    """The grid loads 100 leads, then further batches as the member scrolls.
    Each batch reads only as many of the leads with no campaign as the list
    so far can hold, never all of them."""
    crm = FakeCrm()
    for i in range(950):
        lead = crm.lead(businessName=f"Business {i:05d}")
        if i % 4 == 0:
            crm.touch(A, lead["id"])            # 238 in the campaign, spread through the order
    params = {"inCampaign": [A, NO], "sort": "businessName", "dir": "asc"}
    seen: list[str] = []
    reads: list[int] = []
    for offset in range(0, 950, 100):
        before = len([c for c in crm.lists if c[0] == cfg.PROSPECT and NOT_LINKED in c[1]])
        res = run(leads.search(crm, leads.LeadQuery.from_params({**params, "offset": str(offset), "limit": "100"})))
        assert res["total"] == 950 and res["multiSort"] is True
        seen += [p["businessName"] for p in res["prospects"]]
        reads.append(len([c for c in crm.lists if c[0] == cfg.PROSPECT and NOT_LINKED in c[1]]) - before)
    assert seen == [f"Business {i:05d}" for i in range(950)], "every lead once, in order, across the batches"
    # 712 leads have no campaign: the first batch reads one page of them, a
    # batch at 300 reads two, and none reads more than the four pages there are.
    assert reads[0] == 1 and reads[3] == 2 and max(reads) == 4 and reads == sorted(reads)


def test_a_lead_given_a_touch_between_the_two_reads_is_shown_and_counted_once():
    crm = _crm()
    birch = next(r for r in crm.rows[cfg.PROSPECT].values() if r["businessName"] == "Birch")
    del birch["_touches"]            # in campaign A by its touch, and answered as having no campaign
    res = run(leads.search(crm, leads.LeadQuery.from_params({"inCampaign": [A, NO], "limit": "200"})))
    names = [p["businessName"] for p in res["prospects"]]
    assert sorted(names) == sorted(IN_A + FREE) and res["total"] == len(names) == 8
    assert len(run(leads.resolve(crm, leads.LeadQuery.from_params({"inCampaign": [A, NO]})))) == 8


def test_a_campaign_with_no_campaign_yet_keeps_the_crms_own_order_of_the_leads_it_sorted():
    """The two lists are put together without re-sorting the CRM's: its
    order stands even where it differs from this module's, so one batch
    never disagrees with the next."""
    free = [{"id": "f1", "n": "b"}, {"id": "f2", "n": "A"}, {"id": "f3", "n": "d"}]   # "b" before "A": the CRM's way
    camp = [{"id": "c1", "n": "a"}, {"id": "c2", "n": "c"}]
    merged = leads.merge_sorted(free, camp, [("n", "asc")])
    assert [r["id"] for r in merged] == ["c1", "f1", "f2", "c2", "f3"]
    assert [r["id"] for r in merged if r["id"].startswith("f")] == ["f1", "f2", "f3"]
    # The first n rows hold at most the first n of the first list: a batch needs no more.
    for n in range(1, 6):
        assert leads.merge_sorted(free[:n], camp, [("n", "asc")])[:n] == merged[:n]
    # Empty values last in either direction, as the grid sorts.
    rows = leads.merge_sorted([{"id": 1, "n": "x"}, {"id": 2, "n": ""}], [{"id": 3, "n": "y"}, {"id": 4, "n": None}], [("n", "desc")])
    assert [r["id"] for r in rows] == [3, 1, 2, 4]


def test_several_sort_keys_go_through_the_crms_sorted_list_where_it_has_one():
    params = {"inCampaign": [A, NO], "sort": "importBatch:asc,businessName:desc"}
    crm = _crm(sorted_list=True)
    res = run(leads.search(crm, leads.LeadQuery.from_params({**params, "limit": "200"})))
    names = [p["businessName"] for p in res["prospects"]]
    rows = [r for r in crm.rows[cfg.PROSPECT].values() if r["businessName"] in IN_A + FREE]
    assert names == [r["businessName"] for r in leads.sort_rows(rows, [("importBatch", "asc"), ("businessName", "desc")])]
    assert res["multiSort"] is True and res["sort"] == "importBatch:asc,businessName:desc" and res["total"] == 8
    assert crm.sorted_calls == 1
    # A CRM without it sorts by the first key and says so, as the plain list does.
    bare = _crm()
    res = run(leads.search(bare, leads.LeadQuery.from_params({**params, "limit": "200"})))
    assert res["multiSort"] is False and res["sort"] == "importBatch:asc" and res["total"] == 8
    batches = [next(r for r in bare.rows[cfg.PROSPECT].values() if r["businessName"] == p["businessName"])["importBatch"]
               for p in res["prospects"]]
    assert batches == sorted(batches) and sorted(p["businessName"] for p in res["prospects"]) == sorted(IN_A + FREE)


# --- Yes with No: no filter ------------------------------------------------------------------------

def test_yes_with_no_is_no_filter_and_yes_beside_a_campaign_is_yes():
    crm = _crm()
    assert sorted(_shown(crm, {"inCampaign": [YES, NO]})) == EVERY
    assert crm.lists == [(cfg.PROSPECT, [], 200, 0)], "one read with no condition, as with nothing ticked"
    plain = _crm()
    assert _shown(plain, {}) == _shown(_crm(), {"inCampaign": [NO, YES]}) and plain.lists == crm.lists
    assert leads.build_where(leads.LeadQuery.from_params({"inCampaign": [YES, NO]})) == []
    # Every box ticked on Review arrives as every value: still no filter, and no campaign is read.
    all_ticked = _crm()
    assert sorted(_shown(all_ticked, {"inCampaign": [YES, NO, A, B, C]})) == EVERY
    assert all_ticked.reads(cfg.TOUCH) == 0
    # Yes beside a campaign: every lead in a campaign has a touch, so it is Yes.
    yes = _crm()
    with_touch = sorted(_shown(yes, {"inCampaign": YES}))
    assert with_touch == ["Acme", "Birch", "Cedar", "Dune", "Elm", "Fir", "Gorse"]
    both = _crm()
    assert sorted(_shown(both, {"inCampaign": [A, YES]})) == with_touch and both.lists == yes.lists
    assert leads.build_where(leads.LeadQuery.from_params({"inCampaign": [A, YES]})) == [LINKED]
    assert sorted(_shown(_crm(), {"inCampaign": YES}) + _shown(_crm(), {"inCampaign": NO})) == EVERY


# --- the cap on a campaign's leads -----------------------------------------------------------------

def _crm_reaching(counts: dict[str, int]) -> FakeCrm:
    crm = FakeCrm()
    for campaign, n in counts.items():
        for _ in range(n):
            crm.touch(campaign, crm.lead()["id"])
    return crm


def test_the_cap_on_a_campaigns_leads_is_still_said_in_words():
    assert leads.CAMPAIGN_IDS_CAP == 5000
    over = _crm_reaching({A: 5400})
    with pytest.raises(CampaignError) as one:
        run(leads.search(over, leads.LeadQuery.from_params({"inCampaign": A})))
    assert str(one.value) == "That campaign reaches more than 5,000 leads; filter by import batch or ZIP instead."
    # Beside No campaign yet, the campaign's own cap is said first, in the same words.
    with pytest.raises(CampaignError, match="That campaign reaches more than 5,000 leads"):
        run(leads.search(over, leads.LeadQuery.from_params({"inCampaign": [A, NO]})))
    for call in (leads.resolve, leads.export_rows, leads.counts):
        with pytest.raises(CampaignError, match="reaches more than 5,000 leads"):
            run(call(over, leads.LeadQuery.from_params({"inCampaign": [A]})))
    # The read stopped at the cap: 5,400 touches are 27 pages, and it took 26.
    assert max(c[2] for c in over.lists) == 200


def test_the_cap_is_on_the_leads_the_ticked_campaigns_reach_together():
    crm = _crm_reaching({A: 2800, B: 2800})
    for one in (A, B):
        assert run(leads.search(crm, leads.LeadQuery.from_params({"inCampaign": one})))["total"] == 2800
    with pytest.raises(CampaignError) as both:
        run(leads.search(crm, leads.LeadQuery.from_params({"inCampaign": [A, B]})))
    assert str(both.value) == ("Those campaigns together reach more than 5,000 leads; tick fewer campaigns, "
                               "or filter by import batch or ZIP instead.")
    for call in (leads.resolve, leads.export_rows):
        with pytest.raises(CampaignError, match="Those campaigns together reach more than 5,000 leads"):
            run(call(crm, leads.LeadQuery.from_params({"inCampaign": [A, B, NO]})))
    under = _crm_reaching({A: 2400, B: 2400})
    assert run(leads.search(under, leads.LeadQuery.from_params({"inCampaign": [A, B]})))["total"] == 4800


def test_select_all_matching_and_the_export_keep_their_own_caps():
    crm = _crm_reaching({A: 300})
    for _ in range(leads.BULK_CAP):
        crm.lead()
    with pytest.raises(CampaignError) as refused:
        run(leads.resolve(crm, leads.LeadQuery.from_params({"inCampaign": [A, NO]})))
    assert str(refused.value) == "2,300 leads match; narrow the filter to 2,000 or fewer."
    # Refused on the first read of the leads with no campaign, before the rest are read.
    assert len([c for c in crm.lists if c[0] == cfg.PROSPECT and NOT_LINKED in c[1]]) == 1
    assert len(run(leads.resolve(crm, leads.LeadQuery.from_params({"inCampaign": [A]})))) == 300
    two = _crm_reaching({A: 1200, B: 1200})
    with pytest.raises(CampaignError, match="2,400 leads match; narrow the filter to 2,000 or fewer"):
        run(leads.resolve(two, leads.LeadQuery.from_params({"inCampaign": [A, B]})))
    # The export's cap is its own, and the mixed list reaches it whole.

    async def lines():
        return [line async for line in await leads.export_rows(crm, leads.LeadQuery.from_params({"inCampaign": [A, NO]}))]
    assert len(run(lines())) == 1 + 2300


# --- how many CRM reads a request makes ------------------------------------------------------------

def test_the_number_of_crm_reads_for_one_two_and_five_campaigns():
    """150 leads in each campaign, none shared. The touches of every ticked
    campaign are one read, 200 at a time; the leads are asked for 100 at a
    time. A list read is never above 200."""
    campaigns = [f"camp000{i}" for i in range(1, 6)]
    crm = _crm_reaching({c: 150 for c in campaigns})
    for _ in range(400):
        crm.lead()
    made = {}
    for n in (1, 2, 5):
        crm.lists.clear()
        res = run(leads.search(crm, leads.LeadQuery.from_params({"inCampaign": campaigns[:n], "limit": "100"})))
        assert res["total"] == 150 * n and len(res["prospects"]) == 100
        made[n] = (crm.reads(cfg.TOUCH), crm.reads(cfg.PROSPECT))
        assert max(c[2] for c in crm.lists) <= 200 == leads.MAX_PAGE
    assert made == {1: (1, 2), 2: (2, 3), 5: (4, 8)}
    # No campaign yet beside them: one more read for the first batch of 100.
    crm.lists.clear()
    res = run(leads.search(crm, leads.LeadQuery.from_params({"inCampaign": campaigns[:2] + [NO], "limit": "100"})))
    assert res["total"] == 300 + 400 and (crm.reads(cfg.TOUCH), crm.reads(cfg.PROSPECT)) == (2, 4)


# --- the counts -------------------------------------------------------------------------------------

def test_the_counts_follow_the_ticked_campaigns():
    crm = _crm()
    two = run(leads.counts(crm, leads.LeadQuery.from_params({"inCampaign": [A, B]}), me=ME))
    assert (two["unqualified"], two["mine"]) == (1, 1)                 # Elm; Acme
    mixed = run(leads.counts(crm, leads.LeadQuery.from_params({"inCampaign": [A, B, NO]}), me=ME))
    assert (mixed["unqualified"], mixed["mine"]) == (2, 2)             # Elm, Holly; Acme, Ivy
    every = run(leads.counts(crm, leads.LeadQuery.from_params({"inCampaign": [YES, NO]}), me=ME))
    assert every == run(leads.counts(crm, leads.LeadQuery.from_params({}), me=ME))


# --- the routes: the grid, the export and "select all matching" for the same ticks -----------------

def _client(monkeypatch, crm=None):
    from tests.test_campaigns import MARKETING, build
    crm = crm or _crm()
    return build(monkeypatch, user=dict(MARKETING, userId=ME), crm=crm), crm


def _grid(client, pairs) -> list[str]:
    res = client.get("/campaigns/api/prospects?" + urlencode(pairs + [("sort", "createdAt:desc"), ("limit", "200")]))
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["total"] == len(body["prospects"])
    return [p["businessName"] for p in body["prospects"]]


def _export(client, pairs) -> list[str]:
    res = client.get("/campaigns/api/prospects/export?" + urlencode(pairs + [("sort", "createdAt:desc")]))
    assert res.status_code == 200, res.text
    return [r[0] for r in list(csv.reader(io.StringIO(res.text.lstrip("﻿"))))[1:]]


def _resolved(client, crm, query, review=False) -> list[str]:
    res = client.post("/campaigns/api/prospects/bulk/resolve", json={"query": query, "review": review})
    assert res.status_code == 200, res.text
    assert res.json()["count"] == len(res.json()["items"])
    return sorted(crm.rows[cfg.PROSPECT][i["id"]]["businessName"] for i in res.json()["items"])


#: Ticks as the page sends them, one parameter for each value, and the leads they show.
TICKS = [
    ([("inCampaign", A), ("inCampaign", B)], ["Acme", "Birch", "Cedar", "Dune", "Elm"]),
    ([("inCampaign", A), ("inCampaign", NO)], sorted(IN_A + FREE)),
    ([("inCampaign", NO), ("inCampaign", A), ("inCampaign", B)], sorted(set(IN_A + IN_B + FREE))),
    ([("inCampaign", YES), ("inCampaign", NO)], EVERY),
    ([("inCampaign", YES), ("inCampaign", NO), ("inCampaign", A)], EVERY),
    ([("inCampaign", YES), ("inCampaign", B)], ["Acme", "Birch", "Cedar", "Dune", "Elm", "Fir", "Gorse"]),
    ([("inCampaign", A)], IN_A),
    ([("inCampaign", NO)], FREE),
    ([("inCampaign", YES)], ["Acme", "Birch", "Cedar", "Dune", "Elm", "Fir", "Gorse"]),
    ([("inCampaign", A), ("inCampaign", B), ("assigned", "me")], ["Acme"]),
    ([("inCampaign", A), ("inCampaign", NO), ("assigned", "me")], ["Acme", "Ivy"]),
    ([("inCampaign", B), ("inCampaign", NO), ("assigned", "me"), ("assigned", "none")],
     ["Cedar", "Elm", "Holly", "Ivy", "Juniper", "Kelp", "Larch"]),
    ([("inCampaign", A), ("inCampaign", B), ("status", cfg.LEAD_QUALIFIED), ("batch", "Spring"), ("batch", "Fall")],
     ["Acme", "Birch", "Cedar", "Dune"]),
    ([], EVERY),
]


@pytest.mark.parametrize("pairs,shown", TICKS)
def test_the_export_and_select_all_matching_give_the_grids_leads_for_the_same_ticks(monkeypatch, pairs, shown):
    """The export and *select all matching* read the query the grid reads:
    the same leads, the export in the grid's order, Mine as the member."""
    client, crm = _client(monkeypatch)
    grid = _grid(client, pairs)
    assert sorted(grid) == shown and len(set(grid)) == len(grid)
    assert _export(client, pairs) == grid, "the export holds the grid's rows in the grid's order"
    query: dict = {}
    for k, v in pairs:
        query.setdefault(k, []).append(v)
    assert _resolved(client, crm, query) == shown, "select all matching reaches the grid's leads, each once"
    # One box ticked is sent as a list of one, or as its text: the single choice.
    if all(len(v) == 1 for v in query.values()):
        assert _resolved(client, crm, {k: v[0] for k, v in query.items()}) == shown


def test_the_routes_refuse_an_unknown_campaign_among_good_ones_and_review_keeps_its_queue(monkeypatch):
    client, crm = _client(monkeypatch)
    bad = urlencode([("inCampaign", A), ("inCampaign", "not a campaign")])
    for path in ("/campaigns/api/prospects?", "/campaigns/api/prospects/export?"):
        res = client.get(path + bad)
        assert res.status_code == 400 and "Unknown campaign." in res.json()["detail"], path
    res = client.post("/campaigns/api/prospects/bulk/resolve", json={"query": {"inCampaign": [A, "x y"]}})
    assert res.status_code == 400
    pairs = [("review", "1"), ("inCampaign", B), ("inCampaign", NO)]
    body = client.get("/campaigns/api/prospects?" + urlencode(pairs)).json()
    assert sorted(p["businessName"] for p in body["prospects"]) == ["Elm", "Holly"]
    assert _resolved(client, crm, {"inCampaign": [B, NO]}, review=True) == ["Elm", "Holly"]
    assert max(c[2] for c in crm.lists) <= 200


# --- the page: the declarations, the request, the address ------------------------------------------

def _page(script: str, on: bool):
    from tests.test_grid_marketing import _lead_page
    return _lead_page(script, on)


PAGE = r"""
  state.campaigns = [{ id: "camp0001", name: "Spring cards" }, { id: "camp0002", name: "Fall calls" }];
  var CHOICES = [{ value: "yes", label: "Yes, any campaign" }, { value: "no", label: "No campaign yet" },
                 { value: "camp0001", label: "In Spring cards" }, { value: "camp0002", label: "In Fall calls" }];
  function leadsModel() { var m = mount("pf", LEAD_FILTERS); m.filter("camp")._options = CHOICES; return m; }
"""


def test_with_the_setting_off_in_a_campaign_is_the_one_value_filter_it_was():
    out = _page(PAGE + r"""
      var result = {};
      ["yes", "no", "camp0001"].forEach(function (v) {
        var m = leadsModel(); m.fromMemory({ bar: 1, values: { camp: v } });
        result[v] = [m.get("camp"), m.params(), m.names(), qs(gridQuery("pf"))];
      });
      // A list remembered with the setting on loads as its first value.
      var back = leadsModel(); back.fromMemory({ bar: 1, values: { camp: ["camp0001", "no"] } });
      var r = mount("rf", REVIEW_FILTERS); r.fromMemory({ bar: 1, values: { camp: "camp0002" } });
      location.hash = "#prospects?inCampaign=camp0002"; var h = hashParams(), a = leadsModel();
      a.fromAddress(leadsAddress(h.params));
      console.log(JSON.stringify({ result: result, back: back.params(), review: [r.get("camp"), qs(gridQuery("rf"))],
        address: [h.params, a.params()] }));
    """, on=False)
    for value in ("yes", "no", "camp0001"):
        assert out["result"][value] == [value, {"inCampaign": value}, ["In a campaign"],
                                        "inCampaign=" + value + "&sort=createdAt%3Adesc"], value
    assert out["back"] == {"inCampaign": "camp0001"}
    assert out["review"] == ["camp0002", "inCampaign=camp0002&sort=createdAt%3Aasc"]
    assert out["address"] == [{"inCampaign": "camp0002"}, {"inCampaign": "camp0002"}]
    # The server reads that request as it always did: one campaign, found through the campaign.
    lq = leads.LeadQuery.from_params({"inCampaign": "camp0001"})
    assert leads._campaign_kind(lq) == leads.CAMPAIGN_IDS and leads._campaign_ids(lq) == ["camp0001"]


def test_with_the_setting_on_the_ticked_campaigns_repeat_the_name_everywhere():
    out = _page(PAGE + r"""
      var m = leadsModel();
      m.fromMemory({ bar: 1, values: { camp: "camp0001" } });   // remembered before the setting: one ticked box
      var remembered = m.get("camp");
      m.set("camp", ["camp0001", "camp0002"]);
      var two = [m.params(), m.names(), qs(gridQuery("pf"))];
      writeHash("pf");
      var body = JSON.parse(JSON.stringify({ query: gridQuery("pf"), review: false }));
      location.hash = written[0]; var h = hashParams(), again = B.model(copies(LEAD_FILTERS));
      again.filter("camp")._options = CHOICES; again.fromAddress(leadsAddress(h.params));
      m.set("camp", ["no", "camp0001"]); var mixed = qs(gridQuery("pf"));
      // Yes with No, and every box: Leads' list of choices is whole, so it is no filter.
      m.set("camp", ["yes", "no", "camp0001", "camp0002"]); var all = [m.params(), m.names()];
      // Review's choices come from a function, so every tick is sent and the server reads no filter.
      var r = mount("rf", REVIEW_FILTERS);
      r.set("camp", ["yes", "no", "camp0001", "camp0002"]); var reviewAll = qs(gridQuery("rf"));
      r.set("camp", ["camp0002", "no"]); grids.rf.mode = "contacts"; var review = qs(gridQuery("rf"));
      console.log(JSON.stringify({ remembered: remembered, two: two, hash: written[0], body: body, again: again.get("camp"),
        mixed: mixed, all: all, reviewAll: reviewAll, review: review }));
    """, on=True)
    assert out["remembered"] == ["camp0001"]
    assert out["two"] == [{"inCampaign": ["camp0001", "camp0002"]}, ["In a campaign"],
                          "inCampaign=camp0001&inCampaign=camp0002&sort=createdAt%3Adesc"]
    assert out["hash"] == "#prospects?inCampaign=camp0001&inCampaign=camp0002&sort=createdAt%3Adesc"
    assert out["body"]["query"]["inCampaign"] == ["camp0001", "camp0002"], "select all matching sends the list in its body"
    assert out["again"] == ["camp0001", "camp0002"], "the address read back holds the same ticks"
    assert out["mixed"] == "inCampaign=no&inCampaign=camp0001&sort=createdAt%3Adesc"
    assert out["all"] == [{}, []], "every box ticked is no filter"
    assert out["reviewAll"] == "inCampaign=yes&inCampaign=no&inCampaign=camp0001&inCampaign=camp0002&sort=createdAt%3Aasc"
    assert out["review"] == "inCampaign=camp0002&inCampaign=no&mode=contacts&sort=createdAt%3Aasc"
    # The server reads what the page sends.
    from urllib.parse import parse_qs
    assert leads.LeadQuery.from_params(parse_qs(out["two"][2])).in_campaign == ["camp0001", "camp0002"]
    assert leads._campaign_kind(leads.LeadQuery.from_params(parse_qs(out["reviewAll"]))) == ""
    assert leads.LeadQuery.from_params(out["body"]["query"]).params()["inCampaign"] == ["camp0001", "camp0002"]


def test_a_remembered_campaign_is_kept_until_the_campaigns_are_read():
    """Leads' choices are Yes and No until the campaigns arrive. A remembered
    campaign is not dropped meanwhile: beside No campaign yet, losing it
    would show a different list than the member chose."""
    script = r"""
      var m = B.model(copies(LEAD_FILTERS));               // the campaigns not read yet
      m.fromMemory({ bar: 1, values: { camp: ["camp0001", "no", "<b>", "x y"] } });
      var early = [m.get("camp"), m.params()];
      m.filter("camp")._options = [{ value: "yes", label: "Yes, any campaign" }, { value: "no", label: "No campaign yet" },
                                   { value: "camp0001", label: "In Spring cards" }];
      var one = B.model(copies(LEAD_FILTERS)); one.fromMemory({ bar: 1, values: { camp: "camp0002" } });
      console.log(JSON.stringify({ early: early, later: [m.get("camp"), m.params()], one: [one.get("camp"), one.params()] }));
    """
    on, off = _page(script, on=True), _page(script, on=False)
    assert on["early"] == on["later"] == [["camp0001", "no"], {"inCampaign": ["camp0001", "no"]}]
    assert on["one"] == [["camp0002"], {"inCampaign": ["camp0002"]}]
    assert off["early"] == ["camp0001", {"inCampaign": "camp0001"}] and off["one"] == ["camp0002", {"inCampaign": "camp0002"}]


def test_both_declarations_are_marked_and_the_address_reads_the_name_as_a_list():
    from tests.test_grid_marketing import APP
    assert APP.count('{ key: "camp", label: "In a campaign", kind: "several", was: "one", param: "inCampaign",') == 2
    assert "gate: 1, inCampaign: 1 }[name] === 1;" in APP
    assert 'bar.setOptions("camp", [{ value: "yes", label: "Yes, any campaign" }, { value: "no", label: "No campaign yet" }]' in APP
