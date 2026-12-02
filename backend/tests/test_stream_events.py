"""A stream event that does not match its model never reaches the browser."""

import json

from app.chat.router import _sse
from app.chat.runner import Event


def sent(*events: Event) -> list[tuple[str, dict]]:
    out = []
    for block in _sse(iter(events)):
        head, body = block.strip().split("\ndata: ")
        out.append((head.removeprefix("event: "), json.loads(body)))
    return out


def test_valid_events_pass_through_unchanged():
    events = [
        Event("token", {"text": "Hi"}),
        Event("reset"),
        Event("tool_call", {"tool": "search_notes", "status": "finished", "found": 2}),
        Event("cost", {"tokens_in": 10, "tokens_out": 5, "usd": None}),
        Event("done", {"message_id": "m1", "trace_id": None, "content": "Hi"}),
    ]
    assert sent(*events) == [(e.type, e.data) for e in events]


def test_a_payload_that_does_not_match_becomes_an_error_event():
    # `text` is missing from the token event.
    ((name, data),) = sent(Event("token", {"txt": "Hi"}))
    assert name == "error" and data["code"] == "invalid_event"


def test_an_unknown_event_type_becomes_an_error_event():
    ((name, data),) = sent(Event("tokn", {"text": "Hi"}))
    assert name == "error" and data["code"] == "invalid_event"
