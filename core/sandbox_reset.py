"""The app-database half of the nightly training-sandbox reset.

crm-test doubles as CBM's training sandbox and release-test environment, so it
is restored to a golden baseline every night. The Business Mentors
Association's system is the second training sandbox (topic 142); which CRMs
count is :func:`is_sandbox`, and nothing else.  The CRM half of that runs on the
droplet (``scripts/sandbox/reset_crm_sandbox.py``); this is the other half —
the app's own Postgres, which holds the Submission Admin queue, the
partner/funder discussion comments, the Drive document index and the
conversation read-state.

The two halves have to move together.  A CRM restored to fifty engagements
while ``/ops`` still lists last night's submissions, and ``app_document`` still
indexes Drive files for records that no longer exist, is not a pristine
sandbox — it is a confusing one.

Why this lives in the repo rather than beside the droplet script: the table
list has to track migrations.  :mod:`tests.test_sandbox_reset` fails the moment
a migration adds a table nobody classified, which is the only mechanism that
keeps this honest a year from now.

What survives, and why:

* ``app_setting`` / ``app_setting_history`` — the ``/setup`` overrides.  These
  are how a feature flag gets turned on for a pre-production review, and
  crm-test is the only review gate this project has.  Wiping them nightly
  would silently roll back the thing being reviewed.
* ``analytics_metric`` / ``analytics_page`` — admin-authored, like email
  templates.  Someone's afternoon building a metric is work, not litter.
* ``email_sync_state`` — deliberately left alone.  Restoring Gmail cursors to a
  golden position would make the next pass re-read months of mail into a
  freshly emptied CRM; leaving them means sync simply carries on.
* ``app_config`` / ``worker_heartbeat`` — instance bookkeeping the app writes
  about itself.

**On demand, from a command line** (topic 142, repair R4 of
``prds/142-association-baseline/clean-night-run-sheet.md``). In the deployed
web container's console, from ``/app``::

    .venv/bin/python -m core.sandbox_reset            # dry run: the row counts
    .venv/bin/python -m core.sandbox_reset --apply    # empty the tables

The dry run is the default and changes nothing. ``--apply`` goes through
:func:`guard` unchanged, so it needs a sandbox CRM AND the arming switch
``SANDBOX_NIGHTLY_RESET``, and it is also refused while "Hold the nightly
reset through" is in force, as the worker's own pass is. It prints the row
count of each table and never the database's address. It does not put the
demo campaign links back; System Settings, Operations, *Sandbox demo campaign
links* does that.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from datetime import date, datetime, timezone
from typing import Iterable, Optional
from urllib.parse import urlparse

from sqlalchemy import text

from core.config import Settings, get_settings

log = logging.getLogger("cbm_intake.sandbox_reset")

#: Marker in the CRM base URL that names crm-test, the first training sandbox.
#: Deliberately NOT ``Settings.environment`` — that honours an ``ENV_LABEL``
#: override, and the guard on a destructive job should not be overridable.
SANDBOX_URL_MARKER = "crm-test"

#: The other training CRMs, matched by EXACT host name: the Business Mentors
#: Association's (topic 142, rulings AB3 and D3). A fixed list in the code, on
#: purpose: no setting, no ``ENV_LABEL`` and no stored override can add a host.
#: The same list as ``ALLOWED_SITE_HOSTS`` in
#: ``scripts/sandbox/reset_crm_sandbox.py``, the CRM half's own guard;
#: ``tests/test_sandbox_reset.py`` fails when the two differ. A chapter's
#: production CRM is never added here.
SANDBOX_HOSTS: frozenset[str] = frozenset({"crm.businessmentorsassociation.org"})

#: Training/record data: emptied on every reset.
RESET_TABLES: tuple[str, ...] = (
    # Submission Admin: the arrival queue and everything staff hang off it.
    "submission_presence",
    "submission_activity",
    "submission_comment",
    "submission",
    # Partner/funder Discussion pane (app-only, never written to the CRM).
    "record_comment",
    # Drive document index + the inbound-attachment filing ledger.
    "app_document",
    "comm_attachment",
    # Communications read-state and thread anchoring.
    "conversation_seen",
    "conversation_override",
    "conversation_thread",
    # Derived, and rebuilds on the next sweep.
    "analytics_cache",
    # Runtime job ledger.
    "app_job",
    # Campaign Management (prospect marketing Phase 1): the campaign links,
    # their visits and the import ledger. Training data, like the CRM rows they
    # point at — the worker puts the fixed demo links back straight after this
    # reset (campaigns/sandbox_demo.py).
    "campaign_link_visit",
    "campaign_link",
    "prospect_import_row",
    "prospect_import_batch",
    # Campaign audiences (build plan § 7c): named lists and the campaign's
    # choice of list. Training data; lists made in a pass are gone by morning.
    "campaign_audience",
    "audience_list_member",
    "audience_list_version",
    "audience_list",
    # The qualification ladder's hand-set snapshot (build plan § 7e.3): the
    # levels it refers to are on CRM rows the restore puts back, so the
    # snapshot goes with them. A hand-set level with no snapshot is never
    # moved by the sweep (ruling 117).
    "lead_level_manual",
    # The import tool's saved templates (build plan § 7e.7): training data like
    # the leads they map onto; the reset puts the one demo template back
    # (campaigns/sandbox_demo.py) straight after emptying the table.
    "import_template",
    # The leads entered by hand (#155): each row names a lead the restore takes
    # away, and is of use only for a minute after the press that wrote it.
    "lead_by_hand",
    # The login integrity check's faults (mentor login integrity plan § 4.2):
    # they point at CRM records the restore puts back, so every fault reads as
    # new each morning on the sandbox. That is expected.
    "login_integrity_fault",
    # Integration test runs (prds/integrations-tab-plan.md § 5): the history
    # of integration tests on the sandbox is one day long. That is expected.
    "integration_test_run",
    # The integrations' recent errors (plan § 6.6): the sandbox starts each
    # day with none.
    "integration_event",
    # The survey engine (surveys/, ruling BE23; Business Evaluation's links
    # among them): the links and the answers saved as the person goes. They
    # point at CRM records the restore takes away, so a link made on the
    # sandbox lasts until the next reset.
    "survey_answer",
    "survey_link",
    # The mentor match runs (Business Evaluation phase 7): they point at
    # engagements the restore takes away.
    "mentor_match",
    # Feedback surveys (phases 8 and 9): what was sent or skipped for each
    # moment, and the follow-up alerts sent. They point at CRM records the
    # restore takes away.
    "feedback_send",
    "feedback_alert",
    "feedback_seen",
    # The Ambassador Program's reports: they point at CRM records the
    # restore takes away.
    "ambassador_report",
    # The application's set-password links: they point at CRM sign-ins the
    # restore takes away or resets.
    "password_link",
    # Member registration (#130): the teams chosen for a person before their
    # approval, and who applied to mentor. Both point at mentor profiles the
    # restore puts back.
    "member_team_choice",
    "member_applied_to_mentor",
    # The home page Reminders each member dismissed (#164): their keys name
    # CRM records the restore puts back or takes away.
    "home_reminder_dismissal",
    # Resources (#158): the clients' links, who opened what, and the ratings
    # and flags. Each names a CRM user, engagement or Contact that the restore
    # puts back or takes away. The resources themselves are kept, below.
    "central_resource_link",
    "central_resource_access",
    "central_resource_rating",
    "central_resource_flag",
)

#: Configuration, authored artefacts and instance bookkeeping: never touched.
KEEP_TABLES: frozenset[str] = frozenset(
    {
        "app_setting",
        "app_setting_history",
        "analytics_metric",
        "analytics_page",
        # The analytics upgrade: baselines and which side is good are
        # authored like metrics; the agent's spend is real money its monthly
        # budget reads; its conversations delete themselves after 30 days.
        "analytics_baseline",
        "analytics_metric_goal",
        "analytics_agent_spend",
        "analytics_agent_draft",
        "app_config",
        "email_sync_state",
        "worker_heartbeat",
        # A member's own settings (the portal calendar filter) — configuration
        # like the roles and teams it sits beside, not training data.
        "user_preference",
        # Lead enrichment's AI research runs: real money spent, which the
        # monthly budget reads, so they outlive the nightly reset.
        "enrichment_run",
        "enrichment_run_item",
        # The mailing service's OAuth2 connection (Phase C). A connection lost
        # every night would be no connection; the tokens are ciphertext.
        "mailing_connection",
        # The chapter website's logo and header graphic, uploaded in System
        # Settings — configuration like the settings beside them.
        "website_image",
        # Training courses (prds/training-app-plan.md § 6): real people's
        # progress and completions, credited in the live application (TR7),
        # never training data.
        "training_progress",
        "training_completion",
        "training_dismissal",
        "training_onboarding_write",
        # The help agent's questions (phase 5): no person in them, and the
        # month's spend is read from them against the budget.
        "training_help",
        # Server Administration (prds/server-admin-plan.md § 4.3): real
        # servers, their readings and the actions taken on them.
        "server",
        "server_reading",
        "server_reading_hourly",
        "server_action",
        "server_cloud",
        # Central services: the chapters the central system serves and this
        # chapter's link to it (token ciphertext) — real, never training data.
        "central_chapter",
        "central_link",
        # Its people list and their roles (phase 2), and the one-time sign-in
        # tickets: real, never training data.
        "central_person",
        "central_handoff",
        # Reports (phase 3): at the central system, and the chapter's queue
        # of reports waiting to be sent. Real, never training data.
        "central_report",
        "central_report_screenshot",
        "reporting_report",
        # Each report's history, conversation and notes (phase 4).
        "central_report_event",
        # Who follows and supports a report, and the chapter's dismissed
        # report Reminders (phase 5).
        "central_report_follower",
        # Phase 6: the central system's own history and its administrator codes.
        "central_history",
        "central_admin_code",
        # Courses held on the central system (prds/145-course-editor-plan.md,
        # task 3): the trainers' work, published to every chapter. Real,
        # never training data.
        "central_course",
        "central_course_revision",
        "central_course_draft",
        "central_course_picture",
        # Release notes held on the central system and its publishing key's
        # hash (prds/132-release-notes-plan.md, task 1). Real, never training data.
        "central_release_note",
        "central_publish_key",
        # Email templates shared with every chapter, held on the central system
        # (prds/179-review-email-templates-plan.md, task 4): the marketing
        # group's work, its drafts and their Discussion, and which chapters
        # have a local version. Real, never training data.
        "central_template",
        "central_template_file",
        "central_template_local",
        "central_template_draft",
        "central_template_draft_file",
        "central_template_comment",
        # Defects verified and repaired (prds/170-defect-resolution-plan.md):
        # the findings, plans, repairs and approvals, real money spent that the
        # month's limit reads, and the program's key by hash. Real, never
        # training data.
        "central_defect_run",
        "central_defect_attempt",
        "central_defect_plan",
        "central_defect_repair",
        "central_defect_picture",
        "central_defect_allowance",
        "central_defect_key",
        # Resources held on the central system (#158): the library, as courses
        # above. Their files are in object storage, which no reset empties: a
        # file whose record was gone would stay there, unseen and paid for.
        "central_resource",
        "central_resource_version",
        "central_resource_file",
        "central_resource_submission",
        "central_resource_listing",
        "central_resource_category",
        # What the assistant cost, real money its monthly limit reads, and each
        # chapter's limit.
        "central_resource_ai_use",
        "central_resource_chapter",
        # Drafts of email templates and the files added to them
        # (prds/179-review-email-templates-plan.md, task 1). The CRM half of
        # the reset keeps the CRM's own email templates (KEEP_TABLES in
        # scripts/sandbox/reset_crm_sandbox.py), so a draft keeps the template
        # it belongs to, and a review that lasts some days is not lost at
        # night. A released draft's row is also how the application sees that
        # a wording was changed outside the review.
        "email_template_draft",
        "email_template_draft_file",
        # The comments and pictures on those drafts (task 2), kept with them.
        "email_template_comment",
        # The shared templates as this chapter received them (task 5): where
        # each is in the CRM, whose templates the CRM half keeps.
        "shared_template",
        "shared_template_file",
        "shared_template_state",
        # The central system's published courses as this chapter fetched
        # them (task 4): a copy of real courses, never training data.
        "course_copy",
        "course_copy_picture",
        "course_copy_state",
        "reporting_dismissal",
        # The integrations set-up wizard's progress and its Ask Claude calls
        # (prds/integrations-tab-plan.md § 10). Kept since topic 142, draft
        # D2: the Association is a real chapter with real integrations, the
        # progress is a person's work, and the calls cost real money, as the
        # enrichment runs above do.
        "integration_wizard",
        "integration_agent_call",
    }
)


class SandboxResetRefused(RuntimeError):
    """Raised when a reset is attempted somewhere it must never run."""


def is_sandbox(settings: Settings) -> bool:
    """Whether this deployment's CRM is a training sandbox.

    The ONE test of that question in the application: the reset's guard, the
    login integrity check's quiet hours and the demo campaign links all call
    it. True only for a CRM address that holds ``crm-test``, or whose host is
    exactly one of :data:`SANDBOX_HOSTS`. Read straight from
    ``espo_base_url``; nothing else is consulted, so no label and no other
    setting can widen it. An address that cannot be read is not a sandbox.
    """
    url = (settings.espo_base_url or "").strip().lower()
    if not url:
        return False
    if SANDBOX_URL_MARKER in url:
        return True
    try:
        host = urlparse(url).hostname or ""
    except ValueError:
        return False
    return host in SANDBOX_HOSTS


def reset_hold(settings: Settings, *, today: Optional[date] = None) -> dict:
    """The hold on the nightly reset: ``{"inForce": bool, "through": str | None}``.

    The ONE reading of ``SANDBOX_RESET_HOLD_THROUGH`` (topic 142, ruling AB4):
    the worker's half obeys it, and ``/healthz`` reports exactly this dict on
    a sandbox, which is how the CRM server's script learns of it.

    A hold is in force through the END of its date in UTC: ``today`` is the
    UTC date, because both halves are scheduled in UTC (ruling AB5) and the
    CRM server's clock is UTC, so one date decides both halves of one night
    the same way. A date in the past is no hold. A value that cannot be read
    as a date HOLDS, with ``through`` null: when in doubt the reset does not
    run. ``core.config`` refuses such a value, so that case needs a hand edit.
    """
    raw = (getattr(settings, "sandbox_reset_hold_through", "") or "").strip()
    if not raw:
        return {"inForce": False, "through": None}
    try:
        through = date.fromisoformat(raw)
    except ValueError:
        return {"inForce": True, "through": None}
    if today is None:
        today = datetime.now(timezone.utc).date()
    return {"inForce": through >= today, "through": through.isoformat()}


def guard(settings: Settings, *, apply: bool = True) -> None:
    """Refuse anywhere that is not a training sandbox.

    The CRM this deployment talks to must be a sandbox (:func:`is_sandbox`),
    whatever is being asked. Emptying the tables (``apply=True``, the default,
    so a caller that says nothing gets the stricter test) needs a second,
    independent condition as well: the arming switch ``SANDBOX_NIGHTLY_RESET``
    is on for this deployment. A dry run (``apply=False``) only counts rows,
    so it needs the sandbox test alone: an operator can check the
    classification on a sandbox before the switch is ever set.
    """
    if not is_sandbox(settings):
        raise SandboxResetRefused(
            f"CRM base URL is not the sandbox ({settings.espo_base_url!r}) — refusing"
        )
    if apply and not settings.sandbox_nightly_reset:
        raise SandboxResetRefused("sandbox_nightly_reset is off for this deployment")


async def reset_app_tables(engine, settings: Settings, *, apply: bool = False) -> dict:
    """Empty the training-data tables, leaving configuration in place.

    Returns a summary dict either way; with ``apply=False`` it reports the row
    counts it *would* clear and changes nothing, which is what the operations
    runbook uses to check the classification before arming the job. The dry
    run needs a sandbox CRM but not the arming switch; applying needs both
    (:func:`guard`).
    """
    guard(settings, apply=apply)

    counts: dict[str, int] = {}
    async with engine.begin() as conn:
        for table in RESET_TABLES:
            result = await conn.execute(text(f'select count(*) from "{table}"'))
            counts[table] = int(result.scalar_one())

        if apply:
            # One statement for all of them: mutual foreign keys between these
            # tables are satisfied together. No CASCADE — if a table outside the
            # list references one of these, this must fail loudly rather than
            # quietly truncating configuration.
            targets = ", ".join(f'"{name}"' for name in RESET_TABLES)
            await conn.execute(text(f"truncate table {targets} restart identity"))

    total = sum(counts.values())
    log.info(
        "sandbox reset: %s %s rows across %s tables",
        "cleared" if apply else "would clear",
        total,
        len(RESET_TABLES),
    )
    return {"applied": apply, "total_rows": total, "tables": counts}


def classified_tables() -> set[str]:
    """Every table this module has an opinion about — the test's other half."""
    return set(RESET_TABLES) | set(KEEP_TABLES)


