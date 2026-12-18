"""System Settings — the override layer, the page, readiness, diff and jobs.

Covers the rulings that are easy to regress: the denylist is refused at the
server (not merely hidden), a bad value can never take the app down, a scoped
override does not change the process-wide configuration, and a mutating job
refuses to apply a plan that has moved.
"""

from __future__ import annotations

from pathlib import Path

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from core import config as config_module
from core.app import create_app
from core.config import apply_overrides, get_settings, overrides_version
from core.settings_registry import DENYLIST, SETTINGS, is_editable
from core.settings_store import (
    Override,
    SettingsError,
    global_overrides,
    setting_for_user,
    validate_value,
)
from forms import info_request
from setup import jobs as jobs_mod
from setup import snapshot as snapshot_mod
from setup.service import page_payload

_ADMIN = {"userName": "adm", "name": "Ada", "isAdmin": True, "userId": "u1",
          "token": "t", "teams": [], "roles": []}
_STAFF = {"userName": "stf", "name": "Sam", "isAdmin": False, "userId": "u2",
          "token": "t", "teams": ["Mentor Team"], "roles": []}


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


# --- the override layer ------------------------------------------------------

def test_override_applies_and_coerces():
    assert get_settings().worker_batch_size == 10
    apply_overrides({"worker_batch_size": "25", "gmail_sync": "true"})
    s = get_settings()
    assert s.worker_batch_size == 25 and isinstance(s.worker_batch_size, int)
    assert s.gmail_sync is True


def test_a_reference_captured_at_boot_sees_later_overrides():
    """The 2026-08-09 regression: `create_app` captures a settings object once
    and its request handlers close over it. If an override produced a NEW object
    every one of those references would stay frozen at boot — the save would
    succeed and change nothing."""
    captured = get_settings()          # what create_app does
    assert captured.env_label == ""
    apply_overrides({"env_label": "Test Bench"})
    assert captured.env_label == "Test Bench"
    assert captured.environment == "Test Bench"
    assert captured is get_settings()


def test_clearing_an_override_restores_the_deployment_value():
    captured = get_settings()
    baseline = captured.worker_batch_size
    apply_overrides({"worker_batch_size": "25"})
    assert captured.worker_batch_size == 25
    apply_overrides({})
    assert captured.worker_batch_size == baseline


def test_bad_override_leaves_the_configuration_unchanged():
    """Ruling 6: a broken override must never silently reconfigure the app."""
    apply_overrides({"worker_batch_size": "twenty"})
    assert get_settings().worker_batch_size == 10
    # And from a good state it keeps the good state rather than reverting.
    apply_overrides({"worker_batch_size": "25"})
    apply_overrides({"worker_batch_size": "twenty"})
    assert get_settings().worker_batch_size == 25


def test_version_bumps_only_on_change():
    apply_overrides({"gmail_sync": "true"})
    first = overrides_version()
    apply_overrides({"gmail_sync": "true"})
    assert overrides_version() == first
    apply_overrides({"gmail_sync": "false"})
    assert overrides_version() == first + 1


def test_cache_clear_resets_overrides_too():
    apply_overrides({"worker_batch_size": "99"})
    assert get_settings().worker_batch_size == 99
    get_settings.cache_clear()
    assert get_settings().worker_batch_size == 10


# --- the denylist and validation --------------------------------------------

@pytest.mark.parametrize("key", ["database_url", "app_encryption_key", "release_tag"])
def test_the_three_impossible_keys_are_refused(key):
    """Doug's ruling, 2026-08-28: all settings editable unless a change would
    make the system unusable. These three are not merely dangerous — each is
    impossible or destructive in a way no verification can cover, and the
    refusal says which."""
    assert not is_editable(key)
    with pytest.raises(SettingsError) as e:
        validate_value(key, "anything")
    assert "cannot be changed here" in str(e.value)
    assert "deployment configuration" in str(e.value)


@pytest.mark.parametrize("key", ["espo_api_key", "espo_dry_run", "session_secret",
                                 "settings_overrides", "setup_enabled",
                                 "google_service_account_json"])
def test_the_dangerous_keys_are_now_editable(key):
    """They used to be hidden. Hiding pushed the risk onto whoever edits the
    deployment configuration by hand with no check at all — a worse place for
    it. They are editable now, through the verified path."""
    assert is_editable(key)
    assert key not in DENYLIST


def test_the_tiers_do_not_overlap_and_are_all_editable():
    """A key that is both 'impossible' and 'verified' would render a control the
    server always refuses. And a lockout key must be editable, or its countdown
    — the only mechanism that survives an admin being locked out — is dead code."""
    from core.settings_registry import LOCKOUT_KEYS, VERIFIED_KEYS

    assert not (LOCKOUT_KEYS & VERIFIED_KEYS)
    assert not (LOCKOUT_KEYS & DENYLIST)
    assert not (VERIFIED_KEYS & DENYLIST)
    for key in LOCKOUT_KEYS | VERIFIED_KEYS:
        assert is_editable(key), f"{key} is in a safety tier but is not editable"


