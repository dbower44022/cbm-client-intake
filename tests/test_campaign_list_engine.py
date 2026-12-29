"""Marketing lists run through the CRM's own database (#141, task 3, the
engine): ``campaigns/audience.py`` with ``campaigns/audience_sql.py`` behind
the switch "Campaign list query".

Plan: ``prds/141-list-contact-fields-plan.md`` ("The chosen design" §§ 5, 8
and 9; task 3's checks). The comparison report of 12-19-26
(``prds/141-comparison-report-2026-12-19.md``) names what the Association's
data could not prove; each of those is run here, end to end, against a real
SQL database:

* a record the CRM marks deleted (the record itself, a linked record, a row
  of a joining table, an email address);
* a field three links away;
* a field through a link to many records (a joining table, the key on the
  linked records, children of records of several types, the CRM's teams);
* a decimal number, a web address and formatted text.

THE DATABASE HERE
=================
The queries ``audience_sql`` writes are run on an in-memory SQLite database
built from the same CRM description the field catalogue reads
(``tests/list_query_fakes.py``), in place of ``core.crm_db.query``. SQLite
reads backticked names, ``:name`` values, EXISTS, LIKE and LIMIT as MariaDB
does. It has no JSON_TABLE: ``_to_sqlite`` rewrites that one MariaDB form,
the opening of a multiple-choice field into rows, into SQLite's own
``json_each``, and nothing else. What this proves is the engine's logic and
the query's meaning on real rows; that MariaDB reads the same text the same
way was proven on the Association's database at task 2 (352 groups, no
difference).
"""

from __future__ import annotations

import asyncio
import copy
import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import pytest

from campaigns import audience
from campaigns.list_fields import underscore
from core import crm_db
from core.config import Settings
from tests.list_query_fakes import DEFS, FakeCrm as MetadataCrm
from tests.test_campaign_lists import FakeListStore

NOW = datetime(2026, 12, 19, 12, 0, 0, tzinfo=timezone.utc)


def run(coro):
    return asyncio.run(coro)


# --- the CRM: its description, and records for the names a page shows -------------------

def _defs() -> dict[str, Any]:
    defs = copy.deepcopy(DEFS)
    # Types the Association's data could not try (the report): a decimal
    # number beside the web address and formatted text the fake already has.
    defs["CProspect"]["fields"]["budget"] = {"type": "decimal"}
    return defs


class EngineCrm(MetadataCrm):
    """The CRM's description (``list_query_fakes``) and a few records, read
    by id or name as the API does. It never selects members: in this file
    that is the database's job, and a CRM search by condition is a failure."""

    def __init__(self):
        super().__init__(_defs())
        self.rows: dict[str, dict[str, dict[str, Any]]] = {}
        self.searched: list[tuple[str, Any]] = []

    def add(self, entity: str, row: dict[str, Any]) -> None:
        self.rows.setdefault(entity, {})[row["id"]] = dict(row)

    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0, order_by=None, order=None):
        rows = list(self.rows.get(entity, {}).values())
        for clause in where or []:
            if clause.get("type") == "in" and clause.get("attribute") == "id":
                rows = [r for r in rows if r["id"] in clause["value"]]
            else:
                self.searched.append((entity, clause))
        return {"total": len(rows), "list": rows[offset: offset + max_size]}


# --- the CRM's database --------------------------------------------------------------------

#: The tables a link to many records reads that are not a record's own.
JOINS = {
    "c_prospect_c_event": ("c_prospect_id", "c_event_id"),
    "c_engagement_contact": ("c_engagement_id", "contact_id"),
    "account_contact": ("account_id", "contact_id"),
    "entity_team": ("entity_id", "entity_type", "team_id"),
    "c_contact_contact": ("left_id", "right_id"),
}

_JSON_TABLE = re.compile(
    r"JSON_TABLE\(IF\(JSON_VALID\((?P<c>[^()]+)\), (?P=c), '\[\]'\), '\$\[\*\]' "
    r"COLUMNS \(`v` TEXT PATH '\$'\)\) (?P<j>j\d+) WHERE (?P=j)\.`v` (?P<op>=|LIKE)")


def _to_sqlite(sql: str) -> str:
    """MariaDB's JSON_TABLE as SQLite's json_each; nothing else changes."""
    out = _JSON_TABLE.sub(lambda m: (f"json_each(CASE WHEN json_valid({m['c']}) THEN {m['c']} ELSE '[]' END) "
                                     f"{m['j']} WHERE {m['j']}.value {m['op']}"), sql)
    assert "JSON_TABLE" not in out, sql
    return out


