import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.pagination import CursorPage
from app.study.schemas import SourceOut


class DraftIn(BaseModel):
    # Empty means every Topic in the Study Space.
    topic_ids: list[uuid.UUID] = []
    count: int = Field(default=5, ge=1, le=10)


class CardOut(BaseModel):
    id: uuid.UUID
    topic_id: uuid.UUID
    topic: str
    front: str
    back: str
    status: str
    was_edited: bool
    source: SourceOut
    created_at: datetime


class TopicRef(BaseModel):
    id: uuid.UUID
    name: str


class DeckPage(CursorPage[CardOut]):
    """One page of the deck. `total` follows the Topic filter, `total_all` does not."""

    total_all: int
    # The Topics that have approved cards, for the filter.
    topics: list[TopicRef]


class DraftOut(CardOut):
    """A draft with the pause to answer at POST /threads/{thread_id}/resume."""

    thread_id: uuid.UUID
    interrupt_id: str


class DraftBatchOut(BaseModel):
    """Drafts waiting for the Student, with the pause to answer at
    POST /threads/{thread_id}/resume."""

    thread_id: uuid.UUID
    interrupt_id: str
    cards: list[CardOut]


class FlashcardDecision(BaseModel):
    id: uuid.UUID
    action: Literal["approve", "reject", "edit"]
    front: str | None = None
    back: str | None = None


class StyleProposalOut(BaseModel):
    id: uuid.UUID
    text: str


class ReviewOut(BaseModel):
    approved: int
    rejected: int
    # Drafts of this batch still waiting.
    remaining: int
    # A card style the edits showed, waiting for the Student's Approval.
    style: StyleProposalOut | None


class CardReply(BaseModel):
    """One drafted flashcard, as the model replies with it (ADR 0005)."""

    front: str
    back: str


class StyleReply(BaseModel):
    """The style the Student's edits show, or an empty string when there is none."""

    style: str
