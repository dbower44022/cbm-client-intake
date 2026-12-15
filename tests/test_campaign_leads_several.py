"""Leads, Review and a campaign's Recipients: filters that take several
values, on the server (#139, rulings FM1 to FM4;
``prds/139-filter-multi-select-plan.md``, task 4).

What these prove. ``LeadQuery.from_params`` reads each of the seven filters as
one value or several, from a repeated parameter or a list. ``build_where``
gives, for one value, exactly the condition it gave before, so the setting
``FILTER_SEVERAL`` off needs no server change back; for several it shows the
leads that fit any of them. Mine, Nobody yet and a team member mix in every
pair; Still being worked stands beside a reason; "Not set" joins the others
as "or"; a batch name that holds a comma stays whole through the request, the
export and the body of *select all matching*. The Review queue still forces
its own status. A value refused before is still refused. The export's rows
equal the grid's for the same ticks. Recipients' Status takes one status or
several, on the list and in the download.
"""

from __future__ import annotations

import csv
import io
from itertools import combinations
from urllib.parse import urlencode

import pytest

from campaigns import config as cfg
from campaigns import leads
from core import grid_filters
from tests.test_campaign_leads_ladder import FakeCrm, _match, run

I, C, RF = cfg.LEVEL_IDENTIFIED, cfg.LEVEL_CONTACTABLE, cfg.LEVEL_REFERRED
ME, HER = "user0001", "user0002"
COMMA = "Chamber, Spring 2026"
PLAIN = "County filings"


def _crm() -> FakeCrm:
    """Leads spread over every filter's values."""
    crm = FakeCrm()
    crm.lead(businessName="Acme", leadStatus=cfg.LEAD_UNQUALIFIED, leadSource="Import", importBatch=PLAIN,
             fitGate="Passed")
    crm.lead(businessName="Birch", qualificationLevel=I, leadSource="Import", importBatch=COMMA,
             assignedUserId=ME, assignedUserName="Mark", fitGate="Out of area")
    crm.lead(businessName="Cedar", qualificationLevel=C, leadSource="Website", assignedUserId=HER,
             assignedUserName="Mary", importBatch="Members — " + COMMA, fitGate="Location unknown")
    crm.lead(businessName="Dune", qualificationLevel=RF, leadSource="", sideExit="Stale", fitGate="Passed")
    crm.lead(businessName="Elm", leadStatus=cfg.LEAD_DISQUALIFIED, leadSource="Event", sideExit="Do Not Contact",
             assignedUserId=ME, assignedUserName="Mark", importBatch="Other")
    crm.lead(businessName="Fir", leadStatus="", leadSource="Website")
    return crm


def _names(crm: FakeCrm, params: dict, **kw) -> list[str]:
    lq = leads.LeadQuery.from_params(params, **kw)
    assert not lq.errors, lq.errors
    return sorted(r["businessName"] for r in crm.rows.values() if all(_match(r, c) for c in leads.build_where(lq)))


# --- one value is what it was ------------------------------------------------------------------

#: Each filter with one value, and the one condition it gave at v0.486.0.
ONE = [
    ("status", "Qualified", {"type": "equals", "attribute": "leadStatus", "value": "Qualified"}),
    ("status", grid_filters.NOT_SET, grid_filters.empty_value("leadStatus")),
    ("exit", "none", {"type": "isNull", "attribute": "sideExit"}),
    ("exit", "Stale", {"type": "equals", "attribute": "sideExit", "value": "Stale"}),
    ("source", "Import", {"type": "equals", "attribute": "leadSource", "value": "Import"}),
    ("source", grid_filters.NOT_SET, grid_filters.empty_value("leadSource")),
    ("batch", COMMA, {"type": "contains", "attribute": "importBatch", "value": COMMA}),
    ("gate", "Passed", {"type": "equals", "attribute": "fitGate", "value": "Passed"}),
    ("level", C, {"type": "equals", "attribute": "qualificationLevel", "value": C}),
    ("assigned", "none", {"type": "isNull", "attribute": "assignedUserId"}),
    ("assigned", HER, {"type": "equals", "attribute": "assignedUserId", "value": HER}),
    ("assigned", "me", {"type": "equals", "attribute": "assignedUserId", "value": ME}),
]


