"""The Discussion beside a draft email template
(prds/179-review-email-templates-plan.md, task 2).

``email_template_comment``: one row per comment on a draft, with its marked-up
picture if it has one, kept after the draft is released.

Revision id: 0081_template_comments
Revises: 0080_email_template_drafts
"""

import sqlalchemy as sa
from alembic import op

revision = "0081_template_comments"
down_revision = "0080_email_template_drafts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "email_template_comment",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("draft_id", sa.String(36),
                  sa.ForeignKey("email_template_draft.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("body", sa.Text, nullable=False),
        sa.Column("author_id", sa.String(64), nullable=False),
        sa.Column("author_name", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("picture", sa.LargeBinary),
        sa.Column("picture_type", sa.String(32)),
        sa.Column("picture_text", sa.Text),
        sa.Column("dealt_at", sa.DateTime(timezone=True)),
        sa.Column("dealt_by_id", sa.String(64)),
        sa.Column("dealt_by_name", sa.Text),
    )
    op.create_index("ix_email_template_comment_draft", "email_template_comment", ["draft_id", "created_at"])


def downgrade() -> None:
    op.drop_table("email_template_comment")
