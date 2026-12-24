"""Production or Testing, on the server (prds/169-central-modes-plan.md, task
2, CM7): a report names its destination, My reports and the Reminders come
from both central systems, following and the network from production alone,
every address names its system, and a chapter has none of it."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from portal import needs
from portal import router as portal
from reporting import members, service
from reporting import router as reporting
from reporting import store as stores
from reporting.store import FIRST, PRODUCTION
from tests.central_fakes import MemoryDismissals
from tests.test_central_modes import HOST_OF, PROD_URL, TEST_URL, Two, _clear, run  # noqa: F401  (fixture)
from tests.test_central_signin import DOUG, MARK
from tests.test_home_header_options import _bar_items

BODY = {"kind": "problem", "title": "Save did nothing", "happened": "It broke.", "urgency": "slows"}
#: What makes an application one with a single central system.
ONE = [{"central_modes": False}, {"central_services": False}, {"central_production_url": ""},
       {"central_production_url": "https://elsewhere.example.org"}]


class Page(Two):
    """The chapter's own addresses, asked as a signed-in member."""

    def __init__(self, monkeypatch, user=MARK, **changed):
        super().__init__()
        self.user, live = user, self.settings(**changed)
        for module in (reporting, portal):
            monkeypatch.setattr(module, "get_settings", lambda: live)
            monkeypatch.setattr(module, "current_user", lambda request, key=None: self.user)

        async def same(settings, user):
            return user

        monkeypatch.setattr(reporting, "refresh_membership", same)
        monkeypatch.setattr(reporting, "set_session", lambda request, user: None)
        post = service._post
        from reporting import delivery
        send = delivery._send

        async def _post(url, settings, token="", body=None, transport=None):
            return await post(url, settings, token=token, body=body, transport=self.transport)

        async def _send(settings, url, token, row, transport):
            return await send(settings, url, token, row, self.transport)

        monkeypatch.setattr(service, "_post", _post)
        monkeypatch.setattr(delivery, "_send", _send)
        self.live = live
        app = FastAPI()
        app.include_router(reporting.router)
        self.http = TestClient(app, follow_redirects=False)

    def get(self, path):
        return self.http.get("/reporting" + path)

    def post(self, path, **body):
        return self.http.post("/reporting" + path, json=body)


# --- the destination of a report -------------------------------------------------------------


def test_a_report_that_names_no_destination_is_refused_and_not_kept(monkeypatch):
    w = Page(monkeypatch)
    for body in (BODY, {**BODY, "destination": ""}, {**BODY, "destination": "somewhere"}):
        r = w.post("/api/reports", **body)
        assert r.status_code == 422 and r.json()["detail"].startswith("Choose"), r.text
    assert not w.queue.rows and not w.calls
    assert "Production or Testing" in w.post("/api/reports", **BODY).json()["detail"]


@pytest.mark.parametrize("destination, reference", [(PRODUCTION, "REFP"), (FIRST, "REFT")])
def test_a_report_is_sent_at_once_and_only_where_it_was_chosen_to_go(monkeypatch, destination, reference):
    w = Page(monkeypatch)
    r = w.post("/api/reports", **BODY, destination=destination).json()
    assert r["sent"] is True and r["reference"] == reference
    assert w.hosts() == {HOST_OF[destination]}
    w.assert_each_token_only_went_home()


def test_a_report_waits_for_production_and_is_never_sent_to_the_test_copy_instead(monkeypatch):
    w = Page(monkeypatch)
    w.down.add(PROD_URL)
    r = w.post("/api/reports", **BODY, destination=PRODUCTION).json()
    assert r["status"] == "saved" and r["sent"] is False
    assert w.hosts() == {PROD_URL}
    [waiting] = w.get("/api/mine").json()["waiting"]
    assert waiting["sentTo"] == "Production" and waiting["statusWords"] == "Waiting to send"


# --- reading ----------------------------------------------------------------------------------


def test_my_reports_names_where_each_was_sent_newest_first(monkeypatch):
    w = Page(monkeypatch)
    at = {TEST_URL: "2026-12-22T10:00:00+00:00", PROD_URL: "2026-12-23T10:00:00+00:00"}
    ask = service.ask_central

    async def dated(settings, store, endpoint, body, **kw):
        out = await ask(settings, store, endpoint, body, **kw)
        for r in out.get("reports") or []:
            r["receivedAt"] = at[r["title"]]
        return out

    monkeypatch.setattr(service, "ask_central", dated)
    d = w.get("/api/mine").json()
    # One id at both systems: the two reports stay two.
    assert [(r["id"], r["title"], r["destination"], r["sentTo"]) for r in d["reports"]] == [
        ("r", PROD_URL, PRODUCTION, "Production"), ("r", TEST_URL, FIRST, "Testing")]
    assert d["systems"] is True and d["unavailable"] == ""
    at[TEST_URL] = "2026-12-24T10:00:00+00:00"
    assert [r["sentTo"] for r in w.get("/api/mine").json()["reports"]] == ["Testing", "Production"]


