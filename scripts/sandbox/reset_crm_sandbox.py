"""Restore a training CRM (crm-test, or the Association's) to its golden baseline.

crm-test doubles as CBM's training sandbox, so it has to come back pristine
every morning WITHOUT throwing away the two other jobs that instance does:
the CRM team edits its schema under the live app, and it is the only
pre-production review gate this project has.

Both survive because of where EspoCRM keeps things:

* **Entity Manager output is FILES**, under
  ``data/espocrm/custom/Espo/Custom/Resources/`` (entityDefs, layouts,
  aclDefs, scopes, formula...).  This script never touches them.  It restores
  the record tables and then runs ``rebuild``, so the schema re-derives from
  whatever metadata is live at that moment — a field the CRM team adds at 3pm
  still exists at 00:05, with its data cleared, which is what a sandbox wants.
* **Config and identity are DB ROWS.**  Those are the ``KEEP_TABLES`` below:
  roles, teams, email templates, scheduled jobs, portals, reports, workflow
  definitions and — critically — the Google/mailbox credentials
  (``integration``, ``external_account``, ``o_auth_*``, ``app_secret``,
  ``inbound_email``).  Everything else resets.

The list is deliberately KEEP-by-exception: a new custom entity from the CRM
team is not in ``KEEP_TABLES``, so it is correctly treated as records with no
one having to remember to update anything.

Every reset table is restored from ONE atomic dump, so cross-table consistency
(``user`` ↔ ``entity_email_address`` ↔ ``email_address`` ...) always holds.

This covers the CRM half only.  The app's own Postgres — the /ops queue,
record comments, the Drive index — resets in step on the worker side, which
keeps that logic in the repo where migrations can evolve it.  See
``SANDBOX-RESET.md``.

Runs ON THE DROPLET (stdlib only, Python 3.10, no venv).  Refuses to run
against anything whose site URL is not crm-test or the Business Mentors
Association's CRM (Association rulings 15 and 77; ``ALLOWED_SITE_HOSTS``).
The attachment folder is read from the server's own ``docker-compose.yml``,
because the two servers mount it differently (``data_dir``).

    python3 reset_crm_sandbox.py status
    python3 reset_crm_sandbox.py baseline --apply    # capture the golden state
    python3 reset_crm_sandbox.py reset               # dry run — says what it would do
    python3 reset_crm_sandbox.py reset --apply       # what cron runs

A ``.sandbox-hold`` file in the EspoCRM home directory skips that night's
reset, for when someone is mid-review and wants their state to survive.

Where the CRM has an application health address in ``HEALTH_URLS`` (the
Association's only), ``reset --apply`` first asks the application whether a
hold is set in System Settings ("Hold the nightly reset through", topic 142,
ruling AB4).  It restores only when the application answers that no hold is
in force.  A hold, no answer, or an answer that cannot be read: it logs that
and does nothing.  A CRM with no entry there (crm-test) is never asked.
"""

from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

HOME = Path("/var/www/espocrm")
GOLDEN = Path("/var/lib/cbm-sandbox/golden")
LOG = Path("/var/log/cbm-sandbox-reset.log")
HOLD = HOME / ".sandbox-hold"

DB_CONTAINER = "espocrm-db"
APP_CONTAINER = "espocrm"
DAEMON_CONTAINER = "espocrm-daemon"
DB_NAME = "espocrm"

# Guard: this script must never be pointed at production.
REQUIRED_SITE_URL_MARKER = "crm-test"
#: The other training CRM, matched by exact host name (Association ruling 77:
#: it holds invented training data; 11-12-26).
ALLOWED_SITE_HOSTS = frozenset({"crm.businessmentorsassociation.org"})

