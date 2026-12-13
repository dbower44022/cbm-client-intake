"""Central services, phase 3 (prds/central-services-plan.md CS10, CS11, CS20).

At the central system: ``central_report``, one row per report a chapter
delivered, unique on the chapter and the chapter's own id for it (a report
delivered twice is stored once), and ``central_report_screenshot``, its
picture, kept apart so lists never read it.

At each chapter: ``reporting_report``, the chapter's queue. A report is saved
there before anything is sent; the worker delivers it with retries and
back-off, and deletes the chapter's copy of the screenshot once the central
system has accepted it.

Revision id: 0066_central_reports
Revises: 0065_central_people
"""

import sqlalchemy as sa
from alembic import op

revision = "0066_central_reports"
down_revision = "0065_central_people"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "central_report",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("chapter_id", sa.String(36), nullable=False),
        sa.Column("chapter_report_id", sa.String(64), nullable=False),
        sa.Column("reference", sa.String(16), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("trying", sa.Text, nullable=False, server_default=""),
        sa.Column("happened", sa.Text, nullable=False, server_default=""),
        sa.Column("expected", sa.Text, nullable=False, server_default=""),
        sa.Column("urgency", sa.String(32), nullable=False, server_default=""),
        sa.Column("context", sa.Text, nullable=False, server_default="{}"),
        sa.Column("reporter_user_id", sa.String(64), nullable=False),
        sa.Column("reporter_user_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("reporter_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("reporter_email", sa.String(255), nullable=False, server_default=""),
        sa.Column("status", sa.String(32), nullable=False, server_default="new"),
        sa.Column("has_screenshot", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("filed_at", sa.DateTime(timezone=True)),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("chapter_id", "chapter_report_id", name="uq_central_report_chapter_id"),
    )
    op.create_index("ix_central_report_received", "central_report", ["received_at"])
    op.create_index("ix_central_report_reporter", "central_report", ["chapter_id", "reporter_user_id"])
    op.create_table(
        "central_report_screenshot",
        sa.Column("report_id", sa.String(36), primary_key=True),
        sa.Column("content_type", sa.String(32), nullable=False),
        sa.Column("data", sa.LargeBinary, nullable=False),
        sa.Column("size", sa.Integer, nullable=False),
    )
    op.create_table(
        "reporting_report",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("user_id", sa.String(64), nullable=False),
        sa.Column("user_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("payload", sa.Text, nullable=False),
        sa.Column("screenshot", sa.LargeBinary),
        sa.Column("screenshot_type", sa.String(32), nullable=False, server_default=""),
        sa.Column("status", sa.String(16), nullable=False, server_default="waiting"),
        sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_error", sa.Text, nullable=False, server_default=""),
        sa.Column("delivered_at", sa.DateTime(timezone=True)),
        sa.Column("central_reference", sa.String(16), nullable=False, server_default=""),
        sa.Column("alerted_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_reporting_report_due", "reporting_report", ["status", "next_attempt_at"])


def downgrade() -> None:
    op.drop_index("ix_reporting_report_due", table_name="reporting_report")
    op.drop_table("reporting_report")
    op.drop_table("central_report_screenshot")
    op.drop_index("ix_central_report_reporter", table_name="central_report")
    op.drop_index("ix_central_report_received", table_name="central_report")
    op.drop_table("central_report")
