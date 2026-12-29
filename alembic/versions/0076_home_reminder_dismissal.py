"""The Reminders each member dismissed on the home page
(prds/164-dismiss-reminders-plan.md, task 3).

``home_reminder_dismissal``: one row per member per Reminder key, kept for
good; ``detail`` holds what was waiting in a staff queue at the dismissal.

Revision id: 0076_home_reminder_dismissal
Revises: 0074_member_registration
"""

import sqlalchemy as sa
from alembic import op

revision = "0076_home_reminder_dismissal"
down_revision = "0074_member_registration"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "home_reminder_dismissal",
        sa.Column("user_id", sa.String(64), primary_key=True),
        sa.Column("key", sa.String(200), primary_key=True),
        sa.Column("detail", sa.JSON),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("home_reminder_dismissal")
