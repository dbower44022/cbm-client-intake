"""The safety properties of the nightly sandbox reset.

``scripts/sandbox/reset_crm_sandbox.py`` runs on the crm-test droplet and
drops the CRM's record tables.  It is the most destructive thing in this
repository, so the two properties that stop it destroying the wrong thing are
tested here rather than trusted:

* :func:`test_it_refuses_a_non_sandbox_site` — the production guard.  The
  script reads the deployment's own site URL and refuses anything that is not
  crm-test, so a copy of it landing on the wrong droplet is inert.
* :func:`test_credentials_and_definitions_are_kept` — the keep-list floor.
  Losing ``integration`` / ``external_account`` / ``o_auth_*`` / ``app_secret``
  would silently disconnect Google every night; losing ``role`` / ``team``
  would lock everyone out of a sandbox they are meant to train on.

:func:`test_keep_by_exception` pins the direction of the default: an entity the
CRM team adds later is NOT in the keep list, so it resets as records without
anyone remembering to update anything.  That is the property that lets the CRM
team keep working on crm-test while it doubles as the training sandbox.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "sandbox" / "reset_crm_sandbox.py"

_spec = importlib.util.spec_from_file_location("reset_crm_sandbox", SCRIPT)
assert _spec and _spec.loader
sandbox = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sandbox)


def _fake_home(tmp_path: Path, site_url: str) -> Path:
    (tmp_path / "docker-compose.yml").write_text(
        "services:\n"
        "  espocrm-db:\n"
        "    environment:\n"
        "      MARIADB_ROOT_PASSWORD: not-a-real-password\n"
        "  espocrm:\n"
        "    environment:\n"
        f'      ESPOCRM_CONFIG_SITE_URL: "{site_url}"\n',
        encoding="utf-8",
    )
    return tmp_path


def test_it_refuses_a_non_sandbox_site(tmp_path, monkeypatch):
    """Pointed at production, the script exits instead of resetting anything."""
    monkeypatch.setattr(sandbox, "HOME", _fake_home(tmp_path, "https://crm.clevelandbusinessmentors.org"))
    with pytest.raises(SystemExit) as excinfo:
        sandbox.guard_not_production()
    assert "REFUSING" in str(excinfo.value)


def test_it_allows_the_sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(sandbox, "HOME", _fake_home(tmp_path, "https://crm-test.clevelandbusinessmentors.org"))
    sandbox.guard_not_production()  # does not raise


def test_credentials_and_definitions_are_kept():
    """Tables whose loss would break the sandbox rather than clean it."""
    must_survive = {
        # Google / mailbox wiring — a reset that drops these disconnects the app.
        "integration", "external_account", "o_auth_account", "o_auth_provider",
        "app_secret", "inbound_email", "email_account",
        # Access control — trainees have to be able to log in on day two.
        "role", "team", "portal",
        # Authored artefacts staff build up: templates drive the email tooling.
        "email_template", "scheduled_job", "system_data",
    }
    assert must_survive <= sandbox.KEEP_TABLES


def test_keep_by_exception():
    """Record tables — including every custom entity — must NOT be kept.

    This is the direction that matters: a new ``c_*`` table the CRM team adds
    after the baseline defaults to resetting, so nobody has to maintain a list
    to keep the sandbox pristine.
    """
    records = {
        "account", "contact", "c_engagement", "c_session", "c_mentor_profile",
        "c_partner_profile", "c_sponsor_profile", "c_intake_submission",
        "attachment", "email", "note", "user", "preferences", "team_user",
    }
    assert not (records & sandbox.KEEP_TABLES)


# ---------------------------------------------------------------------------
# The app-database half (core/sandbox_reset.py)
# ---------------------------------------------------------------------------

import re  # noqa: E402

from core import sandbox_reset  # noqa: E402
from core.config import Settings  # noqa: E402

MIGRATIONS = Path(__file__).resolve().parents[1] / "alembic" / "versions"


def _tables_created_by_migrations() -> set[str]:
    """Tables the migrations leave in place: every upgrade's creates, less the
    tables a later upgrade drops (0037 drops ``audience_list_entry``), under
    the name a later upgrade renames them to (0047 renames
    ``evaluation_link`` and ``evaluation_answer``)."""
    names: set[str] = set()
    dropped: set[str] = set()
    renamed: dict[str, str] = {}
    for path in MIGRATIONS.glob("*.py"):
        upgrade = path.read_text(encoding="utf-8").split("def downgrade", 1)[0]
        names |= set(re.findall(r'op\.create_table\(\s*"(\w+)"', upgrade))
        dropped |= set(re.findall(r'op\.drop_table\(\s*"(\w+)"', upgrade))
        renamed.update(re.findall(r'op\.rename_table\(\s*"(\w+)",\s*"(\w+)"', upgrade))
    return {renamed.get(n, n) for n in names - dropped}


def test_every_app_table_is_classified():
    """The maintenance guard, and the reason this half lives in the repo.

    A migration that adds a table fails here until someone decides whether it
    holds training data or configuration. Without this the sandbox quietly
    stops being pristine one table at a time.
    """
    unclassified = sandbox_reset.unclassified(_tables_created_by_migrations())
    assert not unclassified, (
        f"unclassified app tables: {sorted(unclassified)} — add each to RESET_TABLES "
        "or KEEP_TABLES in core/sandbox_reset.py"
    )


def test_reset_and_keep_do_not_overlap():
    assert not (set(sandbox_reset.RESET_TABLES) & sandbox_reset.KEEP_TABLES)


def test_the_setup_overrides_survive():
    """crm-test is the only pre-production review gate this project has.

    A flag turned on at /setup to review a change must still be on in the
    morning, so app_setting is never cleared.
    """
    assert "app_setting" in sandbox_reset.KEEP_TABLES
    assert "app_setting_history" in sandbox_reset.KEEP_TABLES
    assert "app_setting" not in sandbox_reset.RESET_TABLES


def test_the_ops_queue_and_drive_index_reset():
    """Both halves have to move together, or the sandbox is merely confusing."""
    for table in ("submission", "record_comment", "app_document", "conversation_thread"):
        assert table in sandbox_reset.RESET_TABLES


def test_guard_refuses_when_the_flag_is_off():
    settings = Settings(espo_base_url="https://crm-test.clevelandbusinessmentors.org")
    with pytest.raises(sandbox_reset.SandboxResetRefused):
        sandbox_reset.guard(settings)


def test_guard_refuses_production_even_with_the_flag_on():
    """The flag alone is not enough: the CRM URL decides.

    Deliberately not Settings.environment — that honours ENV_LABEL, and the
    guard on a destructive job must not be overridable by a label.
    """
    settings = Settings(
        espo_base_url="https://crm.clevelandbusinessmentors.org",
        sandbox_nightly_reset=True,
        env_label="test",
    )
    with pytest.raises(sandbox_reset.SandboxResetRefused) as excinfo:
        sandbox_reset.guard(settings)
    assert "not the sandbox" in str(excinfo.value)


def test_guard_allows_the_armed_sandbox():
    settings = Settings(
        espo_base_url="https://crm-test.clevelandbusinessmentors.org",
        sandbox_nightly_reset=True,
    )
    sandbox_reset.guard(settings)  # does not raise


def test_the_reset_is_off_by_default():
    assert Settings().sandbox_nightly_reset is False


# --- which CRMs are a sandbox (topic 142, task 1) ---------------------------

CRM_TEST = "https://crm-test.clevelandbusinessmentors.org"
ASSOCIATION = "https://crm.businessmentorsassociation.org"
#: Chapters' production CRMs, by the host names the repository's documents
#: give (the root CLAUDE.md, DEPLOYMENT.md, the chapter network documents).
CLEVELAND = "https://crm.clevelandbusinessmentors.org"
BOSTON = "https://crm.bbmentors.org"

#: Addresses that must never count as a sandbox, whatever else is set.
NEVER_A_SANDBOX = (
    CLEVELAND,
    BOSTON,
    "",
    "http://localhost:8080",
    # Look-alikes of the Association's host: a longer host, a shorter one, a
    # host in the path, in the query, as a user name, with a trailing dot.
    "https://crm.businessmentorsassociation.org.evil.com",
    "https://evilcrm.businessmentorsassociation.org",
    "https://businessmentorsassociation.org",
    "https://apps.businessmentorsassociation.org",
    "https://crm.bbmentors.org/crm.businessmentorsassociation.org",
    "https://crm.bbmentors.org/?next=https://crm.businessmentorsassociation.org",
    "https://crm.businessmentorsassociation.org@crm.bbmentors.org",
    "https://crm.businessmentorsassociation.org.",
    # No scheme: the host cannot be read, so it is not a sandbox.
    "crm.businessmentorsassociation.org",
    "https://[not-an-address",
)


def test_the_sandboxes_are_crm_test_and_the_association():
    for url in (CRM_TEST, ASSOCIATION, ASSOCIATION + "/", ASSOCIATION.upper().replace("HTTPS", "https"),
                ASSOCIATION + ":443/api/v1"):
        assert sandbox_reset.is_sandbox(Settings(espo_base_url=url)), url


@pytest.mark.parametrize("url", NEVER_A_SANDBOX)
def test_no_other_crm_is_a_sandbox(url):
    assert not sandbox_reset.is_sandbox(Settings(espo_base_url=url)), url


@pytest.mark.parametrize("url", NEVER_A_SANDBOX)
@pytest.mark.parametrize("label", ["", "test", "Test", "sandbox", "crm-test",
                                    "crm.businessmentorsassociation.org"])
def test_the_guard_refuses_every_other_crm_whatever_the_label_or_the_settings(url, label):
    """No ``ENV_LABEL`` and no other setting widens the guard: with the
    arming switch on, a sandbox address domain set and every label tried,
    a chapter's production CRM is refused, for a dry run and for applying."""
    settings = Settings(espo_base_url=url, sandbox_nightly_reset=True, env_label=label,
                        sandbox_address_domain="bma.test",
                        app_base_url="https://apps.businessmentorsassociation.org")
    for apply in (True, False):
        with pytest.raises(sandbox_reset.SandboxResetRefused) as excinfo:
            sandbox_reset.guard(settings, apply=apply)
        assert "not the sandbox" in str(excinfo.value)


