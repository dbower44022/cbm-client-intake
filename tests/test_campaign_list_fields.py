"""The catalogue of fields a marketing list may use, and where the CRM's
database keeps each (#141, task 2): ``campaigns/list_fields.py``.

No test here reaches a CRM or a database. The naming rule was also checked
against a real one: on a throwaway local EspoCRM 10.1.5 and MariaDB 11.4,
every table and column this module worked out existed, was readable by the
database user ``scripts/crm_db_reader.py`` makes, and every link agreed with
the CRM's own converted definition (the report of task 2).
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from campaigns import audience, list_fields
from campaigns.list_fields import Catalogue, ListFieldError
from core.config import Settings, get_settings
from tests.list_query_fakes import DEFS, FakeCrm, settings

ROOT = Path(__file__).resolve().parent.parent


def _cat(withheld: str = "", crm: FakeCrm | None = None) -> Catalogue:
    return Catalogue(crm or FakeCrm(), settings(withheld))


# --- EspoCRM's naming rule ---------------------------------------------------

@pytest.mark.parametrize("name, written", [
    ("Contact", "contact"), ("CProspect", "c_prospect"), ("CClientProfile", "c_client_profile"),
    ("cFunnelStage", "c_funnel_stage"), ("leadStatus", "lead_status"), ("accountId", "account_id"),
    ("cBMSponsorManager", "c_b_m_sponsor_manager"), ("addressPostalCode", "address_postal_code"),
    ("entityTeam", "entity_team"), ("field2Name", "field2_name"),
])
def test_a_name_is_written_as_the_crm_writes_it(name, written):
    assert list_fields.underscore(name) == written


@pytest.mark.parametrize("name", ["", "bad name", "x`y", "a.b", "a;b", "1abc", "naïve", "a-b", None, 7,
                                  "x`; DROP TABLE contact; --"])
def test_a_name_this_module_will_not_write_is_none(name):
    assert list_fields.underscore(name) is None


def test_the_joining_table_named_by_nothing_is_the_two_records_sorted():
    assert list_fields._joining_name("Contact", "Account") == "accountContact"
    assert list_fields._joining_name("CEngagement", "Contact") == "cEngagementContact"


# --- what is offered, and how each is kept ----------------------------------

async def test_a_label_the_crm_keeps_escaped_is_read_as_plain_text_once():
    """Entity Manager keeps a typed apostrophe as ``&#039;`` (#168)."""
    crm = FakeCrm()
    crm.words["Contact"]["links"]["account"] = "People&#039;s company entries"
    crm.words["Contact"]["fields"]["cFunnelStage"] = "R&amp;D &lt;stage&gt; &amp;#039;"
    crm.words["Global"]["scopeNames"]["Contact"] = "Person&#039;s record"
    rec = await _cat(crm=crm).record("Contact")
    assert rec.label == "Person's record"
    assert rec.fields["cFunnelStage"].label == "R&D <stage> &#039;"
    assert rec.links["account"].label == "People's company entries"
    # The curated short list, which the page shows with either switch.
    class Asked:
        async def i18n(self, scope):       # one record's words, at the top
            return crm.words[scope]

    assert (await audience._labels(Asked(), "Contact"))["cFunnelStage"] == "R&D <stage> &#039;"


async def test_two_links_with_one_label_to_one_record_are_told_apart():
    """A company's two links to Partner Profile read alike in the builder (#180)."""
    crm = FakeCrm()
    links = crm.defs["Account"]["links"]
    links["first"] = {"type": "hasMany", "entity": "CPartnerProfile", "foreign": "partnerCompany"}
    links["second"] = {"type": "hasMany", "entity": "CPartnerProfile", "foreign": "hostCompany"}
    crm.defs["CPartnerProfile"]["links"]["hostCompany"] = {"type": "belongsTo", "entity": "Account", "foreign": "second"}
    words = crm.words["Account"]["links"]
    words["first"] = words["second"] = "Partner Profile"
    crm.words["CPartnerProfile"] = {"links": {"partnerCompany": "Partner Company", "hostCompany": "Host Company"}}
    async def labels():
        rec = await _cat(crm=crm).record("Account")
        return rec.links["first"].label, rec.links["second"].label, rec.links["contacts"].label
    assert await labels() == ("Partner Profile (as Partner Company)", "Partner Profile (as Host Company)", "Contacts")
    # The far ends read alike too: how many there are, and last the link's own name.
    crm.words["CPartnerProfile"]["links"]["hostCompany"] = "Partner Company"
    first, second, _ = await labels()
    assert (first, second) == ("Partner Profile (First)", "Partner Profile (Second)")
    links["second"].update(type="belongsTo")
    assert (await labels())[:2] == ("Partner Profile (several)", "Partner Profile (one)")


