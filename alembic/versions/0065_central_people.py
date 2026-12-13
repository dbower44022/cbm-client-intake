"""Central services, phase 2 (prds/central-services-plan.md CS7, CS9, CS14).

``central_person`` is the central system's people list: one row per person
who has opened the central screens from their chapter's application, keyed
by the chapter and the chapter's internal user id (never the user name), with
the central roles they hold. ``central_handoff`` holds the one-time sign-in
tickets a chapter's application asks for: only the hash of each, its chapter,
the person it names, when it expires and when it was used.

Revision id: 0065_central_people
Revises: 0064_central_services
"""

import sqlalchemy as sa
from alembic import op

revision = "0065_central_people"
down_revision = "0064_central_services"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "central_person",
        sa.Column("chapter_id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(64), primary_key=True),
        sa.Column("user_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("name", sa.String(255), nullable=False, server_default=""),
        sa.Column("email", sa.String(255), nullable=False, server_default=""),
        sa.Column("roles", sa.Text, nullable=False, server_default=""),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("roles_changed_at", sa.DateTime(timezone=True)),
        sa.Column("roles_changed_by", sa.String(255), nullable=False, server_default=""),
    )
    op.create_table(
        "central_handoff",
        sa.Column("ticket_hash", sa.String(64), primary_key=True),
        sa.Column("chapter_id", sa.String(36), nullable=False),
        sa.Column("user_id", sa.String(64), nullable=False),
        sa.Column("user_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("name", sa.String(255), nullable=False, server_default=""),
        sa.Column("email", sa.String(255), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_central_handoff_created", "central_handoff", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_central_handoff_created", table_name="central_handoff")
    op.drop_table("central_handoff")
    op.drop_table("central_person")
