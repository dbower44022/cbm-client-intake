"""The analytics upgrade, part 8: the Analytics agent (prds/analytics-upgrade-plan.md, AU9).

``analytics_agent_draft`` keeps each conversation a viewer has with the
agent: their words and its answers, its latest draft metric (the builder's
own form), and whether it was sent to the authors as a suggestion or saved.
A draft never saved or suggested is deleted 30 days after its last change.
``analytics_agent_spend`` keeps what each question cost, for the monthly
budget; it holds no words.

The downgrade drops both tables and everything in them.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0063_analytics_agent"
down_revision = "0062_analytics_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "analytics_agent_draft",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(128), nullable=False),
        sa.Column("user_name", sa.String(255)),
        sa.Column("title", sa.String(255), nullable=False, server_default=""),
        sa.Column("turns", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("draft", sa.Text()),
        sa.Column("status", sa.String(16), nullable=False, server_default="draft"),
        sa.Column("metric_key", sa.String(128)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_analytics_agent_draft_user", "analytics_agent_draft", ["user_id", "updated_at"])
    op.create_index("ix_analytics_agent_draft_status", "analytics_agent_draft", ["status"])
    op.create_table(
        "analytics_agent_spend",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(128), nullable=False),
        sa.Column("asked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cost", sa.Float(), nullable=False, server_default="0"),
    )
    op.create_index("ix_analytics_agent_spend_at", "analytics_agent_spend", ["asked_at"])


def downgrade() -> None:
    op.drop_index("ix_analytics_agent_spend_at", table_name="analytics_agent_spend")
    op.drop_table("analytics_agent_spend")
    op.drop_index("ix_analytics_agent_draft_status", table_name="analytics_agent_draft")
    op.drop_index("ix_analytics_agent_draft_user", table_name="analytics_agent_draft")
    op.drop_table("analytics_agent_draft")
