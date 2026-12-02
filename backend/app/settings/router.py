import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.chat.compaction import history_tokens
from app.chat.models import Message, Thread
from app.config import get_settings
from app.db import SessionDep
from app.documents.models import Document
from app.errors import ApiError
from app.ledger.models import ModelCall
from app.ledger.service import day_start, spent_since, student_limit
from app.settings.models import Settings
from app.settings.openrouter import ModelListUnavailable, context_window, fetch_models
from app.settings.schemas import (
    ContextOut,
    ModelOut,
    SettingsIn,
    SettingsOut,
    ToolOut,
    UsageItem,
    UsageOut,
)
from app.settings.service import MODELS, TOOLS, resolve
from app.spaces.models import Space
from app.students.dependencies import StudentDep

router = APIRouter(tags=["settings"])


def env_limit() -> float:
    return get_settings().daily_limit_usd


def _out(session, student_id: uuid.UUID, row: Settings | None) -> SettingsOut:
    tutor = resolve(row)
    env = get_settings()
    # Notes are the only chunks a Student adds; once they exist the model is locked.
    locked = (
        session.scalar(
            select(Document.id)
            .join(Space, Space.id == Document.space_id)
            .where(Space.student_id == student_id)
            .limit(1)
        )
        is not None
    )
    return SettingsOut(
        tutor_model=tutor.tutor_model,
        temperature=tutor.temperature,
        max_tokens=tutor.max_tokens,
        tools=[
            ToolOut(
                name=name,
                label=label,
                description=description,
                enabled=name not in tutor.disabled,
            )
            for name, (label, description) in TOOLS.items()
        ],
        show_usage=tutor.show_usage,
        embedding_model=env.embedding_model,
        embedding_dimensions=env.embedding_dimensions,
        embedding_locked=locked,
        daily_limit_usd=student_limit(session, student_id),
        max_daily_limit_usd=env.daily_limit_usd,
        spent_today_usd=spent_since(session, day_start(), student_id),
    )


@router.get("/settings", response_model=SettingsOut)
def get_student_settings(student: StudentDep, session: SessionDep):
    return _out(session, student.id, session.get(Settings, student.id))


@router.put("/settings", response_model=SettingsOut)
def update_settings(body: SettingsIn, student: StudentDep, session: SessionDep):
    unknown = sorted(set(body.tools or {}) - set(TOOLS))
    if unknown:
        raise ApiError(
            422, "unknown_tool", f"Jimmy has no switchable tool called {unknown[0]}."
        )
    chosen = (body.tutor_model or "").strip()
    if chosen and chosen not in MODELS and chosen != resolve(None).tutor_model:
        raise ApiError(422, "unknown_model", "Choose one of the models Jimmy offers.")
    if body.daily_limit_usd is not None and 0 < env_limit() < body.daily_limit_usd:
        raise ApiError(
            422,
            "limit_too_high",
            f"The Daily limit can be at most ${env_limit():.2f}.",
        )
    row = session.get(Settings, student.id)
    if row is None:
        row = Settings(student_id=student.id, tools={})
        session.add(row)
    if body.tutor_model is not None:
        row.tutor_model = body.tutor_model.strip() or None
    if body.temperature is not None:
        row.temperature = body.temperature
    if body.max_tokens is not None:
        row.max_tokens = body.max_tokens
    if body.tools is not None:
        # A new dict, so the JSON column notices the change.
        row.tools = {**(row.tools or {}), **body.tools}
    if body.show_usage is not None:
        row.show_usage = body.show_usage
    if body.daily_limit_usd is not None:
        row.daily_limit_usd = body.daily_limit_usd
    session.commit()
    return _out(session, student.id, row)


@router.get("/settings/models", response_model=list[ModelOut])
def list_models(student: StudentDep):
    """The models Jimmy offers, with OpenRouter's price and whether each takes a
    temperature. If OpenRouter cannot be reached the list still comes, without those."""
    try:
        live = {m["id"]: m for m in fetch_models()}
    except ModelListUnavailable:
        live = {}
    return [
        ModelOut(
            id=model_id,
            name=name,
            description=description,
            prompt=live.get(model_id, {}).get("prompt"),
            completion=live.get(model_id, {}).get("completion"),
            supports_temperature=live.get(model_id, {}).get("supports_temperature"),
        )
        for model_id, (name, description) in MODELS.items()
    ]


@router.get("/usage", response_model=UsageOut)
def usage(
    student: StudentDep,
    session: SessionDep,
    space_id: uuid.UUID | None = None,
    since: datetime | None = None,
    limit: int = Query(20, ge=1, le=100),
):
    """The Student's Model calls from the ledger, newest first, optionally for one Study
    Space and from a date on, with what they have spent today against the Daily limit."""
    mine = (
        ModelCall.student_id == student.id,
        *([ModelCall.space_id == space_id] if space_id else []),
        *([ModelCall.created_at >= since] if since else []),
    )
    total, calls = session.execute(
        select(func.coalesce(func.sum(ModelCall.cost_usd), 0), func.count()).where(
            *mine
        )
    ).one()
    rows = session.scalars(
        select(ModelCall)
        .where(*mine)
        .order_by(ModelCall.created_at.desc())
        .limit(limit)
    )
    start = day_start()
    return UsageOut(
        total_usd=float(total),
        calls=calls,
        today_usd=spent_since(session, start, student.id),
        daily_limit_usd=student_limit(session, student.id),
        resets_at=start + timedelta(days=1),
        context=_context(session, student.id),
        items=[
            UsageItem(
                id=str(c.id),
                created_at=c.created_at,
                purpose=c.purpose,
                model=c.model,
                tokens_in=c.tokens_in,
                tokens_out=c.tokens_out,
                cost_usd=float(c.cost_usd) if c.cost_usd is not None else None,
                cost_estimated=c.cost_estimated,
                latency_ms=c.latency_ms,
                status=c.status,
            )
            for c in rows
        ],
    )


def _context(session, student_id: uuid.UUID) -> ContextOut | None:
    """The context meter: the Student's latest chat against their Tutor model's window."""
    thread = session.scalar(
        select(Thread)
        .join(Message, Message.thread_id == Thread.id)
        .join(Space, Space.id == Thread.space_id)
        .where(Space.student_id == student_id, Thread.kind == "chat")
        .order_by(Message.created_at.desc())
        .limit(1)
    )
    if thread is None:
        return None
    rows = list(
        session.scalars(
            select(Message)
            .where(Message.thread_id == thread.id)
            .order_by(Message.created_at, Message.role.desc())
        )
    )
    model = resolve(session.get(Settings, student_id)).tutor_model
    window = context_window(model)
    return ContextOut(
        model=model,
        window_tokens=window,
        used_tokens=history_tokens(thread, rows),
        threshold_tokens=int(window * get_settings().compaction_threshold),
        summarised=thread.summary is not None,
    )