#: CRM host -> the health address of the application that serves that CRM.
#: A fixed map in the code, on purpose: nothing on the server and no argument
#: can point the question somewhere else. A CRM listed here is restored only
#: after its application has answered that no hold is in force (topic 142,
#: ruling AB4). crm-test is deliberately absent: its reset is as it always was.
HEALTH_URLS = {
    "crm.businessmentorsassociation.org":
        "https://apps.businessmentorsassociation.org/healthz",
}
#: Each try waits this long for the application; a reset tries this many times,
#: this far apart, so one dropped connection does not cost a night's restore.
HEALTH_TIMEOUT_SECONDS = 20
HEALTH_ATTEMPTS = 3
HEALTH_PAUSE_SECONDS = 20

#: What asking the application can come to.
HOLD_NOT_ASKED = "not-asked"   # no health address for this CRM
HOLD_CLEAR = "clear"           # the application answered: no hold in force
HOLD_HELD = "held"             # the application answered: a hold is in force
HOLD_UNKNOWN = "unknown"       # no answer, or an answer that cannot be read

#: Runtime noise: never captured into the baseline, TRUNCATED on every reset.
#: Distinct from KEEP_TABLES, which is left untouched — these are emptied.
#:
#: Found the hard way (2026-08-22): the first baseline was 62 MB compressed and
#: 660 MB raw, of which `job` was 314 MB, `auth_log_record` 190 MB and
#: `scheduled_job_log_record` 159 MB. Beyond the waste, restoring `job` nightly
#: re-inserts old queued jobs for the EspoCRM daemon to pick up — a reset that
#: makes the CRM *do* things is not a reset. `auth_log_record` also carries the
#: login history of real people from before the sandbox was purged.
#:
#: The native `email` tables are here too: the app stores correspondence in
#: CConversation/CCommunication and never reads these, and their contents
#: predate the purge and cannot be inspected with the app's API key.
RUNTIME_TABLES: frozenset[str] = frozenset(
    {
        "job", "scheduled_job_log_record", "auth_log_record", "app_log_record",
        "action_history_record", "notification", "email_queue_item",
        "webhook_queue_item", "webhook_event_queue_item", "workflow_log_record",
        "bpmn_process", "bpmn_flow_node", "bpmn_user_task",
        "import", "import_entity", "import_error", "export", "mass_action",
        "auth_token", "two_factor_code", "password_change_request",
        "email", "email_user", "email_email_address", "email_email_account",
        "email_inbound_email",
    }
)

#: Tables that survive a reset — config, identity definitions and credentials.
#: Everything NOT listed here is record data and is restored from the golden
#: dump.  Grouped by why, because the "why" is what a future reader needs when
#: deciding where a new table belongs.
KEEP_TABLES = frozenset(
    {
        # --- access-control definitions (memberships reset with the users) ---
        "team", "role", "role_team", "portal", "portal_role", "portal_report",
        # --- authored artefacts staff/the CRM team build up over time ---
        "email_template", "email_template_category", "email_template_category_path",
        "template", "dashboard_template", "layout_record", "layout_set",
        "knowledge_base_article", "knowledge_base_article_knowledge_base_category",
        "knowledge_base_article_portal", "knowledge_base_category",
        "knowledge_base_category_path",
        "report", "report_category", "report_category_path", "report_filter",
        "report_panel", "report_target_list", "report_user",
        "workflow", "workflow_category", "workflow_category_path",
        "workflow_round_robin", "team_workflow",
        "bpmn_flowchart", "bpmn_flowchart_category", "bpmn_flowchart_category_path",
        "bpmn_signal_listener",
        "document_folder", "document_folder_path",
        "target_list_category", "target_list_category_path",
        # --- credentials and integration wiring: losing these breaks the app ---
        "authentication_provider", "integration", "external_account",
        "o_auth_provider", "o_auth_account", "app_secret", "extension",
        "inbound_email", "inbound_email_team", "email_account", "email_filter",
        "email_folder", "group_email_folder", "group_email_folder_team",
        "webhook",
        # --- instance-level reference data and bookkeeping ---
        "system_data", "next_number", "unique_id",
        "currency", "currency_record", "currency_record_rate", "address_country",
        "scheduled_job", "working_time_calendar",
        "working_time_calendar_working_time_range", "working_time_range",
    }
)


