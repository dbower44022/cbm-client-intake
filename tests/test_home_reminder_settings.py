"""System Settings' Reminders tab (prds/164-dismiss-reminders-plan.md, task 4;
rulings DR8 and DR21): the stored rules, the screen's changes, and what the
home page does with them."""

from __future__ import annotations

import json
import logging
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import apply_overrides, get_settings
from core.settings_store import Override, SettingsError, validate_value
from forms import info_request
from portal import reminder_rules as rr
from portal import reminder_store
from tests.test_home_needs import MENTOR_TEAM, _eng, _stamp, _standard
from tests.test_home_reminder_rules import Home, MemoryStore

ROOT = Path(__file__).resolve().parents[1]
KEY = "home_reminder_settings"
ADMIN = {"userName": "adm", "name": "Ada", "isAdmin": True, "userId": "u1", "token": "t", "teams": [], "roles": []}


@pytest.fixture(autouse=True)
def _clean():
    get_settings.cache_clear()
    rr._read.cache_clear()
    yield
    reminder_store.use(None)
    apply_overrides({})
    get_settings.cache_clear()


def _rules(text):
    return rr.current(SimpleNamespace(home_reminder_settings=text))


# --- what is stored ---------------------------------------------------------------------

def test_nothing_stored_is_the_starting_rules():
    rules = _rules("")
    assert [(r.percent, r.days) for r in rules.contact["client"]] == [(200, 31), (300, 60)]
    assert {t.key for t in rr.TYPES if not rules.on(t.key)} == {"partner", "funder"}   # DR22
    assert rules.days == {"notes": 30, "calendar": 14, "new": 7, "feedback": 30}


@pytest.mark.parametrize("text", [
    "not json", "[]", '"x"', "null", '{"types": []}', '{"types": {"calls": {"on": "no"}}}',
    '{"types": {"notes": {"days": 0}}}', '{"contact": {"client": []}}', '{"contact": {"client": [{}]}}',
    '{"contact": {"client": [{"id": "a", "percent": -5, "days": 3}]}}'])
def test_rules_that_cannot_be_read_give_the_starting_rules_never_none(text, caplog):
    with caplog.at_level(logging.WARNING, logger="cbm_intake.portal"):
        assert _rules(text) == rr.DEFAULTS
        assert _rules(text) == rr.DEFAULTS
    assert len([r for r in caplog.records if "starting rules" in r.getMessage()]) == 1
    with pytest.raises(SettingsError):
        validate_value(KEY, text)


def test_a_type_another_release_knows_is_left_alone():
    """What a later release stored survives this one."""
    text = json.dumps({"types": {"later": {"on": True}}, "contact": {"later": [{"id": "x"}]}})
    assert _rules(text) == rr.DEFAULTS
    after, _ = rr.change_type(text, "calls", False)
    assert json.loads(after)["types"]["later"] == {"on": True} and json.loads(after)["contact"]["later"]


# --- the changes ---------------------------------------------------------------------------

def test_a_type_is_switched_and_its_days_changed_in_words():
    text, words = rr.change_type("", "calls", False)
    assert words == "Calls: switched off." and not _rules(text).on("calls")
    text, words = rr.change_type(text, "notes", True, " 14 ")
    assert words == "Notes: 14 days, was 30." and _rules(text).days["notes"] == 14
    assert not _rules(text).on("calls")
    assert rr.change_type(text, "notes", True, "14") == (text, "")      # nothing to save


@pytest.mark.parametrize("bad", ["", "0", "-1", "1.5", "ten", None, True, 1.5, "3651", "٣", "1e3"])
def test_a_figure_that_is_not_a_whole_number_above_0_is_refused_in_words(bad):
    with pytest.raises(rr.RulesError, match="The number of days must be a whole number from 1 to 3,650"):
        rr.change_type("", "notes", True, bad)
    with pytest.raises(rr.RulesError, match="must be a whole number"):
        rr.change_rule("", "client", None, 250, bad)
    if bad != "3651":
        with pytest.raises(rr.RulesError, match="The percentage must be a whole number from 1 to 10,000"):
            rr.change_rule("", "client", None, bad, 40)


def test_a_rule_keeps_its_identity_when_changed_and_a_new_one_has_its_own():
    text, words = rr.change_rule("", "client", "first", "180", "28")
    assert words == "Client contact: rule changed from 200% or 31 days to 180% or 28 days."
    assert _rules(text).contact["client"][0] == rr.ContactRule("first", 180, 28)
    text, words = rr.change_rule(text, "client", None, 400, 90)
    assert words == "Client contact: rule added, 400% or 90 days."
    ids = [r.id for r in _rules(text).contact["client"]]
    assert ids[:2] == ["first", "second"] and len(set(ids)) == 3
    text, words = rr.remove_rule(text, "client", "second")
    assert words == "Client contact: rule removed, 300% or 60 days."
    assert [r.id for r in _rules(text).contact["client"]] == ["first", ids[2]]


