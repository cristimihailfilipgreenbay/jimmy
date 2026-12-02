"""The models OpenRouter offers, with their list prices (dollars per token)."""

import logging
import time

import httpx

from app.config import get_settings

log = logging.getLogger(__name__)

MODELS_URL = "https://openrouter.ai/api/v1/models"
CACHE_SECONDS = 3600

_cache: tuple[float, list[dict]] | None = None


class ModelListUnavailable(Exception):
    pass


def _price(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def fetch_models() -> list[dict]:
    """Chat models sorted by id: `id`, `name`, `prompt` and `completion` prices.

    Kept for an hour, so an answer never waits on this list."""
    global _cache
    if _cache and time.monotonic() - _cache[0] < CACHE_SECONDS:
        return _cache[1]
    try:
        res = httpx.get(MODELS_URL, timeout=10)
        res.raise_for_status()
        data = res.json()["data"]
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        raise ModelListUnavailable(str(exc)) from exc
    models = []
    for item in data:
        outputs = (item.get("architecture") or {}).get("output_modalities") or ["text"]
        if "text" not in outputs or not item.get("id"):
            continue
        pricing = item.get("pricing") or {}
        models.append(
            {
                "id": item["id"],
                "name": item.get("name") or item["id"],
                "context_length": item.get("context_length"),
                "prompt": _price(pricing.get("prompt")),
                "completion": _price(pricing.get("completion")),
                # A model that does not list `temperature` ignores it.
                "supports_temperature": "temperature"
                in (item.get("supported_parameters") or []),
            }
        )
    models.sort(key=lambda m: m["id"])
    _cache = (time.monotonic(), models)
    return models


def prices_for(model: str) -> tuple[float | None, float | None]:
    """The model's (prompt, completion) prices, or (None, None) when unknown or the list
    cannot be fetched."""
    if not model:
        return None, None
    try:
        for m in fetch_models():
            if m["id"] == model:
                return m["prompt"], m["completion"]
    except ModelListUnavailable:
        log.warning("Could not fetch OpenRouter prices", exc_info=True)
    return None, None


def supports_temperature(model: str) -> bool | None:
    """Whether the model takes a temperature; None when that cannot be found out."""
    try:
        for m in fetch_models():
            if m["id"] == model:
                return m["supports_temperature"]
    except ModelListUnavailable:
        log.warning("Could not fetch OpenRouter models", exc_info=True)
    return None


def context_window(model: str) -> int:
    """The model's context window in tokens; the configured default when it is unknown."""
    try:
        for m in fetch_models():
            if m["id"] == model and m.get("context_length"):
                return int(m["context_length"])
    except ModelListUnavailable:
        log.warning("Could not fetch OpenRouter models", exc_info=True)
    return get_settings().default_context_window
