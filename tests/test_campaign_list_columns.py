"""A list's own columns (#141, task 5; rulings LF1, LF7, LF8 and LF10).

Plan: ``prds/141-list-contact-fields-plan.md`` ("The chosen design" §§ 6 to 8,
and task 5's checks). Everything runs through the API over the in-memory
database of ``tests/test_campaign_list_engine.py``; the members page's own
rules run under node.
"""

from __future__ import annotations

import csv
import importlib.util
import io
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from campaigns import audience_sql, list_fields
from core import crm_db
from tests.test_campaign_list_engine import API, _switch, app, w  # noqa: F401 — fixtures

ROOT = Path(__file__).resolve().parents[1]
FRONT = ROOT / "campaigns/frontend"
STANDARD = ["Name", "Company", "Type", "Status", "Email address", "Phone", "City", "Email", "Text", "Post", "Brought in by",
            "Last changed"]


@pytest.fixture
def db(w):  # noqa: F811
    """Three leads, a contact and a client, with the standard columns' fields."""
    lead, contact = w.crm.defs["CProspect"]["fields"], w.crm.defs["Contact"]["fields"]
    lead.update(businessName={"type": "varchar"}, modifiedAt={"type": "datetime"})
    contact.update(addressCity={"type": "varchar"}, modifiedAt={"type": "datetime"})
    for table, cols in {"c_prospect": ("business_name", "modified_at"), "contact": ("address_city", "modified_at")}.items():
        for col in cols:
            w.db.sql.execute(f"ALTER TABLE `{table}` ADD COLUMN `{col}` TEXT")
    w.put("Account", "A1", "Zenith Foods", cIndustrySector="Food")
    w.put("Contact", "C1", "Mia Stone", firstName="Mia", lastName="Stone", cContactType=["Client", "Mentor"],
          cFunnelStage="Engaged", account="A1", addressCity="Parma", modifiedAt="2026-12-10 03:00:00")
    w.put("CProspect", "L1", "one", businessName="Acorn 100%", leadStatus="Qualified", industry="bakery", score=12, amount=1500.5,
          isHot=True, seenOn="2026-11-05", mailingAddressCity="Akron", modifiedAt="2026-12-01 15:00:00",
          tags=["Alpha", "Café/Bar"], promotedContact="C1", body="<p>Wants <b>help</b> &amp; time</p>")
    w.put("CProspect", "L2", "two", businessName="Birch", leadStatus="Unqualified", industry="Garage", score=3, isHot=False,
          seenOn="2026-01-20", mailingAddressCity="Parma", modifiedAt="2026-11-01 15:00:00", tags=[])
    w.put("CProspect", "L3", "three", businessName="Cedar 1000", leadStatus="", score=None, mailingAddressCity="")
    w.put("CEngagement", "E1", "Mia's bakery", engagementStatus="Active", closeDate="2026-10-01")
    w.db.email("CProspect", "L1", "Owner@Acorn.example")
    w.db.email("CProspect", "L1", "second@acorn.example", primary=False)
    w.db.row("phone_number", id="p1", name="+12165550123")
    w.db.row("entity_phone_number", entity_id="L2", entity_type="CProspect", phone_number_id="p1", primary=1)
    return w


def make(app, keys=("lead:L1", "lead:L2", "lead:L3", "contact:C1", "client:E1"), kind="static", columns=None):  # noqa: F811
    c = app["client"]
    lid = c.post(f"{API}/lists", json={"name": "People", "kind": kind}).json()["list"]["id"]
    assert c.post(f"{API}/lists/{lid}/add-people", json={"keys": list(keys)}).status_code == 200
    if columns:
        r = c.put(f"{API}/lists/{lid}/columns", json={"columns": columns})
        assert r.status_code == 200, r.text
    return lid


def cid(key):
    return list_fields.column_id(key)


def ask(app, lid, status=200, **params):  # noqa: F811
    r = app["client"].get(f"{API}/lists/{lid}/members", params={"detail": "true", **params})
    assert r.status_code == status, r.text
    return r.json()


