"""The help agent's questions and answers (prds/training-app-plan.md § 6,
TR11, TR12; phase 5).

``training_help``: one row per question asked on a course step, with the
agent's answer and what it cost. Never the person who asked (TR12). The
month's spend is read from it against ``TRAINING_HELP_MONTHLY_BUDGET``.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0055_training_help"
down_revision = "0054_training_courses"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "training_help",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("course_id", sa.String(64), nullable=False),
        sa.Column("revision", sa.String(16), nullable=False),
        sa.Column("step", sa.String(32), nullable=False),
        sa.Column("question", sa.Text, nullable=False),
        sa.Column("answer", sa.Text, nullable=False, server_default=""),
        sa.Column("status", sa.String(16), nullable=False, server_default="answered"),
        sa.Column("cost", sa.Float, nullable=False, server_default="0"),
        sa.Column("asked_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_training_help_course", "training_help", ["course_id", "asked_at"])
    op.create_index("ix_training_help_asked", "training_help", ["asked_at"])


def downgrade() -> None:
    op.drop_index("ix_training_help_asked", table_name="training_help")
    op.drop_index("ix_training_help_course", table_name="training_help")
    op.drop_table("training_help")
