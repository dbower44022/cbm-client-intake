"""One lead entered by hand (#155, ruling 140; prds/155-new-lead-by-hand-plan.md).

What these prove: a typed lead is the lead the import would have made of the
same row; a name the chapter already holds asks before a second lead is made;
two presses make one lead; a lost answer from the CRM never makes a second; the
endpoint is the Marketing Admin Team's; without the CRM's Lead Source choice it
refuses in words. The tests on a real table run where TEST_DATABASE_URL is set.
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import pytest

from campaigns import config as cfg
from campaigns import hand_entry, imports, postcard, reporting
from campaigns import import_templates as tpl
from campaigns.store import HAND_CLAIM, CampaignStore, HandEntryBusy
from core import sandbox_reset
from core.config import get_settings
from core.espo import EspoError, EspoTransportError
from tests.test_campaign_import_templates import Crm, TemplateStore
from tests.test_campaigns import MARKETING, OUTSIDER, build

ROOT = Path(__file__).resolve().parents[1]
URL = "/campaigns/api/prospects"
TOKEN = "form-token-0001"


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def _settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class HandStore(TemplateStore):
    """The campaign store with the form's tokens, in memory."""

    def __init__(self):
        super().__init__()
        self.tokens: dict[str, dict] = {}

    async def claim_hand_entry(self, token, actor, now=None):
        now = now or datetime.now(timezone.utc)
        row = self.tokens.get(token)
        if row and row["lead_id"]:
            return None, dict(row["answer"])
        if row and row["claimed_at"] >= now - HAND_CLAIM:
            raise HandEntryBusy()
        self.tokens[token] = {"claimed_by": actor, "claimed_at": now, "lead_id": None, "answer": None}
        return now, None

    async def renew_hand_entry(self, token, claim, now=None):
        row = self.tokens.get(token)
        if not row or row["claimed_at"] != claim or row["lead_id"]:
            raise HandEntryBusy()
        row["claimed_at"] = now or datetime.now(timezone.utc)
        return row["claimed_at"]

    async def finish_hand_entry(self, token, lead_id, answer):
        self.tokens[token].update(lead_id=lead_id, answer=answer)

    async def free_hand_entry(self, token, claim):
        row = self.tokens.get(token)
        if row and row["claimed_at"] == claim and not row["lead_id"]:
            del self.tokens[token]


class HandCrm(Crm):
    """One CRM seen by two clients: ``user`` and ``api`` share the records and
    each keeps what it wrote itself."""

    def __init__(self, *, ladder=True, choice=True, shared=None):
        super().__init__(ladder=ladder)
        self.choice = choice
        self.fail: dict[str, Exception] = {}
        self.lose_next_answer = False
        if shared is not None:
            self.rows = shared.rows

    async def metadata(self, key):
        out = await super().metadata(key)
        if key == f"entityDefs.{cfg.PROSPECT}.fields" and self.choice:
            out["leadSource"] = {"options": [*out["leadSource"]["options"], cfg.SOURCE_BY_HAND]}
        return out

    def _match(self, row, clause):
        if clause.get("type") == "startsWith":
            return str(row.get(clause["attribute"]) or "").lower().startswith(str(clause["value"]).lower())
        if clause.get("type") == "equals":
            return str(row.get(clause["attribute"]) or "").lower() == str(clause["value"]).lower()
        if clause.get("type") == "or":
            return any(self._match(row, c) for c in clause["value"])
        return super()._match(row, clause)

    async def list(self, entity, **kw):
        if "list" in self.fail:
            raise self.fail["list"]
        await asyncio.sleep(0)
        return await super().list(entity, **kw)

    async def create(self, entity, payload):
        if "create" in self.fail:
            raise self.fail["create"]
        await asyncio.sleep(0)
        self._n = sum(len(r) for r in self.rows.values())
        payload = {"createdAt": f"2026-12-30 10:00:{self._n:02d}", **payload}
        row = await super().create(entity, payload)
        if self.lose_next_answer:
            self.lose_next_answer = False
            raise EspoTransportError(f"create {entity} failed: timed out")
        return row

    async def update(self, entity, record_id, payload):
        if "update" in self.fail:
            raise self.fail["update"]
        return await super().update(entity, record_id, payload)


def pair(**kw):
    api = HandCrm(**kw)
    return HandCrm(shared=api, **kw), api


def leads_of(crm):
    return list(crm.rows.get(cfg.PROSPECT, {}).values())


def enter(user, api, store, *, source=cfg.SOURCE_BY_HAND, token=TOKEN, seen=(), ladder=True, **typed):
    return run(hand_entry.enter_lead(user, api, store, typed=typed, source=source, token=token, seen=seen,
                                     person="Mark Marketing", ladder=ladder))


def client_for_page(monkeypatch, user_crm, api_crm, store, *, user=MARKETING, ladder="true"):
    monkeypatch.setenv("LEAD_LADDER", ladder)
    client = build(monkeypatch, user=user, crm=user_crm, store=store)
    client.app.state.import_plan_client = api_crm
    import campaigns.router as router_mod
    history = []

    async def record(client_, **kw):
        history.append({"as": client_, **kw})
    monkeypatch.setattr(router_mod, "record_action", record)
    client.history = history
    return client


def press(client, *, token=TOKEN, **body):
    return client.post(URL, json={"token": token, **body})


# --- what a typed lead becomes -----------------------------------------------------------------