def test_every_lockout_key_gets_a_countdown():
    """No probe can detect 'the app works perfectly and will not let anyone back
    in', so these MUST get the confirm-or-revert deadline rather than relying on
    a check."""
    from core.settings_registry import LOCKOUT_KEYS
    from setup.router import _revert_deadline

    for key in LOCKOUT_KEYS:
        assert _revert_deadline(key) is not None, f"{key} has no countdown"


def test_a_key_with_no_lockout_risk_gets_no_countdown():
    """The countdown is disruptive — an unattended change undoes itself. It must
    fire only where the alternative is being locked out."""
    from setup.router import _revert_deadline

    assert _revert_deadline("worker_batch_size") is None
    assert _revert_deadline("espo_api_key") is None  # probed instead


def test_no_secret_reaches_the_history_table():
    """History answers 'when did this change and who did it'. For a secret,
    'to what' is nobody's business and would put plaintext credentials in a
    table nothing encrypts."""
    from core.settings_store import _history_value

    assert _history_value("espo_api_key", "hunter2") == "(secret set)"
    assert _history_value("worker_batch_size", "25") == "25"
    assert _history_value("espo_api_key", None) is None


def test_a_secret_value_never_leaves_the_server():
    """Editable, never readable. You can set a new one; you can never read the
    old one back."""
    o = _override("espo_api_key", "hunter2")
    d = o.as_dict()
    assert d["value"] == ""
    assert d["isSet"] is True
    assert "hunter2" not in str(d)


def test_unknown_key_refused():
    with pytest.raises(SettingsError):
        validate_value("not_a_setting", "x")


def test_unparseable_value_refused_before_storage():
    with pytest.raises(SettingsError):
        validate_value("worker_batch_size", "lots")


# A refused value says only the check's own plain sentence (#142, the live
# check of 12-16-26 showed an administrator the validation library's wrapper).
_WRAPPER = ("validation error", "Settings", "[type=", "input_value", "pydantic", "http",
            "Value error", "is not a valid value for")


@pytest.mark.parametrize("key, value, words", [
    # a check written in this repository: its own sentence, with a capital
    ("sandbox_reset_hold_through", "12-20-26",
     "Write the date as YYYY-MM-DD, for example 2026-12-20, or leave it empty."),
    # a number that is not a number
    ("worker_batch_size", "lots", "Type a whole number."),
    # a choice that is not offered
    ("gdrive_identity", "robot", "Choose one of these values: 'user' or 'service'."),
    # a switch that is neither on nor off
    ("espo_dry_run", "maybe", "Choose On or Off."),
    # a website setting's own check
    ("website_color_base", "red", "A colour is written #RRGGBB, such as #173B60."),
])
def test_a_refused_value_says_only_the_plain_sentence(key, value, words):
    with pytest.raises(SettingsError) as e:
        validate_value(key, value)
    said = str(e.value)
    assert said == words
    assert key not in said and value not in said
    for piece in _WRAPPER:
        assert piece not in said


def test_a_number_out_of_range_is_said_in_words():
    """No setting declares a range in ``Settings`` today, so the wording is
    proved on the library's own error for each bound."""
    from pydantic import BaseModel, Field, ValidationError

    from core.settings_store import refusal_words

    class Ranged(BaseModel):
        hour: int = Field(0, ge=0, le=23)
        more: int = Field(1, gt=0, lt=10)

    for field, value, words in [("hour", 24, "Type a number that is 23 or less."),
                                ("hour", -1, "Type a number that is 0 or more."),
                                ("more", 0, "Type a number that is more than 0."),
                                ("more", 10, "Type a number that is less than 10.")]:
        with pytest.raises(ValidationError) as e:
            Ranged(**{field: value})
        assert refusal_words(e.value, field) == words


def test_a_refusal_with_no_words_of_its_own_gets_a_plain_fallback():
    from pydantic import BaseModel, ValidationError

    from core.settings_store import REFUSAL_FALLBACK, plain_sentence, refusal_words

    class Shaped(BaseModel):
        when: dict[str, int] = {}

    with pytest.raises(ValidationError) as e:
        Shaped(when="soon")
    assert refusal_words(e.value, "when") == REFUSAL_FALLBACK
    # Not a validation error at all, and a problem in another setting.
    assert refusal_words(RuntimeError("boom at 0x7f"), "when") == REFUSAL_FALLBACK
    assert refusal_words(e.value, "other") == REFUSAL_FALLBACK
    assert plain_sentence("") == REFUSAL_FALLBACK
    assert plain_sentence("6 characters is the least it may be.") == "6 characters is the least it may be."
    assert plain_sentence("give a whole number") == "Give a whole number."


def test_valid_value_accepted():
    validate_value("worker_batch_size", "12")
    validate_value("gmail_sync", "true")
    validate_value("gdrive_identity", "service")


def test_a_curated_key_is_denylisted_only_when_read_only():
    """An editable control the server always refuses is a lie. The one allowed
    overlap is a spec marked `readonly`, which is curated precisely so the value
    is VISIBLE and explained rather than hidden, and renders no control."""
    from core.settings_registry import BY_KEY

    for key in {s.key for s in SETTINGS} & DENYLIST:
        assert BY_KEY[key].readonly, f"{key} is curated, denylisted and editable"


