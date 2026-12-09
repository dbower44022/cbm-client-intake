"""The analytics upgrade: a page's own options (prds/analytics-upgrade-plan.md,
§ 5, parts 2, 4 and 6).

``analytics_page`` gains ``options``, a JSON object holding what the upgrade
stores with a page rather than as a setting: its default comparison (AU3),
its full-list teams (AU5) and its filters (AU7). Every existing page gets
``{}``, which means none of them, so nothing changes.

The downgrade drops the column and what it held.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0061_analytics_page_options"
down_revision = "0060_training_attempt"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("analytics_page",
                  sa.Column("options", sa.Text(), nullable=False, server_default="{}"))


def downgrade() -> None:
    op.drop_column("analytics_page", "options")