def test_two_rules_with_the_same_figures_and_the_last_rule():
    for rule in (None, "first"):
        with pytest.raises(rr.RulesError, match="There is already a rule for 300% or 60 days"):
            rr.change_rule("", "client", rule, 300, 60)
    text, _ = rr.remove_rule("", "client", "first")
    with pytest.raises(rr.RulesError, match="switch Client contact off"):
        rr.remove_rule(text, "client", "second")
    with pytest.raises(rr.RulesError, match="no longer there"):
        rr.remove_rule(text, "client", "first")


# --- the endpoints ---------------------------------------------------------------------------

class SettingsMemory:
    """The settings table and its history."""

    def __init__(self):
        self.rows, self.history, self.down = {}, [], False

    async def load(self):
        if self.down:
            raise RuntimeError("database down")
        return dict(self.rows)

    async def set(self, key, value, *, actor="", reason="", **kw):
        validate_value(key, value)
        self.rows[key] = Override(key=key, value=value, reason=reason, updated_by=actor)
        self.history.append((key, actor, reason))
        return self.rows[key]

    async def clear(self, key, *, actor="", reason=""):
        self.history.append((key, actor, reason))
        return self.rows.pop(key, None) is not None


@pytest.fixture
def admin(monkeypatch):
    def make(user=ADMIN, rules="true"):
        for k, v in {"SESSION_SECRET": "s", "SETUP_ENABLED": "true", "DATABASE_URL": "postgresql://x/y",
                     "HOME_REMINDER_RULES": rules}.items():
            monkeypatch.setenv(k, v)
        get_settings.cache_clear()
        monkeypatch.setattr("setup.router.current_user", lambda r: user)

        async def no_log(*a, **k):
            return None

        monkeypatch.setattr("setup.router.action_log.log_action", no_log)
        app = create_app([info_request.SPEC])
        app.state.settings_store = store = SettingsMemory()
        return TestClient(app), store
    return make


def test_a_change_is_in_force_at_once_and_in_the_history(admin):
    c, store = admin()
    got = c.get("/setup/api/reminders").json()
    assert got["inUse"] and not got["changed"] and got["problem"] is None
    # Calendar joins the tab with CALENDAR_REMINDERS (#178), the two of the
    # email templates with TEMPLATE_REVIEW (#179).
    assert [t["key"] for t in got["types"]] == [t.key for t in rr.TYPES if t.key not in ("calendar", "review", "reviewed", "wording")]
    assert len(got["contact"][0]["rules"]) == 2
    r = c.put("/setup/api/reminders/types/calls", json={"on": False})
    assert r.status_code == 200 and r.json()["changed"]
    assert not rr.current(get_settings()).on("calls")
    r = c.post("/setup/api/reminders/contact/client", json={"percent": "400", "days": "90"})
    assert [x["percent"] for x in r.json()["contact"][0]["rules"]] == [200, 300, 400]
    new = r.json()["contact"][0]["rules"][2]["id"]
    assert c.put(f"/setup/api/reminders/contact/client/{new}", json={"percent": 500, "days": 90}).status_code == 200
    assert c.delete(f"/setup/api/reminders/contact/client/{new}").status_code == 200
    assert [(h[1], h[2]) for h in store.history] == [
        ("adm", "Calls: switched off."), ("adm", "Client contact: rule added, 400% or 90 days."),
        ("adm", "Client contact: rule changed from 400% or 90 days to 500% or 90 days."),
        ("adm", "Client contact: rule removed, 500% or 90 days.")]
    # The same again changes nothing and writes no history.
    assert c.put("/setup/api/reminders/types/calls", json={"on": False}).status_code == 200
    assert len(store.history) == 4
    # Back to the starting rules, by the page's own reset.
    assert c.request("DELETE", f"/setup/api/settings/{KEY}", json={"reason": "r"}).status_code == 200
    assert not c.get("/setup/api/reminders").json()["changed"]