def test_boot_read_settings_are_on_the_page_and_marked_restart():
    """Doug's ruling, 2026-08-28: every setting belongs on the page. Hiding one
    where it cannot be viewed or edited is not acceptable.

    This reverses the v0.190.1 lesson rather than forgetting it. That failure
    was a setting that SILENTLY did nothing — offered with a "next deploy"
    badge while create_app mounted routers from the environment before the
    override layer loaded, so the override never applied at all and toggling
    events_enabled produced a portal tile whose routes did not exist. The fix is
    both halves: `boot_overrides.load_at_boot` now installs overrides BEFORE
    create_app reads anything, so a restart really does apply them, and the row
    shows which value is in force meanwhile."""
    from core.settings_registry import (
        BOOT_READ_KEYS, BY_KEY, GROUP_FOUNDATIONS, GROUP_RESTART,
    )

    for key in BOOT_READ_KEYS:
        spec = BY_KEY.get(key)
        assert spec is not None, f"{key} is boot-read but not on the page"
        if key in DENYLIST:
            # Read-only and unchangeable by any means available here, so it
            # belongs with the other foundations. "Restart required" promises
            # that a restart WOULD apply your change, which is false for these.
            assert spec.group == GROUP_FOUNDATIONS
            assert spec.readonly
        else:
            assert spec.group == GROUP_RESTART
            assert spec.restart, f"{key} must be marked as needing a restart"
            assert not spec.readonly


def test_the_release_tag_is_visible_but_never_editable():
    """It is stamped into the image. A stored override would survive a restart
    and make the deployment misreport which image it is running — so it is
    curated read-only, which is visible-and-explained rather than hidden."""
    from core.settings_registry import BY_KEY

    assert "release_tag" in BY_KEY          # on the page
    assert BY_KEY["release_tag"].readonly   # but no control
    assert not is_editable("release_tag")
    with pytest.raises(SettingsError):
        validate_value("release_tag", "v9.9.9")


def test_a_stored_denylisted_row_is_ignored_on_load():
    """A row can outlive the rule that allowed it — filtering only on write
    would leave a stale override live forever. Uses a genuinely denylisted key:
    the boot-read ones are permitted now."""
    rows = {
        "database_url": _override("database_url", "postgres://elsewhere"),
        "worker_batch_size": _override("worker_batch_size", "7"),
    }
    assert global_overrides(rows) == {"worker_batch_size": "7"}


def test_a_boot_read_override_now_survives_the_load():
    """The other half of the ruling: these must actually reach the config layer,
    or "takes effect on restart" would still be a promise the app cannot keep."""
    rows = {"events_enabled": _override("events_enabled", "true")}
    assert global_overrides(rows) == {"events_enabled": "true"}


# --- scoped rollout ----------------------------------------------------------

def _override(key, value, **kw):
    return Override(key=key, value=value, **kw)


def test_scoped_override_is_excluded_from_global_config():
    rows = {
        "gcal_events": _override("gcal_events", "true", scope_teams=("Mentor Team",)),
        "worker_batch_size": _override("worker_batch_size", "5"),
    }
    assert global_overrides(rows) == {"worker_batch_size": "5"}


def test_scoped_override_applies_only_to_matching_users(monkeypatch):
    from core import settings_store

    monkeypatch.setattr(
        settings_store, "_scoped",
        {"gcal_events": _override("gcal_events", "true", scope_teams=("Mentor Team",))},
    )
    s = get_settings()
    assert s.gcal_events is False
    assert setting_for_user("gcal_events", _STAFF, s) is True     # in the team
    assert setting_for_user("gcal_events", _ADMIN, s) is False    # not in the team
    assert setting_for_user("gcal_events", None, s) is False      # no user at all


# --- the page payload --------------------------------------------------------

class FakeStore:
    def __init__(self, rows=None):
        self.rows = rows or {}

    async def load(self):
        return dict(self.rows)


@pytest.mark.asyncio
async def test_page_payload_shows_both_values_when_they_disagree():
    apply_overrides({"worker_batch_size": "42"})
    store = FakeStore({"worker_batch_size": _override("worker_batch_size", "42")})
    payload = await page_payload(store)
    row = next(
        r for g in payload["groups"] for r in g["settings"]
        if r["key"] == "worker_batch_size"
    )
    assert row["value"] == "42"
    assert row["envValue"] == "10"
    assert row["differs"] is True
    assert row["source"] == "override"


@pytest.mark.asyncio
async def test_page_payload_never_leaks_a_secret():
    payload = await page_payload(FakeStore())
    everything = payload["other"] + [
        r for g in payload["groups"] for r in g["settings"]
    ]
    secret_rows = [r for r in everything if r.get("secret")]
    assert secret_rows, "expected some secret rows in the read-only list"
    for row in secret_rows:
        assert row["value"] == "••••••••"
        assert row["isSet"] in (True, False)


@pytest.mark.asyncio
async def test_worker_only_settings_are_not_scopable():
    payload = await page_payload(FakeStore())
    rows = {r["key"]: r for g in payload["groups"] for r in g["settings"]}
    assert rows["gmail_sync_seconds"]["scopable"] is False   # worker
    assert rows["membership_refresh_seconds"]["scopable"] is True  # web


