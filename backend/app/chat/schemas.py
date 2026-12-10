import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ThreadOut(BaseModel):
    id: uuid.UUID
    space_id: uuid.UUID
    kind: str
    title: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ThreadItemOut(BaseModel):
    """A chat in the list: its name, when it was last active and how long it is."""

    id: uuid.UUID
    # The Student's own name, else the first question trimmed.
    title: str
    created_at: datetime
    # When its last message was written.
    updated_at: datetime
    message_count: int


class ThreadRename(BaseModel):
    # Empty or missing: use the first question again.
    title: str | None = None


class CitationOut(BaseModel):
    id: int
    source_type: str
    document: str
    author: str | None
    page_or_section: str | None
    passage: str
    # Only a web Finding has these.
    url: str | None = None
    fetched_at: str | None = None


class MessageOut(BaseModel):
    id: uuid.UUID
    role: Literal["user", "assistant"]
    content: str
    citations: list[CitationOut]
    tokens_in: int | None
    tokens_out: int | None
    cost_usd: float | None
    trace_id: str | None
    model: str | None = None
    created_at: datetime
    # The Student's 👍/👎 on this answer, and why, if given.
    rating: Literal["up", "down"] | None = None
    rating_comment: str | None = None
    # True on the last message the Conversation summary covers: the chat shows an
    # "Earlier messages summarised" marker after it.
    summarised_through: bool = False

    model_config = {"from_attributes": True}


class MessageIn(BaseModel):
    content: str = Field(min_length=1, max_length=8000)


class ContextOut(BaseModel):
    """How full the model's context window is for a chat."""

    model: str
    window_tokens: int
    # An estimate of what the next question would send: the summary and the messages it
    # does not cover.
    used_tokens: int
    # Above this the Student is offered to summarise the older messages.
    threshold_tokens: int
    summarised: bool
    # There are older messages a summary could replace.
    compactable: bool
