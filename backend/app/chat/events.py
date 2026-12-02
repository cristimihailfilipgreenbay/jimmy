"""The server-sent events of `POST /threads/{id}/messages` (docs/api.md section 3).

One model per event, with the event name in `type`. Every event the Tutor stream sends is
checked against these before it leaves the server, and the same models are published in the
OpenAPI schema so a CI check can compare them with the frontend's Zod schemas.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, TypeAdapter

from app.chat.schemas import CitationOut


class TokenEvent(BaseModel):
    type: Literal["token"]
    text: str


class ResetEvent(BaseModel):
    type: Literal["reset"]


class ToolCallEvent(BaseModel):
    type: Literal["tool_call"]
    tool: str
    status: Literal["started", "finished", "failed"]
    description: str | None = None
    found: int | None = None


class CitationEvent(CitationOut):
    type: Literal["citation"]


class ConflictPayload(BaseModel):
    topic: str
    notes: CitationOut
    other: CitationOut


class InterruptEvent(BaseModel):
    type: Literal["interrupt"]
    interrupt_id: str
    kind: Literal["conflict"]
    payload: ConflictPayload


class CostEvent(BaseModel):
    type: Literal["cost"]
    tokens_in: int
    tokens_out: int
    usd: float | None


class ErrorEvent(BaseModel):
    type: Literal["error"]
    code: str
    message: str


class DoneEvent(BaseModel):
    type: Literal["done"]
    message_id: str
    trace_id: str | None
    content: str


StreamEvent = Annotated[
    TokenEvent
    | ResetEvent
    | ToolCallEvent
    | CitationEvent
    | InterruptEvent
    | CostEvent
    | ErrorEvent
    | DoneEvent,
    Field(discriminator="type"),
]
stream_event = TypeAdapter(StreamEvent)
