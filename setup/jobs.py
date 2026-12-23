"""Operations jobs — the maintenance work that used to need a container console.

Ruling 7: **a mutating job is dry-run first, then apply that exact plan.** This
is the house script convention (``--write`` / ``--apply``) rendered as a UI, and
it is enforced mechanically:

1. the dry-run runs and its output is stored with a **fingerprint**;
2. the apply call names that dry-run. Before changing anything it re-derives the
   plan and compares fingerprints. If the world moved underneath — someone else
   ran a repair, the CRM changed — the apply is **refused** and you review the
   new plan instead. Same stale-write discipline as the assign path.

A job that has no dry-run mode is registered but **not runnable**, and says so.
That is deliberate: several existing maintenance routines mutate immediately and
would need a plan-producing pass written before they belong on this page. A
button that quietly skipped the review step would defeat the ruling.

Jobs run as background tasks in the web process and write their status to
``app_job``, so results survive a page reload and every admin sees the same run
(the receipt sweep's manual trigger in Submission Admin already works this way).
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import io
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Optional

from sqlalchemy import Column, DateTime, Index, String, Table, Text, desc, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from core.config import Settings
from core.store import shared_engine, metadata

log = logging.getLogger("cbm_intake.setup.jobs")

app_job = Table(
    "app_job",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("job_key", String(64), nullable=False),
    Column("mode", String(16), nullable=False),
    Column("status", String(16), nullable=False),
    Column("plan_fingerprint", String(64)),
    Column("plan_of", String(36)),
    Column("output", Text),
    Column("error", Text),
    Column("reason", Text),
    Column("actor", String(128)),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("finished_at", DateTime(timezone=True)),
    Index("ix_app_job_started_at", "started_at"),
)

MODE_DRY_RUN = "dry_run"
MODE_APPLY = "apply"
STATUS_RUNNING = "running"
STATUS_DONE = "done"
STATUS_FAILED = "failed"
STATUS_REFUSED = "refused"

Runner = Callable[[Settings], Awaitable[str]]


@dataclass(frozen=True)
class JobSpec:
    key: str
    name: str
    description: str
    mutating: bool
    dry_run: Optional[Runner] = None
    apply: Optional[Runner] = None
    unavailable_reason: str = ""

    @property
    def runnable(self) -> bool:
        """A mutating job needs BOTH halves; a read-only job needs one."""
        if self.unavailable_reason:
            return False
        return bool(self.apply if not self.mutating else (self.dry_run and self.apply))


async def _capture(fn: Callable[..., Awaitable[Any]], *args, **kwargs) -> str:
    """Run a print-based routine and capture what it printed.

    Several maintenance routines here are scripts whose report IS their stdout.
    Capturing it keeps one implementation for the CLI and the page rather than
    forking the logic.
    """
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        result = await fn(*args, **kwargs)
    text = buf.getvalue().strip()
    if not text:
        text = f"(no output) result={result!r}"
    return text


# --- job implementations ----------------------------------------------------

async def _stamp_audit_dry(settings: Settings) -> str:
    from scripts.audit_assignment_stamps import run

    return await _capture(run, False, False)


async def _stamp_audit_apply(settings: Settings) -> str:
    from scripts.audit_assignment_stamps import run

    return await _capture(run, True, False)


async def _attachment_cleanup_dry(settings: Settings) -> str:
    from scripts.cleanup_excluded_attachments import run

    return await _capture(run, False, settings)


async def _attachment_cleanup_apply(settings: Settings) -> str:
    from scripts.cleanup_excluded_attachments import run

    return await _capture(run, True, settings)


async def _analytics_refresh(settings: Settings) -> str:
    from analytics.refresh import refresh_system_metrics

    result = await refresh_system_metrics(settings)
    return f"Analytics metric cache refreshed. {result!r}"


async def _schema_drift(settings: Settings) -> str:
    from core import monitoring

    state: dict[str, Any] = {}
    await monitoring.run_schema_drift_check(settings, state)
    return "Schema-drift check complete. " + (
        "Drift reported — see the alert channel." if state else "No drift detected."
    )


async def _mailing_push_dry(settings: Settings) -> str:
    from core.mailing_sync import run_push

    result = await run_push(settings, apply=False)
    if not result.ok:
        raise RuntimeError(result.text)
    return result.text


async def _mailing_push_apply(settings: Settings) -> str:
    from core.mailing_sync import run_push

    result = await run_push(settings, apply=True)
    if not result.ok:
        raise RuntimeError(result.text)
    return result.text


async def _mailing_pull_dry(settings: Settings) -> str:
    from core.mailing_sync import run_pull

    result = await run_pull(settings, apply=False)
    if not result.ok and not result.summary:
        raise RuntimeError(result.text)
    return result.text


async def _mailing_pull_apply(settings: Settings) -> str:
    from core.mailing_sync import run_pull

    result = await run_pull(settings, apply=True)
    if not result.ok and not result.summary:
        raise RuntimeError(result.text)
    return result.text


async def _prospect_stale_dry(settings: Settings) -> str:
    from campaigns.stale import job_dry_run

    return await job_dry_run(settings)


async def _prospect_stale_apply(settings: Settings) -> str:
    from campaigns.stale import job_apply

    return await job_apply(settings)


async def _lead_level_dry(settings: Settings) -> str:
    from campaigns.ladder import job_dry_run

    return await job_dry_run(settings)


async def _lead_level_apply(settings: Settings) -> str:
    from campaigns.ladder import job_apply

    return await job_apply(settings)


async def _lead_fit_dry(settings: Settings) -> str:
    from enrichment.sweep import job_dry_run

    return await job_dry_run(settings)


async def _lead_fit_apply(settings: Settings) -> str:
    from enrichment.sweep import job_apply

    return await job_apply(settings)


async def _sandbox_links_dry(settings: Settings) -> str:
    from campaigns.sandbox_demo import job_dry_run

    return await job_dry_run(settings)


async def _sandbox_links_apply(settings: Settings) -> str:
    from campaigns.sandbox_demo import job_apply

    return await job_apply(settings)


async def _partner_assoc_dry(settings: Settings) -> str:
    from core.partner_links import job_dry_run

    return await job_dry_run(settings)


async def _partner_assoc_apply(settings: Settings) -> str:
    from core.partner_links import job_apply

    return await job_apply(settings)


async def _contact_details_dry(settings: Settings) -> str:
    from core.contact_details_check import job_dry_run

    return await job_dry_run(settings)


async def _contact_details_apply(settings: Settings) -> str:
    from core.contact_details_check import job_apply

    return await job_apply(settings)


async def _contact_dates_dry(settings: Settings) -> str:
    from comms.contact_dates import job_dry_run

    return await job_dry_run(settings)


async def _contact_dates_apply(settings: Settings) -> str:
    from comms.contact_dates import job_apply

    return await job_apply(settings)


async def _manager_reminders(settings: Settings) -> str:
    from comms.contact_dates import _job_client
    from portal import managed_contacts, reminder_rules

    return await managed_contacts.first_day_count(
        _job_client(settings), dict(reminder_rules.current(settings).contact))


JOBS: tuple[JobSpec, ...] = (
    JobSpec(
        key="contact_dates",
        name="Bring last contact dates up to date",
        description=(
            "For email already stored: finds the newest email each client's, "
            "partner's or funder's own mentor or manager sent to one of its "
            "contacts, and lists the records whose last contact date is on an "
            "earlier day, how far each would move, and how many reminders that "
            "would clear. Applying moves exactly those dates, forward only. It "
            "can be stopped and run again. The report lists every record's old "
            "and new date, so a move can be undone."
        ),
        mutating=True,
        dry_run=_contact_dates_dry,
        apply=_contact_dates_apply,
    ),
    JobSpec(
        key="contact_details_check",
        name="Check contact details now",
        description=(
            "Compares every contact's emails, phones, postal address and companies "
            "in the CRM, and the contacts of every partner, funder and client "
            "engagement, with the dated history kept for them. Lists, contact by "
            "contact, what it would start, end and re-mark. Applying does exactly "
            "that: a value found in the CRM with no current entry starts one today, "
            "a current entry whose value has left the CRM is ended today, and the "
            "primary marks follow the CRM. No contact is ever changed, and nothing "
            "is deleted. The worker runs the same check every night while Contact "
            "details is on."
        ),
        mutating=True,
        dry_run=_contact_details_dry,
        apply=_contact_details_apply,
    ),
    JobSpec(
        key="partner_associations",
        name="Partner and funder associations",
        description=(
            "Lists the partner and funder associations the records already imply: "
            "a lead's referring partner, an engagement's referring partners, and "
            "everyone who attended an event that has partners or funders. Applying "
            "writes each once (one already there is left), then moves any held by "
            "a person or lead to their company. Safe to run again. The worker "
            "moves new ones to a company every night."
        ),
        mutating=True,
        dry_run=_partner_assoc_dry,
        apply=_partner_assoc_apply,
    ),
    JobSpec(
        key="sandbox_demo_links",
        name="Sandbox demo campaign links",
        description=(
            "Training sandbox only. Lists the fixed demo links (the September "
            "postcard's landing page, the social and email campaigns' links) the "
            "application database is missing. Applying creates them with their "
            "fixed codes, and the import tool's demo template when it is "
            "missing. The nightly reset does the same straight after it "
            "empties the links table; run this after seeding, so you need not "
            "wait for the night. Refused on any CRM but crm-test, unless this "
            "deployment names a Sandbox address domain (it holds invented "
            "training data too)."
        ),
        mutating=True,
        dry_run=_sandbox_links_dry,
        apply=_sandbox_links_apply,
    ),
    JobSpec(
        key="prospect_stale",
        name="Prospect Stale sweep",
        description=(
            "Lists the prospect records at Unverified or Qualified with no touch "
            "for 'Prospect stale after' days and no planned touch. Applying moves "
            "each to the Stale side exit — never deleted, never over another side "
            "exit. The worker runs the same sweep nightly while Campaign "
            "Management is on."
        ),
        mutating=True,
        dry_run=_prospect_stale_dry,
        apply=_prospect_stale_apply,
    ),
    JobSpec(
        key="lead_level",
        name="Lead levels",
        description=(
            "Lists the leads edited in the last day whose qualification level the "
            "ladder would place differently — Identified, Contactable or Referred "
            "inside Qualified, or cleared when the lead is no longer Qualified. "
            "Applying writes exactly those levels; a level set by hand moves only "
            "when a new fact allows it, and never backwards. The worker does the "
            "same every 'Lead level sweep' seconds while the ladder is on."
        ),
        mutating=True,
        dry_run=_lead_level_dry,
        apply=_lead_level_apply,
    ),
    JobSpec(
        key="lead_fit",
        name="Lead fit scores",
        description=(
            "Counts the open leads that have no fit score under the current rules "
            "and shows how the first 50 would score (without the web check). "
            "Applying scores every one of them now, with the web check if 'Lead web "
            "checks' is on. Writes only the fit fields, and a verified website into "
            "an empty website field; a lead's status is never changed. The worker "
            "does the same a batch at a time while 'Lead fit scores' is on."
        ),
        mutating=True,
        dry_run=_lead_fit_dry,
        apply=_lead_fit_apply,
    ),
    JobSpec(
        key="mailing_push",
        name="Mailing list push",
        description=(
            "Compares the CRM's opted-in contacts with the mailing service's list and "
            "shows who would be added and who removed (removed from the list, never "
            "deleted from the account; anyone unsubscribed there is never re-added). "
            "Applying makes the list match. This is the same pass the worker runs "
            "nightly once Mailing list sync is on — read it here first."
        ),
        mutating=True,
        dry_run=_mailing_push_dry,
        apply=_mailing_push_apply,
    ),
    JobSpec(
        key="mailing_pull",
        name="Mailing list unsubscribe pull",
        description=(
            "Reads who unsubscribed at the mailing service since the last pass and "
            "shows which CRM contacts would be marked opted out. Applying writes the "
            "opt-out (advance-only) and moves the cursor. The worker runs this hourly "
            "once Mailing list sync is on."
        ),
        mutating=True,
        dry_run=_mailing_pull_dry,
        apply=_mailing_pull_apply,
    ),
    JobSpec(
        key="stamp_audit",
        name="Assignment-stamp audit and heal",
        description=(
            "Walks every assigned engagement, derives who should be able to see it "
            "from the CRM's own links, and reports the records missing that stamp. "
            "Applying merges the missing users in — merge-only, never removing."
        ),
        mutating=True,
        dry_run=_stamp_audit_dry,
        apply=_stamp_audit_apply,
    ),
    JobSpec(
        key="attachment_cleanup",
        name="Clean up excluded email attachments",
        description=(
            "Finds the documents that inbound mail filed automatically but whose "
            "file type is now on the never-file list — calendar invites and the "
            "like. Applying ARCHIVES them: each file moves to its record folder's "
            "_Archived subfolder and leaves the Documents list. Nothing is "
            "deleted, files a person uploaded are never touched, and any of them "
            "can be restored from the record."
        ),
        mutating=True,
        dry_run=_attachment_cleanup_dry,
        apply=_attachment_cleanup_apply,
    ),
    JobSpec(
        key="manager_reminders",
        name="Count partner and funder contact reminders",
        description=(
            "Counts how many Partner contact and Funder contact reminders each manager "
            "would have on their home page today, under the rules on the Reminders tab. "
            "Read it before switching the two types on. It changes nothing, and shows "
            "numbers only, never a name."
        ),
        mutating=False,
        apply=_manager_reminders,
    ),
    JobSpec(
        key="analytics_refresh",
        name="Refresh the analytics cache",
        description=(
            "Recomputes the cached system metrics. Touches only the app's own cache "
            "table, so it is safe to run at any time."
        ),
        mutating=False,
        apply=_analytics_refresh,
    ),
    JobSpec(
        key="schema_drift",
        name="CRM schema-drift check",
        description=(
            "Compares the live CRM against the app's schema contract. Read-only; "
            "reports through the normal alert channel."
        ),
        mutating=False,
        apply=_schema_drift,
    ),
    JobSpec(
        key="receipt_sweep",
        name="Intake-receipt reconciliation",
        description=(
            "Compares every stored submission against its CIntakeSubmission receipt "
            "and creates or updates receipts to match."
        ),
        mutating=True,
        unavailable_reason=(
            "This routine writes to the CRM as it goes and has no plan-producing "
            "pass, so it cannot honour dry-run-then-apply yet. Run it from "
            "Submission Admin's manual trigger, or add a dry-run mode first."
        ),
    ),
    JobSpec(
        key="docs_reconcile",
        name="Drive grant reconciliation",
        description=(
            "Re-derives every Drive folder grant from the CRM and corrects drift in "
            "both directions."
        ),
        mutating=True,
        unavailable_reason=(
            "Applies grant changes as it goes with no reviewable plan. Needs a "
            "dry-run mode before it belongs on this page."
        ),
    ),
)

BY_KEY = {j.key: j for j in JOBS}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()


class JobStore:
    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def _write(self, values: dict[str, Any]) -> None:
        stmt = (
            pg_insert(app_job)
            .values(**values)
            .on_conflict_do_update(
                index_elements=["id"],
                set_={k: v for k, v in values.items() if k != "id"},
            )
        )
        async with self._engine.begin() as conn:
            await conn.execute(stmt)

    async def get(self, job_id: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            row = (
                await conn.execute(select(app_job).where(app_job.c.id == job_id))
            ).mappings().first()
        return dict(row) if row else None

    async def recent(self, limit: int = 25) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            rows = (
                await conn.execute(
                    select(app_job).order_by(desc(app_job.c.started_at)).limit(limit)
                )
            ).mappings().all()
        return [dict(r) for r in rows]

    async def start(
        self, spec: JobSpec, mode: str, *, actor: str, reason: str, plan_of: str = ""
    ) -> str:
        job_id = str(uuid.uuid4())
        await self._write({
            "id": job_id,
            "job_key": spec.key,
            "mode": mode,
            "status": STATUS_RUNNING,
            "plan_fingerprint": None,
            "plan_of": plan_of or None,
            "output": None,
            "error": None,
            "reason": reason or None,
            "actor": actor or None,
            "started_at": _now(),
            "finished_at": None,
        })
        return job_id

    async def finish(
        self,
        job_id: str,
        spec: JobSpec,
        mode: str,
        *,
        status: str,
        output: str = "",
        error: str = "",
        plan_fingerprint: str = "",
        actor: str = "",
        reason: str = "",
        plan_of: str = "",
    ) -> None:
        await self._write({
            "id": job_id,
            "job_key": spec.key,
            "mode": mode,
            "status": status,
            "plan_fingerprint": plan_fingerprint or None,
            "plan_of": plan_of or None,
            "output": output or None,
            "error": error or None,
            "reason": reason or None,
            "actor": actor or None,
            "started_at": _now(),
            "finished_at": _now(),
        })

    async def dispose(self) -> None:
        await self._engine.dispose()


def make_job_store(settings: Settings) -> Optional[JobStore]:
    if not settings.database_url:
        return None
    return JobStore(settings.database_url)


async def run_dry_run(
    store: JobStore, spec: JobSpec, settings: Settings, *, actor: str, reason: str
) -> dict[str, Any]:
    """Produce the plan. Never changes anything."""
    runner = spec.dry_run or spec.apply
    if runner is None:
        raise ValueError(f"{spec.key} has nothing to run")
    job_id = await store.start(spec, MODE_DRY_RUN, actor=actor, reason=reason)
    try:
        output = await runner(settings)
    except Exception as exc:  # noqa: BLE001 — surfaced on the row, never a 500
        log.warning("job %s dry-run failed: %s", spec.key, exc)
        await store.finish(
            job_id, spec, MODE_DRY_RUN, status=STATUS_FAILED, error=str(exc),
            actor=actor, reason=reason,
        )
        return {"id": job_id, "status": STATUS_FAILED, "error": str(exc)}
    fp = fingerprint(output)
    await store.finish(
        job_id, spec, MODE_DRY_RUN, status=STATUS_DONE, output=output,
        plan_fingerprint=fp, actor=actor, reason=reason,
    )
    return {"id": job_id, "status": STATUS_DONE, "output": output, "fingerprint": fp}


async def run_apply(
    store: JobStore,
    spec: JobSpec,
    settings: Settings,
    *,
    plan_id: str,
    actor: str,
    reason: str,
) -> dict[str, Any]:
    """Apply the reviewed plan — after proving it is still the plan.

    For a mutating job the dry-run is re-derived and its fingerprint compared to
    the one the admin reviewed. A mismatch means the world moved, so nothing is
    applied and the fresh plan is returned for review.
    """
    if spec.apply is None:
        raise ValueError(f"{spec.key} cannot be applied")

    if spec.mutating:
        plan = await store.get(plan_id) if plan_id else None
        if plan is None or plan["job_key"] != spec.key or plan["mode"] != MODE_DRY_RUN:
            return {
                "status": STATUS_REFUSED,
                "error": "Run the dry-run first and apply that plan.",
            }
        if plan["status"] != STATUS_DONE:
            return {"status": STATUS_REFUSED, "error": "That dry-run did not complete."}
        job_id = await store.start(
            spec, MODE_APPLY, actor=actor, reason=reason, plan_of=plan_id
        )
        try:
            current = await (spec.dry_run or spec.apply)(settings)
        except Exception as exc:  # noqa: BLE001
            await store.finish(
                job_id, spec, MODE_APPLY, status=STATUS_FAILED, error=str(exc),
                actor=actor, reason=reason, plan_of=plan_id,
            )
            return {"id": job_id, "status": STATUS_FAILED, "error": str(exc)}
        if fingerprint(current) != (plan["plan_fingerprint"] or ""):
            await store.finish(
                job_id, spec, MODE_APPLY, status=STATUS_REFUSED, output=current,
                error="The plan changed since you reviewed it — nothing was applied.",
                actor=actor, reason=reason, plan_of=plan_id,
            )
            return {
                "id": job_id,
                "status": STATUS_REFUSED,
                "error": "The plan changed since you reviewed it — nothing was "
                         "applied. Review the new plan below and apply that.",
                "output": current,
            }
    else:
        job_id = await store.start(spec, MODE_APPLY, actor=actor, reason=reason)

    try:
        output = await spec.apply(settings)
    except Exception as exc:  # noqa: BLE001
        log.warning("job %s apply failed: %s", spec.key, exc)
        await store.finish(
            job_id, spec, MODE_APPLY, status=STATUS_FAILED, error=str(exc),
            actor=actor, reason=reason, plan_of=plan_id,
        )
        return {"id": job_id, "status": STATUS_FAILED, "error": str(exc)}
    await store.finish(
        job_id, spec, MODE_APPLY, status=STATUS_DONE, output=output,
        actor=actor, reason=reason, plan_of=plan_id,
    )
    return {"id": job_id, "status": STATUS_DONE, "output": output}


def catalogue() -> list[dict[str, Any]]:
    return [
        {
            "key": j.key,
            "name": j.name,
            "description": j.description,
            "mutating": j.mutating,
            "runnable": j.runnable,
            "twoStep": j.mutating and j.runnable,
            "unavailableReason": j.unavailable_reason,
        }
        for j in JOBS
    ]


def job_row(row: dict[str, Any]) -> dict[str, Any]:
    spec = BY_KEY.get(row["job_key"])
    return {
        "id": row["id"],
        "key": row["job_key"],
        "name": spec.name if spec else row["job_key"],
        "mode": row["mode"],
        "status": row["status"],
        "output": row["output"] or "",
        "error": row["error"] or "",
        "reason": row["reason"] or "",
        "actor": row["actor"] or "",
        "startedAt": row["started_at"].isoformat() if row["started_at"] else None,
        "finishedAt": row["finished_at"].isoformat() if row["finished_at"] else None,
        "fingerprint": row["plan_fingerprint"] or "",
        "planOf": row["plan_of"] or "",
    }


# Kept so a future move to worker dispatch has an obvious seam: today jobs run
# in-process as background tasks, which is fine for the routines above (minutes
# at most) and matches the existing manual receipt-sweep trigger.
async def run_in_background(coro: Awaitable[Any]) -> None:
    task = asyncio.create_task(coro)  # noqa: RUF006 — fire-and-forget by design
    task.add_done_callback(
        lambda t: t.exception() and log.warning("background job error: %s", t.exception())
    )
