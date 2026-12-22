"""Member registration, teams chosen before approval
(prds/130-member-registration-plan.md, task 2, rulings MR6 and MR7,
decisions D1 and D2).

``member_team_choice``: the Permission Teams the reviewer chose for a person
who has no sign-in yet, one row per mentor profile, in order (the first is
the default team). Provisioning creates the sign-in on them and deletes the
row. ``member_applied_to_mentor``: a member who filled in the volunteer form,
one row per mentor profile, with the date and the submission.

Revision id: 0074_member_registration
Revises: 0073_central_release_notes
"""

import sqlalchemy as sa
from alembic import op

revision = "0074_member_registration"
down_revision = "0073_central_release_notes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "member_team_choice",
        sa.Column("mentor_profile_id", sa.String(32), primary_key=True),
        sa.Column("team_ids", sa.JSON, nullable=False),
        sa.Column("chosen_by", sa.String(128)),
        sa.Column("chosen_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "member_applied_to_mentor",
        sa.Column("mentor_profile_id", sa.String(32), primary_key=True),
        sa.Column("submission_id", sa.String(36), nullable=False),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("member_applied_to_mentor")
    op.drop_table("member_team_choice")