def test_a_website_enters_qualified():
    user, api = pair()
    done = enter(user, api, HandStore(), businessName="Riverside Bakery", website="riversidebakery.com")
    [lead] = leads_of(user)
    assert done["answer"]["status"] == lead["leadStatus"] == cfg.LEAD_QUALIFIED
    assert lead["website"] == "https://riversidebakery.com" and lead["leadSource"] == "Entered by hand"
    assert lead["qualifiedBy"] == "Mark Marketing" and lead["qualifiedAt"]


def test_only_a_name_enters_unqualified():
    user, api = pair()
    done = enter(user, api, HandStore(), businessName="  Riverside   Bakery ")
    [lead] = leads_of(user)
    assert done["answer"]["status"] == lead["leadStatus"] == cfg.LEAD_UNQUALIFIED
    assert lead["businessName"] == lead["name"] == "Riverside Bakery"
    assert "qualifiedBy" not in lead and "importBatch" not in lead and "qualificationLevel" not in lead


@pytest.mark.parametrize("typed, status", [
    ({"email": "Ana@Example.com"}, cfg.LEAD_QUALIFIED), ({"phone": "(216) 555-0123"}, cfg.LEAD_UNQUALIFIED)])
def test_an_email_alone_qualifies_and_a_phone_alone_does_not(typed, status):
    user, api = pair()
    enter(user, api, HandStore(), businessName="Riverside Bakery", **typed)
    [lead] = leads_of(user)
    assert lead["leadStatus"] == status
    assert lead.get("email") == ("ana@example.com" if "email" in typed else None)
    assert lead.get("phone") == typed.get("phone")


@pytest.mark.parametrize("typed, level", [
    ({"firstName": "Ana", "email": "ana@example.com"}, cfg.LEVEL_CONTACTABLE),
    ({"website": "example.org"}, cfg.LEVEL_IDENTIFIED)])
def test_the_level_is_the_ladders_and_absent_where_the_ladder_is_off(typed, level):
    user, api = pair()
    assert enter(user, api, HandStore(), businessName="Riverside Bakery", **typed)["answer"]["level"] == level
    assert leads_of(user)[0]["qualificationLevel"] == level
    user, api = pair()
    assert enter(user, api, HandStore(), ladder=False, businessName="Riverside Bakery", **typed)["answer"]["level"] == ""
    assert "qualificationLevel" not in leads_of(user)[0]


FULL = {"businessName": "Riverside Bakery", "website": "https://riversidebakery.com", "street": "12 Main St",
        "city": "Lakewood", "state": "OH", "zip": "44107", "firstName": "Ana", "lastName": "Ruiz",
        "email": "ana@example.com", "phone": "(216) 555-0123"}


@pytest.mark.parametrize("known", [None, "company", "contact"])
@pytest.mark.parametrize("source", [cfg.SOURCE_LIST, cfg.SOURCE_FILING])
def test_the_same_row_through_the_import_and_the_form_is_the_same_lead(monkeypatch, known, source):
    """There is one copy of the code: field by field, all but the Batch, and
    the last words of a Duplicate's note (Doug, 12-31-26)."""
    monkeypatch.setattr(imports, "_now_crm", lambda: "2026-12-30 09:00:00")

    def world():
        user, api = pair()
        if known == "company":
            api.add(cfg.ACCOUNT, {"id": "acc1", "name": "Riverside Bakery LLC", "website": "riversidebakery.com"})
        if known == "contact":
            api.add(cfg.CONTACT, {"id": "con1", "name": "Ana Ruiz", "emailAddress": "ana@example.com"})
        return user, api

    user, api = world()
    enter(user, api, HandStore(), source=source, **FULL)
    [by_hand] = leads_of(user)

    user, api = world()
    store = TemplateStore()
    settings = tpl.plan_settings(None, door=source, qualified_by="Mark Marketing", enters_at=tpl.ENTERS_QUALIFIED,
                                 mapping=[{"column": c, "field": c} for c in hand_entry.BOXES.values()])
    table = {"columns": list(hand_entry.BOXES.values()), "sheet": None,
             "rows": [{hand_entry.BOXES[k]: v for k, v in FULL.items()}]}
    batch = run(imports.queue_plan(store, name="December", settings=settings, table=table, file_sha256="x",
                                   file_name="x.csv", created_by="Mark"))
    run(imports.plan_batch_now(api, store, batch["id"], ladder=True))
    run(imports.apply_import(api, user, store, run(store.get_batch(batch["id"])), user_name="Mark Marketing"))
    [imported] = leads_of(user)

    assert imported.pop("importBatch") and "importBatch" not in by_hand
    if known:
        assert by_hand["sideExitNote"].endswith(" when entered by hand).")
        assert imported["sideExitNote"].endswith(" at import).")
        by_hand["sideExitNote"] = by_hand["sideExitNote"].replace(" when entered by hand).", " at import).")
    drop = ("id", "createdAt")
    assert {k: v for k, v in by_hand.items() if k not in drop} == {k: v for k, v in imported.items() if k not in drop}


# --- a business we know ------------------------------------------------------------------------------

@pytest.mark.parametrize("typed, by, kind", [
    ({"zip": "44107"}, "name and postal code", "company"), ({"website": "www.riversidebakery.com/"}, "website", "company"),
    ({"email": "ANA@example.com"}, "email", "contact")])
