"""The Training center, phase 2: retakes (prds/training-center-plan.md,
decision 6).

``training_completion`` gains ``attempt`` (every existing row is attempt 1)
and ``restarted_at`` (set when the member restarts the course from that
completion), and its unique key becomes (user, course, revision, attempt),
so a retake at the same revision records a second completion with its own
date.

The downgrade keeps one row per (user, course, revision), the highest
attempt (the newest, the date the report showed), drops the two columns and
restores the three-column key. The earlier attempts' rows are deleted: the
old key cannot hold them.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0060_training_attempt"
down_revision = "0059_password_link"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("training_completion",
                  sa.Column("attempt", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("training_completion",
                  sa.Column("restarted_at", sa.DateTime(timezone=True), nullable=True))
    op.drop_constraint("uq_training_completion", "training_completion", type_="unique")
    op.create_unique_constraint("uq_training_completion", "training_completion",
                                ["user_id", "course_id", "revision", "attempt"])


def downgrade() -> None:
    op.execute(
        "DELETE FROM training_completion t USING training_completion n "
        "WHERE n.user_id = t.user_id AND n.course_id = t.course_id "
        "AND n.revision = t.revision AND n.attempt > t.attempt")
    op.drop_constraint("uq_training_completion", "training_completion", type_="unique")
    op.create_unique_constraint("uq_training_completion", "training_completion",
                                ["user_id", "course_id", "revision"])
    op.drop_column("training_completion", "restarted_at")
    op.drop_column("training_completion", "attempt")