@pytest.mark.asyncio
async def test_overdue_temporary_overrides_are_reported():
    past = datetime.now(timezone.utc) - timedelta(days=1)
    store = FakeStore({
        "gmail_resync": _override("gmail_resync", "true", temporary=True, review_at=past),
    })
    payload = await page_payload(store)
    assert [o["key"] for o in payload["overdue"]] == ["gmail_resync"]


# --- environment diff --------------------------------------------------------

def test_diff_reports_differing_values_and_secret_presence():
    settings = get_settings()
    local = snapshot_mod.build_snapshot(settings)
    peer = snapshot_mod.build_snapshot(settings)
    peer["environment"] = "test"
    peer["settings"]["gmail_sync"]["value"] = "true"
    # Flip whatever this machine's .env happens to say, so the assertion is
    # about the comparison rather than about the developer's environment.
    local_has_key = bool(local["settings"]["fathom_api_key"]["set"])
    peer["settings"]["fathom_api_key"] = {"secret": True, "set": not local_has_key}

    result = snapshot_mod.diff_snapshots(local, peer)
    keys = {d["key"]: d for d in result["differences"]}
    assert keys["gmail_sync"]["local"] == "false"
    assert keys["gmail_sync"]["peer"] == "true"
    assert keys["fathom_api_key"]["kind"] == "secret-presence"
    assert keys["fathom_api_key"]["local"] == ("set" if local_has_key else "not set")
    assert keys["fathom_api_key"]["peer"] == ("not set" if local_has_key else "set")


def test_diff_reports_nothing_when_the_two_agree():
    settings = get_settings()
    local = snapshot_mod.build_snapshot(settings)
    peer = snapshot_mod.build_snapshot(settings)
    result = snapshot_mod.diff_snapshots(local, peer)
    assert result["differences"] == []
    assert result["sameCount"] == len(snapshot_mod.compared_keys())


def test_snapshot_never_contains_a_secret_value(monkeypatch):
    monkeypatch.setenv("FATHOM_API_KEY", "super-secret-value")
    monkeypatch.setenv("ESPO_API_KEY", "another-secret")
    get_settings.cache_clear()
    snap = snapshot_mod.build_snapshot(get_settings())
    assert snap["settings"]["fathom_api_key"] == {"secret": True, "set": True}
    assert "super-secret-value" not in str(snap)
    assert "another-secret" not in str(snap)


def test_peer_token_closed_when_unset():
    settings = get_settings()
    assert settings.setup_peer_token == ""
    assert snapshot_mod.token_matches(settings, "") is False
    assert snapshot_mod.token_matches(settings, "guess") is False


# --- jobs --------------------------------------------------------------------

class FakeJobStore:
    def __init__(self):
        self.rows = {}

    async def start(self, spec, mode, *, actor, reason, plan_of=""):
        job_id = f"job{len(self.rows) + 1}"
        self.rows[job_id] = {
            "id": job_id, "job_key": spec.key, "mode": mode, "status": "running",
            "plan_fingerprint": None, "plan_of": plan_of or None, "output": None,
            "error": None, "reason": reason, "actor": actor,
            "started_at": datetime.now(timezone.utc), "finished_at": None,
        }
        return job_id

    async def finish(self, job_id, spec, mode, *, status, output="", error="",
                     plan_fingerprint="", actor="", reason="", plan_of=""):
        self.rows[job_id].update({
            "status": status, "output": output or None, "error": error or None,
            "plan_fingerprint": plan_fingerprint or None,
        })

    async def get(self, job_id):
        return self.rows.get(job_id)

    async def recent(self, limit=25):
        return list(self.rows.values())


def _spec(plan_text):
    async def dry(_settings):
        return plan_text["value"]

    async def apply(_settings):
        return "applied"

    return jobs_mod.JobSpec(
        key="t", name="T", description="", mutating=True, dry_run=dry, apply=apply
    )


@pytest.mark.asyncio
async def test_apply_requires_a_dry_run_first():
    store = FakeJobStore()
    spec = _spec({"value": "plan"})
    result = await jobs_mod.run_apply(
        store, spec, get_settings(), plan_id="", actor="a", reason="r"
    )
    assert result["status"] == jobs_mod.STATUS_REFUSED


@pytest.mark.asyncio
async def test_apply_runs_the_reviewed_plan():
    store = FakeJobStore()
    plan = {"value": "one change"}
    spec = _spec(plan)
    dry = await jobs_mod.run_dry_run(store, spec, get_settings(), actor="a", reason="")
    result = await jobs_mod.run_apply(
        store, spec, get_settings(), plan_id=dry["id"], actor="a", reason="because"
    )
    assert result["status"] == jobs_mod.STATUS_DONE
    assert result["output"] == "applied"


