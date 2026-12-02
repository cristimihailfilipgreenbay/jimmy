"""The Model call ledger: what a call records and when a Daily limit refuses one (ADR 0006)."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, LLMResult
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.ledger import clients
from app.ledger.clients import LedgerHandler
from app.ledger.models import ModelCall
from app.ledger.service import DailyLimitReached, check_limits, day_start
from app.settings.models import Settings
from app.spaces.models import Space
from app.students.models import Student


@pytest.fixture
def session():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(
        engine,
        tables=[
            Student.__table__,
            Space.__table__,
            ModelCall.__table__,
            Settings.__table__,
        ],
    )
    with Session(engine) as s:
        yield s


def env(monkeypatch, student=1.0, app=20.0):
    monkeypatch.setattr(
        "app.ledger.service.get_settings",
        lambda: SimpleNamespace(daily_limit_usd=student, global_daily_limit_usd=app),
    )


def spend(session, student, usd, when=None):
    session.add(
        ModelCall(
            student_id=student,
            purpose="tutor",
            model="m",
            cost_usd=usd,
            created_at=when or datetime.now(UTC),
        )
    )
    session.flush()


def test_a_student_under_the_limit_may_call(session, monkeypatch):
    env(monkeypatch)
    me = uuid.uuid4()
    spend(session, me, 0.99)
    check_limits(session, me)


def test_a_student_at_the_limit_is_refused_with_a_clear_message(session, monkeypatch):
    env(monkeypatch)
    me = uuid.uuid4()
    spend(session, me, 0.6)
    spend(session, me, 0.4)
    with pytest.raises(DailyLimitReached) as refused:
        check_limits(session, me)
    assert refused.value.message == "Daily limit reached, resets at midnight UTC."
    assert refused.value.status_code == 429


def test_only_todays_spend_counts_and_other_students_are_not_affected(
    session, monkeypatch
):
    env(monkeypatch)
    me, other = uuid.uuid4(), uuid.uuid4()
    spend(session, me, 5, when=day_start() - timedelta(minutes=1))
    spend(session, other, 5)
    check_limits(session, me)


def test_the_global_cap_refuses_everyone(session, monkeypatch):
    env(monkeypatch, student=10, app=2)
    spend(session, uuid.uuid4(), 1.5)
    spend(session, uuid.uuid4(), 0.5)
    with pytest.raises(DailyLimitReached):
        check_limits(session, uuid.uuid4())


def test_a_student_can_lower_their_limit_but_not_raise_it(session, monkeypatch):
    env(monkeypatch, student=1.0)
    me = uuid.uuid4()
    session.add(Settings(student_id=me, tools={}, daily_limit_usd=0.2))
    spend(session, me, 0.25)
    with pytest.raises(DailyLimitReached):
        check_limits(session, me)
    # A value above the environment's is capped at it.
    session.get(Settings, me).daily_limit_usd = 50
    session.flush()
    check_limits(session, me)
    spend(session, me, 0.8)
    with pytest.raises(DailyLimitReached):
        check_limits(session, me)


def test_zero_means_no_limit(session, monkeypatch):
    env(monkeypatch, student=0, app=0)
    me = uuid.uuid4()
    spend(session, me, 500)
    check_limits(session, me)


# The handler every chat model carries.
@pytest.fixture
def written(monkeypatch):
    rows = []
    monkeypatch.setattr(clients, "record_call", lambda **row: rows.append(row))
    monkeypatch.setattr(clients, "check_before_call", lambda: None)
    return rows


def reply(tokens_in=100, tokens_out=50, cost=None, llm_output=None):
    message = AIMessage(
        "hi",
        usage_metadata={
            "input_tokens": tokens_in,
            "output_tokens": tokens_out,
            "total_tokens": tokens_in + tokens_out,
        },
    )
    generation = ChatGeneration(
        message=message, generation_info={"cost": cost} if cost is not None else None
    )
    return LLMResult(generations=[[generation]], llm_output=llm_output)


def run(handler, response, metadata=None, error=None):
    run_id = uuid.uuid4()
    handler.on_chat_model_start(
        {}, [[]], run_id=run_id, metadata={"ls_model_name": "x/m", **(metadata or {})}
    )
    if error:
        handler.on_llm_error(error, run_id=run_id)
    else:
        handler.on_llm_end(response, run_id=run_id)


def test_a_call_is_recorded_with_openrouters_own_cost(written):
    run(LedgerHandler("tutor"), reply(cost=0.00042))
    [row] = written
    assert row["purpose"] == "tutor"
    assert row["model"] == "x/m"
    assert (row["tokens_in"], row["tokens_out"]) == (100, 50)
    assert row["cost_usd"] == 0.00042
    assert row["cost_estimated"] is False
    assert row["status"] == "ok"


def test_a_non_streamed_reply_carries_its_cost_in_the_token_usage(written):
    run(LedgerHandler("guard"), reply(llm_output={"token_usage": {"cost": 0.5}}))
    assert written[0]["cost_usd"] == 0.5


def test_without_a_cost_the_list_price_is_used_and_marked_estimated(
    written, monkeypatch
):
    monkeypatch.setattr(clients, "prices_for", lambda model: (0.00001, 0.00002))
    run(LedgerHandler("tutor"), reply())
    assert written[0]["cost_usd"] == pytest.approx(0.002)
    assert written[0]["cost_estimated"] is True


def test_an_unknown_price_leaves_the_cost_empty(written, monkeypatch):
    monkeypatch.setattr(clients, "prices_for", lambda model: (None, None))
    run(LedgerHandler("tutor"), reply())
    assert written[0]["cost_usd"] is None
    assert written[0]["cost_estimated"] is False


def test_a_failed_call_is_recorded(written):
    run(LedgerHandler("scan"), None, error=TimeoutError("slow"))
    assert written[0]["status"] == "failed"
    assert written[0]["purpose"] == "scan"


def test_the_caller_can_name_the_purpose_and_a_second_try_is_retried(written):
    run(
        LedgerHandler("question"),
        reply(cost=0.1),
        metadata={"purpose": "grader", "attempt": 2},
    )
    assert written[0]["purpose"] == "grader"
    assert written[0]["status"] == "retried"


def test_a_call_over_the_limit_is_refused_before_it_starts(written, monkeypatch):
    def refuse():
        raise DailyLimitReached()

    monkeypatch.setattr(clients, "check_before_call", refuse)
    with pytest.raises(DailyLimitReached):
        run(LedgerHandler("tutor"), reply())
    assert written == []


def test_a_chat_call_the_client_retried_is_recorded_as_retried(written):
    handler = LedgerHandler("tutor")
    run_id = uuid.uuid4()
    handler.on_chat_model_start(
        {}, [[]], run_id=run_id, metadata={"ls_model_name": "m"}
    )
    # The client made the request, got a 429, and made it again.
    clients._count_request(None)
    clients._count_request(None)
    handler.on_llm_end(reply(cost=0.1), run_id=run_id)
    assert written[0]["status"] == "retried"


def test_a_chat_call_with_one_request_is_ok(written):
    handler = LedgerHandler("tutor")
    run_id = uuid.uuid4()
    handler.on_chat_model_start(
        {}, [[]], run_id=run_id, metadata={"ls_model_name": "m"}
    )
    clients._count_request(None)
    handler.on_llm_end(reply(cost=0.1), run_id=run_id)
    assert written[0]["status"] == "ok"
