"""Partner contact and Funder contact Reminders (prds/164-dismiss-reminders-plan.md,
task 5, ruling DR22). Every test of a rule runs for both record types: they
never differ."""

from __future__ import annotations

import asyncio
import json
import re
from datetime import timedelta
from pathlib import Path

import pytest

from core.config import apply_overrides, get_settings
from core.espo import EspoError
from portal import managed_contacts as mc
from portal import needs, reminder_store
from portal import reminder_rules as rr
from sessions.config import PARTNER, SPONSOR
from sessions.service import PEEK_FIELDS
from tests.test_home_needs import NOW, PROFILE, _ago, _stamp
from tests.test_home_reminder_rules import Home, MemoryStore

ROOT = Path(__file__).resolve().parents[1]
RULES = rr.STARTING_RULES
KINDS = ("partner", "funder")
TEAM = {"partner": "Partner Management Team", "funder": "Sponsor Management Team"}
both = pytest.mark.parametrize("kind", KINDS)


@pytest.fixture(autouse=True)
def _clean():
    get_settings.cache_clear()
    reminder_store.use(MemoryStore())
    yield
    reminder_store.use(None)
    apply_overrides({})
    get_settings.cache_clear()


class Crm:
    """One record type's records, for the member's client and the key's."""

    def __init__(self, kind, records, *, co=(), lacks=()):
        self.cfg, self.records, self.co, self.lacks = mc.DOMAINS[kind], records, list(co), set(lacks)
        self.calls: list[str] = []
        self.fail: set[str] = set()
        self.profile = PROFILE

    async def metadata(self, key):
        if key == f"entityDefs.{self.cfg.parent_entity}.fields":
            return {a: {} for a in (self.cfg.status_edit_attr, self.cfg.contact_cadence_attr,
                                    "partnershipStartDate") if a not in self.lacks}
        if key.endswith(".links.additionalManagers"):
            return {"type": "hasMany"}
        return None

    async def list(self, entity, **kw):
        self.calls.append(f"list {entity}")
        if entity in self.fail:
            raise EspoError("refused")
        if entity == "CMentorProfile":
            return {"list": self.profile}
        if entity == self.cfg.parent_entity:
            if kw.get("max_size") == 1:            # a staff queue's count
                return {"list": [], "total": 0}
            assert kw["max_size"] == 200
            want = kw["where"][0]
            rows = [r for r in self.records if r.get(want["attribute"]) == want["value"]]
            at = kw.get("offset") or 0
            return {"list": rows[at:at + 200]}
        return {"list": [], "total": 0}

    async def list_related(self, entity, rid, link, **kw):
        self.calls.append(f"related {link}")
        if link in self.fail:
            raise EspoError("refused")
        if link == self.cfg.manager_comentor_link:
            return {"list": [{"id": i} for i in self.co]}
        if link == "additionalManagers":
            return {"list": [{"id": m} for m in next(r for r in self.records if r["id"] == rid).get("also", [])]}
        return {"list": []}

    async def get(self, *a, **kw):
        return {"userName": "joe"}


def _rec(kind, rid, manager="p1", days=62, status="Active", cadence=None, **extra):
    cfg = mc.DOMAINS[kind]
    return {"id": rid, "name": f"Org {rid}", cfg.status_edit_attr: status, f"{cfg.parent_manager_link}Id": manager,
            "lastContacted": _stamp(timedelta(days=-days))[:10] if days else None,
            "createdAt": _stamp(timedelta(days=-500)), cfg.contact_cadence_attr: cadence, **extra}


def _home(monkeypatch, kind, crm, on=KINDS, teams=None):
    monkeypatch.setattr("portal.router._org_client", lambda settings: crm)
    home = Home(monkeypatch, crm, teams=teams or (TEAM[kind],))
    text, _ = rr.change_type("", "overdue", False)      # its own reads are not under test
    for k in on:
        text, _ = rr.change_type(text, k, True)
    apply_overrides({"home_reminder_settings": text})
    return home


# --- the rule and the words -------------------------------------------------------------

