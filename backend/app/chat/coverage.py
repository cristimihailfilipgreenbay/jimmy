"""What a Study Space covers, as a few lines for the Tutor.

A question the Notes and the Subject Library do not cover only costs searches there: the
nearest passages come back anyway, and the Student sees them as Citations. Knowing the
Topics and the textbook chapters lets the Tutor go straight to the web for such a question
(docs/adr/0007)."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.documents.models import Document
from app.topics.models import Topic

MAX_TOPICS = 40
MAX_CHAPTERS = 30


def coverage_text(topics: list[str], chapters: list[str]) -> str:
    """The lines for the prompt; empty when the Space has nothing to list."""
    lines = []
    if topics:
        lines.append(f"- Topics from the Student's Notes: {'; '.join(topics)}.")
    if chapters:
        lines.append(f"- Subject Library chapters: {'; '.join(chapters)}.")
    if not lines:
        return ""
    return "What this Study Space covers:\n" + "\n".join(lines)


def space_coverage(session: Session, space_id: uuid.UUID) -> str:
    topics = list(
        session.scalars(
            select(Topic.name)
            .where(
                Topic.space_id == space_id,
                Topic.merged_into_id.is_(None),
                Topic.status == "approved",
            )
            .order_by(Topic.name)
            .limit(MAX_TOPICS)
        )
    )
    chapters = list(
        session.scalars(
            select(Document.title)
            .where(
                Document.space_id == space_id,
                Document.kind == "library",
                Document.enabled.is_(True),
                Document.status == "ready",
            )
            .order_by(Document.title)
            .limit(MAX_CHAPTERS)
        )
    )
    return coverage_text(topics, chapters)