@pytest.mark.asyncio
async def test_apply_refused_when_the_plan_moved():
    """Ruling 7: you apply the plan you reviewed, not a fresh one."""
    store = FakeJobStore()
    plan = {"value": "one change"}
    spec = _spec(plan)
    dry = await jobs_mod.run_dry_run(store, spec, get_settings(), actor="a", reason="")
    plan["value"] = "something else entirely"   # the world moved
    result = await jobs_mod.run_apply(
        store, spec, get_settings(), plan_id=dry["id"], actor="a", reason="because"
    )
    assert result["status"] == jobs_mod.STATUS_REFUSED
    assert "changed since you reviewed it" in result["error"]


def test_jobs_without_a_dry_run_are_not_runnable():
    receipt = jobs_mod.BY_KEY["receipt_sweep"]
    assert receipt.mutating and not receipt.runnable
    assert receipt.unavailable_reason


# --- routing and the admin gate ---------------------------------------------

def _app(monkeypatch, *, enabled=True, database="postgresql://x/y"):
    monkeypatch.setenv("SESSION_SECRET", "s")
    monkeypatch.setenv("SETUP_ENABLED", "true" if enabled else "false")
    monkeypatch.setenv("DATABASE_URL", database)
    get_settings.cache_clear()
    app = create_app([info_request.SPEC])
    app.state.settings_store = FakeStore()
    app.state.job_store = None
    return app


def _authed(monkeypatch, user):
    monkeypatch.setattr("setup.router.current_user", lambda r: user)


def test_setup_requires_authentication(monkeypatch):
    _authed(monkeypatch, None)
    app = _app(monkeypatch)
    # The lifespan would try to reach the (fake) database; the routes are what
    # is under test, so exercise them without starting it.
    client = TestClient(app)
    assert client.get("/setup/api/settings").status_code == 401


def test_setup_is_admin_only(monkeypatch):
    _authed(monkeypatch, _STAFF)
    client = TestClient(_app(monkeypatch))
    resp = client.get("/setup/api/settings")
    assert resp.status_code == 403
    assert "administrator" in resp.json()["detail"]


def test_admin_sees_the_page(monkeypatch):
    _authed(monkeypatch, _ADMIN)
    client = TestClient(_app(monkeypatch))
    body = client.get("/setup/api/settings").json()
    assert body["groups"] and body["overridesActive"] is True


def test_the_page_names_the_signed_in_administrator(monkeypatch):
    """The header's "Signed in as" was empty from v0.190.0 to v0.366.1."""
    _authed(monkeypatch, _ADMIN)
    client = TestClient(_app(monkeypatch))
    assert client.get("/setup/api/settings").json()["user"] == {"name": "Ada"}
    js = Path("setup/frontend/app.js").read_text(encoding="utf-8")
    assert 'text($("whoName")' in js


def test_setup_absent_when_disabled(monkeypatch):
    _authed(monkeypatch, _ADMIN)
    client = TestClient(_app(monkeypatch, enabled=False))
    assert client.get("/setup/api/settings").status_code == 404


def test_switching_the_page_off_takes_effect_without_a_restart(monkeypatch):
    """setup_enabled is a lockout key guarded by a confirm-or-revert countdown.
    Observed live 2026-08-29: the override stored, /healthz said page:false,
    and the page kept serving — it was read at boot only. The countdown only
    guards something real if the switch bites per request."""
    from core import config as config_module

    _authed(monkeypatch, _ADMIN)
    client = TestClient(_app(monkeypatch))
    assert client.get("/setup/api/settings").status_code == 200
    assert client.get("/setup/").status_code == 200
    # What the periodic override refresh does after an admin saves Off.
    config_module.apply_overrides({"setup_enabled": False})
    try:
        assert client.get("/setup/api/settings").status_code == 404
        assert client.get("/setup/").status_code == 404
        # The revert (or a confirm-and-clear) brings it straight back.
        config_module.apply_overrides({})
        assert client.get("/setup/api/settings").status_code == 200
        assert client.get("/setup/").status_code == 200
    finally:
        config_module.apply_overrides({})


def test_setup_absent_without_a_database(monkeypatch):
    _authed(monkeypatch, _ADMIN)
    client = TestClient(_app(monkeypatch, database=""))
    assert client.get("/setup/api/settings").status_code == 404


def test_snapshot_endpoint_absent_without_a_token(monkeypatch):
    client = TestClient(_app(monkeypatch))
    assert client.get("/api/setup/snapshot").status_code == 404


def test_snapshot_endpoint_rejects_a_wrong_token(monkeypatch):
    monkeypatch.setenv("SETUP_PEER_TOKEN", "right")
    client = TestClient(_app(monkeypatch))
    assert client.get("/api/setup/snapshot").status_code == 401
    assert client.get(
        "/api/setup/snapshot", headers={"X-CBM-Setup-Token": "wrong"}
    ).status_code == 401
    ok = client.get("/api/setup/snapshot", headers={"X-CBM-Setup-Token": "right"})
    assert ok.status_code == 200 and "settings" in ok.json()


def test_portal_tile_is_admin_only(monkeypatch):
    from portal.router import _apps_for

    monkeypatch.setenv("SESSION_SECRET", "s")
    monkeypatch.setenv("SETUP_ENABLED", "true")
    monkeypatch.setenv("DATABASE_URL", "postgresql://x/y")
    get_settings.cache_clear()
    settings = get_settings()
    titles = {a["title"] for a in _apps_for(_ADMIN, settings)}
    assert "System Settings" in titles
    assert "System Settings" not in {a["title"] for a in _apps_for(_STAFF, settings)}


