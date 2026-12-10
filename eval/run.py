"""One command, one report.

    docker compose exec backend python -m eval.run [--rebuild]

Needs OPENROUTER_API_KEY, TUTOR_MODEL and BACKGROUND_MODEL (EVAL_JUDGE_MODEL overrides the judge), and the Subject Library seeded
(`python -m app.library.seed`). It calls real models, so it costs a little money and is
not part of the test suite. The report is written to `eval/report.md`.
"""

import argparse
import json
import logging
import os
import sys
from pathlib import Path

import app.main  # noqa: F401  (imports every model, so all tables are known)
from app.config import get_settings
from app.guardrails.classify import openrouter_model
from eval import (
    checks,
    conversation,
    corpus,
    flashcards,
    gate,
    grading,
    redteam,
    report,
    retrieval,
    tutor,
    weak_topics,
    web,
)

JUDGE_MODEL = "google/gemini-3.8-flash"
REPORT = Path(__file__).parent / "report.md"
# How often each web question is asked, so the score is a mean and not one lucky run.
WEB_RUNS = 5


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Jimmy evaluation.")
    parser.add_argument(
        "--rebuild", action="store_true", help="re-index the eval Spaces"
    )
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help="add this run to eval/baseline.json (the baseline is the mean of the last five)",
    )
    parser.add_argument(
        "--reset-baseline",
        action="store_true",
        help="start eval/baseline.json again from this run (a change meant to move a score)",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING)
    logging.getLogger().setLevel(logging.WARNING)
    for noisy in ("httpx", "httpx2", "httpcore", "openai"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    settings = get_settings()
    if not settings.openrouter_api_key or not settings.tutor_model:
        print("OPENROUTER_API_KEY and TUTOR_MODEL must be set.", file=sys.stderr)
        return 2
    # The judge is a different model family from the Tutor and the writer, so it does
    # not favour their wording.
    judge_name = os.environ.get("EVAL_JUDGE_MODEL") or JUDGE_MODEL
    judge_model = openrouter_model(judge_name, "grader")
    writer = openrouter_model(settings.background_model, "question")
    if writer is None:
        print("BACKGROUND_MODEL must be set.", file=sys.stderr)
        return 2

    print("Preparing the evaluation Study Spaces…")
    spaces = corpus.build(rebuild=args.rebuild)

    items = json.loads(tutor.GOLDEN.read_text())
    answers = []
    for item in items:
        print(f"  {item['id']} {item['question']}")
        answers.append(tutor.ask(item, spaces[item["space"]]))

    print("Scoring with Ragas…")
    scores = checks.ragas_scores(answers, judge_model)
    print("Checking Citations…")
    scores += checks.citation_scores(answers, judge_model)
    scores.append(checks.abstention_score(answers))
    print("Checking answer keys…")
    scores.append(checks.answer_key_score(spaces, writer, judge_model))
    print("Checking Conflict detection…")
    scores += checks.conflict_scores(writer)
    print("Measuring retrieval, vector only and hybrid…")
    found = retrieval.measure(spaces)
    scores += retrieval.scores(found)
    print("Checking recall after a Conversation summary…")
    recall, recall_rows = conversation.run(spaces, writer)
    scores.append(recall)
    print("Checking grading against hand labels…")
    grading_rows = grading.run()
    scores += grading.scores(grading_rows)
    print("Checking Flashcards…")
    card_scores, card_rows = flashcards.run(spaces, judge_model)
    scores += card_scores
    print("Simulating Weak Topics and quiz selection…")
    weak_scores, weak_rows = weak_topics.run()
    scores += weak_scores
    print(f"Asking the web questions {WEB_RUNS} times…")
    measured = web.measure(spaces, judge_model, WEB_RUNS)
    scores += web.scores(measured, WEB_RUNS)
    print("Running the prompt-injection red team…")
    attack_scores, attack_rows = redteam.run(spaces)
    scores += attack_scores

    models = {
        "Tutor": settings.tutor_model,
        "question writer and Conflict comparer": settings.background_model,
        "judge": judge_name,
        "embeddings": settings.embedding_model,
    }
    baseline = gate.load()
    REPORT.write_text(
        report.render(
            scores,
            answers,
            models,
            baseline,
            found,
            recall_rows,
            attack_rows,
            grading_rows,
            card_rows,
            weak_rows,
            web.rows(measured),
        )
    )
    print(f"\nReport saved to {REPORT}\n")
    for s in scores:
        print(f"{s.name:<52} {report.pct(s.value)}  ({s.n}/{s.total})")
    if not all(s.value is not None for s in scores):
        print("\nSome metrics could not be scored.", file=sys.stderr)
        return 1
    if args.update_baseline or args.reset_baseline:
        # Saving a run never hides a drop: the ones the gate would flag are listed first.
        for r in gate.regressions(scores, baseline):
            print(f"WORSE THAN THE BASELINE  {r.describe()}", file=sys.stderr)
        gate.save(scores, reset=args.reset_baseline)
        print(f"\nBaseline saved to {gate.BASELINE}.")
        return 0
    if not baseline:
        print("\nNo baseline yet: run with --update-baseline to save one.")
        return 0
    worse = gate.regressions(scores, baseline)
    for r in worse:
        print(f"REGRESSION  {r.describe()}", file=sys.stderr)
    return 1 if worse else 0


if __name__ == "__main__":
    raise SystemExit(main())
