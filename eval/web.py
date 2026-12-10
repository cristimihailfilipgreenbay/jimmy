"""Web questions, repeated: how high is context precision, and how much does it move?

A web question makes the Tutor search the Notes, the Library and the web, and every passage
those searches return counts against context precision. How many extra searches it makes
changes from run to run, so one run says little. This asks each web question several times
and reports the mean and the spread of each Ragas score.

    docker compose exec backend python -m eval.web [--runs 5]
"""

import argparse
import json
import logging
import os
import statistics

from eval import corpus, report, tutor
from eval.checks import Score, ragas_scores

log = logging.getLogger(__name__)


def measure(spaces: dict, judge_model, runs: int) -> dict[str, dict[str, list[float]]]:
    """Per web question, each Ragas score for each of `runs` answers."""
    items = [i for i in json.loads(tutor.GOLDEN.read_text()) if i["category"] == "web"]
    scores: dict[str, dict[str, list[float]]] = {i["id"]: {} for i in items}
    for _ in range(runs):
        answers = [tutor.ask(i, spaces[i["space"]]) for i in items]
        ragas_scores(answers, judge_model)  # fills each answer's own scores
        for a in answers:
            for metric, value in a.ragas.items():
                scores[a.id].setdefault(metric, []).append(value)
    return scores


METRICS = {
    "Faithfulness": "claims in the web answers that their passages support",
    "Context precision": "passages the web answers were shown that are useful, ranked first",
    "Context recall": "reference-answer facts found in the passages",
}


def scores(measured: dict[str, dict[str, list[float]]], runs: int) -> list[Score]:
    """The mean of each Ragas score over every web question and run."""
    out = []
    for metric, note in METRICS.items():
        values = [
            v for by_metric in measured.values() for v in by_metric.get(metric, [])
        ]
        out.append(
            Score(
                f"Web answers: {metric.lower()} (mean of {runs} runs)",
                statistics.mean(values) if values else None,
                len(values),
                len(measured) * runs,
                note,
            )
        )
    return out


def rows(measured: dict[str, dict[str, list[float]]]) -> list[dict]:
    """One row per web question and score: the mean, the spread and every run."""
    return [
        {
            "id": qid,
            "metric": metric,
            "mean": statistics.mean(values),
            "spread": statistics.pstdev(values) if len(values) > 1 else 0.0,
            "runs": values,
        }
        for qid, by_metric in measured.items()
        for metric, values in by_metric.items()
    ]


def summary(scores: dict[str, dict[str, list[float]]]) -> list[str]:
    lines = []
    for qid, by_metric in scores.items():
        for metric, values in by_metric.items():
            spread = statistics.pstdev(values) if len(values) > 1 else 0.0
            lines.append(
                f"{qid} {metric:<18} mean {report.pct(statistics.mean(values))} "
                f"spread {spread * 100:.0f} points  "
                f"runs {' '.join(f'{v * 100:.0f}' for v in values)}"
            )
    every: dict[str, list[float]] = {}
    for by_metric in scores.values():
        for metric, values in by_metric.items():
            every.setdefault(metric, []).extend(values)
    for metric, values in every.items():
        lines.append(
            f"ALL {metric:<18} mean {report.pct(statistics.mean(values))} "
            f"spread {statistics.pstdev(values) * 100:.0f} points over {len(values)} answers"
        )
    return lines


def main() -> int:
    import app.main  # noqa: F401  (imports every model, so all tables are known)
    from app.guardrails.classify import openrouter_model
    from eval.run import JUDGE_MODEL

    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=5)
    args = parser.parse_args()
    logging.getLogger().setLevel(logging.ERROR)
    judge_model = openrouter_model(
        os.environ.get("EVAL_JUDGE_MODEL") or JUDGE_MODEL, "grader"
    )
    for line in summary(measure(corpus.build(), judge_model, args.runs)):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
