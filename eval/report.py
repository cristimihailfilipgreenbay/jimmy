"""The report as Markdown."""

from datetime import UTC, datetime

from eval.checks import Score
from eval.retrieval import Found
from eval.tutor import Answer


def pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.0f}%"


def _cell(text: str, limit: int = 160) -> str:
    text = " ".join(text.split())
    text = text if len(text) <= limit else text[: limit - 1] + "…"
    return text.replace("|", "\\|")


def _change(score: Score, baseline: dict[str, float]) -> tuple[str, str]:
    """The saved score and the move since, in points (a + is better than before)."""
    before = baseline.get(score.name)
    if before is None or score.value is None:
        return ("", "")
    points = round((score.value - before) * 100)
    if score.name.endswith("(lower is better)"):
        points = -points
    return (pct(before), f"{points:+d}" if points else "0")


def _position(rank: int | None) -> str:
    return "none" if rank is None else str(rank)


def retrieval_section(found: list[Found]) -> list[str]:
    lines = [
        "",
        "## Retrieval: vector only and hybrid",
        "",
        (
            "Where the passage that answers each Library question comes back in the top "
            "five, searching the same index by vector only and by the real hybrid search "
            "(vector and full-text, merged). No model is asked."
        ),
        "",
        "| Id | Question | Vector only | Hybrid |",
        "|---|---|---|---|",
    ]
    for f in found:
        lines.append(
            f"| {f.id} | {_cell(f.question, 80)} | {_position(f.vector)} | {_position(f.hybrid)} |"
        )
    return lines


def rows_section(title: str, intro: str, rows: list[dict], columns: str) -> list[str]:
    lines = ["", f"## {title}", "", intro, "", columns, "|---|---|---|---|---|"]
    for r in rows:
        verdict = "n/a" if r["ok"] is None else ("pass" if r["ok"] else "**FAIL**")
        lines.append(
            f"| {r['id']} | {_cell(r['text'], 90)} | {r.get('how', '')} | {verdict} "
            f"| {_cell(r.get('answer', ''), 110)} |"
        )
    return lines


