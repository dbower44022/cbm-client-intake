"""The grid standard on the Workspace Directories, User Administration, the
email templates grid and My Email's inbox (UI-STANDARDS.md UI-5, UI-22, UI-31;
prds/grid-standard-plan.md, rulings GS1 to GS11).

Each page declares its filters to the shared toolbar
(``frontend/shared/gridbar.js``) and writes no filter control, count, Clear,
drop-down or "nothing found" of its own; the guard in
``tests/test_grid_toolbar.py`` (``CONVERTED``) covers that. Here: the declared
filters, what the server is sent, the count, the starting views, and the
scroll-loading that replaced each pager."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

import pytest

from tests.filter_several_pages import both, cut

from comms import template_editor
from directory import service as directory
from directory.config import MENTORS
from users import service as users

ROOT = Path(__file__).resolve().parent.parent


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


# --- the Workspace Directories ---------------------------------------------------------

def test_the_directories_declare_their_filters_from_the_crms_fields():
    js = _read("directory/frontend/app.js")
    for text in (
        # A Yes or No field takes one value.
        'kind: "one", why: "yes-no", param: f.key,',
        'options: [{ value: "yes", label: "Yes" }, { value: "no", label: "No" }]',
        # A field holding several values takes several; the page never says how it is drawn (#137).
        'return { key: f.key, label: f.label, kind: "several", options: f.options, param: f.key };',
        # A field holding one value takes several too, marked with what it was (#139).
        'return { key: f.key, label: f.label, kind: "several", was: "one", options: f.options, param: f.key };',
        'host: $("dirBar"), noun: NOUNS[KIND] || "record|records", server: true, filters: dirFilters()',
        'actions: $("dirActions")',
        "return grid.bar.ready.then(function () { state.sort = grid.sortParam(); });",
    ):
        assert text in js, text


def test_the_directories_send_the_filters_the_search_and_the_batch_to_the_server():
    js = _read("directory/frontend/app.js")
    for text in (
        'new URLSearchParams({ q: grid.bar.view().search, page: String(page), pageSize: String(state.pageSize), words: "1" })',
        'out[f.key] = f.type === "bool" ? v === "yes" : [].concat(v);',
        'params.set("filters", JSON.stringify(applied))',
        "pageSize: 100,",                                   # never above the CRM's 200
        "var data = await api(dirQuery(state.pages + 1));",  # the next batch, on scroll
        "grid.bar.drawn({ shown: state.total, total: typeof state.allTotal === \"number\"",
    ):
        assert text in js, text
    html = _read("directory/frontend/index.html")
    for gone in ('id="filterBar"', 'id="search"', 'id="prevBtn"', 'id="nextBtn"', 'id="pageInfo"', "dir__pager"):
        assert gone not in html, gone
    css = _read("directory/frontend/styles.css")
    for gone in ("dir__toolbar", "dir__filter", "dir__search", "dir__pager", "dir__emptyrow"):
        assert gone not in css, gone


class _MentorCrm:
    """A CRM whose mentor list layout and filter list name a staff-only field."""

    def __init__(self):
        self.wheres = []

    async def metadata(self, key):
        return {
            "name": {"type": "varchar"},
            "mentorStatus": {"type": "enum", "options": ["Active", "Inactive"]},
            "industryExperience": {"type": "multiEnum", "options": ["Retail", "Food"]},
            "acceptingNewClients": {"type": "bool"},
            "clientPreferences": {"type": "enum", "options": ["Quiet", "Loud"]},
        }

    async def i18n(self, scope):
        return {}

    async def layout(self, entity, name="list"):
        return [{"name": "name"}, {"name": "mentorStatus"}, {"name": "clientPreferences"}]

    async def list(self, entity, **kw):
        self.wheres.append(kw.get("where"))
        return {"list": [{"id": "m1", "name": "Ada", "mentorStatus": "Active"}], "total": 1}


def test_a_staff_only_field_is_never_a_column_a_filter_or_a_search_field():
    assert "clientPreferences" in directory.STAFF_ONLY_FIELDS["CMentorProfile"]
    cfg = MENTORS.__class__(**{**MENTORS.__dict__, "filters": MENTORS.filters + ("clientPreferences",)})
    crm = _MentorCrm()
    declared = asyncio.run(directory.filters(crm, cfg))
    assert [f["key"] for f in declared] == ["mentorStatus", "industryExperience", "acceptingNewClients"]
    assert [f["type"] for f in declared] == ["enum", "multi", "bool"]
    # A name sent by hand is never applied, staff-only or not.
    page = asyncio.run(directory.list_records(
        crm, cfg, q="quiet", words=True,
        applied_filters={"clientPreferences": ["Quiet"], "bogus": ["x"], "industryExperience": ["Retail", "Food"],
                         "acceptingNewClients": False}))
    assert [c["key"] for c in page["columns"]] == ["name", "mentorStatus"]
    where = crm.wheres[0]
    text = repr(where)
    assert "clientPreferences" not in text and "bogus" not in text
    assert {"type": "arrayAnyOf", "attribute": "industryExperience", "value": ["Retail", "Food"]} in where
    assert {"type": "isFalse", "attribute": "acceptingNewClients"} in where
    assert page["allTotal"] == 1, "the whole list's size comes back for the count"


def test_a_directory_batch_is_never_above_the_crms_limit():
    class Crm(_MentorCrm):
        async def list(self, entity, **kw):
            self.sizes = getattr(self, "sizes", []) + [kw.get("max_size")]
            return {"list": [], "total": 0}
    crm = Crm()
    asyncio.run(directory.list_records(crm, MENTORS, page_size=5000))
    assert crm.sizes[0] == 200


def test_the_record_pages_tables_have_the_toolbar_and_no_filter():
    js = _read("directory/frontend/record.js")
    for text in (
        'gridBars[id] = { host: $(bar.host), noun: bar.noun, search: false, empty: bar.empty, usual: bar.empty,',
        'actions: "crCommActions" });',
        '{ host: "crEvtBar", noun: "event|events"',
        '{ host: "crContactsBar", noun: "contact|contacts", empty: "No contacts linked to this company." }',
        '{ host: "crInboxBar", noun: "conversation|conversations"',
        "g.bar.drawn({ shown: n, total: n });",
    ):
        assert text in js, text
    html = _read("directory/frontend/record.html")
    for host in ('id="crEvtBar"', 'id="crContactsBar"', 'id="crInboxBar"'):
        assert host in html, host
    for gone in ('id="crEvtEmpty"', 'id="crContactsEmpty"'):
        assert gone not in html and gone[4:-1] not in js, gone
    app = _read("directory/frontend/app.js")
    assert 'toolbar: { noun: "contact|contacts", search: false } });' in app, "a company's contacts, in the pop-up"


# --- User Administration ---------------------------------------------------------------

def test_the_accounts_list_declares_status_and_type_and_its_other_actions():
    js = _read("users/frontend/app.js")
    for text in (
        # Active or Inactive: a Yes or No question in other words keeps one value (#139).
        '{ key: "status", label: "Status", kind: "one", why: "yes-no", options: f.statuses || [],',
        'start: f.startStatus || undefined, param: "status" },',
        '{ key: "type", label: "Type", kind: "several", options: f.types || [], param: "type" },',
        'host: $("listBar"), noun: "account|accounts", server: true, filters: listFilters(),',
        'menu: { label: "Other Actions", id: "listOtherBtn", items: listActions },',
        'scroller = CBMGridBar.scrollLoad($("grid"), loadMoreAccounts);',
        '[].concat(on.type || []).forEach(function (t) { qs.append("type", t); });',
        'qs.set("offset", String(offset)); qs.set("limit", String(BATCH));',
    ):
        assert text in js, text
    html = _read("users/frontend/index.html")
    for gone in ('id="filter"', 'id="q"', 'id="count"', 'id="prevBtn"', 'id="nextBtn"', 'id="pageText"',
                 'id="listOtherMenu"', "ua__pager"):
        assert gone not in html, gone
    assert "This is the first page." not in js and "No user account matches." not in js
    # Nothing here creates an account (Doug, 12-14-26).
    assert "New account" not in js and "New account" not in html


def test_the_accounts_list_opens_on_the_active_accounts():
    f = users.list_filters()
    assert f["startStatus"] == "active"
    assert f["statuses"] == [{"value": "active", "label": "Active"}, {"value": "inactive", "label": "Inactive"}]
    assert [t["value"] for t in f["types"]] == ["regular", "admin", "portal", "api"]


class _UserCrm:
    def __init__(self, total=137):
        self.calls, self.total = [], total

    async def list(self, entity, **kw):
        self.calls.append(kw)
        if kw.get("select") == "id":
            return {"list": [], "total": self.total}
        return {"list": [{"id": "u1", "name": "Ada Li", "userName": "ada", "type": "admin", "isActive": True}], "total": 4}


def test_status_and_type_are_separate_filters_on_the_server():
    crm = _UserCrm()
    got = asyncio.run(users.list_users(crm, status="inactive", types=["admin", "api", "system", "bogus"],
                                       offset=100, limit=5000))
    asked = crm.calls[0]
    assert {"type": "isFalse", "attribute": "isActive"} in asked["where"]
    assert {"type": "in", "attribute": "type", "value": ["admin", "api"]} in asked["where"], "only the settable types"
    assert asked["offset"] == 100 and asked["max_size"] == 200, "a batch is never above the CRM's limit"
    assert got["total"] == 4 and got["allTotal"] == 137, "x of y: the whole list is counted when narrowed"
    assert got["offset"] == 100 and got["hasMore"] is False
    # Nothing narrowed: one read, and the total is the whole list.
    crm = _UserCrm()
    got = asyncio.run(users.list_users(crm))
    assert len(crm.calls) == 1 and got["allTotal"] == got["total"] == 4
    # The older one-list form still reads.
    crm = _UserCrm()
    asyncio.run(users.list_users(crm, filt="admin", page=2))
    assert crm.calls[0]["offset"] == users.PAGE
    assert {"type": "equals", "attribute": "type", "value": "admin"} in crm.calls[0]["where"]


def test_the_router_reads_the_new_parameters():
    src = _read("users/router.py")
    assert 'status: str = "", type: list[str] = Query(default=[])' in src
    assert "limit: int = Query(default=service.PAGE, ge=1, le=service.MAX_PAGE)" in src
    assert '"listFilters": service.list_filters()' in src
    assert users.MAX_PAGE == 200


def test_logins_and_their_contacts_open_narrowed_and_filter_in_the_browser():
    js = _read("users/frontend/contact-links.js")
    for text in (
        '{ key: "show", label: "Show", kind: "several", was: "one", start: "differs",',
        '{ value: "unlinked", label: "Has no Contact" }',
        'toolbar: { host: $("linksBar"), noun: "login|logins", filters: LINK_FILTERS, text: rowText,',
        "var rows = report.rows.filter(function (r) { return grid.bar.test(r); });",
        "grid.bar.drawn({ shown: rows.length, total: report.rows.length, tbody: body });",
    ):
        assert text in js, text
    html = _read("users/frontend/contact-links.html")
    assert 'id="show"' not in html and "<select" not in html and 'id="count"' not in html
    assert "No login to show." in js and "ua__empty" not in js


def test_the_permissions_and_health_tables_have_the_toolbar():
    app = _read("users/frontend/app.js")
    assert 'toolbar: { noun: "record type|record types", text: textOf, onChange: draw } });' in app
    assert 'tableWithBar(t, "users.compare", pairs,' in app and 'tableWithBar(t2, "users.access", a.scopes,' in app
    health = _read("users/frontend/health.js")
    assert 'toolbar: { host: barHost, noun: "account|accounts", search: false } });' in health
    assert "g.bar.drawn({ shown: s.rows.length, total: s.rows.length });" in health
    for page in ("users/frontend/health.html", "users/frontend/contact-links.html"):
        html = _read(page)
        assert html.index('src="/shared/dropmenu.js"') < html.index('src="/shared/gridbar.js"') < html.index('src="/shared/grid.js"')


# --- the email templates grid ----------------------------------------------------------

def test_the_templates_grid_declares_its_filters():
    js = _read("frontend/shared/template-editor.js")
    declared = re.findall(r'\{ key: "(\w+)", label: "([^"]+)", kind: "(\w+)"(?:, was: "one")?, param: "(\w+)"', js)
    # Draft is added only while templates are reviewed before release (#179).
    assert declared == [("set", "Template set", "one", "set"), ("category", "Category", "several", "category"),
                        ("draft", "Draft", "several", "draft")]
    for text in (
        # Opened from Event Administration, the event emails are the starting view (GS5).
        'start: params.get("set") === "events" ? "events" : undefined },',
        'options: [{ value: "events", label: "Event emails" }],',
        'host: $("tplBar"), noun: "template|templates", server: true, filters: TEMPLATE_FILTERS,',
        "var qs = grid.bar.query();",
        'scroller = CBMGridBar.scrollLoad($("grid"), loadMoreTemplates);',
        'grid.bar.setOptions("category", (c.categories || []).map(',
        "serverSort: true,",
    ):
        assert text in js, text
    for gone in ("scopeAllBtn", "scopeLine", "catFilter", "This is the first page.", "This is the last page.",
                 "No template matches.", "pageText", "state.offset"):
        assert gone not in js, gone
    html = _read("frontend/shared/template-editor.html")
    for gone in ('id="scopeLine"', "Show every template", 'id="catFilter"', 'id="q"', 'id="count"', 'id="prevBtn"',
                 'id="nextBtn"', "te__pager"):
        assert gone not in html, gone
    assert 'id="fCategory"' in html, "the template's own Category field is untouched"


class _TemplateCrm:
    def __init__(self):
        self.calls = []

    async def metadata(self, key):
        return {"category": {}, "attachments": {}}

    async def list(self, entity, **kw):
        self.calls.append(kw)
        if kw.get("select") == "id":
            return {"list": [], "total": 42}
        return {"list": [{"id": "t1", "name": "Welcome", "subject": "Hello"}], "total": 9}


def test_the_templates_list_counts_the_whole_list_and_searches_name_and_subject():
    from core.config import Settings
    crm = _TemplateCrm()
    got = asyncio.run(template_editor.list_page(crm, q="hello", category_id="c1", offset=100, limit=100,
                                                settings=Settings()))
    where = crm.calls[0]["where"]
    assert {"type": "or", "value": [{"type": "contains", "attribute": "name", "value": "hello"},
                                    {"type": "contains", "attribute": "subject", "value": "hello"}]} in where
    assert {"type": "equals", "attribute": "categoryId", "value": "c1"} in where
    assert crm.calls[0]["offset"] == 100 and crm.calls[0]["max_size"] == 100
    assert got["total"] == 9 and got["allTotal"] == 42
    crm = _TemplateCrm()
    got = asyncio.run(template_editor.list_page(crm, settings=Settings()))
    assert len(crm.calls) == 1 and got["allTotal"] == got["total"] == 9, "nothing narrowed: one read"
    assert template_editor.MAX_PAGE == 200


# --- My Email --------------------------------------------------------------------------

def test_my_email_has_one_show_filter_in_one_version():
    js = _read("myemail/frontend/app.js")
    for text in (
        '{ key: "show", label: "Show", kind: "several", was: "one",',
        'var SHOW_VIEWS = [{ value: "unread", label: "Unread" }, { value: "awaiting", label: "Awaiting your reply" }];',
        'toolbar: { host: $("inboxBar"), noun: "conversation|conversations", filters: INBOX_FILTERS,',
        'actions: $("inboxActions"), empty: "No conversations found on your records yet.",',
        "var seen = grid.bar.prune(body);",
        "grid.bar.drawn({ shown: seen, total: rows.length, tbody: body });",
    ):
        assert text in js, text
    # One version: no switch, no toggle buttons, no counts in the choices (GS8).
    for gone in ("uiOn", "cbm-ui-grids", "me__filter", "unreadCount", "awaitingCount", "showFilter", "matchesSearch",
                 "No conversations match this view."):
        assert gone not in js, gone
    html = _read("myemail/frontend/index.html")
    for gone in ('class="me__filter', 'id="unreadCount"', 'id="search"', "me__controls"):
        assert gone not in html, gone
    for kept in ('id="markAllBtn"', 'id="refreshBtn"', 'id="inboxBar"'):
        assert kept in html, kept
    css = _read("myemail/frontend/styles.css")
    assert "me__filter" not in css and "me__count" not in css and "me__uicount" not in css


@pytest.mark.parametrize("page", [
    "directory/frontend/index.html", "directory/frontend/record.html", "users/frontend/index.html",
    "users/frontend/contact-links.html", "users/frontend/health.html", "frontend/shared/template-editor.html",
    "myemail/frontend/index.html"])
def test_nothing_sits_below_a_converted_grid(page):
    html = _read(page)
    for gone in ("&lsaquo; Prev", ">Previous<", "Next &rsaquo;", ">Next<", "pager"):
        assert gone not in html, gone


# --- "Not set": the records with no value (#137, ruling FC4) -----------------------------

def test_a_directory_turns_not_set_into_an_is_empty_condition():
    """The blank request reaches the CRM as "is empty": a several-value field
    as an empty list or a list holding one blank, a one-value field as null
    or an empty text; beside real values it is one "or". A filter the grid
    does not declare is still refused, staff-only or not."""
    from core.grid_filters import NOT_SET
    cfg = MENTORS.__class__(**{**MENTORS.__dict__, "filters": MENTORS.filters + ("clientPreferences",)})
    crm = _MentorCrm()
    asyncio.run(directory.list_records(
        crm, cfg, applied_filters={"mentorStatus": [NOT_SET], "industryExperience": [NOT_SET, "Retail"],
                                   "clientPreferences": [NOT_SET], "bogus": [NOT_SET], "acceptingNewClients": True}))
    where = crm.wheres[0]
    empty_status = {"type": "or", "value": [{"type": "isNull", "attribute": "mentorStatus"},
                                            {"type": "equals", "attribute": "mentorStatus", "value": ""}]}
    empty_industry = {"type": "or", "value": [{"type": "arrayIsEmpty", "attribute": "industryExperience"},
                                              {"type": "arrayAnyOf", "attribute": "industryExperience", "value": [""]}]}
    assert empty_status in where
    assert {"type": "or", "value": [{"type": "arrayAnyOf", "attribute": "industryExperience", "value": ["Retail"]},
                                    empty_industry]} in where
    assert {"type": "isTrue", "attribute": "acceptingNewClients"} in where
    text = repr(where)
    assert "clientPreferences" not in text and "bogus" not in text, "an undeclared filter never reaches the CRM"
    assert NOT_SET not in text, "the reserved value itself is never sent to the CRM"
    # Real values with it on a one-value field, and it alone on a several-value field.
    crm = _MentorCrm()
    asyncio.run(directory.list_records(crm, cfg, applied_filters={"mentorStatus": ["Active", NOT_SET],
                                                                 "industryExperience": [NOT_SET]}))
    assert {"type": "or", "value": [{"type": "in", "attribute": "mentorStatus", "value": ["Active"]}, empty_status]} in crm.wheres[0]
    assert empty_industry in crm.wheres[0]


def test_a_directory_reads_not_set_with_no_setting():
    """The FILTER_FORMS switch is removed (#137, task 3): with the settings
    as a new system has them, the blank request reaches the CRM as "is
    empty", and the reserved value itself is never sent."""
    from core import grid_filters
    assert not hasattr(grid_filters, "on")
    crm = _MentorCrm()
    asyncio.run(directory.list_records(crm, MENTORS, applied_filters={"mentorStatus": [grid_filters.NOT_SET]}))
    text = repr(crm.wheres[0])
    assert "isNull" in text and grid_filters.NOT_SET not in text


def test_the_directories_ask_the_server_which_filters_have_a_blank_record():
    """The page asks through the shared toolbar, one read of its own list per
    list filter; a Yes or No field never offers "Not set"."""
    js = _read("directory/frontend/app.js")
    assert "grid.bar.askNotSet(f.key, function (blank) {" in js
    assert 'applied[f.key] = [blank];' in js and 'pageSize: "1"' in js
    assert 'if (f.type === "bool") return;' in js
    assert 'kind: "one", why: "yes-no", param: f.key, notSet: false,' in js
    assert "__cbm_not_set__" not in js, "the page never writes the reserved value itself"


def test_the_templates_list_finds_the_templates_with_no_category():
    from core.config import Settings
    from core.grid_filters import NOT_SET
    crm = _TemplateCrm()
    asyncio.run(template_editor.list_page(crm, category_id=NOT_SET, limit=1, settings=Settings(_env_file=None)))
    assert crm.calls[0]["where"] == [{"type": "isNull", "attribute": "categoryId"}], "with no setting (#137, task 3)"

    class NoCategory(_TemplateCrm):
        async def metadata(self, key):
            return {"attachments": {}}
    crm = NoCategory()
    asyncio.run(template_editor.list_page(crm, category_id=NOT_SET, settings=Settings(_env_file=None)))
    assert not crm.calls[0].get("where"), "a CRM whose templates have no category is asked nothing about it"
    js = _read("frontend/shared/template-editor.js")
    assert 'grid.bar.askNotSet("category", function (blank) {' in js and "__cbm_not_set__" not in js


# --- filters that take several values (#139, task 2; FILTER_SEVERAL) ----------------------

def _dir_filters() -> str:
    return """
var state = { session: { filters: [
  { key: "cCompanyType", label: "Company type", type: "enum", options: ["Client", "Partner", "Sponsor", "Other"] },
  { key: "industry", label: "Industry", type: "multi", options: ["Retail", "Food"] },
  { key: "isActive", label: "Active", type: "bool" } ] } };
var grid = null;
""" + cut("directory/frontend/app.js", "  function dirFilters() {", "  function dirQuery(page) {")


def test_a_directory_field_with_one_value_takes_several_and_reaches_the_server_as_a_list():
    """The Workspace Directories need no server change: the page sends each
    filter as a list whether it holds one text or several, and
    ``directory.service._where`` already reads a list ("in")."""
    off, on = both(_dir_filters(), """
const filters = dirFilters(), m = B.model(filters);
grid = { bar: { params: () => m.params() } };
out = { kinds: filters.map(f => [f.key, f.kind, f.was || "", f.why || ""]) };
m.set("cCompanyType", one("Partner")); m.set("isActive", "yes");
out.single = [m.get("cCompanyType"), dirApplied()];
if (MANY) {
  m.set("cCompanyType", ["Client", "Partner"]); out.two = dirApplied();
  m.set("cCompanyType", ["Client", B.NOT_SET]); out.blank = dirApplied().cCompanyType;
  m.set("cCompanyType", ["Client", "Partner", "Sponsor", "Other"]); out.every = dirApplied();
  m.set("cCompanyType", ["Client", "Nonsense"]); out.junk = dirApplied().cCompanyType;
}
""")
    kinds = [["cCompanyType", "several", "one", ""], ["industry", "several", "", ""], ["isActive", "one", "", "yes-no"]]
    assert off["kinds"] == on["kinds"] == kinds
    sent = {"cCompanyType": ["Partner"], "isActive": True}
    assert off["single"] == ["Partner", sent], "off: one text, sent as the list of one the server read at v0.486.0"
    assert on["single"] == [["Partner"], sent], "on: one tick sends the same request"
    assert on["two"] == {"cCompanyType": ["Client", "Partner"], "isActive": True}
    assert on["blank"] == ["Client", "__cbm_not_set__"], '"Not set" rides in the same list'
    assert on["every"] == {"isActive": True}, "every box ticked is no filter: nothing is sent (UI-31)"
    assert on["junk"] == ["Client"], "a value outside the CRM's list is never sent"


class _WhereCfg:
    entity = "Account"


def test_the_directory_server_already_reads_one_value_or_several():
    """No server file changed. A field holding one value is matched "in" the
    list; one value in a list is what the page sent before; an undeclared
    name is still never applied."""
    from core.grid_filters import NOT_SET

    types = {"cCompanyType": "enum", "industry": "multi", "isActive": "bool"}

    def where(applied):
        return directory._where(_WhereCfg(), "", applied, types, ["name"])

    one = where({"cCompanyType": ["Partner"]})
    assert one == [{"type": "in", "attribute": "cCompanyType", "value": ["Partner"]}]
    assert where({"cCompanyType": "Partner"}) == one, "one text and a list of one are the same condition"
    assert where({"cCompanyType": ["Client", "Partner"]}) == [
        {"type": "in", "attribute": "cCompanyType", "value": ["Client", "Partner"]}]
    blank = where({"cCompanyType": ["Client", NOT_SET]})
    assert len(blank) == 1 and blank[0]["type"] == "or", '"Not set" beside a value is "or"'
    assert where({"cCompanyType": ["Client"], "secretField": ["x"]}) == [
        {"type": "in", "attribute": "cCompanyType", "value": ["Client"]}], "a filter the grid does not declare is refused"


LINK_ROWS = """
const logins = [
  { id: 1, state: "linked", differences: [{ label: "Phone" }] }, { id: 2, state: "linked", differences: [] },
  { id: 3, state: "to_link", differences: [] }, { id: 4, state: "unlinkable", differences: [{ label: "Name" }] }];
"""


def test_logins_and_their_contacts_show_takes_one_value_off_and_any_ticked_choice_on():
    """Showed every login before, so the filter did nothing: a list matched
    neither choice and the test fell through to `return true`."""
    code = LINK_ROWS + cut("users/frontend/contact-links.js", "  var SHOW_VIEWS = [", "  function rowText(r)")
    off, on = both(code, """
const open = B.model(LINK_FILTERS);
out = { start: [open.get("show"), shown(open, logins), open.hasStart()],
        single: each(LINK_FILTERS, "show", ["differs", "unlinked"], logins) };
if (MANY) {
  const m = pick(LINK_FILTERS, "show", ["differs", "unlinked"]);
  out.both = [shown(m, logins), m.names()];
  m.clear(); out.cleared = m.get("show");
}
""")
    single = {"differs": [1, 4], "unlinked": [3, 4]}
    assert off["start"] == ["differs", [1, 4], True], "opens on the logins that differ"
    assert on["start"] == [["differs"], [1, 4], True], "opens with Differs from its Contact ticked"
    assert off["single"] == on["single"] == single
    # Both boxes ticked still filters: the choices are views that do not cover
    # every login (ruling FM5; tests/test_filter_several_views.py).
    assert on["both"] == [[1, 3, 4], ["Show"]]
    assert on["cleared"] == ["differs"], "Clear returns there"


INBOX_ROWS = """
const mail = [{ id: 1, unread: true }, { id: 2, awaitingReply: true }, { id: 3 }, { id: 4, unread: true, awaitingReply: true }];
"""


def test_my_emails_show_takes_one_value_off_and_any_ticked_choice_on():
    """Showed every conversation before, so the filter did nothing."""
    code = INBOX_ROWS + cut("myemail/frontend/app.js", "  var SHOW_VIEWS = [", "  // The rows carry markers")
    off, on = both(code, """
out = { single: each(INBOX_FILTERS, "show", ["unread", "awaiting"], mail),
        test: INBOX_FILTERS[0].test(mail[2], MANY ? ["unread", "awaiting"] : "unread") };
if (MANY) {
  const m = pick(INBOX_FILTERS, "show", ["unread", "awaiting"]);
  out.both = [shown(m, mail), m.names()];
  out.fits = mail.map(r => INBOX_FILTERS[0].test(r, ["unread", "awaiting"]));
}
""")
    assert off["single"] == on["single"] == {"unread": [1, 4], "awaiting": [2, 4]}
    assert off["test"] is False and on["test"] is False, "a conversation that fits no ticked choice does not pass the test"
    assert on["fits"] == [True, True, False, True], "the test itself passes a conversation that fits either"
    # Both boxes ticked still filters: the choices are views that do not cover
    # every conversation (ruling FM5; tests/test_filter_several_views.py).
    assert on["both"] == [[1, 2, 4], ["Show"]]
