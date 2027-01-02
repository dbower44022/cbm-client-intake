"""V2 Phase 1 delivery worker — see prds/v2/CBM_Intake_V2_Technical_Design.md §5.3.

Claims captured submissions from the durable store and delivers them into
EspoCRM, retrying transient failures with backoff. Delivery is resumable
(``core.resumable``), so a retry after a partial failure completes the missing
records without duplicating the ones already created.

Run as its own App Platform component:  python -m worker
"""

from __future__ import annotations

import asyncio
import logging
import re
import signal
import traceback
from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx

from core import monitoring, receipts
from core import store as store_mod
from core.config import Settings, get_settings
from core.crm_upsert import HoldForReview
from core.espo import DryRunEspoClient, EspoApi, EspoClient, EspoError, EspoTransportError
from core.logging_setup import setup_logging
from core.resumable import ResumableClient
from core.store import Claimed, SubmissionStore, autoclose_reason
from forms import SPECS_BY_SLUG

log = logging.getLogger("cbm_intake.worker")

# Backoff schedule (seconds) indexed by attempt number: 1m, 5m, 30m, 2h, 6h.
_BACKOFF = [60, 300, 1800, 7200, 21600]


def _client(settings: Settings) -> EspoApi:
    if settings.espo_dry_run:
        return DryRunEspoClient()
    return EspoClient(
        settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds
    )


def feedback_sweep_due(last: Optional[datetime], now: datetime, seconds: int) -> bool:
    """Whether the feedback sweep is due: never run yet, or the CURRENT
    interval has passed since it last ran."""
    return last is None or now >= last + timedelta(seconds=max(1, int(seconds)))


def _next_local_hour(hour: int, tz_name: str, after: datetime, *, label: str) -> datetime:
    """The next UTC instant at local ``hour`` in ``tz_name``, strictly after
    ``after`` — so a daily job lands at the same wall-clock time and a worker
    restart past today's hour schedules tomorrow (never an immediate re-fire).
    Falls back to a plain +24h if the timezone name is bad."""
    try:
        from zoneinfo import ZoneInfo

        tz = ZoneInfo(tz_name)
    except Exception:  # noqa: BLE001 — bad tz name: degrade to a daily cadence
        log.warning("%s: bad timezone %r — using +24h cadence", label, tz_name)
        return after + timedelta(days=1)
    local = after.astimezone(tz)
    target = local.replace(
        hour=max(0, min(23, hour)), minute=0, second=0, microsecond=0
    )
    if target <= local:
        target = target + timedelta(days=1)
    return target.astimezone(timezone.utc)


async def _integration_event(settings: Settings, integration: str, source: str, exc: Exception) -> None:
    """One recent error for the diagnosis agent (plan § 6.6): best-effort,
    scrubbed, at most once an hour per message. Never raises."""
    from integrations.events import record_event

    await record_event(settings, integration, source, f"{type(exc).__name__}: {exc}")


def _next_digest_time(settings: Settings, after: datetime) -> datetime:
    """The next send time for the daily email digest."""
    return _next_local_hour(
        settings.comms_digest_hour, settings.comms_digest_tz, after, label="digest"
    )


def _next_sandbox_reset(settings: Settings, after: datetime) -> datetime:
    """The next run of the training-sandbox app-database reset."""
    return _next_local_hour(
        settings.sandbox_reset_hour, settings.sandbox_reset_tz, after, label="sandbox reset"
    )


async def _sandbox_reset_pass(store, settings_store) -> str:
    """One night's application half of the training-sandbox reset.

    Returns what happened: ``held``, ``unread``, ``cleared`` or ``failed``.
    Never raises. The hold (topic 142, ruling AB4) is read fresh from the
    stored settings at this moment, not from the last timed refresh; when the
    stored settings cannot be read the night is skipped, because a hold that
    cannot be read may be a hold. Both skips are logged.
    """
    try:
        from core.sandbox_reset import reset_app_tables, reset_hold
        from core.settings_store import refresh_into_config

        settings = get_settings()
        if settings_store is not None and settings.settings_overrides:
            if not await refresh_into_config(settings_store, settings):
                log.warning("training-sandbox reset SKIPPED tonight: the stored settings "
                            "could not be read, so the hold is not known")
                return "unread"
            settings = get_settings()
        hold = reset_hold(settings)
        if hold["inForce"]:
            log.warning("training-sandbox reset HELD tonight: 'Hold the nightly reset "
                        "through' is %s; nothing cleared",
                        hold["through"] or "set to a value that is not a date")
            return "held"
        result = await reset_app_tables(store._engine, settings, apply=True)
        log.info("training-sandbox reset cleared %s rows", result["total_rows"])
        # The demo campaigns come back from the CRM baseline; their
        # links live here and were just emptied — put the fixed ones back.
        from campaigns.sandbox_demo import run_after_reset

        await run_after_reset(settings)
        return "cleared"
    except Exception as exc:  # noqa: BLE001 — never crashes delivery
        log.warning("training-sandbox reset failed: %s", exc)
        return "failed"


def _reminder_state(settings: Settings) -> str:
    """Whether the event reminder pass may send, read fresh on every pass.

    ``off`` when the switch is off, ``on`` when every piece the send needs is
    present, else ``blocked: …`` naming what is missing. Read per pass so the
    System Settings switch takes effect without a restart: deciding it once at
    start-up, before the overrides load, made the switch inert (the fault
    OPEN-ITEMS #34 describes for the mail switches; found 11-03-26).
    """
    if not settings.events_reminders:
        return "off"
    missing = [name for name, ok in (
        ("Events & Webinars (EVENTS_ENABLED) on this worker", settings.events_enabled),
        ("Gmail sync (GMAIL_SYNC)", settings.gmail_sync),
        ("the shared mailbox (OPS_MAILBOX)", bool(settings.ops_mailbox)),
        ("a live CRM (ESPO_DRY_RUN is on)", not settings.espo_dry_run),
    ) if not ok]
    return "blocked: " + ", ".join(missing) if missing else "on"


#: The worker's three mail jobs, as the log names them.
_MAIL_JOBS = {"gmail": "gmail sync", "inbound": "inbound mailbox poll",
              "digest": "daily email digest"}


def _mail_jobs(settings: Settings) -> frozenset[str]:
    """Which mail jobs are switched on, read fresh on every pass.

    Decided once at start-up, before the System Settings overrides load, an
    email switch turned on there never started anything, restart or not
    (OPEN-ITEMS #34), while the page showed it as on."""
    from comms.digest import digest_enabled

    if not (settings.gmail_sync and settings.database_url):
        return frozenset()
    on = {"gmail"}
    if settings.ops_mailbox and settings.ops_inbound_seconds > 0:
        on.add("inbound")
    if digest_enabled(settings):
        on.add("digest")
    return frozenset(on)


def _is_transient(exc: Exception) -> bool:
    """Retry network blips and CRM 5xx/408/429; treat 4xx (bad data) as permanent."""
    if isinstance(exc, (httpx.TransportError, httpx.TimeoutException)):
        return True
    if isinstance(exc, EspoTransportError):
        # EspoClient wraps transport failures (P0-3); always retryable.
        return True
    if isinstance(exc, EspoError):
        match = re.search(r"HTTP (\d{3})", str(exc))
        if match:
            code = int(match.group(1))
            return code >= 500 or code in (408, 429)
        return True  # an EspoError without a clear code — give it the benefit of the doubt
    return False  # unexpected exception types are not retried


def _backoff_seconds(attempt: int) -> int:
    return _BACKOFF[min(attempt, len(_BACKOFF)) - 1]


