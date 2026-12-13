"""Central services, phase 4 (prds/central-services-plan.md CS13 to CS19).

Triage on ``central_report``: the one-line summary, priority, owner, target
release (a Sunday release or an out-of-turn one), the version it shipped in,
duplicate link, the status before *Needs information* and its clock, and when
it was triaged and closed. ``central_report_event``: each report's history,
conversation and internal notes.

Revision id: 0067_central_triage
Revises: 0066_central_reports
"""

import sqlalchemy as sa
from alembic import op

revision = "0067_central_triage"
down_revision = "0066_central_reports"
branch_labels = None
depends_on = None

_COLUMNS = (
    ("summary", lambda: sa.Column("summary", sa.String(300), nullable=False, server_default="")),
    ("priority", lambda: sa.Column("priority", sa.String(16), nullable=False, server_default="")),
    ("owner_chapter_id", lambda: sa.Column("owner_chapter_id", sa.String(36), nullable=False, server_default="")),
    ("owner_user_id", lambda: sa.Column("owner_user_id", sa.String(64), nullable=False, server_default="")),
    ("owner_name", lambda: sa.Column("owner_name", sa.String(255), nullable=False, server_default="")),
    ("target_date", lambda: sa.Column("target_date", sa.Date)),
    ("target_out_of_turn", lambda: sa.Column("target_out_of_turn", sa.Boolean, nullable=False,
                                             server_default=sa.false())),
    ("shipped_version", lambda: sa.Column("shipped_version", sa.String(32), nullable=False, server_default="")),
    ("duplicate_of", lambda: sa.Column("duplicate_of", sa.String(36), nullable=False, server_default="")),
    ("prior_status", lambda: sa.Column("prior_status", sa.String(32), nullable=False, server_default="")),
    ("info_asked_at", lambda: sa.Column("info_asked_at", sa.DateTime(timezone=True))),
    ("info_seen_at", lambda: sa.Column("info_seen_at", sa.DateTime(timezone=True))),
    ("triaged_at", lambda: sa.Column("triaged_at", sa.DateTime(timezone=True))),
    ("closed_at", lambda: sa.Column("closed_at", sa.DateTime(timezone=True))),
    ("updated_at", lambda: sa.Column("updated_at", sa.DateTime(timezone=True))),
)


def upgrade() -> None:
    for _, make in _COLUMNS:
        op.add_column("central_report", make())
    op.create_table(
        "central_report_event",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("report_id", sa.String(36), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("side", sa.String(16), nullable=False, server_default="staff"),
        sa.Column("actor_chapter_id", sa.String(36), nullable=False, server_default=""),
        sa.Column("actor_user_id", sa.String(64), nullable=False, server_default=""),
        sa.Column("actor_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("text", sa.Text, nullable=False, server_default=""),
        sa.Column("details", sa.Text, nullable=False, server_default="{}"),
    )
    op.create_index("ix_central_report_event_report", "central_report_event", ["report_id", "at"])


def downgrade() -> None:
    op.drop_index("ix_central_report_event_report", table_name="central_report_event")
    op.drop_table("central_report_event")
    for name, _ in reversed(_COLUMNS):
        op.drop_column("central_report", name)