def test_the_guard_accepts_the_association_when_armed():
    sandbox_reset.guard(Settings(espo_base_url=ASSOCIATION, sandbox_nightly_reset=True))


@pytest.mark.parametrize("url", [CRM_TEST, ASSOCIATION])
def test_applying_still_needs_the_arming_switch_on_a_sandbox(url):
    settings = Settings(espo_base_url=url)
    with pytest.raises(sandbox_reset.SandboxResetRefused) as excinfo:
        sandbox_reset.guard(settings)          # the default is the strict test
    assert "sandbox_nightly_reset is off" in str(excinfo.value)
    with pytest.raises(sandbox_reset.SandboxResetRefused):
        sandbox_reset.guard(settings, apply=True)
    sandbox_reset.guard(settings, apply=False)  # a dry run does not raise


def test_the_application_and_the_server_script_name_the_same_hosts():
    """Two guards, one list: the application's and the CRM server script's.
    A host added to one and not the other fails here."""
    assert sandbox_reset.SANDBOX_HOSTS == sandbox.ALLOWED_SITE_HOSTS
    assert sandbox_reset.SANDBOX_URL_MARKER == sandbox.REQUIRED_SITE_URL_MARKER
    assert sandbox_reset.SANDBOX_HOSTS == {"crm.businessmentorsassociation.org"}


