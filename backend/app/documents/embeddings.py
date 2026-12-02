"""Embeddings through OpenRouter. Every request is a Model call in the ledger (ADR 0006)."""

import time

import httpx

from app.chat.cost import calculate_cost
from app.config import get_settings
from app.ledger.service import check_before_call, record_call
from app.settings.openrouter import prices_for

OPENROUTER_URL = "https://openrouter.ai/api/v1/embeddings"
BATCH = 64


class EmbeddingError(Exception):
    pass


def embed_texts(texts: list[str]) -> list[list[float]]:
    """One vector per text, in order, from the configured EMBEDDING_MODEL.

    Raises `DailyLimitReached` when the Student or the app has spent the day's allowance."""
    settings = get_settings()
    if not settings.openrouter_api_key:
        raise EmbeddingError("OPENROUTER_API_KEY is not set.")
    model = settings.embedding_model
    vectors: list[list[float]] = []
    with httpx.Client(timeout=60) as client:
        for start in range(0, len(texts), BATCH):
            batch = texts[start : start + BATCH]
            check_before_call()
            began = time.monotonic()
            tokens = 0
            cost = None
            estimated = False
            try:
                response = client.post(
                    OPENROUTER_URL,
                    headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
                    json={
                        "model": model,
                        "input": batch,
                        "usage": {"include": True},
                    },
                )
                response.raise_for_status()
                body = response.json()
                data = sorted(body["data"], key=lambda d: d["index"])
                usage = body.get("usage") or {}
                tokens = int(usage.get("prompt_tokens") or 0)
                if usage.get("cost") is not None:
                    cost = float(usage["cost"])
                elif tokens:
                    price_in, _ = prices_for(model)
                    cost = calculate_cost(
                        tokens, 0, price_in, 0.0 if price_in else None
                    )
                    estimated = cost is not None
            except (httpx.HTTPError, KeyError, ValueError) as exc:
                record_call(
                    purpose="embedding",
                    model=model,
                    latency_ms=round((time.monotonic() - began) * 1000),
                    status="failed",
                )
                raise EmbeddingError(f"The embedding request failed: {exc}") from exc
            record_call(
                purpose="embedding",
                model=model,
                tokens_in=tokens,
                cost_usd=cost,
                cost_estimated=estimated,
                latency_ms=round((time.monotonic() - began) * 1000),
            )
            if len(data) != len(batch):
                raise EmbeddingError("The embedding service returned too few vectors.")
            vectors.extend(item["embedding"] for item in data)
    return vectors
