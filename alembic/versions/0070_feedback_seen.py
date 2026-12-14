"""Feedback send, ruling FS7 (prds/feedback-send-plan.md).

``feedback_seen``: one row per member per Survey Response the member has
opened on a Feedback tab, or whose Reminder they dismissed. It takes the row
"New feedback from …" off the mentor's home page. Nothing else changes:
``feedback_send`` and ``survey_link`` keep their columns, and a reminder is a
``feedback_send`` row with the moment ``Reminder``.

Revision id: 0070_feedback_seen
Revises: 0069_central_history
"""

import sqlalchemy as sa
from alembic import op

revision = "0070_feedback_seen"
down_revision = "0069_central_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "feedback_seen",
        sa.Column("user_id", sa.String(64), primary_key=True),
        sa.Column("response_id", sa.String(32), primary_key=True),
        sa.Column("how", sa.String(16), nullable=False, server_default="opened"),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("feedback_seen")