def unclassified(all_tables: Iterable[str]) -> set[str]:
    """Tables a migration created that nobody has classified yet."""
    return set(all_tables) - classified_tables()


# --- the command line (topic 142, repair R4) ---------------------------------


async def run_command(argv: Optional[list[str]] = None, *, settings: Optional[Settings] = None,
                      engine=None, out=None) -> int:
    """``python -m core.sandbox_reset [--apply]``: the reset's own function,
    on demand. Returns the exit code: 0 done, 2 refused, 1 failed.

    Nothing here decides whether the reset may run. :func:`reset_app_tables`
    calls :func:`guard` exactly as the worker's pass does; this only loads the
    configuration the way that pass loads it, refuses an apply under a hold,
    and prints. ``settings``, ``engine`` and ``out`` are for the tests.

    The database's address is never printed: a failure prints the kind of
    error only, because a database driver's message can hold the address.
    """
    out = out or sys.stdout

    def say(line: str = "") -> None:
        print(line, file=out)

    parser = argparse.ArgumentParser(
        prog="python -m core.sandbox_reset",
        description="Empty the applications' record tables on a training sandbox. "
                    "A dry run unless --apply is given.")
    parser.add_argument("--apply", action="store_true",
                        help="empty the tables (needs a sandbox CRM and the arming switch)")
    args = parser.parse_args(argv)

    own_engine = settings_store = None
    try:
        loaded_here = settings is None
        if loaded_here:
            settings = get_settings()
        refused = f"REFUSED: CRM base URL is not the sandbox ({settings.espo_base_url!r})."
        if not is_sandbox(settings):
            # Refused before any database is opened, as the guard would.
            say(refused)
            return 2
        # The stored System Settings, as the worker's pass reads them: the
        # hold lives there, and a CRM address changed there is the one in force.
        if loaded_here and settings.settings_overrides and settings.database_url:
            from core.settings_store import make_settings_store, refresh_into_config

            settings_store = make_settings_store(settings)
            if not await refresh_into_config(settings_store, settings):
                say("REFUSED: the stored settings could not be read, so the hold is not "
                    "known. Nothing counted, nothing changed.")
                return 2
            settings = get_settings()
            if not is_sandbox(settings):
                say(refused)
                return 2
        hold = reset_hold(settings)
        if hold["inForce"]:
            through = hold["through"] or "a value that is not a date"
            if args.apply:
                say(f"REFUSED: 'Hold the nightly reset through' is {through}. Nothing changed.")
                return 2
            say(f"Note: 'Hold the nightly reset through' is {through}. An apply would be refused.")
        if engine is None:
            if not settings.database_url:
                say("REFUSED: no database is configured here. Run this in the deployed web "
                    "container's console.")
                return 2
            from core.store import make_async_engine

            engine = own_engine = make_async_engine(settings.database_url)
        try:
            result = await reset_app_tables(engine, settings, apply=args.apply)
        except SandboxResetRefused as exc:
            say(f"REFUSED: {exc}. Nothing changed.")
            return 2
        for table in RESET_TABLES:
            say(f"  {table:28} {result['tables'][table]:>8}")
        say(f"  {'total':28} {result['total_rows']:>8}  in {len(RESET_TABLES)} tables")
        if result["applied"]:
            say("CLEARED: the tables above are empty. Now put the demo campaign links back: "
                "System Settings, Operations, Sandbox demo campaign links.")
        else:
            say("DRY RUN: nothing changed. Re-run with --apply to empty these tables.")
        return 0
    except Exception as exc:  # noqa: BLE001 — never a traceback that may hold the address
        say(f"FAILED: {type(exc).__name__}. The database's message is not printed, because "
            "it can hold the database's address. Nothing is known to have changed.")
        return 1
    finally:
        if own_engine is not None:
            await own_engine.dispose()
        if settings_store is not None:
            from core.store import dispose_shared_engines

            await dispose_shared_engines()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run_command()))