async def process_one(store: SubmissionStore, settings: Settings, claimed: Claimed) -> None:
    spec = SPECS_BY_SLUG.get(claimed.form_slug)
    if spec is None:
        await store.mark_failed(
            claimed.id, status=store_mod.STATUS_NEEDS_ATTENTION,
            error=f"unknown form '{claimed.form_slug}'",
        )
        return

    base = _client(settings)

    async def _save(progress: dict) -> None:
        await store.save_progress(claimed.id, progress)

    client = ResumableClient(base, claimed.progress, _save)

    submission = None
    try:
        # Validation runs INSIDE the classify-and-route net (P0-1): a payload
        # the current schema rejects (e.g. a form schema tightened after
        # capture) is a permanent failure routed to needs_attention — it must
        # never escape and kill the worker process.
        # Staff-supplied overrides (the held_company resolution) ride OVER
        # the captured payload; the payload itself is never rewritten.
        payload = {**claimed.payload, **(claimed.overrides or {})}
        submission = spec.submission_model.model_validate(payload)
        submission._received_at = claimed.received_at
        ids = await spec.orchestrator(submission, client)
    except HoldForReview as exc:
        # Not a failure: delivery stopped before any record was written, for
        # a staff decision — a company at a different web address
        # (prds/company-website-hold-plan.md) or a volunteer who already has
        # a mentor profile (VOLUNTEER_PROFILE_HOLD). The receipt explains it.
        await store.mark_failed(claimed.id, status=exc.status, error=str(exc))
        await receipts.touch_safe(base, store, claimed.id)
        log.info("%s %s (%s token=%s): %s",
                 exc.status, claimed.id, claimed.form_slug, claimed.submission_token, exc)
        return
    except Exception as exc:  # noqa: BLE001 — classify + route, never crash the loop
        attempt = (claimed.attempt_count or 0) + 1
        if _is_transient(exc) and attempt < settings.max_delivery_attempts:
            next_at = datetime.now(timezone.utc) + timedelta(seconds=_backoff_seconds(attempt))
            await store.mark_retry(
                claimed.id, attempt_count=attempt, next_attempt_at=next_at, error=str(exc)
            )
            log.warning(
                "retry %s (%s token=%s, attempt %s): %s",
                claimed.id, claimed.form_slug, claimed.submission_token, attempt, exc,
            )
        else:
            # Store the traceback tail alongside the message so a code bug
            # (e.g. KeyError) landing in needs_attention is diagnosable from
            # /ops, not just a four-character string.
            tail = traceback.format_exc()[-1000:]
            await store.mark_failed(
                claimed.id, status=store_mod.STATUS_NEEDS_ATTENTION,
                error=f"{str(exc)[:800]}\n--- traceback (tail) ---\n{tail}",
            )
            # The CRM receipt flips to Error with the full what-happened-and-
            # how-to-fix message (intake-receipt redesign 2026-07-27).
            await receipts.touch_safe(base, store, claimed.id)
            log.exception(
                "needs_attention %s (%s token=%s, attempt %s): %s",
                claimed.id, claimed.form_slug, claimed.submission_token, attempt, exc,
            )
        return

    # Record-creating forms (client-intake/volunteer/partner/sponsor) auto-close
    # on delivery — the downstream admin team owns them, /ops has no action.
    reason = autoclose_reason(claimed.form_slug)
    await store.mark_completed(claimed.id, ids, auto_close_reason=reason)
    # The CRM receipt reaches Completed (+ the Contact link). If the arrival-
    # time create never landed, this touch creates it (adopt-by-token first).
    await receipts.touch_safe(base, store, claimed.id)
    # A form's best-effort after-delivery step (client intake: the intake
    # survey email, BE24). Read the settings fresh: it is a /setup switch.
    from core.forms import run_after_delivery

    await run_after_delivery(spec, get_settings(), submission, ids, base)
    log.info(
        "delivered %s (%s token=%s) -> %s%s",
        claimed.id, claimed.form_slug, claimed.submission_token, ids,
        " [auto-closed: process completed]" if reason else "",
    )


async def run_once(
    store: SubmissionStore, settings: Settings,
    stop: Optional[asyncio.Event] = None,
) -> int:
    """Claim and deliver one batch. Returns how many were claimed.

    ``stop`` set mid-batch (SIGTERM during a deploy) finishes the CURRENT
    item and skips the rest — their leases were just taken, so the next
    worker reclaims them after lease expiry; stopping cleanly beats being
    SIGKILLed mid-CRM-write."""
    claimed = await store.claim_batch(
        settings.worker_batch_size, lease_seconds=settings.worker_lease_seconds
    )
    if claimed:
        log.info(
            "claimed %d: %s",
            len(claimed),
            "; ".join(
                f"{c.id} ({c.form_slug} token={c.submission_token})" for c in claimed
            ),
        )
    for i, item in enumerate(claimed):
        if stop is not None and stop.is_set() and i > 0:
            log.info(
                "stopping mid-batch (SIGTERM): %d of %d items delivered; the "
                "rest are reclaimed after their lease", i, len(claimed),
            )
            break
        await process_one(store, settings, item)
    return len(claimed)


async def run_cycle(
    store: SubmissionStore, settings: Settings,
    stop: Optional[asyncio.Event] = None,
) -> int:
    """One guarded delivery cycle — what the main loop actually runs.

    Two hardenings from the 2026-07-17 reliability review:

    - **P0-2**: with ``ASYNC_DELIVERY`` off (the documented rollback), the web
      tier delivers synchronously — the worker must NOT also claim the same
      ``pending`` rows or every submission is delivered twice. Flag off ⇒ no
      claiming (the monitoring/comms timers in ``main`` keep running).
    - **P0-1 (loop guard)**: no exception — store failure, claim error,
      anything ``process_one``'s own net misses — may kill the loop. Log it
      with the traceback and report an empty batch so the loop sleeps and
      tries again.
    """
    if not settings.async_delivery:
        return 0
    try:
        return await run_once(store, settings, stop)
    except Exception:  # noqa: BLE001 — nothing may crash the delivery loop
        log.exception("delivery cycle failed — continuing after the poll interval")
        return 0


async def _central_sweep(settings: Settings) -> datetime:
    """Central services, the central role (prds/central-services-plan.md
    CS13, detail 7): close a report its reporter has not answered 30 days
    after first seeing the question, and delete a closed report's screenshot
    90 days after it closed. Returns when the next sweep is due."""
    try:
        from central import triage as _triage
        from central.store import report_store as _report_store

        # Never ``store``: in ``main`` that name holds the submission store the
        # delivery loop claims from (v0.460.2; reusing it stopped every
        # delivery and heartbeat after the first sweep).
        reports_store = _report_store(settings)
        if reports_store is not None:
            swept = await _triage.sweep(reports_store)
            if any(swept.values()):
                log.info("central services sweep: %s", swept)
    except Exception as exc:  # noqa: BLE001 — never crashes the worker
        log.warning("central services sweep failed: %s", exc)
    return datetime.now(timezone.utc) + timedelta(seconds=600)


async def _resources_sweep(settings: Settings) -> None:
    """Resources (#158, task 4): check the uploads that wait, and delete what
    uploads left behind. Each file is checked in a process of its own."""
    try:
        from central.resources import files as _files
        from central.resources import service as _resources
        from central.resources.store import resource_store as _resource_store

        # Never ``store``: see _central_sweep.
        records = _resource_store(settings)
        if records is not None:
            swept = await _resources.check_uploads(records, _files.storage(settings), settings,
                                                   on=lambda: _resources_on(get_settings()))
            if any(swept.values()):
                log.info("resources upload check: %s", swept)
    except Exception as exc:  # noqa: BLE001 — never crashes the worker
        log.warning("resources upload check failed: %s: %s", type(exc).__name__, exc)


def _resources_on(settings: Settings) -> bool:
    return (settings.central_services and settings.central_resources
            and settings.resources_upload_check_seconds > 0)


def _start_resources_sweep(settings: Settings, task: Optional[asyncio.Task], due: datetime
                           ) -> tuple[Optional[asyncio.Task], datetime]:
    """Start the sweep when it is due and the last one has ended. A task of its
    own: a large video takes minutes, and delivery never waits for it."""
    now = datetime.now(timezone.utc)
    if not _resources_on(settings) or now < due or (task is not None and not task.done()):
        return task, due
    return (asyncio.create_task(_resources_sweep(settings)),
            now + timedelta(seconds=settings.resources_upload_check_seconds))


#: The hour a nightly pass was booked under, and when it is due.
Booked = Optional[tuple[int, datetime]]