@both
def test_the_rows_words_and_link(kind):
    def row(**kw):
        rows = needs.contact_items([{"id": "a", "name": "Org a", "status": "Active", **kw}], NOW, RULES, kind)
        return rows[0] if rows else None

    r = row(lastContact=_ago(200), cadence="Quarterly")
    assert r["reason"] == f"You haven't contacted this {kind} in 200 days. Agreed cadence: Quarterly."
    assert (r["kind"], r["tone"], r["chip"]) == (kind, "red", "200 days")
    assert r["url"] == f"/{mc.DOMAINS[kind].slug}/record/a"
    assert r["key"].startswith(f"contact:{kind}:a:first:")
    assert row(lastContact=_ago(180), cadence="Quarterly") is None
    assert ":second:" in row(lastContact=_ago(60))["key"]
    assert row(startedDate=_ago(40), createdAt=_ago(90))["reason"] == (
        f"You haven't contacted this {kind} since the partnership began 40 days ago.")
    assert row(createdAt=_ago(90))["reason"] == (
        f"You haven't contacted this {kind} since the record was made 90 days ago.")
    for status in ("Candidate", "Paused", None, ""):
        assert row(lastContact=_ago(200), status=status) is None


def test_partner_and_funder_are_held_alike():
    """One path, and the same facts in the two configurations."""
    for cfg in (PARTNER, SPONSOR):
        assert cfg.contact_cadence_attr and cfg.status_edit_attr and cfg.list_mine_label
        assert cfg.contact_cadence_attr in {a for a, _, _ in PEEK_FIELDS[cfg.parent_entity]}
        [fact] = [o for o in cfg.overview_items if o.attr == cfg.contact_cadence_attr]
        assert (fact.label, fact.section, fact.always) == ("Contact cadence", "activity", True)
        assert cfg.contact_cadence_attr in cfg.detail_select or cfg.contact_cadence_attr in cfg.detail_optional_select
    js = (ROOT / "sessions/frontend/app.js").read_text()
    for cfg in (PARTNER, SPONSOR):
        assert re.search(r'name: "%s", span: \d, label: "Contact cadence"' % cfg.contact_cadence_attr, js)
        assert f'{cfg.contact_cadence_attr}: "Cadence"' in js
    src = (ROOT / "portal/managed_contacts.py").read_text()
    assert not re.search(r'== "(partner|funder)"|is PARTNER|is SPONSOR', src)
    for kind in KINDS:
        assert not rr.DEFAULTS.on(kind) and rr.DEFAULTS.contact[kind] == RULES
        assert needs.CONTACT_STATUSES[kind] == ("Active",)


# --- the endpoint -----------------------------------------------------------------------

@both
def test_off_to_begin_with_and_nothing_is_read(monkeypatch, kind):
    crm = Crm(kind, [_rec(kind, "a")])
    home = _home(monkeypatch, kind, crm, on=())
    assert home.rows(kind) == []
    assert f"related {crm.cfg.manager_comentor_link}" not in crm.calls


@both
def test_the_manager_and_the_additional_managers_and_nobody_else(monkeypatch, kind):
    crm = Crm(kind, [_rec(kind, "mine"), _rec(kind, "helped", manager="p9"), _rec(kind, "other", manager="p9"),
                     _rec(kind, "nobody", manager=None), _rec(kind, "quiet", status="Candidate"),
                     _rec(kind, "fresh", days=5)], co=["helped", "not-readable"])
    home = _home(monkeypatch, kind, crm)
    assert {r["name"] for r in home.rows(kind)} == {"Org mine", "Org helped"}
    # A fixed number of reads: the profile, the additional-manager link, one page.
    assert crm.calls.count(f"related {crm.cfg.manager_comentor_link}") == 1
    assert "related additionalManagers" not in crm.calls


@both
def test_only_for_a_member_of_the_applications_team(monkeypatch, kind):
    other = "funder" if kind == "partner" else "partner"
    crm = Crm(kind, [_rec(kind, "mine")])
    assert _home(monkeypatch, kind, crm, teams=(TEAM[other], "Mentor Team")).rows(kind) == []


@both
def test_dismissing_one_rule_leaves_the_next(monkeypatch, kind):
    crm = Crm(kind, [_rec(kind, "a", days=65, cadence="Monthly")])
    home = _home(monkeypatch, kind, crm)
    [first] = home.rows(kind)
    assert home.dismiss(first).status_code == 200 and home.rows(kind) == []
    crm.records[0][crm.cfg.contact_cadence_attr] = "Bi-Weekly"
    [second] = home.rows(kind)
    home.dismiss(second)
    assert home.rows(kind) == []
    crm.records[0]["lastContacted"] = _stamp(timedelta(days=-64))[:10]
    assert len(home.rows(kind)) == 1


