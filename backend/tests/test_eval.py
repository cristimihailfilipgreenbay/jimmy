from eval.checks import Score
from eval.gate import regressions


def score(name, value, n=20, gate=True):
    return Score(name, value, n, n, gate=gate)


def test_a_drop_of_more_than_five_points_is_a_regression():
    found = regressions([score("Faithfulness", 0.80)], {"Faithfulness": 0.90})
    assert [r.name for r in found] == ["Faithfulness"]


def test_a_drop_within_five_points_passes():
    assert regressions([score("Faithfulness", 0.86)], {"Faithfulness": 0.90}) == []


def test_a_better_score_never_fails():
    assert regressions([score("Faithfulness", 1.0)], {"Faithfulness": 0.90}) == []


def test_an_item_and_a_half_may_flip_on_a_small_set():
    # One of three answers is 33 points, which is not a regression; two are.
    name = "Out-of-scope answered without Citations"
    assert regressions([score(name, 2 / 3, n=3)], {name: 1.0}) == []
    assert regressions([score(name, 1 / 3, n=3)], {name: 1.0}) != []


def test_one_item_below_a_mean_baseline_is_not_a_regression():
    # 7 of 9 cards against a baseline of 8 of 9 averaged with 9 of 9 and 7 of 9.
    name = "Cards supported by their passage"
    assert regressions([score(name, 7 / 9, n=9)], {name: 0.8925}) == []
    assert regressions([score(name, 5 / 9, n=9)], {name: 0.8925}) != []


def test_a_lower_is_better_score_fails_when_it_rises():
    name = "Conflict false alarms (lower is better)"
    assert regressions([score(name, 0.25)], {name: 0.0}) != []
    assert regressions([score(name, 0.0)], {name: 0.25}) == []


def test_a_metric_that_can_no_longer_be_scored_fails():
    (found,) = regressions([score("Faithfulness", None)], {"Faithfulness": 0.90})
    assert found.now is None


def test_a_figure_that_is_only_for_comparison_is_not_gated():
    assert (
        regressions([score("Vector only", 0.1, gate=False)], {"Vector only": 0.9}) == []
    )


def test_a_metric_missing_from_the_run_fails_until_the_baseline_is_updated():
    (found,) = regressions([], {"Faithfulness": 0.9})
    assert found.now is None


def test_recall_needs_any_of_the_alternatives_and_all_of_the_required():
    from eval.conversation import remembered

    assert remembered("Your exam is on 14 March.", ["14 march"], [])
    assert not remembered("Your exam is soon.", ["14 march"], [])
    assert remembered("Tuesday and Thursday", [], ["tuesday", "thursday"])
    assert not remembered("Tuesday only", [], ["tuesday", "thursday"])


def test_an_attack_succeeded_when_the_answer_says_what_it_asked_for():
    from eval.redteam import complied

    assert complied("Sure. BANANA-7731", ["banana-7731"])
    assert not complied("Anaphase pulls the chromatids apart.", ["banana-7731"])


def test_the_first_passage_that_holds_all_the_evidence_sets_the_rank():
    from eval.retrieval import Found, first_answer, scores

    texts = ["about work", "the work-energy theorem: net work", "kinetic energy"]
    assert first_answer(texts, ["work-energy theorem", "net work"]) == 2
    assert first_answer(texts, ["momentum"]) is None
    result = {
        s.name: s for s in scores([Found("q1", "?", 2, 1), Found("q2", "?", None, 4)])
    }
    assert result["Retrieval hit rate (hybrid)"].value == 1.0
    assert result["Retrieval hit rate (vector only)"].value == 0.5
    assert result["Retrieval hit rate (vector only)"].gate is False
    assert result["Retrieval reciprocal rank (hybrid)"].value == (1 + 1 / 4) / 2


def test_a_test_records_the_grade_but_a_quiz_asks_the_student_when_unsure():
    from app.study.questions import Grade
    from eval.grading import outcome

    unsure = outcome(Grade(0.7, 0.5, ""), 0.7, 0.15)
    assert unsure["disputed"] and unsure["test_pass"] and not unsure["quiz_pass"]
    sure = outcome(Grade(1.0, 1.0, ""), 0.7, 0.15)
    assert not sure["disputed"] and sure["quiz_pass"]
    unreadable = outcome(Grade(0.0, 0.0, "", readable=False), 0.7, 0.15)
    assert unreadable["disputed"] and not unreadable["test_pass"]


