"""The analytics upgrade, part 3: baselines (prds/analytics-upgrade-plan.md, AU4).

``analytics_baseline`` holds one figure per metric per fiscal year, and
optional quarter figures: ``quarter`` 0 is the year's figure, 1 to 4 a
quarter's. ``analytics_metric_goal`` holds whether higher or lower is better
for a metric. Both are keyed by the metric's key, not a row of
``analytics_metric``, so a built-in metric carries a baseline without being
changed.

The downgrade drops both tables and every baseline in them.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0062_analytics_baseline"
down_revision = "0061_analytics_page_options"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "analytics_baseline",
        sa.Column("metric_key", sa.String(128), primary_key=True),
        sa.Column("fiscal_year", sa.Integer(), primary_key=True),
        sa.Column("quarter", sa.Integer(), primary_key=True),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_by", sa.String(128)),
    )
    op.create_table(
        "analytics_metric_goal",
        sa.Column("metric_key", sa.String(128), primary_key=True),
        sa.Column("higher_is_better", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_by", sa.String(128)),
    )


def downgrade() -> None:
    op.drop_table("analytics_metric_goal")
    op.drop_table("analytics_baseline")
