"""The CRM sends no email, phase 1 (prds/crm-email-elimination-plan.md, E1 = A).

``password_link``: the application's own set-password links. Only the hash
of each token is stored.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0059_password_link"
down_revision = "0058_server_actions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "password_link",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("user_id", sa.String(32), nullable=False),
        sa.Column("user_name", sa.String(128), nullable=False),
        sa.Column("purpose", sa.String(16), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("created_by", sa.String(128)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
        sa.Column("closed_reason", sa.String(16)),
    )
    op.create_index("ix_password_link_user_id", "password_link", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_password_link_user_id", table_name="password_link")
    op.drop_table("password_link")