async def test_every_stored_field_type_is_offered_with_where_it_is_kept():
    rec = await _cat().record("CProspect")
    assert rec.table == "c_prospect" and rec.label == "Lead"
    got = {n: (f.type, f.family, f.store, f.column) for n, f in rec.fields.items()}
    assert got == {
        "name": ("varchar", "text", "column", "name"),
        "leadStatus": ("enum", "choice", "column", "lead_status"),
        "industry": ("varchar", "text", "column", "industry"),
        "notes": ("text", "text", "column", "notes"),
        "body": ("wysiwyg", "text", "column", "body"),
        "score": ("int", "number", "column", "score"),
        "fit": ("float", "number", "column", "fit"),
        "amount": ("currency", "number", "column", "amount"),
        "amountCurrency": ("enum", "choice", "column", "amount_currency"),
        "isHot": ("bool", "bool", "column", "is_hot"),
        "seenOn": ("date", "date", "column", "seen_on"),
        "qualifiedAt": ("datetime", "date", "column", "qualified_at"),
        "meetAt": ("datetimeOptional", "date", "column", "meet_at"),
        "tags": ("multiEnum", "multi", "json", "tags"),
        "checks": ("checklist", "multi", "json", "checks"),
        "things": ("array", "multi", "json", "things"),
        "website": ("url", "text", "column", "website"),
        "email": ("email", "text", "address", ""),
        "emailIsOptedOut": ("bool", "bool", "flag", "opt_out"),
        "emailIsInvalid": ("bool", "bool", "flag", "invalid"),
        "phone": ("phone", "text", "address", ""),
        "phoneIsOptedOut": ("bool", "bool", "flag", "opt_out"),
        "refNumber": ("number", "text", "column", "ref_number"),
        "serial": ("autoincrement", "number", "column", "serial"),
        "mailingAddressCity": ("varchar", "text", "column", "mailing_address_city"),
        "sameAsStatus": ("enum", "choice", "column", "same_as_status"),
        "promotedContact": ("link", "link", "link", "promoted_contact_id"),
        "cBMOwner": ("link", "link", "link", "c_b_m_owner_id"),
        "createdAt": ("datetime", "date", "column", "created_at"),
        "privateNote": ("text", "text", "column", "private_note"),
    }
    assert rec.fields["email"].address == "email" and rec.fields["phoneIsOptedOut"].address == "phone"
    assert rec.fields["promotedContact"].target == "Contact"
    assert rec.fields["leadStatus"].options == ("Unqualified", "Qualified", "Disqualified")
    assert rec.fields["sameAsStatus"].options == rec.fields["leadStatus"].options   # options kept on another field


async def test_what_is_never_offered_and_why():
    rec = await _cat().record("CProspect")
    assert {n: rec.hidden[n] for n in DEFS["CProspect"]["fields"] if n in rec.hidden} == {
        "amountConverted": "not stored", "computed": "not stored", "helper": "not stored",
        "switchedOff": "not stored",
        "externalId": "identifier",
        "resetToken": "not granted", "passwordHint": "not granted",
        "picture": "type", "teams": "type", "parent": "type", "mailingAddress": "type",
        "bad name": "name", "x`; DROP TABLE contact; --": "name",
    }
    contact = await _cat().record("Contact")
    assert contact.hidden["title"] == "not stored"      # read from another table by the CRM, never a column
    assert contact.hidden["name"] == "type"             # a person's name is first name and last name
    user = await _cat().record("User")
    assert set(user.fields) == {"userName", "defaultTeam"}   # never the password, never the key
    assert user.hidden["apiKey"] == "not granted" and user.hidden["password"] == "type"