def keys(body):
    return [m["key"] for m in body["members"]]


def shown(app, lid):  # noqa: F811
    return app["client"].get(f"{API}/lists/{lid}").json()["columns"]


# --- choosing them ------------------------------------------------------------------------

def test_a_list_starts_with_the_standard_columns(app, db):  # noqa: F811
    lid = make(app)
    got = shown(app, lid)
    assert got["own"] is False and got["gone"] == []
    assert [c["label"] for c in got["shown"]] == [x for x in STANDARD if x != "Brought in by"]     # a dynamic list's only
    dyn = app["client"].post(f"{API}/lists", json={"name": "D", "kind": "dynamic"}).json()["list"]["id"]
    assert [c["label"] for c in shown(app, dyn)["shown"]] == STANDARD
    row = {m["key"]: m for m in ask(app, lid)["members"]}
    assert row["lead:L1"]["name"] == "Acorn 100%" and row["contact:C1"]["name"] == "Mia Stone"
    assert row["lead:L1"]["cells"] == {"name": "Acorn 100%", "company": "Acorn 100%", "status": "Qualified", "city": "Akron",
                                       "email": "Owner@Acorn.example", "phone": None, "activity": "2026-12-01 15:00:00"}
    assert row["contact:C1"]["cells"]["company"] == "Zenith Foods" and row["contact:C1"]["cells"]["status"] == "Engaged"
    assert row["client:E1"]["cells"]["company"] is None                 # its name alone, as today


def test_add_reorder_and_remove_and_the_name_stays_first(app, db):  # noqa: F811
    lid = make(app, columns=["lead:industry", "type", "name", "lead:promotedContact.account.cIndustrySector"])
    got = shown(app, lid)
    assert [c["key"] for c in got["shown"]] == ["name", "lead:industry", "type", "lead:promotedContact.account.cIndustrySector"]
    assert got["shown"][3]["label"].endswith("(Promoted contact → Company)")
    body = ask(app, lid)
    row = {m["key"]: m["cells"] for m in body["members"]}
    assert row["lead:L1"][cid("lead:industry")] == "bakery"
    assert row["lead:L1"][cid("lead:promotedContact.account.cIndustrySector")] == "Food"
    assert row["contact:C1"][cid("lead:industry")] is None              # blank on another kind of member
    r = app["client"].put(f"{API}/lists/{lid}/columns", json={"columns": ["type"]})
    assert r.status_code == 400 and "Name column cannot be removed" in r.json()["detail"]
    # The standard set in its own order is the standard set again.
    standard = [c["key"] for c in shown(app, make(app))["shown"]]
    assert app["client"].put(f"{API}/lists/{lid}/columns", json={"columns": standard}).json()["columns"]["own"] is False
    assert app["store"].lists[lid]["columns"] is None and app["store"].lists[lid]["version"] == 1


def test_what_cannot_be_a_column_is_refused_in_words(app, db):  # noqa: F811
    lid, c = make(app), app["client"]
    for bad in ("lead:events.name", "lead:resetToken", "lead:nope", "nope", "lead:x`; DROP", "user:name", ""):
        r = c.put(f"{API}/lists/{lid}/columns", json={"columns": ["name", bad]})
        assert r.status_code == 400 and "not offered" in r.json()["detail"], bad
    many = ["name"] + [f"lead:f{i}" for i in range(list_fields.MAX_COLUMNS)]
    assert "at most 40 columns" in c.put(f"{API}/lists/{lid}/columns", json={"columns": many}).json()["detail"]
    cat = c.get(f"{API}/lists/catalogue").json()["columns"]
    assert [x["label"] for x in cat["standard"]] == STANDARD and "CProspect.promotedContact" not in cat["not"]
    app["store"].lists[lid]["status"] = "retired"
    assert c.put(f"{API}/lists/{lid}/columns", json={"columns": None}).status_code == 400


