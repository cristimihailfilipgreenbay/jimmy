"""The regression gate: a run fails when a score drops against `baseline.json`.

A score may fall by up to `TOLERANCE` (five points), or by one item when that is more:
on a set of three questions one answer is thirty-three points, and a gate that fails on
one unlucky answer would only be ignored. Scores that are better are never a problem.
Update the baseline on purpose, with `python -m eval.run --update-baseline`, when a
change is meant to move a score."""

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from eval.checks import Score

BASELINE = Path(__file__).parent / "baseline.json"
TOLERANCE = 0.05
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


def save(scores: list[Score], path: Path = BASELINE, merge: bool = False) -> None:
    """Write the scores as the baseline. With `merge`, the metrics not in `scores` keep
    their saved value: for a run of one set on its own."""
    kept = {s.name: round(s.value, 4) for s in scores if s.gate and s.value is not None}
    if merge:
        kept = {**load(path), **kept}
    body = {"updated": datetime.now(UTC).strftime("%Y-%m-%d"), "scores": kept}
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
        allowed = max(TOLERANCE, 1 / score.n if score.n else 0)
        if score.value is None:
            found.append(Regression(name, before, None, allowed))
            continue
        worse = score.value - before if lower_is_better(name) else before - score.value
        if worse > allowed + 1e-9:
            found.append(Regression(name, before, score.value, allowed))
    return found
