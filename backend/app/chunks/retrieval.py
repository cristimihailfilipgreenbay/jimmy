"""The one place that reads chunks (ADR 0001).

`space_id` is a required argument, and it is always part of the query, so one Study
Space cannot read another's Notes. No other module may query `Chunk`.

Search is hybrid (ADR 0007): a vector query and a full-text query, both filtered by
`space_id`, merged with Reciprocal Rank Fusion.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session

from app.chunks.models import Chunk
from app.documents.models import Document
from app.learned.models import LearnedMaterial

DEFAULT_SOURCES = ("notes", "library")
# Assessments (Quiz, Test, Flashcards) pass ("approved",): ADR 0002.
ANY_STATUS = ("unreviewed", "approved")
# Each list is cut at this many before the merge, so a rare word still reaches the top.
CANDIDATES = 20
# The usual Reciprocal Rank Fusion constant: a higher value flattens the lists' tops.
RRF_K = 60


@dataclass(frozen=True)
class Hit:
    chunk_id: uuid.UUID
    document_id: uuid.UUID | None
    document_title: str
    document_author: str | None
    source_type: str
    # Learned Material only: where the page came from.
    url: str | None
    text: str
    page_start: int | None
    page_end: int | None
    section: str | None
    # Cosine distance to the question, for every hit (also one found only by keyword).
    distance: float
    # The question's words appear in the passage (the full-text search found it).
    keyword: bool = False


def _base(
    space_id: uuid.UUID,
    query_embedding: list[float],
    source_types: tuple[str, ...],
    learned_status: tuple[str, ...],
) -> Select:
    if not isinstance(space_id, uuid.UUID):
        raise TypeError("space_id is required to search chunks")
    distance = Chunk.embedding.cosine_distance(query_embedding).label("distance")
    # Both joins repeat the space_id check, so a chunk can never borrow another
    # Space's document or Learned Material.
    return (
        select(
            Chunk,
            func.coalesce(Document.title, LearnedMaterial.title),
            func.coalesce(Document.author, LearnedMaterial.publisher),
            LearnedMaterial.url,
            distance,
        )
        .outerjoin(
            Document,
            and_(Document.id == Chunk.document_id, Document.space_id == space_id),
        )
        .outerjoin(
            LearnedMaterial,
            and_(
                LearnedMaterial.id == Chunk.learned_material_id,
                LearnedMaterial.space_id == space_id,
            ),
        )
        .where(
            Chunk.space_id == space_id,
            Chunk.source_type.in_(source_types),
            or_(
                and_(
                    Document.id.is_not(None),
                    Document.enabled.is_(True),
                    Document.status == "ready",
                ),
                and_(
                    LearnedMaterial.id.is_not(None),
                    LearnedMaterial.status.in_(learned_status),
                ),
            ),
        )
    )


def build_query(
    space_id: uuid.UUID,
    query_embedding: list[float],
    limit: int = 5,
    source_types: tuple[str, ...] = DEFAULT_SOURCES,
    learned_status: tuple[str, ...] = ANY_STATUS,
) -> Select:
    """The vector query: the nearest chunks by cosine distance."""
    if limit < 1:
        raise ValueError("limit must be at least 1")
    return (
        _base(space_id, query_embedding, source_types, learned_status)
        .order_by("distance")
        .limit(limit)
    )


def build_text_query(
    space_id: uuid.UUID,
    query_text: str,
    query_embedding: list[float],
    limit: int = 5,
    source_types: tuple[str, ...] = DEFAULT_SOURCES,
    learned_status: tuple[str, ...] = ANY_STATUS,
) -> Select:
    """The full-text query: chunks holding every content word of the question, best first."""
    if limit < 1:
        raise ValueError("limit must be at least 1")
    # `websearch_to_tsquery` takes plain words (it never raises on odd input), drops stop
    # words and requires all the rest: a match is a passage holding every content word of
    # the question, which is a strong signal. Looser matching drowned the vector hits.
    tsquery = func.websearch_to_tsquery("english", query_text)
    return (
        _base(space_id, query_embedding, source_types, learned_status)
        .where(Chunk.tsv.op("@@")(tsquery))
        .order_by(func.ts_rank_cd(Chunk.tsv, tsquery).desc())
        .limit(limit)
    )


def fuse(vector: list[Hit], text: list[Hit], limit: int) -> list[Hit]:
    """Reciprocal Rank Fusion: a chunk scores 1/(k+rank) in each list it appears in."""
    scores: dict[uuid.UUID, float] = {}
    by_id: dict[uuid.UUID, Hit] = {}
    for hits in (vector, text):
        for rank, hit in enumerate(hits, start=1):
            scores[hit.chunk_id] = scores.get(hit.chunk_id, 0.0) + 1 / (RRF_K + rank)
            by_id.setdefault(hit.chunk_id, hit)
    keyword = {h.chunk_id for h in text}
    ranked = sorted(scores, key=lambda cid: (-scores[cid], by_id[cid].distance))
    return [
        Hit(**{**by_id[cid].__dict__, "keyword": cid in keyword})
        for cid in ranked[:limit]
    ]


def _hits(session: Session, query: Select) -> list[Hit]:
    return [
        Hit(
            chunk_id=chunk.id,
            document_id=chunk.document_id,
            document_title=title,
            document_author=author,
            source_type=chunk.source_type,
            url=url,
            text=chunk.text,
            page_start=chunk.page_start,
            page_end=chunk.page_end,
            section=chunk.section,
            distance=dist,
        )
        for chunk, title, author, url, dist in session.execute(query)
    ]


def search_chunks(
    session: Session,
    *,
    space_id: uuid.UUID,
    query_text: str,
    query_embedding: list[float],
    limit: int = 5,
    source_types: tuple[str, ...] = DEFAULT_SOURCES,
    learned_status: tuple[str, ...] = ANY_STATUS,
) -> list[Hit]:
    """The best chunks for a question inside one Study Space: vector and keyword, fused."""
    pool = max(limit, CANDIDATES)
    vector = _hits(
        session,
        build_query(space_id, query_embedding, pool, source_types, learned_status),
    )
    text = (
        _hits(
            session,
            build_text_query(
                space_id,
                query_text,
                query_embedding,
                pool,
                source_types,
                learned_status,
            ),
        )
        if query_text.strip()
        else []
    )
    return fuse(vector, text, limit)
