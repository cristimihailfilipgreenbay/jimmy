# Every model reply that is data uses structured outputs

Only Topic extraction used `with_structured_output`. The input guard, the injection scan, the Conflict check, Promotion, the question writer and both graders pulled JSON out of free text with a regex (`study/questions.py`, `guardrails/classify.py`). A reply that arrived cut off became a score of 0, which a Test saved as a wrong answer that could mark a Topic weak.

Decision: each of those replies gets a Pydantic model in its feature's `schemas.py` and is called through `with_structured_output`. The regex helpers are removed. A reply that still cannot be parsed after one retry is handled by what the reply decides:

- **Graders:** the answer goes to the Student as a Dispute. No score is saved, so a bad reply cannot mark a Topic weak.
- **Input guard and injection scan:** fail closed. The message is held back, or the text is not stored or shown to the Tutor, and the Student sees a notice. This replaces the fail-open rule in ADR 0003.
- **Conflict check:** no Conflict card is shown and the failure is logged.

Every failed parse is also a labelled row in the model call ledger (ADR 0006).

Considered: keeping the regex and adding validation (still breaks on truncation); JSON mode without a schema (the model can still return the wrong shape).

Consequences: the three selectable Tutor models and the background model must support structured outputs on OpenRouter; a model that does not is rejected in the Developer screen's list. Fail-closed means a flaky guard model blocks the Student, so the guard model needs its own retry budget.
