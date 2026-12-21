"""Release notes held on the central system (prds/132-release-notes-plan.md,
task 1, RN4).

``central_release_note``: one row per week and kind (executive or technical),
its title, revision and Markdown, when it was first published and when it
last changed. Publishing the same week and kind again replaces the note and
keeps its first publication time. ``central_publish_key``: one row, the hash
of the publishing key the deployment's console issued; a new key replaces it.

Revision id: 0073_central_release_notes
Revises: 0072_course_copies
"""

import sqlalchemy as sa
from alembic import op

revision = "0073_central_release_notes"
down_revision = "0072_course_copies"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "central_release_note",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("week_start", sa.Date, nullable=False),
        sa.Column("week_end", sa.Date, nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("revision", sa.String(16), nullable=False, server_default=""),
        sa.Column("markdown", sa.Text, nullable=False),
        sa.Column("first_published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("week_start", "kind", name="uq_central_release_note"),
    )
    op.create_table(
        "central_publish_key",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("key_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("central_publish_key")
    op.drop_table("central_release_note")