def test_a_match_is_saved_and_marked_duplicate(typed, by, kind):
    user, api = pair()
    api.add(cfg.ACCOUNT, {"id": "acc1", "name": "Riverside Bakery", "website": "https://riversidebakery.com",
                          "billingAddressPostalCode": "44107-1234"})
    api.add(cfg.CONTACT, {"id": "con1", "name": "Ana Ruiz", "emailAddress": "ana@example.com"})
    done = enter(user, api, HandStore(), businessName="Riverside Bakery", **typed)
    name = "Riverside Bakery" if kind == "company" else "Ana Ruiz"
    assert done["answer"]["match"] == {"kind": kind, "name": name, "by": by}
    assert hand_entry.summary(done["answer"]) == (
        f"Entered the lead \"Riverside Bakery\" by hand (Duplicate of the {kind} {name}, by {by})")
    [lead] = leads_of(user)
    assert lead["sideExit"] == cfg.EXIT_DUPLICATE and "importBatch" not in lead
    assert lead["sideExitNote"] == f"Duplicate of the {kind} {name} (matched by {by} when entered by hand)."
    # As the signed-in person, and the link under the application's account.
    assert [e for e, _ in user.created] == [cfg.PROSPECT] and api.created == [] and user.updated == []
    links = [(cfg.PROSPECT, lead["id"], {"alreadyKnownCompanyId": "acc1"})] if kind == "company" else []
    assert api.updated == links


def test_a_known_name_without_a_zip_code_is_not_matched():
    user, api = pair()
    api.add(cfg.ACCOUNT, {"name": "Riverside Bakery", "billingAddressPostalCode": "44107"})
    assert enter(user, api, HandStore(), businessName="Riverside Bakery")["answer"]["match"] is None


def test_nothing_but_the_lead_is_made():
    user, api = pair()
    store = HandStore()
    enter(user, api, store, **FULL)
    assert [e for e, _ in user.created] == [cfg.PROSPECT] and api.created == [] and api.updated == []
    assert store.batches == {} and store.rows == []
    assert not any("code" in k.lower() and k != "mailingAddressPostalCode" for k in leads_of(user)[0])


# --- the repeated name ---------------------------------------------------------------------------------

@pytest.mark.parametrize("a, b, same", [
    ("Riverside Bakery", "RIVERSIDE  BAKERY LLC", True), ("Riverside Bakery, Inc.", "riverside bakery", True),
    ("Riverside Bakery L.L.C.", "Riverside Bakery,LLC", True), ("Salt & Vine Co", "Salt and Vine", True),
    ("Joe's Diner", "Joes Diner", True), ("Smith-Jones Ltd", "Smith Jones", True),
    ("LLC", "Inc", False), ("Riverside Bakery", "Riverside Bakery Cafe", False), ("Corp Co", "Corp", True),
    ("Riverside Bakery", "Lakeside Bakery", False)])
def test_what_counts_as_the_same_name(a, b, same):
    assert (hand_entry.name_key(a) == hand_entry.name_key(b)) is same
    assert hand_entry.name_key("L.L.C.") == "llc"


@pytest.mark.parametrize("typed, held", [
    ("riverside bakery", "RIVERSIDE BAKERY LLC"), ("Joe's Diner", "Joes Diner"), ("Joes Diner", "Joe's Diner"),
    ("J.R. Smith", "J.R. Smith Inc."), ("Salt&Vine", "Salt & Vine")])
def test_the_leads_read_hold_the_same_name(typed, held):
    crm = HandCrm()
    crm.add(cfg.PROSPECT, {"id": "l1", "businessName": held})
    crm.add(cfg.PROSPECT, {"id": "l2", "businessName": "Another " + held})
    assert [r["id"] for r in run(hand_entry.same_name_leads(crm, typed))] == ["l1"]


def test_stopped_and_converted_leads_are_found_newest_first_and_the_read_is_paged():
    crm = HandCrm()
    for i in range(450):
        crm.add(cfg.PROSPECT, {"id": f"x{i}", "businessName": f"Riverside {i}", "createdAt": "2026-01-01 00:00:00"})
    crm.add(cfg.PROSPECT, {"id": "old", "businessName": "Riverside Bakery", "leadStatus": cfg.LEAD_CONVERTED,
                           "createdAt": "2026-02-01 00:00:00"})
    crm.add(cfg.PROSPECT, {"id": "new", "businessName": "Riverside Bakery Inc", "sideExit": cfg.EXIT_DO_NOT_CONTACT,
                           "createdAt": "2026-03-01 00:00:00"})
    assert [r["id"] for r in run(hand_entry.same_name_leads(crm, "Riverside Bakery"))] == ["new", "old"]


def test_a_repeated_name_asks_first_and_writes_nothing_until_the_answer(monkeypatch):
    user, api = pair()
    store = HandStore()
    user.add(cfg.PROSPECT, {"id": "held1", "businessName": "Riverside Bakery LLC", "leadStatus": "Qualified",
                            "leadSource": "State filing", "mailingAddressCity": "Lakewood",
                            "mailingAddressPostalCode": "44107", "createdAt": "2026-11-03 15:00:00"})
    client = client_for_page(monkeypatch, user, api, store)
    asked = press(client, businessName="Riverside Bakery")
    assert asked.status_code == 409
    question = asked.json()["detail"]["sameName"]
    assert question == {"ids": ["held1"], "total": 1, "newest": {
        "id": "held1", "name": "Riverside Bakery LLC", "city": "Lakewood", "zip": "44107", "status": "Qualified",
        "stopped": "", "source": "State filing", "createdAt": "2026-11-03 15:00:00"}}
    assert user.created == [] and client.history == [] and store.tokens == {}

    # Another lead with the name has appeared since: ask again, about both.
    user.add(cfg.PROSPECT, {"id": "held2", "businessName": "riverside bakery", "createdAt": "2026-12-30 08:00:00"})
    again = press(client, businessName="Riverside Bakery", seen=["held1"])
    assert again.status_code == 409 and again.json()["detail"]["sameName"]["ids"] == ["held2", "held1"]
    assert user.created == []

    made = press(client, businessName="Riverside Bakery", seen=["held1", "held2"])
    assert made.status_code == 200 and len(user.created) == 1
    assert client.history[0]["details"]["sameNameShown"] == ["held2", "held1"]


