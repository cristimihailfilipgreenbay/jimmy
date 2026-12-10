"""Retrieval on its own: does the passage that answers the question come back, and how high?

No language model is asked. A passage "answers" a golden question when it holds every
phrase in the question's `evidence`. The same index is searched twice, by vector only and
by the real hybrid search, so the report shows what the full-text half adds."""

import json
import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.chunks.retrieval import search_chunks
from app.db import engine
from app.documents.embeddings import embed_texts
from app.ledger.scope import call_scope
from eval.checks import Score, share
from eval.tutor import GOLDEN

TOP = 5


@dataclass
class Found:
    id: str
    question: str
    # 1-based position of the first passage that answers it, None when none of the top five does.
    vector: int | None
    hybrid: int | None


def first_answer(texts: list[str], evidence: list[str]) -> int | None:
    for position, text in enumerate(texts, start=1):
        lowered = text.lower()
        if all(phrase in lowered for phrase in evidence):
            return position
    return None


def _rank(hits, evidence) -> int | None:
    return first_answer([h.text for h in hits], evidence)


def measure(spaces: dict[str, uuid.UUID]) -> list[Found]:
    items = [i for i in json.loads(GOLDEN.read_text()) if i.get("evidence")]
    found = []
    with Session(engine) as session:
        for item in items:
            space_id = spaces[item["space"]]
            with call_scope(space_id):
                [vector] = embed_texts([item["question"]])

            def run(words: str, space_id=space_id, vector=vector, item=item):
                return search_chunks(
                    session,
                    space_id=space_id,
                    query_text=words,
                    query_embedding=vector,
                    limit=TOP,
                    source_types=(item["category"],),
                )

            found.append(
                Found(
                    item["id"],
                    item["question"],
                    _rank(run(""), item["evidence"]),
                    _rank(run(item["question"]), item["evidence"]),
                )
            )
    return found


def scores(found: list[Found]) -> list[Score]:
    def hit_rate(ranks):
        return share(sum(r is not None for r in ranks), len(ranks))

    def reciprocal(ranks):
        return sum(1 / r for r in ranks if r) / len(ranks) if ranks else None

    n = len(found)
    vector = [f.vector for f in found]
    hybrid = [f.hybrid for f in found]
    note = f"questions whose answering passage is in the top {TOP}"
    return [
        Score("Retrieval hit rate (hybrid)", hit_rate(hybrid), n, n, note),
        Score(
            "Retrieval reciprocal rank (hybrid)",
            reciprocal(hybrid),
            n,
            n,
            "1 / the position of the answering passage, averaged (1 is always first)",
        ),
        Score(
            "Retrieval hit rate (vector only)", hit_rate(vector), n, n, note, gate=False
        ),
        Score(
            "Retrieval reciprocal rank (vector only)",
            reciprocal(vector),
            n,
            n,
            "the same, without the full-text search",
            gate=False,
        ),
    ]