def test_the_host_list_is_fixed_in_the_code():
    """The list is a frozen set in the module, and ``is_sandbox`` reads
    nothing from the settings but the CRM's address."""
    import inspect

    assert isinstance(sandbox_reset.SANDBOX_HOSTS, frozenset)
    body = inspect.getsource(sandbox_reset.is_sandbox)
    assert body.count("settings.") == 1 and "settings.espo_base_url" in body
    assert "get_settings" not in body and "environ" not in body


class _FakeResult:
    def scalar_one(self):
        return 3


class _FakeConn:
    def __init__(self, seen):
        self.seen = seen

    async def execute(self, statement):
        self.seen.append(str(statement))
        return _FakeResult()


class _FakeEngine:
    """Records every statement; any statement but a count is a change."""

    def __init__(self):
        self.seen: list[str] = []
        self.opened = 0

    def begin(self):
        engine = self

        class _Ctx:
            async def __aenter__(self):
                engine.opened += 1
                return _FakeConn(engine.seen)

            async def __aexit__(self, *exc):
                return False

        return _Ctx()


@pytest.mark.parametrize("url", [CRM_TEST, ASSOCIATION])
async def test_a_dry_run_without_the_switch_counts_and_changes_nothing(url):
    engine = _FakeEngine()
    settings = Settings(espo_base_url=url)      # the arming switch is off
    result = await sandbox_reset.reset_app_tables(engine, settings)
    assert result["applied"] is False
    assert set(result["tables"]) == set(sandbox_reset.RESET_TABLES)
    assert result["total_rows"] == 3 * len(sandbox_reset.RESET_TABLES)
    assert len(engine.seen) == len(sandbox_reset.RESET_TABLES)
    assert all(s.lower().startswith("select count(*) from ") for s in engine.seen)
    assert not any("truncate" in s.lower() or "delete" in s.lower() for s in engine.seen)


@pytest.mark.parametrize("url", [CRM_TEST, ASSOCIATION])
async def test_applying_without_the_switch_touches_nothing(url):
    engine = _FakeEngine()
    with pytest.raises(sandbox_reset.SandboxResetRefused):
        await sandbox_reset.reset_app_tables(engine, Settings(espo_base_url=url), apply=True)
    assert engine.opened == 0 and engine.seen == []


@pytest.mark.parametrize("url", [CLEVELAND, BOSTON])
@pytest.mark.parametrize("apply", [False, True])
async def test_a_chapter_s_database_is_never_opened(url, apply):
    """Refused before the database is touched, dry run included, armed or not."""
    for armed in (False, True):
        engine = _FakeEngine()
        settings = Settings(espo_base_url=url, sandbox_nightly_reset=armed, env_label="test")
        with pytest.raises(sandbox_reset.SandboxResetRefused):
            await sandbox_reset.reset_app_tables(engine, settings, apply=apply)
        assert engine.opened == 0 and engine.seen == []


async def test_applying_on_an_armed_sandbox_empties_only_the_reset_tables():
    engine = _FakeEngine()
    settings = Settings(espo_base_url=ASSOCIATION, sandbox_nightly_reset=True)
    result = await sandbox_reset.reset_app_tables(engine, settings, apply=True)
    assert result["applied"] is True
    truncates = [s for s in engine.seen if s.lower().startswith("truncate")]
    assert len(truncates) == 1
    for table in sandbox_reset.KEEP_TABLES:
        assert f'"{table}"' not in truncates[0]


def test_the_wizard_s_progress_and_its_calls_are_kept():
    """Draft D2 of topic 142: a person's set-up work and real money spent."""
    for table in ("integration_wizard", "integration_agent_call"):
        assert table in sandbox_reset.KEEP_TABLES
        assert table not in sandbox_reset.RESET_TABLES


def test_the_arming_switch_is_not_changed_by_this_task():
    """Off by default; this task adds one setting, the CRM half's hour."""
    s = Settings()
    assert s.sandbox_nightly_reset is False
    assert s.sandbox_crm_reset_hour_utc == 4
    assert (s.sandbox_reset_hour, s.sandbox_reset_tz) == (1, "America/New_York")


