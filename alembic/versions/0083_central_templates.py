"""Email templates shared with every chapter, held on the central system
(prds/179-review-email-templates-plan.md, task 4).

``central_template`` and ``central_template_file``: the released templates and
their files. ``central_template_local``: which chapters have a local version.
``central_template_draft``, ``central_template_draft_file`` and
``central_template_comment``: the drafts and their Discussion, as the chapters'
own are kept since 0081 and 0082.

Revision id: 0083_central_templates
Revises: 0082_template_comments
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0083_central_templates"
down_revision = "0082_template_comments"
branch_labels = None
depends_on = None

PERSON = 128        # a chapter's id, a slash, and the person's user id there


def _json(name: str) -> sa.Column:
    return sa.Column(name, JSONB(none_as_null=True))


def _by(prefix: str) -> list[sa.Column]:
    return [sa.Column(f"{prefix}_at", sa.DateTime(timezone=True)),
            sa.Column(f"{prefix}_by_id", sa.String(PERSON)),
            sa.Column(f"{prefix}_by_name", sa.Text)]


def upgrade() -> None:
    op.create_table(
        "central_template",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("subject", sa.Text, nullable=False),
        sa.Column("body", sa.Text, nullable=False),
        sa.Column("category", sa.Text, nullable=False),
        _json("attachments"),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by_name", sa.Text, nullable=False),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("released_by_name", sa.Text, nullable=False),
        sa.Column("retired_at", sa.DateTime(timezone=True)),
        sa.Column("retired_by_name", sa.Text),
    )
    op.create_index("uq_central_template_name", "central_template", ["name"], unique=True,
                    postgresql_where=sa.text("retired_at IS NULL"))
    op.create_table(
        "central_template_file",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("content_type", sa.Text, nullable=False),
        sa.Column("size", sa.Integer, nullable=False),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("data", sa.LargeBinary, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "central_template_local",
        sa.Column("chapter_id", sa.String(36), primary_key=True),
        sa.Column("template_id", sa.String(36), primary_key=True),
        sa.Column("made_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "central_template_draft",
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
    op.create_index("uq_central_template_draft_open", "central_template_draft", ["template_id"],
                    unique=True, postgresql_where=sa.text("closed_at IS NULL"))
    op.create_index("ix_central_template_draft_released", "central_template_draft", ["template_id", "released_at"])
    op.create_table(
        "central_template_draft_file",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("draft_id", sa.String(36),
                  sa.ForeignKey("central_template_draft.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("content_type", sa.Text, nullable=False),
        sa.Column("data", sa.LargeBinary, nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_central_template_draft_file_draft", "central_template_draft_file", ["draft_id"])
    op.create_table(
        "central_template_comment",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("draft_id", sa.String(36),
                  sa.ForeignKey("central_template_draft.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("body", sa.Text, nullable=False),
        sa.Column("author_id", sa.String(PERSON), nullable=False),
        sa.Column("author_name", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("picture", sa.LargeBinary),
        sa.Column("picture_type", sa.String(32)),
        sa.Column("picture_text", sa.Text),
        sa.Column("dealt_at", sa.DateTime(timezone=True)),
        sa.Column("dealt_by_id", sa.String(PERSON)),
        sa.Column("dealt_by_name", sa.Text),
    )
    op.create_index("ix_central_template_comment_draft", "central_template_comment", ["draft_id", "created_at"])


def downgrade() -> None:
    for table in ("central_template_comment", "central_template_draft_file", "central_template_draft",
                  "central_template_local", "central_template_file", "central_template"):
        op.drop_table(table)