def _stamp(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _date_format(value: Optional[str], pattern: str) -> Optional[str]:
    assert pattern == "%b %e, %Y", pattern
    return None if value is None else f"{_stamp(value):%b} {_stamp(value).day}, {_stamp(value).year}"


def _add_time(value: Optional[str], off: str) -> Optional[str]:
    if value is None:
        return None
    hours, minutes, _seconds = (int(x) for x in off.lstrip("-").split(":"))
    step = timedelta(hours=hours, minutes=minutes) * (-1 if off.startswith("-") else 1)
    return (_stamp(value) + step).strftime("%Y-%m-%d %H:%M:%S")


class Db:
    """The CRM's database, in memory, laid out by EspoCRM's naming rule."""

    def __init__(self, defs: dict[str, Any]):
        self.defs = defs
        self.sql = sqlite3.connect(":memory:", check_same_thread=False)
        # Two of MariaDB's functions, as a list's columns use them (task 5).
        self.sql.create_function("DATE_FORMAT", 2, _date_format)
        self.sql.create_function("ADDTIME", 2, _add_time)
        self.queries: list[str] = []
        self.fail: Optional[Exception] = None
        for entity, d in defs.items():
            cols = {"id": "TEXT PRIMARY KEY", "deleted": "INTEGER DEFAULT 0"}
            for name, f in (d.get("fields") or {}).items():
                col = self._column(entity, name)
                if col:
                    numeric = f.get("type") in ("int", "float", "decimal", "currency", "bool", "autoincrement")
                    cols[col] = "NUMERIC" if numeric else "TEXT"
            if entity == "CTouch":
                cols.update(parent_id="TEXT", parent_type="TEXT")
            self._create(underscore(entity), cols)
        for table, keys in JOINS.items():
            self._create(table, {**{k: "TEXT" for k in keys}, "deleted": "INTEGER DEFAULT 0"})
        self._create("email_address", {"id": "TEXT", "name": "TEXT", "lower": "TEXT", "opt_out": "INTEGER DEFAULT 0",
                                       "invalid": "INTEGER DEFAULT 0", "deleted": "INTEGER DEFAULT 0"})
        self._create("entity_email_address", {"entity_id": "TEXT", "entity_type": "TEXT", "email_address_id": "TEXT",
                                              "primary": "INTEGER DEFAULT 0", "deleted": "INTEGER DEFAULT 0"})
        self._create("phone_number", {"id": "TEXT", "name": "TEXT", "opt_out": "INTEGER DEFAULT 0",
                                      "invalid": "INTEGER DEFAULT 0", "deleted": "INTEGER DEFAULT 0"})
        self._create("entity_phone_number", {"entity_id": "TEXT", "entity_type": "TEXT", "phone_number_id": "TEXT",
                                             "primary": "INTEGER DEFAULT 0", "deleted": "INTEGER DEFAULT 0"})

    def _create(self, table: str, cols: dict[str, str]) -> None:
        body = ", ".join(f"`{c}` {t}" for c, t in cols.items())
        self.sql.execute(f"CREATE TABLE `{table}` ({body})")

    def _column(self, entity: str, name: str) -> Optional[str]:
        f = (self.defs[entity].get("fields") or {}).get(name)
        col = underscore(name)
        if not f or not col:
            return None
        return col + "_id" if f.get("type") == "link" else col

    def row(self, table: str, **cols: Any) -> None:
        names = ", ".join(f"`{c}`" for c in cols)
        marks = ", ".join(f":{c}" for c in cols)
        self.sql.execute(f"INSERT INTO `{table}` ({names}) VALUES ({marks})",
                         {c: (json.dumps(v) if isinstance(v, list) else int(v) if isinstance(v, bool) else v)
                          for c, v in cols.items()})

    def record(self, entity: str, rid: str, *, deleted: bool = False, **fields: Any) -> None:
        cols: dict[str, Any] = {"id": rid, "deleted": deleted}
        for name, value in fields.items():
            col = self._column(entity, name) or name
            cols[col] = value
        self.row(underscore(entity), **cols)

    def email(self, entity: str, rid: str, address: str, *, primary: bool = True, opt_out: bool = False,
              deleted: bool = False) -> None:
        aid = f"ea-{rid}-{address}"
        self.row("email_address", id=aid, name=address, lower=address.lower(), opt_out=opt_out, deleted=deleted)
        self.row("entity_email_address", entity_id=rid, entity_type=entity, email_address_id=aid, primary=primary)

    async def query(self, sql: str, params=None, *, settings=None, seconds=None) -> list[dict[str, Any]]:
        if self.fail is not None:
            raise self.fail
        assert re.match(r"\s*SELECT\b", sql)
        self.queries.append(sql)
        cur = self.sql.execute(_to_sqlite(sql), dict(params or {}))
        names = [d[0] for d in cur.description]
        return [dict(zip(names, r)) for r in cur.fetchall()]


# --- the world ---------------------------------------------------------------------------------

DB_SETTINGS = dict(crm_db_host="10.10.0.5", crm_db_name="espocrm", crm_db_user="lists_reader",
                   crm_db_password="not-a-real-password")


def on(**more: Any) -> Settings:
    return Settings(campaign_lists=True, campaign_list_screens=True, campaign_list_query=True,
                    **DB_SETTINGS, **more)


class World:
    def __init__(self, monkeypatch):
        self.crm = EngineCrm()
        self.db = Db(self.crm.defs)
        monkeypatch.setattr(crm_db, "query", self.db.query)

    def put(self, entity: str, rid: str, name: str = "", *, deleted: bool = False, **fields: Any) -> str:
        self.db.record(entity, rid, deleted=deleted, **({"name": name} if name else {}), **fields)
        if not deleted:
            self.crm.add(entity, {"id": rid, "name": name or rid, "businessName": name or rid})
        return rid


@pytest.fixture
def w(monkeypatch):
    return World(monkeypatch)


def cat_on(w: World, settings: Optional[Settings] = None):
    return run(audience.catalogue(w.crm, settings or on()))


def recipe(include=(), exclude=()):
    return audience.normalise_recipe({"include": list(include), "exclude": list(exclude)})


def group(kind: str, *conds, tree=None) -> dict[str, Any]:
    g: dict[str, Any] = {"kind": "match", "type": kind,
                         "conditions": [{"field": t[0], "op": t[1], "value": t[2] if len(t) > 2 else None}
                                        for t in conds]}
    if tree is not None:
        g["tree"] = tree
    return g


def c(field: str, op: str, value: Any = None) -> dict[str, Any]:
    return {"field": field, "op": op, "value": value}


def checked(w: World, r: dict[str, Any], settings: Optional[Settings] = None) -> list[dict[str, Any]]:
    """``check_recipe`` as every caller runs it: the recipe's fields made
    ready first (``audience.ready``)."""
    cat = cat_on(w, settings)
    run(audience.ready(cat, r))
    return audience.check_recipe(r, cat)


def members(w: World, r: dict[str, Any], settings: Optional[Settings] = None) -> set[str]:
    return set(run(audience.run_recipe(w.crm, r, cat_on(w, settings), now=NOW))["keys"])


# --- the switch (§ 8) ---------------------------------------------------------------------------

def test_the_database_is_read_only_with_the_switch_the_screens_and_the_connection():
    assert audience.direct_reads(on())
    assert not audience.direct_reads(None)
    assert not audience.direct_reads(Settings(campaign_lists=True, campaign_list_screens=True, **DB_SETTINGS))
    assert not audience.direct_reads(Settings(campaign_lists=True, campaign_list_query=True, **DB_SETTINGS))
    for empty in ("crm_db_host", "crm_db_name", "crm_db_user", "crm_db_password"):
        assert not audience.direct_reads(Settings(campaign_lists=True, campaign_list_screens=True,
                                                  campaign_list_query=True, **{**DB_SETTINGS, empty: ""}))
    assert Settings().campaign_list_query is False            # off by default


def test_with_the_switch_off_a_list_runs_as_today_and_the_database_is_never_asked(w):
    w.put("CProspect", "L1", "Acme", leadStatus="Qualified")
    off = Settings(campaign_lists=True, campaign_list_screens=True, **DB_SETTINGS)
    cat = run(audience.catalogue(w.crm, off))
    assert not audience.is_direct(cat) and type(cat) is dict
    run(audience.run_recipe(w.crm, recipe(include=[group("lead", ("leadStatus", "in", ["Qualified"]))]), cat))
    assert w.db.queries == []
    assert any(e == "CProspect" for e, _ in w.crm.searched)    # today's engine searched the CRM


def test_with_the_switch_off_a_nested_group_is_refused_in_words_never_run(w):
    nested = recipe(include=[group("lead", tree={"any": [c("leadStatus", "in", ["Qualified"]),
                                                         c("industry", "contains", "bake")]})])
    off = Settings(campaign_lists=True, **DB_SETTINGS)
    cat = run(audience.catalogue(w.crm, off))
    problems = audience.check_recipe(nested, cat)
    assert [p["message"] for p in problems] == ["Include group 1: " + audience.NESTED_OFF]
    assert "Campaign list query" in audience.NESTED_OFF and "System Settings" in audience.NESTED_OFF
    with pytest.raises(audience.AudienceError, match="all of"):
        run(audience.run_recipe(w.crm, nested, cat))
    with pytest.raises(audience.AudienceError, match="Campaign list query"):
        run(audience.match_keys(w.crm, nested["include"][0], cat))
    assert w.db.queries == [] and w.crm.searched == []


def test_a_forced_catalogue_ignores_the_switch(w):
    assert not audience.is_direct(run(audience.catalogue(w.crm, on(), direct=False)))
    assert audience.is_direct(run(audience.catalogue(w.crm, Settings(), direct=True)))


# --- the tree (LF9): a saved flat group opens as one "all of" ------------------------------------

def test_a_flat_group_and_its_tree_are_stored_the_same_and_select_the_same(w):
    for rid, status, ind in (("L1", "Qualified", "bakery"), ("L2", "Qualified", "garage"),
                             ("L3", "Unqualified", "bakery")):
        w.put("CProspect", rid, rid, leadStatus=status, industry=ind)
    flat = group("lead", ("leadStatus", "in", ["Qualified"]), ("industry", "contains", "bake"))
    as_tree = group("lead", tree={"all": [c("leadStatus", "in", ["Qualified"]), c("industry", "contains", "bake")]})
    one_inside_another = group("lead", tree={"all": [{"all": [c("leadStatus", "in", ["Qualified"])]},
                                                     {"any": [c("industry", "contains", "bake")]}]})
    assert recipe(include=[flat]) == recipe(include=[as_tree]) == recipe(include=[one_inside_another])
    assert "tree" not in recipe(include=[as_tree])["include"][0]
    assert members(w, recipe(include=[flat])) == {"lead:L1"}
    # today's flat list of conditions, saved before the tree existed, reads as before
    assert audience.normalise_recipe(recipe(include=[flat])) == recipe(include=[flat])


def test_all_of_and_any_of_nest_three_levels(w):
    old = (NOW - timedelta(days=400)).strftime("%Y-%m-%d %H:%M:%S")
    new = (NOW - timedelta(days=10)).strftime("%Y-%m-%d %H:%M:%S")
    rows = {
        "A": dict(leadStatus="Qualified", industry="bakery", mailingAddressCity="Parma", createdAt=new),
        "B": dict(leadStatus="Qualified", industry="garage", mailingAddressCity="Akron", createdAt=old, score=7,
                  website="https://b.example"),
        "C": dict(leadStatus="Qualified", industry="garage", mailingAddressCity="Akron", createdAt=old, score=7,
                  website="https://c.example"),
        "D": dict(leadStatus="Qualified", industry="garage", mailingAddressCity="Parma", createdAt=new),
        "E": dict(leadStatus="Unqualified", industry="bakery", mailingAddressCity="Akron", createdAt=new),
    }
    for rid, f in rows.items():
        w.put("CProspect", rid, rid, **f)
    # Qualified AND (bakery OR Akron) AND (arrived in 90 days OR (score >= 5 AND web address holds "b."))
    tree = {"all": [
        c("leadStatus", "in", ["Qualified"]),
        {"any": [c("industry", "contains", "bake"), c("mailingAddressCity", "equals", "Akron")]},
        {"any": [c("createdAt", "lastDays", 90),
                 {"all": [c("score", "atLeast", 5), c("website", "contains", "b.")]}]},
    ]}
    g = group("lead", tree=tree)
    r = recipe(include=[g])
    assert r["include"][0]["tree"] == tree
    assert members(w, r) == {"lead:A", "lead:B"}
    words = audience.describe_group(r["include"][0], cat_on(w))
    assert words.startswith("Leads where Lead status is one of Qualified and (")
    assert " or (" in words and words.count("(") == words.count(")")


def test_a_leave_out_group_nests_too_and_tests_only_what_was_included(w):
    for rid, city in (("A", "Akron"), ("B", "Parma"), ("C", "Kent")):
        w.put("CProspect", rid, rid, leadStatus="Qualified", mailingAddressCity=city)
    r = recipe(include=[group("lead", ("leadStatus", "in", ["Qualified"]))],
               exclude=[group("lead", tree={"any": [c("mailingAddressCity", "equals", "Akron"),
                                                    c("mailingAddressCity", "equals", "Kent")]})])
    result = run(audience.run_recipe(w.crm, r, cat_on(w), now=NOW))
    assert set(result["keys"]) == {"lead:B"} and result["leftOut"] == 2
    assert "IN (:" in w.db.queries[-1]                     # the Leave out read only the included ids


def test_a_contacts_include_must_name_types_for_the_whole_group():
    def named(tree):
        return audience.names_contact_types(audience.normalise_group(group("contact", tree=tree)))
    ct = c("cContactType", "anyOf", ["Client"])
    other = c("cMarketingOptIn", "isTrue")
    assert named({"all": [ct, other]})
    assert named({"all": [other, {"any": [ct, c("cContactType", "anyOf", ["Mentor"])]}]})
    assert not named({"any": [ct, other]})                   # the other side reaches every type
    assert not named({"all": [other, {"any": [ct, other]}]})


def test_a_tree_too_deep_is_refused_at_save_not_cut_short():
    from campaigns.audience_sql import MAX_DEPTH
    node: dict[str, Any] = {"all": [c("leadStatus", "in", ["Qualified"])]}
    for i in range(MAX_DEPTH + 1):
        node = {"any" if i % 2 else "all": [c("industry", "contains", str(i)), node]}
    assert audience.too_deep({"include": [{"kind": "match", "type": "lead", "tree": node}]})
    assert not audience.too_deep({"include": [{"kind": "match", "type": "lead",
                                               "tree": {"all": [{"any": [c("a", "isEmpty")]}]}}]})


# --- any offered field; a withheld one is refused -----------------------------------------------

def test_any_offered_field_can_be_a_condition_with_the_switch_on(w):
    w.put("CProspect", "L1", "One", body="<p>Fresh <b>bread</b></p>", budget="12.50")
    w.put("CProspect", "L2", "Two", body="<p>Tyres</p>", budget="3.25")
    cat = cat_on(w)
    assert "body" not in {f["field"] for f in cat["lead"]["fields"]}       # not curated…
    r = recipe(include=[group("lead", ("body", "contains", "bread"))])
    assert members(w, r) == {"lead:L1"}                                     # …and still offered
    assert checked(w, r) == []
    # Formatted text, a decimal number, a web address (the report: not tried live)
    assert members(w, recipe(include=[group("lead", ("budget", "atLeast", 10))])) == {"lead:L1"}
    assert members(w, recipe(include=[group("lead", ("budget", "atMost", 10))])) == {"lead:L2"}


def test_a_web_address_and_a_decimal_number_and_formatted_text(w):
    w.put("CProspect", "L1", "One", website="https://bakery.example/menu", budget="0.5", body="<p>A</p>")
    w.put("CProspect", "L2", "Two", website="", budget=None, body=None)
    assert members(w, recipe(include=[group("lead", ("website", "startsWith", "https://bakery"))])) == {"lead:L1"}
    assert members(w, recipe(include=[group("lead", ("website", "isEmpty"))])) == {"lead:L2"}
    assert members(w, recipe(include=[group("lead", ("budget", "isNotEmpty"))])) == {"lead:L1"}
    assert members(w, recipe(include=[group("lead", ("budget", "isEmpty"))])) == {"lead:L2"}
    assert members(w, recipe(include=[group("lead", ("body", "isEmpty"))])) == {"lead:L2"}


def test_a_withheld_field_sent_by_hand_is_refused_in_words(w):
    w.put("CProspect", "L1", "One", privateNote="secret")
    withheld = on(campaign_list_withheld_fields="lead: privateNote")
    r = recipe(include=[group("lead", ("privateNote", "contains", "secret"))])
    problems = audience.check_recipe(r, run(audience.catalogue(w.crm, withheld)))
    assert problems and "no longer offered" in problems[0]["message"]
    with pytest.raises(audience.AudienceError, match="no longer offered"):
        run(audience.run_recipe(w.crm, r, run(audience.catalogue(w.crm, withheld)), now=NOW))
    assert w.db.queries == []
    assert members(w, r) == {"lead:L1"}                                    # not withheld: offered


def test_a_curated_field_the_engine_withholds_leaves_the_page_catalogue(w):
    cat = run(audience.catalogue(w.crm, on(campaign_list_withheld_fields="lead: leadStatus")))
    assert "leadStatus" not in {f["field"] for f in cat["lead"]["fields"]}
    assert "leadStatus" in cat["lead"]["missing"]


# --- a deleted record (the report: not tried live) -------------------------------------------------

def test_a_deleted_record_is_never_a_member(w):
    w.put("CProspect", "L1", "Live", leadStatus="Qualified")
    w.put("CProspect", "L2", "Gone", leadStatus="Qualified", deleted=True)
    assert members(w, recipe(include=[group("lead", ("leadStatus", "in", ["Qualified"]))])) == {"lead:L1"}


def test_a_deleted_linked_record_joining_row_or_address_never_makes_a_match(w):
    w.put("Contact", "C1", "Pat", cFunnelStage="Engaged")
    w.put("Contact", "C2", "Gone", cFunnelStage="Engaged", deleted=True)
    w.put("Contact", "C3", "Unlinked", cFunnelStage="Engaged")
    w.put("CProspect", "L1", "Linked to a live contact", promotedContact="C1")
    w.put("CProspect", "L2", "Linked to a deleted contact", promotedContact="C2")
    assert members(w, recipe(include=[group("lead", ("promotedContact.cFunnelStage", "in", ["Engaged"]))])) \
        == {"lead:L1"}
    # a joining table's row marked deleted
    w.put("CEngagement", "E1", "Live link")
    w.put("CEngagement", "E2", "Deleted link")
    w.db.row("c_engagement_contact", c_engagement_id="E1", contact_id="C1")
    w.db.row("c_engagement_contact", c_engagement_id="E2", contact_id="C3", deleted=True)
    assert members(w, recipe(include=[group("client", ("engagementContacts.cFunnelStage", "in", ["Engaged"]))])) \
        == {"client:E1"}
    # an email address marked deleted, and a deleted row joining one
    w.put("CProspect", "L3", "Live address")
    w.put("CProspect", "L4", "Deleted address")
    w.db.email("CProspect", "L3", "pat@bakery.example")
    w.db.email("CProspect", "L4", "sam@bakery.example", deleted=True)
    assert members(w, recipe(include=[group("lead", ("email", "contains", "bakery"))])) == {"lead:L3"}


# --- fields three links away; links to many records (the report: not tried live) ---------------

def test_a_field_three_links_away(w):
    w.put("User", "U1", userName="pat")
    w.put("User", "U2", userName="sam")
    w.put("Account", "A1", "Acme", cClientProfile="P1", createdBy="U1")
    w.put("Account", "A2", "Bolt", cClientProfile="P2", createdBy="U2")
    w.put("CClientProfile", "P1", "Acme profile")
    w.put("CClientProfile", "P2", "Bolt profile")
    w.put("CEngagement", "E1", "Acme engagement", engagementClient="P1")
    w.put("CEngagement", "E2", "Bolt engagement", engagementClient="P2")
    r = recipe(include=[group("client", ("engagementClient.linkedCompany.createdBy.userName", "equals", "pat"))])
    assert members(w, r) == {"client:E1"}
    # three links, the last to many records
    w.put("Contact", "C1", "Ann", firstName="Ann")
    w.db.row("account_contact", account_id="A2", contact_id="C1")
    r = recipe(include=[group("client", ("engagementClient.linkedCompany.contacts.firstName", "equals", "Ann"))])
    assert members(w, r) == {"client:E2"}


def test_links_to_many_records_mean_at_least_one_linked_record_matches(w):
    for rid in ("L1", "L2", "L3"):
        w.put("CProspect", rid, rid)
    # a joining table named by the link
    w.put("CEvent", "V1", "Spring webinar", eventKind="Webinar")
    w.put("CEvent", "V2", "Workshop", eventKind="Workshop")
    w.db.row("c_prospect_c_event", c_prospect_id="L1", c_event_id="V1")
    w.db.row("c_prospect_c_event", c_prospect_id="L2", c_event_id="V2")
    w.db.row("c_prospect_c_event", c_prospect_id="L3", c_event_id="V2")
    w.db.row("c_prospect_c_event", c_prospect_id="L3", c_event_id="V1")
    assert members(w, recipe(include=[group("lead", ("events.eventKind", "in", ["Webinar"]))])) \
        == {"lead:L1", "lead:L3"}
    # the key on the linked records, and children of records of several types
    w.put("CTouch", "T1", "Call one", kind="Call", prospect="L2")
    w.db.row("c_touch", id="T2", name="Email to L3", kind="Email", parent_id="L3", parent_type="CProspect")
    w.db.row("c_touch", id="T3", name="Call to someone else", kind="Call", parent_id="L1", parent_type="Contact")
    assert members(w, recipe(include=[group("lead", ("touches.kind", "in", ["Call"]))])) == {"lead:L2"}
    assert members(w, recipe(include=[group("lead", ("cTouchesChildren.kind", "in", ["Email", "Call"]))])) \
        == {"lead:L3"}
    # the CRM's own teams
    w.put("Team", "TM1", "North")
    w.db.row("entity_team", entity_id="L2", entity_type="CProspect", team_id="TM1")
    w.db.row("entity_team", entity_id="L3", entity_type="Contact", team_id="TM1")   # another record type
    assert members(w, recipe(include=[group("lead", ("teams.name", "equals", "North"))])) == {"lead:L2"}


def test_a_contacts_include_with_the_contact_type_runs_through_the_database(w):
    w.put("Contact", "C1", "Pat", cContactType=["Client"], cMarketingOptIn=True)
    w.put("Contact", "C2", "Sam", cContactType=["Mentor"], cMarketingOptIn=True)
    w.put("Contact", "C3", "Una", cContactType=[], cMarketingOptIn=True)
    r = recipe(include=[group("contact", tree={"all": [c("cMarketingOptIn", "isTrue"), {"any": [
        c("cContactType", "anyOf", ["Client"]), c("cContactType", "anyOf", [audience.NO_TYPE])]}]})])
    assert checked(w, r) == []
    assert members(w, r) == {"contact:C1", "contact:C3"}


# --- the database unreachable with the switch on: said, not run, no fallback ------------------

def test_when_the_database_does_not_answer_the_list_says_so_and_is_not_run(w):
    w.put("CProspect", "L1", "One", leadStatus="Qualified")
    w.db.fail = crm_db.Unreachable("Could not connect to the CRM's database at 10.10.0.5, port 3306: refused")
    r = recipe(include=[group("lead", ("leadStatus", "in", ["Qualified"]))])
    with pytest.raises(audience.ListUnavailable) as caught:
        run(audience.run_recipe(w.crm, r, cat_on(w), now=NOW))
    words = str(caught.value)
    assert words.startswith("The list was not run: it is read from the CRM's database, which did not answer.")
    assert "Could not connect" in words and "not-a-real-password" not in words
    assert w.crm.searched == []                               # never fell back to the CRM


def test_a_campaign_build_stops_with_the_same_words(w):
    w.put("CProspect", "L1", "One", leadStatus="Qualified")
    store = FakeListStore()
    row = run(store.create_list(name="Qualified", notes="", kind="dynamic", actor="M",
                                recipe=recipe(include=[group("lead", ("leadStatus", "in", ["Qualified"]))])))
    run(store.set_campaign_audience("camp1", row["id"], include_every_contact=False, actor="M"))
    w.db.fail = crm_db.TimedOut("The query ran longer than 10 seconds, so the CRM's database stopped it.")
    with pytest.raises(audience.ListUnavailable) as built:
        run(audience.audience_for_build(w.crm, store, on(), {"id": "camp1", "campaignKind": "Postcard"}))
    with pytest.raises(audience.ListUnavailable) as listed:
        run(audience.run_recipe(w.crm, audience.normalise_recipe(row["recipe"]), cat_on(w), now=NOW))
    assert str(built.value) == str(listed.value)
    assert "ran longer than 10 seconds" in str(built.value)


def test_the_send_time_checks_are_untouched(w, monkeypatch):
    """Who receives a campaign is decided by ``resolve_targets`` exactly as
    before: the database engine only hands it the members."""
    w.put("CProspect", "L1", "One", leadStatus="Qualified")
    w.put("CProspect", "L2", "Two", leadStatus="Qualified")
    seen: list[tuple] = []

    async def resolve(client, kind, keys, *, every_contact=False):
        seen.append((kind, sorted(keys), every_contact))
        return {"targets": [], "skipped": []}

    monkeypatch.setattr(audience, "resolve_targets", resolve)
    store = FakeListStore()
    row = run(store.create_list(name="Q", notes="", kind="dynamic", actor="M",
                                recipe=recipe(include=[group("lead", ("leadStatus", "in", ["Qualified"]))])))
    run(store.set_campaign_audience("camp1", row["id"], include_every_contact=True, actor="M"))
    chosen = run(audience.audience_for_build(w.crm, store, on(), {"id": "camp1", "campaignKind": "Email"}))
    assert seen == [("Email", ["lead:L1", "lead:L2"], True)] and chosen["members"] == 2


# --- the sentences ---------------------------------------------------------------------------------

def test_a_link_condition_names_its_records_in_the_sentence(w):
    w.put("Contact", "C1", "Pat Doe")
    r = recipe(include=[group("lead", ("promotedContact", "in", ["C1"]))])
    cat = cat_on(w)
    run(audience.ready(cat, r))
    assert audience.describe_group(r["include"][0], cat) == "Leads where Promoted contact is one of Pat Doe."


# --- the routes -----------------------------------------------------------------------------------

API = "/campaigns/api"


@pytest.fixture
def app(w, monkeypatch):
    from tests.test_campaigns import MARKETING, build

    env = {"CAMPAIGN_LISTS": "true", "CAMPAIGN_LIST_SCREENS": "true", "CAMPAIGN_LIST_QUERY": "true",
           "CRM_DB_HOST": DB_SETTINGS["crm_db_host"], "CRM_DB_NAME": DB_SETTINGS["crm_db_name"],
           "CRM_DB_USER": DB_SETTINGS["crm_db_user"], "CRM_DB_PASSWORD": DB_SETTINGS["crm_db_password"]}
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    store = FakeListStore()
    client = build(monkeypatch, user=MARKETING, crm=w.crm, store=store)
    import campaigns.lists_router as lists_mod

    monkeypatch.setattr(lists_mod, "_api_client", lambda settings, request: w.crm)

    async def _no_log(*a, **kw):
        return None
    monkeypatch.setattr(lists_mod, "record_action", _no_log)
    return {"client": client, "store": store}


def _switch(monkeypatch, value: str) -> None:
    from core.config import get_settings

    monkeypatch.setenv("CAMPAIGN_LIST_QUERY", value)
    get_settings.cache_clear()


NESTED = {"include": [{"kind": "match", "type": "lead", "tree": {"all": [
    c("leadStatus", "in", ["Qualified"]),
    {"any": [c("industry", "contains", "bake"), c("mailingAddressCity", "equals", "Akron")]}]}}], "exclude": []}


def test_the_catalogue_says_which_engine_and_offers_every_field(w, app):
    body = app["client"].get(f"{API}/lists/catalogue").json()
    assert body["engine"] == "database"
    lead = body["fieldCatalogue"]["records"]["CProspect"]
    assert {"body", "budget", "website"} <= {f["field"] for f in lead["fields"]}
    assert "lead" in body["types"]                       # today's panel still has its catalogue


def test_a_nested_list_saves_reads_and_runs_through_the_api(w, app):
    for rid, f in {"A": dict(leadStatus="Qualified", industry="bakery"),
                   "B": dict(leadStatus="Qualified", industry="garage", mailingAddressCity="Akron"),
                   "C": dict(leadStatus="Qualified", industry="garage", mailingAddressCity="Parma")}.items():
        w.put("CProspect", rid, rid, **f)
    c_ = app["client"]
    made = c_.post(f"{API}/lists", json={"name": "Bakers or Akron", "kind": "dynamic", "recipe": NESTED})
    assert made.status_code == 200, made.text
    lid = made.json()["list"]["id"]
    assert made.json()["list"]["recipe"]["include"][0]["tree"]["all"][1]["any"]
    got = c_.get(f"{API}/lists/{lid}").json()
    assert got["problems"] == []
    assert got["sentences"]["include"] == [
        "Leads where Lead status is one of Qualified and (Industry contains bake or City is exactly Akron)."]
    ran = c_.post(f"{API}/lists/{lid}/run")
    assert ran.status_code == 200, ran.text
    assert ran.json()["run"]["total"] == 2
    assert {k for (l, k) in app["store"].members if l == lid} == {"lead:A", "lead:B"}


def test_an_unreachable_database_is_a_503_in_words_and_the_last_run_stays(w, app):
    w.put("CProspect", "A", "A", leadStatus="Qualified", industry="bakery")
    c_ = app["client"]
    lid = c_.post(f"{API}/lists", json={"name": "N", "kind": "dynamic", "recipe": NESTED}).json()["list"]["id"]
    assert c_.post(f"{API}/lists/{lid}/run").status_code == 200
    before = dict(app["store"].members)
    w.db.fail = crm_db.Unreachable("Could not connect to the CRM's database at 10.10.0.5, port 3306: timed out")
    for path in (f"/lists/{lid}/run", f"/lists/{lid}/refresh"):
        resp = c_.post(API + path)
        assert resp.status_code == 503, path
        assert resp.json()["detail"].startswith("The list was not run: it is read from the CRM's database")
    resp = c_.post(f"{API}/lists/preview", json={"recipe": NESTED})
    assert resp.status_code == 503
    assert app["store"].members == before


def test_with_the_switch_off_a_new_nested_list_is_refused_and_a_saved_one_keeps(w, app, monkeypatch):
    c_ = app["client"]
    lid = c_.post(f"{API}/lists", json={"name": "Kept", "kind": "dynamic", "recipe": NESTED}).json()["list"]["id"]
    _switch(monkeypatch, "false")
    resp = c_.post(f"{API}/lists", json={"name": "New", "kind": "dynamic", "recipe": NESTED})
    assert resp.status_code == 400 and "Campaign list query" in resp.json()["detail"]
    renamed = c_.put(f"{API}/lists/{lid}", json={"name": "Kept, renamed", "kind": "dynamic", "recipe": NESTED})
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["list"]["recipe"]["include"][0]["tree"]       # kept, not flattened
    changed = dict(NESTED, include=[dict(NESTED["include"][0], tree={"any": NESTED["include"][0]["tree"]["all"]})])
    resp = c_.put(f"{API}/lists/{lid}", json={"name": "Kept", "kind": "dynamic", "recipe": changed})
    assert resp.status_code == 400
    got = c_.get(f"{API}/lists/{lid}").json()
    assert got["problems"][0]["message"] == "Include group 1: " + audience.NESTED_OFF
    resp = c_.post(f"{API}/lists/{lid}/run")
    assert resp.status_code == 400 and "Campaign list query" in resp.json()["detail"]
    assert w.db.queries == []
    assert c_.get(f"{API}/lists/catalogue").json()["engine"] == "crm"


def test_a_too_deep_tree_is_refused_at_save(w, app):
    from campaigns.audience_sql import MAX_DEPTH
    node: dict[str, Any] = c("leadStatus", "in", ["Qualified"])
    for i in range(MAX_DEPTH + 1):
        node = {"any" if i % 2 else "all": [c("industry", "contains", str(i)), node]}
    resp = app["client"].post(f"{API}/lists", json={"name": "Deep", "kind": "dynamic", "recipe": {
        "include": [{"kind": "match", "type": "lead", "tree": node}], "exclude": []}})
    assert resp.status_code == 400 and f"at most {MAX_DEPTH} deep" in resp.json()["detail"]