# --------------------------------------------------------------------------
# plumbing
# --------------------------------------------------------------------------

def log(message: str) -> None:
    """Write to stdout and to the persistent reset log (cron's only witness)."""
    line = f"{dt.datetime.now().isoformat(timespec='seconds')}  {message}"
    print(line, flush=True)
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass  # never let logging be the thing that fails a reset


def compose_value(key: str) -> str:
    """Read one value out of docker-compose.yml.

    The MariaDB root password lives there; this is how the script gets it
    without a second copy of the secret on disk.  It is passed to the client
    through ``MYSQL_PWD`` and never appears in a command line or the log.
    """
    for raw in (HOME / "docker-compose.yml").read_text(encoding="utf-8").splitlines():
        stripped = raw.strip()
        if stripped.startswith(f"{key}:"):
            return stripped.split(":", 1)[1].strip().strip('"').strip("'")
    raise SystemExit(f"ERROR: {key} not found in docker-compose.yml")


def sql(statement: str) -> str:
    """Run one statement as root and return raw tab-separated output.

    A statement the database refuses ends the script with the DATABASE'S OWN
    message and nothing else. The command line is never printed: it carries
    the root password (``MYSQL_PWD=...``), and the exception ``check=True``
    used to raise printed all of it (12-16-26; topic 142, ruling AB8).
    """
    proc = subprocess.run(
        ["docker", "exec", "-e", f"MYSQL_PWD={DB_PASSWORD}", DB_CONTAINER,
         "mariadb", "-uroot", "-N", "-B", DB_NAME, "-e", statement],
        capture_output=True, text=True, check=False, stdin=subprocess.DEVNULL,
    )
    if proc.returncode != 0:
        message = (proc.stderr or "").strip() or f"exit status {proc.returncode}, no message"
        if DB_PASSWORD:
            message = message.replace(DB_PASSWORD, "***")
        # ``from None``: no chained traceback, so nothing else is printed.
        raise SystemExit(f"ERROR: the database refused a statement: {message}") from None
    return proc.stdout


def live_tables() -> set[str]:
    out = sql(
        "select table_name from information_schema.tables "
        f"where table_schema='{DB_NAME}';"
    )
    return {line.strip() for line in out.splitlines() if line.strip()}


def guard_not_production() -> None:
    """Refuse to run anywhere the site URL is not a training CRM."""
    site_url = compose_value("ESPOCRM_CONFIG_SITE_URL")
    host = (urlparse(site_url).hostname or "").lower()
    if REQUIRED_SITE_URL_MARKER not in site_url and host not in ALLOWED_SITE_HOSTS:
        raise SystemExit(
            f"REFUSING: site URL {site_url!r} is not a training CRM (crm-test or "
            f"{', '.join(sorted(ALLOWED_SITE_HOSTS))}). This script only resets those."
        )


def _fetch_health(url: str) -> bytes:
    """One GET of the application's health address. Raises on any failure,
    an answer that is not HTTP 200 included."""
    request = urllib.request.Request(url, headers={"User-Agent": "cbm-sandbox-reset"})
    with urllib.request.urlopen(request, timeout=HEALTH_TIMEOUT_SECONDS) as response:
        if response.status != 200:
            raise OSError(f"HTTP {response.status}")
        if urlparse(response.geturl()).hostname != urlparse(url).hostname:
            raise OSError("the answer came from another host")
        return response.read(1_000_000)