@pytest.mark.parametrize("name,value,clause", ONE)
def test_one_value_gives_the_condition_it_gave_before(name, value, clause):
    """The setting off sends one text; the setting on with one box ticked
    sends a list of one. Both are the old condition, and nothing else."""
    for sent in (value, [value]):
        lq = leads.LeadQuery.from_params({name: sent}, me=ME)
        assert not lq.errors
        assert leads.build_where(lq) == [clause], (name, sent)
    # The query sent back for a bulk resolve names one value as its text.
    lq = leads.LeadQuery.from_params({name: value}, me=ME)
    assert lq.params()[name] == (ME if value == "me" else value)


def test_no_value_is_no_condition():
    for sent in ("", [], [""], None, ["", "  "]):
        lq = leads.LeadQuery.from_params({name: sent for _, name in leads.SEVERAL})
        assert leads.build_where(lq) == [] and lq.params() == {"sort": "createdAt", "dir": "desc"}, sent


# --- two values: any of them ---------------------------------------------------------------------

#: Each filter with two values: the condition, and the leads it shows.
TWO = [
    ("status", ["Qualified", "Disqualified"],
     {"type": "in", "attribute": "leadStatus", "value": ["Qualified", "Disqualified"]},
     ["Birch", "Cedar", "Dune", "Elm"]),
    ("exit", ["Stale", "Do Not Contact"],
     {"type": "in", "attribute": "sideExit", "value": ["Stale", "Do Not Contact"]}, ["Dune", "Elm"]),
    ("source", ["Import", "Event"],
     {"type": "in", "attribute": "leadSource", "value": ["Import", "Event"]}, ["Acme", "Birch", "Elm"]),
    ("batch", [COMMA, PLAIN],
     {"type": "or", "value": [{"type": "contains", "attribute": "importBatch", "value": COMMA},
                              {"type": "contains", "attribute": "importBatch", "value": PLAIN}]},
     ["Acme", "Birch", "Cedar"]),
    ("gate", ["Passed", "Out of area"],
     {"type": "in", "attribute": "fitGate", "value": ["Passed", "Out of area"]}, ["Acme", "Birch", "Dune"]),
    ("level", [I, RF], {"type": "in", "attribute": "qualificationLevel", "value": [I, RF]}, ["Birch", "Dune"]),
    ("assigned", [ME, HER],
     {"type": "in", "attribute": "assignedUserId", "value": [ME, HER]}, ["Birch", "Cedar", "Elm"]),
]


@pytest.mark.parametrize("name,values,clause,shown", TWO)
def test_two_values_show_the_leads_that_fit_either(name, values, clause, shown):
    crm = _crm()
    lq = leads.LeadQuery.from_params({name: values})
    assert not lq.errors and getattr(lq, name) == values
    assert leads.build_where(lq) == [clause]
    assert _names(crm, {name: values}) == shown
    # Any of these: the two together are the two alone, each lead once.
    alone = set(_names(crm, {name: values[0]})) | set(_names(crm, {name: values[1]}))
    assert set(shown) == alone
    assert lq.params()[name] == values, "several values are sent back as the list"


def test_the_same_value_twice_is_one_value_and_blanks_are_dropped():
    lq = leads.LeadQuery.from_params({"status": ["Qualified", " Qualified ", "", None], "batch": ["x" * 300]})
    assert lq.status == ["Qualified"] and lq.batch == ["x" * 255]
    many = leads.LeadQuery.from_params({"source": [f"s{i}" for i in range(200)]})
    assert len(many.source) == leads.VALUES_MAX
    # A text given to the class, or to replace, is a list of that one text.
    from dataclasses import replace
    assert leads.LeadQuery(status="Qualified").status == ["Qualified"]
    assert replace(leads.LeadQuery(), assigned=ME, level="").assigned == [ME]
    assert leads.LeadQuery().level == []


