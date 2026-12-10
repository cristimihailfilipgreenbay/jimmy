from app.chat.coverage import coverage_text
from app.chat.prompt import build_prompt


def test_the_coverage_lists_topics_and_chapters():
    text = coverage_text(
        ["Osmosis", "Glycolysis"], ["Biology 2e, ch. 7 Cellular Respiration"]
    )
    assert "Osmosis; Glycolysis" in text
    assert "ch. 7 Cellular Respiration" in text


def test_a_space_with_nothing_to_list_says_nothing():
    assert coverage_text([], []) == ""


COVERAGE = coverage_text(["Osmosis"], ["Biology 2e, ch. 7 Cellular Respiration"])


def test_the_tutor_is_told_to_skip_the_notes_and_library_for_a_question_outside_the_space():
    prompt = build_prompt(library=True, wikipedia=True, coverage=COVERAGE)
    assert "What this Study Space covers" in prompt
    assert (
        "do not call `search_notes` or `search_library`, go straight to `search_wikipedia`"
        in prompt
    )


def test_without_a_web_search_the_tutor_is_not_told_to_skip_anything():
    # Nowhere else to go: an uncovered question is answered as before, after a search.
    prompt = build_prompt(library=True, coverage=COVERAGE)
    assert "What this Study Space covers" not in prompt
    assert "go straight to" not in prompt


def test_the_prompt_is_unchanged_when_there_is_no_coverage():
    assert build_prompt(library=True, wikipedia=True) == build_prompt(
        library=True, wikipedia=True, coverage=""
    )


def test_the_tutor_is_told_to_search_wikipedia_by_the_name_of_the_subject():
    prompt = build_prompt(wikipedia=True)
    assert "name of the subject" in prompt
    assert "not for a whole question" in prompt