def _start_resources_backup(settings: Settings, task: Optional[asyncio.Task], booked: Booked
                            ) -> tuple[Optional[asyncio.Task], Booked]:
    """Start the nightly copy of the resource files (#158, task 5) at its hour,
    in a task of its own, so delivery never waits for it. A change of the
    switch, the key or the hour counts at once."""
    from central.resources import backup as _backup

    if not _backup.switched_on(settings):
        return task, None
    now, hour = datetime.now(timezone.utc), settings.resources_backup_hour_utc
    coming = (hour, _next_local_hour(hour, "UTC", now, label="resources backup"))
    if booked is None or booked[0] != hour:
        return task, coming
    if now < booked[1] or (task is not None and not task.done()):
        return task, booked
    return (asyncio.create_task(_backup.nightly(
        settings, on=lambda: _backup.switched_on(get_settings()))), coming)


async def main() -> None:
    settings = get_settings()
    setup_logging(settings.log_level)
    from core.espo import arm_metadata_cache

    arm_metadata_cache()  # the worker is the other long-lived CRM reader
    store = store_mod.make_store(settings)
    if store is None:
        # No database configured (e.g. before Phase 1 is activated). Stay up but
        # idle rather than crash-loop, so the component can be deployed early.
        log.warning("worker idle: DATABASE_URL is not set")
        while True:
            await asyncio.sleep(60)

    # Graceful shutdown (Phase 6, reliability review 2026-07-17): every deploy
    # SIGTERMs the worker; finishing the in-flight item and stopping new
    # claims avoids rolling the duplicate-create dice on each push and the
    # up-to-15-minute lease delay on the killed row. (Schema note: tables come
    # from Alembic — the PRE_DEPLOY migrate job / `alembic upgrade head` —
    # never built at boot; see the create_app lifespan note.)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:  # non-unix (tests on odd platforms)
            pass

    log.info(
        "worker started (async_delivery=%s, dry_run=%s, batch=%s)",
        settings.async_delivery, settings.espo_dry_run, settings.worker_batch_size,
    )
    if not settings.async_delivery:
        log.warning(
            "ASYNC_DELIVERY is off — claim loop disabled; the web tier delivers "
            "synchronously (P0-2 double-delivery guard). Monitoring/comms timers "
            "keep running."
        )

    # Phase 3: alert + schema-drift checks run here on their own cadence.
    alert_state: dict = {}
    next_alert = datetime.now(timezone.utc)
    next_schema = datetime.now(timezone.utc)

    # Documents (DOC-MGMT): the nightly Drive-grant reconciliation (DOC-09) +
    # documentsFolderUrl re-check (DOC-08). Inert unless GDRIVE_DOCS is on and
    # the service-identity access model is active (docs.grants.grants_enabled).
    next_docs = datetime.now(timezone.utc)

    # Meeting transcripts: Meet transcript retrieval into CSession (plan
    # prds/meet-transcript-integration.md §4). Inert unless MEET_TRANSCRIPTS is
    # on; also feature-gated per cycle on the CRM's sessionTranscription field.
    next_transcripts = datetime.now(timezone.utc)

    # Analytics: warm the seeded system dashboard's cached metrics on a cadence
    # (prds/analytics-app-plan.md). Inert unless ANALYTICS_ENABLED + a store.
    next_analytics = datetime.now(timezone.utc)

    # Assignment-stamp reconciliation (stamp-drift layer 3, 2026-07-20):
    # nightly merge-only self-heal of mentor/co-mentor assignedUsers stamps on
    # engagement client records. Inert in dry-run / without an API key.
    next_stamps = datetime.now(timezone.utc)
    # A login's link to its Contact (User Administration U6/U7, phase 3a):
    # once a day, the first pass ten minutes after start.
    next_contact_link = datetime.now(timezone.utc) + timedelta(seconds=600)
    # Contact details (#136, CONTACT_DETAILS): the nightly check. Asked each
    # hour, first fifteen minutes after start; the pass itself runs only when
    # the last one is twenty hours old (core/contact_details_check.py), so a
    # restart does not repeat it. Its own task: a full pass reads every
    # contact and must not hold up delivery.
    next_contact_details = datetime.now(timezone.utc) + timedelta(seconds=900)
    contact_details_task: Optional[asyncio.Task] = None
    # Server Administration (prds/server-admin-plan.md): the silence alarm
    # each minute (SA2) and the hourly roll-up of readings (SA6).
    next_server_silence = datetime.now(timezone.utc)
    next_central = datetime.now(timezone.utc)
    # Central services, the central role (phase 4): the Needs information
    # clock and old screenshots, every ten minutes.
    next_central_sweep = datetime.now(timezone.utc) + timedelta(seconds=120)
    # Resources (#158): the check of new uploads, in a task of its own.
    next_resources = datetime.now(timezone.utc)
    resources_task: Optional[asyncio.Task] = None
    backup_task: Optional[asyncio.Task] = None
    backup_booked: Booked = None
    next_server_rollup = datetime.now(timezone.utc) + timedelta(seconds=300)
    next_server_cloud = datetime.now(timezone.utc) + timedelta(seconds=60)
    # The survey engine's retry pass, one cadence per survey purpose.
    next_survey_retry: dict[str, datetime] = {}
    survey_store = None
    # Business Evaluation's analysis pass (phase 3; EVALUATION_ANALYSIS_SECONDS).
    next_eval_analysis = datetime.now(timezone.utc)
    # The feedback sweep keeps when it LAST ran, not when it is next due, so a
    # shorter FEEDBACK_SWEEP_SECONDS set at /setup takes effect at once: a due
    # time booked under the old interval (an hour) would otherwise hold
    # (found on the Association 11-21-26).
    last_feedback_sweep: Optional[datetime] = None
    # The Ambassador Program's delivery retries (PRD § 4.1).
    next_ambassador = datetime.now(timezone.utc)

    # Intake-receipt reconciliation (Doug's 2026-07-27 redesign): converge
    # every row's CIntakeSubmission receipt — the guarantee behind "the CRM is
    # the single source of truth". Inert in dry-run (no real CRM to converge).
    next_receipts = datetime.now(timezone.utc)
    receipts_on = settings.receipt_reconcile_seconds > 0 and not settings.espo_dry_run
    if receipts_on:
        log.info(
            "intake-receipt reconciliation enabled (every %ss)",
            settings.receipt_reconcile_seconds,
        )

    # Inbound info@ poller (v0.110.0): captures new inbound threads on the
    # shared OPS_MAILBOX as held info-email submissions for /ops triage.
    # Inert unless GMAIL_SYNC + OPS_MAILBOX are set. Like the two below it, its
    # switch is read on every pass (_mail_jobs), so System Settings starts and
    # stops it without a restart (#34).
    next_inbound = datetime.now(timezone.utc)
    mail_on: frozenset[str] = frozenset()

    # Communications: Gmail conversation sync (+ optional AI summaries), on its
    # own timer. Inert unless GMAIL_SYNC is on and the pieces are configured.
    comms_store = None
    next_gmail = datetime.now(timezone.utc)

    # Daily email digest (§4.2.4): anchored to comms_digest_hour in
    # comms_digest_tz so it lands each morning. Seeded to the NEXT future
    # occurrence, so a worker restart past the hour doesn't re-fire today; a
    # digest switched on, or a changed hour, waits for the next one too.
    digest_sched = (settings.comms_digest_hour, settings.comms_digest_tz)
    next_digest = _next_digest_time(settings, datetime.now(timezone.utc))

    # Login integrity check (mentor login integrity plan § 4.2, step 4): once
    # a day at LOGIN_INTEGRITY_HOUR local time. The switch, the hour and the
    # timezone are read on every pass, so System Settings reaches the worker
    # without a restart; a changed hour reschedules.
    from integrity.run import next_run_time as _next_integrity

    integrity_sched = (settings.login_integrity_hour, settings.login_integrity_tz)
    next_integrity = _next_integrity(settings, datetime.now(timezone.utc), _next_local_hour)
    integrity_was_on = False

    # The nightly integration test (prds/integrations-tab-plan.md § 5, phase 5):
    # once a day at INTEGRATION_TEST_HOUR local time, while INTEGRATIONS_TAB is
    # on. It runs as a background task, so up to a few minutes of vendor calls
    # never hold up a delivery; one pass at a time. The hour and the time zone
    # are read on every pass, and a changed one reschedules.
    from integrations import nightly as _nightly
    from integrations.store import make_test_run_store as _make_test_runs

    nightly_sched = (settings.integration_test_hour, settings.integration_test_tz)
    next_nightly = _nightly.next_run_time(settings, datetime.now(timezone.utc), _next_local_hour)

    # The weekly Chapter News digest (prds/home-page-plan.md phase 7): the
    # day and hour are read on every pass, and a change reschedules; a
    # once-a-week record per member stops a restart sending twice.
    from news import digest as _news_digest

    news_sched = (settings.news_digest_weekday, settings.news_digest_hour)
    next_news = _news_digest.next_run(settings, datetime.now(timezone.utc))
    nightly_task: Optional[asyncio.Task] = None
    nightly_runs = _make_test_runs(settings)

    # Training-sandbox reset (a training sandbox only): empty the app's own
    # record tables so they match the CRM its server restored an hour earlier.
    # Refuses on any deployment whose CRM is not a training sandbox
    # (core.sandbox_reset.is_sandbox: crm-test, or a host on the fixed list in
    # the code), whatever the flag says. The start-up line: "enabled" when
    # armed; "NOT armed" with the reason when the switch is on and the guard
    # refuses (a warning), and when this is a sandbox with the switch off
    # (information). Silent only off a sandbox with the switch off.
    sandbox_on = False
    next_sandbox = _next_sandbox_reset(settings, datetime.now(timezone.utc))
    try:
        from core.sandbox_reset import guard as sandbox_guard
        from core.sandbox_reset import is_sandbox as _is_sandbox

        if settings.sandbox_nightly_reset:
            sandbox_guard(settings)
            sandbox_on = True
            log.info(
                "training-sandbox reset enabled (%02d:00 %s; next %s UTC)",
                settings.sandbox_reset_hour, settings.sandbox_reset_tz, next_sandbox,
            )
        elif _is_sandbox(settings):
            log.info("training-sandbox reset NOT armed: sandbox_nightly_reset is off "
                     "for this deployment")
    except Exception as exc:  # noqa: BLE001 — a refused guard must not boot-loop
        log.warning("training-sandbox reset NOT armed: %s", exc)

    # Events attendance (Phase 6a): pull the Zoom participant report for each
    # finished online event. Inert without Zoom, and bounded at both ends by the
    # grace / give-up windows so a webinar that was never held is not polled
    # forever.
    # Read on every pass, like the reminders below, so System Settings' Events
    # switch reaches the worker without a restart (11-04-26).
    next_attendance = datetime.now(timezone.utc)
    attendance_was_on = False

    # Event reminders (Phase 6b). The only time-driven follow-up; the other
    # four are staff-triggered. Inert without Gmail + the shared mailbox. The
    # switch is read on every pass (_reminder_state), so System Settings turns
    # it on and off without a restart; each change of state is logged once.
    next_reminder = datetime.now(timezone.utc)
    reminder_state = "off"

    # System Settings overrides. The worker is a separate container from web, so
    # it re-reads `app_setting` on its own timer — this is the lag between an
    # admin toggling a worker-side flag and the worker acting on it. Also the
    # review sweep for temporary overrides: reported, never auto-reverted
    # (ruling 5), because a flag flipping itself off unattended is its own
    # outage.
    from core.settings_store import make_settings_store, overdue_reviews
    from core.settings_store import refresh_into_config as _refresh_settings
    from core.settings_store import sweep_reverts as _sweep_reverts

    settings_store = make_settings_store(settings)
    next_settings = datetime.now(timezone.utc)
    next_review = datetime.now(timezone.utc) + timedelta(hours=1)
    if settings_store is not None and settings.settings_overrides:
        await _refresh_settings(settings_store, settings)
        log.info(
            "settings overrides enabled (refresh every %ss)",
            settings.setup_refresh_seconds,
        )

    # Mailing list sync (Phase C, plan § 11.5–11.8): the nightly audience push
    # and the hourly unsubscribe pull. Gated per cycle on the switch, so a
    # /setup flip is honoured within the settings refresh; inert in dry-run.
    # Failures are alerted once (re-authorisation weekly) through alert_state.
    next_mailing_push = datetime.now(timezone.utc)
    next_mailing_pull = datetime.now(timezone.utc)
    # Campaign Management: the postcard run (prds/prospect-marketing/build-plan.md
    # § 3.2). The CRM's campaign status is the queue — Signed off is picked up,
    # Running resumed. Gated per cycle on the switch; inert in dry-run and
    # without the application database that holds the campaign's link.
    next_campaign_run = datetime.now(timezone.utc)
    # The prospect Stale sweep (build plan § 1.2, § 6): nightly by default, its
    # first pass an interval after start so a restart never re-runs it at once.
    next_stale_sweep = datetime.now(timezone.utc) + timedelta(
        seconds=max(settings.prospect_stale_sweep_seconds, 0))
    # Lead enrichment's free pass (prds/lead-enrichment/build-plan-phase-1.md):
    # a batch of leads scored every ENRICHMENT_SWEEP_SECONDS.
    next_fit_sweep = datetime.now(timezone.utc)
    # The qualification ladder's sweep (prds/prospect-marketing/build-plan.md
    # § 7e.3): re-places the level of every lead edited since the last pass,
    # which is how an edit made in the CRM's own screens gets its level.
    next_level_sweep = datetime.now(timezone.utc)
    # Lead enrichment phase 2: the AI research queue (people start runs; the
    # worker researches two records at a time).
    next_research = datetime.now(timezone.utc)
    research_store = None
    # The import tool's preview (build plan § 7e.7, ruling 123): a queued batch
    # is planned here, never in a web request, which is cut off after a minute.
    next_import_plan = datetime.now(timezone.utc)
    # The ready-made lists (§ 7e.9, M8): re-created at start and every few
    # minutes if missing — the sandbox reset empties their table.
    next_ready_made = datetime.now(timezone.utc)
    ready_made_store = None
    next_send_report = datetime.now(timezone.utc)
    # Every list's stored counts (§ 7e.14, ruling 131): ten minutes after start,
    # then every CAMPAIGN_LIST_COUNT_SECONDS. Not an interval after start, which
    # a deploy a day would put off for ever.
    next_list_count = datetime.now(timezone.utc) + timedelta(seconds=600)
    # Partner and funder associations held by a person or lead whose company
    # now exists move to it (prds/partner-association-plan.md, decision 2):
    # fifteen minutes after start, then daily. Feature-detected per pass.
    next_partner_transfer = datetime.now(timezone.utc) + timedelta(seconds=900)

    while not stop.is_set():
        claimed = await run_cycle(store, settings, stop)

        now_cfg = datetime.now(timezone.utc)
        if settings_store is not None and now_cfg >= next_settings:
            try:
                # Backstop for the web process being down. A change that nobody
                # confirmed working undoes itself here too, and reverting BEFORE
                # the refresh means the restored value is installed in the same
                # pass. Idempotent, so both processes sweeping is safe.
                await _sweep_reverts(settings_store)
                await _refresh_settings(settings_store, get_settings())
            except Exception as exc:  # noqa: BLE001 — config refresh never crashes the worker
                log.warning("settings override refresh failed: %s", exc)
            settings = get_settings()
            next_settings = now_cfg + timedelta(
                seconds=max(5, settings.setup_refresh_seconds)
            )
        if settings.central_only_active:
            # The central system alone, with no CRM (phase 6, OPEN-ITEMS
            # #116 item 5): the heartbeat, the central sweep, the check of
            # new resources and their nightly copy (#158), and nothing below,
            # every job of which serves a chapter and most a CRM.
            try:
                from core.worker_switches import snapshot as switch_snapshot

                await store.heartbeat(switches=switch_snapshot(get_settings()))
            except Exception as exc:  # noqa: BLE001 — liveness must never crash the worker
                log.warning("heartbeat write failed: %s", exc)
            if datetime.now(timezone.utc) >= next_central_sweep:
                next_central_sweep = await _central_sweep(settings)
            resources_task, next_resources = _start_resources_sweep(settings, resources_task, next_resources)
            backup_task, backup_booked = _start_resources_backup(settings, backup_task, backup_booked)
            if not stop.is_set():
                try:
                    await asyncio.wait_for(stop.wait(), timeout=settings.worker_poll_seconds)
                except asyncio.TimeoutError:
                    pass
            continue
        mail_was, mail_on = mail_on, _mail_jobs(settings)
        if "gmail" in mail_on and comms_store is None:
            # The first time it is on in this process: at start, or when System
            # Settings switches it on later.
            try:
                from comms.store import make_comms_store

                comms_store = make_comms_store(settings)
                if settings.gmail_resync:
                    await comms_store.reset_all_sync_state()
                    log.warning("GMAIL_RESYNC: sync cursors cleared — the next pass "
                                "re-runs the initial backfill; unset the flag after")
            except Exception as exc:  # noqa: BLE001 — comms never crashes delivery
                log.warning("gmail sync could not start, trying again next pass: %s", exc)
                comms_store, mail_on = None, frozenset()
        if (settings.comms_digest_hour, settings.comms_digest_tz) != digest_sched or (
                "digest" in mail_on and "digest" not in mail_was):
            digest_sched = (settings.comms_digest_hour, settings.comms_digest_tz)
            next_digest = _next_digest_time(settings, now_cfg)
        for job in sorted(mail_on ^ mail_was):
            if job not in mail_on:
                log.info("%s switched off", _MAIL_JOBS[job])
            elif job == "gmail":
                log.info("gmail sync enabled (every %ss)", settings.gmail_sync_seconds)
            elif job == "inbound":
                log.info("inbound mailbox poll enabled (%s, every %ss)",
                         settings.ops_mailbox, settings.ops_inbound_seconds)
            else:
                log.info("daily email digest enabled (%02d:00 %s; next %s UTC)",
                         settings.comms_digest_hour, settings.comms_digest_tz, next_digest)
        attendance_on = (
            settings.events_enabled
            and settings.events_attendance_seconds > 0
            and not settings.espo_dry_run
        )
        if attendance_on != attendance_was_on:
            if attendance_on:
                log.info(
                    "events attendance pull enabled (every %ss, grace %smin, give up after %sh)",
                    settings.events_attendance_seconds,
                    settings.events_attendance_grace_minutes,
                    settings.events_attendance_give_up_hours,
                )
            attendance_was_on = attendance_on
        if attendance_on and now_cfg >= next_attendance:
            try:
                from events.attendance import run_attendance_cycle

                await run_attendance_cycle(settings)
            except Exception as exc:  # noqa: BLE001 — never crashes delivery
                log.warning("events attendance pull failed: %s", exc)
                await _integration_event(settings, "zoom", "attendance pull", exc)
            next_attendance = now_cfg + timedelta(
                seconds=settings.events_attendance_seconds
            )
        if settings.events_reminder_seconds > 0:
            state = _reminder_state(settings)
            if state != reminder_state:
                if state == "on":
                    log.info(
                        "event reminders enabled (every %ss, %sh before the event)",
                        settings.events_reminder_seconds, settings.events_reminder_lead_hours,
                    )
                elif state == "off":
                    log.info("event reminders switched off")
                else:
                    log.warning("event reminders are switched on but cannot send: %s",
                                state.removeprefix("blocked: "))
                reminder_state = state
            # A pass is due on the timer; while the switch is off the timer
            # stands still, so switching on runs the first pass at once.
            if state == "on" and now_cfg >= next_reminder:
                try:
                    from events.notify import run_reminder_cycle

                    await run_reminder_cycle(settings)
                except Exception as exc:  # noqa: BLE001 — never crashes delivery
                    log.warning("event reminder pass failed: %s", exc)
                    await _integration_event(settings, "google_workspace", "event reminders", exc)
                next_reminder = now_cfg + timedelta(seconds=settings.events_reminder_seconds)
        campaigns_on = (settings.campaigns_enabled and not settings.espo_dry_run
                        and settings.campaigns_run_seconds > 0 and settings.store_enabled)
        if campaigns_on and now_cfg >= next_campaign_run:
            try:
                from campaigns.postcard import run_campaign_cycle

                await run_campaign_cycle(settings, stop=stop)
            except Exception as exc:  # noqa: BLE001 — never crashes delivery
                log.warning("campaign run pass failed: %s", exc)
            if settings.campaigns_email:
                # Email campaigns: push each signed-off campaign's own list.
                try:
                    from campaigns.email import run_email_cycle

                    await run_email_cycle(settings)
                except Exception as exc:  # noqa: BLE001 — never crashes delivery
                    log.warning("email campaign pass failed: %s", exc)
                    await _integration_event(settings, "constant_contact", "email campaigns", exc)
            if settings.campaigns_sms:
                # Text-message campaigns ride the same timer (rulings 38, 39);
                # the cycle itself keeps to the texting hours.
                try:
                    from campaigns.sms import run_sms_cycle

                    await run_sms_cycle(settings, stop=stop)
                except Exception as exc:  # noqa: BLE001 — never crashes delivery
                    log.warning("text campaign pass failed: %s", exc)
                    await _integration_event(settings, "twilio", "text campaigns", exc)
            next_campaign_run = now_cfg + timedelta(seconds=settings.campaigns_run_seconds)
        stale_on = (settings.campaigns_enabled and not settings.espo_dry_run
                    and settings.prospect_stale_sweep_seconds > 0)
        if stale_on and now_cfg >= next_stale_sweep:
            try:
                from campaigns.stale import run_stale_sweep
                await run_stale_sweep(settings)
            except Exception as exc:  # noqa: BLE001 — never fatal
                log.warning("prospect stale sweep failed: %s", exc)
            next_stale_sweep = now_cfg + timedelta(seconds=settings.prospect_stale_sweep_seconds)
        level_on = (settings.campaigns_enabled and settings.lead_ladder and not settings.espo_dry_run
                    and settings.lead_level_sweep_seconds > 0)
        if level_on and now_cfg >= next_level_sweep:
            try:
                from campaigns.ladder import run_level_sweep
                await run_level_sweep(settings)
            except Exception as exc:  # noqa: BLE001 — never fatal
                log.warning("lead level sweep failed: %s", exc)
            next_level_sweep = now_cfg + timedelta(seconds=settings.lead_level_sweep_seconds)
        fit_on = (settings.enrichment_free_pass and not settings.espo_dry_run
                  and settings.enrichment_sweep_seconds > 0)
        if fit_on and now_cfg >= next_fit_sweep:
            try:
                from enrichment.sweep import run_fit_sweep
                await run_fit_sweep(settings)
            except Exception as exc:  # noqa: BLE001 — never fatal
                log.warning("lead fit sweep failed: %s", exc)
            next_fit_sweep = now_cfg + timedelta(seconds=settings.enrichment_sweep_seconds)
        research_on = (settings.enrichment_ai and not settings.espo_dry_run
                       and settings.store_enabled and settings.enrichment_ai_poll_seconds > 0)
        if research_on and now_cfg >= next_research:
            try:
                from enrichment.runs import run_research_cycle
                if research_store is None:
                    from enrichment.store import make_enrichment_store
                    research_store = make_enrichment_store(settings)
                if research_store is not None:
                    await run_research_cycle(settings, research_store)
            except Exception as exc:  # noqa: BLE001 — never fatal
                log.warning("ai research cycle failed: %s", exc)
                await _integration_event(settings, "anthropic", "AI research", exc)
            next_research = now_cfg + timedelta(seconds=settings.enrichment_ai_poll_seconds)
        import_plan_on = (settings.campaigns_enabled and settings.import_templates and not settings.espo_dry_run
                          and settings.store_enabled and settings.import_plan_poll_seconds > 0)
        if import_plan_on and now_cfg >= next_import_plan:
            try:
                from campaigns.imports import run_plan_cycle
                taken = await run_plan_cycle(settings)
            except Exception as exc:  # noqa: BLE001 — never fatal
                taken = 0
                log.warning("import plan cycle failed: %s", exc)
            # One queued preview after another without waiting a whole poll.
            next_import_plan = now_cfg if taken else now_cfg + timedelta(seconds=settings.import_plan_poll_seconds)
        if (settings.campaigns_enabled and settings.campaign_lists and settings.store_enabled
                and now_cfg >= next_ready_made):
            try:
                from campaigns import ready_made
                if ready_made_store is None:
                    from campaigns.store import make_campaign_store
                    ready_made_store = make_campaign_store(settings)
                if ready_made_store is not None:
                    await ready_made.ensure(ready_made_store)
            except Exception as exc:  # noqa: BLE001 — never fatal
                log.warning("ready-made lists not checked: %s", exc)
            next_ready_made = now_cfg + timedelta(seconds=300)
        # The Constant Contact send report (§ 7e.9, M9): one read a day by default.
        if (settings.campaigns_enabled and settings.campaign_send_report and settings.store_enabled
                and settings.campaign_send_report_seconds > 0 and now_cfg >= next_send_report):
            try:
                from campaigns import send_report
                if ready_made_store is None:
                    from campaigns.store import make_campaign_store
                    ready_made_store = make_campaign_store(settings)
                read = await send_report.run_report_cycle(settings, campaign_store=ready_made_store)
                if read:
                    log.info("send report pass: %d campaign(s) read", len(read))
            except Exception as exc:  # noqa: BLE001 — never fatal
                log.warning("send report pass failed: %s", exc)
                await _integration_event(settings, "constant_contact", "send report", exc)
            next_send_report = now_cfg + timedelta(seconds=settings.campaign_send_report_seconds)
        if (settings.campaigns_enabled and settings.campaign_lists and settings.store_enabled
                and not settings.espo_dry_run and settings.campaign_list_count_seconds > 0
                and now_cfg >= next_list_count):
            try:
                from campaigns import list_counts
                if ready_made_store is None:
                    from campaigns.store import make_campaign_store
                    ready_made_store = make_campaign_store(settings)
                counted = await list_counts.run_pass(settings, store=ready_made_store)
                log.info("list count pass: %d of %d list(s) counted in %ss%s", counted["counted"],
                         counted["lists"], counted["seconds"],
                         ("; not counted: " + ", ".join(counted["failed"])) if counted["failed"] else "")
            except Exception as exc:  # noqa: BLE001 — never fatal
                log.warning("list count pass failed: %s", exc)
            next_list_count = now_cfg + timedelta(seconds=settings.campaign_list_count_seconds)
        if not settings.espo_dry_run and now_cfg >= next_partner_transfer:
            try:
                from core.partner_links import run_nightly
                moved = await run_nightly(settings)
                if moved.get("checked"):
                    log.info("partner association transfer: %d checked, %d moved to a company, %d errors",
                             moved["checked"], moved["moved"], moved["errors"])
            except Exception as exc:  # noqa: BLE001 — never fatal
                log.warning("partner association transfer failed: %s", exc)
            next_partner_transfer = now_cfg + timedelta(seconds=86400)
        mailing_on = settings.mailing_sync and not settings.espo_dry_run
        if mailing_on and settings.mailing_push_seconds > 0 and now_cfg >= next_mailing_push:
            try:
                from core.mailing_sync import alerts_for, run_push

                if settings.campaign_list_sync:
                    # The standing list, then every list with its copy on, in
                    # one pass (build plan § 7e.9): the unsubscribes and the
                    # lead-code field are read once for all of them.
                    from campaigns.list_sync import run_pass

                    passed = await run_pass(settings)
                    result, per_list = passed.standing, passed.lists
                else:
                    result, per_list = await run_push(settings, apply=True), []
                log.info("mailing push: %s", (result.text or "").splitlines()[-1] if result.text else result.error)
                for key, text, cooldown in alerts_for(result, kind="push", settings=settings):
                    if monitoring._due(alert_state, key, now_cfg, cooldown):
                        await monitoring.send_alert(settings, text)
                for row, list_result in per_list:
                    log.info("mailing list %s: %s", row.get("id"),
                             "ok" if list_result.ok else list_result.error)
                    for key, text, cooldown in alerts_for(
                            list_result, kind=f"list_{row.get('id')}", settings=settings,
                            label=f"The Constant Contact copy of the list \"{row.get('name')}\""):
                        if monitoring._due(alert_state, key, now_cfg, cooldown):
                            await monitoring.send_alert(settings, text)
            except Exception as exc:  # noqa: BLE001 — never crashes delivery
                log.warning("mailing push failed: %s", exc)
                await _integration_event(settings, "constant_contact", "mailing push", exc)
            next_mailing_push = now_cfg + timedelta(seconds=settings.mailing_push_seconds)
        if mailing_on and settings.mailing_pull_seconds > 0 and now_cfg >= next_mailing_pull:
            try:
                from core.mailing_sync import alerts_for, run_pull

                result = await run_pull(settings, apply=True)
                for key, text, cooldown in alerts_for(result, kind="pull", settings=settings):
                    if monitoring._due(alert_state, key, now_cfg, cooldown):
                        await monitoring.send_alert(settings, text)
            except Exception as exc:  # noqa: BLE001
                log.warning("mailing pull failed: %s", exc)
                await _integration_event(settings, "constant_contact", "mailing pull", exc)
            next_mailing_pull = now_cfg + timedelta(seconds=settings.mailing_pull_seconds)
        if settings_store is not None and now_cfg >= next_review:
            try:
                overdue = await overdue_reviews(settings_store)
                if overdue:
                    log.warning(
                        "settings: %d temporary override(s) past review: %s "
                        "(nothing reverts automatically)",
                        len(overdue), ", ".join(o.key for o in overdue),
                    )
            except Exception as exc:  # noqa: BLE001
                log.debug("temporary-override review sweep failed: %s", exc)
            next_review = now_cfg + timedelta(hours=1)

        # Liveness heartbeat (P1-6): one upserted row per iteration; /healthz
        # reports its age so an external check can see a dead/wedged worker.
        try:
            # With the switches this process runs with, so System Settings can
            # say when the worker's differ from the web part's (plan § 8).
            from core.worker_switches import snapshot as switch_snapshot

            await store.heartbeat(switches=switch_snapshot(get_settings()))
        except Exception as exc:  # noqa: BLE001 — liveness must never crash the worker
            log.warning("heartbeat write failed: %s", exc)

        now = datetime.now(timezone.utc)
        if now >= next_alert:
            try:
                await monitoring.run_alert_check(store, settings, alert_state)
            except Exception as exc:  # noqa: BLE001 — monitoring never crashes the worker
                log.warning("alert check failed: %s", exc)
            next_alert = now + timedelta(seconds=settings.alert_check_seconds)
        if settings.schema_check_seconds > 0 and now >= next_schema:
            try:
                await monitoring.run_schema_drift_check(settings, alert_state)
            except Exception as exc:  # noqa: BLE001
                log.warning("schema-drift check failed: %s", exc)
                await _integration_event(settings, "espocrm", "schema-drift check", exc)
            next_schema = now + timedelta(seconds=settings.schema_check_seconds)
        if (
            settings.meet_transcripts or settings.fathom_transcripts
        ) and now >= next_transcripts:
            try:
                from sessions.transcripts import run_transcript_cycle

                await run_transcript_cycle(settings, _client(settings))
            except Exception as exc:  # noqa: BLE001 — never crashes delivery
                log.warning("transcript retrieval cycle failed: %s", exc)
                await _integration_event(settings, "fathom" if settings.fathom_transcripts else "google_workspace", "transcripts", exc)
            next_transcripts = now + timedelta(
                seconds=settings.meet_transcripts_poll_seconds
            )
        if "gmail" in mail_on and now >= next_gmail:
            try:
                await run_gmail_cycle(settings, comms_store)
            except Exception as exc:  # noqa: BLE001 — comms never crashes delivery
                log.warning("gmail sync cycle failed: %s", exc)
                await _integration_event(settings, "google_workspace", "Gmail sync", exc)
            next_gmail = now + timedelta(seconds=settings.gmail_sync_seconds)
        if receipts_on and now >= next_receipts:
            try:
                await receipts.run_receipt_sweep(
                    _client(settings), store, settings, alert_state
                )
            except Exception as exc:  # noqa: BLE001 — never crashes delivery
                log.warning("receipt reconciliation failed: %s", exc)
            next_receipts = now + timedelta(seconds=settings.receipt_reconcile_seconds)
        if "inbound" in mail_on and now >= next_inbound:
            try:
                from ops.inbound import run_inbound_cycle

                await run_inbound_cycle(settings, store)
            except Exception as exc:  # noqa: BLE001 — never crashes delivery
                log.warning("inbound mailbox poll failed: %s", exc)
                await _integration_event(settings, "google_workspace", "shared mailbox poll", exc)
            next_inbound = now + timedelta(seconds=settings.ops_inbound_seconds)
        if (
            settings.gdrive_docs
            and settings.gdrive_reconcile_seconds > 0
            and now >= next_docs
        ):
            try:
                from docs.reconcile import run_docs_reconciliation

                await run_docs_reconciliation(settings)
            except Exception as exc:  # noqa: BLE001 — never crashes delivery
                log.warning("docs grant reconciliation failed: %s", exc)
                await _integration_event(settings, "google_workspace", "Drive grants", exc)
            next_docs = now + timedelta(seconds=settings.gdrive_reconcile_seconds)
        if (
            settings.analytics_enabled
            and settings.analytics_refresh_seconds > 0
            and now >= next_analytics
        ):
            try:
                from analytics.refresh import refresh_system_metrics

                await refresh_system_metrics(settings)
            except Exception as exc:  # noqa: BLE001 — never crashes delivery
                log.warning("analytics metric refresh failed: %s", exc)
            next_analytics = now + timedelta(seconds=settings.analytics_refresh_seconds)
        if settings.assignment_reconcile_seconds > 0 and now >= next_stamps:
            try:
                from assignments.stamps import run_stamp_reconciliation

                await run_stamp_reconciliation(settings)
            except Exception as exc:  # noqa: BLE001 — never crashes delivery
                log.warning("assignment stamp reconciliation failed: %s", exc)
            next_stamps = now + timedelta(seconds=settings.assignment_reconcile_seconds)
        if settings.user_contact_link and now >= next_contact_link:
            try:
                from users.contact_link import run_nightly as _contact_link

                await _contact_link(settings)
            except Exception as exc:  # noqa: BLE001 — never crashes delivery
                log.warning("contact link pass failed: %s", exc)
            next_contact_link = now + timedelta(seconds=86400)
        if now >= next_contact_details:
            # The switch is read from this pass's settings; off, nothing runs.
            if settings.contact_details and (contact_details_task is None or contact_details_task.done()):
                from core.contact_details_check import run_nightly as _contact_details

                contact_details_task = asyncio.create_task(_contact_details(settings))
            next_contact_details = now + timedelta(seconds=3600)
        if settings.store_enabled:
            # The survey engine (ruling BE23): a submitted survey its purpose
            # refused at the time is handed on again, with backoff. Each purpose
            # has its own switch and interval; Business Evaluation's are
            # BUSINESS_EVALUATION and EVALUATION_RETRY_SECONDS.
            import evaluation.purpose  # noqa: F401 — registers Business Evaluation
            import feedback.purpose  # noqa: F401 — registers feedback surveys (BE29)
            from surveys import registry as _survey_registry
            from surveys.service import run_retry_cycle

            for purpose in _survey_registry.all_purposes():
                interval = int(getattr(settings, purpose.retry_seconds, 0) or 0)
                if not _survey_registry.is_on(purpose, settings) or interval <= 0 \
                        or now < next_survey_retry.get(purpose.key, now):
                    continue
                try:
                    if survey_store is None:
                        from surveys.store import SurveyStore

                        survey_store = SurveyStore(settings.database_url)
                    await run_retry_cycle(survey_store, purpose, _client(settings))
                except Exception as exc:  # noqa: BLE001 — never crashes delivery
                    log.warning("survey retry pass for %s failed: %s", purpose.key, exc)
                next_survey_retry[purpose.key] = now + timedelta(seconds=interval)
            # Business Evaluation's own pass, beside the engine's (phase 3): a
            # Submitted record gets its draft report through the Claude API.
            from evaluation import analysis as _eval_analysis

            if _eval_analysis.enabled(settings) and now >= next_eval_analysis:
                try:
                    import anthropic
                    from evaluation.purpose import surveys as _eval_surveys

                    # A draft report is a large write: the CRM took longer
                    # than the usual 20 seconds on crm-test 11-14-26, and a
                    # timed-out write means the area is analyzed (and paid
                    # for) again on the next pass.
                    _crm = EspoClient(settings.espo_base_url, settings.espo_api_key,
                                      max(settings.request_timeout_seconds, 60))
                    _claude = anthropic.AsyncAnthropic(
                        api_key=settings.anthropic_api_key, timeout=600.0, max_retries=2)
                    try:
                        await _eval_analysis.run_analysis_cycle(
                            settings, _crm, _claude, surveys=_eval_surveys() or {},
                            notify=_eval_analysis.make_notifier(settings, _crm))
                    finally:
                        await _claude.close()
                except Exception as exc:  # noqa: BLE001 — never crashes delivery
                    log.warning("evaluation analysis pass failed: %s", exc)
                next_eval_analysis = now + timedelta(
                    seconds=settings.evaluation_analysis_seconds)
            # Feedback surveys (phases 8 and 9, ruling BE30): the sweep finds the
            # automatic moments switched on and sends each once; it also
            # retries follow-up alerts that failed. Never fails the loop.
            if settings.feedback_surveys and settings.feedback_sweep_seconds > 0 \
                    and feedback_sweep_due(last_feedback_sweep, now,
                                           settings.feedback_sweep_seconds):
                try:
                    from feedback import runtime as _fb_runtime
                    from feedback.moments import run_sweep as _fb_sweep
                    from feedback.purpose import surveys as _fb_surveys

                    await _fb_sweep(settings, _client(settings),
                                    _fb_runtime.feedback_store(settings),
                                    _fb_runtime.survey_store(settings), _fb_surveys() or {})
                except Exception as exc:  # noqa: BLE001 — never crashes delivery
                    log.warning("feedback sweep failed: %s", exc)
                last_feedback_sweep = now
        # The Ambassador Program: reports the web could not record at once
        # are recorded here, with backoff. Never fails the loop.
        if settings.ambassador_program and settings.store_enabled \
                and settings.ambassador_delivery_seconds > 0 and now >= next_ambassador \
                and not settings.espo_dry_run and settings.espo_api_key:
            try:
                from ambassador.runner import run_cycle as _amb_cycle
                from ambassador.store import report_store as _amb_store

                await _amb_cycle(settings, _amb_store(settings), _client(settings))
            except Exception as exc:  # noqa: BLE001 — never crashes delivery
                log.warning("ambassador delivery pass failed: %s", exc)
            next_ambassador = now + timedelta(seconds=settings.ambassador_delivery_seconds)
        if sandbox_on and now >= next_sandbox:
            # Skips, and logs, while the hold is in force or cannot be read
            # (topic 142, ruling AB4); either way the next try is tomorrow's.
            await _sandbox_reset_pass(store, settings_store)
            next_sandbox = _next_sandbox_reset(settings, datetime.now(timezone.utc))
        if "digest" in mail_on and now >= next_digest:
            try:
                from comms.digest import run_digest_cycle

                await run_digest_cycle(settings, _client(settings), comms_store)
            except Exception as exc:  # noqa: BLE001 — never crashes delivery
                log.warning("daily digest cycle failed: %s", exc)
                await _integration_event(settings, "google_workspace", "daily digest", exc)
            next_digest = _next_digest_time(settings, datetime.now(timezone.utc))

        if (settings.login_integrity_hour, settings.login_integrity_tz) != integrity_sched:
            integrity_sched = (settings.login_integrity_hour, settings.login_integrity_tz)
            next_integrity = _next_integrity(settings, datetime.now(timezone.utc),
                                             _next_local_hour)
        integrity_on = bool(settings.login_integrity_check) and not settings.espo_dry_run
        if integrity_on != integrity_was_on:
            # Switched on: wait for the next scheduled hour rather than run at
            # once (on the sandbox, "at once" may be inside the restore window).
            next_integrity = _next_integrity(settings, datetime.now(timezone.utc),
                                             _next_local_hour)
            log.info("login integrity check %s (next %s UTC)",
                     "enabled" if integrity_on else "disabled", next_integrity)
            integrity_was_on = integrity_on
        if integrity_on and now >= next_integrity:
            try:
                from integrity.run import run_integrity_check
                from integrity.store import get_store as _integrity_store

                await run_integrity_check(settings, _client(settings), _integrity_store(settings))
            except Exception as exc:  # noqa: BLE001 — never crashes delivery
                log.warning("login integrity check failed: %s", exc)
            next_integrity = _next_integrity(settings, datetime.now(timezone.utc),
                                             _next_local_hour)

        if settings.server_admin and now >= next_server_silence:
            try:
                from servers import service as _servers
                from servers.store import server_store as _server_store

                _sstore = _server_store(settings)
                if _sstore is not None:
                    async def _server_alert(text: str) -> None:
                        await monitoring.send_alert(settings, text)

                    await _servers.silence_check(_sstore, settings.server_silence_minutes,
                                                 _server_alert)
                    if now >= next_server_cloud:
                        from servers import cloud as _server_cloud

                        try:
                            counts = await _server_cloud.poll(_sstore, settings)
                            log.info("server administration: DigitalOcean read %s", counts)
                        except Exception as exc:  # noqa: BLE001
                            log.warning("server administration: DigitalOcean read failed: %s", exc)
                        next_server_cloud = datetime.now(timezone.utc) + timedelta(
                            seconds=_server_cloud.POLL_SECONDS)
                    from core.digitalocean import DigitalOceanClient as _DOClient
                    from servers import actions as _server_actions

                    _snap = (settings.do_snapshot_token or "").strip()
                    await _server_actions.advance(_sstore, _DOClient(_snap) if _snap else None,
                                                  _server_alert)
                    await _servers.alert_check(_sstore, _servers.Limits(settings),
                                               _servers.agent_version(), _server_alert,
                                               cloud=await _sstore.cloud())
                    if now >= next_server_rollup:
                        hours = await _servers.roll_up(_sstore)
                        log.info("server administration: %s hourly rows written", hours)
                        next_server_rollup = datetime.now(timezone.utc) + timedelta(hours=1)
            except Exception as exc:  # noqa: BLE001 — never crashes delivery
                log.warning("server administration check failed: %s", exc)
            next_server_silence = datetime.now(timezone.utc) + timedelta(seconds=60)

        # Central services, the chapter's side (prds/central-services-plan.md
        # CS5): send a waiting enrollment code, then check in every few
        # minutes (reporting/service.py decides when). Both connections where
        # the second is on (CENTRAL_MODES), each on its own. Read per pass.
        if settings.central_reporting and now >= next_central:
            try:
                from reporting import service as _reporting

                await _reporting.run_all(settings, settings_store)
            except Exception as exc:  # noqa: BLE001 — never crashes delivery
                log.warning("central services connection failed: %s", exc)
            # Phase 3 (CS20): send the reports that wait, then raise the
            # alert once for any stuck past the limit.
            try:
                from reporting import delivery as _report_delivery
                from reporting.store import queue_store as _queue_store

                await _report_delivery.deliver_all(settings, _queue_store(settings))
                await _report_delivery.alert_stuck(settings, _queue_store(settings))
            except Exception as exc:  # noqa: BLE001 — never crashes delivery
                log.warning("central services report delivery failed: %s", exc)
            next_central = datetime.now(timezone.utc) + timedelta(seconds=60)

        # Central services, the central role (prds/central-services-plan.md
        # CS13, detail 7): close a report its reporter has not answered 30
        # days after first seeing the question, and delete a closed report's
        # screenshot 90 days after it closed. Read per pass.
        if settings.central_services and now >= next_central_sweep:
            next_central_sweep = await _central_sweep(settings)
        resources_task, next_resources = _start_resources_sweep(settings, resources_task, next_resources)
        backup_task, backup_booked = _start_resources_backup(settings, backup_task, backup_booked)

        if (settings.news_digest_weekday, settings.news_digest_hour) != news_sched:
            news_sched = (settings.news_digest_weekday, settings.news_digest_hour)
            next_news = _news_digest.next_run(settings, datetime.now(timezone.utc))
        if now >= next_news:
            if _news_digest.enabled(settings) and not settings.espo_dry_run:
                try:
                    from news.service import key_client as _news_client

                    await _news_digest.run_weekly(settings, _news_client(settings), store)
                except Exception as exc:  # noqa: BLE001 — never crashes delivery
                    log.warning("news digest failed: %s", exc)
            next_news = _news_digest.next_run(
                settings, datetime.now(timezone.utc) + timedelta(hours=_news_digest.CATCH_UP_HOURS + 1))

        if (settings.integration_test_hour, settings.integration_test_tz) != nightly_sched:
            nightly_sched = (settings.integration_test_hour, settings.integration_test_tz)
            next_nightly = _nightly.next_run_time(settings, datetime.now(timezone.utc),
                                                  _next_local_hour)
        if now >= next_nightly:
            if settings.integrations_tab and (nightly_task is None or nightly_task.done()):
                nightly_task = asyncio.create_task(_nightly.run_nightly(settings, nightly_runs))
            next_nightly = _nightly.next_run_time(settings, datetime.now(timezone.utc),
                                                  _next_local_hour)

        if claimed == 0 and not stop.is_set():
            # Sleep until the poll interval elapses OR SIGTERM arrives, so a
            # deploy never waits out a sleep.
            try:
                await asyncio.wait_for(stop.wait(), timeout=settings.worker_poll_seconds)
            except asyncio.TimeoutError:
                pass

    # The file being checked is handed back, and the next worker goes on; a copy
    # cut off is not kept by the store, and the next night sends it again.
    busy = [t for t in (resources_task, backup_task) if t is not None and not t.done()]
    for t in busy:
        t.cancel()
    if busy:
        await asyncio.wait(busy, timeout=10)
    log.info("worker stopped cleanly (SIGTERM/SIGINT) — no in-flight delivery")


