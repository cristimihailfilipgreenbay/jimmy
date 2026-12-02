"""The one place a model client is made (ADR 0006).

Every chat model comes from `chat_model`, which attaches the ledger's callback, and
`embed_texts` (`app/documents/embeddings.py`) writes its own rows. A call site that uses
these cannot forget to record the call or to check the Daily limit."""

import time
from dataclasses import dataclass
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler
from langchain_openai import ChatOpenAI

from app.chat.cost import calculate_cost
from app.config import get_settings
from app.ledger.service import check_before_call, record_call
from app.settings.openrouter import prices_for

OPENROUTER_BASE = "https://openrouter.ai/api/v1"


@dataclass
class _Started:
    began: float
    purpose: str
    model: str
    status: str


class LedgerHandler(BaseCallbackHandler):
    """Checks the limit before a chat model call and writes the ledger row after it."""

    # An error here must reach the caller (the limit refuses the call), and the
    # handler must run in the caller's thread so it sees the call's scope.
    raise_error = True
    run_inline = True

    def __init__(self, purpose: str):
        self.purpose = purpose
        self._started: dict[UUID, _Started] = {}

    def on_chat_model_start(self, serialized, messages, *, run_id, metadata=None, **kw):
        check_before_call()
        metadata = metadata or {}
        params = kw.get("invocation_params") or {}
        model = metadata.get("ls_model_name") or params.get("model") or ""
        self._started[run_id] = _Started(
            began=time.monotonic(),
            purpose=metadata.get("purpose") or self.purpose,
            model=model,
            status="retried" if metadata.get("attempt", 1) > 1 else "ok",
        )

    def on_llm_end(self, response, *, run_id, **kw):
        started = self._started.pop(run_id, None)
        if started is None:
            return
        tokens_in = tokens_out = 0
        cost = None
        for generations in response.generations:
            for generation in generations:
                usage = getattr(generation.message, "usage_metadata", None) or {}
                tokens_in += usage.get("input_tokens", 0)
                tokens_out += usage.get("output_tokens", 0)
                found = (generation.generation_info or {}).get("cost")
                if found is not None:
                    cost = (cost or 0) + float(found)
        if cost is None:
            token_usage = (response.llm_output or {}).get("token_usage") or {}
            if token_usage.get("cost") is not None:
                cost = float(token_usage["cost"])
        estimated = False
        if cost is None and (tokens_in or tokens_out):
            price_in, price_out = prices_for(started.model)
            cost = calculate_cost(tokens_in, tokens_out, price_in, price_out)
            estimated = cost is not None
        record_call(
            purpose=started.purpose,
            model=started.model,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=cost,
            cost_estimated=estimated,
            latency_ms=round((time.monotonic() - started.began) * 1000),
            status=started.status,
        )

    def on_llm_error(self, error, *, run_id, **kw):
        started = self._started.pop(run_id, None)
        if started is None:
            return
        record_call(
            purpose=started.purpose,
            model=started.model,
            latency_ms=round((time.monotonic() - started.began) * 1000),
            status="failed",
        )


class OpenRouterChat(ChatOpenAI):
    """ChatOpenAI that keeps OpenRouter's own cost from a streamed reply.

    LangChain turns a stream's final `usage` into token counts and drops the rest."""

    def _convert_chunk_to_generation_chunk(self, chunk, *args, **kwargs):
        result = super()._convert_chunk_to_generation_chunk(chunk, *args, **kwargs)
        cost = (chunk.get("usage") or {}).get("cost")
        if result is not None and cost is not None:
            result.generation_info = {**(result.generation_info or {}), "cost": cost}
        return result


def chat_model(purpose: str, name: str, **options) -> ChatOpenAI:
    """A chat model on OpenRouter whose calls go to the ledger as `purpose`."""
    settings = get_settings()
    return OpenRouterChat(
        model=name,
        base_url=OPENROUTER_BASE,
        api_key=settings.openrouter_api_key,
        extra_body={"usage": {"include": True}},
        callbacks=[LedgerHandler(purpose)],
        **options,
    )