def test_a_withheld_field_leaves_the_grid_its_filter_its_sort_and_the_export_at_once(app, db, monkeypatch):  # noqa: F811
    from core.config import get_settings
    lid = make(app, columns=["name", "lead:industry", "lead:promotedContact", "status"])
    monkeypatch.setenv("CAMPAIGN_LIST_WITHHELD_FIELDS", "lead: industry, leadStatus; contact: name, cFunnelStage")
    get_settings.cache_clear()
    got = shown(app, lid)
    assert [c["key"] for c in got["shown"]] == ["name"]
    assert got["gone"] == ["lead:industry", "lead:promotedContact", "status"]
    column = cid("lead:industry")
    assert "Reload the page" in ask(app, lid, 400, sort=f"{column}:asc")["detail"]
    assert "Reload the page" in ask(app, lid, 400, **{f"f.{column}": "bakery"})["detail"]
    assert ask(app, lid, q="bakery")["total"] == 1                       # only the client named "Mia's bakery"
    assert app["client"].get(f"{API}/lists/{lid}/export").text.lstrip("\ufeff").splitlines()[0] == "Name"
    # Kept until someone removes them, and never added anew.
    assert app["client"].put(f"{API}/lists/{lid}/columns", json={"columns": ["name", "lead:industry"]}).status_code == 200
    assert app["client"].put(f"{API}/lists/{lid}/columns", json={"columns": ["name", "lead:leadStatus"]}).status_code == 400


def test_two_columns_that_read_alike_are_told_apart(app, db):  # noqa: F811
    lid = make(app, columns=["name", "city", "lead:createdAt", "contact:createdAt"])
    labels = [c["label"] for c in shown(app, lid)["shown"]]
    assert len(set(labels)) == 4 and labels[2].endswith("(Lead)") and labels[3].endswith("(Contact)")


# --- sort, filter, search ------------------------------------------------------------------

SOME = ["name", "type", "city", "email", "phone", "lead:industry", "lead:score", "lead:amount", "lead:isHot", "lead:seenOn", "lead:tags",
        "lead:promotedContact", "lead:body", "contact:cContactType", "client:closeDate", "activity"]


def test_every_column_sorts_and_a_blank_is_last_either_way(app, db):  # noqa: F811
    lid = make(app, columns=SOME)
    def order(sort):
        return keys(ask(app, lid, sort=sort))
    assert order("name:asc") == ["lead:L1", "lead:L2", "lead:L3", "contact:C1", "client:E1"]
    assert order(f"{cid('lead:score')}:asc")[:2] == ["lead:L2", "lead:L1"]
    assert order(f"{cid('lead:score')}:desc")[:2] == ["lead:L1", "lead:L2"]
    assert order(f"{cid('lead:seenOn')}:asc")[:2] == ["lead:L2", "lead:L1"]
    assert order(f"{cid('lead:industry')}:asc")[:2] == ["lead:L1", "lead:L2"]       # capitals do not matter
    assert order("activity:desc")[:3] == ["contact:C1", "lead:L1", "lead:L2"]     # two kinds in one order
    assert order("type:asc,name:desc") == ["client:E1", "contact:C1", "lead:L3", "lead:L2", "lead:L1"]


@pytest.mark.parametrize("key,values,expected", [
    ("name", ["acorn 100%"], ["lead:L1"]), ("name", ["100_"], []),
    ("type", ["contact", "client"], ["client:E1", "contact:C1"]),
    ("email", ["acorn"], ["lead:L1"]), ("email", ["second"], []),            # what the grid shows: the primary one
    ("phone", ["(216) 555-01"], ["lead:L2"]),
    ("lead:score", ["0~10"], ["lead:L2"]), ("lead:score", ["3~12"], ["lead:L2"]),
    ("lead:isHot", ["yes"], ["lead:L1"]), ("lead:isHot", ["no"], ["lead:L2"]),
    ("lead:seenOn", ["2026-11-05~2026-11-05"], ["lead:L1"]),
    ("client:closeDate", ["2026-01-01~2026-12-31"], ["client:E1"]),
    ("lead:tags", ["Café/Bar", "Beta"], ["lead:L1"]),
    ("lead:tags", [audience_sql.NOT_SET], ["client:E1", "contact:C1", "lead:L2", "lead:L3"]),
    ("contact:cContactType", ["Mentor"], ["contact:C1"]),
    ("lead:promotedContact", ["C1"], ["lead:L1"]), ("lead:promotedContact", ["~stone"], ["lead:L1"]),
    ("activity", ["2026-12-09~2026-12-09"], ["contact:C1"]),                 # 3:00 UTC on the 10th is the 9th in Cleveland
])
def test_every_column_filters(app, db, key, values, expected):  # noqa: F811
    lid = make(app, columns=SOME)
    body = ask(app, lid, tz=300, **{f"f.{cid(key)}": values})
    assert sorted(keys(body)) == expected and body["total"] == len(expected) and body["all"] == 5