@pytest.mark.parametrize("bad, missing, shown", [
    (PROD_URL, "Production", TEST_URL), (TEST_URL, "Testing", PROD_URL)])
@pytest.mark.parametrize("how", ["down", "crash"])
def test_one_system_failing_is_named_and_does_not_hide_the_other(monkeypatch, bad, missing, shown, how):
    w = Page(monkeypatch)
    w.file(FIRST)
    if how == "down":
        w.down.add(bad)
    else:
        ask = service.ask_central

        async def crash(settings, store, *a, **kw):
            if HOST_OF[stores.connection_of(store)] == bad:
                raise AttributeError("an answer nobody expected")
            return await ask(settings, store, *a, **kw)

        monkeypatch.setattr(service, "ask_central", crash)
    d = w.get("/api/mine").json()
    assert [r["title"] for r in d["reports"]] == [shown]
    assert len(d["waiting"]) == 1, "a waiting report is listed once, whichever system fails"
    assert d["unavailable"].startswith(f"Your {missing} reports are missing from this list. ")
    assert "\n" not in d["unavailable"]


def test_the_network_and_following_are_productions_alone(monkeypatch):
    w = Page(monkeypatch)
    d = w.get("/api/network").json()
    assert d["system"] == PRODUCTION and [r["title"] for r in d["reports"]] == [PROD_URL]
    assert w.post("/api/reports/r/follow?system=production", following=True).status_code == 200
    assert w.hosts() == {PROD_URL}
    for path in ("/api/reports/r/follow", "/api/reports/r/follow?system=central"):
        assert w.post(path, following=True, supporting=True).status_code == 409
    assert w.hosts() == {PROD_URL}


@pytest.mark.parametrize("act, body", [("seen", {}), ("reply", {"text": "Firefox."})])
def test_an_act_goes_to_the_system_its_address_names(monkeypatch, act, body):
    w = Page(monkeypatch)
    for system, host in ((f"?system={PRODUCTION}", PROD_URL), (f"?system={FIRST}", TEST_URL), ("", TEST_URL)):
        w.calls.clear()
        assert w.post(f"/api/reports/r/{act}{system}", **body).status_code == 200
        assert w.hosts() == {host}, system
    w.calls.clear()
    assert w.post(f"/api/reports/r/{act}?system=nowhere", **body).status_code == 400 and not w.calls


# --- the way in --------------------------------------------------------------------------------


def test_each_way_in_opens_its_own_system(monkeypatch):
    w = Page(monkeypatch)
    for path, host in (("/open?system=production", PROD_URL), ("/open?system=central", TEST_URL), ("/open", TEST_URL)):
        r = w.get(path)
        assert r.status_code == 303 and r.headers["location"].startswith(host + "/central/handoff?"), path
    assert w.get("/open?system=nowhere").status_code == 404
    w.user = None
    assert w.get("/open?system=production").headers["location"] == "/?next=/reporting/open%3Fsystem%3Dproduction"
    assert w.get("/open").headers["location"] == "/?next=/reporting/open"


def _apps(w, user, monkeypatch):
    async def none(user, settings):
        return None

    monkeypatch.setattr(portal, "_campaign_calls_tile", none)
    out = run(portal._extra_tiles({"apps": portal._apps_for(user, w.live)}, user, w.live))["apps"]
    return [(a["title"], a["url"], a["target"]) for a in out if "entral services" in a["title"]]


def test_the_menu_has_an_entry_for_each_system(monkeypatch):
    w = Page(monkeypatch)
    both = [("Central services (Production)", "/reporting/open?system=production", "cbm-central-production"),
            ("Central services (Testing)", "/reporting/open", "cbm-central")]
    admin = {**DOUG, "isAdmin": True}
    assert _apps(w, MARK, monkeypatch) == both and _apps(w, admin, monkeypatch) == both
    # An older test copy: an administrator's own way in stays, under its name.
    w.links[FIRST].row["central_api_version"] = "1.0"
    assert _apps(w, MARK, monkeypatch) == both[:1]
    assert _apps(w, admin, monkeypatch) == [("Central services (Testing)", "/central/", "cbm-central"), both[0]]