@both
def test_a_crm_or_a_role_without_the_cadence_uses_the_days(monkeypatch, kind):
    cadence = mc.DOMAINS[kind].contact_cadence_attr
    crm = Crm(kind, [_rec(kind, "a", days=40)], lacks=[cadence])
    del crm.records[0][cadence]
    [row] = _home(monkeypatch, kind, crm).rows(kind)
    assert row["reason"] == f"You haven't contacted this {kind} in 40 days."
    crm.lacks = set()                     # the CRM has it, this member's role hides it
    assert len(_home(monkeypatch, kind, crm).rows(kind)) == 1


@both
def test_a_crm_without_a_status_raises_nothing(monkeypatch, kind):
    crm = Crm(kind, [_rec(kind, "a")], lacks=[mc.DOMAINS[kind].status_edit_attr])
    data = _home(monkeypatch, kind, crm).read()
    assert not [i for i in data["items"] if i["kind"] == kind] and data["unavailable"] == []


@both
@pytest.mark.parametrize("which", ["records", "managers"])
def test_a_failed_read_is_named_and_never_empties_the_panel(monkeypatch, kind, which):
    crm = Crm(kind, [_rec(kind, "a")])
    crm.fail = {crm.cfg.parent_entity if which == "records" else crm.cfg.manager_comentor_link}

    async def queues(*a):
        return [{"queue": "ops", "url": "/ops/", "label": "Open submissions", "count": 3}]

    monkeypatch.setattr("portal.router._attention_items", queues)
    data = _home(monkeypatch, kind, crm).read()
    assert f"contact-{kind}" in data["unavailable"]
    assert [i["name"] for i in data["items"]] == ["Open submissions"]


@both
def test_a_sign_in_with_no_member_profile_has_no_rows(monkeypatch, kind):
    crm = Crm(kind, [_rec(kind, "a")])
    crm.profile = []
    data = _home(monkeypatch, kind, crm).read()
    assert not [i for i in data["items"] if i["kind"] == kind] and data["unavailable"] == []


# --- the count ----------------------------------------------------------------------------

@both
def test_the_count_says_numbers_and_never_a_name_or_an_id(kind):
    crm = Crm(kind, [_rec(kind, "rec-a", also=["p7"]), _rec(kind, "rec-b", cadence="Yearly"),
                     _rec(kind, "rec-c"), _rec(kind, "rec-d", manager=None), _rec(kind, "rec-e", days=None)])
    other = next(k for k in KINDS if k != kind)

    class Both:
        async def metadata(self, key):
            return await crm.metadata(key)

        async def list(self, entity, **kw):
            return await crm.list(entity, **kw)

        async def list_related(self, *a, **kw):
            return await crm.list_related(*a, **kw)

        def __getattr__(self, name):
            raise AssertionError(f"the count used {name}")     # it only reads

    text = asyncio.run(mc.first_day_count(Both(), dict(rr.DEFAULTS.contact)))
    part = text[text.index(f"{kind.capitalize()}s"):]
    assert "Active: 5; with a cadence that sets an interval: 1; never contacted: 1" in part
    assert "would have a reminder: 4; with no manager, so shown to nobody: 1" in part
    assert "manager 1: 3 rows" in part and "manager 2: 1 row\n" in part
    assert not re.search(r"Org|rec-|p1|p7", text)
    assert f"{other.capitalize()}s" in text


def test_the_count_is_a_read_only_operation():
    from setup.jobs import BY_KEY

    job = BY_KEY["manager_reminders"]
    assert job.runnable and not job.mutating and job.dry_run is None


def test_the_settings_tab_lists_both_with_their_own_rules():
    text, words = rr.change_rule("", "funder", "first", 150, 45)
    assert words.startswith("Funder contact: rule changed")
    got = rr.screen(type("S", (), {"home_reminder_settings": text, "home_reminder_rules": True}))
    assert [c["key"] for c in got["contact"]] == ["client", "partner", "funder"]
    assert got["contact"][2]["rules"][0]["percent"] == 150 and got["contact"][1]["rules"][0]["percent"] == 200
    assert "partner" not in json.loads(text)["contact"]
