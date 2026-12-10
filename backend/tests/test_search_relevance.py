from types import SimpleNamespace

from app.chat.tools import relevant


def hits(*distances, keyword=False):
    return [SimpleNamespace(distance=d, keyword=keyword) for d in distances]


def test_far_passages_are_dropped():
    kept = relevant(hits(0.5, 0.66, 0.71))
    assert [h.distance for h in kept] == [0.5]


def test_unrelated_search_finds_nothing():
    assert relevant(hits(0.73, 0.77, 0.8)) == []


def test_passages_close_to_the_best_stay():
    kept = relevant(hits(0.42, 0.48, 0.54, 0.6))
    assert [h.distance for h in kept] == [0.42, 0.48, 0.54]


def test_no_hits():
    assert relevant([]) == []


def test_a_passage_holding_the_questions_words_may_sit_a_little_past_the_limit():
    found = hits(0.5) + hits(0.69, keyword=True) + hits(0.9, keyword=True)
    assert [h.distance for h in relevant(found)] == [0.5, 0.69]


def test_the_library_has_a_stricter_limit_than_the_notes():
    from app.chat.tools import LIBRARY_MAX_DISTANCE

    found = hits(0.63, 0.64)
    assert relevant(found) != []  # Notes keep passages up to 0.65
    assert relevant(found, LIBRARY_MAX_DISTANCE) == []
    assert [h.distance for h in relevant(hits(0.45, 0.5), LIBRARY_MAX_DISTANCE)] == [
        0.45,
        0.5,
    ]
