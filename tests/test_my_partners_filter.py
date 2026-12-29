"""The Manager filter of the partner and funder lists, "My partners" and "My
funders" (#154, Doug 12-22-26): only the records whose manager or additional
manager is the signed-in person.

The server marks the rows (``sessions.service.managed_by_me`` and
``mark_mine``); the page's one declaration filters on the mark. Each case is
run for both applications: the list is read through the route, and its answer
is given to the page's own filter declaration."""

from __future__ import annotations

import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from core.espo import EspoError
from sessions import service
from sessions.config import MENTOR, PARTNER, SPONSOR
from tests import test_sessions as base
from tests.test_grid_toolbar import _record_list

BOTH = pytest.mark.parametrize("cfg", [PARTNER, SPONSOR], ids=["partners", "funders"])
MANY = {PARTNER.slug: "partners", SPONSOR.slug: "funders"}
MANAGER = {PARTNER.slug: "Partner Manager", SPONSOR.slug: "Funder Manager"}
ME = dict(base._USER, isAdmin=False,
          teams=["Partner Management Team", "Sponsor Management Team", "Mentor Team"], roles=[])
MY_PROFILE = {"id": "mp-me", "name": "Pat Manager", "mentorStatus": "Active", "assignedUsersIds": [ME["userId"]]}


class Crm(base.Fake):
    """One CRM. ``helped`` are the records of the additional-manager link."""

    def __init__(self, cfg, *, profiles=(MY_PROFILE,), helped=(), fail=None, wait=0.0):
        fk = cfg.list_manager_id_attr
        rows = [{"id": f"r{n}", "name": f"R{n}", fk: manager, "createdAt": f"2026-01-0{9 - n}"}
                for n, manager in enumerate(["mp-me", "mp-other", "mp-other", None], start=1)]
        super().__init__(mentors=list(profiles), entity_lists={cfg.parent_entity: rows})
        self.helped, self.fail, self.wait, self.related_calls = helped, fail, wait, []

    async def list_related(self, entity, record_id, link, **kw):
        self.related_calls.append((entity, record_id, link))
        await asyncio.sleep(self.wait)
        if self.fail:
            raise EspoError(self.fail)
        return {"list": [{"id": i} for i in self.helped]}


def _list(monkeypatch, cfg, system, user=ME):
    """GET the list as the person; ``system`` answers the application's key."""
    mine = Crm(cfg)
    monkeypatch.setattr("sessions.router.current_user", lambda request, key=None: user)
    monkeypatch.setattr("sessions.router.client_for", lambda settings, u: mine)
    monkeypatch.setattr("sessions.router._system_client", lambda settings: system)
    with TestClient(base._app(monkeypatch)) as c:
        res = c.get(f"/{cfg.slug}/api/records")
    assert res.status_code == 200, res.text
    # The person's own sign-in never reads the member profiles for the list.
    assert not any(e == "CMentorProfile" for e, _ in mine.list_calls)
    return res.json()


def _page(cfg, answer):
    """The page's declaration over that answer: the rows with the choice off,
    then on, then off again, and what the list says in its place."""
    many = MANY[cfg.slug]
    config = {"statusKey": "status", "mine": {"label": cfg.list_mine_label, "managerLabel": cfg.manager_role_label}}
    return _record_list("""
      gridNoun = function () { return %s; };
      GRIDS.recordsTable.bar.noun = gridNoun();
      await mountList();
      var answer = %s;
      config = %s; records = answer.records; mineState = answer.mineState;
      var opens = draw(), start = label();
      press("Filter")[0].click(); await wait(20);
      var choices = texts("manager");
      pick("manager", "mine");
      var mine = draw(), line = label(), none = byClass("cbm-bar__none")[0];
      var says = none.hidden ? "" : none.children[0].textContent;
      var ways = none.hidden ? [] : byClass("cbm-bar__noneacts")[0].children.map(function (b) { return b.textContent; });
      press("Clear")[0].click();
      out = { opens: opens, start: start, groups: offered(), choices: choices, mine: mine, line: line, says: says, ways: ways,
              off: draw() };
    """ % (json.dumps(f"{many[:-1]}|{many}"), json.dumps(answer), json.dumps(config)))


ALL = ["R1", "R2", "R3", "R4"]


# --- Doug's four cases ------------------------------------------------------------------

@BOTH
def test_a_manager_sees_their_own_records(monkeypatch, cfg):
    page = _page(cfg, _list(monkeypatch, cfg, Crm(cfg)))
    assert page["choices"] == ["Any", cfg.list_mine_label]
    assert page["mine"] == ["R1"]
    assert page["line"] == f"Filtered by: Manager · 1 of 4 {MANY[cfg.slug]}"


@BOTH
def test_an_additional_manager_sees_the_records_they_help_manage(monkeypatch, cfg):
    crm = Crm(cfg, helped=["r3", "r-not-in-my-list"])
    answer = _list(monkeypatch, cfg, crm)
    assert crm.related_calls == [("CMentorProfile", "mp-me", cfg.manager_comentor_link)], "one read, not one per row"
    assert [r["id"] for r in answer["records"] if r.get("mine")] == ["r1", "r3"]
    assert len(answer["records"]) == 4, "the mark never adds a record the person may not read"
    assert _page(cfg, answer)["mine"] == ["R1", "R3"]


