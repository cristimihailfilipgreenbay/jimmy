import uuid

import pytest
from sqlalchemy.dialects import postgresql

from app.chunks.retrieval import build_query

VECTOR = [0.1] * 1536


def test_refuses_to_run_without_space_id():
    with pytest.raises(TypeError):
        build_query(None, VECTOR)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        build_query("not-a-uuid", VECTOR)  # type: ignore[arg-type]


def test_query_is_always_filtered_by_space_id():
    space_id = uuid.uuid4()
    compiled = build_query(space_id, VECTOR).compile(dialect=postgresql.dialect())
    sql = str(compiled)
    assert "chunks.space_id = " in sql
    assert sql.count("space_id = ") >= 3  # chunks, documents and learned_material
    assert space_id in compiled.params.values()


def test_query_only_reads_ready_enabled_documents_of_the_space():
    sql = str(build_query(uuid.uuid4(), VECTOR).compile(dialect=postgresql.dialect()))
    assert "documents.space_id = " in sql
    assert "documents.enabled IS true" in sql
    assert "documents.status = " in sql


def test_learned_material_is_joined_inside_the_space_and_filtered_by_status():
    sql = str(
        build_query(
            uuid.uuid4(),
            VECTOR,
            source_types=("learned",),
            learned_status=("approved",),
        ).compile(dialect=postgresql.dialect())
    )
    assert "learned_material.space_id = " in sql
    assert "learned_material.status IN " in sql


def _hit(name: str, distance: float = 0.3):
    from app.chunks.retrieval import Hit

    return Hit(
        chunk_id=uuid.UUID(int=int.from_bytes(name.encode().ljust(16, b"\0"), "big")),
        document_id=None,
        document_title=name,
        document_author=None,
        source_type="notes",
        url=None,
        text=name,
        page_start=None,
        page_end=None,
        section=None,
        distance=distance,
    )


def test_text_query_is_filtered_by_space_id_too():
    from app.chunks.retrieval import build_text_query

    space_id = uuid.uuid4()
    compiled = build_text_query(space_id, "chemiosmosis", VECTOR).compile(
        dialect=postgresql.dialect()
    )
    sql = str(compiled)
    assert "chunks.space_id = " in sql
    assert sql.count("space_id = ") >= 3
    assert space_id in compiled.params.values()
    assert "chunks.tsv @@" in sql


def test_fusion_puts_a_chunk_found_by_both_lists_first():
    from app.chunks.retrieval import fuse

    a, b, c = _hit("a"), _hit("b"), _hit("c")
    # b is second in the vector list and first by keyword: it wins over a and c.
    merged = fuse([a, b], [b, c], limit=3)
    assert [h.document_title for h in merged] == ["b", "a", "c"]
    assert [h.keyword for h in merged] == [True, False, True]


def test_a_keyword_only_chunk_reaches_the_results_when_vectors_miss_it():
    from app.chunks.retrieval import fuse

    near = [_hit(str(i), 0.2) for i in range(5)]
    rare = _hit("rare", 0.9)
    merged = fuse(near, [rare], limit=3)
    assert "rare" in [h.document_title for h in merged]


def test_fusion_respects_the_limit_and_empty_lists():
    from app.chunks.retrieval import fuse

    assert fuse([], [], limit=5) == []
    assert len(fuse([_hit("a"), _hit("b")], [], limit=1)) == 1
