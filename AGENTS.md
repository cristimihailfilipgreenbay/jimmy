# AGENTS.md

Jimmy is an AI study tutor for university students: FastAPI + LangGraph backend, React frontend, one Postgres (pgvector). What is built and what is planned: `docs/build-status.md`. The docs in `docs/` are the source of truth; read the one you need before implementing (`architecture.md`, `domain.md`, `api.md`, `database.md`, `spec.md`, `design.md`, `security.md`, `adr/`).

## Invariants (must not be broken)

- **Isolation (ADR 0001):** every chunk has a `space_id`; exactly one retrieval function, which requires `space_id`, may query chunks. Every Study Space resource is addressed under its `space_id`.
- **Learned Material (ADR 0002):** promoted web Findings are "web-sourced, unreviewed" and stay out of Quizzes, Tests and Flashcards until the Student approves them. Promoted text is injection-scanned before storage. Tutor Knowledge never builds quizzes or flashcards.
- **Student resolved in one place:** the `current_student` dependency (`backend/app/students/dependencies.py`). Sign-in is an httpOnly JWT cookie; no `X-Student-Id` header.
- **No API versioning:** the browser calls `/api/...`, the proxy strips `/api`, the backend serves from the root. No `/v1`.
- **Migrations:** Alembic, reviewed by hand, never edit one already applied. A new feature's models are imported in `backend/migrations/env.py`.
- **Glossary** (`docs/GLOSSARY.md`) names everything in code, docs and UI: Study Space, Student, Notes, Finding, Promotion, Learned Material, Citation, Conflict.
- **Config comes from `.env`** (see `.env.example`); never hard-code ports, credentials or models. Never commit `.env`.

## Layout

Feature-based on both sides: `backend/app/<feature>/{models,schemas,router,dependencies}.py` and `frontend/src/features/<feature>/{schemas,queries,hooks,state,components,lib}/`. Shared code (`lib/`, `components/ui`, `db.py`, `errors.py`) never imports a feature.

Schemas: Pydantic on the backend, Zod on the frontend (parse every response in `request()`; keep each Zod schema in step with its Pydantic model). Frontend server state goes through React Query hooks in `queries/`, not `useEffect`.

**UI:** read the design artifact "Jimmy — Study Tutor Prototype" (https://claude.ai/artifact/TSNW2vrvQXEA6QRmi1WLDt) before building or changing a screen, and reproduce its markup and classes. Do not add or drop elements. Deliberate differences from it are listed in `docs/design.md`.

## Commands

```bash
cp .env.example .env && docker compose up -d
docker compose exec backend pytest
docker compose exec backend ruff check
docker compose exec backend pyright
cd frontend && npm run lint && npm run build
docker compose exec backend python -m app.library.seed
docker compose exec backend python -m app.orphan_checkpoints  # --apply deletes checkpoints with no conversation
docker compose exec backend python -m eval.run     # calls real models, costs money
```

## Contract between backend and frontend

The frontend's types for the API are generated from the backend's OpenAPI schema into `frontend/src/lib/api-types.ts` (committed), and `frontend/src/contract.ts` makes `tsc` fail when a Zod schema stops matching its backend model. After you change a response model or a stream event, regenerate and commit:

```bash
docker compose exec backend python -m app.openapi > frontend/openapi.json   # gitignored
cd frontend && npm run contract:types
```

CI regenerates the file and fails if it differs. Stream events are Pydantic models in `backend/app/chat/events.py` and are checked before they are sent; a reply or event the frontend cannot parse is logged to the console and shown as an error, never dropped.

## Testing

Unit tests only, for critical backend logic, with a fake model: Weak Topic rule, Promotion gate, Citation check, cost calculation, chunking, grading and Dispute routing, the retrieval `space_id` guard. No integration or frontend tests. CI (`.github/workflows/ci.yml`) runs Ruff, Pyright, pytest, oxlint, the frontend build and the contract check on every PR. Real-model checks are manual; evaluation (`eval/`) runs outside the test suite.

## Issue workflow

1. Work from one GitHub issue (a vertical slice; it names the issues it needs). Branch `<issue>-<slug>` from `master`.
2. Commit as you go, one concern per commit. Subject: `#<issue> [Backend|Frontend] <Area> - <Summary>` (omit the tag if the change is neither or both), for example `#23 [Backend] Spaces - Add endpoint to remove`.
3. Push, then open the PR with the body template of the `pr` skill. Never merge it: the user reviews and merges.
4. A decision that is hard to reverse, surprising and a real trade-off gets an ADR in `docs/adr/`; a new term goes in the glossary.
