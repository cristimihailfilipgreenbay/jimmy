import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

PURPOSES = (
    "tutor",
    "guard",
    "scan",
    "conflict",
    "promotion",
    "question",
    "grader",
    "topics",
    "flashcards",
    "summary",
    "embedding",
    "rerank",
)
STATUSES = ("ok", "failed", "retried")


class ModelCall(Base):
    """One request to a language or embedding model (ADR 0006).

    Student and Study Space are kept when the row is, but not the other way round: a deleted
    Space or Student leaves its spend in the ledger, so the global daily cap stays true."""

    __tablename__ = "model_calls"
    __table_args__ = (
        CheckConstraint("status IN ('" + "', '".join(STATUSES) + "')", name="status"),
        Index("ix_model_calls_student_id_created_at", "student_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    student_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("students.id", ondelete="SET NULL")
    )
    space_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("spaces.id", ondelete="SET NULL")
    )
    purpose: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(100))
    tokens_in: Mapped[int] = mapped_column(Integer, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0)
    # Dollars. OpenRouter's own figure when it sent one; else tokens times the list price
    # (`cost_estimated`); null when neither is known.
    cost_usd: Mapped[float | None] = mapped_column(Numeric(12, 6))
    cost_estimated: Mapped[bool] = mapped_column(Boolean, default=False)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(10), default="ok")