async def test_a_record_the_database_user_cannot_read_is_no_record():
    cat = _cat()
    assert await cat.record("AuthToken") is None       # never granted
    assert await cat.record("Preferences") is None     # not kept as one row a record
    assert await cat.record("Missing") is None         # the CRM does not describe it
    assert await cat.record("x`; DROP") is None


async def test_a_field_is_named_by_the_crms_label_never_by_its_internal_name():
    cat = _cat()
    rec = await cat.record("Contact")
    assert rec.fields["cFunnelStage"].label == "Funnel stage"
    assert rec.fields["cMarketingOptIn"].label == "Marketing opt in"     # no label in the CRM: made readable
    assert rec.links["account"].label == "Company"
    found = await cat.resolve("client", "engagementClient.linkedCompany.cIndustrySector")
    assert found.label == "Client profile → Company → Industry sector"
    entry = rec.fields["cContactType"].entry()
    assert entry["options"] == ["Client", "Mentor", "Prospect", audience.NO_TYPE] and entry["noTypeLabel"] == "No type"
    assert [o["op"] for o in entry["operators"]] == [o for o, _ in audience.OPERATORS["multi"]]


# --- links, by EspoCRM's link converters --------------------------------------

async def test_each_kind_of_link_as_the_columns_that_join_the_records():
    cat = _cat()
    lead, contact = await cat.record("CProspect"), await cat.record("Contact")
    profile, account = await cat.record("CClientProfile"), await cat.record("Account")

    h = lead.links["promotedContact"]            # the key is on this record
    assert (h.kind, h.many, h.source_table, h.target_table, h.key) == \
        ("belongsTo", False, "c_prospect", "contact", "promoted_contact_id")
    h = profile.links["linkedCompany"]           # one record, the key on the OTHER record
    assert (h.kind, h.many, h.target_table, h.key) == ("hasOne", False, "account", "c_client_profile_id")
    h = lead.links["touches"]                    # many records, the key on the other record
    assert (h.kind, h.many, h.target_table, h.key) == ("hasMany", True, "c_touch", "prospect_id")
    h = lead.links["cTouchesChildren"]           # children of records of several types
    assert (h.kind, h.many, h.key, h.type_column) == ("hasChildren", True, "parent_id", "parent_type")
    h = lead.links["events"]                     # a named joining table
    assert (h.kind, h.many, h.mid_table, h.mid_near, h.mid_far, h.mid_where) == \
        ("manyMany", True, "c_prospect_c_event", "c_prospect_id", "c_event_id", ())
    h = contact.links["accounts"]                # a joining table nothing names
    assert (h.mid_table, h.mid_near, h.mid_far) == ("account_contact", "contact_id", "account_id")
    assert (account.links["contacts"].mid_near, account.links["contacts"].mid_far) == ("account_id", "contact_id")
    h = lead.links["teams"]                      # the CRM's shared joining table for teams
    assert (h.kind, h.mid_table, h.mid_near, h.mid_far, h.mid_where) == \
        ("manyMany", "entity_team", "entity_id", "team_id", (("entity_type", "CProspect"),))


async def test_a_record_joined_to_itself_keeps_its_two_sides_apart():
    cat = _cat()
    contact, lead = await cat.record("Contact"), await cat.record("CProspect")
    # the CRM states the two columns
    assert (contact.links["cMentorOf"].mid_near, contact.links["cMentorOf"].mid_far) == ("left_id", "right_id")
    assert (contact.links["cMentoredBy"].mid_near, contact.links["cMentoredBy"].mid_far) == ("right_id", "left_id")
    # the CRM states none: the later name of the two links is "left"
    assert (lead.links["relatedTo"].mid_near, lead.links["relatedTo"].mid_far) == ("left_id", "right_id")
    assert (lead.links["relatedProspects"].mid_near, lead.links["relatedProspects"].mid_far) == ("right_id", "left_id")
    assert lead.links["relatedTo"].mid_table == "c_prospect_c_prospect"


