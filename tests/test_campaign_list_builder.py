"""Edit list's builder with "Campaign list query" on (#141, task 4).

Plan: ``prds/141-list-contact-fields-plan.md`` (rulings LF2, LF8, LF9). The
builder's rules sit at the top of ``campaigns/frontend/listview.js``
(``CBMListRules``) and run here under node, over the catalogue the route
really answers; what they send is then saved, read back and run through the
API (the fakes of ``tests/test_campaign_list_engine.py``).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from campaigns import audience_sql
from tests.test_campaign_list_engine import API, NESTED, _switch, app, c, w  # noqa: F401 — fixtures

JS = Path(__file__).resolve().parents[1] / "campaigns/frontend/listview.js"


def node(script: str, **given):
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    lead = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in given.items())
    # Under node there is no page: only the rules at the top of the file run.
    source = JS.read_text().split("/* The Lists tab redesigned", 1)[0]
    res = subprocess.run(["node", "-"], input=f"{source}\nconst R = globalThis.CBMListRules;\n{lead}"
                         f"console.log(JSON.stringify((() => {{ {script} }})()));",
                         capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


@pytest.fixture
def cat(app):  # noqa: F811
    return app["client"].get(f"{API}/lists/catalogue").json()["fieldCatalogue"]


# --- the recipe's shape -----------------------------------------------------------------

def test_a_saved_recipe_leaves_the_builder_exactly_as_it_came():
    flat = {"include": [{"kind": "match", "type": "lead", "conditions": [c("leadStatus", "in", ["Qualified"]),
                                                                         c("industry", "in", "a, b")]},
                        {"kind": "list", "listId": "x"}],
            "exclude": [{"kind": "match", "type": "contact", "conditions": []}]}
    nested = {"include": [dict(NESTED["include"][0], conditions=[
        c("leadStatus", "in", ["Qualified"]), c("industry", "contains", "bake"), c("mailingAddressCity", "equals", "Akron")])],
        "exclude": []}
    for recipe in (flat, nested):
        assert node("return R.closeRecipe(R.openRecipe(recipe));", recipe=recipe) == recipe
    assert node("return R.openRecipe(recipe).include[0];", recipe=flat) == {
        "kind": "match", "type": "lead", "tree": {"all": flat["include"][0]["conditions"]}}


def test_a_set_of_any_of_is_kept_as_a_tree_even_with_nothing_nested():
    group = {"kind": "match", "type": "lead", "tree": {"any": [c("industry", "contains", "x"), c("fit", "atLeast", 1)]}}
    assert node("return R.closeGroup(group);", group=group) == {**group, "conditions": group["tree"]["any"]}


def test_the_bounds_are_the_engines():
    assert node("return [R.MAX_DEPTH, R.MAX_CONDITIONS];") == [audience_sql.MAX_DEPTH, audience_sql.MAX_CONDITIONS]
    assert node("return R.depthOf({all: [{any: [{all: [R.blank()]}]}, R.blank()]});") == 3


def test_what_a_condition_still_needs_is_said_in_words():
    choice, text, link = {"family": "choice", "options": ["A"]}, {"family": "text"}, {"family": "link"}
    asked = [[c("", ""), None], [c("a", "in", []), choice], [c("a", "in", ["A"]), choice], [c("a", "isEmpty"), choice],
             [c("a", "contains", " "), text], [c("a", "in", None), link], [c("a", "after"), text], [c("a", "lastDays", ""), text],
             [c("a", "atLeast", 0), text], [c("gone", "in", None), None]]
    assert node("return asked.map(x => R.missing(x[0], x[1]));", asked=asked) == [
        "Choose a field.", "Tick at least one value.", "", "", "Type the text to match.", "Tick at least one value.",
        "Give a date.", "Give a number.", "", ""]


def test_the_contact_type_must_hold_for_the_whole_group():
    trees = [{"all": [c("t", "x"), c("o", "x")]}, {"any": [c("t", "x"), c("o", "x")]}, {"any": [c("t", "x"), {"all": [c("t", "x"), c("o", "x")]}]}]
    assert node("return trees.map(t => R.always(t, x => x.field === 't'));", trees=trees) == [True, False, True]


# --- finding a field --------------------------------------------------------------------

FOUND = "return R.search(cat, kind, trail, q, aliases).fields.map(x => [x.name, x.label, R.pathWords(cat, 'It', kind, x.links)]);"


def found(cat, kind, q, trail=(), aliases=None):  # noqa: F811
    return node(FOUND, cat=cat, kind=kind, q=q, trail=list(trail), aliases=aliases or {})


def test_a_field_is_found_by_its_label_and_told_apart_by_its_record(cat):  # noqa: F811
    got = found(cat, "client", "industry sector")
    assert ["engagementClient.industrySector", "Industry sector", "It → Client profile"] in got
    assert ["engagementClient.linkedCompany.cIndustrySector", "Industry sector", "It → Client profile → Company"] in got
    depths = [name.count(".") for name, _l, _p in got]
    assert depths == sorted(depths) and max(depths) <= cat["maxLinks"]


def test_a_field_three_links_away_and_one_through_many_records_are_offered_and_accepted(cat, w, app):  # noqa: F811
    names = [n for n, _l, _p in found(cat, "lead", "engagements status")]
    assert "promotedContact.cEngagements.engagementStatus" in names          # through a link to many records
    far = [n for n, _l, _p in found(cat, "lead", "client profile industry")]
    three = "promotedContact.account.cClientProfile.industrySector"
    assert three in far
    many = node("return R.manyLinks(R.lookup(cat, 'lead', name).links).map(l => l.label);", cat=cat,
                name="promotedContact.cEngagements.engagementStatus")
    assert many == ["Engagements"]
    recipe = {"include": [{"kind": "match", "type": "lead", "conditions": [
        c(three, "in", ["Retail"]), c("promotedContact.cEngagements.engagementStatus", "in", ["Active"])]}], "exclude": []}
    assert app["client"].post(f"{API}/lists/preview", json={"recipe": recipe}).status_code == 200


def test_every_field_the_search_offers_is_one_the_server_resolves(cat, w):  # noqa: F811
    import asyncio

    from campaigns import audience
    from tests.test_campaign_list_engine import cat_on

    server = cat_on(w)
    for kind in audience.TYPES_BUILT:
        for name, _label, _path in found(cat, kind, "a"):
            assert asyncio.run(server.fields_catalogue.resolve(kind, name)).name == name


def test_the_search_reads_any_part_of_a_word_the_record_and_the_name_lists_have_used(cat):  # noqa: F811
    assert found(cat, "lead", "STATU lead")[0][0] == "leadStatus"
    assert found(cat, "lead", "arrived") == []
    assert found(cat, "lead", "arrived", aliases={"createdAt": "Arrived"})[0][0] == "createdAt"
    # Below an opened record, only that record's side is searched.
    below = found(cat, "lead", "name", trail=["promotedContact"])
    assert below and all(n.startswith("promotedContact.") for n, _l, _p in below)


def test_the_search_answers_at_once_on_a_crm_with_many_linked_records():
    got = node("""
        const records = {}, N = 80;
        for (let e = 0; e < N; e++) records["E" + e] = { entity: "E" + e, label: "Record " + e,
            fields: Array.from({length: 60}, (_, i) => ({ field: "f" + i, label: ["City", "Name", "Status"][i % 3] + " " + i, family: "text" })),
            links: Array.from({length: 30}, (_, i) => ({ link: "l" + i, label: "Link " + i, entity: "E" + ((e * 7 + i * 3 + 1) % N), many: i % 2 === 0 })) };
        const cat = { maxLinks: 3, types: { lead: { entity: "E0" } }, records }, t = Date.now();
        const r = R.search(cat, "lead", [], "city", {});
        return [r.fields.length, r.more > 100000, Date.now() - t, r.fields[0].name];""")
    assert got[:2] == [100, True] and got[3] == "f0"
    assert got[2] < 3000        # it took ten seconds when every match was made and sorted


def test_browsing_stops_where_the_engine_does(cat):  # noqa: F811
    got = node("return trails.map(t => { const b = R.browse(cat, 'lead', t); return [b.fields.length > 0, b.links.length > 0]; });",
               cat=cat, trails=[[], ["promotedContact"], ["promotedContact", "account", "cClientProfile"]])
    assert got == [[True, True], [True, True], [True, False]]


def test_two_links_with_one_label_are_told_apart_by_their_record():
    cat = {"maxLinks": 3, "types": {"lead": {"entity": "L"}}, "records": {
        "L": {"entity": "L", "label": "Lead", "fields": [], "links": [
            {"link": "a", "label": "Owner", "entity": "A", "many": False}, {"link": "b", "label": "Owner", "entity": "B", "many": False}]},
        "A": {"entity": "A", "label": "Mentor", "fields": [{"field": "x", "label": "Status", "family": "text"}], "links": []},
        "B": {"entity": "B", "label": "Partner", "fields": [{"field": "x", "label": "Status", "family": "text"}], "links": []}}}
    assert found(cat, "lead", "status") == [["a.x", "Status", "It → Owner (Mentor)"], ["b.x", "Status", "It → Owner (Partner)"]]


# --- the records a link condition names ------------------------------------------------------

def test_the_records_of_a_link_are_found_by_name_and_named_by_id(w, app, monkeypatch):  # noqa: F811
    for rid, name in (("co1", "Riverbend Bakery"), ("co2", "Harbor Books")):
        w.put("Contact", rid, name)
    get = app["client"].get
    url = f"{API}/lists/search/choices?type=lead&field=promotedContact"
    got = get(f"{url}&ids=co2").json()
    assert got == {"choices": [{"value": "co2", "label": "Harbor Books"}], "more": False}
    assert get(f"{url}&q=river").status_code == 200
    assert w.crm.searched[-1] == ("Contact", {"type": "contains", "attribute": "name", "value": "river"})
    # Not a link, not offered, and nothing at all with the switch off.
    assert get(f"{API}/lists/search/choices?type=lead&field=industry").status_code == 400
    assert get(f"{API}/lists/search/choices?type=lead&field=nothingLikeThis").status_code == 400
    _switch(monkeypatch, "false")
    assert get(url).status_code == 400


def test_a_withheld_link_lists_no_names(w, app, monkeypatch):  # noqa: F811
    from core.config import get_settings

    for setting in ("lead: promotedContact", "lead: promotedContact.name"):
        monkeypatch.setenv("CAMPAIGN_LIST_WITHHELD_FIELDS", setting)
        get_settings.cache_clear()
        assert app["client"].get(f"{API}/lists/search/choices?type=lead&field=promotedContact").status_code == 400


# --- the page's script -------------------------------------------------------------------------

def test_todays_panel_is_kept_for_the_switch_off_and_the_builder_waits_for_it():
    js = JS.read_text()
    assert 'st.cat.engine === "database" && st.cat.fieldCatalogue' in js
    card = js[js.index("  function groupCard("):js.index("// --- the builder with Campaign list query on")]
    assert card.index("if (building()) { treeBox(") < card.index("conditionRows(g, card")
    assert "function condRow(" in js and "function valueInput(" in js


def test_the_builders_words_hold_no_internal_name_and_no_button_is_disabled():
    js = JS.read_text()
    assert ".disabled" not in js and 'setAttribute("disabled"' not in js
    builder = js[js.index("// --- the builder with Campaign list query on"):js.index("// --- today's condition panel")]
    # A condition's stored field name is looked up, compared or sent; it is never page text.
    assert not re.search(r'(el\([^)]*|text\([^)]*|createTextNode\([^)]*)cond\.field\b(?! \?)', builder)


def test_the_spinner_waits_for_the_engine_so_the_switch_off_opens_as_before(app, monkeypatch):  # noqa: F811
    assert app["client"].get(f"{API}/lists/engine").json() == {"engine": "database"}
    _switch(monkeypatch, "false")
    assert app["client"].get(f"{API}/lists/engine").json() == {"engine": "crm"}
    js = JS.read_text()
    body = js[js.index("  function catalogue() {"):js.index("  async function onShow(params) {")]
    assert body.count("busy(") == 1 and 'if (r.engine === "database" && !here) busy(' in body


def test_the_new_routes_keep_the_team_gate(monkeypatch):
    from tests.test_campaigns import OUTSIDER, build

    monkeypatch.setenv("CAMPAIGN_LISTS", "true")
    for user, code in ((OUTSIDER, 403), (None, 401)):
        client = build(monkeypatch, user=user)
        for path in ("/lists/engine", "/lists/search/choices?type=lead&field=promotedContact"):
            assert client.get(API + path).status_code == code, path


# --- the list's sentence -----------------------------------------------------------------------

def test_the_sentence_puts_the_number_of_days_in_its_place():
    from campaigns import audience

    fields = {"d": {"label": "Arrived", "family": "date"}}
    said = [audience._condition_text(c("d", op, v), fields) for op, v in
            (("lastDays", 90), ("lastDays", "1"), ("olderDays", "30"), ("lastDays", None))]
    assert said == ["Arrived within the last 90 days", "Arrived within the last 1 day", "Arrived more than 30 days ago",
                    "Arrived within the last … days"]


def test_the_sentence_never_shows_a_missing_fields_internal_name(app, monkeypatch):  # noqa: F811
    recipe = {"include": [{"kind": "match", "type": "lead", "conditions": [
        c("cCountyName", "contains", "Cuyahoga"), c("cOldTags", "anyOf", ["A"]), c("cOldDate", "lastDays", 5)]}], "exclude": []}
    lid = app["client"].post(f"{API}/lists", json={"name": "Gone", "kind": "dynamic", "recipe": recipe}).json()["list"]["id"]
    gone = "field that is no longer offered"
    for switch in ("true", "false"):
        _switch(monkeypatch, switch)
        assert app["client"].get(f"{API}/lists/{lid}").json()["sentences"]["include"] == [
            f"Leads where a {gone} contains Cuyahoga and a {gone} includes any of A and a {gone} within the last 5 days."]


# --- Move (141.10) ----------------------------------------------------------------------

#: A, then "any of" B and C, then "all of" D alone.
MOVE = ("const [A,B,C,D] = ['a','b','c','d'].map(f => ({field: f, op: 'isTrue', value: null}));"
        "const any = {any: [B, C]}, one = {all: [D]}, g = {kind: 'match', type: 'lead', tree: {all: [A, any, one]}};"
        "const show = x => R.isSet(x) ? {[R.joinOf(x)]: R.itemsOf(x).map(show)} : x.field;")


@pytest.mark.parametrize("move, after", [
    ("R.moveTo(g, A, any, 0)", {"all": [{"any": ["a", "b", "c"]}, {"all": ["d"]}]}),
    ("R.moveTo(g, A, any, 2)", {"all": [{"any": ["b", "c", "a"]}, {"all": ["d"]}]}),
    ("R.moveTo(g, B, g.tree, 0)", {"all": ["b", "a", {"any": ["c"]}, {"all": ["d"]}]}),
    ("R.moveTo(g, A, g.tree, 3)", {"all": [{"any": ["b", "c"]}, {"all": ["d"]}, "a"]}),
    ("R.moveTo(g, C, any, 0)", {"all": ["a", {"any": ["c", "b"]}, {"all": ["d"]}]}),
    # The last one out of a set: the empty set goes, and nothing else does.
    ("R.moveTo(g, D, g.tree, 1)", {"all": ["a", "d", {"any": ["b", "c"]}]}),
    ("R.moveTo(g, D, any, 1)", {"all": ["a", {"any": ["b", "d", "c"]}]}),
])
def test_a_move_changes_only_the_place_of_the_one_condition(move, after):
    assert node(f"{MOVE} {move}; return show(g.tree);") == after


def test_a_move_to_another_group_and_into_a_set_not_yet_filled():
    out = node(MOVE + "const h = {kind: 'match', type: 'lead', tree: {all: [{any: [R.blank()]}]}};"
               "R.moveTo(g, D, h.tree.all[0], 0); return [show(g.tree), show(h.tree)];")
    assert out == [{"all": ["a", {"any": ["b", "c"]}]}, {"all": [{"any": ["d"]}]}]


def test_the_places_offered_leave_out_the_ones_that_change_nothing():
    assert node(MOVE + "const f = (s, x) => R.placesIn(s, x).map(p => p.here ? 'here' : p.set ? 'set' : p.at);"
                "return [f(g.tree, A), f(g.tree, B), f(any, B), f(any, C), f(one, D), f({any: [R.blank()]}, A), f(g.tree, D)];") == [
        ["here", "set", 2, "set", 3], [0, 1, "set", 2, "set", 3], ["here", 2], [0, "here"], ["here"], [0], [0, 1, "set", 2, "set"]]


def test_every_place_offered_puts_the_condition_there_and_keeps_all_the_others():
    """Each condition to each place offered: the others keep their own sets and order."""
    assert node(MOVE + """
      const bad = [], text = JSON.stringify(g);
      const sets = t => [t].concat(...R.itemsOf(t).filter(R.isSet).map(sets));
      const without = (x, f) => R.isSet(x) ? {[R.joinOf(x)]: R.itemsOf(x).map(y => without(y, f)).filter(y => y && (y.field || R.itemsOf(y).length))} : x.field === f ? null : x;
      let n = 0;
      for (const f of 'abcd') sets(g.tree).forEach((_, si) => {
        const count = R.placesIn(sets(g.tree)[si], R.conditionsIn(g.tree).find(c => c.field === f)).filter(p => 'at' in p).length;
        for (let i = 0; i < count; i++) {
          const h = JSON.parse(text), cond = R.conditionsIn(h.tree).find(c => c.field === f), to = sets(h.tree)[si];
          const before = JSON.stringify(h.tree), want = JSON.stringify(without(h.tree, f));
          R.moveTo(h, cond, to, R.placesIn(to, cond).filter(p => 'at' in p)[i].at); n++;
          if (JSON.stringify(h.tree) === before || JSON.stringify(without(h.tree, f)) !== want
              || !R.itemsOf(to).includes(cond) || R.conditionsIn(h.tree).length !== 4) bad.push([f, si, i]);
        }
      });
      return [n > 15, bad];""") == [True, []]


def test_what_a_move_does_to_the_conditions_that_stay_is_known_before_it():
    assert node(MOVE + """
      const f = (g, x, to) => { const e = R.moveEffects(g, x, to); return [e.alone && show(e.alone), e.joined && show(e.joined)]; };
      const lone = {any: [C]}, k = {type: 'lead', tree: {any: [A, {all: [B]}]}}, inner = k.tree.any[1];
      const h = {type: 'lead', tree: {all: [A, lone]}};
      return [f(g, B, g.tree), f(g, B, any), f(g, A, any), f(h, A, lone), f(k, B, k.tree), f(k, B, lone), f(k, A, inner),
              f(g, D, {any: [R.blank()]})];""") == [
        ["c", None], [None, None], [None, None], [None, "c"], [None, None], ["a", "c"], [{"all": ["b"]}, None], [None, None]]


def test_a_group_that_cannot_take_the_condition_says_which_reason():
    assert node(MOVE + """
      const lead = n => ({type: 'lead', tree: {all: Array.from({length: n}, () => ({field: 'x'}))}});
      return [R.moveStop(g, g), R.moveStop(g, lead(1)), R.moveStop(g, {type: 'contact', tree: {all: [A]}}),
              R.moveStop(lead(1), g), R.moveStop(g, lead(R.MAX_CONDITIONS)), R.moveStop(lead(1), lead(1))];""") == [
        "", "", "type", "last", "many", "last"]
