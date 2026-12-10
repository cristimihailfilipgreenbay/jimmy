import uuid

from app.chat.rerank import parse_results, rerank
from app.chunks.retrieval import Hit


def _hit(name: str) -> Hit:
    return Hit(
        chunk_id=uuid.uuid4(),
        document_id=None,
        document_title=name,
        document_author=None,
        source_type="notes",
        url=None,
        text=name,
        page_start=None,
        page_end=None,
        section=None,
        distance=0.5,
    )


def test_hits_under_the_minimum_score_are_dropped_and_the_rest_ordered_by_score():
    hits = [_hit("a"), _hit("b"), _hit("c")]
    body = {
        "results": [
            {"index": 0, "relevance_score": 0.5},
            {"index": 1, "relevance_score": 0.2},
            {"index": 2, "relevance_score": 0.9},
        ]
    }
    kept = parse_results(body, hits, min_score=0.45)
    assert [h.document_title for h in kept] == ["c", "a"]


def test_every_hit_can_be_dropped():
    assert (
        parse_results(
            {"results": [{"index": 0, "relevance_score": 0.1}]}, [_hit("a")], 0.45
        )
        == []
    )


def test_without_a_model_nothing_runs(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(
        "app.chat.rerank.get_settings",
        lambda: SimpleNamespace(rerank_model="", openrouter_api_key="k"),
    )
    assert rerank("question", [_hit("a")]) is None
