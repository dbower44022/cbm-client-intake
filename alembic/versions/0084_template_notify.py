"""Whom the author of a draft email template named to be emailed when it was
sent for review (prds/179-review-email-templates-plan.md, task 3, RT7), for a
chapter's own drafts and for the central system's.

Revision id: 0084_template_notify
Revises: 0083_central_templates
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0084_template_notify"
down_revision = "0083_central_templates"
branch_labels = None
depends_on = None

TABLES = ("email_template_draft", "central_template_draft")


def upgrade() -> None:
    for table in TABLES:
        op.add_column(table, sa.Column("notify", JSONB(none_as_null=True)))


def downgrade() -> None:
    for table in TABLES:
        op.drop_column(table, "notify")
