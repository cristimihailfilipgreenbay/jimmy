"""Ask a model for data and get a checked Pydantic object back (ADR 0005).

Every reply that is data goes through `ask`: the model is given the schema (OpenRouter's
structured outputs), and the reply is parsed into it. A reply that is cut off, empty or the
wrong shape is tried once more, then raised as `ReplyUnusable`, so no caller ever reads
JSON out of free text or turns a broken reply into a made-up value. What to do with an
unusable reply is each caller's decision (see ADR 0005): a grade goes to the Student as a
Dispute, the guard and the injection scan fail closed.
"""

import logging

from langchain_core.exceptions import OutputParserException
from langchain_core.messages import HumanMessage, SystemMessage
from openai import ContentFilterFinishReasonError, LengthFinishReasonError
from pydantic import BaseModel, ValidationError

log = logging.getLogger(__name__)

ATTEMPTS = 2

# What a reply that cannot be used looks like. A connection or server error is not in the
# list: it is not the reply's fault, and it reaches the caller unchanged.
_UNUSABLE = (
    ValidationError,
    OutputParserException,
    LengthFinishReasonError,
    ContentFilterFinishReasonError,
    ValueError,
)


class ReplyUnusable(Exception):
    """The model did not give a reply that fits the schema, even after a retry."""


def ask[T: BaseModel](
    model,
    schema: type[T],
    system: str,
    text: str,
    *,
    purpose: str,
    attempts: int = ATTEMPTS,
) -> T:
    """One question to `model`, answered as a `schema`. Raises `ReplyUnusable`.

    `purpose` is what the ledger records the call as (ADR 0006); a second try of the same
    question is recorded as retried."""
    runnable = model.with_structured_output(schema, method="json_schema")
    messages = [SystemMessage(system), HumanMessage(text)]
    last: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            reply = runnable.invoke(
                messages, config={"metadata": {"purpose": purpose, "attempt": attempt}}
            )
        except _UNUSABLE as exc:
            last = exc
            log.warning(
                "Unusable %s reply (attempt %d of %d): %s",
                schema.__name__,
                attempt,
                attempts,
                exc,
            )
            continue
        if isinstance(reply, schema):
            return reply
        last = ValueError(
            f"the reply was {type(reply).__name__}, not {schema.__name__}"
        )
        log.warning(
            "Unusable %s reply (attempt %d): %s", schema.__name__, attempt, last
        )
    raise ReplyUnusable(f"no usable {schema.__name__} reply") from last
