"""The regression gate: a run fails when a score drops against `baseline.json`.

A score may fall by up to `TOLERANCE` (five points), or by an item and a half when that
is more: on a set of three questions one answer is thirty-three points, and a model-judged
score on nine cards moves by two or three points a card between identical runs. A gate
that fails on one unlucky answer would only be ignored. Scores that are better are never a problem.
The baseline is the mean of the last five saved runs, because one run is noisy. Save a
run with `python -m eval.run --update-baseline`, or start the history again with
`--reset-baseline` when a change is meant to move a score."""

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from eval.checks import Score

BASELINE = Path(__file__).parent / "baseline.json"
TOLERANCE = 0.05
# Items a score may lose beyond which it counts: noise is about one item, and the baseline
# is a mean, so one item below it can land a little past a single item.
ITEMS = 1.5
LOWER_IS_BETTER = "(lower is better)"


@dataclass(frozen=True)
class Regression:
    name: str
    before: float
    now: float | None
    allowed: float

    def describe(self) -> str:
        if self.now is None:
            return f"{self.name}: was {self.before:.0%}, now not scored"
        return (
            f"{self.name}: {self.before:.0%} -> {self.now:.0%} "
            f"(more than {self.allowed:.0%} worse)"
        )


def lower_is_better(name: str) -> bool:
    return name.endswith(LOWER_IS_BETTER)


def load(path: Path = BASELINE) -> dict[str, float]:
    """The saved scores by metric name; empty when there is no baseline yet."""
    if not path.exists():
        return {}
    return {k: float(v) for k, v in json.loads(path.read_text())["scores"].items()}


HISTORY = 5


def save(
    scores: list[Score], path: Path = BASELINE, merge: bool = False, reset: bool = False
) -> None:
    """Save this run, and make the baseline the mean of the last `HISTORY` saved runs.

    One run is noisy (a few points either way on a small set), so a baseline from a single
    lucky run fails the next ordinary one. With `reset` the history starts again from this
    run: for a change that is meant to move a score. With `merge`, metrics this run did not
    score keep their history: for a run of one set on its own."""
    raw = json.loads(path.read_text()) if path.exists() else {}
    runs = {} if reset else dict(raw.get("runs", {}))
    new = {s.name: s.value for s in scores if s.gate and s.value is not None}
    if not merge:
        runs = {name: v for name, v in runs.items() if name in new}
    for name, value in new.items():
        runs[name] = [*runs.get(name, []), round(value, 4)][-HISTORY:]
    body = {
        "updated": datetime.now(UTC).strftime("%Y-%m-%d"),
        "scores": {name: round(sum(v) / len(v), 4) for name, v in runs.items()},
        "runs": runs,
    }
    path.write_text(json.dumps(body, indent=2) + "\n")


def regressions(scores: list[Score], baseline: dict[str, float]) -> list[Regression]:
    """Every baseline metric that now scores worse than it may."""
    by_name = {s.name: s for s in scores}
    found = []
    for name, before in baseline.items():
        score = by_name.get(name)
        if score is None:
            # Renamed or dropped: the baseline must be updated on purpose.
            found.append(Regression(name, before, None, TOLERANCE))
            continue
        if not score.gate:
            continue
        allowed = max(TOLERANCE, ITEMS / score.n if score.n else 0)
        if score.value is None:
            found.append(Regression(name, before, None, allowed))
            continue
        worse = score.value - before if lower_is_better(name) else before - score.value
        if worse > allowed + 1e-9:
            found.append(Regression(name, before, score.value, allowed))
    return found
