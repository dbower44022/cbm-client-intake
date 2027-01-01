"""Defects verified and repaired by a program, held on the central system
(prds/170-defect-resolution-plan.md, task 1).

``central_defect_run`` and ``central_defect_attempt``: the program's work and
what each attempt cost. ``central_defect_plan``, ``central_defect_repair`` and
``central_defect_picture``: the plans and the finished repairs with the
decision on each. ``central_defect_allowance``: one more run past the month's
limit. ``central_defect_key``: the program's key, by hash.

Revision id: 0090_defect_verification
Revises: 0083_central_templates
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0090_defect_verification"
down_revision = "0083_central_templates"
branch_labels = None
depends_on = None

PERSON = 128        # a chapter's id, a slash, and the person's user id there


def _when(name: str, nullable: bool = True) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=nullable)


def _id(name: str = "id", **kw) -> sa.Column:
    return sa.Column(name, sa.String(36), **kw)


def _decision() -> list[sa.Column]:
    return [_when("decided_at"), sa.Column("decided_by", sa.String(PERSON)), sa.Column("decided_by_name", sa.Text),
            sa.Column("comment", sa.Text)]


def upgrade() -> None:
    op.create_table(
        "central_defect_run",
        _id(primary_key=True),
        _id("report_id", nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("how", sa.String(16), nullable=False),
        _when("asked_at", False),
        sa.Column("asked_by", sa.String(PERSON)),
        sa.Column("asked_by_name", sa.Text),
        sa.Column("full_report", sa.Boolean, nullable=False),
        sa.Column("comment", sa.Text),
        _id("plan_id"),
        sa.Column("result", sa.String(32)),
        sa.Column("findings", JSONB(none_as_null=True)),
        sa.Column("stopped_why", sa.Text),
        _when("ended_at"),
    )
    op.create_index("ix_central_defect_run_report", "central_defect_run", ["report_id", "asked_at"])
    op.create_index("ix_central_defect_run_state", "central_defect_run", ["state"])
    op.create_table(
        "central_defect_attempt",
        _id(primary_key=True),
        _id("run_id", nullable=False),
        sa.Column("number", sa.Integer, nullable=False),
        sa.Column("lease_hash", sa.String(64), nullable=False),
        _when("started_at", False),
        _when("lease_until", False),
        sa.Column("month", sa.String(7), nullable=False),
        sa.Column("ceiling", sa.Numeric(10, 4), nullable=False),
        sa.Column("cost", sa.Numeric(10, 4)),
        sa.Column("one_more", sa.Boolean, nullable=False),
        _when("ended_at"),
        sa.Column("ended_how", sa.String(16)),
        sa.UniqueConstraint("lease_hash", name="uq_central_defect_attempt_lease"),
    )
    op.create_index("ix_central_defect_attempt_run", "central_defect_attempt", ["run_id"])
    op.create_index("ix_central_defect_attempt_month", "central_defect_attempt", ["month"])
    op.create_table(
        "central_defect_plan",
        _id(primary_key=True),
        _id("report_id", nullable=False),
        _id("run_id", nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("plan", JSONB, nullable=False),
        _when("made_at", False),
        *_decision(),
        sa.UniqueConstraint("report_id", "version", name="uq_central_defect_plan_version"),
    )
    op.create_table(
        "central_defect_repair",
        _id(primary_key=True),
        _id("report_id", nullable=False),
        _id("run_id", nullable=False),
        _id("plan_id", nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("branch", sa.Text, nullable=False),
        sa.Column("commit_id", sa.String(40), nullable=False),
        sa.Column("repair", JSONB, nullable=False),
        sa.Column("patch", sa.Text, nullable=False),
        _when("made_at", False),
        *_decision(),
        sa.UniqueConstraint("report_id", "version", name="uq_central_defect_repair_version"),
    )
    op.create_table(
        "central_defect_picture",
        _id(primary_key=True),
        _id("repair_id", nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("moment", sa.String(8), nullable=False),
        sa.Column("label", sa.Text, nullable=False),
        sa.Column("content_type", sa.String(32), nullable=False),
        sa.Column("data", sa.LargeBinary, nullable=False),
    )
    op.create_index("ix_central_defect_picture_repair", "central_defect_picture", ["repair_id"])
    op.create_table(
        "central_defect_allowance",
        _id(primary_key=True),
        sa.Column("month", sa.String(7), nullable=False),
        _when("given_at", False),
        sa.Column("given_by", sa.String(PERSON), nullable=False),
        sa.Column("given_by_name", sa.Text, nullable=False),
        _id("attempt_id"),
    )
    op.create_table(
        "central_defect_key",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("key_hash", sa.String(64), nullable=False),
        _when("created_at", False),
        _when("last_heard_at"),
        sa.Column("program_version", sa.Text),
    )


def downgrade() -> None:
    for table in ("key", "allowance", "picture", "repair", "plan", "attempt", "run"):
        op.drop_table(f"central_defect_{table}")