def test_healthz_reports_the_override_layer(monkeypatch):
    client = TestClient(_app(monkeypatch))
    body = client.get("/healthz").json()
    assert body["settings"]["page"] is True
    assert body["settings"]["overridesActive"] is True
    assert "settingsVersion" in body["settings"]


# --- every setting reaches the page -----------------------------------------


def test_every_setting_is_curated_onto_the_page():
    """Doug's ruling, 2026-08-28: every setting is on the Settings page.

    An unregistered field does not vanish — it falls into the catch-all "Other"
    group behind "show all", where it is **read-only**. So forgetting one does
    not fail, it quietly makes that setting an overlay-edit-and-doctl job again,
    which is the exact friction the page was built to remove.

    Nine had slipped through by 2026-09-12: the six that carry the public
    programme page's entire visible wording, the event reminder feature flag,
    and the sandbox wipe schedule. This guard is why there will not be a tenth.
    """
    from core.config import Settings
    from core.settings_registry import SETTINGS

    curated = {spec.key for spec in SETTINGS}
    missing = sorted(k for k in Settings.model_fields if k not in curated)
    assert not missing, (
        "these settings are not on the Settings page and are therefore "
        f"read-only: {missing}"
    )


def test_no_setting_is_registered_twice():
    """Two specs for one key would render it twice and make the second silently
    decide its group."""
    from core.settings_registry import SETTINGS

    keys = [spec.key for spec in SETTINGS]
    dupes = sorted({k for k in keys if keys.count(k) > 1})
    assert not dupes, f"registered more than once: {dupes}"


def test_every_registered_key_is_a_real_setting():
    """A spec for a key that no longer exists renders a row that does nothing."""
    from core.config import Settings
    from core.settings_registry import SETTINGS

    unknown = sorted(
        spec.key for spec in SETTINGS if spec.key not in Settings.model_fields
    )
    assert not unknown, f"registered but not a setting: {unknown}"


def test_the_readiness_panel_names_what_events_still_needs():
    """The panel is the per-feature view — Doug's choice, 2026-09-12, over a
    feature-shaped settings group. It has to actually carry the two things
    Events is waiting on, or it does not do that job."""
    from setup.readiness import FEATURES

    by_key = {f.key: f for f in FEATURES}
    library = by_key["events_library"]
    assert set(library.requires) == {"youtube_api_key", "youtube_playlist_id"}
    assert "import_youtube_events" in library.note
    reminders = by_key["events_reminders"]
    assert reminders.flag == "events_reminders"
    assert reminders.component == "worker"
    assert "EventReminder" in reminders.note


def test_every_readiness_requirement_is_a_real_setting():
    """A requirement naming a setting that does not exist always reads 'not
    set', which is indistinguishable from a genuine gap."""
    from core.config import Settings
    from setup.readiness import FEATURES

    unknown = sorted({
        key
        for feature in FEATURES
        for key in feature.requires
        if key not in Settings.model_fields
    })
    assert not unknown, f"readiness requires settings that do not exist: {unknown}"


def test_every_readiness_flag_is_a_real_setting():
    from core.config import Settings
    from setup.readiness import FEATURES

    unknown = sorted({
        f.flag for f in FEATURES if f.flag and f.flag not in Settings.model_fields
    })
    assert not unknown, f"readiness names flags that do not exist: {unknown}"


# --- the change history: a batch at a time, with its counts (grid standard) ----


class HistoryStore(FakeStore):
    """Forty changes, newest first, answered the way SettingsStore does."""

    def __init__(self):
        super().__init__()
        self.asked = []
        self.rows = {}
        self.changes = [
            {"key": "zoom_events" if n % 4 == 0 else "worker_batch_size", "oldValue": "1", "newValue": str(n),
             "action": "set", "reason": "", "actor": "ada", "at": f"2026-11-{30 - n // 2:02d}T09:00:00+00:00"}
            for n in range(40)
        ]

    def _match(self, key, q, since):
        return [c for c in self.changes
                if (not key or c["key"] == key) and all(w in c["key"] for w in q.split())
                and (since is None or datetime.fromisoformat(c["at"]) >= since)]

    async def history(self, key="", limit=50, *, offset=0, q="", since=None):
        self.asked.append({"key": key, "limit": limit, "offset": offset, "q": q, "since": since})
        return self._match(key, q, since)[offset:offset + limit]

    async def history_count(self, key="", *, q="", since=None):
        return len(self._match(key, q, since))