def test_filters_narrow_together_and_each_takes_any_of_its_own_values():
    crm = _crm()
    assert _names(crm, {"status": ["Qualified", "Disqualified"], "source": ["Import", "Event"]}) == ["Birch", "Elm"]
    assert _names(crm, {"status": ["Qualified", "Disqualified"], "source": ["Import", "Event"], "place": ""}) == ["Birch", "Elm"]


# --- Assigned to: Mine, Nobody yet and a team member, in every pair ------------------------------

def test_assigned_to_mixes_mine_nobody_yet_and_a_team_member_in_every_pair():
    crm = _crm()
    alone = {"me": ["Birch", "Elm"], "none": ["Acme", "Dune", "Fir"], HER: ["Cedar"]}
    for value, shown in alone.items():
        assert _names(crm, {"assigned": value}, me=ME) == shown
    for a, b in combinations(alone, 2):
        for pair in ([a, b], [b, a]):
            assert _names(crm, {"assigned": pair}, me=ME) == sorted(alone[a] + alone[b]), pair
    assert _names(crm, {"assigned": ["me", "none", HER]}, me=ME) == sorted(r["businessName"] for r in crm.rows.values())
    # The conditions themselves.
    null = {"type": "isNull", "attribute": "assignedUserId"}
    where = lambda v: leads.build_where(leads.LeadQuery.from_params({"assigned": v}, me=ME))  # noqa: E731
    assert where(["me", "none"]) == [{"type": "or", "value": [
        {"type": "equals", "attribute": "assignedUserId", "value": ME}, null]}]
    assert where(["me", HER]) == [{"type": "in", "attribute": "assignedUserId", "value": [ME, HER]}]
    assert where(["none", HER]) == [{"type": "or", "value": [
        {"type": "equals", "attribute": "assignedUserId", "value": HER}, null]}]
    # Mine beside the member's own id is one value.
    assert where(["me", ME]) == [{"type": "equals", "attribute": "assignedUserId", "value": ME}]
    # A value that is no CRM id is refused, alone or among good ones, as before.
    assert leads.LeadQuery.from_params({"assigned": ["none", "bad id!"]}).errors == ["Unknown assignee."]
    assert leads.LeadQuery.from_params({"assigned": [HER, "x"]}).errors == ["Unknown assignee."]


# --- Stopped because: Still being worked beside a reason ----------------------------------------

def test_stopped_because_takes_still_being_worked_beside_a_reason():
    crm = _crm()
    lq = leads.LeadQuery.from_params({"exit": ["none", "Stale"]})
    assert leads.build_where(lq) == [{"type": "or", "value": [
        {"type": "equals", "attribute": "sideExit", "value": "Stale"},
        {"type": "isNull", "attribute": "sideExit"}]}]
    assert _names(crm, {"exit": ["none", "Stale"]}) == ["Acme", "Birch", "Cedar", "Dune", "Fir"]
    assert _names(crm, {"exit": ["none", "Stale", "Do Not Contact"]}) == sorted(
        r["businessName"] for r in crm.rows.values())
    assert _names(crm, {"exit": "none"}) == ["Acme", "Birch", "Cedar", "Fir"]


# --- "Not set" joins the others as "or" ----------------------------------------------------------

def test_not_set_joins_the_other_values_as_or():
    crm, ns = _crm(), grid_filters.NOT_SET
    lq = leads.LeadQuery.from_params({"status": ["Qualified", ns], "source": [ns, "Event"]})
    assert leads.build_where(lq) == [
        {"type": "or", "value": [{"type": "equals", "attribute": "leadStatus", "value": "Qualified"},
                                 grid_filters.empty_value("leadStatus")]},
        {"type": "or", "value": [{"type": "equals", "attribute": "leadSource", "value": "Event"},
                                 grid_filters.empty_value("leadSource")]}]
    assert _names(crm, {"status": ["Qualified", ns]}) == ["Birch", "Cedar", "Dune", "Fir"]
    assert _names(crm, {"source": [ns, "Event"]}) == ["Dune", "Elm"]
    # The reserved value is read only by the two filters that always read it:
    # on Level it is an unknown level, refused as any other.
    assert leads.LeadQuery.from_params({"level": [C, ns]}).errors == ["Unknown level."]


