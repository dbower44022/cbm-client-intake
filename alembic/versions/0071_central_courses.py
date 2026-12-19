"""Courses held on the central system (prds/145-course-editor-plan.md, task 3).

``central_course``: one row per course, its live revision, retirement and
draft state. ``central_course_revision``: every published revision's
``course.yaml`` and Markdown texts and its pictures by digest.
``central_course_draft``: every save of a course's draft (D3).
``central_course_picture``: each picture once, by the SHA-256 of its bytes
(CE8, D8). Nothing here is ever deleted (D10).

Revision id: 0071_central_courses
Revises: 0070_feedback_seen
"""

import sqlalchemy as sa
from alembic import op

revision = "0071_central_courses"
down_revision = "0070_feedback_seen"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "central_course",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("folder", sa.String(120), nullable=False),
        sa.Column("published_revision_id", sa.String(36)),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("published_by", sa.String(255), nullable=False, server_default=""),
        sa.Column("draft_state", sa.String(16), nullable=False, server_default=""),
        sa.Column("draft_version", sa.Integer, nullable=False, server_default="0"),
        sa.Column("retired_at", sa.DateTime(timezone=True)),
        sa.Column("retired_by", sa.String(255), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(255), nullable=False, server_default=""),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "central_course_revision",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("course_id", sa.String(64), nullable=False),
        sa.Column("revision", sa.String(16), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("course_yaml", sa.Text, nullable=False),
        sa.Column("markdown_name", sa.String(120), nullable=False),
        sa.Column("markdown", sa.Text, nullable=False),
        sa.Column("pictures", sa.Text, nullable=False, server_default="{}"),
        sa.Column("change", sa.Text, nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(255), nullable=False, server_default=""),
        sa.Column("approved_by", sa.String(255), nullable=False, server_default=""),
        sa.Column("draft_version", sa.Integer),
        sa.UniqueConstraint("course_id", "revision", name="uq_central_course_revision"),
    )
    op.create_index("ix_central_course_revision_course", "central_course_revision", ["course_id"])
    op.create_table(
        "central_course_draft",
        sa.Column("course_id", sa.String(64), primary_key=True),
        sa.Column("version", sa.Integer, primary_key=True),
        sa.Column("based_on", sa.Integer, nullable=False, server_default="0"),
        sa.Column("course_yaml", sa.Text, nullable=False),
        sa.Column("markdown_name", sa.String(120), nullable=False),
        sa.Column("markdown", sa.Text, nullable=False),
        sa.Column("pictures", sa.Text, nullable=False, server_default="{}"),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("saved_by_chapter_id", sa.String(36), nullable=False, server_default=""),
        sa.Column("saved_by_user_id", sa.String(64), nullable=False, server_default=""),
        sa.Column("saved_by_name", sa.String(255), nullable=False, server_default=""),
    )
    op.create_table(
        "central_course_picture",
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("content_type", sa.String(32), nullable=False),
        sa.Column("size", sa.Integer, nullable=False),
        sa.Column("data", sa.LargeBinary, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("central_course_picture")
    op.drop_table("central_course_draft")
    op.drop_index("ix_central_course_revision_course", table_name="central_course_revision")
    op.drop_table("central_course_revision")
    op.drop_table("central_course")
