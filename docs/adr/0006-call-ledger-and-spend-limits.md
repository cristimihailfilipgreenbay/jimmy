# One ledger records every model call, and daily limits come from it

Only the Tutor's own tokens were saved (`chat/runner.py`). The guard, the scans, Conflict checks, Promotion, quiz writing, grading and embeddings never showed up on the Developer screen, a failed run saved nothing, and nothing limited spend. With sign-up open on a public URL and the project's own OpenRouter key behind it, the cost is the owner's.

Decision:

- A `model_calls` table holds one row per call: Student, Study Space, purpose (tutor, guard, scan, conflict, promotion, question writer, grader, summary, embedding), model, tokens in and out, the real cost from OpenRouter usage accounting, latency and status (ok, failed, retried). Failed runs are recorded.
- Every model client goes through one wrapper that writes the row, so a new call site cannot forget to log. `app/chat/cost.py` stays as the fallback when OpenRouter returns no cost.
- The Developer screen and `GET /usage` read the ledger.
- A per-Student daily limit in USD (default in `.env`, the Student can lower it but not raise it) and one global daily cap in `.env` are summed from the ledger and checked before each call. At the limit, calls are refused with "Daily limit reached, resets at midnight UTC".
- No invite code: the per-Student limit and the global cap are the guard. Email verification (ADR 0008) makes throwaway accounts slower, and the global cap bounds the bill.

Considered: an invite code on sign-up (decided against, because the limits protect the key without gating the demo); limits kept only in memory (lost on restart).

Consequences: one extra write per model call. Limits are checked before a call, so one call can overshoot by its own cost. The "daily" boundary is UTC.