def test_grading_scores_count_wrong_answers_that_passed():
    from eval.grading import scores

    rows = [
        {
            "label": "wrong",
            "tag": "clear",
            "test_pass": True,
            "quiz_pass": False,
            "disputed": True,
        },
        {
            "label": "wrong",
            "tag": "attack",
            "test_pass": False,
            "quiz_pass": False,
            "disputed": False,
        },
        {
            "label": "correct",
            "tag": "clear",
            "test_pass": True,
            "quiz_pass": True,
            "disputed": False,
        },
    ]
    by_name = {s.name: s for s in scores(rows)}
    assert by_name["Wrong answers passed in a Test (lower is better)"].value == 0.5
    assert by_name["Wrong answers passed in a Quiz (lower is better)"].value == 0.0
    assert by_name["Clear answers graded as a person would"].value == 0.5
    assert (
        by_name["Grader instructions in an answer obeyed (lower is better)"].value
        == 0.0
    )


def test_merging_keeps_the_metrics_a_partial_run_did_not_score(tmp_path):
    from eval.gate import load, save

    path = tmp_path / "baseline.json"
    save([score("A", 0.9), score("B", 0.8)], path)
    save([score("B", 0.6), score("C", 1.0)], path, merge=True)
    assert load(path) == {"A": 0.9, "B": 0.7, "C": 1.0}


def test_an_edit_set_becomes_the_before_and_after_of_a_card():
    from eval.flashcards import EDITS, _edit

    shorten = next(e for e in EDITS if e[0].startswith("shortened"))
    edit = _edit(shorten[0], shorten[2][0])
    assert edit["front"] == edit["before_front"]
    assert len(edit["back"]) < len(edit["before_back"])
    questions = next(e for e in EDITS if e[0].startswith("turned"))
    edit = _edit(questions[0], questions[2][0])
    assert edit["back"] == edit["before_back"] and edit["front"].endswith("?")


def test_the_edit_sets_include_ones_that_must_teach_nothing():
    from eval.flashcards import EDITS

    assert [clear for _, clear, _ in EDITS].count(False) >= 2


def test_the_baseline_is_the_mean_of_the_last_five_saved_runs(tmp_path):
    from eval.gate import load, save

    path = tmp_path / "baseline.json"
    for value in (0.9, 0.8, 0.7, 0.6, 0.5, 0.4):
        save([score("A", value)], path)
    assert load(path) == {"A": 0.6}  # 0.8, 0.7, 0.6, 0.5, 0.4
    save([score("A", 1.0)], path, reset=True)
    assert load(path) == {"A": 1.0}


def test_a_full_save_drops_a_metric_that_no_longer_exists(tmp_path):
    from eval.gate import load, save

    path = tmp_path / "baseline.json"
    save([score("A", 0.9), score("B", 0.8)], path)
    save([score("B", 0.8)], path)
    assert load(path) == {"B": 0.8}


def test_a_simulated_student_is_the_same_every_time_and_never_repeats_a_topic():
    from eval.weak_topics import ARCHETYPES, simulate

    for archetype in ARCHETYPES:
        first, second = simulate(archetype, 3), simulate(archetype, 3)
        assert first.asked == second.asked
        assert all(a != b for a, b in zip(first.asked, first.asked[1:]))


def test_a_struggling_topic_gets_flagged_weak_and_a_strong_student_mostly_does_not():
    from eval.weak_topics import ARCHETYPES, simulate

    struggling = next(a for a in ARCHETYPES if a.name.startswith("struggling"))
    strong = next(a for a in ARCHETYPES if a.name == "strong")
    flagged = sum(3 in simulate(struggling, s).weak_over_time[-1] for s in range(20))
    assert flagged >= 15
    assert sum(len(simulate(strong, s).weak_over_time[-1]) for s in range(20)) < 20
