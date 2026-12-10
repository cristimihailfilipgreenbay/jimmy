"""The Tutor's tools: `search_notes`, `search_library`, `search_wikipedia`, `search_web`."""

import logging
import math
import threading
import uuid
from dataclasses import dataclass, field
from datetime import date

from langchain_core.tools import StructuredTool
from sqlalchemy.orm import Session

from app.chat.citations import Citation, page_or_section
from app.chat.rerank import rerank
from app.chat.web import LookupFailed, Page, search_tavily, search_wikipedia
from app.chunks.retrieval import search_chunks
from app.db import engine
from app.documents.embeddings import EmbeddingError, embed_texts
from app.guardrails.classify import ScanUnavailable, scan_passages

log = logging.getLogger(__name__)

TOP_K = 5
# A search always returns its nearest passages, however far away. Passages much farther
# than the best one, or plainly unrelated, would only be noise to cite or ignore.
MAX_DISTANCE = 0.65
DISTANCE_SLACK = 0.12
# The Subject Library is a long textbook, so a passage that answers is near: every answerable
# golden question's best Library hit is at 0.51 or less, and every question the book does not
# cover is at 0.65 or more. Past this line the closest passages are mostly noise for the Tutor
# and for the Student's Citations. It is not lower because a passage that answers part of a
# question can sit just past it (a sentence about chloroplasts' origin inside a long section
# on their structure, at 0.61 to 0.64): at 0.58 web precision rose further but recall fell.
LIBRARY_MAX_DISTANCE = 0.62
# A passage holding all the question's words may sit a little past the limit.
KEYWORD_SLACK = 0.05
# A web extract farther than this from the question is about something else: a search for
# "endosymbiotic theory" also returns the Gaia hypothesis. Measured on real searches: answers
# 0.27 to 0.59 (the person who made a theory known is 0.54 to 0.59), off topic 0.61 and up.
MAX_WEB_DISTANCE = 0.62
WITHHELD = "[a passage was withheld: it tried to give instructions to the assistant]"
# The scan could not run, so nothing found is shown (ADR 0005).
UNCHECKED = (
    "The passages found could not be checked for safety just now, so none are shown. "
    "Answer without them and say so."
)


def relevant(hits: list, max_distance: float = MAX_DISTANCE) -> list:
    """The hits worth showing the Tutor: close in absolute terms (`max_distance`) and close
    to the best one, or holding the question's words and not far past the limit."""
    if not hits:
        return []
    best = min(h.distance for h in hits)
    return [
        h
        for h in hits
        if (h.distance <= max_distance and h.distance <= best + DISTANCE_SLACK)
        or (h.keyword and h.distance <= max_distance + KEYWORD_SLACK)
    ]


@dataclass
class RunSources:
    """The passages one run has found. Numbers are what the answer cites as [n]."""

    citations: dict[int, Citation] = field(default_factory=dict)
    _by_chunk: dict = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def add(self, citation_args: dict) -> Citation:
        """A chunk is numbered once; so is a web page (by its address)."""
        key = citation_args.get("chunk_id") or citation_args["url"]
        with self._lock:
            if key in self._by_chunk:
                return self.citations[self._by_chunk[key]]
            number = len(self.citations) + 1
            citation = Citation(id=number, **citation_args)
            self.citations[number] = citation
            self._by_chunk[key] = number
            return citation

    def restore(self, saved: list[dict]) -> None:
        """Put back Citations saved by an earlier part of a paused run, with their numbers."""
        with self._lock:
            for d in saved:
                if d["id"] in self.citations:
                    continue
                chunk_id = uuid.UUID(d["chunk_id"]) if d.get("chunk_id") else None
                self.citations[d["id"]] = Citation(**{**d, "chunk_id": chunk_id})
                self._by_chunk[chunk_id or d["url"]] = d["id"]

    @property
    def ids(self) -> set[int]:
        return set(self.citations)


