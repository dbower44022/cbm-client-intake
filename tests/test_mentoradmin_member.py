"""Members in Mentor Administration: the Contact type that follows a
profile's type, the sign-in window's words for a member, Email Setup's
messages, and the removal of Add a member (Doug, 12-14-26: every member joins
through the registration form; no staff screen creates one)."""
from __future__ import annotations

import itertools
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.config import get_settings
from mentoradmin import service


@pytest.fixture(autouse=True)
def _fresh_settings():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class Crm:
    """An in-memory CRM: find_one, create, get, update."""

    def __init__(self):
        self.rows: dict[str, dict[str, dict]] = {}
        self.created: list[tuple[str, dict]] = []
        self.updated: list[tuple[str, str, dict]] = []
        self._ids = itertools.count(1)

    def add(self, entity, **row):
        row.setdefault("id", f"{entity[:2].lower()}{next(self._ids)}")
        self.rows.setdefault(entity, {})[row["id"]] = row
        return row

    async def find_one(self, entity, attribute, value, select=None):
        for row in self.rows.get(entity, {}).values():
            if (row.get(attribute) or "") == value:
                return dict(row)
        return None

    async def create(self, entity, payload):
        row = self.add(entity, **dict(payload))
        self.created.append((entity, dict(payload)))
        return dict(row)

    async def get(self, entity, record_id, select=None):
        return dict(self.rows[entity][record_id])

    async def update(self, entity, record_id, payload):
        self.updated.append((entity, record_id, dict(payload)))
        self.rows[entity][record_id].update(payload)
        return dict(self.rows[entity][record_id])


# --- the Contact's type follows the profile's type ------------------------------------

@pytest.mark.parametrize("before, after, stored, expected", [
    ("Mentor", "Member", ["Mentor", "Client"], ["Client", "Member"]),
    ("Member", "Mentor", ["Member"], ["Mentor"]),
    (None, "Member", ["Mentor"], ["Member"]),                 # blank counts as Mentor
    ("Member", "Co-Mentor Only", ["Member", "Donor"], ["Donor", "Mentor"]),
])
@pytest.mark.asyncio
async def test_the_contact_type_swaps_one_value(before, after, stored, expected):
    crm = Crm()
    c = crm.add("Contact", cContactType=stored)
    crm.add("CMentorProfile", id="m1", contactRecordId=c["id"])
    assert await service.swap_contact_member_type(crm, "m1", before, after) == []
    assert crm.rows["Contact"][c["id"]]["cContactType"] == expected


@pytest.mark.asyncio
async def test_a_change_between_mentoring_types_leaves_the_contact_alone():
    crm = Crm()
    c = crm.add("Contact", cContactType=["Mentor"])
    crm.add("CMentorProfile", id="m1", contactRecordId=c["id"])
    await service.swap_contact_member_type(crm, "m1", "Mentor", "Co-Mentor Only")
    assert crm.updated == []


# --- Add a member is gone (Doug, 12-14-26) --------------------------------------------

_USER = {"userId": "u1", "userName": "staff", "name": "Staff Member", "isAdmin": False,
         "teamsNames": {"t1": "Mentor Administration Team"}}
_ROOT = Path(__file__).resolve().parent.parent
_PERSON = {"firstName": "Angela", "lastName": "Fournier",
           "emailAddress": "angela@home.example", "mentorStatus": "Active"}


def _app(monkeypatch):
    from forms import info_request
    from core.app import create_app

    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    # A deployment that still sets the retired variable starts as before.
    monkeypatch.setenv("MEMBER_ADD", "true")
    get_settings.cache_clear()
    monkeypatch.setattr("mentoradmin.router.current_user", lambda request, key=None: _USER)
    monkeypatch.setattr("mentoradmin.router.is_member", lambda user, teams: True)
    return create_app([info_request.SPEC])


def test_no_route_creates_a_member(monkeypatch):
    """The address that made a Contact and a profile answers 405 (its GET, the
    list, stays), whatever the retired variable says, and writes nothing."""
    crm = Crm()
    monkeypatch.setattr("mentoradmin.router.client_for", lambda settings, user: crm)
    with TestClient(_app(monkeypatch)) as c:
        r = c.post("/mentoradmin/api/mentors", json=_PERSON)
        session = c.get("/mentoradmin/api/session").json()
    assert r.status_code in (404, 405)
    assert crm.created == [] and crm.updated == []
    assert "memberAdd" not in session


