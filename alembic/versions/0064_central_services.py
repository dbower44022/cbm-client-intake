"""Central services, phase 1 (prds/central-services-plan.md CS5, CS6).

``central_chapter`` is the central system's record of each chapter: identity,
status, web addresses, support contacts, the enrollment and token state (as
SHA-256 hashes only) and what the chapter's last request said. Used only where
CENTRAL_SERVICES is on.

``central_link`` is a chapter's own link to the central system: one row with
the token, encrypted. Used only where CENTRAL_REPORTING is on.

The downgrade drops both tables and everything in them.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0064_central_services"
down_revision = "0063_analytics_agent"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "central_chapter",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("abbreviation", sa.String(16), nullable=False, server_default=""),
        sa.Column("short_name", sa.String(60), nullable=False, server_default=""),
        sa.Column("status", sa.String(16), nullable=False, server_default="enrolling"),
        sa.Column("app_url", sa.Text(), nullable=False, server_default=""),
        sa.Column("crm_url", sa.Text(), nullable=False, server_default=""),
        sa.Column("support_contacts", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(255), nullable=False, server_default=""),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        sa.Column("enroll_code_hash", sa.String(64)),
        sa.Column("enroll_expires_at", sa.DateTime(timezone=True)),
        sa.Column("enroll_issued_at", sa.DateTime(timezone=True)),
        sa.Column("enroll_issued_by", sa.String(255), nullable=False, server_default=""),
        sa.Column("used_code_hash", sa.String(64)),
        sa.Column("token_hash", sa.String(64)),
        sa.Column("enrolled_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_token_hash", sa.String(64)),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_by", sa.String(255), nullable=False, server_default=""),
        sa.Column("last_version", sa.String(32), nullable=False, server_default=""),
        sa.Column("last_release_tag", sa.String(64), nullable=False, server_default=""),
        sa.Column("last_api_version", sa.String(16), nullable=False, server_default=""),
        sa.Column("last_heard_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_central_chapter_token", "central_chapter", ["token_hash"])
    op.create_index("ix_central_chapter_code", "central_chapter", ["enroll_code_hash"])
    op.create_index("ix_central_chapter_used", "central_chapter", ["used_code_hash"])
    op.create_index("ix_central_chapter_revoked", "central_chapter", ["revoked_token_hash"])
    op.create_table(
        "central_link",
        sa.Column("id", sa.String(16), primary_key=True),
        sa.Column("central_url", sa.Text(), nullable=False, server_default=""),
        sa.Column("token", sa.Text(), nullable=False, server_default=""),
        sa.Column("enrolled_at", sa.DateTime(timezone=True)),
        sa.Column("chapter_name", sa.String(120), nullable=False, server_default=""),
        sa.Column("chapter_status", sa.String(16), nullable=False, server_default=""),
        sa.Column("central_api_version", sa.String(16), nullable=False, server_default=""),
        sa.Column("heard_at", sa.DateTime(timezone=True)),
        sa.Column("attempt_at", sa.DateTime(timezone=True)),
        sa.Column("result", sa.String(16), nullable=False, server_default=""),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column("spent_code_hash", sa.String(64)),
    )


def downgrade() -> None:
    op.drop_table("central_link")
    op.drop_index("ix_central_chapter_revoked", table_name="central_chapter")
    op.drop_index("ix_central_chapter_used", table_name="central_chapter")
    op.drop_index("ix_central_chapter_code", table_name="central_chapter")
    op.drop_index("ix_central_chapter_token", table_name="central_chapter")
    op.drop_table("central_chapter")
