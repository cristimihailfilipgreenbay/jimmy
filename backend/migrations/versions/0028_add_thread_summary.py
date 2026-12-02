"""Keep a Conversation summary with a chat

Revision ID: 0028
Revises: 0027
Create Date: 2026-12-02
"""

import sqlalchemy as sa
from alembic import op

revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("threads", sa.Column("summary", sa.Text(), nullable=True))
    op.add_column("threads", sa.Column("summary_through", sa.Uuid(), nullable=True))


def downgrade() -> None:
    op.drop_column("threads", "summary_through")
    op.drop_column("threads", "summary")
