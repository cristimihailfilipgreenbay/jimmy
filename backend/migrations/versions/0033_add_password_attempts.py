"""Wrong passwords counted per email or Student and per address

Revision ID: 0033
Revises: 0032
Create Date: 2026-12-10
"""

import sqlalchemy as sa
from alembic import op

revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "password_attempts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("key", sa.String(400), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_password_attempts"),
    )
    op.create_index(
        "ix_password_attempts_key_created_at",
        "password_attempts",
        ["key", "created_at"],
    )
    op.create_index(
        "ix_password_attempts_created_at", "password_attempts", ["created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_password_attempts_created_at", table_name="password_attempts")
    op.drop_index("ix_password_attempts_key_created_at", table_name="password_attempts")
    op.drop_table("password_attempts")