async def run_gmail_cycle(settings: Settings, comms_store) -> None:
    """One Communications cycle: sync every manager mailbox, then the optional
    summary pass. Credentials resolve like the mailbox check does — the in-app
    Email-Setup config first, else the GOOGLE_* env vars."""
    from comms.summarize import run_summary_pass
    from comms.sync import run_gmail_sync
    from core.app_config import make_app_config_store
    from core.gmail import resolve_gmail_service_account

    google_cfg = None
    cfg_store = make_app_config_store(settings)
    if cfg_store is not None:
        try:
            google_cfg = await cfg_store.get_google_config()
        finally:
            await cfg_store.dispose()
    sa_info = resolve_gmail_service_account(settings, google_cfg)
    if sa_info is None:
        log.warning("gmail sync: no Google service-account credentials configured")
        return
    espo = _client(settings)
    await run_gmail_sync(settings, comms_store, espo, sa_info)
    # The store keeps what a failing pass is waiting for (#163).
    await run_summary_pass(settings, espo, make_app_config_store(settings))


async def _run() -> None:
    """``main`` plus what it must not forget on the way out: the CRM client's
    shared connection pool (core/espo.shared_http) and the stores' shared
    database pool (core/store.shared_engine)."""
    from core.espo import close_shared_http
    from core.store import dispose_shared_engines

    try:
        await main()
    finally:
        await close_shared_http()
        await dispose_shared_engines()
        # The read-only pool to the CRM's own database (core/crm_db, #141).
        from core import crm_db

        await crm_db.dispose()


if __name__ == "__main__":
    asyncio.run(_run())
