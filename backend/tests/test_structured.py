"""`ask` returns a checked object, or raises when the reply cannot be used (ADR 0005)."""

from typing import ClassVar

import pytest
from openai import LengthFinishReasonError
from pydantic import BaseModel

from app.structured import ReplyUnusable, ask
from tests.fakes import JsonModel


class Verdict(BaseModel):
    ok: bool


class Scripted(JsonModel):
    def __init__(self, *replies):
        self.replies, self.calls, self.seen = list(replies), 0, None

    def invoke(self, messages):
        self.seen = messages
        reply = self.replies[min(self.calls, len(self.replies) - 1)]
        self.calls += 1
        if isinstance(reply, Exception):
            raise reply
        return type("R", (), {"content": reply, "text": reply})()


def test_a_good_reply_is_returned_as_the_schema_with_the_policy_and_text_sent():
    model = Scripted('{"ok": true}')
    assert ask(model, Verdict, "Policy", "Text", purpose="test") == Verdict(ok=True)
    assert [m.content for m in model.seen] == ["Policy", "Text"]
    assert model.calls == 1


def test_a_reply_that_is_cut_off_is_asked_for_again():
    model = Scripted('{"ok": tr', '{"ok": false}')
    assert ask(model, Verdict, "p", "t", purpose="test") == Verdict(ok=False)
    assert model.calls == 2


@pytest.mark.parametrize("reply", ['{"ok": "maybe"}', "{}", "not json", ""])
def test_a_reply_that_does_not_fit_is_unusable_after_a_retry(reply):
    model = Scripted(reply)
    with pytest.raises(ReplyUnusable):
        ask(model, Verdict, "p", "t", purpose="test")
    assert model.calls == 2


def test_the_number_of_attempts_can_be_one():
    model = Scripted("not json")
    with pytest.raises(ReplyUnusable):
        ask(model, Verdict, "p", "t", purpose="test", attempts=1)
    assert model.calls == 1


def test_a_reply_cut_off_by_the_token_limit_counts_as_unusable():
    model = Scripted(LengthFinishReasonError(completion=_Completion()))
    with pytest.raises(ReplyUnusable):
        ask(model, Verdict, "p", "t", purpose="test")
    assert model.calls == 2


def test_a_connection_error_is_not_the_replys_fault_and_is_not_retried_here():
    model = Scripted(ConnectionError("down"))
    with pytest.raises(ConnectionError):
        ask(model, Verdict, "p", "t", purpose="test")
    assert model.calls == 1


def test_a_refusal_with_no_parsed_object_is_unusable():
    class Refuses:
        def with_structured_output(self, schema, **_):
            return self

        def invoke(self, _messages, config=None):
            return None

    with pytest.raises(ReplyUnusable):
        ask(Refuses(), Verdict, "p", "t", purpose="test")


class _Completion:
    """Enough of an OpenAI completion for the length error's message."""

    usage = None
    choices = ()
    model_config: ClassVar[dict] = {}

    def __init__(self):
        self.id = "c"