@BOTH
def test_a_person_who_manages_none_sees_an_empty_list_and_why(monkeypatch, cfg):
    other = dict(MY_PROFILE, id="mp-new")
    page = _page(cfg, _list(monkeypatch, cfg, Crm(cfg, profiles=[other])))
    many = MANY[cfg.slug]
    assert page["mine"] == [] and page["off"] == ALL
    assert page["says"] == (f"You do not manage any of these {many}. This choice shows the {many} that name you as "
                            f"{MANAGER[cfg.slug]} or as an additional manager.")
    assert page["ways"] == ["Clear filters"]


@BOTH
def test_the_choice_is_off_until_picked_and_off_shows_every_record(monkeypatch, cfg):
    page = _page(cfg, _list(monkeypatch, cfg, Crm(cfg)))
    assert page["opens"] == ALL and page["start"] == f"4 {MANY[cfg.slug]}"
    assert page["off"] == ALL


# --- who "me" is ------------------------------------------------------------------------

@BOTH
@pytest.mark.parametrize("crm,state,says", [
    (dict(profiles=()), "noProfile", "Your sign-in is not linked to a member profile"),
    (dict(fail="list_related: HTTP 403 Forbidden"), "unavailable", "The CRM did not say which"),
    (dict(fail="list_related: HTTP 500 Error"), "unavailable", "The CRM did not say which"),
])
def test_the_list_opens_and_the_choice_says_why_it_cannot_answer(monkeypatch, cfg, crm, state, says):
    answer = _list(monkeypatch, cfg, Crm(cfg, **crm))
    assert answer["mineState"] == state and not any(r.get("mine") for r in answer["records"])
    page = _page(cfg, answer)
    assert page["opens"] == ALL and page["mine"] == [] and page["says"].startswith(says)


@BOTH
def test_a_crm_without_additional_managers_still_shows_the_managers_own(monkeypatch, cfg):
    answer = _list(monkeypatch, cfg, Crm(cfg, fail="list_related: HTTP 404 Not Found"))
    assert answer["mineState"] == "ok" and [r["id"] for r in answer["records"] if r.get("mine")] == ["r1"]


@BOTH
def test_a_sign_in_on_several_profiles_follows_the_one_rule(monkeypatch, cfg):
    """The Active profile, as everywhere; under MANAGER_PROFILE_STRICT, none,
    and the choice says so."""
    two = [dict(MY_PROFILE, id="mp-other", mentorStatus="Inactive"), MY_PROFILE]
    answer = _list(monkeypatch, cfg, Crm(cfg, profiles=two))
    assert [r["id"] for r in answer["records"] if r.get("mine")] == ["r1"]

    async def refused(client, user_id):
        return None, two

    monkeypatch.setattr(service, "resolve_manager_profile_detail", refused)
    answer = _list(monkeypatch, cfg, Crm(cfg, profiles=two))
    assert answer["mineState"] == "several"
    assert _page(cfg, answer)["says"].startswith("Your sign-in is linked to more than one member profile")


@BOTH
def test_an_administrator_is_treated_as_anyone_else(monkeypatch, cfg):
    answer = _list(monkeypatch, cfg, Crm(cfg), user=dict(ME, isAdmin=True, teams=[]))
    assert len(answer["records"]) == 4 and [r["id"] for r in answer["records"] if r.get("mine")] == ["r1"]


@BOTH
def test_a_slow_crm_never_holds_the_list(monkeypatch, cfg):
    monkeypatch.setattr(service, "MINE_WAIT_SECONDS", 0.05)
    answer = _list(monkeypatch, cfg, Crm(cfg, wait=5))
    assert len(answer["records"]) == 4 and answer["mineState"] == "unavailable"


# --- the two applications, and the one that has no such filter --------------------------

def test_partner_and_funder_management_offer_it_and_client_management_does_not(monkeypatch):
    monkeypatch.setattr("sessions.router.current_user", lambda request, key=None: ME)
    monkeypatch.setattr("sessions.router.client_for", lambda settings, u: base.Fake())
    with TestClient(base._app(monkeypatch)) as c:
        offered = {cfg.slug: c.get(f"/{cfg.slug}/api/session").json()["mine"] for cfg in (MENTOR, PARTNER, SPONSOR)}
    assert offered == {
        "mentorsessions": None,
        "partnersessions": {"label": "My partners", "managerLabel": "Partner Manager"},
        "sponsorsessions": {"label": "My funders", "managerLabel": "Funder Manager"},
    }
    assert asyncio.run(service.managed_by_me(MENTOR, Crm(PARTNER), ME)) is None


def test_client_managements_page_has_no_manager_filter():
    out = _record_list("""
      await mountList();
      config = { statusKey: "status", mine: null };
      records = [{ id: "e1", name: "E1", status: "Active" }, { id: "e2", name: "E2", status: "Assigned" }];
      draw(); press("Filter")[0].click(); await wait(20);
      out = offered();
    """)
    assert out == ["status"]


def test_another_filter_that_hides_them_all_keeps_the_usual_line():
    out = _record_list("""
      await mountList();
      config = { statusKey: "status", mine: { label: "My funders", managerLabel: "Funder Manager" } };
      mineState = "ok";
      records = [{ id: "f1", name: "F1", status: "Active", mine: true }, { id: "f2", name: "F2", status: "Lapsed" }];
      draw(); press("Filter")[0].click(); await wait(20);
      pick("manager", "mine"); tick("status", "Lapsed", true); draw();
      out = byClass("cbm-bar__none")[0].children[0].textContent;
    """)
    assert out == "No funders match with the filters Status, Manager."