@pytest.mark.parametrize("key,value", [("lead:score", "ten"), ("lead:score", "nan~inf"), ("lead:seenOn", "2026-13-01~x"), ("lead:isHot", "1"),
                                       ("activity", "yesterday")])
def test_a_value_the_filter_cannot_hold_is_refused_in_words(app, db, key, value):  # noqa: F811
    assert "cannot be filtered" in ask(app, make(app, columns=SOME), 400, **{f"f.{cid(key)}": value})["detail"]


@pytest.mark.parametrize("q,expected", [
    ("acorn", ["lead:L1"]), ("PARMA birch", ["lead:L2"]), ("help time", ["lead:L1"]), ("100%", ["lead:L1"]), ("555-0123", ["lead:L2"]),
    ("client", ["client:E1", "contact:C1"]),                                 # the Type, and a Contact type
    ("1,500", ["lead:L1"]), ("stone", ["contact:C1", "lead:L1"]), ("oct 2026", ["client:E1"]), ("parma nobody", []),
])
def test_the_search_reads_every_column(app, db, q, expected):  # noqa: F811
    assert sorted(keys(ask(app, make(app, columns=SOME), q=q, tz=300))) == expected


def test_only_what_the_grid_declares_is_applied(app, db):  # noqa: F811
    lid = make(app, columns=["name", "type"])
    for params in ({"f.city": "Parma"}, {"f.lead:industry": "x"}, {"f." + cid("lead:industry"): "x"}, {"sort": "city:asc"}):
        assert "Reload the page" in ask(app, lid, 400, **params)["detail"]
    db.db.queries.clear()
    ask(app, lid, **{"f.name": "x' OR 1=1 --"}, q="`; DROP TABLE contact")
    assert not any("DROP" in q or "OR 1=1" in q for q in db.db.queries)


def test_more_than_two_thousand_members_sort_filter_search_and_export(app, db):  # noqa: F811
    for i in range(2300):
        db.db.record("CProspect", f"B{i:05d}", name=f"Bulk {i:05d}", score=i, industry="bulk")
    lid = make(app, keys=[f"lead:B{i:05d}" for i in range(2000)], columns=["name", "lead:score", "lead:industry"])
    app["client"].post(f"{API}/lists/{lid}/add-people", json={"keys": [f"lead:B{i:05d}" for i in range(2000, 2300)]})
    db.db.queries.clear()
    body = ask(app, lid, limit=50)
    assert body["total"] == 2300 and len(db.db.queries) == 1             # a plain page reads its own rows only
    body = ask(app, lid, limit=50, offset=50, sort=f"{cid('lead:score')}:desc")
    assert keys(body)[0] == "lead:B02249" and body["total"] == 2300
    assert ask(app, lid, q="00021")["total"] == 1 and ask(app, lid, **{f"f.{cid('lead:score')}": "0~100"})["total"] == 100
    # Edit list's own members too.
    r = app["client"].get(f"{API}/lists/{lid}/members", params={"sort": "name:desc", "q": "bulk"})
    assert r.status_code == 200 and r.json()["members"][0]["name"] == "Bulk 02299"
    assert len(app["client"].get(f"{API}/lists/{lid}/export").text.splitlines()) == 2301