# --- a value refused before is still refused -------------------------------------------------------

def test_an_unknown_value_among_several_is_still_refused():
    assert leads.LeadQuery.from_params({"level": [C, "Hot"]}).errors == ["Unknown level."]
    assert leads.LeadQuery.from_params({"gate": ["Passed", "Mars"]}).errors == ["Unknown service-area value."]
    assert not leads.LeadQuery.from_params({"level": [C, I, RF], "gate": list(leads.FIT_GATES)}).errors
    # In a campaign takes several values too (task 5): every value is read,
    # and one that is no choice and no campaign id is refused as before.
    lq = leads.LeadQuery.from_params({"inCampaign": ["yes", "no"]})
    assert lq.in_campaign == ["yes", "no"] and not lq.errors
    assert leads.LeadQuery.from_params({"inCampaign": ["camp0001", "x y"]}).errors == ["Unknown campaign."]


# --- the Review queue still forces its own status --------------------------------------------------

def test_the_review_queue_still_forces_its_own_status_whatever_is_ticked():
    sent = {"status": ["Qualified", "Disqualified"], "exit": ["Stale", "none"], "level": [C, RF],
            "source": ["Import", "Website"], "batch": [COMMA, PLAIN]}
    judge = leads.LeadQuery.from_params(sent, review_queue=True)
    assert (judge.status, judge.exit, judge.mode) == ([cfg.LEAD_UNQUALIFIED], ["none"], "judge")
    contacts = leads.LeadQuery.from_params(sent, review_queue=True, mode="contacts")
    assert (contacts.status, contacts.exit, contacts.level) == ([cfg.LEAD_QUALIFIED], ["none"], [cfg.LEVEL_IDENTIFIED])
    # The queue's own filters keep their several values.
    assert judge.source == ["Import", "Website"] and judge.batch == [COMMA, PLAIN]
    where = leads.build_where(judge)
    assert {"type": "equals", "attribute": "leadStatus", "value": cfg.LEAD_UNQUALIFIED} in where
    assert {"type": "isNull", "attribute": "sideExit"} in where
    assert {"type": "in", "attribute": "leadSource", "value": ["Import", "Website"]} in where
    crm = _crm()
    # The judge queue never forced a level, before or now; the contacts queue does.
    assert judge.level == [C, RF]
    assert _names(crm, {k: v for k, v in sent.items() if k != "level"}, review_queue=True) == ["Acme"]
    assert _names(crm, sent, review_queue=True, mode="contacts") == ["Birch"]


def test_the_counts_follow_several_values():
    crm = _crm()
    res = run(leads.counts(crm, leads.LeadQuery.from_params({"source": ["Import", "Website"]}), me=ME))
    assert (res["unqualified"], res["identified"], res["contactable"], res["mine"]) == (1, 1, 1, 1)
    # A row is counted by any of a query's values.
    q = leads.LeadQuery(status=["Qualified", "Disqualified"], assigned=[HER, "none"], level=[C, RF])
    assert leads._matches_count({"leadStatus": "Qualified", "assignedUserId": HER, "qualificationLevel": C}, q)
    assert leads._matches_count({"leadStatus": "Qualified", "qualificationLevel": RF}, q)
    assert not leads._matches_count({"leadStatus": "Qualified", "assignedUserId": ME, "qualificationLevel": C}, q)
    assert not leads._matches_count({"leadStatus": "Unqualified", "assignedUserId": HER, "qualificationLevel": C}, q)


# --- the routes: the request, the export and the body of "select all matching" ---------------------

def _client(monkeypatch, crm=None):
    from tests.test_campaigns import MARKETING, build
    crm = crm or _crm()
    return build(monkeypatch, user=dict(MARKETING, userId=ME), crm=crm), crm


def _grid(client, pairs) -> list[str]:
    res = client.get("/campaigns/api/prospects?" + urlencode(pairs + [("sort", "createdAt"), ("dir", "desc")]))
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["total"] == len(body["prospects"])
    return [p["businessName"] for p in body["prospects"]]


