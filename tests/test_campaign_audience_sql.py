"""A group's conditions as one query on the CRM's database (#141, task 2):
``campaigns/audience_sql.py``.

These tests read the query that is written; none runs one. Every comparison
here was also run against a real database beside the CRM's own answer, on a
throwaway local EspoCRM 10.1.5 and MariaDB 11.4 (the report of task 2).
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

import pytest

from campaigns import audience, audience_sql
from campaigns.audience import AudienceError
from campaigns.list_fields import Catalogue, ListFieldError
from core import crm_db
from tests.list_query_fakes import FakeCrm, settings

NOW = datetime(2026, 12, 16, 12, 0, 0, tzinfo=timezone.utc)
HEAD = "SELECT t0.`id` AS id FROM `{table}` t0 WHERE t0.`deleted` = 0 AND "
TAIL = " ORDER BY t0.`id`"


def _cat(withheld: str = "") -> Catalogue:
    return Catalogue(FakeCrm(), settings(withheld))


async def _one(kind: str, field: str, op: str, value=None, *, withheld: str = ""):
    """One condition's query: the text between the fixed head and tail, and
    the bound values in order."""
    q = await audience_sql.compile_group(
        _cat(withheld), {"type": kind, "conditions": [{"field": field, "op": op, "value": value}]}, now=NOW)
    head = HEAD.format(table=audience.TYPES[kind]["entity"] and {
        "lead": "c_prospect", "contact": "contact", "client": "c_engagement", "partner": "c_partner_profile",
        "funder": "c_sponsor_profile"}[kind])
    assert q.sql.startswith(head) and q.sql.endswith(TAIL), q.sql
    assert list(q.params) == [f"p{i}" for i in range(len(q.params))]
    return q.sql[len(head):-len(TAIL)], list(q.params.values())


# --- every field type and every comparison ------------------------------------

CASES = [
    # a choice kept in one column
    ("lead", "leadStatus", "in", ["Qualified", "Unqualified"], "(t0.`lead_status` IN (:p0, :p1))", ["Qualified", "Unqualified"]),
    ("lead", "leadStatus", "notIn", ["Disqualified"], "(t0.`lead_status` NOT IN (:p0))", ["Disqualified"]),
    ("lead", "leadStatus", "isEmpty", None, "((t0.`lead_status` IS NULL OR t0.`lead_status` = ''))", []),
    ("lead", "leadStatus", "isNotEmpty", None, "((t0.`lead_status` IS NOT NULL AND t0.`lead_status` <> ''))", []),
    # text: one line, long text, rich text, a web address, a numbered reference
    ("lead", "industry", "in", "Retail, Food", "(t0.`industry` IN (:p0, :p1))", ["Retail", "Food"]),
    ("lead", "industry", "contains", " bake ", "(t0.`industry` LIKE :p0)", ["%bake%"]),
    ("lead", "notes", "startsWith", "Call", "(t0.`notes` LIKE :p0)", ["Call%"]),
    ("lead", "body", "equals", "Hello", "(t0.`body` = :p0)", ["Hello"]),
    ("lead", "website", "contains", "example.com", "(t0.`website` LIKE :p0)", ["%example.com%"]),
    ("lead", "refNumber", "equals", "P-0007", "(t0.`ref_number` = :p0)", ["P-0007"]),
    ("lead", "mailingAddressCity", "isEmpty", None,
     "((t0.`mailing_address_city` IS NULL OR t0.`mailing_address_city` = ''))", []),
    # a date, and a date against a date-and-time
    ("lead", "seenOn", "after", "2026-06-15", "(t0.`seen_on` > :p0)", ["2026-06-15"]),
    ("lead", "seenOn", "before", "2026-06-15T10:00:00", "(t0.`seen_on` < :p0)", ["2026-06-15"]),
    ("lead", "seenOn", "lastDays", 30, "(t0.`seen_on` > :p0)", ["2026-11-16 12:00:00"]),
    ("lead", "qualifiedAt", "after", "2026-06-15", "(t0.`qualified_at` > :p0)", ["2026-06-15"]),
    ("lead", "qualifiedAt", "olderDays", "90", "(t0.`qualified_at` < :p0)", ["2026-09-17 12:00:00"]),
    ("lead", "meetAt", "lastDays", 0, "(t0.`meet_at` > :p0)", ["2026-12-16 12:00:00"]),
    ("lead", "seenOn", "isEmpty", None, "(t0.`seen_on` IS NULL)", []),
    ("lead", "qualifiedAt", "isNotEmpty", None, "(t0.`qualified_at` IS NOT NULL)", []),
    # numbers: whole, decimal, money (the amount's own column), a counter
    ("lead", "score", "atLeast", 5, "(t0.`score` >= :p0)", [5.0]),
    ("lead", "fit", "atMost", "2.5", "(t0.`fit` <= :p0)", [2.5]),
    ("lead", "amount", "atLeast", 1000, "(t0.`amount` >= :p0)", [1000.0]),
    ("funder", "totalContribution", "atMost", 500, "(t0.`total_contribution` <= :p0)", [500.0]),
    ("lead", "serial", "atLeast", 10, "(t0.`serial` >= :p0)", [10.0]),
    ("lead", "score", "isEmpty", None, "(t0.`score` IS NULL)", []),
    ("lead", "amount", "isNotEmpty", None, "(t0.`amount` IS NOT NULL)", []),
    # a tick box
    ("lead", "isHot", "isTrue", None, "(t0.`is_hot` = 1)", []),
    ("contact", "cMarketingOptIn", "isFalse", None, "(t0.`c_marketing_opt_in` = 0)", []),
    # a link to one record: its id column
    ("lead", "promotedContact", "in", ["c1", "c2"], "(t0.`promoted_contact_id` IN (:p0, :p1))", ["c1", "c2"]),
    ("funder", "cBMSponsorManager", "notIn", ["u1"], "(t0.`c_b_m_sponsor_manager_id` NOT IN (:p0))", ["u1"]),
    ("lead", "promotedContact", "isEmpty", None, "(t0.`promoted_contact_id` IS NULL)", []),
    ("lead", "cBMOwner", "isNotEmpty", None, "(t0.`c_b_m_owner_id` IS NOT NULL)", []),
    # multiple choice: a JSON list kept as text
    ("lead", "tags", "anyOf", ["Alpha", "Beta"],
     "((EXISTS (SELECT 1 FROM JSON_TABLE(IF(JSON_VALID(t0.`tags`), t0.`tags`, '[]'), '$[*]' COLUMNS (`v` TEXT PATH '$')) j1 WHERE j1.`v` = :p0) OR "
     "EXISTS (SELECT 1 FROM JSON_TABLE(IF(JSON_VALID(t0.`tags`), t0.`tags`, '[]'), '$[*]' COLUMNS (`v` TEXT PATH '$')) j2 WHERE j2.`v` = :p1)))", ["Alpha", "Beta"]),
    ("lead", "checks", "noneOf", ["Alpha"],
     "((NOT (EXISTS (SELECT 1 FROM JSON_TABLE(IF(JSON_VALID(t0.`checks`), t0.`checks`, '[]'), '$[*]' COLUMNS (`v` TEXT PATH '$')) j1 WHERE j1.`v` = :p0))))", ["Alpha"]),
    ("lead", "things", "isEmpty", None, "((t0.`things` IS NULL OR t0.`things` = '' OR t0.`things` = '[]'))", []),
    ("lead", "tags", "isNotEmpty", None, "(NOT (t0.`tags` IS NULL OR t0.`tags` = '' OR t0.`tags` = '[]'))", []),
]


@pytest.mark.parametrize("kind, field, op, value, where, params", CASES)
async def test_a_comparison_on_the_records_own_field(kind, field, op, value, where, params):
    assert await _one(kind, field, op, value) == (where, params)


def test_every_family_and_every_comparison_is_covered_here():
    """The table above, the address tests and the Contact type tests between
    them use every comparison of every family."""
    covered = {("text", "in"), ("text", "contains"), ("text", "startsWith"), ("text", "equals"),
               ("text", "isEmpty"), ("text", "isNotEmpty"), ("bool", "isTrue"), ("bool", "isFalse")}  # addresses
    fields = {"leadStatus": "choice", "industry": "text", "notes": "text", "body": "text", "website": "text",
              "refNumber": "text", "mailingAddressCity": "text", "seenOn": "date", "qualifiedAt": "date",
              "meetAt": "date", "score": "number", "fit": "number", "amount": "number", "totalContribution": "number",
              "serial": "number", "isHot": "bool", "cMarketingOptIn": "bool", "promotedContact": "link",
              "cBMSponsorManager": "link", "cBMOwner": "link", "tags": "multi", "checks": "multi", "things": "multi"}
    covered |= {(fields[f], op) for _k, f, op, *_ in CASES}
    assert covered == {(fam, op) for fam, ops in audience.OPERATORS.items() for op, _ in ops}


EMAILS = ("SELECT 1 FROM `entity_email_address` e1 JOIN `email_address` a2 ON a2.`id` = e1.`email_address_id` "
          "AND a2.`deleted` = 0 WHERE e1.`entity_id` = t0.`id` AND e1.`entity_type` = :p0 AND e1.`deleted` = 0")
PHONES = ("SELECT 1 FROM `entity_phone_number` e1 JOIN `phone_number` a2 ON a2.`id` = e1.`phone_number_id` "
          "AND a2.`deleted` = 0 WHERE e1.`entity_id` = t0.`id` AND e1.`entity_type` = :p0 AND e1.`deleted` = 0")


async def test_an_email_address_is_read_from_its_own_tables_any_address_of_the_record():
    assert await _one("contact", "emailAddress", "contains", "Example.ORG") == (
        f"(EXISTS ({EMAILS} AND a2.`lower` LIKE :p1))", ["Contact", "%example.org%"])
    assert await _one("contact", "emailAddress", "startsWith", "Info@") == (
        f"(EXISTS ({EMAILS} AND a2.`lower` LIKE :p1))", ["Contact", "info@%"])
    assert await _one("lead", "email", "equals", "A@B.example") == (
        f"(EXISTS ({EMAILS} AND a2.`lower` = :p1))", ["CProspect", "a@b.example"])
    assert await _one("contact", "emailAddress", "in", "A@x.example, b@x.example") == (
        f"(EXISTS ({EMAILS} AND a2.`lower` IN (:p1, :p2)))", ["Contact", "a@x.example", "b@x.example"])
    assert await _one("contact", "emailAddress", "isEmpty") == (
        f"(NOT EXISTS ({EMAILS} AND a2.`lower` <> ''))", ["Contact"])
    assert await _one("contact", "emailAddress", "isNotEmpty") == (
        f"(EXISTS ({EMAILS} AND a2.`lower` <> ''))", ["Contact"])


async def test_a_phone_number_is_read_from_its_own_tables_as_typed():
    assert await _one("contact", "phoneNumber", "contains", "555") == (
        f"(EXISTS ({PHONES} AND a2.`name` LIKE :p1))", ["Contact", "%555%"])
    assert await _one("lead", "phone", "equals", "+12165550100") == (
        f"(EXISTS ({PHONES} AND a2.`name` = :p1))", ["CProspect", "+12165550100"])
    assert await _one("lead", "phone", "isEmpty") == (f"(NOT EXISTS ({PHONES} AND a2.`name` <> ''))", ["CProspect"])


async def test_opted_out_and_invalid_are_read_on_the_primary_address():
    assert await _one("contact", "emailAddressIsOptedOut", "isTrue") == (
        f"(EXISTS ({EMAILS} AND e1.`primary` = 1 AND a2.`opt_out` = 1))", ["Contact"])
    assert await _one("lead", "emailIsInvalid", "isFalse") == (
        f"(NOT EXISTS ({EMAILS} AND e1.`primary` = 1 AND a2.`invalid` = 1))", ["CProspect"])
    assert await _one("lead", "phoneIsOptedOut", "isTrue") == (
        f"(EXISTS ({PHONES} AND e1.`primary` = 1 AND a2.`opt_out` = 1))", ["CProspect"])


async def test_no_type_of_the_contact_type_is_an_empty_list_or_one_blank_value():
    col = "t0.`c_contact_type`"
    empty = f"({col} IS NULL OR {col} = '' OR {col} = '[]')"
    def holds(p, j):
        return (f"EXISTS (SELECT 1 FROM JSON_TABLE(IF(JSON_VALID({col}), {col}, '[]'), '$[*]' "
                f"COLUMNS (`v` TEXT PATH '$')) {j} WHERE {j}.`v` = :{p})")

    assert await _one("contact", "cContactType", "anyOf", ["Client", audience.NO_TYPE]) == (
        f"(({holds('p0', 'j1')} OR {empty} OR {holds('p1', 'j2')}))", ["Client", ""])
    assert await _one("contact", "cContactType", "noneOf", ["Mentor", audience.NO_TYPE]) == (
        f"((NOT ({holds('p0', 'j1')}) AND NOT {empty} AND NOT {holds('p1', 'j2')}))", ["Mentor", ""])
    assert await _one("contact", "cContactType", "anyOf", [audience.NO_TYPE]) == (
        f"(({empty} OR {holds('p0', 'j1')}))", [""])


# --- a field one, two and three links away; a link to many records -------------

async def test_a_field_one_two_and_three_links_away():
    one = ("EXISTS (SELECT 1 FROM `c_client_profile` t1 WHERE t1.`id` = t0.`engagement_client_id` "
           "AND t1.`deleted` = 0 AND {})")
    two = one.format("EXISTS (SELECT 1 FROM `account` t2 WHERE t2.`c_client_profile_id` = t1.`id` "
                     "AND t2.`deleted` = 0 AND {})")
    three = two.format("EXISTS (SELECT 1 FROM `user` t3 WHERE t3.`id` = t2.`created_by_id` "
                       "AND t3.`deleted` = 0 AND {})")
    assert await _one("client", "engagementClient.industrySector", "in", ["Retail"]) == (
        "(" + one.format("t1.`industry_sector` IN (:p0)") + ")", ["Retail"])
    assert await _one("client", "engagementClient.linkedCompany.cIndustrySector", "in", ["Food"]) == (
        "(" + two.format("t2.`c_industry_sector` IN (:p0)") + ")", ["Food"])
    assert await _one("client", "engagementClient.linkedCompany.createdBy.userName", "equals", "pat") == (
        "(" + three.format("t3.`user_name` = :p0") + ")", ["pat"])


async def test_a_link_to_many_records_means_at_least_one_linked_record_matches():
    # a joining table
    assert await _one("client", "engagementContacts.cFunnelStage", "in", ["Engaged"]) == (
        "(EXISTS (SELECT 1 FROM `c_engagement_contact` m2 JOIN `contact` t1 ON t1.`id` = m2.`contact_id` "
        "AND t1.`deleted` = 0 WHERE m2.`c_engagement_id` = t0.`id` AND m2.`deleted` = 0 "
        "AND t1.`c_funnel_stage` IN (:p0)))", ["Engaged"])
    # the key on the linked records
    assert await _one("lead", "touches.kind", "in", ["Call"]) == (
        "(EXISTS (SELECT 1 FROM `c_touch` t1 WHERE t1.`prospect_id` = t0.`id` AND t1.`deleted` = 0 "
        "AND t1.`kind` IN (:p0)))", ["Call"])
    # children of records of several types: the type is a bound value too
    assert await _one("lead", "cTouchesChildren.kind", "isEmpty") == (
        "(EXISTS (SELECT 1 FROM `c_touch` t1 WHERE t1.`parent_id` = t0.`id` AND t1.`parent_type` = :p0 "
        "AND t1.`deleted` = 0 AND (t1.`kind` IS NULL OR t1.`kind` = '')))", ["CProspect"])
    # the CRM's shared joining table for teams: its fixed column is a bound value
    assert await _one("lead", "teams.name", "equals", "North") == (
        "(EXISTS (SELECT 1 FROM `entity_team` m2 JOIN `team` t1 ON t1.`id` = m2.`team_id` AND t1.`deleted` = 0 "
        "WHERE m2.`entity_id` = t0.`id` AND m2.`deleted` = 0 AND m2.`entity_type` = :p0 "
        "AND t1.`name` = :p1))", ["CProspect", "North"])
    # a record joined to itself: each direction reads its own column
    sql, _ = await _one("contact", "cMentorOf.cFunnelStage", "in", ["Engaged"])
    assert "t1.`id` = m2.`right_id`" in sql and "m2.`left_id` = t0.`id`" in sql
    sql, _ = await _one("contact", "cMentoredBy.cFunnelStage", "in", ["Engaged"])
    assert "t1.`id` = m2.`left_id`" in sql and "m2.`right_id` = t0.`id`" in sql


async def test_special_storage_at_the_end_of_links():
    sql, params = await _one("client", "engagementContacts.emailAddress", "contains", "x.example")
    assert sql == ("(EXISTS (SELECT 1 FROM `c_engagement_contact` m2 JOIN `contact` t1 ON t1.`id` = m2.`contact_id` "
                   "AND t1.`deleted` = 0 WHERE m2.`c_engagement_id` = t0.`id` AND m2.`deleted` = 0 AND "
                   "EXISTS (SELECT 1 FROM `entity_email_address` e3 JOIN `email_address` a4 "
                   "ON a4.`id` = e3.`email_address_id` AND a4.`deleted` = 0 WHERE e3.`entity_id` = t1.`id` "
                   "AND e3.`entity_type` = :p0 AND e3.`deleted` = 0 AND a4.`lower` LIKE :p1)))")
    assert params == ["Contact", "%x.example%"]
    sql, params = await _one("lead", "promotedContact.cContactType", "anyOf", ["Client"])
    assert "JSON_TABLE(IF(JSON_VALID(t1.`c_contact_type`), t1.`c_contact_type`, '[]')" in sql and params == ["Client"]


# --- a deleted record is never returned, and never makes a match ----------------

@pytest.mark.parametrize("kind, field, op, value", [
    ("lead", "leadStatus", "in", ["Qualified"]),
    ("client", "engagementClient.linkedCompany.createdBy.userName", "equals", "pat"),
    ("client", "engagementContacts.emailAddress", "contains", "x"),
    ("lead", "events.eventKind", "in", ["Webinar"]),
    ("lead", "cTouchesChildren.kind", "in", ["Call"]),
    ("contact", "emailAddressIsOptedOut", "isTrue", None),
    ("lead", "relatedTo.tags", "anyOf", ["Alpha"]),
])
async def test_every_table_a_query_reads_is_read_without_its_deleted_rows(kind, field, op, value):
    q = await audience_sql.compile_group(_cat(), {"type": kind, "conditions": [{"field": field, "op": op, "value": value}]}, now=NOW)
    aliases = re.findall(r"(?:FROM|JOIN) `[a-z0-9_]+` ([a-z]\d+)", q.sql)
    assert aliases and len(aliases) == len(set(aliases))
    for alias in aliases:
        assert f"{alias}.`deleted` = 0" in q.sql, (alias, q.sql)
    assert q.sql.startswith(HEAD.format(table=q.sql.split("`")[3]))      # the member's own record first of all


# --- the tree (LF9) ----------------------------------------------------------------

A = {"field": "leadStatus", "op": "in", "value": ["Qualified"]}
B = {"field": "industry", "op": "contains", "value": "bake"}
C = {"field": "mailingAddressCity", "op": "equals", "value": "Akron"}
D = {"field": "createdAt", "op": "lastDays", "value": 90}
E = {"field": "promotedContact.cFunnelStage", "op": "in", "value": ["Engaged"]}


async def test_a_saved_flat_group_opens_as_one_all_of():
    flat = {"kind": "match", "type": "lead", "conditions": [A, B]}
    assert audience_sql.tree_of(flat) == {"all": [A, B]}
    q = await audience_sql.compile_group(_cat(), flat, now=NOW)
    nested = await audience_sql.compile_group(_cat(), {"type": "lead", "tree": {"all": [A, B]}}, now=NOW)
    assert q == nested
    assert q.sql == HEAD.format(table="c_prospect") + "(t0.`lead_status` IN (:p0) AND t0.`industry` LIKE :p1)" + TAIL


async def test_all_of_and_any_of_nest_to_three_levels_and_more():
    # leads who are (one industry or another) and (in one city or arrived in the last 90 days)
    tree = {"all": [A, {"any": [B, {"all": [C, {"any": [D, E]}]}]}]}
    q = await audience_sql.compile_group(_cat(), {"type": "lead", "tree": tree}, now=NOW)
    assert q.sql == HEAD.format(table="c_prospect") + (
        "(t0.`lead_status` IN (:p0) AND (t0.`industry` LIKE :p1 OR (t0.`mailing_address_city` = :p2 AND "
        "(t0.`created_at` > :p3 OR EXISTS (SELECT 1 FROM `contact` t1 WHERE t1.`id` = t0.`promoted_contact_id` "
        "AND t1.`deleted` = 0 AND t1.`c_funnel_stage` IN (:p4))))))") + TAIL
    assert list(q.params.values()) == ["Qualified", "%bake%", "Akron", "2026-09-17 12:00:00", "Engaged"]
    deep = A
    for level in range(12):
        deep = {("any" if level % 2 else "all"): [deep, B]}
    q = await audience_sql.compile_group(_cat(), {"type": "lead", "tree": deep}, now=NOW)
    assert q.sql.count(" OR ") == 6 and q.sql.count(" AND ") == 7 and len(q.params) == 13


def test_the_trees_shape_is_held_to_nodes_and_conditions():
    n = audience_sql.normalise_tree
    assert n({"all": [A, "junk", {"field": "x"}, {"any": []}, {"any": [B, None]}]}) == {"all": [A, {"any": [B]}]}
    assert n({"all": []}) is None and n({"neither": [A]}) is None and n("x") is None and n(None) is None
    assert n({"all": [{**A, "extra": "; DROP"}]}) == {"all": [A]}              # only the three keys are kept
    too_deep = A
    for _ in range(audience_sql.MAX_DEPTH + 1):
        too_deep = {"all": [too_deep]}
    assert n(too_deep) is None
    assert list(audience_sql.conditions_in({"all": [A, {"any": [B, {"all": [C]}]}]})) == [A, B, C]
    assert audience_sql.tree_of({"type": "lead"}) is None


async def test_a_group_that_cannot_run_says_why():
    cat = _cat()
    p = audience_sql.problems
    assert await p(cat, {"type": "lead", "tree": {"all": [A, {"any": [B, E]}]}}) == []
    assert await p(cat, {"type": "mentor", "conditions": [A]}) == [
        "choose what it selects (leads, contacts, clients, partners or funders)."]
    assert await p(cat, {"type": "lead", "conditions": []}) == ["it has no conditions — add at least one."]
    got = await p(cat, {"type": "lead", "tree": {"all": [
        {"field": "nope", "op": "in", "value": ["x"]}, {"field": "leadStatus", "op": "contains", "value": "x"},
        {"field": "score", "op": "atLeast", "value": "many"}, {"field": "seenOn", "op": "after", "value": "soon"},
        {"field": "industry", "op": "contains", "value": " "}, {"field": "tags", "op": "anyOf", "value": []}]}})
    assert got == ["The field 'nope' is not offered for leads — edit or remove the condition.",
                   "Lead status cannot use that comparison.", "Score — give a number.", "Seen on — give a date.",
                   "Industry — type the text to match.", "Tags — tick at least one value."]
    many = {"type": "lead", "conditions": [A] * (audience_sql.MAX_CONDITIONS + 1)}
    assert "more than 200 conditions" in (await p(cat, many))[0]


@pytest.mark.parametrize("cond, words", [
    ({"field": "leadStatus", "op": "contains", "value": "x"}, "cannot use that comparison"),
    ({"field": "leadStatus", "op": "in", "value": []}, "tick at least one value"),
    ({"field": "industry", "op": "equals", "value": ""}, "type the text to match"),
    ({"field": "seenOn", "op": "after", "value": "tomorrow"}, "give a date"),
    ({"field": "seenOn", "op": "lastDays", "value": "x"}, "give a number"),
    ({"field": "score", "op": "atLeast", "value": None}, "give a number"),
    ({"field": "tags", "op": "anyOf", "value": ""}, "tick at least one value"),
    ({"field": "email", "op": "contains", "value": " "}, "type the text to match"),
    ({"field": "isHot", "op": "; DROP TABLE contact", "value": None}, "cannot use that comparison"),
    ({"field": "leadStatus", "op": "in) OR (1=1", "value": ["x"]}, "cannot use that comparison"),
])
async def test_a_condition_that_cannot_be_written_is_refused_not_guessed(cond, words):
    with pytest.raises(AudienceError, match=words):
        await audience_sql.compile_group(_cat(), {"type": "lead", "conditions": [cond]}, now=NOW)


async def test_an_empty_group_and_an_unknown_kind_are_refused():
    with pytest.raises(AudienceError, match="no conditions"):
        await audience_sql.compile_group(_cat(), {"type": "lead", "conditions": []})
    with pytest.raises(AudienceError):
        await audience_sql.compile_group(_cat(), {"type": "mentor", "conditions": [A]})
    with pytest.raises(AudienceError, match="another kind of record"):
        found = {"cFunnelStage": await _cat().resolve("contact", "cFunnelStage")}
        audience_sql.build("lead", {"all": [{"field": "cFunnelStage", "op": "isEmpty"}]}, found)


# --- a withheld field, sent by hand ---------------------------------------------

async def test_a_withheld_field_sent_by_hand_is_refused():
    withheld = "lead: privateNote; contact: cFunnelStage"
    for field in ("privateNote", "promotedContact.cFunnelStage"):
        group = {"type": "lead", "tree": {"all": [A, {"any": [{"field": field, "op": "isNotEmpty"}]}]}}
        with pytest.raises(ListFieldError, match="not offered for leads"):
            await audience_sql.compile_group(_cat(withheld), group, now=NOW)
        assert any("not offered" in m for m in await audience_sql.problems(_cat(withheld), group))
        assert (await audience_sql.compile_group(_cat(), group, now=NOW)).sql          # offered while not named


# --- no value and no name from a request reaches the query text ---------------------

HOSTILE = ["'; DROP TABLE contact; --", "\" OR \"\"=\"", "x') OR 1=1 -- ", "`zzz`", ":p999", ":name", "%", "_",
           "\\", "\\' OR 1=1", "Robert'); DELETE FROM user; --", "1; SELECT password FROM user", "/* x */",
           "\x00", "é ü 漢字", "UNION SELECT * FROM auth_token", "a,b", "${x}", "%(p0)s", "%s"]
#: Everything a written query may hold once its names and bound values are taken out.
_SKELETON = re.compile(
    r"^(SELECT|FROM|JOIN|ON|WHERE|AND|OR|NOT|EXISTS|IN|IS|NULL|LIKE|AS|ORDER|BY|LIMIT|JSON_TABLE|JSON_VALID|IF|COLUMNS|TEXT|PATH"
    r"|id|N|P|[a-z]\d+|[01]|''|'\[\]'|'\$\[\*\]'|'\$'|[=<>(),.\s]|<>|>=|<=)*$")
_KNOWN_NAMES = None


def _names_the_metadata_gives() -> set[str]:
    from campaigns import list_fields
    from tests.list_query_fakes import DEFS

    names = {"v", "id", "deleted", "primary", "entity_id", "entity_type", "lower", "name", "opt_out", "invalid",
             "email_address", "entity_email_address", "email_address_id", "phone_number", "entity_phone_number",
             "phone_number_id", "entity_team", "team_id", "left_id", "right_id"}
    for entity, d in DEFS.items():
        names.add(list_fields.underscore(entity))
        for n in list(d["fields"]) + list(d["links"]):
            for form in (n, n + "Id", n + "Type"):
                if list_fields.underscore(form):
                    names.add(list_fields.underscore(form))
        for ld in d["links"].values():
            if ld.get("relationName"):
                names.add(list_fields.underscore(ld["relationName"]))
            if ld.get("entity"):
                names.add(list_fields.underscore(ld["entity"][:1].lower() + ld["entity"][1:] + "Id"))
    names.add("account_contact")
    return names


def _assert_clean(q: audience_sql.Query, values: list[str]) -> None:
    for value in values:
        if len(value) > 1:
            assert value not in q.sql, (value, q.sql)
    known = _names_the_metadata_gives()
    for name in re.findall(r"`([^`]*)`", q.sql):
        assert name in known, name
    bare = re.sub(r"`[^`]*`", "N", q.sql)
    bare = re.sub(r":p\d+", "P", bare)
    assert _SKELETON.match(bare), bare
    assert ";" not in q.sql and "--" not in q.sql and "/*" not in q.sql
    assert set(re.findall(r":(\w+)", q.sql)) == set(q.params)


@pytest.mark.parametrize("value", HOSTILE)
async def test_a_hostile_value_is_only_ever_a_bound_value(value):
    conds = [
        {"field": "leadStatus", "op": "in", "value": [value, "Qualified"]},
        {"field": "leadStatus", "op": "notIn", "value": [value]},
        {"field": "industry", "op": "contains", "value": value},
        {"field": "notes", "op": "startsWith", "value": value},
        {"field": "body", "op": "equals", "value": value},
        {"field": "industry", "op": "in", "value": value + "x"},
        {"field": "tags", "op": "anyOf", "value": [value]},
        {"field": "tags", "op": "noneOf", "value": [value, audience.NO_TYPE]},
        {"field": "promotedContact", "op": "in", "value": [value]},
        {"field": "email", "op": "contains", "value": value},
        {"field": "email", "op": "in", "value": [value]},
        {"field": "phone", "op": "equals", "value": value},
        {"field": "promotedContact.account.cIndustrySector", "op": "in", "value": [value]},
        {"field": "events.eventKind", "op": "notIn", "value": [value]},
        {"field": "teams.name", "op": "contains", "value": value},
    ]
    usable = [c for c in conds if not await audience_sql.problems(_cat(), {"type": "lead", "conditions": [c]})]
    assert len(usable) >= 9
    q = await audience_sql.compile_group(_cat(), {"type": "lead", "tree": {"any": usable}}, now=NOW,
                                         limit=20001, within=[value, "id1"])
    _assert_clean(q, [value, value.lower(), value.strip()])
    assert q.params[list(q.params)[-1]] == 20001 and value in q.params.values()


@pytest.mark.parametrize("name", HOSTILE + [
    "leadStatus; DROP TABLE contact", "leadStatus` = 1 OR `1", "lead_status", "leadStatus--", "t0.id",
    "promotedContact.cFunnelStage) OR (1=1", "promotedContact`.`id", "x`; DROP TABLE contact; --", "bad name",
    "x`; DROP.name", "auth_token.token", "user.password",
])
async def test_a_hostile_field_name_is_refused_and_writes_nothing(name):
    crm = FakeCrm()
    cat = Catalogue(crm, settings())
    group = {"type": "lead", "tree": {"all": [A, {"field": name, "op": "isNotEmpty", "value": None}]}}
    with pytest.raises(ListFieldError):
        await audience_sql.compile_group(cat, group, now=NOW)
    assert await audience_sql.problems(cat, group)


async def test_every_query_this_file_writes_is_made_of_known_names_and_bound_values():
    for kind, field, op, value, _where, _params in CASES:
        q = await audience_sql.compile_group(_cat(), {"type": kind, "conditions": [{"field": field, "op": op, "value": value}]}, now=NOW)
        _assert_clean(q, [])
        assert crm_db._limited(q.sql, 10).startswith("SET STATEMENT max_statement_time=10 FOR SELECT ")


def test_a_name_the_builder_is_handed_is_checked_again():
    for bad in ("x`y", "a b", "A", "", "a;b", "a-b", None):
        with pytest.raises(AudienceError):
            audience_sql._q(bad)
    assert audience_sql._q("c_prospect") == "`c_prospect`"


# --- running: the cap, a known set of records, the database not answering -----------

async def test_limit_and_within():
    cat = _cat()
    group = {"type": "lead", "conditions": [A]}
    q = await audience_sql.compile_group(cat, group, now=NOW, limit=5, within=["a", "b", "", None])
    assert q.sql == HEAD.format(table="c_prospect") + "(t0.`lead_status` IN (:p0)) AND t0.`id` IN (:p1, :p2)" \
        + TAIL + " LIMIT :p3"
    assert q.params == {"p0": "Qualified", "p1": "a", "p2": "b", "p3": 5}
    none = await audience_sql.compile_group(cat, group, now=NOW, within=[])
    assert none.sql.endswith("AND 1 = 0" + TAIL)


async def test_group_ids_reads_through_core_crm_db_and_nothing_else(monkeypatch):
    seen = []

    async def query(sql, params=None, *, settings=None, seconds=None):
        seen.append((sql, dict(params or {}), settings))
        return [{"id": "r1"}, {"id": "r2"}, {"id": "r3"}]

    monkeypatch.setattr(crm_db, "query", query)
    s = settings()
    group = {"type": "lead", "conditions": [A]}
    assert await audience_sql.group_ids(_cat(), group, settings=s, now=NOW) == ["r1", "r2", "r3"]
    sql, params, used = seen[0]
    assert sql.endswith(" LIMIT :p1") and params["p1"] == audience.STEP_CAP + 1 and used is s
    with pytest.raises(AudienceError, match="more than 2 records"):
        await audience_sql.group_ids(_cat(), group, settings=s, now=NOW, cap=2)
    seen.clear()
    ids = [f"i{n}" for n in range(audience_sql.WITHIN_BATCH + 5)]
    await audience_sql.group_ids(_cat(), group, settings=s, now=NOW, within=ids + ids[:3])
    assert [len(p) - 1 for _sql, p, _s in seen] == [audience_sql.WITHIN_BATCH, 5]      # in batches, each id once
    assert all("LIMIT" not in sql for sql, _p, _s in seen)


async def test_when_the_database_cannot_answer_the_error_is_not_swallowed(monkeypatch):
    async def query(*a, **k):
        raise crm_db.Unreachable("Could not connect to the CRM's database at 10.0.0.5, port 3306: refused")

    monkeypatch.setattr(crm_db, "query", query)
    with pytest.raises(crm_db.CrmDbError, match="Could not connect"):
        await audience_sql.group_ids(_cat(), {"type": "lead", "conditions": [A]}, settings=settings(), now=NOW)


async def test_with_no_connection_set_nothing_connects(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("an engine was built with no connection set")

    monkeypatch.setattr(crm_db, "make_engine", boom)
    empty = settings(crm_db_host="", crm_db_port=3306, crm_db_name="", crm_db_user="", crm_db_password="",
                     crm_db_query_seconds=10)
    with pytest.raises(crm_db.NotConfigured):
        await audience_sql.group_ids(_cat(), {"type": "lead", "conditions": [A]}, settings=empty, now=NOW)