def test_the_service_and_router_hold_no_member_create():
    from mentoradmin import router

    for name in ("add_member", "MemberExists", "_member_fields", "MEMBER_START_STATUSES"):
        assert not hasattr(service, name), name
    assert not hasattr(router, "add_member") and not hasattr(router, "MemberIn")
    # Mentor Administration creates no mentor profile and no Contact anywhere.
    for module in ("service.py", "router.py"):
        text = (_ROOT / "mentoradmin" / module).read_text()
        assert "create(MENTOR_PROFILE" not in text and "create(CONTACT_ENTITY" not in text
        assert "find_create_or_fill" not in text


def test_the_page_offers_no_add_a_member():
    for name in ("index.html", "app.js", "styles.css"):
        text = (_ROOT / "mentoradmin" / "frontend" / name).read_text()
        low = text.lower()
        assert "add a member" not in low and "add the member" not in low, name
        assert "addmember" not in low and "memberadd" not in low, name
    # The page never posts to the list's address.
    assert not [line for line in _page_script().splitlines()
                if 'api("/mentors"' in line and "POST" in line]


def test_the_switch_is_retired():
    from core import config, settings_areas, settings_registry
    from core.config import Settings

    assert not hasattr(Settings(_env_file=None), "member_add")
    assert "member_add" not in {s.key for s in settings_registry.SETTINGS}
    assert "member_add" not in Path(settings_areas.__file__).read_text()
    fixture = (_ROOT / "tests/fixtures/setup_payload_before_integrations.json").read_text()
    assert "member_add" not in fixture and "Add members in Mentor Administration" not in fixture
    # A deployment that still sets the variable starts as before ...
    assert Settings(_env_file=None, member_add=True) is not None
    # ... and a stored override row for it changes nothing and breaks nothing.
    get_settings.cache_clear()
    before = get_settings().model_dump()
    try:
        config.apply_overrides({"member_add": True})
        assert get_settings().model_dump() == before
        assert not hasattr(get_settings(), "member_add")
    finally:
        config.apply_overrides({})


# --- a member is never called a mentor in the sign-in window (#102, 12-13-26) --

def _active_profile_client(mentor_type):
    from tests.test_mentoradmin import ProvisionClient

    return ProvisionClient(profile={
        "id": "m1", "name": "Pat Example", "mentorStatus": "Active",
        "mentorType": mentor_type, "assignedUserId": None, "cbmEmail": "",
        "contactRecordId": "c1",
    }, contact={"id": "c1", "firstName": "Pat", "lastName": "Example"})


async def _events(gen):
    return [ev async for ev in gen]


@pytest.mark.asyncio
@pytest.mark.parametrize("mentor_type,word,other", [
    ("Member", "member", "mentor"), ("Mentor", "mentor", "member"), (None, "mentor", "member"),
])
async def test_a_missing_mailbox_names_the_person_by_the_profiles_type(mentor_type, word, other):
    """With a Workspace connection that says the mailbox is missing, no
    sign-in is made (the guard, unchanged), and the line says "approving this
    member" for a profile typed Member, "this mentor" for everyone else."""
    from core.google_directory import MailboxStatus
    from tests.test_mentoradmin import FakeDirectory

    c = _active_profile_client(mentor_type)
    events = await _events(service.provision_mentor_user_steps(
        c, c, "m1", team_name="Mentor Team",
        directory=FakeDirectory(MailboxStatus.MISSING), create_mailbox=False))
    assert c.created == []                       # no sign-in for a missing mailbox
    last = events[-1]
    assert last["status"] == "error" and "does not exist" in last["message"]
    assert f"before approving this {word}" in last["message"]
    said = " ".join(e.get("message", "") for e in events)
    assert other not in said.replace("cbmentors.org", "")


