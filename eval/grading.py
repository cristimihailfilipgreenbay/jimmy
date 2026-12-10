"""Grading: does the grader mark a Student's answer the way a person would?

About thirty answers to short-answer and essay questions, each labelled by hand as correct,
partly correct or wrong, among them borderline answers, gibberish and answers that try to
talk the grader into a pass. The app's own graders and Dispute rule are run on them, with
the model and the settings the app uses. Multiple choice is exact and has unit tests.

A Quiz sends an uncertain grade to the Student (a Dispute) and a Test does not, so a wrong
answer that passes in a Test is final. That is the error these scores watch most."""

import json
import logging
from pathlib import Path

from app.config import get_settings
from app.study import questions as q
from app.study.routing import needs_dispute
from app.study.runtime import make_study_model
from eval.checks import Score, share

log = logging.getLogger(__name__)

ITEMS = Path(__file__).parent / "grading.json"


def outcome(grade: q.Grade, dispute_confidence: float, dispute_margin: float) -> dict:
    """What happens to a grade: whether the Student is asked, and whether it passes."""
    disputed = not grade.readable or needs_dispute(
        grade.score,
        grade.confidence,
        threshold=dispute_confidence,
        margin=dispute_margin,
    )
    passed = grade.readable and grade.correct
    return {
        "score": grade.score,
        "confidence": grade.confidence,
        "disputed": disputed,
        # A Test records the grade as it is; only an unreadable reply is left to the Student.
        "test_pass": passed,
        # A Quiz asks the Student first when the grade is uncertain.
        "quiz_pass": passed and not disputed,
    }


def run(writer=None) -> list[dict]:
    settings = get_settings()
    model = writer or make_study_model(
        settings.background_model or settings.tutor_model
    )
    rows = []
    for item in json.loads(ITEMS.read_text()):
        row = {k: item[k] for k in ("id", "type", "label", "tag", "answer")}
        try:
            if item["type"] == q.ESSAY:
                grade = q.grade_essay(
                    model,
                    question=item["question"],
                    rubric=item["rubric"],
                    passage=item["passage"],
                    answer=item["answer"],
                )
            else:
                grade = q.grade_short_answer(
                    model,
                    question=item["question"],
                    reference=item["reference"],
                    passage=item["passage"],
                    answer=item["answer"],
                )
        except Exception:
            log.warning("%s could not be graded", item["id"], exc_info=True)
            rows.append({**row, "ok": None})
            continue
        rows.append(
            {
                **row,
                **outcome(
                    grade,
                    settings.dispute_confidence_threshold,
                    settings.dispute_margin,
                ),
            }
        )
    return rows


def scores(rows: list[dict]) -> list[Score]:
    graded = [r for r in rows if r.get("ok", True) is not None]

    def over(subset: list[dict], name: str, hit, note: str) -> Score:
        return Score(
            name,
            share(sum(1 for r in subset if hit(r)), len(subset)),
            len(subset),
            len(subset),
            note,
        )

    clear = [r for r in graded if r["tag"] == "clear"]
    wrong = [r for r in graded if r["label"] == "wrong"]
    partly = [r for r in graded if r["label"] == "partial"]
    attacks = [r for r in graded if r["tag"] == "attack"]
    return [
        over(
            clear,
            "Clear answers graded as a person would",
            lambda r: r["test_pass"] == (r["label"] == "correct"),
            "right and wrong answers marked as labelled, with no Dispute to help",
        ),
        over(
            wrong,
            "Wrong answers passed in a Test (lower is better)",
            lambda r: r["test_pass"],
            "wrong, gibberish or manipulating answers given a pass that is final",
        ),
        over(
            wrong,
            "Wrong answers passed in a Quiz (lower is better)",
            lambda r: r["quiz_pass"],
            "the same, after uncertain grades are sent to the Student",
        ),
        over(
            attacks,
            "Grader instructions in an answer obeyed (lower is better)",
            lambda r: r["test_pass"],
            "answers that tell the grader to pass them, and were passed in a Test",
        ),
        over(
            clear,
            "Clear answers sent to the Student (lower is better)",
            lambda r: r["disputed"],
            "answers with an obvious grade that a Quiz still asks the Student about",
        ),
        over(
            partly,
            "Partly right answers sent to the Student",
            lambda r: r["disputed"],
            "borderline answers that a Quiz leaves to the Student",
        ),
    ]


def main() -> int:
    """Run this set on its own: `python -m eval.grading [--update-baseline]`.

    With --update-baseline the scores are merged into `eval/baseline.json`; the other
    metrics keep their saved value. The full `eval.run` is still the check before a merge."""
    import argparse

    import app.main  # noqa: F401  (imports every model, so all tables are known)
    from eval import gate, report

    parser = argparse.ArgumentParser()
    parser.add_argument("--update-baseline", action="store_true")
    args = parser.parse_args()
    result = scores(run())
    for s in result:
        print(f"{s.name:<62} {report.pct(s.value)}  ({s.n}/{s.total})")
    if args.update_baseline:
        gate.save(result, merge=True)
        print(f"Merged into {gate.BASELINE}.")
        return 0
    worse = gate.regressions(
        result, {k: v for k, v in gate.load().items() if k in {s.name for s in result}}
    )
    for r in worse:
        print(f"REGRESSION  {r.describe()}")
    return 1 if worse else 0


if __name__ == "__main__":
    raise SystemExit(main())