def _export(client, pairs) -> list[str]:
    res = client.get("/campaigns/api/prospects/export?" + urlencode(pairs + [("sort", "createdAt"), ("dir", "desc")]))
    assert res.status_code == 200, res.text
    return [r[0] for r in list(csv.reader(io.StringIO(res.text.lstrip("﻿"))))[1:]]


def _resolved(client, crm, query, review=False) -> list[str]:
    res = client.post("/campaigns/api/prospects/bulk/resolve", json={"query": query, "review": review})
    assert res.status_code == 200, res.text
    return sorted(crm.rows[i["id"]]["businessName"] for i in res.json()["items"])


def test_two_batch_names_one_holding_a_comma_through_the_request_the_export_and_select_all(monkeypatch):
    client, crm = _client(monkeypatch)
    pairs = [("batch", COMMA), ("batch", PLAIN)]
    assert "batch=Chamber%2C+Spring+2026&batch=County+filings" == urlencode(pairs)
    assert sorted(_grid(client, pairs)) == ["Acme", "Birch", "Cedar"]
    assert _export(client, pairs) == _grid(client, pairs)
    assert _resolved(client, crm, {"batch": [COMMA, PLAIN]}) == ["Acme", "Birch", "Cedar"]
    # One name, the comma inside it: one batch, never two.
    assert sorted(_grid(client, [("batch", COMMA)])) == ["Birch", "Cedar"]
    assert sorted(_export(client, [("batch", COMMA)])) == ["Birch", "Cedar"]
    assert _resolved(client, crm, {"batch": COMMA}) == ["Birch", "Cedar"]
    # The names joined by a comma in one parameter are ONE name, which no batch holds.
    assert _grid(client, [("batch", COMMA + "," + PLAIN)]) == []


#: Ticks as the page sends them, one parameter for each value.
TICKS = [
    [("status", "Qualified"), ("status", "Disqualified")],
    [("status", "Qualified"), ("status", "Disqualified"), ("source", "Import"), ("source", "Event")],
    [("assigned", "me"), ("assigned", "none")],
    [("assigned", "me"), ("assigned", HER)],
    [("assigned", "none"), ("assigned", HER)],
    [("exit", "none"), ("exit", "Stale")],
    [("level", I), ("level", RF)],
    [("source", "Website"), ("source", grid_filters.NOT_SET)],
    [("batch", COMMA), ("batch", PLAIN), ("level", I), ("level", C)],
    [("status", "Qualified")],
    [("assigned", "me")],
    [],
]


@pytest.mark.parametrize("pairs", TICKS)
def test_the_exports_rows_equal_the_grids_for_the_same_ticks(monkeypatch, pairs):
    """The export and *select all matching* read the query the grid reads:
    the same leads, the export in the grid's order."""
    client, crm = _client(monkeypatch)
    grid = _grid(client, pairs)
    assert _export(client, pairs) == grid
    query: dict = {}
    for k, v in pairs:
        query.setdefault(k, []).append(v)
    assert _resolved(client, crm, query) == sorted(grid)
    # One box ticked is sent as a list of one; it is the single choice.
    if all(len(v) == 1 for v in query.values()):
        assert _resolved(client, crm, {k: v[0] for k, v in query.items()}) == sorted(grid)


def test_two_ticked_values_are_the_two_single_choices_together(monkeypatch):
    client, _ = _client(monkeypatch)
    both = _grid(client, [("status", "Qualified"), ("status", "Disqualified")])
    one, other = _grid(client, [("status", "Qualified")]), _grid(client, [("status", "Disqualified")])
    assert len(both) == len(one) + len(other) == 4 and set(both) == set(one) | set(other)


