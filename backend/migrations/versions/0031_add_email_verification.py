"""Verification codes and the Student's verified email

Revision ID: 0031
Revises: 0030
Create Date: 2026-12-10
"""

import sqlalchemy as sa
from alembic import op

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "students",
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    # Students who signed up before verification existed are verified (ADR 0008).
    op.execute("UPDATE students SET email_verified_at = now()")

    op.create_table(
        "verification_codes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("purpose", sa.String(20), nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("new_email", sa.String(254), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "purpose IN ('signup', 'reset', 'change_email')",
            name="ck_verification_codes_purpose",
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["students.id"],
            name="fk_verification_codes_student_id_students",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_verification_codes"),
    )
    op.create_index(
        "ix_verification_codes_student_id_purpose",
        "verification_codes",
        ["student_id", "purpose"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_verification_codes_student_id_purpose", table_name="verification_codes"
    )
    op.drop_table("verification_codes")
    op.drop_column("students", "email_verified_at")