def _read_hold(raw: bytes, today: dt.date) -> tuple[str, str]:
    """Read the application's answer. Anything but a plain "no hold" holds.

    The answer must be JSON with ``resetHold: {"inForce": false, ...}`` to
    count as clear. An application too old to report the hold, or one that
    does not count this CRM as a sandbox, sends no ``resetHold``: unknown.
    """
    try:
        body = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return HOLD_UNKNOWN, "the application's answer is not JSON"
    hold = body.get("resetHold") if isinstance(body, dict) else None
    if not isinstance(hold, dict):
        return HOLD_UNKNOWN, "the application's answer says nothing about a hold"
    in_force, through = hold.get("inForce"), hold.get("through")
    if in_force is True:
        return HOLD_HELD, f"hold in force through {through or 'a date that cannot be read'}"
    if in_force is not False:
        return HOLD_UNKNOWN, "the application's answer about the hold cannot be read"
    if through is not None:
        # "Not in force" with a date: believe it only if this server's own
        # clock (UTC) agrees the date has passed.
        try:
            passed = dt.date.fromisoformat(str(through)) < today
        except ValueError:
            passed = False
        if not passed:
            return HOLD_UNKNOWN, (f"the application says no hold is in force, but names "
                                  f"{through}, which has not passed on this server's clock")
        return HOLD_CLEAR, f"no hold in force (the last one ended {through})"
    return HOLD_CLEAR, "no hold in force"


def application_hold(attempts: int = HEALTH_ATTEMPTS) -> tuple[str, str]:
    """Ask the application whether the nightly reset is on hold.

    Returns ``(state, words)``. Only ``HOLD_CLEAR`` and ``HOLD_NOT_ASKED``
    let a reset go on. No answer is tried again, up to ``attempts`` times; an
    answer that was received is final, whatever it says.
    """
    site_url = compose_value("ESPOCRM_CONFIG_SITE_URL")
    host = (urlparse(site_url).hostname or "").lower()
    url = HEALTH_URLS.get(host)
    if url is None:
        return HOLD_NOT_ASKED, "no application health address for this CRM; not asked"
    problem = "no try was made"
    for attempt in range(max(1, attempts)):
        if attempt:
            time.sleep(HEALTH_PAUSE_SECONDS)
        try:
            raw = _fetch_health(url)
        except Exception as exc:  # noqa: BLE001 - any failure is "no answer"
            problem = f"no answer from {url} ({type(exc).__name__}: {exc})"
            continue
        return _read_hold(raw, dt.datetime.now(dt.timezone.utc).date())
    return HOLD_UNKNOWN, problem


def data_dir() -> Path:
    """The host folder EspoCRM's ``data`` lives in, read from the compose file.

    crm-test mounts ``./data/espocrm`` on ``/var/www/html``; the Association's
    server (built by CRMBuilder, EspoCRM 10) mounts
    ``./data/espocrm/persistent/data`` on ``/var/www/html/data``. A hard-coded
    path would archive an empty folder there and restore no attachments.
    """
    html = None
    for raw in (HOME / "docker-compose.yml").read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line.startswith("- ./"):
            continue
        host_side, _, container_side = line[2:].partition(":")
        container_side = container_side.split(":")[0].rstrip("/")
        if container_side == "/var/www/html/data":
            return HOME / host_side[2:]
        if container_side == "/var/www/html" and html is None:
            html = HOME / host_side[2:] / "data"
    return html or HOME / "data" / "espocrm" / "data"


# --------------------------------------------------------------------------
# baseline
# --------------------------------------------------------------------------