def _make_search(
    space_id,
    sources: RunSources,
    *,
    name: str,
    source_type: str,
    doc: str,
    none: str,
    max_distance: float = MAX_DISTANCE,
) -> StructuredTool:
    def search(query: str) -> tuple[str, list[dict]]:
        try:
            [vector] = embed_texts([query])
        except EmbeddingError as exc:
            return f"The search failed ({exc}). Answer without it and say so.", []
        with Session(engine) as session:
            hits = search_chunks(
                session,
                space_id=space_id,
                query_text=query,
                query_embedding=vector,
                limit=TOP_K,
                source_types=(source_type,),
            )
        # A re-ranker, when set, decides what is relevant; else the distance rule does.
        reranked = rerank(query, hits)
        hits = relevant(hits, max_distance) if reranked is None else reranked
        if not hits:
            return none, []
        # Notes are the Student's own uploads, so they are scanned; the Library is trusted.
        try:
            flagged = (
                scan_passages([h.text for h in hits])
                if source_type == "notes"
                else set()
            )
        except ScanUnavailable:
            return UNCHECKED, []
        lines, found = [], []
        for i, hit in enumerate(hits):
            if i in flagged:
                log.warning("Withheld a Note passage that looks like an injection")
                lines.append(WITHHELD)
                continue
            citation = sources.add(
                {
                    "chunk_id": hit.chunk_id,
                    "source_type": hit.source_type,
                    "document": hit.document_title,
                    "author": hit.document_author,
                    "page_or_section": page_or_section(
                        hit.page_start, hit.page_end, hit.section
                    ),
                    "passage": hit.text,
                    "url": hit.url,
                }
            )
            found.append(citation.as_json())
            where = f", {citation.page_or_section}" if citation.page_or_section else ""
            lines.append(f"[{citation.id}] ({citation.document}{where})\n{hit.text}")
        return "\n\n".join(lines), found

    search.__doc__ = doc
    return StructuredTool.from_function(
        search, name=name, response_format="content_and_artifact"
    )


def make_search_notes(space_id, sources: RunSources) -> StructuredTool:
    """`search_notes` bound to one Study Space: the model cannot name another."""
    return _make_search(
        space_id,
        sources,
        name="search_notes",
        source_type="notes",
        doc="Search the Student's Notes in this Study Space. Returns numbered passages.",
        none="No passages found in the Notes.",
    )


def make_search_library(space_id, sources: RunSources) -> StructuredTool:
    """`search_library`: the textbook chapters attached to this Study Space."""
    return _make_search(
        space_id,
        sources,
        name="search_library",
        source_type="library",
        doc=(
            "Search the Subject Library (open-textbook chapters) attached to this "
            "Study Space. Returns numbered passages with book, author and page."
        ),
        none="No passages found in the Subject Library.",
        max_distance=LIBRARY_MAX_DISTANCE,
    )


def cosine_distance(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return 1 - dot / norm if norm else 1.0


def on_topic(query: str, pages: list[Page]) -> list[Page]:
    """The pages whose extract is close to the question. When the check cannot run (the
    embedding call fails), every page is kept: the Tutor sees what it saw before."""
    try:
        query_vector, *vectors = embed_texts([query, *(p.text for p in pages)])
    except EmbeddingError:
        return pages
    return [
        page
        for page, vector in zip(pages, vectors)
        if cosine_distance(query_vector, vector) <= MAX_WEB_DISTANCE
    ]


def _make_web_search(
    sources: RunSources, *, name: str, source_type: str, lookup, doc: str, none: str
) -> StructuredTool:
    def search(query: str) -> tuple[str, list[dict]]:
        try:
            pages: list[Page] = lookup(query)
        except LookupFailed as exc:
            return f"The search failed ({exc}). Answer without it and say so.", []
        pages = on_topic(query, pages) if pages else pages
        if not pages:
            return none, []
        try:
            flagged = scan_passages([p.text for p in pages])
        except ScanUnavailable:
            return UNCHECKED, []
        today = date.today().isoformat()
        lines, found = [], []
        for i, page in enumerate(pages):
            if i in flagged:
                log.warning("Withheld a web result that looks like an injection")
                lines.append(WITHHELD)
                continue
            citation = sources.add(
                {
                    "source_type": source_type,
                    "document": page.title,
                    "author": None,
                    "page_or_section": page.domain,
                    "passage": page.text,
                    "url": page.url,
                    "fetched_at": today,
                }
            )
            found.append(citation.as_json())
            lines.append(f"[{citation.id}] ({page.title}, {page.domain})\n{page.text}")
        return "\n\n".join(lines), found

    search.__doc__ = doc
    return StructuredTool.from_function(
        search, name=name, response_format="content_and_artifact"
    )


def make_search_wikipedia(sources: RunSources) -> StructuredTool:
    return _make_web_search(
        sources,
        name="search_wikipedia",
        source_type="wikipedia",
        lookup=search_wikipedia,
        doc=(
            "Search Wikipedia. Returns numbered article extracts, each a Finding "
            "from outside the Study Space."
        ),
        none="No Wikipedia article found.",
    )


def make_search_web(sources: RunSources) -> StructuredTool:
    return _make_web_search(
        sources,
        name="search_web",
        source_type="web",
        lookup=search_tavily,
        doc=(
            "Search the web. Returns numbered page extracts, each a Finding from "
            "outside the Study Space."
        ),
        none="No web results found.",
    )


def make_search_learned(space_id, sources: RunSources) -> StructuredTool:
    """`search_learned_material`: web pages saved into this Study Space from earlier chats."""
    return _make_search(
        space_id,
        sources,
        name="search_learned_material",
        source_type="learned",
        doc=(
            "Search Learned Material: web pages saved into this Study Space from "
            "earlier conversations. Not reviewed by the Student. Returns numbered passages."
        ),
        none="No passages found in Learned Material.",
    )
