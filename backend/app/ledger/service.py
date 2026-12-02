"""Writing the ledger and checking the Daily limits against it (ADR 0006)."""

import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import engine
from app.errors import ApiError
from app.ledger.models import ModelCall
from app.ledger.scope import current_space
from app.settings.models import Settings
from app.spaces.models import Space

log = logging.getLogger(__name__)

LIMIT_MESSAGE = "Daily limit reached, resets at midnight UTC."


class DailyLimitReached(ApiError):
    """A Student, or the whole app, has spent its day's allowance."""

    def __init__(self, message: str = LIMIT_MESSAGE):
        super().__init__(429, "daily_limit_reached", message)
        self.args = (message,)


def day_start(now: datetime | None = None) -> datetime:
    """Midnight UTC of today: the day the limits count."""
    now = now or datetime.now(UTC)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def spent_since(
    session: Session, start: datetime, student_id: uuid.UUID | None = None
) -> float:
    query = select(func.coalesce(func.sum(ModelCall.cost_usd), 0)).where(
        ModelCall.created_at >= start
    )
    if student_id is not None:
        query = query.where(ModelCall.student_id == student_id)
    return float(session.scalar(query) or 0)


def student_limit(session: Session, student_id: uuid.UUID) -> float:
    """The Student's Daily limit in dollars; 0 means no limit. The Student's own value can
    only be lower than the environment's."""
    env = get_settings().daily_limit_usd
    row = session.get(Settings, student_id)
    own = row.daily_limit_usd if row and row.daily_limit_usd is not None else None
    if own is None:
        return env
    return min(own, env) if env > 0 else own


def student_of(session: Session, space_id: uuid.UUID | None) -> uuid.UUID | None:
    return session.scalar(select(Space.student_id).where(Space.id == space_id))


def check_limits(session: Session, student_id: uuid.UUID | None) -> None:
    """Raise `DailyLimitReached` when a Model call may not start."""
    start = day_start()
    cap = get_settings().global_daily_limit_usd
    if cap > 0 and spent_since(session, start) >= cap:
        raise DailyLimitReached()
    if student_id is None:
        return
    limit = student_limit(session, student_id)
    if limit > 0 and spent_since(session, start, student_id) >= limit:
        raise DailyLimitReached()


def check_before_call(space_id: uuid.UUID | None = None) -> None:
    """The check every Model call makes first, for the Space in scope."""
    space_id = space_id or current_space()
    with Session(engine) as session:
        check_limits(session, student_of(session, space_id))


def record_call(
    *,
    purpose: str,
    model: str,
    tokens_in: int = 0,
    tokens_out: int = 0,
    cost_usd: float | None = None,
    cost_estimated: bool = False,
    latency_ms: int = 0,
    status: str = "ok",
) -> None:
    """Write one ledger row. A ledger that cannot be written never breaks the call."""
    space_id = current_space()
    try:
        with Session(engine) as session:
            session.add(
                ModelCall(
                    student_id=student_of(session, space_id) if space_id else None,
                    space_id=space_id,
                    purpose=purpose,
                    model=model[:100],
                    tokens_in=tokens_in,
                    tokens_out=tokens_out,
                    cost_usd=cost_usd,
                    cost_estimated=cost_estimated,
                    latency_ms=latency_ms,
                    status=status,
                )
            )
            session.commit()
    except Exception:
        log.exception("Could not write a model call to the ledger")