def test_the_history_answers_a_batch_with_its_two_counts(monkeypatch):
    _authed(monkeypatch, _ADMIN)
    app = _app(monkeypatch)
    store = app.state.settings_store = HistoryStore()
    client = TestClient(app)
    first = client.get("/setup/api/history?limit=15").json()
    assert len(first["history"]) == 15 and first["total"] == 40 and first["allTotal"] == 40
    more = client.get("/setup/api/history?limit=15&offset=30").json()
    assert len(more["history"]) == 10 and more["offset"] == 30
    narrowed = client.get("/setup/api/history?q=zoom&since=2026-11-20T05:00:00.000Z").json()
    assert narrowed["allTotal"] == 40 and narrowed["total"] == len(narrowed["history"]) < 10
    assert store.asked[-1]["q"] == "zoom" and store.asked[-1]["since"].tzinfo is not None
    one = client.get("/setup/api/history?key=zoom_events").json()
    assert one["total"] == 10
    # A page never asks for more than 200 at once; an unreadable date is no limit.
    assert client.get("/setup/api/history?limit=500").status_code == 422
    assert client.get("/setup/api/history?since=soon").json()["total"] == 40


def test_the_history_is_admin_only_still(monkeypatch):
    _authed(monkeypatch, None)
    assert TestClient(_app(monkeypatch)).get("/setup/api/history").status_code == 401


