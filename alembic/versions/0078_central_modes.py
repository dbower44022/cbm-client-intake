"""Where each report goes (prds/169-central-modes-plan.md, task 1, #169).

``reporting_report.destination`` names the connection a report is sent by:
``central``, the one every chapter has, or ``production``, the second one of an
application that is itself a central system. Every row already there was saved
for the first, so that is the default.

``central_link`` is unchanged: the second connection is a second row of it.

Revision id: 0078_central_modes
Revises: 0077_central_resources
"""

import sqlalchemy as sa
from alembic import op

revision = "0078_central_modes"
down_revision = "0077_central_resources"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("reporting_report", sa.Column(
        "destination", sa.String(16), nullable=False, server_default="central"))


def downgrade() -> None:
    op.drop_column("reporting_report", "destination")
