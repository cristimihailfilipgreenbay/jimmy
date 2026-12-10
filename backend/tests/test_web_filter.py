from app.chat import tools
from app.chat.tools import MAX_WEB_DISTANCE, cosine_distance, on_topic
from app.chat.web import Page
from app.documents.embeddings import EmbeddingError


def page(title):
    return Page(title, f"https://x/{title}", title)


def test_cosine_distance_is_zero_for_the_same_direction_and_one_for_unrelated():
    assert cosine_distance([1, 0], [2, 0]) == 0
    assert cosine_distance([1, 0], [0, 1]) == 1
    assert cosine_distance([0, 0], [1, 0]) == 1


def test_pages_far_from_the_question_are_dropped(monkeypatch):
    near = [1.0, 0.0]
    far = [0.0, 1.0]
    vectors = {"q": near, "Symbiogenesis": [0.9, 0.1], "Gaia hypothesis": far}
    monkeypatch.setattr(tools, "embed_texts", lambda texts: [vectors[t] for t in texts])
    kept = on_topic("q", [page("Symbiogenesis"), page("Gaia hypothesis")])
    assert [p.title for p in kept] == ["Symbiogenesis"]
    assert cosine_distance(near, vectors["Symbiogenesis"]) < MAX_WEB_DISTANCE


def test_when_the_check_cannot_run_every_page_is_kept(monkeypatch):
    def fail(texts):
        raise EmbeddingError("down")

    monkeypatch.setattr(tools, "embed_texts", fail)
    pages = [page("a"), page("b")]
    assert on_topic("q", pages) == pages