def test_the_history_query_searches_every_word_and_counts_with_the_same_conditions():
    from sqlalchemy.dialects import postgresql

    from core.settings_store import SettingsStore

    conds = SettingsStore._history_where("zoom_events", "50%_x pat", datetime(2026, 11, 1, tzinfo=timezone.utc))
    assert len(conds) == 4, "the setting, the date, and one condition per word"
    sql = str(conds[2].compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
    assert "ILIKE" in sql and "50!%%!_x" in sql and "ESCAPE '!'" in sql
    for column in ("key", "old_value", "new_value", "reason", "actor"):
        assert f"app_setting_history.{column} ILIKE" in sql
    assert SettingsStore._history_where() == []


# --- a stored override for a setting the code no longer has (#137) ------------
#
# FILTER_FORMS was removed once the two forms of a filter panel were on every
# system. The Association's database still holds the override saved while the
# switch existed (`filter_forms = true`, 12-15-26 12:11). The code ignores a
# stored key it does not know, so no migration removes the row.

REMOVED_KEY = "filter_forms"


def test_a_removed_setting_is_no_longer_a_setting():
    assert REMOVED_KEY not in get_settings().__class__.model_fields
    assert REMOVED_KEY not in {s.key for s in SETTINGS}
    assert not is_editable(REMOVED_KEY)
    with pytest.raises(SettingsError):
        validate_value(REMOVED_KEY, "true")     # it cannot be saved again


def test_a_stored_override_for_a_removed_setting_changes_nothing_and_breaks_nothing():
    """The boot load and the periodic refresh both hand every stored global
    override to ``apply_overrides``. An unknown key is ignored there (the
    settings model ignores names it does not have); the overrides beside it
    still apply, and clearing them still restores the deployment's values."""
    rows = {REMOVED_KEY: _override(REMOVED_KEY, "true"),
            "worker_batch_size": _override("worker_batch_size", "42")}
    values = global_overrides(rows)
    assert values == {REMOVED_KEY: "true", "worker_batch_size": "42"}, "the row is still read from the database"
    before = overrides_version()
    apply_overrides(values)
    settings = get_settings()
    assert overrides_version() == before + 1, "the set was accepted, not rejected whole"
    assert settings.worker_batch_size == 42, "the override beside it is in force"
    assert not hasattr(settings, REMOVED_KEY)
    assert REMOVED_KEY not in config_module.env_values()
    apply_overrides({REMOVED_KEY: "true"})
    assert get_settings().worker_batch_size == 10, "and the rest is the deployment's own"


@pytest.mark.asyncio
async def test_the_refresh_installs_the_overrides_beside_a_removed_setting():
    from core.settings_store import refresh_into_config
    store = FakeStore({REMOVED_KEY: _override(REMOVED_KEY, "true"),
                       "worker_batch_size": _override("worker_batch_size", "17")})
    assert await refresh_into_config(store, get_settings()) is True
    assert get_settings().worker_batch_size == 17


@pytest.mark.asyncio
async def test_the_settings_page_opens_with_a_stored_override_for_a_removed_setting():
    """Plain, temporary and overdue, awaiting confirmation, and scoped: in
    each shape the page's payload is built, is JSON, and shows no row for the
    removed key."""
    import json as _json
    past = datetime.now(timezone.utc) - timedelta(days=1)
    soon = datetime.now(timezone.utc) + timedelta(minutes=5)
    for shape in ({}, {"temporary": True, "review_at": past}, {"revert_at": soon, "confirmed": False},
                  {"scope_teams": ("Mentor Team",)}):
        store = FakeStore({REMOVED_KEY: _override(REMOVED_KEY, "true", **shape)})
        payload = await page_payload(store)
        _json.dumps(payload, default=str)
        everything = payload["other"] + [r for g in payload["groups"] for r in g["settings"]]
        assert REMOVED_KEY not in {r["key"] for r in everything}, shape
        assert payload["overrideCount"] == 1, "the stored row is counted, and that is all it does"
        if shape.get("temporary"):
            assert [o["key"] for o in payload["overdue"]] == [REMOVED_KEY]
        if "revert_at" in shape:
            assert payload["awaitingConfirmation"][0]["label"] == REMOVED_KEY, "named by its key: it has no label"
    snap = snapshot_mod.build_snapshot(get_settings(), {REMOVED_KEY: _override(REMOVED_KEY, "true")})
    assert REMOVED_KEY not in snap["settings"]
    assert setting_for_user(REMOVED_KEY, _STAFF, get_settings()) is None


def test_the_application_boots_and_answers_healthz_with_a_removed_setting_stored(monkeypatch):
    """The boot load itself, with the database holding the removed key beside
    a real override: it installs the overrides before the application is
    built and reports no failure; the application starts, /healthz answers
    with the override layer in force, and the System Settings page and its
    payload are served to an administrator."""
    from core import boot_overrides, settings_store

    rows = {REMOVED_KEY: _override(REMOVED_KEY, "true"),
            "worker_batch_size": _override("worker_batch_size", "23")}
    monkeypatch.setattr(settings_store, "make_settings_store", lambda settings: FakeStore(rows))
    boot_overrides.reset()
    app = _app(monkeypatch)
    app.state.settings_store = FakeStore(rows)
    boot = boot_overrides.state()
    assert boot.outcome == boot_overrides.BOOT_APPLIED, boot.detail
    assert get_settings().worker_batch_size == 23, "the boot load installed the override beside the removed key"
    client = TestClient(app)
    body = client.get("/healthz").json()
    assert body["version"] and body["settings"]["overridesActive"] is True and body["settings"]["page"] is True
    _authed(monkeypatch, _ADMIN)
    page = client.get("/setup/")
    assert page.status_code == 200 and "cbm-filter-forms" not in page.text
    payload = client.get("/setup/api/settings")
    assert payload.status_code == 200, payload.text[:300]
    assert REMOVED_KEY not in payload.text
    boot_overrides.reset()


# --- the page's wording and clicks (#142, the live check of 12-16-26) --------

def _setup_script() -> str:
    from pathlib import Path
    return (Path(__file__).resolve().parents[1] / "setup/frontend/app.js").read_text()


def test_a_click_on_the_marked_words_of_a_name_opens_its_editor():
    """The search wraps the words it found in a mark inside the name's
    button, so the click is matched on the button, never on the element
    clicked."""
    js = _setup_script()
    assert 't.closest("[data-edit]")' in js
    assert "t.dataset.edit" not in js


def test_the_rollout_sentence_reads_correctly_for_each_reader():
    """It read "by the both process". Neither the page nor the server builds
    the sentence by putting the stored word before "process"."""
    from pathlib import Path

    js = _setup_script()
    router = (Path(__file__).resolve().parents[1] / "setup/router.py").read_text()
    assert 'row.component + " process' not in js
    assert "{spec.component} process" not in router
    assert "by both the web process and the worker" in js
    assert "both the web process and the worker" in router
    assert "read by the worker, which" in js


def test_a_save_answers_in_words_after_the_pop_up_closes():
    js = _setup_script()
    assert '" is saved as "' in js                      # what was saved
    assert "It was checked." in js                      # checked
    assert "so nothing was checked" in js               # not checked
    assert "It could not be checked." in js             # a check that could not run
    assert 'btn.textContent = "Saved \\u2713"' in js    # UI-18: on the pressed button
    # A secret's value is never put on the page.
    assert "a new value, which is not shown" in js


def test_the_two_reset_help_texts_say_what_is_true():
    from core.settings_registry import spec_for

    hold = spec_for("sandbox_reset_hold_through").help
    assert hold.startswith("Type the date of the last morning the reset should skip, as YYYY-MM-DD.")
    for fact in ("UTC clock", "evening in the United States", "empty for no hold",
                 "both the CRM and the applications"):
        assert fact in hold
    wipe = spec_for("sandbox_nightly_reset").help
    assert "checked before it is stored" not in wipe
    assert "does not arm the reset" in wipe and "Switching it off here stops the reset." in wipe
    assert spec_for("sandbox_nightly_reset").label == "Nightly sandbox wipe"   # not renamed


def test_readiness_finds_a_crm_link_that_has_no_field_of_its_name(monkeypatch):
    """#133: Marketing Management's card read blocked on
    ``CEngagement.referringPartners``, a many-to-many link with no field of
    that name; the snapshot now counts links as well as fields."""
    import asyncio

    from setup import readiness

    entity_defs = {
        "CEngagement": {"fields": {"name": {}}, "links": {"referringPartners": {}}},
    }

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def metadata(self, key):
            if key == "scopes":
                return {name: {} for name in ("CEngagement",)}
            return entity_defs.get(key.split(".", 1)[1])

    monkeypatch.setattr(readiness, "EspoClient", FakeClient)

    class S:
        espo_dry_run = False
        espo_api_key = "k"
        espo_base_url = "https://crm.example.com"
        request_timeout_seconds = 5

    crm = asyncio.run(readiness._crm_snapshot(S()))
    campaigns = next(f for f in readiness.FEATURES if f.key == "campaigns")
    rows = {r["label"]: r for r in readiness._crm_rows(campaigns, crm)}
    assert rows["CEngagement.referringPartners"]["ok"] is True