def test_the_two_entries_are_in_the_system_admin_menu():
    two = [{"title": t, "url": u, "target": "t"} for t, u in (
        ("Central services (Testing)", "/reporting/open"),
        ("Central services (Production)", "/reporting/open?system=production"))]
    assert _bar_items(two) == [["System Admin", "Central services (Production)", "Central services (Testing)"]]


# --- the Reminders -----------------------------------------------------------------------------


def _talking(monkeypatch):
    """Each system has one report of the member with a message, and one they follow."""
    asked = []

    async def ask(settings, store, endpoint, body, **kw):
        c = stores.connection_of(store)
        asked.append((c, endpoint))
        if endpoint == "reports_mine":
            return {"reports": [{"id": f"mine-{c}", "title": "Mine", "conversation": [
                {"id": "m1", "from": "support", "at": "2026-12-22T10:00:00+00:00"}]}]}
        return {"reports": [{"id": f"followed-{c}", "summary": "Followed", "milestone": {
            "key": "k", "words": "Fixed in 0.530.0", "at": "2026-12-22T10:00:00+00:00"}}]}

    monkeypatch.setattr(service, "ask_central", ask)
    return asked


def test_reminders_come_from_both_and_each_link_names_its_system(monkeypatch):
    w = Page(monkeypatch)
    asked = _talking(monkeypatch)
    rows, wrong = run(members.reminders_in_both(w.live, MemoryDismissals(), MARK))
    assert wrong == [] and {(r["url"], r["reason"]) for r in rows} == {
        ("/reporting/reports/?report=mine-production&system=production", "Production: New message from the support team"),
        ("/reporting/reports/?report=followed-production&system=production", "Production: Fixed in 0.530.0"),
        ("/reporting/reports/?report=mine-central&system=central", "Testing: New message from the support team")}
    assert (FIRST, "reports_following") not in asked
    gone = MemoryDismissals()
    run(gone.add(MARK["userId"], next(r["key"] for r in rows if "mine-production" in r["url"]), None))
    left, _ = run(members.reminders_in_both(w.live, gone, MARK))
    assert len(left) == 2 and needs.report_items(left)[0]["dismiss"]


@pytest.mark.parametrize("bad", [PRODUCTION, FIRST])
def test_reminders_of_one_system_show_when_the_other_fails(monkeypatch, bad):
    w = Page(monkeypatch)
    _talking(monkeypatch)
    ask = service.ask_central

    async def half(settings, store, *a, **kw):
        if stores.connection_of(store) == bad:
            raise service.Unavailable("down")
        return await ask(settings, store, *a, **kw)

    monkeypatch.setattr(service, "ask_central", half)
    rows, wrong = run(members.reminders_in_both(w.live, None, MARK))
    assert rows and all(f"system={bad}" not in r["url"] for r in rows)
    assert [str(e) for e in wrong] == ["down"]


# --- one central system: everything as before ----------------------------------------------------


@pytest.mark.parametrize("one", ONE)
def test_an_application_with_one_central_system_has_none_of_it(monkeypatch, one):
    """A chapter with the switch on included."""
    w = Page(monkeypatch, **one)
    assert w.get("/api/state").json() == {"reports": True, "myReports": True, "detail": False}
    assert w.get("/api/test-copy").json() == {"testCopy": False}
    mine, network = w.get("/api/mine").json(), w.get("/api/network").json()
    assert set(mine) == {"waiting", "reports", "unavailable", "features"}
    assert mine["reports"] == [{"id": "r", "title": TEST_URL}] and "system" not in network
    assert w.post("/api/reports", **BODY).json()["sent"] is True
    assert w.post("/api/reports/r/follow", following=True).status_code == 200
    assert _apps(w, MARK, monkeypatch) == [("Central services", "/reporting/open", "cbm-central")]
    refused = w.post("/api/reports", **BODY, destination=PRODUCTION)
    assert refused.status_code == 422 and w.hosts() == {TEST_URL}


def test_two_central_systems_are_announced_to_help_and_the_test_copy(monkeypatch):
    w = Page(monkeypatch)
    assert w.get("/api/state").json()["destinations"] is True
    w.user = None
    assert w.get("/api/test-copy").json() == {"testCopy": True}
    assert w.get("/api/state").status_code == 401


def test_a_link_that_cannot_be_read_keeps_the_warning(monkeypatch):
    w = Page(monkeypatch)

    async def broken():
        raise RuntimeError("the database is down")

    w.links[PRODUCTION].get = broken
    assert w.get("/api/test-copy").json() == {"testCopy": True}