@pytest.mark.asyncio
async def test_with_no_workspace_connection_the_sign_in_is_made_and_named_for_a_member():
    """No connection at all (no directory): the mailbox check cannot run and
    the sign-in is made, as before. Its lines never call a member a mentor."""
    c = _active_profile_client("Member")
    events = await _events(service.provision_mentor_user_steps(
        c, c, "m1", team_name="Mentor Team", directory=None))
    assert [e for e, _ in c.created] == ["User"]
    assert events[-1]["step"] == "done"
    said = (" ".join(e.get("message", "") for e in events)
            .replace("Mentor Team", "").replace("cbmentors.org", ""))
    assert "mentor" not in said and "member's contact record" in said


def test_person_word():
    assert service.person_word({"mentorType": "Member"}) == "member"
    assert service.person_word({"mentorType": "Mentor"}) == "mentor"
    assert service.person_word({}) == "mentor" and service.person_word(None) == "mentor"


def _node(script):
    import shutil
    import subprocess

    if shutil.which("node") is None:
        pytest.skip("node not installed")
    return subprocess.run(["node", "-e", script], capture_output=True, text=True,
                          check=True, env={"TZ": "America/New_York", "PATH": "/usr/bin:/bin"}).stdout.strip()


def _page_script():
    return (_ROOT / "mentoradmin/frontend/app.js").read_text()


def test_the_list_shows_the_local_day_a_profile_was_created():
    """Created at 7:42 PM Eastern on Dec 13 is stored as 00:42 UTC on Dec 14;
    the list showed 2026-12-14 while the profile showed Dec 13."""
    import json

    js = _page_script()
    code = js[js.index("  function fmtDate(v) {"):js.index("  function num(v)")]
    out = json.loads(_node(
        "var window = globalThis;\n" + code + """
var plain = [fmtDate("2026-12-14 00:42:10"), fmtDate("2026-12-13 15:00:00"), fmtDate(""), fmtDate("2026-12-14")];
window.CBMFormat = { date: function (v) { return "shared:" + v; } };
console.log(JSON.stringify({ plain: plain, shared: fmtDate("2026-12-14 00:42:10") }));
"""))
    assert out["plain"] == ["2026-12-13", "2026-12-13", "—", "2026-12-14"]
    assert out["shared"] == "shared:2026-12-14 00:42:10"   # UI-32's formatter where loaded


def test_the_page_names_a_member_in_the_sign_in_window_and_notice():
    import json

    js = _page_script()
    code = js[js.index("  function personWord(m)"):js.index("  function rebaseline()")]
    out = json.loads(_node(code + """
console.log(JSON.stringify([personWord({mentorType: "Member"}), personWord({mentorType: "Mentor"}),
  personWord({}), personWord(null)]));"""))
    assert out == ["member", "mentor", "mentor", "mentor"]
    assert "Setting up the mentor's" not in js and "The mentor's mailbox" not in js
    assert '"Saved. Setting up " + setupWords(personWord(current), what' in js
    assert 'h.textContent = "Setting up " + setupWords(who, what' in js


# --- the connection in use is named, never skipped or hidden (#118, option A) --

@pytest.mark.asyncio
async def test_no_workspace_connection_is_said_in_the_window():
    for mentor_type, word in (("Member", "member"), ("Mentor", "mentor")):
        c = _active_profile_client(mentor_type)
        events = await _events(service.provision_mentor_user_steps(
            c, c, "m1", team_name="Mentor Team", directory=None))
        assert events[0] == {
            "step": "mailbox", "status": "done",
            "message": f"No Google Workspace connection: the {word}'s mailbox "
                       "pat.example@cbmentors.org was not checked."}
        assert [e for e, _ in c.created] == ["User"]     # the sign-in is still made


class _EmptyStore:
    async def get_google_config(self):
        return None

    async def get_meta(self, key):
        return None

    async def dispose(self):
        pass


class _Dir:
    def __init__(self):
        self.asked = []

    async def mailbox_status(self, email):
        from core.google_directory import MailboxStatus

        self.asked.append(email)
        return MailboxStatus.EXISTS


