"""Server Administration phase 2 (prds/server-admin-plan.md § 4.2, § 5.4).

``server.alert_state``: which alerts on readings are open for the server, and
since when, so one problem sends one message. ``server_cloud``: what the
worker last read from the DigitalOcean API (a droplet's backups, snapshots and
firewalls; the account's spend; the application's own deployment), one row
per key, read by the page.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0057_server_cloud"
down_revision = "0056_server_admin"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("server", sa.Column("alert_state", sa.Text, nullable=False, server_default="{}"))
    op.create_table(
        "server_cloud",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("value", sa.Text, nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("server_cloud")
    op.drop_column("server", "alert_state")