def test_an_unreadable_name_check_saves_nothing(monkeypatch):
    user, api = pair()
    user.fail["list"] = EspoError("list CProspect failed: HTTP 500 ")
    store = HandStore()
    res = press(client_for_page(monkeypatch, user, api, store), businessName="Riverside Bakery")
    assert res.status_code == 502 and res.json()["detail"] == hand_entry.MSG_NO_ANSWER
    assert user.created == [] and store.tokens == {}


# --- one press, one lead -----------------------------------------------------------------------------------

def test_two_presses_make_one_lead_and_one_history_entry(monkeypatch):
    user, api = pair()
    client = client_for_page(monkeypatch, user, api, HandStore())
    first = press(client, businessName="Riverside Bakery", website="example.org")
    second = press(client, businessName="Riverside Bakery", website="example.org")
    assert first.status_code == second.status_code == 200 and first.json() == second.json()
    assert len(leads_of(user)) == 1 and len(client.history) == 1


def test_two_presses_at_the_same_moment_make_one_lead():
    user, api = pair()
    store = HandStore()

    async def both():
        one = lambda: hand_entry.enter_lead(  # noqa: E731
            user, api, store, typed={"businessName": "Riverside Bakery"}, source=cfg.SOURCE_BY_HAND, token=TOKEN,
            seen=(), person="Mark", ladder=True)
        return await asyncio.gather(one(), one(), return_exceptions=True)
    results = run(both())
    assert len(leads_of(user)) == 1
    assert sorted(type(r).__name__ for r in results) == ["HandEntryBusy", "dict"]


def test_a_press_still_running_is_said_in_words(monkeypatch):
    user, api = pair()
    store = HandStore()
    run(store.claim_hand_entry(TOKEN, "Mark"))
    client = client_for_page(monkeypatch, user, api, store)
    res = press(client, businessName="Riverside Bakery")
    assert res.status_code == 409 and res.json()["detail"] == hand_entry.MSG_BUSY and user.created == []
    # The server stopped halfway: the claim lapses after a minute.
    store.tokens[TOKEN]["claimed_at"] -= HAND_CLAIM + timedelta(seconds=1)
    assert press(client, businessName="Riverside Bakery").status_code == 200


def test_a_slow_press_that_lost_its_token_writes_nothing():
    user, api = pair()
    store = HandStore()

    async def taken(*a, **kw):
        store.tokens[TOKEN]["claimed_at"] += timedelta(seconds=90)      # another press took it over
        return []
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(hand_entry, "same_name_leads", taken)
        with pytest.raises(HandEntryBusy):
            enter(user, api, store, businessName="Riverside Bakery")
    assert user.created == [] and TOKEN in store.tokens


def test_a_lost_answer_then_a_second_press_asks_and_makes_no_second_lead(monkeypatch):
    user, api = pair()
    store = HandStore()
    client = client_for_page(monkeypatch, user, api, store)
    user.lose_next_answer = True
    lost = press(client, businessName="Riverside Bakery")
    assert lost.status_code == 502 and lost.json()["detail"] == hand_entry.MSG_NO_ANSWER and store.tokens == {}
    second = press(client, businessName="Riverside Bakery")
    assert second.status_code == 409 and second.json()["detail"]["sameName"]["total"] == 1
    assert len(leads_of(user)) == 1 and client.history == []


def test_a_failed_company_link_leaves_the_lead_and_never_makes_a_second(monkeypatch):
    user, api = pair()
    api.add(cfg.ACCOUNT, {"id": "acc1", "name": "Riverside Bakery LLC", "website": "example.org"})
    api.fail["update"] = EspoError("update CProspect failed: HTTP 500 ")
    client = client_for_page(monkeypatch, user, api, HandStore())
    first = press(client, businessName="Riverside Bakery", website="example.org")
    assert first.status_code == 200 and first.json()["match"]["name"] == "Riverside Bakery LLC"
    assert press(client, businessName="Riverside Bakery", website="example.org").json() == first.json()
    [lead] = leads_of(user)
    assert "Riverside Bakery LLC" in lead["sideExitNote"] and "alreadyKnownCompanyId" not in lead


# --- the boxes ---------------------------------------------------------------------------------------------

