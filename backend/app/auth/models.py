import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.auth.codes import PURPOSES
from app.db import Base


class VerificationCode(Base):
    """A code emailed to a Student to prove they own the address (ADR 0008).

    Rows are kept after use until the Student is deleted or the code is accepted, because
    the resend limit counts them. The newest row for a Student and purpose is the one that
    counts; accepting it removes all of them."""

    __tablename__ = "verification_codes"
    __table_args__ = (
        CheckConstraint(
            "purpose IN (" + ", ".join(f"'{p}'" for p in PURPOSES) + ")",
            name="ck_verification_codes_purpose",
        ),
        Index("ix_verification_codes_student_id_purpose", "student_id", "purpose"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE")
    )
    purpose: Mapped[str] = mapped_column(String(20))
    code_hash: Mapped[str] = mapped_column(String(64))
    # The address a change_email code was sent to; empty for the other purposes.
    new_email: Mapped[str | None] = mapped_column(String(254))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