async def test_a_link_a_list_cannot_follow_is_not_a_link():
    lead = await _cat().record("CProspect")
    for name in ("parent", "tokens", "preferences", "switchedOff", "nowhere", "x`; DROP"):
        assert name not in lead.links, name


async def test_every_name_handed_out_is_one_the_query_may_hold():
    cat = _cat()
    for entity in DEFS:
        rec = await cat.record(entity)
        if rec is None:
            continue
        names = [rec.table] + [f.table for f in rec.fields.values()] + [f.column for f in rec.fields.values() if f.column]
        for h in rec.links.values():
            names += [h.source_table, h.target_table] + [n for n in (h.key, h.type_column, h.mid_table, h.mid_near, h.mid_far) if n]
            names += [c for c, _ in h.mid_where]
        for name in names:
            assert list_fields._IDENT.match(name), (entity, name)
            assert list_fields.readable_table(name) or name not in list_fields.NEVER_TABLES


# --- a condition's field -----------------------------------------------------

async def test_a_field_one_two_and_three_links_away():
    cat = _cat()
    here = await cat.resolve("client", "engagementStatus")
    assert here.hops == () and not here.many
    one = await cat.resolve("client", "engagementClient.industrySector")
    two = await cat.resolve("client", "engagementClient.linkedCompany.cIndustrySector")
    three = await cat.resolve("client", "engagementClient.linkedCompany.createdBy.userName")
    assert [len(r.hops) for r in (one, two, three)] == [1, 2, 3]
    assert [h.kind for h in three.hops] == ["belongsTo", "hasOne", "belongsTo"]
    assert (three.field.entity, three.field.table, three.field.column) == ("User", "user", "user_name")
    assert not three.many
    entry = two.entry()
    assert entry["field"] == "engagementClient.linkedCompany.cIndustrySector" and entry["leaf"] == "cIndustrySector"
    assert entry["leafEntity"] == "Account" and [h["link"] for h in entry["hops"]] == ["engagementClient", "linkedCompany"]


async def test_four_links_away_is_refused():
    with pytest.raises(ListFieldError, match="at most 3 links"):
        await _cat().resolve("client", "engagementClient.linkedCompany.createdBy.defaultTeam.name")


async def test_a_link_to_many_records_is_marked_many():
    found = await _cat().resolve("client", "engagementContacts.cFunnelStage")
    assert found.many and found.hops[0].kind == "manyMany"
    assert (await _cat().resolve("lead", "promotedContact.account.cIndustrySector")).many is False


@pytest.mark.parametrize("name", [
    "nope", "", ".", "a..b", "promotedContact", "promotedContact.", "promotedContact.nope", "nope.name",
    "computed", "externalId", "resetToken", "picture", "tokens.token", "preferences.timeZone", "parent.name",
    "cBMOwner.password", "cBMOwner.apiKey", "bad name", "x`; DROP TABLE contact; --",
    "name; DROP TABLE contact", "name` OR 1=1 -- ", "lead_status", "c_prospect.name", "1 OR 1=1",
])
async def test_a_field_that_is_not_offered_is_refused_in_words(name):
    cat = _cat()
    if name == "promotedContact":      # a link field IS a field: only what is beyond it is tested here
        assert (await cat.resolve("lead", name)).field.store == "link"
        return
    with pytest.raises(ListFieldError, match="not offered for leads"):
        await cat.resolve("lead", name)


async def test_an_unknown_kind_of_member_is_refused():
    with pytest.raises(ListFieldError):
        await _cat().resolve("mentor", "name")
    assert issubclass(ListFieldError, audience.AudienceError)


# --- the setting "Campaign list withheld fields" (LF7) ------------------------

async def test_a_withheld_field_is_never_offered_however_it_is_reached():
    cat = _cat("contact: description; client: engagementClient.annualRevenueRange")
    contact = await cat.record("Contact")
    assert "description" not in contact.fields and contact.hidden["description"] == "withheld"
    assert (await cat.record("CClientProfile")).hidden["annualRevenueRange"] == "withheld"
    for kind, name in (("contact", "description"), ("lead", "promotedContact.description"),
                       ("client", "engagementContacts.description"),
                       ("client", "engagementClient.annualRevenueRange")):
        with pytest.raises(ListFieldError, match="not offered"):
            await cat.resolve(kind, name)
    whole = json.dumps(await cat.describe())
    assert '"description"' not in whole and "annualRevenueRange" not in whole
    # and with the setting empty, both are offered
    assert (await _cat().resolve("lead", "promotedContact.description")).field.column == "description"


