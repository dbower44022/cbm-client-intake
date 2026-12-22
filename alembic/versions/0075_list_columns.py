"""A marketing list's own columns (prds/141-list-contact-fields-plan.md, task
5, rulings LF1 and LF10).

``audience_list.columns``: the column keys the list's editor chose, in order
(``campaigns/list_fields.py``: ``name``, ``lead:industry``). NULL is the
standard set, so a list nobody has changed looks as it did.

Revision id: 0075_list_columns
Revises: 0074_member_registration
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0075_list_columns"
down_revision = "0074_member_registration"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("audience_list", sa.Column("columns", JSONB(none_as_null=True), nullable=True))


def downgrade() -> None:
    op.drop_column("audience_list", "columns")
