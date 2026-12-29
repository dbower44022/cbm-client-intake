"""Resources held on the central system (#158,
prds/158-resources-design-plan.md, task 3): the resources, their versions and
files, submissions, the chapters' lists, ratings, flags, the clients' links,
categories, who opened what, and what the assistant cost.

Every table of the whole plan is made here, so no later task needs a revision.
What each holds is in ``central/resources/store.py``.

Revision id: 0077_central_resources
Revises: 0076_home_reminder_dismissal
"""

import sqlalchemy as sa
from alembic import op

revision = "0077_central_resources"
down_revision = "0076_home_reminder_dismissal"
branch_labels = None
depends_on = None

TABLES = (
    "central_resource",
    "central_resource_access",
    "central_resource_ai_use",
    "central_resource_category",
    "central_resource_chapter",
    "central_resource_file",
    "central_resource_flag",
    "central_resource_link",
    "central_resource_listing",
    "central_resource_rating",
    "central_resource_submission",
    "central_resource_version",
)


def upgrade() -> None:
    op.create_table(
        "central_resource",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("owner", sa.String(36), nullable=False),
        sa.Column("from_chapter_id", sa.String(36), server_default="", nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("category_id", sa.String(36), server_default="", nullable=False),
        sa.Column("audience", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), server_default="draft", nullable=False),
        sa.Column("current_version_id", sa.String(36)),
        sa.Column("summary", sa.Text(), server_default="", nullable=False),
        sa.Column("suggestion", sa.String(16), server_default="", nullable=False),
        sa.Column("suggestion_note", sa.Text(), server_default="", nullable=False),
        sa.Column("suggestion_reply", sa.Text(), server_default="", nullable=False),
        sa.Column("created_by_user_id", sa.String(64), server_default="", nullable=False),
        sa.Column("created_by_name", sa.String(255), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        sa.Column("retired_by_chapter_id", sa.String(36), server_default="", nullable=False),
        sa.Column("retired_by_user_id", sa.String(64), server_default="", nullable=False),
        sa.Column("retired_by_name", sa.String(255), server_default="", nullable=False),
        sa.Column("retired_at", sa.DateTime(timezone=True)),
        sa.PrimaryKeyConstraint("id")
    )
    op.create_index("ix_central_resource_owner", "central_resource", ["owner"])
    op.create_table(
        "central_resource_access",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("chapter_id", sa.String(36), nullable=False),
        sa.Column("person_kind", sa.String(16), nullable=False),
        sa.Column("person_id", sa.String(64), server_default="", nullable=False),
        sa.Column("engagement_id", sa.String(64), server_default="", nullable=False),
        sa.Column("link_id", sa.String(36), server_default="", nullable=False),
        sa.Column("resource_id", sa.String(36), nullable=False),
        sa.Column("version_id", sa.String(36), server_default="", nullable=False),
        sa.Column("action", sa.String(16), nullable=False),
        sa.PrimaryKeyConstraint("id")
    )
    op.create_index("ix_central_resource_access_engagement", "central_resource_access",
                    ["chapter_id", "engagement_id"])
    op.create_index("ix_central_resource_access_person", "central_resource_access",
                    ["chapter_id", "person_kind", "person_id"])
    op.create_index("ix_central_resource_access_resource", "central_resource_access",
                    ["resource_id"])
    op.create_table(
        "central_resource_ai_use",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("chapter_id", sa.String(36), nullable=False),
        sa.Column("person_kind", sa.String(16), nullable=False),
        sa.Column("person_id", sa.String(64), server_default="", nullable=False),
        sa.Column("engagement_id", sa.String(64), server_default="", nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("resource_id", sa.String(36), server_default="", nullable=False),
        sa.Column("version_id", sa.String(36), server_default="", nullable=False),
        sa.Column("model", sa.String(64), server_default="", nullable=False),
        sa.Column("cost", sa.Float(), server_default="0", nullable=False),
        sa.PrimaryKeyConstraint("id")
    )
    op.create_index("ix_central_resource_ai_use_chapter", "central_resource_ai_use",
                    ["chapter_id", "at"])
    op.create_table(
        "central_resource_category",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.String(255), server_default="", nullable=False),
        sa.Column("position", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("retired_at", sa.DateTime(timezone=True)),
        sa.PrimaryKeyConstraint("id")
    )
    op.create_table(
        "central_resource_chapter",
        sa.Column("chapter_id", sa.String(36), nullable=False),
        sa.Column("monthly_limit", sa.Float()),
        sa.Column("warned_month", sa.String(7), server_default="", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        sa.Column("updated_by", sa.String(255), server_default="", nullable=False),
        sa.PrimaryKeyConstraint("chapter_id")
    )
    op.create_table(
        "central_resource_file",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("resource_id", sa.String(36), nullable=False),
        sa.Column("version_id", sa.String(36), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("incoming_key", sa.String(120), server_default="", nullable=False),
        sa.Column("held_key", sa.String(120), server_default="", nullable=False),
        sa.Column("storage_key", sa.String(120), server_default="", nullable=False),
        sa.Column("content_type", sa.String(120), nullable=False),
        sa.Column("size", sa.BigInteger(), nullable=False),
        sa.Column("etag", sa.String(80), server_default="", nullable=False),
        sa.Column("sha256", sa.String(64), server_default="", nullable=False),
        sa.Column("message", sa.Text(), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True)),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("checked_at", sa.DateTime(timezone=True)),
        sa.Column("backed_up_at", sa.DateTime(timezone=True)),
        sa.PrimaryKeyConstraint("id")
    )
    op.create_index("ix_central_resource_file_state", "central_resource_file", ["state"])
    op.create_index("uq_central_resource_file_live", 'central_resource_file',
                    ["version_id", "role"], unique=True, postgresql_where=sa.text("state <> 'replaced'"))
    op.create_table(
        "central_resource_flag",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("resource_id", sa.String(36), nullable=False),
        sa.Column("version_id", sa.String(36), nullable=False),
        sa.Column("chapter_id", sa.String(36), nullable=False),
        sa.Column("person_kind", sa.String(16), nullable=False),
        sa.Column("person_id", sa.String(64), server_default="", nullable=False),
        sa.Column("engagement_id", sa.String(64), server_default="", nullable=False),
        sa.Column("note", sa.Text(), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(16), server_default="open", nullable=False),
        sa.Column("reply", sa.Text(), server_default="", nullable=False),
        sa.Column("decided_by_chapter_id", sa.String(36), server_default="", nullable=False),
        sa.Column("decided_by_user_id", sa.String(64), server_default="", nullable=False),
        sa.Column("decided_by_name", sa.String(255), server_default="", nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.PrimaryKeyConstraint("id")
    )
    op.create_index("ix_central_resource_flag_resource", "central_resource_flag", ["resource_id"])
    op.create_table(
        "central_resource_link",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("chapter_id", sa.String(36), nullable=False),
        sa.Column("engagement_id", sa.String(64), nullable=False),
        sa.Column("contact_id", sa.String(64), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("sent_by_user_id", sa.String(64), server_default="", nullable=False),
        sa.Column("sent_by_name", sa.String(255), server_default="", nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(16), server_default="active", nullable=False),
        sa.Column("off_reason", sa.String(16), server_default="", nullable=False),
        sa.Column("off_by_user_id", sa.String(64), server_default="", nullable=False),
        sa.Column("off_by_name", sa.String(255), server_default="", nullable=False),
        sa.Column("off_at", sa.DateTime(timezone=True)),
        sa.Column("expires_on", sa.Date()),
        sa.Column("last_opened_at", sa.DateTime(timezone=True)),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash", name="uq_central_resource_link_token")
    )
    op.create_index("ix_central_resource_link_engagement", "central_resource_link",
                    ["chapter_id", "engagement_id"])
    op.create_table(
        "central_resource_listing",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("chapter_id", sa.String(36), nullable=False),
        sa.Column("resource_id", sa.String(36), nullable=False),
        sa.Column("listed_by_user_id", sa.String(64), server_default="", nullable=False),
        sa.Column("listed_by_name", sa.String(255), server_default="", nullable=False),
        sa.Column("listed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_by_user_id", sa.String(64), server_default="", nullable=False),
        sa.Column("ended_by_name", sa.String(255), server_default="", nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
        sa.PrimaryKeyConstraint("id")
    )
    op.create_index("uq_central_resource_listing_current", "central_resource_listing",
                    ["chapter_id", "resource_id"], unique=True, postgresql_where=sa.text("ended_at IS NULL"))
    op.create_table(
        "central_resource_rating",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("resource_id", sa.String(36), nullable=False),
        sa.Column("chapter_id", sa.String(36), nullable=False),
        sa.Column("person_kind", sa.String(16), nullable=False),
        sa.Column("person_id", sa.String(64), server_default="", nullable=False),
        sa.Column("engagement_id", sa.String(64), server_default="", nullable=False),
        sa.Column("stars", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("resource_id", "chapter_id", "person_kind", "person_id", name="uq_central_resource_rating")
    )
    op.create_table(
        "central_resource_submission",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("resource_id", sa.String(36), nullable=False),
        sa.Column("version_id", sa.String(36), nullable=False),
        sa.Column("chapter_id", sa.String(36), nullable=False),
        sa.Column("note", sa.Text(), server_default="", nullable=False),
        sa.Column("submitted_by_user_id", sa.String(64), server_default="", nullable=False),
        sa.Column("submitted_by_name", sa.String(255), server_default="", nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(16), server_default="waiting", nullable=False),
        sa.Column("decided_by_chapter_id", sa.String(36), server_default="", nullable=False),
        sa.Column("decided_by_user_id", sa.String(64), server_default="", nullable=False),
        sa.Column("decided_by_name", sa.String(255), server_default="", nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("decision_note", sa.Text(), server_default="", nullable=False),
        sa.PrimaryKeyConstraint("id")
    )
    op.create_index("ix_central_resource_submission_chapter", "central_resource_submission",
                    ["chapter_id"])
    op.create_index("uq_central_resource_submission_waiting", 'central_resource_submission',
                    ["resource_id"], unique=True, postgresql_where=sa.text("status = 'waiting'"))
    op.create_table(
        "central_resource_version",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("resource_id", sa.String(36), nullable=False),
        sa.Column("number", sa.Integer()),
        sa.Column("change_note", sa.Text(), server_default="", nullable=False),
        sa.Column("video_url", sa.String(1000), server_default="", nullable=False),
        sa.Column("summary", sa.Text(), server_default="", nullable=False),
        sa.Column("summary_source", sa.String(16), server_default="", nullable=False),
        sa.Column("created_by_chapter_id", sa.String(36), server_default="", nullable=False),
        sa.Column("created_by_user_id", sa.String(64), server_default="", nullable=False),
        sa.Column("created_by_name", sa.String(255), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("approved_by_chapter_id", sa.String(36), server_default="", nullable=False),
        sa.Column("approved_by_user_id", sa.String(64), server_default="", nullable=False),
        sa.Column("approved_by_name", sa.String(255), server_default="", nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("resource_id", "number", name="uq_central_resource_version")
    )


def downgrade() -> None:
    for table in TABLES:
        op.drop_table(table)
