"""Stop showing cost under each answer

Revision ID: 0029
Revises: 0028
Create Date: 2026-12-02
"""

import sqlalchemy as sa
from alembic import op

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("settings", "show_usage")


def downgrade() -> None:
    op.add_column(
        "settings",
        sa.Column("show_usage", sa.Boolean(), server_default="true", nullable=False),
    )
