"""Compacting a long chat: when it happens, what is kept, what the Tutor is sent."""

import uuid
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from app.chat import compaction
from app.chat.compaction import (
    compact_if_needed,
    estimate_tokens,
    live_messages,
    model_history,
    needs_compaction,
)
from app.ledger.service import DailyLimitReached


def msg(role, text):
    return SimpleNamespace(id=uuid.uuid4(), role=role, content=text)


def chat(turns, size=150):
    rows = []
    for n in range(turns):
        rows += [
            msg("user", f"q{n} " + "x" * size),
            msg("assistant", f"a{n} " + "y" * size),
        ]
    return rows


def thread(summary=None, through=None):
    return SimpleNamespace(id=uuid.uuid4(), summary=summary, summary_through=through)


class Session:
    commits = 0

    def commit(self):
        self.commits += 1


class Summariser:
    def __init__(self, text="They study osmosis.", error=None):
        self.text, self.error, self.seen = text, error, []

    def invoke(self, messages, config=None):
        self.seen.append((messages, config))
        if self.error:
            raise self.error
        return AIMessage(self.text)


@pytest.fixture(autouse=True)
def small_window(monkeypatch):
    monkeypatch.setattr(
        compaction,
        "get_settings",
        lambda: SimpleNamespace(
            compaction_threshold=0.6,
            compaction_keep_messages=6,
            background_model="b/m",
            openrouter_api_key="k",
        ),
    )
    # 1,000 tokens: the threshold is 600 tokens, about 2,400 characters.
    monkeypatch.setattr(compaction, "context_window", lambda model: 1000)


def test_the_estimate_is_four_characters_to_a_token():
    assert estimate_tokens(["x" * 400]) == 101


def test_compaction_starts_past_the_threshold_only():
    assert not needs_compaction(600, 1000, 0.6)
    assert needs_compaction(601, 1000, 0.6)


def test_a_short_chat_is_left_alone():
    t, rows, model = thread(), chat(3), Summariser()
    assert not compact_if_needed(Session(), t, rows, "m", model)
    assert model.seen == [] and t.summary is None


def test_a_long_chat_keeps_the_last_six_messages_and_summarises_the_rest():
    t, rows, model, session = thread(), chat(10), Summariser(), Session()
    assert compact_if_needed(session, t, rows, "m", model)
    assert t.summary == "They study osmosis."
    assert t.summary_through == rows[-7].id
    assert live_messages(rows, t.summary_through) == rows[-6:]
    assert session.commits == 1
    # The call is the "summary" purpose in the ledger and carries the old messages.
    messages, config = model.seen[0]
    assert config == {"metadata": {"purpose": "summary"}}
    assert "q0" in messages[1].content and "a9" not in messages[1].content


def test_a_second_summary_builds_on_the_first():
    t, rows, model = thread(), chat(10), Summariser("one")
    compact_if_needed(Session(), t, rows, "m", model)
    rows += chat(10)
    model.text = "two"
    assert compact_if_needed(Session(), t, rows, "m", model)
    assert "Summary so far:\none" in model.seen[1][0][1].content
    assert t.summary == "two"
    assert t.summary_through == rows[-7].id


def test_the_tutor_gets_the_summary_then_the_messages_it_does_not_cover():
    t, rows = thread(), chat(10)
    compact_if_needed(Session(), t, rows, "m", Summariser())
    history = model_history(t, rows)
    assert isinstance(history[0], SystemMessage)
    assert "They study osmosis." in history[0].content
    assert "never a source" in history[0].content
    assert [type(h) for h in history[1:]] == [HumanMessage, AIMessage] * 3


def test_a_chat_without_a_summary_is_sent_whole():
    rows = chat(2)
    assert len(model_history(thread(), rows)) == 4


def test_a_summary_that_cannot_be_written_leaves_the_chat_as_it_was():
    t, rows = thread(), chat(10)
    assert not compact_if_needed(
        Session(), t, rows, "m", Summariser(error=TimeoutError())
    )
    assert t.summary is None and t.summary_through is None


def test_the_daily_limit_is_not_hidden():
    with pytest.raises(DailyLimitReached):
        compact_if_needed(
            Session(), thread(), chat(10), "m", Summariser(error=DailyLimitReached())
        )


def test_a_vanished_boundary_message_falls_back_to_the_whole_chat():
    rows = chat(2)
    assert live_messages(rows, uuid.uuid4()) == rows
