"""Server Administration (prds/server-admin-plan.md § 4.3, phase 1).

``server``, ``server_reading``, ``server_reading_hourly`` and
``server_action``. Real servers, never training data: the sandbox reset
keeps them.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0056_server_admin"
down_revision = "0055_training_help"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "server",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("droplet_id", sa.String(32), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(255), nullable=False, server_default=""),
        sa.Column("enroll_code_hash", sa.String(64)),
        sa.Column("enroll_expires_at", sa.DateTime(timezone=True)),
        sa.Column("token_hash", sa.String(64)),
        sa.Column("enrolled_at", sa.DateTime(timezone=True)),
        sa.Column("removed_at", sa.DateTime(timezone=True)),
        sa.Column("last_report_at", sa.DateTime(timezone=True)),
        sa.Column("agent_version", sa.String(32), nullable=False, server_default=""),
        sa.Column("last_reading", sa.Text, nullable=False, server_default="{}"),
        sa.Column("last_errors", sa.Text, nullable=False, server_default="[]"),
        sa.Column("silence_alerted_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_server_token", "server", ["token_hash"])
    op.create_index("ix_server_code", "server", ["enroll_code_hash"])
    op.create_table(
        "server_reading",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("server_id", sa.String(36), nullable=False),
        sa.Column("taken_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reading", sa.Text, nullable=False),
    )
    op.create_index("ix_server_reading_server", "server_reading", ["server_id", "taken_at"])
    op.create_table(
        "server_reading_hourly",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("server_id", sa.String(36), nullable=False),
        sa.Column("hour", sa.DateTime(timezone=True), nullable=False),
        sa.Column("figures", sa.Text, nullable=False),
    )
    op.create_index("ix_server_hourly_server", "server_reading_hourly", ["server_id", "hour"],
                    unique=True)
    op.create_table(
        "server_action",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("server_id", sa.String(36), nullable=False),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("params", sa.Text, nullable=False, server_default="{}"),
        sa.Column("asked_by", sa.String(255), nullable=False, server_default=""),
        sa.Column("asked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("snapshot_id", sa.String(64), nullable=False, server_default=""),
        sa.Column("state", sa.String(16), nullable=False, server_default="waiting"),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("output", sa.Text, nullable=False, server_default=""),
    )
    op.create_index("ix_server_action_server", "server_action", ["server_id", "asked_at"])


def downgrade() -> None:
    op.drop_index("ix_server_action_server", table_name="server_action")
    op.drop_table("server_action")
    op.drop_index("ix_server_hourly_server", table_name="server_reading_hourly")
    op.drop_table("server_reading_hourly")
    op.drop_index("ix_server_reading_server", table_name="server_reading")
    op.drop_table("server_reading")
    op.drop_index("ix_server_code", table_name="server")
    op.drop_index("ix_server_token", table_name="server")
    op.drop_table("server")
