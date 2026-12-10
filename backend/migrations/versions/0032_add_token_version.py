"""Token version, so a password reset or change signs out other sessions

Revision ID: 0032
Revises: 0031
Create Date: 2026-12-10
"""

import sqlalchemy as sa
from alembic import op

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Existing tokens carry no version, which counts as 0, so nobody is signed out.
    op.add_column(
        "students",
        sa.Column("token_version", sa.Integer(), server_default="0", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("students", "token_version")
