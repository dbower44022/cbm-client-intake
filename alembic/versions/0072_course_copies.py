"""The central system's published courses, as a chapter fetched them
(prds/145-course-editor-plan.md D9, task 4).

``course_copy``: one row per published course, its ``course.yaml`` and
Markdown texts and its pictures by name and digest. ``course_copy_picture``:
each picture once, by digest. ``course_copy_state``: one row, the published
set's version, whether the central system offers courses, and when it was
last asked. Kept by the sandbox reset; served only while
``COURSES_FROM_CENTRAL`` is on.

Revision id: 0072_course_copies
Revises: 0071_central_courses
"""

import sqlalchemy as sa
from alembic import op

revision = "0072_course_copies"
down_revision = "0071_central_courses"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "course_copy",
        sa.Column("course_id", sa.String(64), primary_key=True),
        sa.Column("folder", sa.String(120), nullable=False),
        sa.Column("revision", sa.String(16), nullable=False),
        sa.Column("revision_id", sa.String(36), nullable=False, server_default=""),
        sa.Column("course_yaml", sa.Text, nullable=False),
        sa.Column("markdown_name", sa.String(120), nullable=False),
        sa.Column("markdown", sa.Text, nullable=False),
        sa.Column("pictures", sa.Text, nullable=False, server_default="{}"),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "course_copy_picture",
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("content_type", sa.String(32), nullable=False),
        sa.Column("size", sa.Integer, nullable=False),
        sa.Column("data", sa.LargeBinary, nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "course_copy_state",
        sa.Column("id", sa.String(16), primary_key=True),
        sa.Column("version", sa.String(64), nullable=False, server_default=""),
        sa.Column("count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("offered", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("fetched_at", sa.DateTime(timezone=True)),
        sa.Column("checked_at", sa.DateTime(timezone=True)),
        sa.Column("result", sa.String(16), nullable=False, server_default=""),
        sa.Column("message", sa.Text, nullable=False, server_default=""),
    )


def downgrade() -> None:
    op.drop_table("course_copy_state")
    op.drop_table("course_copy_picture")
    op.drop_table("course_copy")