async def test_a_withheld_link_field_closes_the_link_it_names():
    cat = _cat("lead: promotedContact")
    lead = await cat.record("CProspect")
    assert "promotedContact" not in lead.fields and "promotedContact" not in lead.links
    with pytest.raises(ListFieldError):
        await cat.resolve("lead", "promotedContact.cFunnelStage")
    assert (await cat.resolve("client", "engagementContacts.cFunnelStage")).field.name == "cFunnelStage"


async def test_the_setting_is_written_as_campaign_list_fields_is():
    assert list_fields.parse_withheld("lead: privateNote, notes; contact: account.cIndustrySector\nfunder: name") == {
        "lead": ["privateNote", "notes"], "contact": ["account.cIndustrySector"], "funder": ["name"]}
    assert list_fields.parse_withheld("") == {} and list_fields.parse_withheld("nonsense") == {}
    cat = _cat("lead: privateNote, nope; contact: account.cIndustrySector; mentor: name")
    assert await cat.withheld() == frozenset({("CProspect", "privateNote"), ("Account", "cIndustrySector")})
    # a name the CRM lacks withholds nothing at run time; Save refuses it
    assert await list_fields.check_withheld(FakeCrm(), "lead: privateNote; contact: account.cIndustrySector") == []
    problems = await list_fields.check_withheld(FakeCrm(), "lead: nope, promotedContact.nope; mentor: name; client: x`y")
    assert len(problems) == 4 and "lead: nope is not a field in the CRM" in problems[0]
    assert "unknown record type mentor" in " ".join(problems)


async def test_a_setting_may_name_a_field_that_is_not_offered():
    # Withholding a field the CRM works out, or a link to many, is harmless and accepted.
    assert await list_fields.check_withheld(FakeCrm(), "contact: title, cEngagements; lead: computed") == []


# --- the whole catalogue ----------------------------------------------------

async def test_the_catalogue_holds_each_record_once_and_only_what_is_in_reach():
    crm = FakeCrm()
    d = await Catalogue(crm, settings()).describe()
    assert d["maxLinks"] == 3
    assert {t: v["entity"] for t, v in d["types"].items()} == {
        "lead": "CProspect", "contact": "Contact", "client": "CEngagement", "partner": "CPartnerProfile",
        "funder": "CSponsorProfile"}
    assert all(v["available"] for v in d["types"].values())
    assert set(d["records"]) == {"CProspect", "Contact", "Account", "CEngagement", "CClientProfile",
                                 "CPartnerProfile", "CSponsorProfile", "CEvent", "CTouch", "User", "Team"}
    json.dumps(d)                                             # a page can be sent it
    for rec in d["records"].values():
        assert all(link["entity"] in d["records"] for link in rec["links"])
        assert all(f["label"] and f["operators"] for f in rec["fields"])
    lead = d["records"]["CProspect"]
    assert {"link": "events", "label": "Events", "entity": "CEvent", "many": True} in lead["links"]
    # each record's description is read once, the words once
    assert len([k for k in crm.asked if k == "entityDefs.Contact"]) == 1
    assert len([k for k in crm.asked if k.startswith("i18n:")]) == 1
    only = await list_fields.catalogue(FakeCrm(), settings(), types=["funder"])
    assert set(only["records"]) == {"CSponsorProfile", "User", "Team"} and set(only["types"]) == {"funder"}


async def test_a_crm_that_cannot_be_read_offers_nothing_and_does_not_raise():
    class Broken:
        async def metadata(self, key):
            raise RuntimeError("the CRM is down")

    d = await list_fields.catalogue(Broken(), settings())
    assert d["records"] == {} and not any(v["available"] for v in d["types"].values())
    with pytest.raises(ListFieldError):
        await Catalogue(Broken(), settings()).resolve("lead", "name")


