"""Re-rank the passages a search found with a re-ranker model (ADR 0007).

Optional: with `RERANK_MODEL` empty nothing here runs. Each call is a Model call in the
ledger. A failed or refused call never breaks a search: it returns None and the caller
keeps the passages as the search ranked them."""

import logging
import time

import httpx

from app.chunks.retrieval import Hit
from app.config import get_settings
from app.ledger.service import DailyLimitReached, check_before_call, record_call

log = logging.getLogger(__name__)

OPENROUTER_URL = "https://openrouter.ai/api/v1/rerank"


def parse_results(body: dict, hits: list[Hit], min_score: float) -> list[Hit]:
    """The hits the re-ranker scored at `min_score` or more, best first."""
    kept = [
        (float(r["relevance_score"]), hits[int(r["index"])])
        for r in body["results"]
        if float(r["relevance_score"]) >= min_score
    ]
    return [hit for _, hit in sorted(kept, key=lambda pair: -pair[0])]


def rerank(query: str, hits: list[Hit]) -> list[Hit] | None:
    """`hits` re-ordered and cut by relevance, or None when re-ranking is off or failed."""
    settings = get_settings()
    model = settings.rerank_model
    if not model or not settings.openrouter_api_key or not hits or not query.strip():
        return None
    try:
        check_before_call()
    except DailyLimitReached:
        return None
    began = time.monotonic()
    try:
        response = httpx.post(
            OPENROUTER_URL,
            headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
            json={
                "model": model,
                "query": query,
                "documents": [h.text for h in hits],
                "top_n": len(hits),
                "return_documents": False,
            },
            timeout=settings.model_timeout_seconds,
        )
        response.raise_for_status()
        body = response.json()
        kept = parse_results(body, hits, settings.rerank_min_score)
    except (httpx.HTTPError, KeyError, ValueError, IndexError) as exc:
        log.warning("Re-ranking failed, keeping the search order: %s", exc)
        record_call(
            purpose="rerank",
            model=model,
            latency_ms=round((time.monotonic() - began) * 1000),
            status="failed",
        )
        return None
    cost = (body.get("usage") or {}).get("cost")
    record_call(
        purpose="rerank",
        model=model,
        cost_usd=float(cost) if cost is not None else None,
        latency_ms=round((time.monotonic() - began) * 1000),
    )
    return kept
