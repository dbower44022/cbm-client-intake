"""Leads entered by hand (prds/155-new-lead-by-hand-plan.md, task 1).

``lead_by_hand``: one row per New lead form that was saved or is being saved.
The form's token is the key, so two presses of the button make one lead.

Revision id: 0080_lead_by_hand
Revises: 0079_list_columns
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0080_lead_by_hand"
down_revision = "0079_list_columns"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "lead_by_hand",
        sa.Column("token", sa.String(64), primary_key=True),
        sa.Column("claimed_by", sa.String(128)),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lead_id", sa.String(32)),
        sa.Column("answer", JSONB(none_as_null=True)),
    )


def downgrade() -> None:
    op.drop_table("lead_by_hand")