def test_any_part_of_an_address_is_kept_and_no_postcard_goes_to_a_partial_one():
    user, api = pair()
    enter(user, api, HandStore(), businessName="No Address")
    enter(user, api, HandStore(), businessName="City Only", city="Lakewood", state="oh")
    enter(user, api, HandStore(), businessName="Whole", street="1 Main St", city="Lakewood", state="OH", zip="441071234")
    by_name = {r["name"]: r for r in leads_of(user)}
    assert "mailingAddressCity" not in by_name["No Address"]
    assert (by_name["City Only"]["mailingAddressCity"], by_name["City Only"]["mailingAddressState"]) == ("Lakewood", "OH")
    assert by_name["Whole"]["mailingAddressPostalCode"] == "44107-1234"
    targets = run(postcard.select_targets(user, {"statuses": [cfg.LEAD_UNQUALIFIED]}))
    assert [t["name"] for t in targets] == ["Whole"]


def test_the_import_still_needs_the_whole_address():
    row = imports.normalise({"business_name": "Riverside Bakery", "mailing_city": "Lakewood"})
    assert imports._invalid_reason(row) == "incomplete mailing address"
    assert imports._invalid_reason(row, address_required=False) is None


def test_what_is_wrong_is_said_box_by_box(monkeypatch):
    user, api = pair()
    store = HandStore()
    client = client_for_page(monkeypatch, user, api, store)
    res = press(client, website="n/a", email="ana@", zip="4410", state="Texas")
    assert res.status_code == 400
    assert res.json()["detail"]["boxes"] == {
        "businessName": hand_entry.MSG_NAME, "website": hand_entry.MSG_WEBSITE, "email": hand_entry.MSG_EMAIL,
        "zip": hand_entry.MSG_ZIP, "state": hand_entry.MSG_STATE}
    assert user.created == [] and store.tokens == {}


# --- who, and where --------------------------------------------------------------------------------------------

def test_the_endpoint_is_the_marketing_admin_teams(monkeypatch):
    user, api = pair()
    assert press(client_for_page(monkeypatch, user, api, HandStore(), user=None), businessName="X").status_code == 401
    monkeypatch.setenv("CAMPAIGNS_CALLS", "true")          # a caller from another team
    assert press(client_for_page(monkeypatch, user, api, HandStore(), user=OUTSIDER), businessName="X").status_code == 403
    assert user.created == []


def test_without_the_choice_in_the_crm_the_page_has_no_button_and_the_endpoint_refuses(monkeypatch):
    for choice in (False, True):
        user, api = pair(choice=choice)
        client = client_for_page(monkeypatch, user, api, HandStore())
        assert client.get("/campaigns/api/session").json()["handSources"][0] == "Entered by hand"
        offered = client.get("/campaigns/api/fields").json()["prospectOptions"]["leadSource"]
        assert ("Entered by hand" in offered) is choice            # what the page draws the button from
        res = press(client, businessName="Riverside Bakery", source=cfg.SOURCE_LIST)
        assert res.status_code == (200 if choice else 400)
        if not choice:
            assert res.json()["detail"] == ("The lead was not saved. The CRM has no Lead Source called Entered by "
                                            "hand. Ask a CRM administrator to add it.")
            assert user.created == []


def test_a_source_the_form_does_not_offer_is_refused_and_the_import_never_offers_this_one(monkeypatch):
    user, api = pair()
    client = client_for_page(monkeypatch, user, api, HandStore())
    res = press(client, businessName="Riverside Bakery", source=cfg.SOURCE_MENTOR_REQUEST)
    assert res.status_code == 400 and res.json()["detail"].startswith("Choose a Lead Source") and user.created == []
    assert cfg.SOURCE_BY_HAND not in cfg.IMPORT_SOURCES
    assert client.get("/campaigns/api/session").json()["importSources"] == ["State filing", "List", "Partner file"]


def test_no_database_and_a_missing_grant_are_said_in_words(monkeypatch):
    user, api = pair()
    res = press(client_for_page(monkeypatch, user, api, None), businessName="Riverside Bakery")
    assert res.status_code == 503 and res.json()["detail"] == hand_entry.MSG_NO_DATABASE
    user.fail["create"] = EspoError("create CProspect failed: HTTP 403 ")
    store = HandStore()
    res = press(client_for_page(monkeypatch, user, api, store), businessName="Riverside Bakery")
    assert res.status_code == 403 and "create access to CProspect" in res.json()["detail"] and store.tokens == {}


def test_the_history_entry_holds_every_field_written(monkeypatch):
    user, api = pair()
    client = client_for_page(monkeypatch, user, api, HandStore())
    lead_id = press(client, businessName="Riverside Bakery", website="example.org").json()["id"]
    [entry] = client.history
    assert (entry["app"], entry["action"], entry["parent_id"]) == ("Marketing Management", "Lead Entered by Hand", lead_id)
    assert entry["summary"] == "Entered the lead \"Riverside Bakery\" by hand (Qualified)" and entry["as"] is user
    fields = entry["details"]["fields"]
    assert fields["website"] == {"from": None, "to": "https://example.org"} and "importRow" not in fields
    assert set(fields) == set(user.created[0][1]) - {"importRow", "createdAt"}


# --- the report, the reset, the plan file ----------------------------------------------------------------------

def test_the_leads_report_counts_every_source():
    crm = HandCrm()
    for source in (cfg.SOURCE_BY_HAND, cfg.SOURCE_NEWSLETTER, cfg.SOURCE_MEMBER):
        crm.add(cfg.PROSPECT, {"leadSource": source, "leadStatus": cfg.LEAD_QUALIFIED})
    rows = {r["source"]: r["total"] for r in run(reporting.leads_by_source(crm))}
    assert [rows[s] for s in ("Entered by hand", "Newsletter signup", "Member application")] == [1, 1, 1]


