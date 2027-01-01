"""Durable submission store — V2 Phase 0 (see prds/v2/CBM_Intake_V2_Technical_Design.md).

Captures every submission to Postgres *before* any CRM work and enforces
idempotency durably (a unique key on form + token), replacing the in-memory
idempotency dict. Phase 0 still processes synchronously; the background worker
arrives in Phase 1.

The whole module is inert unless ``DATABASE_URL`` is set: ``make_store`` returns
None and the app keeps its V1 behavior, so attaching the database is the only
thing that turns durable capture on.
"""

from __future__ import annotations

import asyncio
import ssl
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Optional, Protocol
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import (
    Column,
    DateTime,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
    and_,
    func,
    or_,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import create_async_engine

from .config import Settings

# --- status values (the submission lifecycle, §4 of the technical design) ---
STATUS_PENDING = "pending"
STATUS_PROCESSING = "processing"
STATUS_RETRY = "retry"
STATUS_COMPLETED = "completed"
STATUS_NEEDS_ATTENTION = "needs_attention"
STATUS_HELD = "held_honeypot"
# An inbound info@ email captured by the worker's mailbox poller, waiting for
# staff triage in /ops (v0.110.0). Approve = redrive (→ pending, the worker
# delivers it through the info-email orchestrator, creating the CRM records);
# Discard = spam, no CRM residue. Never claimed by the worker while held.
STATUS_HELD_REVIEW = "held_review"
# A second submission of the same form from the same email inside
# ``duplicate_hold_seconds`` (2026-07-27). Captured durably but NOT delivered,
# so it can never create the duplicate CClientProfile/CEngagement pair a client
# re-filling the form used to produce. Staff decide in /ops: Approve = redrive
# (the worker delivers it normally), Discard = drop it. Never claimed while held.
STATUS_HELD_DUPLICATE = "held_duplicate"
# The company this submission names already exists at a DIFFERENT web address
# (2026-10-07). Delivery stopped before any record was written; staff decide in
# /ops — "Same company" or "Different company" (a qualified name) — through
# ``delivery_overrides``, then redrive. Never claimed while held. Plan:
# prds/company-website-hold-plan.md
STATUS_HELD_COMPANY = "held_company"
# The volunteer form's sender already has a mentor profile (12-05-26,
# VOLUNTEER_PROFILE_HOLD). Delivery stopped before any record was written;
# staff decide in /ops — "Make a second profile anyway" (a delivery override,
# then redrive) or Discard. Never claimed while held. The CRM receipt reads
# Held-Duplicate.
STATUS_HELD_MENTOR = "held_mentor"
# Terminal, staff-set: a stuck submission resolved manually in /ops (e.g. a bad
# payload that can't be re-driven). Kept in the table for audit; excluded from
# the backlog / needs-attention alerting and never claimed by the worker.
STATUS_DISCARDED = "discarded"

# Statuses the worker is allowed to claim and deliver.
CLAIMABLE = (STATUS_PENDING, STATUS_RETRY)

# The Submission-Admin work queue: OPEN (closed_at IS NULL) rows in one of these
# statuses are "awaiting processing" (the portal /ops badge + the analytics
# attention metric). held_review = an inbound info@ email awaiting triage;
# needs_attention = a failed delivery awaiting an admin; completed-but-open = a
# delivered info request still owing a reply (record-creating forms auto-close
# on delivery, so completed+open is the admin-review set). pending/retry/
# processing are in-flight and worker-owned, and held_honeypot is suspected
# spam — neither is a new item for a human, so they don't count. held_duplicate
# is a real new item: a submission nobody has decided about yet.
OPEN_REVIEW_STATUSES = (
    STATUS_HELD_REVIEW, STATUS_HELD_DUPLICATE, STATUS_HELD_COMPANY,
    STATUS_HELD_MENTOR, STATUS_NEEDS_ATTENTION, STATUS_COMPLETED,
)

# Statuses that do NOT count as a prior submission when looking for a near
# duplicate: spam, an already-held duplicate (so a third submission is compared
# against the original, not its own held sibling), and anything staff discarded.
_NOT_A_PRIOR_SUBMISSION = (STATUS_HELD, STATUS_HELD_DUPLICATE, STATUS_DISCARDED)

# How many of the most recent completions feed metrics()'s windowed latency.
RECENT_LATENCY_WINDOW = 50

metadata = MetaData()

# Phase 0 columns. attempt_count / next_attempt_at / progress are defined now so
# the Phase 1 worker can use them without a second migration; Phase 0 leaves them
# at their defaults.
submission = Table(
    "submission",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("form_slug", String(64), nullable=False),
    Column("submission_token", String(128), nullable=False),
    Column("payload", JSONB, nullable=False),
    Column("status", String(32), nullable=False),
    Column("attempt_count", Integer, nullable=False, server_default="0"),
    Column("next_attempt_at", DateTime(timezone=True)),
    # Lease expiry for a claimed ("processing") row. NULL on a row that was never
    # leased (pre-lease rows, or rows in any other status). The worker reclaims a
    # processing row whose lease has expired, so a crash can't strand it forever.
    Column("locked_until", DateTime(timezone=True)),
    Column("last_error", Text),
    Column("progress", JSONB),
    Column("result", JSONB),
    # Who last acted on this row from /ops (redrive/discard) — the audit answer
    # to "who discarded this submission?" (P1-11, reliability review 2026-07-17).
    Column("acted_by", String(128)),
    # Staff triage notes on this submission, edited in /ops (Submission Admin
    # rebuild, 2026-07-19). Free text, staff-only — never delivered to the CRM.
    Column("notes", Text),
    # Staff resolution marker (independent of delivery status): "is anyone
    # still waiting on us?" NULL = open. The /ops grid defaults to open rows.
    Column("resolved_at", DateTime(timezone=True)),
    Column("resolved_by", String(128)),
    # Staff-set request status (New / In Progress / Responded / Closed — the
    # CInformationRequest.requestStatus vocabulary; migration 0015). NULL reads
    # as "New". Written through to the CRM info-request record when one exists.
    # NOTE: the Submission Admin collaboration rebuild (2026-07-22) drives this
    # column from the Close action only ("Closed"); the manual dropdown is gone
    # and the *display* state is derived (see base_state / conversationState).
    Column("request_status", String(32)),
    # Close-with-reason (collaboration rebuild, migration 0018): the single
    # terminal action. closed_at set => the request is done; close_reason is one
    # of the disposition values (Responded — resolved / Referred / Duplicate /
    # No response needed / Spam), close_note an optional free-text line. Close
    # also sets resolved_at/by (below) and request_status="Closed" so the queue,
    # the resolved flag, and the CRM never drift.
    Column("closed_at", DateTime(timezone=True)),
    Column("closed_by", String(128)),
    Column("close_reason", String(64)),
    Column("close_note", Text),
    # The grid's collision signal: who did the last staff-meaningful thing
    # (comment, reply, status change) and when — so anyone about to act sees a
    # colleague is already on it. NULL = untouched (reads as "New"). Delivery /
    # system events do NOT bump this; they live in the activity feed only.
    Column("last_activity_at", DateTime(timezone=True)),
    Column("last_activity_by", String(128)),
    # Gmail thread ids anchored to this submission (JSON list, v0.110.0): the
    # threads staff started from /ops (recorded after each send) and — for an
    # email-originated submission — the inbound thread itself (in the payload
    # as gmail_thread_id AND mirrored here at capture). The conversation view
    # shows exactly these threads, never an address search.
    Column("thread_ids", JSONB),
    # The CRM CIntakeSubmission receipt for this row (intake-receipt redesign,
    # 2026-07-27): every arrival gets a receipt in the CRM, created at capture
    # and updated as the status/disposition changes. NULL = the receipt write
    # hasn't succeeded yet — the reconciliation sweep creates it (after first
    # trying to adopt an existing receipt by token, so replays/migrations never
    # duplicate).
    Column("crm_receipt_id", String(64)),
    # For a held_duplicate row: the id of the earlier submission it appears to
    # duplicate (migration 0024). Lets Submission Admin link the reviewer to the
    # original for side-by-side comparison. NULL on every other row.
    Column("duplicate_of", String(36)),
    # Staff-supplied values merged OVER the captured payload at delivery (the
    # captured payload itself is never rewritten — it is what the visitor
    # sent). Written by the held_company resolution; keys are the form's
    # ``company_keys`` (2026-10-07, migration 0029).
    Column("delivery_overrides", JSONB),
    Column("received_at", DateTime(timezone=True), nullable=False),
    Column("processed_at", DateTime(timezone=True)),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("form_slug", "submission_token", name="uq_submission_form_token"),
    # Supports the worker's claim query (status + due/lease scan, oldest first).
    Index("ix_submission_claim", "status", "next_attempt_at", "received_at"),
)

# Worker liveness (P1-6, reliability review 2026-07-17): the worker upserts the
# single row each loop iteration; /healthz reports the beat's age so an external
# uptime check can see a dead/wedged worker — the in-worker alerter can't alert
# on its own death. One row, fixed key.
WORKER_HEARTBEAT_ID = "worker"

worker_heartbeat = Table(
    "worker_heartbeat",
    metadata,
    Column("id", String(16), primary_key=True),
    Column("beat_at", DateTime(timezone=True), nullable=False),
    # The switches the worker runs with (core/worker_switches.py, migration
    # 0050): Feature readiness compares them with the web part's.
    Column("switches", JSONB, nullable=True),
)

# --- Submission Admin collaboration (2026-07-22) ---------------------------
# A shared queue worked by a group of Marketing-Admin staff, with no formal
# owner: coordination comes from visibility (comments + activity + presence),
# not assignment. See prds/submission-admin-collaboration-plan.md.

# Internal, attributed discussion among admins — replaces the single-blob
# ``submission.notes`` (whose value is folded in as a seed comment on upgrade).
# Append-only; a correction is a new comment. (Migration 0016.)
submission_comment = Table(
    "submission_comment",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("submission_id", String(36), nullable=False),
    Column("author", String(128), nullable=False),      # userName
    Column("author_name", String(255)),                 # display name when written
    Column("body", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Index("ix_comment_submission", "submission_id", "created_at"),
)

# The automatic activity feed: one ordered log of everything that happened to a
# submission (system + staff). ``actor`` is a userName, or "system" for poller /
# delivery events. (Migration 0017.)
submission_activity = Table(
    "submission_activity",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("submission_id", String(36), nullable=False),
    Column("kind", String(32), nullable=False),         # see ACTIVITY_KINDS
    Column("actor", String(128)),
    Column("actor_name", String(255)),
    Column("summary", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Index("ix_activity_submission", "submission_id", "created_at"),
)

# Lightweight presence: each admin's last view of a submission, so the detail
# page can show "Bob viewed 4 min ago" — the anti-double-reply cue in the
# no-owner model. One row per (submission, user), upserted on view. (Migration
# 0017 ships it alongside the activity table.)
submission_presence = Table(
    "submission_presence",
    metadata,
    Column("submission_id", String(36), primary_key=True),
    Column("user_name", String(128), primary_key=True),
    Column("display_name", String(255)),
    Column("viewed_at", DateTime(timezone=True), nullable=False),
)

# --- Record discussion (2026-07-23) ----------------------------------------
# A generalized sibling of ``submission_comment``: an attributed, timestamped,
# staff-internal comment stream keyed to ANY record by ``(parent_type,
# parent_id)`` — e.g. a CPartnerProfile / CSponsorProfile in the session tools.
# App-only (never mirrored to the CRM); append-only (a correction is a new
# comment). Deliberately separate from ``submission_comment`` so the Submission
# Admin queue is untouched. (Migration 0020.)
record_comment = Table(
    "record_comment",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("parent_type", String(64), nullable=False),  # e.g. "CPartnerProfile"
    Column("parent_id", String(64), nullable=False),     # the CRM record id
    Column("author", String(128), nullable=False),       # userName
    Column("author_name", String(255)),                  # display name when written
    Column("body", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Index("ix_record_comment_parent", "parent_type", "parent_id", "created_at"),
)

# --- Per-user preferences (F3, 2026-09-29) ----------------------------------
# One row per (CRM user, preference key), holding a small JSON value — first
# the portal calendar's filter (Doug's F3 ruling 8: "saved in their
# preferences", so it follows the member between computers, which browser
# storage would not). Configuration, not training data: kept by the sandbox
# reset. (Migration 0028.)
user_preference = Table(
    "user_preference",
    metadata,
    Column("user_id", String(64), primary_key=True),     # the CRM User id
    Column("pref_key", String(64), primary_key=True),    # e.g. "events.calendar"
    Column("value", JSONB, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)

# Activity feed kinds — the vocabulary the summary lines are grouped by.
ACT_SUBMITTED = "submitted"
ACT_DELIVERED = "delivered"
ACT_INBOUND = "inbound_received"
ACT_COMMENT = "comment_added"
ACT_REPLY_SENT = "reply_sent"
ACT_STATUS = "status_changed"
ACT_RESOLVED = "resolved"
ACT_REOPENED = "reopened"
ACT_CLOSED = "closed"
ACT_REDRIVEN = "redriven"
ACT_DISCARDED = "discarded"

# Close-with-reason disposition values (Doug's approved pick-list, 2026-07-22).
CLOSE_REASONS = (
    "Responded — resolved",
    "Referred",
    "Duplicate",
    "No response needed",
    "Spam / not legitimate",
)

# Forms whose submissions actually need a Submission-Admin response — an
# information request, whether it arrived via the web form or the info@ inbox.
# Everything else (client-intake / volunteer / partner / sponsor) delivers its
# CRM records and is then handled by the downstream admin team, so there is
# nothing for /ops to do: on successful delivery those are AUTO-CLOSED with the
# system reason below (Doug's ruling 2026-07-22), keeping the queue to the
# items that need a human reply.
ADMIN_REVIEW_FORMS = frozenset({"info-request", "info-email"})
# The system close reason for an auto-closed record-creating submission. Kept
# out of CLOSE_REASONS deliberately — it is never a manual staff disposition.
AUTO_CLOSE_REASON = "Process completed"


def autoclose_reason(form_slug: str) -> Optional[str]:
    """The reason to auto-close a submission of this form on successful
    delivery, or None for the forms that need an admin response."""
    return None if form_slug in ADMIN_REVIEW_FORMS else AUTO_CLOSE_REASON


@dataclass
class Captured:
    """Result of a capture: the durable id, whether it was newly inserted, and —
    for an idempotent replay — the prior status and final result (if completed)."""

    id: str
    is_new: bool
    status: str
    result: Optional[dict[str, Any]]


@dataclass
class Claimed:
    """A submission claimed by the worker for delivery (V2 Phase 1)."""

    id: str
    form_slug: str
    submission_token: str
    payload: dict[str, Any]
    progress: Optional[dict[str, Any]]
    attempt_count: int
    # See the ``delivery_overrides`` column; the worker merges it over payload.
    overrides: Optional[dict[str, Any]] = None
    received_at: Optional[datetime] = None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def base_state(row: dict[str, Any]) -> str:
    """A submission's conversational state from its OWN stored data (no Gmail):
    ``closed`` / ``in_progress`` / ``new``. The frontend overlays the live reply
    state (reply-owed / waiting-on-them) when the base is ``in_progress`` — a
    ``new`` (untouched) row stays New, a ``closed`` row stays Closed."""
    if row.get("closed_at"):
        return "closed"
    if row.get("last_activity_at") or (row.get("comment_count") or 0):
        return "in_progress"
    return "new"


class SubmissionStore(Protocol):
    async def create_all(self) -> None: ...
    async def capture(
        self, form_slug: str, submission_token: str, payload: dict[str, Any], *, status: str,
        duplicate_of: Optional[str] = None,
    ) -> Captured: ...
    async def find_recent_duplicate(
        self, form_slug: str, email: str, *, within_seconds: int,
        scope_key: Optional[str] = None, scope_value: Optional[str] = None,
    ) -> Optional[dict[str, Any]]: ...
    async def mark_completed(
        self, submission_id: str, result: dict[str, Any], *,
        auto_close_reason: Optional[str] = None,
    ) -> None: ...
    async def mark_failed(self, submission_id: str, *, status: str, error: str) -> None: ...
    # Phase 1 (worker) operations:
    async def claim_batch(self, limit: int, *, lease_seconds: int = 900) -> list[Claimed]: ...
    async def mark_retry(
        self, submission_id: str, *, attempt_count: int, next_attempt_at: datetime, error: str
    ) -> None: ...
    async def save_progress(self, submission_id: str, progress: dict[str, Any]) -> None: ...
    # Phase 2 (ops view) operations:
    async def list_submissions(
        self, *, status: Optional[str] = None, form: Optional[str] = None, limit: int = 200
    ) -> list[dict[str, Any]]: ...
    async def get_submission(self, submission_id: str) -> Optional[dict[str, Any]]: ...
    async def counts_by_status(self) -> dict[str, int]: ...
    async def submissions_by_month(self) -> list[dict[str, Any]]: ...
    async def open_review_count(self) -> int: ...
    async def list_open_review(self, *, limit: int = 25) -> list[dict[str, Any]]: ...
    async def redrive(self, submission_id: str, *, acted_by: Optional[str] = None) -> bool: ...
    async def set_delivery_overrides(
        self, submission_id: str, overrides: dict[str, Any], *, acted_by: Optional[str] = None
    ) -> bool: ...
    async def discard(
        self, submission_id: str, *, acted_by: Optional[str] = None,
        reason: Optional[str] = None,
    ) -> bool: ...
    # Intake-receipt redesign (2026-07-27):
    async def set_receipt_id(self, submission_id: str, receipt_id: str) -> None: ...
    async def list_all_for_receipts(
        self, *, limit: int = 500, offset: int = 0
    ) -> list[dict[str, Any]]: ...
    async def find_ids_by_tokens(
        self, tokens: list[str]
    ) -> dict[str, dict[str, Any]]: ...
    async def set_notes(
        self, submission_id: str, notes: str, *, acted_by: Optional[str] = None
    ) -> bool: ...
    async def set_resolved(
        self, submission_id: str, resolved: bool, *, acted_by: Optional[str] = None
    ) -> bool: ...
    async def set_request_status(
        self, submission_id: str, request_status: str, *, acted_by: Optional[str] = None
    ) -> bool: ...
    # Collaboration (2026-07-22): comments, activity, close/reopen, presence.
    async def add_comment(
        self, submission_id: str, *, author: str, author_name: str, body: str
    ) -> Optional[dict[str, Any]]: ...
    async def list_comments(self, submission_id: str) -> list[dict[str, Any]]: ...
    # Generalized record discussion (2026-07-23) — keyed by (parent_type,
    # parent_id); used by the session tools' Partner/Funder Discussion pane.
    async def add_record_comment(
        self, parent_type: str, parent_id: str, *,
        author: str, author_name: str, body: str,
    ) -> dict[str, Any]: ...
    async def list_record_comments(
        self, parent_type: str, parent_id: str
    ) -> list[dict[str, Any]]: ...
    # Per-user preferences (F3) — one small JSON value per (user, key).
    async def get_user_preference(self, user_id: str, key: str) -> Optional[Any]: ...
    async def set_user_preference(self, user_id: str, key: str, value: Any) -> None: ...
    async def list_user_preferences(self, user_id: str, prefix: str) -> list[tuple[str, Any, Any]]: ...
    async def delete_user_preference(self, user_id: str, key: str) -> None: ...
    async def add_activity(
        self, submission_id: str, *, kind: str, actor: Optional[str],
        actor_name: Optional[str], summary: str, bump: bool = True,
    ) -> None: ...
    async def list_activity(
        self, submission_id: str, *, limit: int = 100
    ) -> list[dict[str, Any]]: ...
    async def close_submission(
        self, submission_id: str, *, reason: str, note: str = "",
        closed_by: str, closed_by_name: str,
    ) -> bool: ...
    async def reopen_submission(
        self, submission_id: str, *, acted_by: Optional[str] = None
    ) -> bool: ...
    async def record_presence(
        self, submission_id: str, *, user_name: str, display_name: str
    ) -> None: ...
    async def recent_presence(
        self, submission_id: str, *, exclude: str, within_seconds: int = 900
    ) -> list[dict[str, Any]]: ...
    # Gmail thread anchoring (v0.110.0):
    async def add_thread_id(self, submission_id: str, thread_id: str) -> bool: ...
    async def existing_tokens(self, form_slug: str, tokens: list[str]) -> set[str]: ...
    async def known_gmail_threads(self, thread_ids: list[str]) -> set[str]: ...
    async def submissions_for_threads(
        self, thread_ids: list[str]
    ) -> list[dict[str, Any]]: ...
    async def metrics(self) -> dict[str, Any]: ...
    async def ping(self) -> bool: ...
    # Worker liveness (P1-6):
    async def heartbeat(self, switches: Optional[dict[str, Any]] = None) -> None: ...

    async def worker_report(self) -> Optional[dict[str, Any]]: ...
    async def dispose(self) -> None: ...


def _normalize_url(database_url: str) -> str:
    """SQLAlchemy async (asyncpg) URL with libpq-only query params removed.

    asyncpg rejects ``sslmode``/``channel_binding`` (they are psycopg/libpq
    options, and DigitalOcean's managed URL includes ``?sslmode=require``); SSL is
    configured via ``connect_args`` in :func:`make_async_engine` instead.
    """
    url = database_url
    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://") and "+asyncpg" not in url:
        url = "postgresql+asyncpg://" + url[len("postgresql://"):]
    parts = urlsplit(url)
    kept = [
        (k, v)
        for k, v in parse_qsl(parts.query)
        if k not in ("sslmode", "channel_binding")
    ]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(kept), parts.fragment))


def _connect_args(database_url: str) -> dict:
    """Enable an encrypted connection (no CA verification — like sslmode=require)
    when the URL asked for SSL, as DigitalOcean managed Postgres does."""
    sslmode = dict(parse_qsl(urlsplit(database_url).query)).get("sslmode")
    if sslmode in (None, "disable", "allow"):
        return {}
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return {"ssl": context}


def make_async_engine(database_url: str, **kwargs):
    """Async engine for a libpq-style URL, handling driver + SSL coercion.
    Shared by the store and Alembic so both connect identically."""
    return create_async_engine(
        _normalize_url(database_url),
        pool_pre_ping=True,
        connect_args=_connect_args(database_url),
        **kwargs,
    )


# --- One connection pool per process (item 79, 11-11-26) ---------------------
# Every store used to build its own engine, so each process held up to twelve
# pools, and a pool keeps a connection open once it has used one. Production's
# database allows 22 application connections; the web and the worker sat near
# it at rest, and a deploy's new container found none free (11-12-26 02:56 UTC,
# rolled back). Stores now borrow ONE engine per database and event loop.
#
# Per loop, because asyncpg connections belong to the loop that opened them:
# the boot-time settings read runs on its own loop (core/boot_overrides) and
# pytest gives every test one. A store's own ``dispose`` leaves the shared pool
# alone, since several stores are built and disposed per request;
# ``dispose_shared_engines`` closes it, from the lifespan, the worker's exit
# and the end of the boot read.
SHARED_POOL_SIZE = 5
SHARED_MAX_OVERFLOW = 5
_shared: dict[str, Any] = {}
_shared_loop: Any = None


def _shared_for(database_url: str):
    """The shared engine for ``database_url`` on the running loop."""
    global _shared_loop
    loop = asyncio.get_running_loop()
    if _shared_loop is not loop:
        # Engines of an earlier loop are dropped, not disposed: their
        # connections belong to that loop (only tests and the boot read,
        # which disposes its own, ever change loops).
        _shared.clear()
        _shared_loop = loop
    engine = _shared.get(database_url)
    if engine is None:
        engine = make_async_engine(
            database_url, pool_size=SHARED_POOL_SIZE, max_overflow=SHARED_MAX_OVERFLOW
        )
        _shared[database_url] = engine
    return engine


class SharedEngine:
    """What a store holds as ``_engine``: ``begin`` and ``connect`` reach the
    shared engine for the running loop; ``dispose`` is a no-op."""

    def __init__(self, database_url: str) -> None:
        self.url = database_url

    def begin(self):
        return _shared_for(self.url).begin()

    def connect(self):
        return _shared_for(self.url).connect()

    async def dispose(self) -> None:
        return None


def shared_engine(database_url: str) -> SharedEngine:
    """The engine a store should hold: one shared pool per process."""
    return SharedEngine(database_url)


async def dispose_shared_engines() -> None:
    """Close the shared pools of the running loop. Safe when there are none."""
    global _shared_loop
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    engines = list(_shared.values()) if _shared_loop is loop else []
    _shared.clear()
    _shared_loop = None
    for engine in engines:
        await engine.dispose()


class PostgresStore:
    """Postgres-backed :class:`SubmissionStore`."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def create_all(self) -> None:
        """Create the table if absent. Phase-0 convenience; Phase 1 moves schema
        management to Alembic (the migration already mirrors this table)."""
        async with self._engine.begin() as conn:
            await conn.run_sync(metadata.create_all)

    async def capture(
        self, form_slug: str, submission_token: str, payload: dict[str, Any], *, status: str,
        duplicate_of: Optional[str] = None,
    ) -> Captured:
        now = _now()
        stmt = (
            pg_insert(submission)
            .values(
                id=str(uuid.uuid4()),
                form_slug=form_slug,
                submission_token=submission_token,
                payload=payload,
                status=status,
                duplicate_of=duplicate_of,
                received_at=now,
                updated_at=now,
            )
            .on_conflict_do_nothing(index_elements=["form_slug", "submission_token"])
            .returning(submission.c.id)
        )
        async with self._engine.begin() as conn:
            inserted = (await conn.execute(stmt)).first()
            if inserted is not None:
                return Captured(id=inserted[0], is_new=True, status=status, result=None)
            # Conflict: a row already exists for this (form, token) — idempotent replay.
            existing = (
                await conn.execute(
                    select(submission.c.id, submission.c.status, submission.c.result).where(
                        submission.c.form_slug == form_slug,
                        submission.c.submission_token == submission_token,
                    )
                )
            ).first()
            return Captured(id=existing[0], is_new=False, status=existing[1], result=existing[2])

    async def find_recent_duplicate(
        self, form_slug: str, email: str, *, within_seconds: int,
        scope_key: Optional[str] = None, scope_value: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        """The most recent PRIOR submission of this form from this email inside
        the window, or None.

        Matching is form + email: the two real cases (2026-07-17 and
        2026-07-27) differed in their free-text answers, so comparing payloads
        would have missed both — a client re-filling the form is *editing*, not
        repeating. The token idempotency check already covers a literal re-send
        of one form session; this catches a fresh one.

        ``scope_key``/``scope_value`` narrow it with ONE more payload key, when
        the form says so (``FormSpec.duplicate_scope_key``). Event registration
        sets it to the event: two sign-ups from one address on one day are two
        different sessions, and holding the second was a live defect — the
        visitor saw a normal thank-you and no registration was ever created. A
        repeat for the SAME event still holds, which is the case the guard is
        for.

        Spam, already-held duplicates and staff-discarded rows don't count as a
        prior submission (see ``_NOT_A_PRIOR_SUBMISSION``), so a third
        submission is measured against the original rather than its own sibling.
        """
        if not email or within_seconds <= 0:
            return None
        # A form that declares a scope but whose payload carries no value for it
        # must NOT silently fall back to the broad match — that is the defect,
        # not the fix. No value, no hold.
        if scope_key and not scope_value:
            return None
        cutoff = _now() - timedelta(seconds=within_seconds)
        async with self._engine.connect() as conn:
            row = (
                await conn.execute(
                    select(
                        submission.c.id,
                        submission.c.received_at,
                        submission.c.status,
                        submission.c.payload,
                    )
                    .where(
                        submission.c.form_slug == form_slug,
                        func.lower(submission.c.payload["email"].astext) == email.lower(),
                        submission.c.received_at >= cutoff,
                        submission.c.status.notin_(_NOT_A_PRIOR_SUBMISSION),
                        *(
                            [submission.c.payload[scope_key].astext == scope_value]
                            if scope_key
                            else []
                        ),
                    )
                    .order_by(submission.c.received_at.desc())
                    .limit(1)
                )
            ).first()
        return dict(row._mapping) if row is not None else None

    async def mark_completed(
        self, submission_id: str, result: dict[str, Any], *,
        auto_close_reason: Optional[str] = None,
    ) -> None:
        """Mark a submission delivered. When ``auto_close_reason`` is given (a
        record-creating form that needs no admin follow-up), the same write also
        CLOSES it (resolved + closed, actor "system") so it leaves the open
        queue — atomically, so it is never briefly completed-but-open."""
        now = _now()
        values: dict[str, Any] = dict(
            status=STATUS_COMPLETED, result=result, processed_at=now, updated_at=now
        )
        if auto_close_reason:
            values.update(
                closed_at=now, closed_by="system", close_reason=auto_close_reason,
                resolved_at=now, resolved_by="system", request_status="Closed",
            )
        async with self._engine.begin() as conn:
            await conn.execute(
                update(submission).where(submission.c.id == submission_id).values(**values)
            )
            if auto_close_reason:
                await conn.execute(
                    submission_activity.insert().values(
                        id=str(uuid.uuid4()), submission_id=submission_id,
                        kind=ACT_CLOSED, actor="system", actor_name="System",
                        summary=f"Closed automatically — {auto_close_reason}",
                        created_at=now,
                    )
                )

    async def mark_failed(self, submission_id: str, *, status: str, error: str) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                update(submission)
                .where(submission.c.id == submission_id)
                .values(status=status, last_error=(error or "")[:2000], updated_at=_now())
            )

    async def claim_batch(self, limit: int, *, lease_seconds: int = 900) -> list[Claimed]:
        """Atomically claim up to ``limit`` due submissions for delivery.

        ``FOR UPDATE SKIP LOCKED`` makes concurrent workers safe — each row is
        handed to exactly one worker. Claimed rows move to ``processing`` with a
        lease (``locked_until``).

        A claim picks up two kinds of rows: (a) pending/retry rows that are due,
        and (b) ``processing`` rows whose lease has expired (or is NULL) — these
        were stranded by a worker that died mid-delivery, and reclaiming them is
        safe because delivery is resumable.
        """
        now = _now()
        lease_until = now + timedelta(seconds=lease_seconds)
        due = (
            select(submission.c.id)
            .where(
                or_(
                    and_(
                        submission.c.status.in_(CLAIMABLE),
                        or_(
                            submission.c.next_attempt_at.is_(None),
                            submission.c.next_attempt_at <= now,
                        ),
                    ),
                    and_(
                        submission.c.status == STATUS_PROCESSING,
                        or_(
                            submission.c.locked_until.is_(None),
                            submission.c.locked_until <= now,
                        ),
                    ),
                )
            )
            .order_by(submission.c.received_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        stmt = (
            update(submission)
            .where(submission.c.id.in_(due.scalar_subquery()))
            .values(status=STATUS_PROCESSING, locked_until=lease_until, updated_at=now)
            .returning(
                submission.c.id,
                submission.c.form_slug,
                submission.c.submission_token,
                submission.c.payload,
                submission.c.progress,
                submission.c.attempt_count,
                submission.c.delivery_overrides,
                submission.c.received_at,
            )
        )
        async with self._engine.begin() as conn:
            rows = (await conn.execute(stmt)).all()
        return [
            Claimed(
                id=r[0], form_slug=r[1], submission_token=r[2],
                payload=r[3], progress=r[4], attempt_count=r[5], overrides=r[6],
                received_at=r[7],
            )
            for r in rows
        ]

    async def mark_retry(
        self, submission_id: str, *, attempt_count: int, next_attempt_at: datetime, error: str
    ) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                update(submission)
                .where(submission.c.id == submission_id)
                .values(
                    status=STATUS_RETRY,
                    attempt_count=attempt_count,
                    next_attempt_at=next_attempt_at,
                    last_error=(error or "")[:2000],
                    updated_at=_now(),
                )
            )

    async def save_progress(self, submission_id: str, progress: dict[str, Any]) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                update(submission)
                .where(submission.c.id == submission_id)
                .values(progress=progress, updated_at=_now())
            )

    async def list_submissions(
        self, *, status: Optional[str] = None, form: Optional[str] = None, limit: int = 200
    ) -> list[dict[str, Any]]:
        query = (
            select(
                submission.c.id,
                submission.c.form_slug,
                submission.c.submission_token,
                submission.c.status,
                submission.c.attempt_count,
                submission.c.last_error,
                submission.c.payload["email"].astext.label("email"),
                # The submitter's name and company, so Submission Admin's
                # search box can find a person by name (found 10-19-26:
                # "Registrant" matched nothing although four rows existed).
                submission.c.payload["first_name"].astext.label("first_name"),
                submission.c.payload["last_name"].astext.label("last_name"),
                submission.c.payload["company"].astext.label("company"),
                submission.c.notes,
                submission.c.resolved_at,
                submission.c.resolved_by,
                submission.c.request_status,
                submission.c.closed_at,
                submission.c.closed_by,
                submission.c.close_reason,
                submission.c.last_activity_at,
                submission.c.last_activity_by,
                submission.c.received_at,
                submission.c.processed_at,
                submission.c.next_attempt_at,
                select(func.count())
                .select_from(submission_comment)
                .where(submission_comment.c.submission_id == submission.c.id)
                .scalar_subquery()
                .label("comment_count"),
            )
            .order_by(submission.c.received_at.desc())
            .limit(limit)
        )
        if status:
            query = query.where(submission.c.status == status)
        if form:
            query = query.where(submission.c.form_slug == form)
        async with self._engine.begin() as conn:
            rows = (await conn.execute(query)).mappings().all()
        return [dict(r) for r in rows]

    async def get_submission(self, submission_id: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            row = (
                await conn.execute(
                    select(submission).where(submission.c.id == submission_id)
                )
            ).mappings().first()
        return dict(row) if row else None

    async def counts_by_status(self) -> dict[str, int]:
        async with self._engine.begin() as conn:
            rows = (
                await conn.execute(
                    select(submission.c.status, func.count().label("n")).group_by(
                        submission.c.status
                    )
                )
            ).all()
        return {r[0]: r[1] for r in rows}

    async def submissions_by_month(self) -> list[dict[str, Any]]:
        """Submission counts grouped by received-at month (``YYYY-MM``), for the
        analytics 'submissions per month' trend (Phase D). Postgres date format."""
        month = func.to_char(submission.c.received_at, "YYYY-MM")
        async with self._engine.begin() as conn:
            rows = (
                await conn.execute(
                    select(month.label("m"), func.count().label("n")).group_by(month)
                )
            ).all()
        return [{"month": r.m, "count": r.n} for r in rows if r.m]

    async def open_review_count(self) -> int:
        """How many submissions are awaiting processing (see
        ``OPEN_REVIEW_STATUSES``) — the portal Submission-Admin tile badge."""
        async with self._engine.begin() as conn:
            n = (
                await conn.execute(
                    select(func.count())
                    .select_from(submission)
                    .where(submission.c.closed_at.is_(None))
                    .where(submission.c.status.in_(OPEN_REVIEW_STATUSES))
                )
            ).scalar()
        return int(n or 0)

    async def list_open_review(self, *, limit: int = 25) -> list[dict[str, Any]]:
        """The oldest open awaiting-processing submissions (the analytics
        attention metric's row list)."""
        query = (
            select(
                submission.c.id,
                submission.c.form_slug,
                submission.c.status,
                submission.c.received_at,
                submission.c.payload["email"].astext.label("email"),
            )
            .where(submission.c.closed_at.is_(None))
            .where(submission.c.status.in_(OPEN_REVIEW_STATUSES))
            .order_by(submission.c.received_at.asc())
            .limit(limit)
        )
        async with self._engine.begin() as conn:
            rows = (await conn.execute(query)).mappings().all()
        return [dict(r) for r in rows]

    async def redrive(self, submission_id: str, *, acted_by: Optional[str] = None) -> bool:
        """Re-queue a submission: back to pending, due now, fresh attempt budget.
        The worker re-runs it from saved ``progress`` (no duplication).

        Guarded (P1-11): only ``needs_attention`` / ``retry`` /
        ``held_honeypot`` / ``held_review`` / ``held_duplicate`` /
        ``held_company`` / ``discarded`` rows may be
        re-driven (held_honeypot = the honeypot false-positive recovery;
        held_review = staff APPROVING an inbound info@ email — delivery
        creates the CRM records; held_duplicate = staff judging a near-duplicate
        to be a genuine second request; discarded = undoing a mistaken discard,
        which the /ops UI has offered since v0.106.0 but this guard used to
        refuse). Redriving a ``completed`` row would re-deliver (duplicate
        Normal audit record + re-run side effects); redriving a
        ``processing`` row would race the live worker's ``save_progress``
        into duplicate creates.
        """
        async with self._engine.begin() as conn:
            result = await conn.execute(
                update(submission)
                .where(submission.c.id == submission_id)
                .where(
                    submission.c.status.in_(
                        (STATUS_NEEDS_ATTENTION, STATUS_RETRY, STATUS_HELD,
                         STATUS_HELD_REVIEW, STATUS_HELD_DUPLICATE, STATUS_HELD_COMPANY,
                         STATUS_HELD_MENTOR, STATUS_DISCARDED)
                    )
                )
                .values(
                    status=STATUS_PENDING,
                    next_attempt_at=None,
                    attempt_count=0,
                    acted_by=acted_by,
                    # Re-driving returns the row to the ACTIVE queue: an
                    # undo-discard (or re-driving a closed failure) must also
                    # reopen it, or it would deliver while reading "closed".
                    closed_at=None, closed_by=None, close_reason=None, close_note=None,
                    resolved_at=None, resolved_by=None,
                    updated_at=_now(),
                )
            )
        return result.rowcount > 0

    async def set_delivery_overrides(
        self, submission_id: str, overrides: dict[str, Any], *, acted_by: Optional[str] = None
    ) -> bool:
        """Record staff-supplied values to merge over the payload at delivery.

        Only a ``held_company`` or ``held_mentor`` row takes them — the
        resolutions are the only things that write here, and a row in any
        other state has nothing to resolve. The caller redrives afterwards.
        """
        async with self._engine.begin() as conn:
            result = await conn.execute(
                update(submission)
                .where(submission.c.id == submission_id)
                .where(submission.c.status.in_((STATUS_HELD_COMPANY, STATUS_HELD_MENTOR)))
                .values(delivery_overrides=overrides, acted_by=acted_by, updated_at=_now())
            )
        return result.rowcount > 0

    async def set_notes(
        self, submission_id: str, notes: str, *, acted_by: Optional[str] = None
    ) -> bool:
        """Save the staff triage notes for a submission (Submission Admin)."""
        async with self._engine.begin() as conn:
            result = await conn.execute(
                update(submission)
                .where(submission.c.id == submission_id)
                .values(notes=notes, acted_by=acted_by, updated_at=_now())
            )
        return result.rowcount > 0

    async def set_resolved(
        self, submission_id: str, resolved: bool, *, acted_by: Optional[str] = None
    ) -> bool:
        """Mark a submission resolved (or reopen it). A staff workflow marker,
        independent of the delivery status — the /ops grid defaults to open."""
        async with self._engine.begin() as conn:
            result = await conn.execute(
                update(submission)
                .where(submission.c.id == submission_id)
                .values(
                    resolved_at=_now() if resolved else None,
                    resolved_by=acted_by if resolved else None,
                    updated_at=_now(),
                )
            )
        return result.rowcount > 0

    async def set_request_status(
        self, submission_id: str, request_status: str, *, acted_by: Optional[str] = None
    ) -> bool:
        """Set the staff request status (New / In Progress / Responded / Closed).
        The router validates the value and handles the CRM write-through."""
        async with self._engine.begin() as conn:
            result = await conn.execute(
                update(submission)
                .where(submission.c.id == submission_id)
                .values(
                    request_status=request_status, acted_by=acted_by, updated_at=_now()
                )
            )
        return result.rowcount > 0

    async def _bump_activity(self, conn, submission_id: str, actor: Optional[str]) -> None:
        """Stamp last_activity_at/by — the grid's collision signal. Called for
        staff-meaningful events only (comments, replies, status changes); NOT
        for system delivery/inbound (those live in the feed only)."""
        await conn.execute(
            update(submission)
            .where(submission.c.id == submission_id)
            .values(last_activity_at=_now(), last_activity_by=actor, updated_at=_now())
        )

    async def add_comment(
        self, submission_id: str, *, author: str, author_name: str, body: str
    ) -> Optional[dict[str, Any]]:
        """Append an attributed comment to the internal discussion + bump the
        collision signal. Returns the new comment (None if the submission is
        gone)."""
        now = _now()
        cid = str(uuid.uuid4())
        async with self._engine.begin() as conn:
            exists = (
                await conn.execute(
                    select(submission.c.id).where(submission.c.id == submission_id)
                )
            ).first()
            if exists is None:
                return None
            await conn.execute(
                submission_comment.insert().values(
                    id=cid, submission_id=submission_id, author=author,
                    author_name=author_name, body=body, created_at=now,
                )
            )
            await self._bump_activity(conn, submission_id, author)
        return {
            "id": cid, "author": author, "author_name": author_name,
            "body": body, "created_at": now,
        }

    async def list_comments(self, submission_id: str) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            rows = (
                await conn.execute(
                    select(submission_comment)
                    .where(submission_comment.c.submission_id == submission_id)
                    .order_by(submission_comment.c.created_at)
                )
            ).mappings().all()
        return [dict(r) for r in rows]

    async def add_record_comment(
        self, parent_type: str, parent_id: str, *,
        author: str, author_name: str, body: str,
    ) -> dict[str, Any]:
        """Append an attributed comment to a record's staff-internal discussion.
        Unlike ``add_comment`` there is no parent row to check (the parent lives
        in the CRM, not here) — the caller has already read it AS THE USER, which
        is the ACL gate — so this always inserts and returns the new comment."""
        now = _now()
        cid = str(uuid.uuid4())
        async with self._engine.begin() as conn:
            await conn.execute(
                record_comment.insert().values(
                    id=cid, parent_type=parent_type, parent_id=parent_id,
                    author=author, author_name=author_name, body=body,
                    created_at=now,
                )
            )
        return {
            "id": cid, "author": author, "author_name": author_name,
            "body": body, "created_at": now,
        }

    async def list_record_comments(
        self, parent_type: str, parent_id: str
    ) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            rows = (
                await conn.execute(
                    select(record_comment)
                    .where(record_comment.c.parent_type == parent_type)
                    .where(record_comment.c.parent_id == parent_id)
                    .order_by(record_comment.c.created_at)
                )
            ).mappings().all()
        return [dict(r) for r in rows]

    async def get_user_preference(self, user_id: str, key: str) -> Optional[Any]:
        async with self._engine.begin() as conn:
            row = (
                await conn.execute(
                    select(user_preference.c.value)
                    .where(user_preference.c.user_id == user_id)
                    .where(user_preference.c.pref_key == key)
                )
            ).first()
        return row[0] if row else None

    async def set_user_preference(self, user_id: str, key: str, value: Any) -> None:
        stmt = pg_insert(user_preference).values(
            user_id=user_id, pref_key=key, value=value, updated_at=_now(),
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=[user_preference.c.user_id, user_preference.c.pref_key],
            set_={"value": stmt.excluded.value, "updated_at": stmt.excluded.updated_at},
        )
        async with self._engine.begin() as conn:
            await conn.execute(stmt)

    async def list_user_preferences(self, user_id: str, prefix: str) -> list[tuple[str, Any, Any]]:
        """The member's preferences whose key starts with ``prefix``, as
        (key, value, updated_at): the Edit pop-up's drafts (UI-28)."""
        async with self._engine.begin() as conn:
            rows = (
                await conn.execute(
                    select(user_preference.c.pref_key, user_preference.c.value, user_preference.c.updated_at)
                    .where(user_preference.c.user_id == user_id)
                    .where(user_preference.c.pref_key.like(prefix.replace("%", "") + "%"))
                    .order_by(user_preference.c.updated_at.desc())
                )
            ).all()
        return [(r[0], r[1], r[2]) for r in rows]

    async def delete_user_preference(self, user_id: str, key: str) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                user_preference.delete()
                .where(user_preference.c.user_id == user_id)
                .where(user_preference.c.pref_key == key)
            )

    async def add_activity(
        self, submission_id: str, *, kind: str, actor: Optional[str],
        actor_name: Optional[str], summary: str, bump: bool = True,
    ) -> None:
        """Write one activity-feed entry. ``bump`` stamps the collision signal
        (staff events); pass bump=False for system events (submitted/delivered/
        inbound) so an untouched submission still reads as New."""
        now = _now()
        async with self._engine.begin() as conn:
            await conn.execute(
                submission_activity.insert().values(
                    id=str(uuid.uuid4()), submission_id=submission_id, kind=kind,
                    actor=actor, actor_name=actor_name, summary=summary, created_at=now,
                )
            )
            if bump and actor and actor != "system":
                await self._bump_activity(conn, submission_id, actor)

    async def list_activity(
        self, submission_id: str, *, limit: int = 100
    ) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            rows = (
                await conn.execute(
                    select(submission_activity)
                    .where(submission_activity.c.submission_id == submission_id)
                    .order_by(submission_activity.c.created_at.desc())
                    .limit(limit)
                )
            ).mappings().all()
        return [dict(r) for r in rows]

    async def close_submission(
        self, submission_id: str, *, reason: str, note: str = "",
        closed_by: str, closed_by_name: str,
    ) -> bool:
        """The single terminal action: set closed_* + resolved_* +
        request_status="Closed" in one write so queue, resolved flag, and the
        CRM carrier never drift. The CRM write-through is the router's job."""
        now = _now()
        async with self._engine.begin() as conn:
            result = await conn.execute(
                update(submission)
                .where(submission.c.id == submission_id)
                .values(
                    closed_at=now, closed_by=closed_by, close_reason=reason,
                    close_note=note or None,
                    resolved_at=now, resolved_by=closed_by,
                    request_status="Closed",
                    last_activity_at=now, last_activity_by=closed_by,
                    updated_at=now,
                )
            )
            if result.rowcount:
                await conn.execute(
                    submission_activity.insert().values(
                        id=str(uuid.uuid4()), submission_id=submission_id,
                        kind=ACT_CLOSED, actor=closed_by, actor_name=closed_by_name,
                        summary=f"Closed — {reason}" + (f" · {note}" if note else ""),
                        created_at=now,
                    )
                )
        return result.rowcount > 0

    async def reopen_submission(
        self, submission_id: str, *, acted_by: Optional[str] = None
    ) -> bool:
        """Undo Close (staff, or automatic on an anchored inbound reply): clears
        closed_* + resolved_* so it re-enters the open queue."""
        now = _now()
        async with self._engine.begin() as conn:
            result = await conn.execute(
                update(submission)
                .where(submission.c.id == submission_id)
                .where(submission.c.closed_at.isnot(None))
                .values(
                    closed_at=None, closed_by=None, close_reason=None, close_note=None,
                    resolved_at=None, resolved_by=None,
                    last_activity_at=now, last_activity_by=acted_by,
                    updated_at=now,
                )
            )
            if result.rowcount:
                await conn.execute(
                    submission_activity.insert().values(
                        id=str(uuid.uuid4()), submission_id=submission_id,
                        kind=ACT_REOPENED, actor=acted_by or "system",
                        actor_name=acted_by or "system",
                        summary="Reopened" + ("" if acted_by else " — the submitter replied"),
                        created_at=now,
                    )
                )
        return result.rowcount > 0

    async def record_presence(
        self, submission_id: str, *, user_name: str, display_name: str
    ) -> None:
        """Upsert this admin's last view of the submission (presence cue)."""
        now = _now()
        async with self._engine.begin() as conn:
            stmt = pg_insert(submission_presence).values(
                submission_id=submission_id, user_name=user_name,
                display_name=display_name, viewed_at=now,
            )
            await conn.execute(
                stmt.on_conflict_do_update(
                    index_elements=["submission_id", "user_name"],
                    set_={"viewed_at": stmt.excluded.viewed_at,
                          "display_name": stmt.excluded.display_name},
                )
            )

    async def recent_presence(
        self, submission_id: str, *, exclude: str, within_seconds: int = 900
    ) -> list[dict[str, Any]]:
        """Other admins who viewed this submission recently (newest first) — the
        'Bob viewed 4 min ago' line. Excludes the caller."""
        cutoff = _now() - timedelta(seconds=within_seconds)
        async with self._engine.begin() as conn:
            rows = (
                await conn.execute(
                    select(submission_presence)
                    .where(submission_presence.c.submission_id == submission_id)
                    .where(submission_presence.c.user_name != exclude)
                    .where(submission_presence.c.viewed_at >= cutoff)
                    .order_by(submission_presence.c.viewed_at.desc())
                )
            ).mappings().all()
        return [dict(r) for r in rows]

    async def add_thread_id(self, submission_id: str, thread_id: str) -> bool:
        """Anchor a Gmail thread to a submission (recorded after each /ops send;
        also at inbound capture). Appends to the ``thread_ids`` JSON list,
        skipping duplicates."""
        if not thread_id:
            return False
        async with self._engine.begin() as conn:
            row = (
                await conn.execute(
                    select(submission.c.thread_ids).where(submission.c.id == submission_id)
                )
            ).first()
            if row is None:
                return False
            threads = list(row[0] or [])
            if thread_id in threads:
                return True
            threads.append(thread_id)
            await conn.execute(
                update(submission)
                .where(submission.c.id == submission_id)
                .values(thread_ids=threads, updated_at=_now())
            )
        return True

    async def existing_tokens(self, form_slug: str, tokens: list[str]) -> set[str]:
        """Which of these submission tokens already exist for the form — the
        inbound poller's cheap pre-check before fetching thread content."""
        if not tokens:
            return set()
        async with self._engine.begin() as conn:
            rows = (
                await conn.execute(
                    select(submission.c.submission_token).where(
                        submission.c.form_slug == form_slug,
                        submission.c.submission_token.in_(tokens),
                    )
                )
            ).all()
        return {r[0] for r in rows}

    async def known_gmail_threads(self, thread_ids: list[str]) -> set[str]:
        """Which of these Gmail thread ids are already anchored to ANY
        submission (``thread_ids`` membership). Keeps the inbound poller from
        capturing a submitter's REPLY to a conversation staff started from a
        form submission as if it were a brand-new request."""
        if not thread_ids:
            return set()
        conds = [submission.c.thread_ids.contains([t]) for t in thread_ids]
        async with self._engine.begin() as conn:
            rows = (
                await conn.execute(
                    select(submission.c.thread_ids).where(
                        submission.c.thread_ids.isnot(None), or_(*conds)
                    )
                )
            ).all()
        known: set[str] = set()
        wanted = set(thread_ids)
        for (threads,) in rows:
            known.update(t for t in (threads or []) if t in wanted)
        return known

    async def submissions_for_threads(
        self, thread_ids: list[str]
    ) -> list[dict[str, Any]]:
        """Submissions (id, closed_at, thread_ids) anchored to any of these
        Gmail threads — the inbound poller's input for auto-reopening a closed
        submission when the submitter replies on its thread."""
        if not thread_ids:
            return []
        conds = [submission.c.thread_ids.contains([t]) for t in thread_ids]
        async with self._engine.begin() as conn:
            rows = (
                await conn.execute(
                    select(
                        submission.c.id,
                        submission.c.closed_at,
                        submission.c.thread_ids,
                    ).where(submission.c.thread_ids.isnot(None), or_(*conds))
                )
            ).mappings().all()
        return [dict(r) for r in rows]

    async def discard(
        self, submission_id: str, *, acted_by: Optional[str] = None,
        reason: Optional[str] = None,
    ) -> bool:
        """Resolve a stuck submission manually: move it to the terminal
        ``discarded`` status so it leaves the worker queue and stops counting
        toward the needs-attention alert. Never touches a completed delivery.
        The row (payload, error, progress) is kept for audit.

        Intake-receipt redesign (2026-07-27): a discard is a BUSINESS
        DECISION, so it carries a required reason (the router enforces
        non-empty) and closes the row (closed_* + resolved_*) — the same
        fields the receipt engine reads to stamp who/when/why onto the CRM
        receipt."""
        now = _now()
        values: dict[str, Any] = dict(
            status=STATUS_DISCARDED,
            next_attempt_at=None,
            locked_until=None,
            acted_by=acted_by,
            updated_at=now,
        )
        if reason:
            values.update(
                closed_at=now, closed_by=acted_by, close_reason=reason,
                resolved_at=now, resolved_by=acted_by,
            )
        async with self._engine.begin() as conn:
            result = await conn.execute(
                update(submission)
                .where(submission.c.id == submission_id)
                .where(submission.c.status != STATUS_COMPLETED)
                .values(**values)
            )
        return result.rowcount > 0

    async def set_receipt_id(self, submission_id: str, receipt_id: str) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                update(submission)
                .where(submission.c.id == submission_id)
                .values(crm_receipt_id=receipt_id)
            )

    async def list_all_for_receipts(
        self, *, limit: int = 500, offset: int = 0
    ) -> list[dict[str, Any]]:
        """A page of rows carrying everything the receipt engine needs (the
        reconciliation sweep iterates these oldest-first)."""
        query = (
            select(
                submission.c.id,
                submission.c.form_slug,
                submission.c.submission_token,
                submission.c.status,
                submission.c.payload,
                submission.c.result,
                submission.c.last_error,
                submission.c.attempt_count,
                submission.c.progress,
                submission.c.acted_by,
                submission.c.closed_at,
                submission.c.closed_by,
                submission.c.close_reason,
                submission.c.close_note,
                submission.c.crm_receipt_id,
                submission.c.received_at,
            )
            .order_by(submission.c.received_at.asc(), submission.c.id.asc())
            .limit(limit)
            .offset(offset)
        )
        async with self._engine.begin() as conn:
            rows = (await conn.execute(query)).mappings().all()
        return [dict(r) for r in rows]

    async def find_ids_by_tokens(self, tokens: list[str]) -> dict[str, dict[str, Any]]:
        """token -> {id, form_slug, crm_receipt_id}, for the migration
        back-link (matching historical CRM receipts to app rows)."""
        if not tokens:
            return {}
        query = select(
            submission.c.submission_token,
            submission.c.id,
            submission.c.form_slug,
            submission.c.crm_receipt_id,
        ).where(submission.c.submission_token.in_(tokens))
        async with self._engine.begin() as conn:
            rows = (await conn.execute(query)).mappings().all()
        return {
            r["submission_token"]: {
                "id": r["id"], "form_slug": r["form_slug"],
                "crm_receipt_id": r["crm_receipt_id"],
            }
            for r in rows
        }

    async def metrics(self) -> dict[str, Any]:
        """Delivery health: counts, backlog, oldest-pending age, avg latency,
        stranded (lease-expired ``processing``) rows, worker-heartbeat age."""
        now = _now()
        async with self._engine.begin() as conn:
            counts = {
                r[0]: r[1]
                for r in (
                    await conn.execute(
                        select(submission.c.status, func.count()).group_by(submission.c.status)
                    )
                ).all()
            }
            oldest = (
                await conn.execute(
                    select(func.min(submission.c.received_at)).where(
                        submission.c.status.in_(CLAIMABLE)
                    )
                )
            ).scalar()
            avg_latency = (
                await conn.execute(
                    select(
                        func.avg(
                            func.extract(
                                "epoch", submission.c.processed_at - submission.c.received_at
                            )
                        )
                    ).where(submission.c.processed_at.isnot(None))
                )
            ).scalar()
            # Windowed latency (Phase 6, reliability review 2026-07-17): the
            # lifetime average above can never show THIS week's regression —
            # this one averages only the most recent completions.
            recent = (
                select(
                    func.extract(
                        "epoch", submission.c.processed_at - submission.c.received_at
                    ).label("latency")
                )
                .where(submission.c.processed_at.isnot(None))
                .order_by(submission.c.processed_at.desc())
                .limit(RECENT_LATENCY_WINDOW)
                .subquery()
            )
            recent_latency = (
                await conn.execute(select(func.avg(recent.c.latency)))
            ).scalar()
            # A ``processing`` row whose lease has expired = a worker died (or
            # crash-looped) mid-delivery. It will be reclaimed by the next claim
            # pass — but with no live worker it lingers invisibly unless counted
            # here (P1-6; also the visibility gap behind the P0-1 crash loop).
            stranded = (
                await conn.execute(
                    select(func.count())
                    .select_from(submission)
                    .where(submission.c.status == STATUS_PROCESSING)
                    .where(submission.c.locked_until.isnot(None))
                    .where(submission.c.locked_until < now)
                )
            ).scalar()
            # The ACTIONABLE failures: a failed delivery an admin has already
            # closed in the console (with a reason) is triaged — its machine
            # status stays ``needs_attention`` by design (delivery really did
            # fail and the status is not human-editable), so counting closed
            # rows made the alert un-clearable: one spam submission closed as
            # "No response needed" kept emailing admin@ every hour, pointing
            # them at a console whose default Open filter did not show it
            # (prod, 2026-06-30 → 2026-07-26). Alerting uses this number.
            needs_open = (
                await conn.execute(
                    select(func.count())
                    .select_from(submission)
                    .where(submission.c.status == STATUS_NEEDS_ATTENTION)
                    .where(submission.c.closed_at.is_(None))
                )
            ).scalar()
            beat = (
                await conn.execute(
                    select(worker_heartbeat.c.beat_at).where(
                        worker_heartbeat.c.id == WORKER_HEARTBEAT_ID
                    )
                )
            ).scalar()
        oldest_age = (now - oldest).total_seconds() if oldest else None
        return {
            "counts": counts,
            "needsAttention": counts.get(STATUS_NEEDS_ATTENTION, 0),
            "needsAttentionOpen": int(needs_open or 0),
            "backlog": counts.get(STATUS_PENDING, 0) + counts.get(STATUS_RETRY, 0),
            "oldestPendingAgeSeconds": oldest_age,
            "avgLatencySeconds": float(avg_latency) if avg_latency is not None else None,
            # Average over the last RECENT_LATENCY_WINDOW completions only.
            "recentAvgLatencySeconds": (
                float(recent_latency) if recent_latency is not None else None
            ),
            "stranded": int(stranded or 0),
            # None = the worker has never stamped (fresh env, or pre-0.78 schema).
            "workerHeartbeatAgeSeconds": (
                (now - beat).total_seconds() if beat is not None else None
            ),
        }

    async def heartbeat(self, switches: Optional[dict[str, Any]] = None) -> None:
        """Stamp worker liveness (one fixed row, upserted each loop iteration),
        with the switches the worker runs with when given."""
        values: dict[str, Any] = {"id": WORKER_HEARTBEAT_ID, "beat_at": _now()}
        if switches is not None:
            values["switches"] = switches
        async with self._engine.begin() as conn:
            stmt = pg_insert(worker_heartbeat).values(**values)
            update: dict[str, Any] = {"beat_at": stmt.excluded.beat_at}
            if switches is not None:
                update["switches"] = stmt.excluded.switches
            await conn.execute(
                stmt.on_conflict_do_update(
                    index_elements=[worker_heartbeat.c.id], set_=update,
                )
            )

    async def worker_report(self) -> Optional[dict[str, Any]]:
        """The last beat and the switches the worker reported with it:
        ``{"beatAt", "ageSeconds", "switches"}``, or None before any beat."""
        async with self._engine.connect() as conn:
            row = (await conn.execute(
                select(worker_heartbeat.c.beat_at, worker_heartbeat.c.switches)
                .where(worker_heartbeat.c.id == WORKER_HEARTBEAT_ID)
            )).first()
        if row is None:
            return None
        beat, switches = row
        return {
            "beatAt": beat.isoformat() if beat else None,
            "ageSeconds": (_now() - beat).total_seconds() if beat else None,
            "switches": switches,
        }

    async def ping(self) -> bool:
        """Liveness check for the database connection (``/healthz``)."""
        async with self._engine.connect() as conn:
            await conn.execute(select(1))
        return True

    async def dispose(self) -> None:
        await self._engine.dispose()


def make_store(settings: Settings) -> Optional[SubmissionStore]:
    """A store when a database is configured, else None (V1 in-memory behavior)."""
    if not settings.store_enabled:
        return None
    return PostgresStore(settings.database_url)
