"""Drafts of email templates, reviewed before they are released
(prds/179-review-email-templates-plan.md, task 1).

``email_template_draft``: one row per draft, kept after it is released or
discarded; at most one open draft per template. ``email_template_draft_file``:
the files added to an open draft, which the CRM is given at the release.

Revision id: 0080_email_template_drafts
Revises: 0079_list_columns
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0080_email_template_drafts"
down_revision = "0079_list_columns"
branch_labels = None
depends_on = None


def _json(name: str) -> sa.Column:
    return sa.Column(name, JSONB(none_as_null=True))


def _by(prefix: str) -> list[sa.Column]:
    return [sa.Column(f"{prefix}_at", sa.DateTime(timezone=True)),
            sa.Column(f"{prefix}_by_id", sa.String(64)),
            sa.Column(f"{prefix}_by_name", sa.Text)]


def upgrade() -> None:
    op.create_table(
        "email_template_draft",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("template_id", sa.String(64)),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("subject", sa.Text, nullable=False),
        sa.Column("body", sa.Text, nullable=False),
        sa.Column("category_id", sa.String(64), nullable=False),
        sa.Column("category_name", sa.Text, nullable=False),
        _json("attachments"),
        _json("base"),
        _json("authors"),
        *_by("created"),
        *_by("updated"),
        *_by("submitted"),
        *_by("approved"),
        sa.Column("approved_version", sa.Integer),
        *_by("returned"),
        sa.Column("return_comment", sa.Text),
        *_by("released"),
        _json("released_wording"),
        sa.Column("claim", sa.String(36)),
        sa.Column("claimed_at", sa.DateTime(timezone=True)),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
    )
    op.create_index("uq_email_template_draft_open", "email_template_draft", ["template_id"],
                    unique=True, postgresql_where=sa.text("closed_at IS NULL"))
    op.create_index("ix_email_template_draft_released", "email_template_draft",
                    ["template_id", "released_at"])
    op.create_table(
        "email_template_draft_file",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("draft_id", sa.String(36),
                  sa.ForeignKey("email_template_draft.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("content_type", sa.Text, nullable=False),
        sa.Column("data", sa.LargeBinary, nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_email_template_draft_file_draft", "email_template_draft_file", ["draft_id"])


def downgrade() -> None:
    op.drop_table("email_template_draft_file")
    op.drop_table("email_template_draft")