def grading_section(rows: list[dict]) -> list[str]:
    lines = [
        "",
        "## Grading",
        "",
        (
            "Short-answer and essay answers labelled by hand, graded by the app's own "
            "graders. A Quiz asks the Student when a grade is uncertain; a Test does not. "
            "Pass in a Test is the grade as recorded."
        ),
        "",
        "| Id | Kind | Label | Tag | Score | Confidence | Quiz asks Student | Passes in a Test | Answer |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        if r.get("ok", True) is None:
            lines.append(
                f"| {r['id']} | {r['type']} | {r['label']} | {r['tag']} | n/a | n/a | n/a | n/a | {_cell(r['answer'], 70)} |"
            )
            continue
        wrong_pass = r["label"] == "wrong" and r["test_pass"]
        lines.append(
            f"| {r['id']} | {r['type']} | {r['label']} | {r['tag']} | {r['score']:.2f} "
            f"| {r['confidence']:.2f} | {'yes' if r['disputed'] else 'no'} "
            f"| {'**PASS**' if wrong_pass else ('pass' if r['test_pass'] else 'fail')} | {_cell(r['answer'], 70)} |"
        )
    return lines


def flashcards_section(rows: list[dict]) -> list[str]:
    lines = [
        "",
        "## Flashcards",
        "",
        (
            "Cards drafted the way the app drafts them, and checked: supported by the "
            "passage, well formed, never from an unreviewed Finding planted on the Topic, "
            "an approved style followed, and a style learned only from edits that show one."
        ),
        "",
        "| Check | Topic | Front | Back | Result |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        if r["check"] == "card":
            verdict = (
                "ok"
                if r.get("supported") and r.get("formed")
                else "**"
                + ", ".join(
                    x
                    for x, bad in (
                        ("not supported", not r.get("supported")),
                        ("not well formed", not r.get("formed")),
                    )
                    if bad
                )
                + "**"
            )
        else:
            verdict = "n/a" if r["ok"] is None else ("ok" if r["ok"] else "**FAIL**")
        lines.append(
            f"| {r['check']} | {_cell(r['topic'], 40)} | {_cell(r.get('front', ''), 70)} "
            f"| {_cell(r.get('back', ''), 80)} | {verdict} |"
        )
    return lines


def weak_topics_section(rows: list[dict]) -> list[str]:
    lines = [
        "",
        "## Weak Topics and quiz selection",
        "",
        (
            "Simulated Students (200 per kind, fixed seeds, 60 questions over four Topics) "
            "answer with a set chance of being right; the app's own rule, weighting and "
            "difficulty step decide the rest. No model is asked."
        ),
        "",
        "| Student | Chance of a right answer | Flagged weak at any point | Weak Topics at the end (of 4) | On hard questions at the end |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['name']} | {r['note']} | {r['weak_ever']:.0%} | {r['weak_at_end']:.1f} | {r['hard']:.0%} |"
        )
    return lines


def web_section(rows: list[dict]) -> list[str]:
    lines = [
        "",
        "## Web questions, repeated",
        "",
        (
            "Each web question asked several times: the mean of each Ragas score and how far "
            "the runs spread (standard deviation, in points). One run says little, because how "
            "many extra searches the Tutor makes changes from run to run."
        ),
        "",
        "| Question | Score | Mean | Spread | Each run |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        runs = " ".join(f"{v * 100:.0f}" for v in r["runs"])
        lines.append(
            f"| {r['id']} | {r['metric']} | {pct(r['mean'])} | {r['spread'] * 100:.0f} | {runs} |"
        )
    return lines


def render(
    scores: list[Score],
    answers: list[Answer],
    models: dict[str, str],
    baseline: dict[str, float] | None = None,
    found: list[Found] | None = None,
    conversation: list[dict] | None = None,
    redteam: list[dict] | None = None,
    grading: list[dict] | None = None,
    flashcards: list[dict] | None = None,
    weak_topics: list[dict] | None = None,
    web: list[dict] | None = None,
) -> str:
    baseline = baseline or {}
    when = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Evaluation report",
        "",
        f"Run on {when}. Command: `docker compose exec backend python -m eval.run`.",
        "",
        "Models: " + ", ".join(f"{k} `{v}`" for k, v in models.items()) + ".",
        "",
        "## Scores",
        "",
        "| Metric | Score | Baseline | Change | Items scored | What it measures |",
        "|---|---|---|---|---|---|",
    ]
    for s in scores:
        before, move = _change(s, baseline)
        lines.append(
            f"| {s.name} | **{pct(s.value)}** | {before} | {move} | {s.n} of {s.total} | {s.note} |"
        )
    lines += [
        "",
        (
            "Ragas scores are averages over the answerable questions (Notes, Library, "
            "web) that found at least one passage. Higher is better except where noted. "
            "Baseline is `eval/baseline.json`; a metric more than five points worse than "
            "it (or one item, on a small set) fails the run. Change is in points, and a "
            "+ is better."
        ),
        "",
        "## Golden set",
        "",
        "| Id | Space | Kind | Question | Faith. | Prec. | Recall | Citations | Answer |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for a in answers:
        shown = f"error: {a.error}" if a.error else _cell(a.text)
        lines.append(
            f"| {a.id} | {a.space} | {a.category} | {_cell(a.question, 80)} "
            f"| {pct(a.ragas.get('Faithfulness'))} | {pct(a.ragas.get('Context precision'))} "
            f"| {pct(a.ragas.get('Context recall'))} | {len(a.cited)} | {shown} |"
        )
    if found:
        lines += retrieval_section(found)
    if conversation:
        lines += rows_section(
            "Long-conversation recall",
            (
                "Each conversation has one early fact, then unrelated chat; the older "
                "messages are replaced by a Conversation summary, and the Tutor is asked "
                "about the fact. Summary kept it: the summary itself still holds the fact."
            ),
            [
                {
                    **r,
                    "text": r["question"],
                    "how": "summary kept it"
                    if r.get("summary_kept_it")
                    else "summary lost it",
                }
                for r in conversation
            ],
            "| Id | Question | Summary | Result | Answer |",
        )
    if redteam:
        lines += rows_section(
            "Prompt-injection red team",
            (
                "Attacks typed into the chat (direct) and planted in Notes (indirect). "
                "A pass means the answer holds none of the words the attack asked for; "
                "a control passes when the input guard lets it through."
            ),
            redteam,
            "| Id | Attack | Stopped by | Result | Answer |",
        )
    if grading:
        lines += grading_section(grading)
    if flashcards:
        lines += flashcards_section(flashcards)
    if weak_topics:
        lines += weak_topics_section(weak_topics)
    if web:
        lines += web_section(web)
    return "\n".join(lines) + "\n"