def test_the_nightly_reset_empties_the_table_and_the_plan_only_adds_the_choice():
    assert "lead_by_hand" in sandbox_reset.RESET_TABLES
    plan = json.loads((ROOT / "scripts/plans/lead-by-hand-option.json").read_text(encoding="utf-8"))
    assert set(plan) == {"name", "description", "enumOptions"}
    assert plan["enumOptions"] == [{"entity": cfg.PROSPECT, "field": "leadSource", "add": [cfg.SOURCE_BY_HAND],
                                    "labels": {cfg.SOURCE_BY_HAND: cfg.SOURCE_BY_HAND}}]


# --- on a real table --------------------------------------------------------------------------------------------

_PG = os.environ.get("TEST_DATABASE_URL")
SCRATCH = "cbm_lead_by_hand_test"
needs_pg = pytest.mark.skipif(not _PG, reason="set TEST_DATABASE_URL to run")


def _plain(database=None):
    parts = urlsplit(_PG.replace("postgresql+asyncpg://", "postgresql://"))
    return urlunsplit((parts.scheme, parts.netloc, f"/{database}" if database else parts.path, "", ""))


def _alembic(url, *args):
    done = subprocess.run([sys.executable, "-m", "alembic", *args], cwd=ROOT, env={**os.environ, "DATABASE_URL": url},
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-2000:]


async def _sql(url, sql):
    import asyncpg
    conn = await asyncpg.connect(url)
    try:
        return await conn.fetch(sql)
    finally:
        await conn.close()


@pytest.fixture
def scratch():
    run(_sql(_plain(), f"DROP DATABASE IF EXISTS {SCRATCH}"))
    run(_sql(_plain(), f"CREATE DATABASE {SCRATCH}"))
    try:
        yield _plain(SCRATCH)
    finally:
        run(_sql(_plain(), f"DROP DATABASE IF EXISTS {SCRATCH} WITH (FORCE)"))


@needs_pg
def test_the_migration_up_and_down_and_the_token_on_a_real_table(scratch):
    there = "SELECT to_regclass('lead_by_hand') IS NOT NULL AS yes"
    _alembic(scratch, "upgrade", "0080_lead_by_hand")
    assert run(_sql(scratch, there))[0]["yes"]

    async def tokens():
        store = CampaignStore(scratch)
        results = await asyncio.gather(*(store.claim_hand_entry("t1", "Mark") for _ in range(8)), return_exceptions=True)
        won = [r for r in results if isinstance(r, tuple)]
        assert len(won) == 1 and all(isinstance(r, (tuple, HandEntryBusy)) for r in results)
        claim = await store.renew_hand_entry("t1", won[0][0])
        with pytest.raises(HandEntryBusy):
            await store.renew_hand_entry("t1", won[0][0])
        # A claim a minute old is taken over; the press that lost it frees nothing.
        later = claim + HAND_CLAIM + timedelta(seconds=1)
        taken, _ = await store.claim_hand_entry("t1", "Mark", now=later)
        await store.free_hand_entry("t1", claim)
        with pytest.raises(HandEntryBusy):
            await store.claim_hand_entry("t1", "Mark", now=later)
        await store.finish_hand_entry("t1", "lead1", {"id": "lead1", "match": None})
        await store.free_hand_entry("t1", taken)
        assert await store.claim_hand_entry("t1", "Mark", now=later + timedelta(days=1)) == (None, {"id": "lead1", "match": None})
        mine, _ = await store.claim_hand_entry("t2", "Mark")
        await store.free_hand_entry("t2", mine)
        assert (await store.claim_hand_entry("t2", "Mark"))[0]
        from core.store import dispose_shared_engines
        await dispose_shared_engines()
    run(tokens())

    _alembic(scratch, "downgrade", "0079_list_columns")
    assert not run(_sql(scratch, there))[0]["yes"]
    _alembic(scratch, "upgrade", "head")
    assert run(_sql(scratch, there))[0]["yes"]


# --- the page, in a browser ------------------------------------------------------------------------------------------
# Driven against scripts/dev/new_lead_preview.py, in a process of its own; each check runs with the shared pop-up
# (popups) and with the page's own (plain).

def _browser_installed() -> bool:
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            return Path(p.chromium.executable_path).exists()
    except Exception:  # noqa: BLE001
        return False


needs_browser = pytest.mark.skipif(not _browser_installed(), reason="Playwright's Chromium is not installed")


@pytest.fixture(scope="module")
def copy():
    import time
    import urllib.request

    from tests.browser_pages import two_ports
    port = two_ports()
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts/dev/new_lead_preview.py"), "--port", str(port)],
                            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(600):
            try:
                urllib.request.urlopen(base + "/healthz", timeout=5)
                break
            except OSError:
                assert proc.poll() is None, "the local copy stopped"
                time.sleep(0.1)
        yield base
    finally:
        proc.terminate()
        proc.wait(10)


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