def cmd_baseline(apply: bool) -> int:
    """Capture the golden state: the record tables, the config tables and the
    attachment files, plus a manifest describing what was taken.

    Deliberately manual.  Nothing re-baselines on a schedule, so a day's
    training mess can never be silently promoted into the pristine state.
    """
    guard_not_production()
    tables = live_tables()
    records = sorted(tables - KEEP_TABLES - RUNTIME_TABLES)
    config = sorted(tables & KEEP_TABLES)
    runtime = sorted(tables & RUNTIME_TABLES)
    upload = data_dir() / "upload"

    log(f"baseline: {len(records)} record tables, {len(config)} config tables, "
        f"{len(runtime)} runtime tables excluded")
    log(f"baseline: attachments from {upload}")
    if not apply:
        log("baseline: DRY RUN — nothing written. Re-run with --apply.")
        return 0

    stamp = dt.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    GOLDEN.mkdir(parents=True, exist_ok=True)

    _dump(records, GOLDEN / "records.sql.gz", single_transaction=True)
    # Config is captured for disaster recovery only — a reset never restores it.
    _dump(config, GOLDEN / "config-reference.sql.gz", single_transaction=True)

    archive = GOLDEN / "upload.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        if upload.is_dir():
            tar.add(upload, arcname="upload")
    log(f"baseline: wrote {archive} ({archive.stat().st_size // 1024} KiB)")

    manifest = {
        "captured": stamp,
        "record_tables": records,
        "config_tables_excluded": config,
        "runtime_tables_excluded": runtime,
        "site_url": compose_value("ESPOCRM_CONFIG_SITE_URL"),
    }
    (GOLDEN / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    log(f"baseline: captured at {stamp} -> {GOLDEN}")
    return 0


def _dump(tables: list[str], target: Path, *, single_transaction: bool) -> None:
    """mariadb-dump the named tables into a gzip file, atomically."""
    if not tables:
        log(f"dump: no tables for {target.name} — skipped")
        return
    args = ["docker", "exec", "-e", f"MYSQL_PWD={DB_PASSWORD}", DB_CONTAINER,
            "mariadb-dump", "-uroot", "--add-drop-table"]
    if single_transaction:
        args.append("--single-transaction")
    args += [DB_NAME, *tables]
    tmp = target.with_suffix(".part")
    with tmp.open("wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb") as gz:
        proc = subprocess.Popen(args, stdout=subprocess.PIPE)
        assert proc.stdout is not None
        shutil.copyfileobj(proc.stdout, gz)
        if proc.wait() != 0:
            tmp.unlink(missing_ok=True)
            raise SystemExit(f"ERROR: mariadb-dump failed for {target.name}")
    tmp.replace(target)
    log(f"dump: wrote {target.name} ({target.stat().st_size // 1024} KiB, {len(tables)} tables)")


# --------------------------------------------------------------------------
# reset
# --------------------------------------------------------------------------

def cmd_reset(apply: bool) -> int:
    guard_not_production()

    if HOLD.exists():
        log(f"reset: HELD — {HOLD} exists. Nothing done.")
        return 0

    manifest_path = GOLDEN / "manifest.json"
    records_dump = GOLDEN / "records.sql.gz"
    if not manifest_path.exists() or not records_dump.exists():
        log(f"reset: no golden baseline in {GOLDEN}. Run 'baseline --apply' first.")
        return 1

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    golden_tables = set(manifest["record_tables"])
    tables = live_tables()

    # Entities the CRM team added since the baseline: not in the dump, so the
    # import cannot clear them. Truncate them instead — they hold records.
    newer = sorted((tables - KEEP_TABLES - RUNTIME_TABLES) - golden_tables)
    # Runtime tables are never in the dump, so the import cannot clear them.
    runtime = sorted(tables & RUNTIME_TABLES)
    # Entities removed since the baseline: the import recreates them. Harmless,
    # and a rebuild leaves them inert, but say so rather than doing it silently.
    stale = sorted(golden_tables - tables)

    log(f"reset: baseline of {manifest['captured']}, {len(golden_tables)} record tables")
    if newer:
        log(f"reset: {len(newer)} table(s) newer than the baseline will be truncated: {', '.join(newer)}")
    if stale:
        log(f"reset: {len(stale)} table(s) in the baseline no longer live: {', '.join(stale)}")

    # Ask the application for the hold set in System Settings, as the last
    # thing before anything changes. A dry run asks once and reports; an
    # applied reset goes on ONLY when the application said no hold is in
    # force, or this CRM has no application to ask (crm-test).
    state, words = application_hold(HEALTH_ATTEMPTS if apply else 1)
    if state != HOLD_NOT_ASKED:
        log(f"reset: the application's hold: {words}")

    if not apply:
        if state in (HOLD_HELD, HOLD_UNKNOWN):
            log("reset: with --apply this run would do NOTHING, because of the hold line above.")
        log("reset: DRY RUN — nothing changed. Re-run with --apply.")
        return 0

    if state == HOLD_HELD:
        log("reset: HELD by the application. Nothing done.")
        return 0
    if state == HOLD_UNKNOWN:
        log("reset: SKIPPED — the application's hold could not be read, and a hold "
            "that cannot be read may be a hold. Nothing done.")
        return 1

    log("reset: pausing the EspoCRM daemon")
    subprocess.run(["docker", "stop", DAEMON_CONTAINER], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wipe = newer + runtime
        if wipe:
            statements = "set foreign_key_checks=0; " + " ".join(
                f"truncate table `{name}`;" for name in wipe
            ) + " set foreign_key_checks=1;"
            sql(statements)
            log(f"reset: truncated {len(newer)} post-baseline and "
                f"{len(runtime)} runtime table(s)")

        log("reset: importing the golden record tables")
        _import(records_dump)

        log("reset: restoring attachment files")
        _restore_uploads()

        log("reset: rebuilding (schema re-derives from the live custom metadata)")
        subprocess.run(
            ["docker", "exec", "-u", "www-data", APP_CONTAINER, "php", "command.php", "rebuild"],
            check=False,
        )
        subprocess.run(
            ["docker", "exec", "-u", "www-data", APP_CONTAINER, "php", "command.php", "clear-cache"],
            check=False,
        )
    finally:
        subprocess.run(["docker", "start", DAEMON_CONTAINER], check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        log("reset: daemon resumed")

    log("reset: complete")
    return 0


def _import(dump: Path) -> None:
    args = ["docker", "exec", "-i", "-e", f"MYSQL_PWD={DB_PASSWORD}", DB_CONTAINER,
            "mariadb", "-uroot", DB_NAME]
    with gzip.open(dump, "rb") as gz:
        proc = subprocess.Popen(args, stdin=subprocess.PIPE)
        assert proc.stdin is not None
        shutil.copyfileobj(gz, proc.stdin)
        proc.stdin.close()
        if proc.wait() != 0:
            raise SystemExit("ERROR: importing the golden dump failed")


def _restore_uploads() -> None:
    """Replace data/upload with the golden copy.

    Attachments are rows AND files; restoring the table without the files
    leaves every golden record pointing at a missing document.
    """
    archive = GOLDEN / "upload.tar.gz"
    if not archive.exists():
        log("reset: no golden upload archive — attachment files left as they are")
        return
    folder = data_dir()
    live = folder / "upload"
    with tarfile.open(archive, "r:gz") as tar:
        tar.extractall(folder)            # writes data/upload
    # tar wrote straight over the live dir; make ownership match the container.
    # The owner is whoever owns the parent data directory — www-data (33) in
    # the official image — NEVER a hard-coded id. This line used to say
    # 1000:1000, which is the host user, so from the day the nightly reset
    # went live (2026-08-22) EspoCRM could read every attachment and write
    # none: every upload on crm-test failed with "Permission denied for
    # data/upload/<id>" (found through the event graphic, 2026-09-16).
    owner = upload_owner(folder)
    subprocess.run(["chown", "-R", owner, str(live)], check=False)


def upload_owner(data_dir: Path) -> str:
    """``uid:gid`` the restored upload directory must carry: the parent data
    directory's own, because that is what the container runs as."""
    st = data_dir.stat()
    return f"{st.st_uid}:{st.st_gid}"


# --------------------------------------------------------------------------
# status
# --------------------------------------------------------------------------

def cmd_status(_apply: bool) -> int:
    guard_not_production()
    tables = live_tables()
    manifest_path = GOLDEN / "manifest.json"
    log(f"status: site {compose_value('ESPOCRM_CONFIG_SITE_URL')}")
    log(f"status: {len(tables)} tables live — "
        f"{len(tables - KEEP_TABLES - RUNTIME_TABLES)} record, "
        f"{len(tables & KEEP_TABLES)} config (kept), "
        f"{len(tables & RUNTIME_TABLES)} runtime (truncated)")
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        log(f"status: golden baseline captured {manifest['captured']}")
    else:
        log(f"status: NO golden baseline in {GOLDEN}")
    log(f"status: hold sentinel {'PRESENT — resets are paused' if HOLD.exists() else 'absent'}")
    state, words = application_hold(1)
    paused = " — resets are paused" if state in (HOLD_HELD, HOLD_UNKNOWN) else ""
    log(f"status: the application's hold: {words}{paused}")
    return 0


def cmd_deleted(_apply: bool) -> int:
    """Report rows still sitting in the database as soft-deleted.

    EspoCRM never hard-deletes on the spot: a delete sets ``deleted=1`` and the
    Cleanup job removes the row only once it is older than
    ``cleanupDeletedRecordsPeriod`` (three months by default).  That matters
    here because a golden baseline captured straight after a purge would carry
    every purged record's data forward indefinitely.
    """
    guard_not_production()
    out = sql(
        "select table_name from information_schema.columns "
        f"where table_schema='{DB_NAME}' and column_name='deleted' order by table_name;"
    )
    tables = [line.strip() for line in out.splitlines() if line.strip()]
    if not tables:
        log("deleted: no table has a `deleted` column")
        return 0
    # One statement per table: a single UNION over ~180 tables exceeds
    # MariaDB's limit on tables per query and fails outright.
    counts: list[tuple[str, int]] = []
    for name in tables:
        out = sql(f"select count(*) from `{name}` where deleted=1;")
        value = int((out.strip() or "0").splitlines()[0])
        if value:
            counts.append((name, value))
    for name, value in sorted(counts, key=lambda pair: -pair[1]):
        log(f"deleted: {name:32} {value}")
    log(f"deleted: {sum(v for _, v in counts)} soft-deleted row(s) "
        f"across {len(tables)} tables")
    return 0


def cmd_purge_deleted(apply: bool) -> int:
    """Hard-delete every soft-deleted row, so the baseline does not carry them.

    EspoCRM's own Cleanup job only removes rows older than
    ``cleanupDeletedRecordsPeriod`` (three months by default), which is no use
    immediately after a purge — and a golden baseline captured with them still
    present would restore the deleted data every night, forever. These rows are
    already invisible to every user; this just stops them being immortalised.

    Run before ``baseline``, never on a whim: it also discards anything sitting
    in the CRM's own trash awaiting restore.
    """
    guard_not_production()
    out = sql(
        "select table_name from information_schema.columns "
        f"where table_schema='{DB_NAME}' and column_name='deleted' order by table_name;"
    )
    tables = [line.strip() for line in out.splitlines() if line.strip()]
    total = 0
    plan: list[tuple[str, int]] = []
    for name in tables:
        count = int((sql(f"select count(*) from `{name}` where deleted=1;").strip()
                     or "0").splitlines()[0])
        if count:
            plan.append((name, count))
            total += count
    for name, count in sorted(plan, key=lambda pair: -pair[1]):
        log(f"purge-deleted: {name:32} {count}")
    log(f"purge-deleted: {total} soft-deleted row(s) across {len(plan)} table(s)")
    if not apply:
        log("purge-deleted: DRY RUN — nothing removed. Re-run with --apply.")
        return 0
    for name, _count in plan:
        sql(f"delete from `{name}` where deleted=1;")
    log(f"purge-deleted: removed {total} row(s)")
    return 0


COMMANDS = {
    "baseline": cmd_baseline,
    "reset": cmd_reset,
    "status": cmd_status,
    "deleted": cmd_deleted,
    "purge-deleted": cmd_purge_deleted,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=sorted(COMMANDS))
    parser.add_argument(
        "--apply", action="store_true",
        help="actually make the change (everything is a dry run without it)",
    )
    args = parser.parse_args()
    return COMMANDS[args.command](args.apply)


if __name__ == "__main__":
    DB_PASSWORD = compose_value("MARIADB_ROOT_PASSWORD")
    sys.exit(main())
