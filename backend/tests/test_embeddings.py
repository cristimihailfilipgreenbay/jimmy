"""Embedding requests: retried on 429 and 5xx with backoff, recorded as retried or failed."""

from types import SimpleNamespace

import httpx
import pytest

from app.documents import embeddings
from app.documents.embeddings import EmbeddingError, embed_texts


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    monkeypatch.setattr(
        embeddings,
        "get_settings",
        lambda: SimpleNamespace(
            openrouter_api_key="key",
            embedding_model="e/m",
            model_max_retries=2,
            model_timeout_seconds=5,
        ),
    )
    monkeypatch.setattr(embeddings, "check_before_call", lambda: None)
    monkeypatch.setattr(embeddings, "prices_for", lambda model: (None, None))
    monkeypatch.setattr(embeddings.time, "sleep", lambda seconds: slept.append(seconds))
    slept.clear()


slept: list[float] = []
OK = {
    "data": [{"index": 0, "embedding": [0.1]}],
    "usage": {"prompt_tokens": 3, "cost": 0.01},
}


def serve(monkeypatch, statuses):
    """Answer the requests with these statuses in turn; 200 gives a vector."""
    calls = []
    rows = []

    def handler(request):
        status = statuses[min(len(calls), len(statuses) - 1)]
        calls.append(status)
        return httpx.Response(status, json=OK if status == 200 else {})

    real = httpx.Client
    monkeypatch.setattr(
        embeddings.httpx,
        "Client",
        lambda **kw: real(transport=httpx.MockTransport(handler), **kw),
    )
    monkeypatch.setattr(embeddings, "record_call", lambda **row: rows.append(row))
    return calls, rows


def test_a_429_then_success_is_retried_with_backoff_and_recorded_as_retried(
    monkeypatch,
):
    calls, rows = serve(monkeypatch, [429, 503, 200])
    assert embed_texts(["a"]) == [[0.1]]
    assert calls == [429, 503, 200]
    assert slept == [0.5, 1.0]
    assert [r["status"] for r in rows] == ["retried"]


def test_a_call_that_keeps_failing_gives_up_after_two_retries_and_is_recorded(
    monkeypatch,
):
    calls, rows = serve(monkeypatch, [500])
    with pytest.raises(EmbeddingError):
        embed_texts(["a"])
    assert len(calls) == 3
    assert [r["status"] for r in rows] == ["failed"]


def test_a_400_is_not_retried(monkeypatch):
    calls, rows = serve(monkeypatch, [400])
    with pytest.raises(EmbeddingError):
        embed_texts(["a"])
    assert calls == [400]
    assert slept == []
    assert [r["status"] for r in rows] == ["failed"]


def test_a_first_try_is_recorded_ok(monkeypatch):
    _calls, rows = serve(monkeypatch, [200])
    embed_texts(["a"])
    assert rows[0]["status"] == "ok"
    assert rows[0]["cost_usd"] == 0.01