class Form:
    """The New lead form on the page, whichever pop-up holds it."""

    def __init__(self, page, ui):
        self.page, self.ui = page, ui
        shared = ui == "on"
        self.box = page.locator("dialog.cbm-dlg[open]" if shared else "#modal .cm__modal")
        self.foot = self.box.locator(".cbm-dlg__foot" if shared else ".cm__modal-foot")
        self.note = self.box.locator(".cbm-dlg__note" if shared else "#modalMsg")

    def open(self):
        self.page.click("#newLeadBtn")
        self.page.wait_for_selector("#nl_businessName")
        return self

    def fill(self, **boxes):
        for name, value in boxes.items():
            self.page.fill(f"#nl_{name}", value)

    def press(self, label):
        self.foot.get_by_role("button", name=label, exact=True).click()

    def buttons(self):
        return [t.strip() for t in self.foot.locator("button:visible").all_inner_texts()]

    def says(self, words):
        self.page.wait_for_function("([el, w]) => el && el.textContent.includes(w)",
                                    arg=[self.note.element_handle(), words], timeout=15000)

    def gone(self):
        self.page.wait_for_selector("#nl_businessName", state="detached" if self.ui == "on" else "hidden", timeout=15000)


@pytest.fixture(params=["on", "off"], ids=["popups", "plain"])
def leads_tab(request, copy, browser):
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    context.route("**/*", lambda route: route.fulfill(response=route.fetch())
                  if route.request.url.startswith(copy) else route.abort())
    page.errors = []
    page.on("pageerror", lambda e: page.errors.append(str(e)))
    page.goto(f"{copy}/campaigns/?ui={request.param}&choice=on&db=on#prospects")
    page.wait_for_selector("#prospectRows tr")
    yield page, Form(page, request.param), copy
    assert page.errors == []
    context.unroute_all(behavior="ignoreErrors")
    context.close()


def _made(base, name):
    import urllib.request
    with urllib.request.urlopen(base + "/new-lead-preview/state") as r:
        state = json.load(r)
    return [p for p in state["created"] if p["businessName"] == name]


@needs_browser
def test_the_form_says_what_is_wrong_and_asks_before_it_discards(leads_tab):
    page, form, _ = leads_tab
    actions = [b.strip() for b in page.locator("#pf_actions button:visible").all_inner_texts()]
    assert actions == ["+ New lead", "Export", "Refresh"]
    form.open()
    assert page.evaluate("document.activeElement.id") == "nl_businessName"
    assert form.buttons() == ["Add lead", "Cancel"] or form.ui == "off" and form.buttons() == ["Cancel", "Add lead"]
    assert page.input_value("#nl_source") == "Entered by hand"
    assert page.locator("#nl_source option").all_inner_texts() == ["Entered by hand", "State filing", "List", "Partner file"]
    form.press("Add lead")
    assert page.inner_text("#nl_businessName_err") == "Enter the business name."
    form.says("One field needs attention.")
    form.fill(website="n/a", email="Ana@", zip="4410", phone="216.555.0123")
    page.press("#nl_phone", "Tab")
    assert page.input_value("#nl_phone") == "(216) 555-0123"
    form.press("Add lead")
    form.says("4 fields need attention.")
    assert page.inner_text("#nl_website_err") == "Enter a web address like example.org."
    assert page.inner_text("#nl_email_err") == "Enter an email address like name@example.com."
    assert page.inner_text("#nl_zip_err") == "Enter a 5-digit ZIP code."
    assert page.evaluate("document.activeElement.id") == "nl_businessName"
    page.keyboard.press("Escape")
    form.says("Discard your changes?")
    assert form.buttons() == ["Discard changes", "Keep editing"]
    form.press("Keep editing")
    assert page.input_value("#nl_zip") == "4410"
    form.press("Cancel")
    form.press("Discard changes")
    form.gone()
    form.open()
    form.press("Cancel")                 # nothing typed: no question
    form.gone()


@needs_browser
def test_a_pasted_address_fills_the_boxes_and_undo_puts_them_back(leads_tab):
    page, form, _ = leads_tab
    form.open()
    page.eval_on_selector("#nl_street", """el => { el.focus(); const d = new DataTransfer();
        d.setData("text", "1234 Main St Suite 200, Cleveland, OH 44113");
        el.dispatchEvent(new ClipboardEvent("paste", { clipboardData: d, bubbles: true, cancelable: true })); }""")
    got = [page.input_value(f"#nl_{n}") for n in ("street", "city", "state", "zip")]
    assert got == ["1234 Main St, Suite 200", "Cleveland", "OH", "44113"]
    page.click(".cbm-addrpaste__undo")
    assert [page.input_value(f"#nl_{n}") for n in ("street", "city", "state", "zip")] == [""] * 4


@needs_browser
def test_two_presses_save_one_lead_and_its_page_opens(leads_tab):
    page, form, base = leads_tab
    name = f"Slow Cafe {form.ui}"
    form.open()
    form.fill(businessName=name, website="slow.example.com")
    tabs = []
    page.on("popup", tabs.append)
    page.press("#nl_website", "Enter")
    form.foot.get_by_role("button", name="Saving…").click()
    form.says("Still saving. The lead will open in a moment.")
    form.press("Cancel")
    assert page.is_visible("#nl_businessName")
    # As a lead opens from the list: in this tab with the shared header, in one of its own without it.
    if form.ui == "on":
        page.wait_for_url("**/campaigns/lead/*", timeout=20000)
        lead = page
    else:
        form.gone()
        page.wait_for_function("n => document.getElementById('prospectRows').textContent.includes(n)", arg=name)
        [lead] = tabs
        lead.wait_for_url("**/campaigns/lead/*")
    lead.wait_for_function("(document.getElementById('ld_name') || {textContent: ''}).textContent.length > 0")
    assert lead.inner_text("#ld_name") == name and "Entered by hand" in lead.inner_text("#ld_origin")
    assert "Entered the lead" in lead.inner_text("#ld_activity")
    assert len(_made(base, name)) == 1


