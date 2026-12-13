"""Central services, phase 6 (prds/central-services-plan.md; OPEN-ITEMS #116).

``central_history``: the central system's own administrator history, which a
central deployment with no CRM cannot write through ``core.action_log``.
``central_admin_code``: the one-time administrator codes that
``python -m central.bootstrap`` issues in the deployment's console (stop 6a,
ruling 1), by hash only.

Revision id: 0069_central_history
Revises: 0068_central_followers
"""

import sqlalchemy as sa
from alembic import op

revision = "0069_central_history"
down_revision = "0068_central_followers"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "central_history",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_chapter_id", sa.String(36), nullable=False, server_default=""),
        sa.Column("actor_user_id", sa.String(64), nullable=False, server_default=""),
        sa.Column("actor_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("category", sa.String(40), nullable=False, server_default=""),
        sa.Column("action", sa.String(80), nullable=False, server_default=""),
        sa.Column("summary", sa.Text, nullable=False, server_default=""),
        sa.Column("details", sa.Text, nullable=False, server_default="{}"),
    )
    op.create_index("ix_central_history_at", "central_history", ["at"])
    op.create_table(
        "central_admin_code",
        sa.Column("code_hash", sa.String(64), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True)),
        sa.Column("used_by", sa.String(255), nullable=False, server_default=""),
    )


def downgrade() -> None:
    op.drop_table("central_admin_code")
    op.drop_index("ix_central_history_at", table_name="central_history")
    op.drop_table("central_history")