def test_the_review_route_forces_its_status_and_refuses_as_before(monkeypatch):
    client, crm = _client(monkeypatch)
    pairs = [("review", "1"), ("status", "Qualified"), ("status", "Disqualified"), ("source", "Import"), ("source", "Website")]
    res = client.get("/campaigns/api/prospects?" + urlencode(pairs)).json()
    assert [p["businessName"] for p in res["prospects"]] == ["Acme"]
    assert _resolved(client, crm, {"status": ["Qualified", "Disqualified"], "source": ["Import", "Website"]}, review=True) == ["Acme"]
    contacts = client.get("/campaigns/api/prospects?" + urlencode(pairs + [("mode", "contacts")])).json()
    assert [p["businessName"] for p in contacts["prospects"]] == ["Birch"]
    # An unknown value among good ones answers 400 on every route.
    bad = urlencode([("level", C), ("level", "Hot")])
    assert client.get("/campaigns/api/prospects?" + bad).status_code == 400
    assert client.get("/campaigns/api/prospects/export?" + bad).status_code == 400
    assert client.post("/campaigns/api/prospects/bulk/resolve", json={"query": {"assigned": ["none", "no!"]}}).status_code == 400


def test_a_list_read_is_never_above_the_crms_limit(monkeypatch):
    client, crm = _client(monkeypatch)
    client.get("/campaigns/api/prospects?" + urlencode([("status", "Qualified"), ("status", "Disqualified"), ("limit", "5000")]))
    assert max(c["max_size"] for c in crm.lists) <= 200 == leads.MAX_PAGE
    assert leads.BULK_CAP == 2000 and leads.EXPORT_CAP == 20000


# --- a campaign's Recipients: Status -----------------------------------------------------------------

RECIPIENTS = [
    {"who": "Ann", "whoType": "contact", "reachedAt": "ann@example.com", "channel": "Email", "status": "Delivered"},
    {"who": "Bo", "whoType": "contact", "reachedAt": "bo@example.com", "channel": "Email", "status": "Returned"},
    {"who": "Cy", "whoType": "contact", "reachedAt": "cy@example.com", "channel": "Email", "status": "Planned"},
    {"who": "Di", "whoType": "contact", "reachedAt": "di@example.com", "channel": "Email", "status": "Delivered"},
]


def _recipients_client(monkeypatch):
    client, _ = _client(monkeypatch)
    import campaigns.router as router_mod

    async def rows(request, campaign_id):
        blank = {"id": "", "whoId": "", "outcome": "", "sentAt": "", "deliveredAt": "", "returnedAt": "",
                 "vendorStatus": "", "opens": None, "firstOpenedAt": "", "clicks": 0, "firstClickedAt": "", "scans": 0}
        return [dict(blank, **r) for r in RECIPIENTS], False
    monkeypatch.setattr(router_mod, "_recipients", rows)
    return client


def test_recipients_status_takes_one_status_or_several(monkeypatch):
    client = _recipients_client(monkeypatch)
    base = "/campaigns/api/campaigns/camp0001/recipients"

    def who(query):
        res = client.get(base + ("?" + query if query else ""))
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["all"] == 4 and body["total"] == len(body["recipients"])
        return [r["who"] for r in body["recipients"]]

    def downloaded(query):
        res = client.get(base + ".csv" + ("?" + query if query else ""))
        assert res.status_code == 200, res.text
        return [r[0] for r in list(csv.reader(io.StringIO(res.text)))[1:]]

    cases = {"": ["Ann", "Bo", "Cy", "Di"], "status=": ["Ann", "Bo", "Cy", "Di"],
             "status=Delivered": ["Ann", "Di"],                         # one value: as before
             "status=Delivered&status=Returned": ["Ann", "Bo", "Di"],   # two: any of them
             "status=Returned&status=Planned": ["Bo", "Cy"],
             "status=Delivered&status=Returned&status=Planned": ["Ann", "Bo", "Cy", "Di"],
             "status=Sent": [],
             "status=Delivered&status=Returned&q=bo": ["Bo"]}
    for query, shown in cases.items():
        assert who(query) == shown, query
        assert downloaded(query) == shown, "the download holds the rows the list shows: " + query
    # Two statuses joined by a comma in one parameter are one status, which nobody holds.
    assert who("status=Delivered%2CReturned") == []