def test_a_refusal_is_in_words_and_saves_nothing(admin):
    c, store = admin()
    for method, path, body in (
            ("PUT", "types/notes", {"on": True, "days": "soon"}), ("PUT", "types/nothing", {"on": True}),
            ("POST", "contact/client", {"percent": 200, "days": 31}), ("POST", "contact/client", {}),
            ("POST", "contact/staff", {"percent": 200, "days": 31}), ("DELETE", "contact/client/gone", None)):
        r = c.request(method, f"/setup/api/reminders/{path}", json=body)
        assert r.status_code == 400 and isinstance(r.json()["detail"], str) and r.json()["detail"].endswith("."), path
    assert not store.history


def test_another_administrators_change_stands(admin):
    c, store = admin()
    text, _ = rr.change_type("", "staff", False)
    store.rows[KEY] = Override(key=KEY, value=text)            # saved by another process
    c.put("/setup/api/reminders/types/calls", json={"on": False})
    rules = _rules(store.rows[KEY].value)
    assert not rules.on("staff") and not rules.on("calls")
    store.down = True
    r = c.put("/setup/api/reminders/types/course", json={"on": False})
    assert r.status_code == 503 and "nothing was saved" in r.json()["detail"]


def test_with_the_switch_off_the_screen_reads_and_saves_nothing(admin):
    c, store = admin(rules="false")
    assert c.get("/setup/api/reminders").json()["inUse"] is False
    r = c.put("/setup/api/reminders/types/calls", json={"on": False})
    assert r.status_code == 409 and "nothing was saved" in r.json()["detail"] and not store.history


def test_only_an_administrator(admin):
    c, store = admin(user={**ADMIN, "isAdmin": False, "teams": [MENTOR_TEAM]})
    assert c.get("/setup/api/reminders").status_code == 403
    assert c.put("/setup/api/reminders/types/calls", json={"on": False}).status_code == 403
    assert c.post("/setup/api/reminders/contact/client", json={"percent": 1, "days": 1}).status_code == 403
    assert c.delete("/setup/api/reminders/contact/client/first").status_code == 403
    assert not store.history


# --- what the home page does with them ------------------------------------------------------

def _set(text):
    apply_overrides({KEY: text})


def test_a_type_switched_off_leaves_the_home_page_and_is_not_read(monkeypatch):
    reminder_store.use(MemoryStore())
    crm = _standard()
    crm.owned[0]["lastContactDate"] = _stamp(timedelta(days=-40))
    home = Home(monkeypatch, crm, teams=(MENTOR_TEAM, "Client Administration Team"))
    assert {i["kind"] for i in home.rows()} == {"contact", "notes", "new", "staff"}
    text = ""
    for key in ("client", "notes", "new", "staff"):
        text, _ = rr.change_type(text, key, False, rr.DEFAULTS.days.get(key))
    _set(text)
    crm.calls.clear()
    assert home.rows() == []
    assert "list CEngagement" not in crm.calls            # the staff queue


def test_the_days_and_a_third_rule_take_effect(monkeypatch):
    reminder_store.use(store := MemoryStore())
    crm = _standard()
    crm.comentored[0]["lastContactDate"] = _stamp(timedelta(days=-1))
    crm.owned = [_eng("e1", "Active", meetingCadence="Monthly", lastContactDate=_stamp(timedelta(days=-125)),
                      engagementAssignedDate=_stamp(timedelta(days=-10)))]
    home = Home(monkeypatch, crm)
    [second] = home.rows("contact")
    home.dismiss(second)
    assert home.rows("contact") == [] and home.rows("new") == [] and home.rows("notes")
    text, _ = rr.change_rule("", "client", None, 400, 90)
    text, _ = rr.change_type(text, "new", True, 14)
    text, _ = rr.change_type(text, "notes", True, 2)
    _set(text)
    assert len(home.rows("contact")) == 1 and len(home.rows("new")) == 1 and home.rows("notes") == []
    # A dismissed rule whose figures change stays dismissed.
    text, _ = rr.change_rule("", "client", "second", 310, 61)
    _set(text)
    assert home.rows("contact") == [] and store.rows


# --- the page -------------------------------------------------------------------------------

def test_the_tab_is_on_the_page_and_no_button_is_disabled():
    html = (ROOT / "setup/frontend/index.html").read_text()
    js = (ROOT / "setup/frontend/reminders.js").read_text()
    app = (ROOT / "setup/frontend/app.js").read_text()
    assert 'data-tab="reminders"' in html and html.index("reminders.js") < html.index('src="app.js"')
    assert ".disabled" not in js and "confirm(" not in js and "alert(" not in js
    foot = html[html.index('id="remSave"'):html.index("</form>")]
    assert foot.index("remSave") < foot.index("remCancel")
    assert 'if (key === REMINDER_KEY) { selectTab("reminders")' in app