def test_a_member_gone_from_the_crm_is_flagged_and_last(app, db):  # noqa: F811
    lid = make(app, keys=["lead:GONE", "lead:L1", "lead:L2"])
    assert ask(app, lid)["members"][0]["missing"] is True
    assert keys(ask(app, lid, sort="name:desc")) == ["lead:L2", "lead:L1", "lead:GONE"]
    assert "lead:GONE" not in keys(ask(app, lid, q="birch"))


def test_what_the_panel_offers(app, db):  # noqa: F811
    lid = make(app, columns=SOME)
    got = app["client"].get(f"{API}/lists/{lid}/members/choices").json()["choices"]
    assert [o["value"] for o in got["type"]["options"]] == ["lead", "contact", "client"]
    assert got[cid("lead:promotedContact")]["options"] == [{"value": "C1", "label": "Mia Stone"}]
    assert got[cid("lead:score")]["blank"] is True and got[cid("lead:score")]["options"][0] == {"value": "2~4", "label": "2 to 3"}
    only = make(app, keys=["lead:L1"], columns=["name", "lead:leadStatus"])
    assert app["client"].get(f"{API}/lists/{only}/members/choices").json()["choices"][cid("lead:leadStatus")]["blank"] is False


def test_the_ranges_of_a_number_cover_every_value():
    for low, high in ((0, 100), (3, 3), (-20, 1970), (0.5, 9.75), (1, 6), (0, 1_000_000)):
        steps = [tuple(map(float, s["value"].split("~"))) for s in audience_sql.number_steps(low, high)]
        assert 1 <= len(steps) <= 8 and steps[0][0] <= low and steps[-1][1] > high
        assert all(a[1] == b[0] for a, b in zip(steps, steps[1:]))
    assert audience_sql.number_steps(1990, 2024, commas=False)[0]["label"] == "1990 to 1999"
    assert audience_sql.number_steps(0, 5000, money=True)[0]["label"] == "$0 to under $1,000"


# --- the export, the database, the switch -----------------------------------------------------

def test_the_export_is_the_lists_columns_in_their_order(app, db):  # noqa: F811
    lid = make(app, columns=["name", "lead:isHot", "activity", "lead:tags", "type", "lead:body"])
    text = app["client"].get(f"{API}/lists/{lid}/export", params={"tz": 300}).text.lstrip("\ufeff")
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0] == [c["label"] for c in shown(app, lid)["shown"]]
    assert [r[0] for r in rows[1:]] == ["Mia's bakery", "Mia Stone", "Acorn 100%", "Birch", "Cedar 1000"]
    assert rows[3] == ["Acorn 100%", "Yes", "2026-12-01 10:00", "Alpha, Café/Bar", "Lead", "Wants help & time"]
    assert rows[2][2] == "2026-12-09 22:00" and rows[4][1] == "No" and rows[5][1] == ""


def test_when_the_database_does_not_answer_the_page_says_so(app, db):  # noqa: F811
    lid = make(app)
    db.db.fail = crm_db.TimedOut("The query ran longer than 10 seconds, so the CRM's database stopped it.")
    for path in ("members?detail=true", "members?sort=name", "members/choices", "export"):
        r = app["client"].get(f"{API}/lists/{lid}/{path}")
        assert r.status_code == 503 and r.json()["detail"].startswith("The members could not be read"), path


def test_with_the_switch_off_the_columns_are_kept_and_ignored(app, db, monkeypatch):  # noqa: F811
    lid = make(app, columns=["name", "lead:industry"])
    _switch(monkeypatch, "false")
    db.db.queries.clear()
    c = app["client"]
    assert "columns" not in c.get(f"{API}/lists/{lid}").json() and "columns" not in c.get(f"{API}/lists/catalogue").json()
    r = c.put(f"{API}/lists/{lid}/columns", json={"columns": ["name"]})
    assert r.status_code == 400 and "Campaign list query" in r.json()["detail"]
    body = ask(app, lid)
    assert set(body["members"][0]) == {"key", "type", "id", "name", "missing", "values", "broughtInBy", "broughtInByIndex", "reach", "details"}
    assert "cannot be sorted" in ask(app, lid, 400, sort="city:asc")["detail"]
    assert c.get(f"{API}/lists/{lid}/export").text.lstrip("\ufeff").splitlines()[0] == "Type,Name,CRM id"
    assert db.db.queries == []
    _switch(monkeypatch, "true")
    assert [x["key"] for x in shown(app, lid)["shown"]] == ["name", "lead:industry"]


