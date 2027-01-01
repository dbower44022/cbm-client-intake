"""The email templates shared by the central system, as a chapter keeps them
(prds/179-review-email-templates-plan.md, task 5): each with the wording
received last, where it is in the CRM and the chapter's own version of it;
their files; and the state of the check-in.

Revision id: 0085_shared_templates
Revises: 0084_template_notify
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0085_shared_templates"
down_revision = "0084_template_notify"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "shared_template",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("wording", JSONB, nullable=False),
        sa.Column("crm", JSONB(none_as_null=True)),
        sa.Column("local", JSONB(none_as_null=True)),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("retired_at", sa.DateTime(timezone=True)),
        sa.Column("problem", sa.Text, nullable=False, server_default=""),
    )
    op.create_table(
        "shared_template_file",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("content_type", sa.Text, nullable=False),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("data", sa.LargeBinary, nullable=False),
    )
    op.create_table(
        "shared_template_state",
        sa.Column("id", sa.String(16), primary_key=True),
        sa.Column("version", sa.String(32), nullable=False, server_default=""),
        sa.Column("checked_at", sa.DateTime(timezone=True)),
        sa.Column("result", sa.String(16), nullable=False, server_default=""),
        sa.Column("message", sa.Text, nullable=False, server_default=""),
        sa.Column("local_sent", sa.Text, nullable=False, server_default=""),
        sa.Column("reviews", JSONB(none_as_null=True)),
        sa.Column("emailed", JSONB(none_as_null=True)),
    )


def downgrade() -> None:
    for table in ("shared_template_state", "shared_template_file", "shared_template"):
        op.drop_table(table)