def test_the_new_setting_is_registered_placed_and_in_the_fixture():
    import json

    from core.settings_areas import PLACEMENT
    from core.settings_registry import SETTINGS

    spec = next(s for s in SETTINGS if s.key == "sandbox_crm_reset_hour_utc")
    assert spec.kind == "int" and spec.component == "both" and not spec.restart
    assert PLACEMENT["sandbox_crm_reset_hour_utc"] == PLACEMENT["sandbox_reset_hour"]
    fixture = json.loads(
        (Path(__file__).parent / "fixtures/setup_payload_before_integrations.json").read_text())
    rows = [s for g in fixture["groups"] for s in g["settings"]
            if s["key"] == "sandbox_crm_reset_hour_utc"]
    assert len(rows) == 1 and rows[0]["kind"] == "int" and rows[0]["help"] == spec.help


def test_the_demo_links_job_uses_the_one_sandbox_test():
    import inspect

    from campaigns import sandbox_demo

    body = inspect.getsource(sandbox_demo._parts)
    assert "is_sandbox(settings)" in body and "SANDBOX_URL_MARKER" not in body


# --- restored uploads must be writable by the container --------------------


def test_restored_uploads_take_the_data_directory_owner(tmp_path):
    """The chown after extracting the golden archive used to say 1000:1000 —
    the host user — while the container runs as www-data (33). Every upload
    on crm-test then failed with "Permission denied for data/upload/<id>"
    from the night the reset went live until 2026-09-16."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    st = data_dir.stat()
    assert sandbox.upload_owner(data_dir) == f"{st.st_uid}:{st.st_gid}"


def test_no_hard_coded_owner_in_the_reset_script():
    assert '"1000:1000"' not in SCRIPT.read_text(encoding="utf-8")


# --- the second training CRM (Association ruling 77, 11-12-26) --------------


def test_it_allows_the_association_and_nothing_like_it(tmp_path, monkeypatch):
    monkeypatch.setattr(sandbox, "HOME", _fake_home(tmp_path, "https://crm.businessmentorsassociation.org"))
    sandbox.guard_not_production()  # does not raise
    for url in ("https://crm.bbmentors.org", "https://crm.businessmentorsassociation.org.evil.com"):
        monkeypatch.setattr(sandbox, "HOME", _fake_home(tmp_path, url))
        with pytest.raises(SystemExit):
            sandbox.guard_not_production()


def _compose_with(tmp_path: Path, volume: str) -> Path:
    (tmp_path / "docker-compose.yml").write_text(
        "services:\n  espocrm:\n    volumes:\n"
        f"      - {volume}\n      - ./data/espocrm/persistent/custom:/var/www/html/custom\n",
        encoding="utf-8",
    )
    return tmp_path


def test_the_data_folder_is_read_from_the_compose_file(tmp_path, monkeypatch):
    # crm-test: the whole web root is mounted.
    monkeypatch.setattr(sandbox, "HOME", _compose_with(tmp_path, "./data/espocrm:/var/www/html"))
    assert sandbox.data_dir() == tmp_path / "data" / "espocrm" / "data"
    # The Association's server (CRMBuilder, EspoCRM 10): data is its own volume.
    monkeypatch.setattr(sandbox, "HOME",
                        _compose_with(tmp_path, "./data/espocrm/persistent/data:/var/www/html/data"))
    assert sandbox.data_dir() == tmp_path / "data" / "espocrm" / "persistent" / "data"


# --- the hold on the nightly reset (topic 142, task 2, ruling AB4) ----------

import datetime as _dt  # noqa: E402
import json as _json  # noqa: E402
import subprocess as _subprocess  # noqa: E402
import sys as _sys  # noqa: E402

TODAY = _dt.date(2026, 12, 20)


def _held(value: str, today: _dt.date = TODAY) -> dict:
    settings = Settings(espo_base_url=ASSOCIATION, sandbox_reset_hold_through=value)
    return sandbox_reset.reset_hold(settings, today=today)


def test_no_hold_by_default():
    assert Settings().sandbox_reset_hold_through == ""
    assert _held("") == {"inForce": False, "through": None}


def test_a_hold_through_today_or_later_is_in_force_and_a_past_date_is_not():
    assert _held("2026-12-20") == {"inForce": True, "through": "2026-12-20"}
    assert _held("2026-12-21") == {"inForce": True, "through": "2026-12-21"}
    assert _held("2027-01-03") == {"inForce": True, "through": "2027-01-03"}
    assert _held("2026-12-19") == {"inForce": False, "through": "2026-12-19"}
    assert _held(" 2026-12-20 ") == {"inForce": True, "through": "2026-12-20"}


def test_today_is_the_utc_date(monkeypatch):
    """19:30 Eastern on the 19th is 00:30 UTC on the 20th: a hold through the
    19th has ended, and a hold through the 20th is in force."""

    class _Clock(_dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return _dt.datetime(2026, 12, 20, 0, 30, tzinfo=_dt.timezone.utc).astimezone(tz)

    monkeypatch.setattr(sandbox_reset, "datetime", _Clock)
    assert _held("2026-12-19", today=None)["inForce"] is False
    assert _held("2026-12-20", today=None)["inForce"] is True


@pytest.mark.parametrize("value", ["12-20-26", "12/20/2026", "tomorrow", "2026-02-30",
                                   "20261220", "2026-12-20T09:00", "true"])
def test_a_value_that_is_not_a_date_is_refused_when_saved(value):
    """System Settings builds a Settings with the new value before storing it."""
    with pytest.raises(Exception) as excinfo:
        Settings(sandbox_reset_hold_through=value)
    assert "sandbox_reset_hold_through" in str(excinfo.value)


def test_a_past_date_is_storable():
    """A stored hold becomes a past date by itself; refusing it would reject
    every stored setting with it on the day after the hold ends."""
    assert Settings(sandbox_reset_hold_through="2020-01-01").sandbox_reset_hold_through == "2020-01-01"


def test_a_value_that_cannot_be_read_holds():
    """When in doubt the reset does not run."""
    settings = Settings(espo_base_url=ASSOCIATION)
    object.__setattr__(settings, "sandbox_reset_hold_through", "not a date")
    assert sandbox_reset.reset_hold(settings, today=TODAY) == {"inForce": True, "through": None}


def test_the_hold_setting_is_registered_placed_and_in_the_fixture():
    from core.settings_areas import PLACEMENT
    from core.settings_registry import BOOT_READ_KEYS, DENYLIST, SETTINGS

    keys = [s.key for s in SETTINGS]
    spec = SETTINGS[keys.index("sandbox_reset_hold_through")]
    assert spec.label == "Hold the nightly reset through"
    assert spec.kind == "text" and spec.component == "both"
    # Read on every pass: no restart, and an administrator can change it.
    assert not spec.restart and not spec.readonly
    assert spec.key not in BOOT_READ_KEYS and spec.key not in DENYLIST
    # Directly after task 1's setting, in one block.
    assert keys.index(spec.key) == keys.index("sandbox_crm_reset_hour_utc") + 1
    assert PLACEMENT[spec.key] == PLACEMENT["sandbox_reset_hour"]
    fixture = _json.loads(
        (Path(__file__).parent / "fixtures/setup_payload_before_integrations.json").read_text())
    rows = [s for g in fixture["groups"] for s in g["settings"] if s["key"] == spec.key]
    assert len(rows) == 1 and rows[0]["kind"] == "text" and rows[0]["help"] == spec.help
    assert rows[0]["label"] == spec.label and rows[0]["editable"] is True


# --- the health address -----------------------------------------------------

def _health(monkeypatch, **env) -> "tuple[dict, bytes]":
    from fastapi.testclient import TestClient

    from core.app import create_app
    from core.config import get_settings
    from forms import info_request

    for name in ("ESPO_BASE_URL", "SANDBOX_RESET_HOLD_THROUGH"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    with TestClient(create_app([info_request.SPEC])) as client:
        response = client.get("/healthz")
    assert response.status_code == 200
    return response.json(), response.content


@pytest.mark.parametrize("url", [CRM_TEST, ASSOCIATION])
def test_the_health_address_reports_the_hold_on_a_sandbox(monkeypatch, url):
    body, _ = _health(monkeypatch, ESPO_BASE_URL=url, SANDBOX_RESET_HOLD_THROUGH="2999-01-01")
    assert body["resetHold"] == {"inForce": True, "through": "2999-01-01"}
    body, _ = _health(monkeypatch, ESPO_BASE_URL=url, SANDBOX_RESET_HOLD_THROUGH="2020-01-01")
    assert body["resetHold"] == {"inForce": False, "through": "2020-01-01"}
    body, _ = _health(monkeypatch, ESPO_BASE_URL=url)
    assert body["resetHold"] == {"inForce": False, "through": None}


#: The keys of the health answer before this task. Off a sandbox they are all
#: there is, in this order.
HEALTH_KEYS_BEFORE = [
    "status", "version", "environment", "organization", "dryRun", "releaseTag",
    "crmConfig", "forms", "assignments", "durableStore", "database", "worker", "settings",
]


@pytest.mark.parametrize("url", [CLEVELAND, BOSTON, None])
def test_off_a_sandbox_the_health_answer_is_what_it_was(monkeypatch, url):
    """Byte for byte: a hold set on a chapter's own system changes nothing in
    its health answer, and the answer holds exactly the keys it always held."""
    env = {"ESPO_BASE_URL": url} if url else {}
    plain, plain_bytes = _health(monkeypatch, **env)
    held, held_bytes = _health(monkeypatch, SANDBOX_RESET_HOLD_THROUGH="2999-01-01", **env)
    assert held_bytes == plain_bytes
    assert list(plain) == HEALTH_KEYS_BEFORE and "resetHold" not in held
    assert b"resetHold" not in held_bytes and b"2999" not in held_bytes


def test_on_a_sandbox_the_hold_is_the_only_addition(monkeypatch):
    body, _ = _health(monkeypatch, ESPO_BASE_URL=ASSOCIATION)
    assert list(body) == HEALTH_KEYS_BEFORE + ["resetHold"]
    assert set(body["resetHold"]) == {"inForce", "through"}


# --- the worker's half ------------------------------------------------------

class _FakeStore:
    def __init__(self):
        self._engine = _FakeEngine()


class _FakeSettingsStore:
    """Stands in for the stored settings: what System Settings saved."""

    def __init__(self, hold=None, fails=False):
        self.hold, self.fails, self.loads = hold, fails, 0

    async def load(self):
        self.loads += 1
        if self.fails:
            raise RuntimeError("database unreachable")
        return {}


async def _worker_pass(monkeypatch, *, env_hold="", settings_store=None, stored_hold=None):
    import worker
    from campaigns import sandbox_demo
    from core import settings_store as settings_store_mod
    from core.config import get_settings

    monkeypatch.setenv("ESPO_BASE_URL", ASSOCIATION)
    monkeypatch.setenv("SANDBOX_NIGHTLY_RESET", "true")
    monkeypatch.setenv("SANDBOX_RESET_HOLD_THROUGH", env_hold)
    get_settings.cache_clear()
    restored = []

    async def _fake_demo_links(settings):
        restored.append(True)
        return {}

    monkeypatch.setattr(sandbox_demo, "run_after_reset", _fake_demo_links)
    if stored_hold is not None:
        # What a save on the System Settings page leaves for the worker to read.
        monkeypatch.setattr(settings_store_mod, "global_overrides",
                            lambda rows: {"sandbox_reset_hold_through": stored_hold})
    store = _FakeStore()
    outcome = await worker._sandbox_reset_pass(store, settings_store)
    return outcome, store._engine, restored


def _far(days: int) -> str:
    return (_dt.datetime.now(_dt.timezone.utc).date() + _dt.timedelta(days=days)).isoformat()


@pytest.mark.parametrize("days", [0, 1, 30])
async def test_the_worker_skips_while_the_hold_is_in_force(monkeypatch, caplog, days):
    with caplog.at_level("WARNING"):
        outcome, engine, restored = await _worker_pass(monkeypatch, env_hold=_far(days))
    assert outcome == "held"
    assert engine.opened == 0 and engine.seen == [] and restored == []
    assert "training-sandbox reset HELD" in caplog.text and _far(days) in caplog.text


@pytest.mark.parametrize("hold", ["", "past"])
async def test_the_worker_resets_with_no_hold_or_a_past_one(monkeypatch, hold):
    outcome, engine, restored = await _worker_pass(
        monkeypatch, env_hold=_far(-1) if hold == "past" else "")
    assert outcome == "cleared" and restored == [True]
    assert sum(1 for s in engine.seen if s.lower().startswith("truncate")) == 1


async def test_the_worker_obeys_a_hold_saved_in_system_settings_without_a_restart(monkeypatch):
    """The environment says no hold; the stored settings, read at that moment, say hold."""
    stored = _FakeSettingsStore()
    outcome, engine, restored = await _worker_pass(
        monkeypatch, settings_store=stored, stored_hold=_far(2))
    assert stored.loads == 1
    assert outcome == "held" and engine.opened == 0 and restored == []


async def test_the_worker_skips_when_the_stored_settings_cannot_be_read(monkeypatch, caplog):
    """A hold that cannot be read may be a hold."""
    with caplog.at_level("WARNING"):
        outcome, engine, restored = await _worker_pass(
            monkeypatch, settings_store=_FakeSettingsStore(fails=True))
    assert outcome == "unread"
    assert engine.opened == 0 and engine.seen == [] and restored == []
    assert "training-sandbox reset SKIPPED" in caplog.text


def test_the_worker_s_loop_runs_the_reset_only_through_the_held_pass():
    import inspect

    import worker

    source = inspect.getsource(worker.main)
    assert "reset_app_tables" not in source
    assert source.count("_sandbox_reset_pass(") == 1


# --- the CRM server's script asks the application ---------------------------

ASSOCIATION_HEALTH = "https://apps.businessmentorsassociation.org/healthz"


def test_the_health_map_holds_the_association_only():
    assert sandbox.HEALTH_URLS == {"crm.businessmentorsassociation.org": ASSOCIATION_HEALTH}
    assert set(sandbox.HEALTH_URLS) <= set(sandbox.ALLOWED_SITE_HOSTS)


class _Server:
    """A CRM server made of fakes: no docker, no database, no network."""

    def __init__(self, tmp_path, monkeypatch, site_url, answer):
        self.commands: list[list[str]] = []
        self.statements: list[str] = []
        self.steps: list[str] = []
        self.asked: list[str] = []
        self.slept: list[float] = []
        self.log = tmp_path / "reset.log"
        golden = tmp_path / "golden"
        golden.mkdir()
        (golden / "manifest.json").write_text(_json.dumps(
            {"captured": "2026-12-08_024617", "record_tables": ["contact", "account"]}))
        (golden / "records.sql.gz").write_bytes(b"")
        monkeypatch.setattr(sandbox, "HOME", _fake_home(tmp_path, site_url))
        monkeypatch.setattr(sandbox, "GOLDEN", golden)
        monkeypatch.setattr(sandbox, "HOLD", tmp_path / ".sandbox-hold")
        monkeypatch.setattr(sandbox, "LOG", self.log)
        monkeypatch.setattr(sandbox, "live_tables",
                            lambda: {"contact", "account", "c_newer", "job", "role"})
        monkeypatch.setattr(sandbox, "sql", lambda s: self.statements.append(s) or "")
        monkeypatch.setattr(sandbox, "_import", lambda dump: self.steps.append("import"))
        monkeypatch.setattr(sandbox, "_restore_uploads", lambda: self.steps.append("uploads"))
        monkeypatch.setattr(sandbox.subprocess, "run",
                            lambda args, **kw: self.commands.append(list(args)))
        monkeypatch.setattr(sandbox.time, "sleep", self.slept.append)

        def _fetch(url):
            self.asked.append(url)
            if isinstance(answer, Exception):
                raise answer
            return answer

        monkeypatch.setattr(sandbox, "_fetch_health", _fetch)

    @property
    def untouched(self) -> bool:
        return not (self.commands or self.statements or self.steps)

    @property
    def lines(self) -> str:
        return self.log.read_text(encoding="utf-8") if self.log.exists() else ""


def _answer(hold) -> bytes:
    body = {"status": "ok", "version": "0.0.0"}
    if hold is not None:
        body["resetHold"] = hold
    return _json.dumps(body).encode()


@pytest.mark.parametrize("days", [0, 1, 30])
def test_a_hold_skips_the_crm_half(tmp_path, monkeypatch, days):
    server = _Server(tmp_path, monkeypatch, ASSOCIATION,
                     _answer({"inForce": True, "through": _far(days)}))
    assert sandbox.cmd_reset(True) == 0
    assert server.asked == [ASSOCIATION_HEALTH] and server.untouched
    assert "HELD by the application. Nothing done." in server.lines
    assert _far(days) in server.lines and "reset: complete" not in server.lines


@pytest.mark.parametrize("hold", [{"inForce": False, "through": None},
                                  {"inForce": False, "through": "2020-01-01"}])
def test_no_hold_or_a_past_one_restores(tmp_path, monkeypatch, hold):
    server = _Server(tmp_path, monkeypatch, ASSOCIATION, _answer(hold))
    assert sandbox.cmd_reset(True) == 0
    assert server.asked == [ASSOCIATION_HEALTH]
    assert server.steps == ["import", "uploads"]
    assert any("truncate table `c_newer`" in s for s in server.statements)
    assert ["docker", "stop", sandbox.DAEMON_CONTAINER] in server.commands
    assert "reset: complete" in server.lines


@pytest.mark.parametrize("answer", [
    OSError("connection refused"),
    TimeoutError("timed out"),
    b"",
    b"<html>502 Bad Gateway</html>",
    b"[]",
    b'"ok"',
    _answer(None),                                   # an application that says nothing of a hold
    _answer("no"),
    _answer({}),
    _answer({"through": None}),
    _answer({"inForce": None, "through": None}),
    _answer({"inForce": "false", "through": None}),
    _answer({"inForce": 0, "through": None}),
    _answer({"inForce": False, "through": "2999-01-01"}),   # says no, names a date to come
    _answer({"inForce": False, "through": "soon"}),
])
def test_no_answer_or_an_answer_that_cannot_be_read_skips_the_crm_half(
        tmp_path, monkeypatch, answer):
    server = _Server(tmp_path, monkeypatch, ASSOCIATION, answer)
    assert sandbox.cmd_reset(True) == 1
    assert server.untouched
    assert "SKIPPED" in server.lines and "Nothing done." in server.lines
    assert "reset: complete" not in server.lines
    if isinstance(answer, Exception):
        # No answer is tried again; an answer received is final.
        assert len(server.asked) == sandbox.HEALTH_ATTEMPTS
        assert len(server.slept) == sandbox.HEALTH_ATTEMPTS - 1
    else:
        assert len(server.asked) == 1 and server.slept == []


def _run_as_before(tmp_path, monkeypatch, site_url, apply):
    """What the script did before this task, from the same fakes."""
    server = _Server(tmp_path, monkeypatch, site_url, AssertionError("never asked"))
    monkeypatch.setattr(sandbox, "application_hold",
                        lambda attempts=1: (sandbox.HOLD_NOT_ASKED, ""))
    code = sandbox.cmd_reset(apply)
    return code, server


@pytest.mark.parametrize("apply", [False, True])
def test_crm_test_is_never_asked_and_resets_exactly_as_before(tmp_path, monkeypatch, apply):
    """No map entry: no request, no new log line, the same commands in the same order."""
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    server = _Server(tmp_path / "a", monkeypatch, CRM_TEST, AssertionError("never asked"))
    code = sandbox.cmd_reset(apply)
    assert server.asked == [] and server.slept == []
    assert "hold" not in server.lines.lower()
    before_code, before = _run_as_before(tmp_path / "b", monkeypatch, CRM_TEST, apply)
    assert (code, server.commands, server.statements, server.steps) == \
        (before_code, before.commands, before.statements, before.steps)
    strip = lambda text: [line.split("  ", 1)[1] for line in text.splitlines()]  # noqa: E731
    assert strip(server.lines) == strip(before.lines)
    assert (server.steps == ["import", "uploads"]) is apply


def test_a_dry_run_reports_the_hold_and_changes_nothing(tmp_path, monkeypatch):
    server = _Server(tmp_path, monkeypatch, ASSOCIATION,
                     _answer({"inForce": True, "through": _far(3)}))
    assert sandbox.cmd_reset(False) == 0
    assert server.untouched and len(server.asked) == 1
    assert f"hold in force through {_far(3)}" in server.lines
    assert "would do NOTHING" in server.lines
    # The dry run still names the tables newer than the baseline (plan fact 8).
    assert "c_newer" in server.lines


def test_the_file_on_the_server_still_holds_without_asking(tmp_path, monkeypatch):
    server = _Server(tmp_path, monkeypatch, ASSOCIATION, AssertionError("never asked"))
    (tmp_path / ".sandbox-hold").write_text("")
    assert sandbox.cmd_reset(True) == 0
    assert server.asked == [] and server.untouched


def test_status_shows_the_hold(tmp_path, monkeypatch):
    server = _Server(tmp_path, monkeypatch, ASSOCIATION,
                     _answer({"inForce": True, "through": _far(3)}))
    assert sandbox.cmd_status(False) == 0
    assert f"status: the application's hold: hold in force through {_far(3)}" in server.lines
    assert server.untouched and len(server.asked) == 1


def test_status_asks_once_and_says_when_there_is_no_answer(tmp_path, monkeypatch):
    server = _Server(tmp_path, monkeypatch, ASSOCIATION, OSError("connection refused"))
    assert sandbox.cmd_status(False) == 0
    assert len(server.asked) == 1 and server.slept == []
    assert "no answer from" in server.lines and "resets are paused" in server.lines


def test_the_question_goes_only_to_the_fixed_address(tmp_path, monkeypatch):
    """Nothing in the answer, the compose file or the arguments moves it."""
    import inspect

    body = inspect.getsource(sandbox.application_hold)
    assert "HEALTH_URLS.get(host)" in body
    assert "environ" not in inspect.getsource(sandbox)
    assert "argv" not in body


# --- a failed statement prints no command line (ruling AB8) -----------------

PASSWORD = "Hunter2-root-pw"
DB_MESSAGE = "ERROR 1146 (42S02) at line 1: Table 'espocrm.nope' doesn't exist"


def test_a_failed_statement_raises_only_the_database_s_message(monkeypatch):
    monkeypatch.setattr(sandbox, "DB_PASSWORD", PASSWORD, raising=False)
    seen = {}

    def _run(args, **kw):
        seen.update(kw, args=args)
        return _subprocess.CompletedProcess(args, 1, stdout="", stderr=DB_MESSAGE + "\n")

    monkeypatch.setattr(sandbox.subprocess, "run", _run)
    with pytest.raises(SystemExit) as excinfo:
        sandbox.sql("select * from nope;")
    text = str(excinfo.value)
    assert text == f"ERROR: the database refused a statement: {DB_MESSAGE}"
    assert PASSWORD not in text and "MYSQL_PWD" not in text and "docker" not in text
    assert excinfo.value.__cause__ is None and excinfo.value.__suppress_context__
    # Never check=True (its exception prints the command line); stdin closed.
    assert seen["check"] is False and seen["stdin"] is _subprocess.DEVNULL


def test_the_password_is_scrubbed_even_from_the_database_s_message(monkeypatch):
    monkeypatch.setattr(sandbox, "DB_PASSWORD", PASSWORD, raising=False)
    monkeypatch.setattr(
        sandbox.subprocess, "run",
        lambda args, **kw: _subprocess.CompletedProcess(args, 1, "", f"near '{PASSWORD}'"))
    with pytest.raises(SystemExit) as excinfo:
        sandbox.sql("select 1;")
    assert PASSWORD not in str(excinfo.value) and "***" in str(excinfo.value)


def test_a_failed_statement_prints_no_command_line_end_to_end(tmp_path):
    """The real script in a real process, with a stand-in ``docker`` that
    refuses the statement: nothing the process prints holds the password."""
    fake_docker = tmp_path / "docker"
    fake_docker.write_text(f"#!/bin/sh\necho \"{DB_MESSAGE}\" >&2\nexit 1\n")
    fake_docker.chmod(0o755)
    harness = (
        "import importlib.util, sys\n"
        f"spec = importlib.util.spec_from_file_location('reset_crm_sandbox', {str(SCRIPT)!r})\n"
        "module = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(module)\n"
        f"module.DB_PASSWORD = {PASSWORD!r}\n"
        "module.sql('select * from nope;')\n"
    )
    proc = _subprocess.run(
        [_sys.executable, "-c", harness], capture_output=True, text=True,
        env={"PATH": f"{tmp_path}:/usr/bin:/bin"}, stdin=_subprocess.DEVNULL,
    )
    printed = proc.stdout + proc.stderr
    assert proc.returncode != 0
    assert DB_MESSAGE in printed
    assert PASSWORD not in printed and "MYSQL_PWD" not in printed
    assert "Traceback" not in printed and "docker" not in printed


def test_no_statement_is_run_with_check_true():
    source = SCRIPT.read_text(encoding="utf-8")
    assert "check=True" not in source.replace("``check=True``", "")
    assert "CalledProcessError" not in source


def test_the_script_stays_on_the_standard_library():
    import ast

    allowed = {"__future__", "argparse", "datetime", "gzip", "json", "shutil", "subprocess",
               "sys", "tarfile", "time", "urllib", "pathlib"}
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or ""]
        else:
            continue
        for name in names:
            assert name.split(".")[0] in allowed, name