def _setup_client(monkeypatch, directory):
    from tests import test_mentoradmin as tm

    tm._authed(monkeypatch)
    monkeypatch.setenv("GOOGLE_DELEGATED_ADMIN", "admin@example.org")
    monkeypatch.setattr("mentoradmin.router.make_app_config_store", lambda s: _EmptyStore())
    monkeypatch.setattr("mentoradmin.router._settings_directory", lambda s: directory)
    return TestClient(tm._app(monkeypatch))


def test_email_setup_says_the_connection_comes_from_system_settings(monkeypatch):
    with _setup_client(monkeypatch, _Dir()) as c:
        data = c.get("/mentoradmin/api/setup/google").json()
    assert data["configured"] is False and data["fromSystemSettings"] is True
    assert "comes from System Settings" in _page_script()


def test_email_setup_with_no_connection_anywhere_still_says_not_configured(monkeypatch):
    with _setup_client(monkeypatch, None) as c:
        data = c.get("/mentoradmin/api/setup/google").json()
        r = c.post("/mentoradmin/api/setup/google/test", json={"delegated_admin": ""})
    assert data["configured"] is False and data["fromSystemSettings"] is False
    assert r.status_code == 400 and "Provide (or save)" in r.json()["detail"]


def test_test_connection_tests_the_connection_in_use(monkeypatch):
    d = _Dir()
    with _setup_client(monkeypatch, d) as c:
        r = c.post("/mentoradmin/api/setup/google/test", json={"delegated_admin": ""})
    assert r.status_code == 200, r.text
    assert d.asked == ["admin@example.org"]
    assert r.json() == {"ok": True, "message": "The connection from System Settings works: "
                        "connected to Google Workspace and found admin@example.org."}


# --- the provisioning window's Close is never disabled (#133, #118 (e)) ------

def test_close_stays_live_while_the_run_works_and_says_why():
    """A press of Close, or Escape, while the run works keeps the window open
    and says so; after the run ends the same press closes it."""
    import json

    js = _page_script()
    code = js[js.index("  function buildProvisionModal("):js.index("  function escapeHtml(s)")]
    assert "closeBtn.disabled" not in code
    code = js[js.index("  function setupWords("):js.index("  function rebaseline()")] + code
    out = json.loads(_node("""
function El(tag) { this.tagName = tag; this.children = []; this.hidden = false; this.textContent = "";
  this.listeners = {}; this.removed = false; this.attrs = {}; }
El.prototype.appendChild = function (c) { this.children.push(c); return c; };
El.prototype.addEventListener = function (t, f) { this.listeners[t] = f; };
El.prototype.setAttribute = function (k, v) { this.attrs[k] = v; };
El.prototype.remove = function () { this.removed = true; };
El.prototype.focus = function () {};
El.prototype.querySelector = function () { return new El("span"); };
var made = [], keys = null;
var document = {
  getElementById: function () { return null; },
  createElement: function (t) { var e = new El(t); made.push(e); return e; },
  addEventListener: function (t, f) { keys = f; }, removeEventListener: function () {},
  body: new El("body"),
};
var current = null;
var PROV_ICON = {};
""" + code + """
var m = buildProvisionModal("login", "member");
var btn = made.filter(function (e) { return e.tagName === "button"; })[0];
var msg = made.filter(function (e) { return e.className === "prov-busy"; })[0];
var overlay = made[0];
var r = { label: btn.textContent, disabled: !!btn.disabled, msgHidden0: msg.hidden };
btn.listeners.click();
r.afterPress = { open: !overlay.removed, msgHidden: msg.hidden, text: msg.textContent };
msg.hidden = true; keys({ key: "Escape" });
r.afterEscape = { open: !overlay.removed, msgHidden: msg.hidden };
m.finish();
r.finishedMsgHidden = msg.hidden;
btn.listeners.click();
r.closedAfterRun = overlay.removed;
console.log(JSON.stringify(r));
"""))
    assert out["label"] == "Close" and out["disabled"] is False and out["msgHidden0"] is True
    assert out["afterPress"]["open"] is True and out["afterPress"]["msgHidden"] is False
    assert out["afterPress"]["text"].startswith("Still setting up the member's login…")
    assert "temporary password" in out["afterPress"]["text"]
    assert out["afterEscape"] == {"open": True, "msgHidden": False}
    assert out["finishedMsgHidden"] is True and out["closedAfterRun"] is True
