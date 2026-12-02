"""Server Administration phase 3, the action menu (prds/server-admin-plan.md
§ 5.3, SA10, SA12).

``server_action`` gains the step bookkeeping: when its state last changed,
the DigitalOcean action that takes its snapshot, and the database copy the
agent wrote first. ``server.silence_hold_until`` holds the silence alarm
while a reboot is under way.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0058_server_actions"
down_revision = "0057_server_cloud"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("server_action", sa.Column("step_at", sa.DateTime(timezone=True)))
    op.add_column("server_action", sa.Column("do_action_id", sa.String(32), nullable=False,
                                             server_default=""))
    op.add_column("server_action", sa.Column("dump_path", sa.Text, nullable=False,
                                             server_default=""))
    op.add_column("server", sa.Column("silence_hold_until", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("server", "silence_hold_until")
    op.drop_column("server_action", "dump_path")
    op.drop_column("server_action", "do_action_id")
    op.drop_column("server_action", "step_at")
