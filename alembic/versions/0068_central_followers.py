"""Central services, phase 5 (prds/central-services-plan.md CS18, CS19).

``central_report_follower``, at the central system: who follows a triaged
report and who supports it, by chapter and the chapter's internal user id.
``reporting_dismissal``, at the chapter: the report Reminders each member has
dismissed, by the change that raised them.

Revision id: 0068_central_followers
Revises: 0067_central_triage
"""

import sqlalchemy as sa
from alembic import op

revision = "0068_central_followers"
down_revision = "0067_central_triage"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "central_report_follower",
        sa.Column("report_id", sa.String(36), primary_key=True),
        sa.Column("chapter_id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(64), primary_key=True),
        sa.Column("supports", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("followed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("supported_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_central_report_follower_person", "central_report_follower",
                    ["chapter_id", "user_id"])
    op.create_table(
        "reporting_dismissal",
        sa.Column("user_id", sa.String(64), primary_key=True),
        sa.Column("key", sa.String(200), primary_key=True),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("reporting_dismissal")
    op.drop_index("ix_central_report_follower_person", table_name="central_report_follower")
    op.drop_table("central_report_follower")