# --- one source of truth with the database user's grants ------------------------

def _server_script():
    spec = importlib.util.spec_from_file_location("crm_db_reader", ROOT / "scripts/crm_db_reader.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_what_is_never_read_is_what_the_database_user_is_never_granted():
    script = _server_script()
    assert list_fields.NEVER_TABLES == frozenset(script.NEVER_TABLES)
    assert list_fields.SECRET_COLUMN.pattern == script.SECRET_COLUMN.pattern
    assert list_fields.SECRET_COLUMN.flags == script.SECRET_COLUMN.flags
    assert list_fields.SECRET_TABLE.pattern == script.SECRET_TABLE.pattern
    assert list_fields.SECRET_TABLE.flags == script.SECRET_TABLE.flags


def test_the_fixed_tables_this_module_names_are_ones_the_database_user_reads():
    script = _server_script()
    described = {}
    columns = {}
    for where in list_fields.ADDRESS_TABLES.values():
        for table, cols in ((where.table, ["id", "deleted", where.value, "opt_out", "invalid"]),
                            (where.join, ["entity_id", "entity_type", "deleted", "primary", where.key])):
            described[table], columns[table] = table, cols
    described["entity_team"], columns["entity_team"] = "(joins) entityTeam", ["entity_id", "team_id", "entity_type", "deleted"]
    plan = script.make_plan(described, columns)
    assert sorted(plan["whole"]) == sorted(described) and not plan["partial"] and not plan["never"]


# --- the setting, declared ------------------------------------------------------

KEY = "campaign_list_withheld_fields"


def test_the_setting_is_declared_registered_placed_and_in_the_fixture(monkeypatch):
    from core.settings_areas import PLACEMENT
    from core.settings_registry import BY_KEY, is_editable, is_secret

    monkeypatch.delenv(KEY.upper(), raising=False)
    get_settings.cache_clear()
    assert get_settings().campaign_list_withheld_fields == Settings.model_fields[KEY].default
    get_settings.cache_clear()
    assert KEY in Settings.model_fields and is_editable(KEY) and not is_secret(KEY)
    spec, fields = BY_KEY[KEY], BY_KEY["campaign_list_fields"]
    assert spec.label == "Campaign list withheld fields" and spec.kind == fields.kind == "text"
    assert spec.group == fields.group and not spec.restart
    assert spec.component == "both"                                       # the worker runs lists too
    assert PLACEMENT[KEY] == PLACEMENT["campaign_list_fields"] == ("Marketing Management", "Campaign lists")
    fixture = json.loads((ROOT / "tests/fixtures/setup_payload_before_integrations.json").read_text())
    rows = [s for g in fixture["groups"] for s in g["settings"]]
    keys = [s["key"] for s in rows]
    assert keys.index(KEY) == keys.index("campaign_list_fields") + 1     # registry order
    row = rows[keys.index(KEY)]
    assert row["help"] == spec.help and row["label"] == spec.label and row["secret"] is False


def test_the_starting_value_is_the_sixteen_fields_cleveland_settled():
    """141.19 and 141.21, copied from Cleveland's saved value."""
    parsed = list_fields.parse_withheld(Settings.model_fields[KEY].default)
    assert parsed == {"client": [
        "mentorProfile.clientPreferences", "engagementNotes", "engagementSessions.sessionNotes",
        "engagementSessions.nextSteps", "engagementSessions.sessionTranscription", "engagementSessions.sessionAiSummary",
        "conversations.summary", "conversations.actionItems", "conversations.communications.bodyCleaned",
        "conversations.communications.snippet", "description", "mentorProfile.mentorStatusNotes",
        "mentorProfile.onboardingNotes", "mentorProfile.declinedReason", "mentorProfile.rejectionReason",
        "mentorProfile.felonyConfiction"]}
    assert all(list_fields._CRM_NAME.match(part) for name in parsed["client"] for part in name.split("."))


@pytest.mark.parametrize("saved", ["lead: privateNote", ""])
def test_a_chapters_own_saved_value_is_kept(saved, monkeypatch):
    """A value saved at System Settings, an empty one too, replaces the starting value."""
    from core import config

    monkeypatch.delenv(KEY.upper(), raising=False)
    config.apply_overrides({})
    get_settings.cache_clear()
    try:
        config.apply_overrides({KEY: saved})
        assert getattr(get_settings(), KEY) == saved
    finally:
        config.apply_overrides({})
    assert getattr(get_settings(), KEY) == Settings.model_fields[KEY].default


async def test_save_checks_the_setting_against_the_crm(monkeypatch):
    from setup import verify

    probe = verify._probe_campaign_list_withheld_fields
    assert (await probe(KEY, "  ")).outcome == verify.OK
    assert (await probe(KEY, "no colon here")).outcome == verify.FAILED
    assert (await probe(KEY, "mentor: name")).outcome == verify.FAILED
    assert (await probe(KEY, "lead: notes")).outcome == verify.UNKNOWN            # no CRM in a test: dry run

    from core import config, espo

    live = SimpleSettings()
    monkeypatch.setattr(config, "get_settings", lambda: live)
    monkeypatch.setattr(espo, "EspoClient", lambda *a, **k: FakeCrm())
    ok = await probe(KEY, "lead: privateNote; contact: account.cIndustrySector")
    assert ok.outcome == verify.OK and "lead 1" in ok.detail and "contact 1" in ok.detail
    bad = await probe(KEY, "lead: privateNote, nope")
    assert bad.outcome == verify.FAILED and "lead: nope is not a field in the CRM" in bad.detail


class SimpleSettings:
    espo_dry_run = False
    espo_api_key = "k"
    espo_base_url = "https://crm.example"


# --- nothing calls the new modules yet (the plan, task 2: "Switch") ------------

def test_only_the_list_engine_calls_the_new_modules():
    # The lists API reads a list's own columns (task 5).
    allowed = {"campaigns/audience.py", "campaigns/lists_router.py", "campaigns/list_fields.py", "campaigns/audience_sql.py", "scripts/compare_list_engines.py",
               "setup/verify.py"}       # System Settings checks the setting's names on Save
    hits = []
    for path in ROOT.rglob("*.py"):
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith((".venv/", "tests/")) or rel in allowed:
            continue
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if ("import" in line and ("audience_sql" in line or "list_fields" in line.replace("campaign_list_", ""))):
                hits.append(rel)
    assert hits == []
    verify_text = (ROOT / "setup/verify.py").read_text()
    assert "audience_sql" not in verify_text and "crm_db.query" not in verify_text


# --- the descriptions are read together and kept between requests ---------------

class KeptCrm(FakeCrm):
    """A CRM read as the application reads it: under the organisation-wide
    key, from a process that keeps what it reads."""

    def __init__(self, headers: dict | None = None, base: str = "https://crm.example/api/v1"):
        super().__init__()
        self._base, self._headers = base, headers or {"X-Api-Key": "k"}
        self.now = self.most = 0
        self.broken: set[str] = set()

    async def metadata(self, key: str):
        self.now += 1
        self.most = max(self.most, self.now)
        await asyncio.sleep(0)
        self.now -= 1
        if key in self.broken:
            self.asked.append(key)
            raise RuntimeError("no answer")
        return await super().metadata(key)


@pytest.fixture
def keeping(monkeypatch):
    clock = SimpleNamespace(at=1000.0)
    monkeypatch.setattr(list_fields.espo, "_metadata_ttl", lambda: 60.0)
    monkeypatch.setattr(list_fields.time, "monotonic", lambda: clock.at)
    list_fields.forget_kept()
    yield clock
    list_fields.forget_kept()


async def test_the_descriptions_are_read_together_a_few_at_a_time(keeping):
    crm = KeptCrm()
    await Catalogue(crm, settings()).describe()
    assert 1 < crm.most <= list_fields.READS_AT_ONCE
    assert len(crm.asked) == len(set(crm.asked))                 # each once
    # Reading ahead leaves nothing for the lookups to ask one by one.
    crm.asked.clear()
    cat = Catalogue(crm, settings())
    await cat.resolve("lead", "promotedContact.account.cClientProfile.industrySector")
    await cat.describe()
    assert crm.asked == []


async def test_a_field_the_crm_gains_shows_within_ten_minutes(keeping):
    crm = KeptCrm()
    await Catalogue(crm, settings()).resolve("lead", "industry")
    crm.defs["CProspect"]["fields"]["brandNew"] = {"type": "varchar"}
    keeping.at += list_fields.KEEP_SECONDS - 1
    with pytest.raises(ListFieldError):
        await Catalogue(crm, settings()).resolve("lead", "brandNew")
    keeping.at += 1
    assert (await Catalogue(crm, settings()).resolve("lead", "brandNew")).field.name == "brandNew"
    assert list_fields.KEEP_SECONDS <= 600


async def test_a_withheld_field_goes_at_once_though_the_descriptions_are_kept(keeping):
    crm = KeptCrm()
    await Catalogue(crm, settings()).resolve("lead", "industry")
    with pytest.raises(ListFieldError):
        await Catalogue(crm, settings("lead: industry")).resolve("lead", "industry")


async def test_kept_per_crm_and_never_from_or_for_a_persons_own_sign_in(keeping):
    await Catalogue(KeptCrm(), settings()).describe()
    for other in (KeptCrm(base="https://other.example/api/v1"), KeptCrm(headers={"Espo-Authorization": "x"})):
        await Catalogue(other, settings()).resolve("lead", "industry")
        assert other.asked
    assert set(list_fields._kept) == {"https://crm.example/api/v1", "https://other.example/api/v1"}


async def test_a_description_that_could_not_be_read_is_asked_for_again(keeping):
    crm = KeptCrm()
    crm.broken = {"entityDefs.Contact"}
    with pytest.raises(ListFieldError):
        await Catalogue(crm, settings()).resolve("lead", "promotedContact.firstName")
    crm.broken = set()
    assert (await Catalogue(crm, settings()).resolve("lead", "promotedContact.firstName")).field.name == "firstName"


async def test_a_script_reads_the_crm_exactly(keeping, monkeypatch):
    monkeypatch.setattr(list_fields.espo, "_metadata_ttl", lambda: 0.0)
    crm = KeptCrm()
    for _ in range(2):
        crm.asked.clear()
        await Catalogue(crm, settings()).resolve("lead", "industry")
        assert crm.asked
    assert list_fields._kept == {}


# --- the short field list from the same descriptions ----------------------------

SHORT = ("lead: leadStatus, industry, promotedContact, promotedContact.account.billingAddressCity, score, noSuchField, "
         "events.eventKind; contact: cContactType, account, emailAddress; "
         "client: engagementStatus, engagementClient.linkedCompany.cIndustrySector")


@pytest.mark.parametrize("setting", ["", SHORT])
async def test_the_short_field_list_is_the_same_whichever_way_it_is_read(keeping, setting):
    today, kept = KeptCrm(), KeptCrm()
    for crm in (today, kept):
        async def rows(entity, **_kw):
            return {"list": [{"id": "1", "name": f"One {entity}"}]}
        crm.list = rows
    s = settings()
    s.campaign_list_fields = setting
    as_today = await audience.catalogue(today, s, direct=False)
    direct = await audience.catalogue(kept, s, direct=True)
    assert audience.is_direct(direct) and dict(direct) == as_today
    assert as_today["lead"]["fields"] and as_today["lead"]["missing"]
    # And a second request asks the CRM for no description at all.
    kept.asked.clear()
    assert dict(await audience.catalogue(kept, s, direct=True)) == as_today
    assert kept.asked == []


async def test_with_the_switch_off_the_short_list_is_read_as_it_always_was(keeping):
    crm = KeptCrm()
    crm.list = None
    s = Settings(campaign_list_fields="lead: leadStatus, promotedContact.firstName; contact: cFunnelStage")
    for _ in range(2):                      # nothing is kept for it here
        crm.asked.clear()
        await audience.catalogue(crm, s, types=["lead", "contact"])
        assert crm.asked == ["i18n:CProspect", "entityDefs.CProspect.fields", "entityDefs.CProspect.links",
                             "entityDefs.Contact.fields", "i18n:Contact", "entityDefs.Contact.fields"]
    assert list_fields._kept == {}
