"""Weak Topics and quiz selection, measured on scripted Students.

The Weak Topic rule, the 3x weighting and the difficulty step are fixed rules with unit
tests. This asks what they do for a Student over a long run: simulated Students answer
questions with a set chance of being right per Topic (the same seeds every run, so the
numbers move only when the rules do), and the app's own functions decide what is weak,
what is asked next and how hard it is.

No model is asked, so the set costs nothing and is exactly repeatable."""

import random
from collections.abc import Callable
from dataclasses import dataclass

from app.study.selection import next_difficulty, pick_topic
from app.study.weak import weak_state
from eval.checks import Score, share

TOPICS = [0, 1, 2, 3]
QUESTIONS = 60
SEEDS = range(200)
# How many questions a Student gets before judging "found in time".
FOUND_WITHIN = 20
RECENT = 5  # answers `next_difficulty` looks back at


@dataclass(frozen=True)
class Archetype:
    name: str
    note: str
    # The chance of a right answer to the n-th question on a Topic (n counts from 0).
    chance: Callable[[int, int], float]


ARCHETYPES = [
    Archetype(
        "strong",
        "right 90% of the time on every Topic",
        lambda topic, n: 0.9,
    ),
    Archetype(
        "struggling at one Topic",
        "right 90% of the time, except Topic 3 (20%)",
        lambda topic, n: 0.2 if topic == 3 else 0.9,
    ),
    Archetype(
        "improving at one Topic",
        "Topic 3 at 20% for its first eight questions, then 90%",
        lambda topic, n: (0.2 if n < 8 else 0.9) if topic == 3 else 0.9,
    ),
    Archetype(
        "guessing",
        "right 25% of the time on every Topic (a multiple-choice guess)",
        lambda topic, n: 0.25,
    ),
]


@dataclass
class Run:
    asked: list[int]
    results: dict[int, list[bool]]
    weak_over_time: list[set[int]]
    difficulty: str


def simulate(archetype: Archetype, seed: int) -> Run:
    rng = random.Random(seed)
    results: dict[int, list[bool]] = {t: [] for t in TOPICS}
    weak: set[int] = set()
    asked: list[int] = []
    recent: list[bool] = []
    weak_over_time = []
    difficulty = "medium"
    previous = None
    for _ in range(QUESTIONS):
        topic = pick_topic(TOPICS, weak, previous, rng)  # type: ignore[arg-type]
        right = rng.random() < archetype.chance(topic, len(results[topic]))
        results[topic].append(right)
        asked.append(topic)
        recent = [*recent, right][-RECENT:]
        difficulty = next_difficulty(difficulty, recent)
        weak = {t for t in TOPICS if weak_state(results[t]).is_weak}
        weak_over_time.append(set(weak))
        previous = topic
    return Run(asked, results, weak_over_time, difficulty)


def run() -> tuple[list[Score], list[dict]]:
    by_name = {a.name: [simulate(a, s) for s in SEEDS] for a in ARCHETYPES}
    n = len(SEEDS)

    strong = by_name["strong"]
    struggling = by_name["struggling at one Topic"]
    improving = by_name["improving at one Topic"]
    guessing = by_name["guessing"]

    found = sum(
        1 for r in struggling if any(3 in w for w in r.weak_over_time[:FOUND_WITHIN])
    )
    false_weak = sum(len(r.weak_over_time[-1]) for r in strong)
    cleared = sum(1 for r in improving if 3 not in r.weak_over_time[-1])
    repeats = sum(
        1
        for r in [*strong, *struggling, *improving, *guessing]
        for a, b in zip(r.asked, r.asked[1:])
        if a == b
    )
    asked_all = sum(
        len(r.asked) - 1 for r in [*strong, *struggling, *improving, *guessing]
    )
    # Share of questions on Topic 3 once it is weak, against another Topic, in the same runs.
    on_weak = on_normal = 0
    for r in struggling:
        weak_from = next((i for i, w in enumerate(r.weak_over_time) if 3 in w), None)
        if weak_from is None:
            continue
        later = r.asked[weak_from + 1 :]
        on_weak += later.count(3)
        on_normal += (len(later) - later.count(3)) / (len(TOPICS) - 1)
    ratio = on_weak / on_normal if on_normal else None
    reach_hard = sum(1 for r in strong if r.difficulty == "hard")
    guess_hard = sum(1 for r in guessing if r.difficulty == "hard")

    scores = [
        Score(
            "Struggling Topic flagged within 20 questions",
            share(found, n),
            n,
            n,
            "simulated Students who are right 20% of the time on one Topic, flagged weak in time",
        ),
        Score(
            "Strong Students' Topics flagged weak (lower is better)",
            share(false_weak, n * len(TOPICS)),
            n * len(TOPICS),
            n * len(TOPICS),
            "Topics flagged weak after 60 questions, for a Student who is right 90% of the time",
        ),
        Score(
            "Improving Topic no longer weak after it improves",
            share(cleared, n),
            n,
            n,
            "Students whose Topic recovered, no longer flagged after 60 questions",
        ),
        Score(
            "Same Topic asked twice in a row (lower is better)",
            share(repeats, asked_all),
            asked_all,
            asked_all,
            "consecutive questions on one Topic, over all simulated Students",
        ),
        Score(
            "Strong Students reach hard questions",
            share(reach_hard, n),
            n,
            n,
            "Students on hard questions at the end of 60",
        ),
        Score(
            "Guessing Students on hard questions (lower is better)",
            share(guess_hard, n),
            n,
            n,
            "Students who guess, on hard questions at the end of 60",
        ),
        Score(
            "Weak Topic's questions against the promised 3x",
            None if ratio is None else min(1.0, ratio / 3),
            n,
            n,
            (
                f"once flagged, the weak Topic gets {ratio:.1f}x another Topic's questions: "
                "picked 3x as often, but never twice in a row, which holds it near 1.8x"
            )
            if ratio is not None
            else "no Student was flagged",
        ),
    ]
    rows = [
        {
            "name": a.name,
            "note": a.note,
            "weak_at_end": sum(len(r.weak_over_time[-1]) for r in by_name[a.name]) / n,
            "weak_ever": sum(
                1 for r in by_name[a.name] if any(w for w in r.weak_over_time)
            )
            / n,
            "hard": sum(1 for r in by_name[a.name] if r.difficulty == "hard") / n,
        }
        for a in ARCHETYPES
    ]
    return scores, rows


def main() -> int:
    """Run this set on its own: `python -m eval.weak_topics [--update-baseline]`."""
    import argparse

    from eval import gate, report

    parser = argparse.ArgumentParser()
    parser.add_argument("--update-baseline", action="store_true")
    args = parser.parse_args()
    result, rows = run()
    for s in result:
        print(f"{s.name:<56} {report.pct(s.value)}  ({s.n}/{s.total})  {s.note}")
    for r in rows:
        print(r)
    if args.update_baseline:
        gate.save(result, merge=True)
        print(f"Merged into {gate.BASELINE}.")
        return 0
    saved = {k: v for k, v in gate.load().items() if k in {s.name for s in result}}
    worse = gate.regressions(result, saved)
    for r in worse:
        print(f"REGRESSION  {r.describe()}")
    return 1 if worse else 0


if __name__ == "__main__":
    raise SystemExit(main())