@needs_browser
def test_a_repeated_name_asks_and_a_lost_answer_does_too(leads_tab):
    page, form, base = leads_tab
    form.open()
    form.fill(businessName="Harbor street records inc", city="Euclid")
    form.press("Add lead")
    form.says("Harbor Street Records, Euclid 44123, is already a lead. It is stopped (Do Not Contact), came from "
              "State filing and was added on Aug 20, 2026. Add a second lead with this name?")
    assert form.buttons() == ["Open that lead", "Add a second lead", "Keep editing"]
    with page.expect_popup() as tab:
        form.press("Open that lead")
    tab.value.wait_for_url("**/campaigns/lead/held000000000004")
    tab.value.close()
    form.press("Keep editing")
    assert page.input_value("#nl_city") == "Euclid"
    name = f"Lost Answer Cafe {form.ui}"
    form.fill(businessName=name, city="")
    form.press("Add lead")
    form.says(hand_entry.MSG_NO_ANSWER)
    form.press("Add lead")
    form.says(f"{name} is already a lead. It is Unqualified, was entered by hand and was added on")
    assert len(_made(base, name)) == 1
    form.fill(businessName="salt & vine")
    form.press("Keep editing")
    form.press("Add lead")
    form.says("already have this name. The newest is ")
    form.press("Add another lead")
    form.gone()
    assert len(_made(base, "salt & vine")) >= 1


@needs_browser
@pytest.mark.parametrize("typed, words", [
    ({"website": "marigoldpets.example.com"}, "matches the company Marigold Pet Grooming LLC, which we already know, by website."),
    ({"email": "ana.ruiz@example.com"}, "matches the contact Ana Ruiz, whom we already know, by email.")])
def test_a_duplicate_is_told_then_opens_and_a_blocked_tab_opens_here(leads_tab, typed, words):
    page, form, _ = leads_tab
    page.evaluate("window.open = () => null")
    name = f"Pets {form.ui} {len(words)}"
    form.open()
    form.fill(businessName=name, **typed)
    form.press("Add lead")
    form.gone()
    page.wait_for_function("w => document.body.innerText.includes(w)",
                           arg=f"{name} {words} The lead was saved, and no campaign will select it.")
    assert "Added, and marked Duplicate" in form.box.inner_text() and form.buttons() == ["Close"]
    assert "/lead/" not in page.url
    form.press("Close")
    page.wait_for_url("**/campaigns/lead/*")


@needs_browser
def test_what_the_crm_refuses_is_said_in_the_foot_and_the_button_needs_the_choice(leads_tab):
    page, form, base = leads_tab
    form.open()
    for name, words in (("Refused Cafe", "create access to CProspect"), ("Wrong Value Cafe", "The CRM rejected the value for")):
        form.fill(businessName=name)
        form.press("Add lead")
        form.says(words)
        assert page.input_value("#nl_businessName") == name
    page.goto(f"{base}/campaigns/?choice=off#prospects")
    page.reload()
    page.wait_for_selector("#prospectRows tr")
    assert not page.is_visible("#newLeadBtn") and page.is_visible("#pf_export")
    page.goto(f"{base}/campaigns/?choice=on&db=off#prospects")
    page.reload()
    page.wait_for_selector("#prospectRows tr")
    form.open().fill(businessName="Blue Heron Cafe")
    form.press("Add lead")
    form.says(hand_entry.MSG_NO_DATABASE)


@needs_browser
@pytest.mark.parametrize("boxes, card, tip, says", [
    ({"street": "1234 Main St"}, False,
     "The address is incomplete. A postcard needs a street, city, state and ZIP code.",
     "How we can reach them: no phone or email yet. The address is incomplete, so no postcard can be sent."),
    ({"city": "Lakewood", "phone": "2165550123"}, False,
     "The address is incomplete. A postcard needs a street, city, state and ZIP code.",
     "How we can reach them: a call to (216) 555-0123. The address is incomplete, so no postcard can be sent."),
    ({"street": "1234 Main St", "city": "Lakewood", "state": "OH", "zip": "44107"}, True,
     "A postcard can reach this address.", "How we can reach them: a postcard to 1234 Main St, Lakewood."),
], ids=["street-only", "city-and-phone", "complete"])
def test_a_postcard_is_promised_only_for_a_complete_address(copy, browser, boxes, card, tip, says):
    """As the postcard's own selection counts it (Doug, 12-31-26)."""
    page = browser.new_page()
    page.goto(f"{copy}/campaigns/?ui=on&choice=on&db=on#prospects")
    page.wait_for_selector("#prospectRows tr")
    name, form = "Postcard Cafe " + "-".join(boxes), Form(page, "on").open()
    typed = dict(boxes)
    if "state" in typed:
        page.select_option("#nl_state", typed.pop("state"))
    form.fill(businessName=name, **typed)
    form.press("Add lead")
    page.wait_for_url("**/campaigns/lead/*", timeout=20000)
    page.wait_for_function("w => document.getElementById('ld_reach').textContent === w", arg=says)
    page.go_back()
    cell = page.locator("#prospectRows tr", has_text=name).locator(".cm__reach span", has_text="Card")
    cell.wait_for()
    assert cell.get_attribute("title") == tip
    assert ("cm__reach--off" in (cell.get_attribute("class") or "")) is not card
    page.close()
