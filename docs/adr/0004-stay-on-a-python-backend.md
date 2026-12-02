# Stay on a Python backend; guard the contract in CI

Review feedback (2026-12-02) suggested moving the backend to TypeScript so one language and one set of Zod schemas cover the whole app. Today the Zod schemas are copied from the Pydantic models by hand, and a stream event that fails `safeParse` disappears without an error.

Decision: the backend stays Python (FastAPI, LangGraph, Pydantic). The drift problem is fixed where it shows up:

- CI generates the OpenAPI schema from the backend and checks it against the frontend's Zod schemas (with `openapi-typescript`), so a change on one side that is missing on the other fails the build.
- A stream event or response that fails `safeParse` shows an error in the UI and is logged, instead of being dropped.
- Pyright runs in CI next to Ruff. The React Compiler is tried on the frontend.
- The Zod schemas stay, because every response is parsed in `request()` (see `CLAUDE.md`).

Considered: rewriting the backend with LangGraph.js (one language and shared schemas, with `interrupt()` and a Postgres checkpointer available), which would have kept the pauses but meant rebuilding every built issue, and the evaluation (Ragas) would still need Python.

Consequences: two schema languages remain and are kept in step by a check, not by construction. A mismatch the check cannot see (a field both sides agree on but that means something different) is still found by hand.
