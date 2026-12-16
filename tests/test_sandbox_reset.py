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