def test_a_copy_keeps_the_columns(app, db):  # noqa: F811
    lid = make(app, columns=["name", "lead:industry"])
    new = app["client"].post(f"{API}/lists/{lid}/copy", json={"name": "Copy"}).json()["list"]["id"]
    assert app["store"].lists[new]["columns"] == ["name", "lead:industry"]


def test_the_new_routes_keep_the_team_gate(monkeypatch):
    from tests.test_campaigns import build
    monkeypatch.setenv("CAMPAIGN_LISTS", "true")
    c = build(monkeypatch)
    assert c.put(f"{API}/lists/x/columns", json={"columns": None}).status_code == 401
    assert c.get(f"{API}/lists/x/members/choices").status_code == 401


def test_the_migration_adds_one_nullable_column():
    path = ROOT / "alembic/versions/0075_list_columns.py"
    spec = importlib.util.spec_from_file_location("m0075", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.down_revision == "0074_member_registration" and len(mod.revision) <= 32
    from campaigns.audience_store import audience_list
    assert audience_list.c.columns.nullable


# --- the pages ---------------------------------------------------------------------------------

def test_the_members_page_declares_a_filter_for_each_kind_of_column():
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    js = (FRONT / "list-members.js").read_text()
    block = js[js.index("  function own() {"):js.index("  // What the panel cannot know")]
    families = {"text": "typed", "choice": "several", "multi": "several", "bool": "one", "date": "steps", "number": "steps"}
    res = subprocess.run(["node", "-"], capture_output=True, text=True, timeout=30, input=(
        "globalThis.URLSearchParams = URLSearchParams;\n" + (ROOT / "frontend/shared/gridbar.js").read_text() + f"""
        var st = {{ choices: {{ n: {{ blank: true, options: [{{ value: "0~10", label: "0 to 9" }}] }}, link: {{ many: true }} }} }};
        {block}
        var out = {{}};
        {json.dumps(list(families))}.forEach(function (f) {{ out[f] = columnFilters({{ key: f, id: f, label: f, family: f, options: ["A"] }})[0].kind; }});
        var m = CBMGridBar.model(columnFilters({{ key: "x", id: "n", label: "N", family: "number" }}).concat(
          columnFilters({{ key: "y", id: "link", label: "L", family: "link" }}), columnFilters({{ key: "z", id: "d", label: "D", family: "date" }})),
          new Date(2026, 11, 22));
        m.set("n", CBMGridBar.NOT_SET); m.set("link-t", "stone"); m.set("d", "7");
        console.log(JSON.stringify([out, m.params(), columnFilters({{ family: "reach", id: "r" }}).length]));"""))
    assert res.returncode == 0, res.stderr
    kinds, params, reach = json.loads(res.stdout)
    assert kinds == families and reach == 0
    assert params == {"f.n": audience_sql.NOT_SET, "f.link": "~stone", "f.d": "2026-12-15~2026-12-22"}


def test_the_pages_never_disable_a_button_or_show_an_internal_name():
    lists, members = (FRONT / "listview.js").read_text(), (FRONT / "list-members.js").read_text()
    part = lists[lists.index("// --- the list's own columns"):lists.index("// Where Campaign list query is off, a group saved")]
    assert ".disabled" not in part and ".disabled" not in members
    assert "The Name column cannot be removed" in part and "is already the last column" in part
    assert '"A field that is no longer offered"' in part
    # The button exists only with the switch on, and the switch-off page keeps its own memory.
    assert "on = building() && !!st.edit.detail.columns" in part and "lv_eColsBtn" not in (FRONT / "index.html").read_text()
    assert re.search(r'key \+= "\." \+ \(mine\.own \? LIST_ID : "standard"\)', members)
