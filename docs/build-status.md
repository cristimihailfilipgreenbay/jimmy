# Build status

What is built, by issue. Everything else is planned in the open issues; each issue names the issues it needs first. The decisions behind the planned work are the records 0004 to 0008 in `docs/adr/`.

## Built

- **Foundation (#1 to #4, #22, #23, #28):** `docker-compose.yml`, `.env.example`, a FastAPI backend with `/health`, Alembic, sign-up and sign-in (email and password, JWT cookie), Study Spaces (create, list, delete), a five-step onboarding page (the app is closed until `onboarded` is true), the React shell and theme.
- **Notes and retrieval:** Notes upload (PDF, Markdown, text; scanned, oversized and unsupported files rejected) that chunks, embeds through OpenRouter and stores chunks with `space_id`; the single retrieval function `app/chunks/retrieval.py`, which runs vector and full-text search and merges them with Reciprocal Rank Fusion (ADR 0007). An optional re-ranker (`RERANK_MODEL`, off by default) re-orders and filters the passages a Tutor search finds (`app/chat/rerank.py`). PDFs and Library chapters are parsed with PyMuPDF4LLM, so headings reach Citations.
- **Tutor chat (`app/chat/`):** `create_agent` with `search_notes`, `search_library`, `search_learned_material`, `search_wikipedia`, `search_web`, `compare_sources` and `save_flashcards`; Citation check, step cap and doom-loop stop; SSE over `/threads/{id}/messages`; chat history, new chat, rename and delete.
- **Subject Library (#6):** `app/library/`, the seed command, a per-Space switch.
- **Guardrails (#8):** `app/guardrails/`, input guard, off-topic redirect, injection scan of Notes and web text (ADR 0003).
- **Promotion and Learned Material (#9):** `app/learned/`, `app/jobs/`, the Promotion gate, background saving with toasts, a review tab on the Space dashboard.
- **Web lookup (#7):** `search_wikipedia` and `search_web`, web Findings shown as "Unreviewed web" Citations, gated by the web search preference and `TAVILY_API_KEY`.
- **Conflict resolution (#10):** `app/conflicts/`, a chat pause answered at `/threads/{id}/resume`, stored decisions, an inline Conflict card.
- **Study (#11, #12, #19):** `app/study/`, the Study Session graph, the Weak Topic rule, Disputed grading, and the formats Quick Quiz (multiple choice), Short Quiz, Essay and Test (a mix ending in an Essay, graded on a rubric kept in `quiz_attempts.criteria`).
- **Flashcards (#13):** `app/flashcards/`, the drafting graph and review pause, `app/profile/` facts. Again and Hard only flip the card back and Got it moves on; there is no spaced-repetition scheduling (see `design.md`).
- **Feedback and Profile (#15):** 👍/👎 with reason chips, ratings sent to LangSmith on the answer's `trace_id`, three "Too long" ratings propose an answer style that needs Approval.
- **Developer screen (#16):** `app/settings/`, per-Student model (one of three), temperature, max tokens and tool switches, the OpenRouter model list, `GET /usage`, estimated cost per answer. Settings also has Profile, Sources and Memory sections.
- **Evaluation report (#17, #76):** `eval/`, `docker compose exec backend python -m eval.run` writes `eval/report.md`: Ragas, Citation, answer-key and Conflict checks, retrieval with and without full-text search, long-conversation recall after a Conversation summary, and a prompt-injection red team. The run fails when a score is more than five points below `eval/baseline.json` (`--update-baseline` saves a new one).
- **Model call ledger and daily limits (#72, ADR 0006):** `app/ledger/`, the `model_calls` table, one `chat_model` factory and the embeddings call that write a row for every Model call (purpose, model, tokens, OpenRouter's own cost, latency, status, failures included), the per-Student and global Daily limits checked before each call, and the Developer screen and `GET /usage` reading the ledger.
- **Timeouts and retries (#73):** `MODEL_TIMEOUT_SECONDS` and `MODEL_MAX_RETRIES` apply to every chat model and embedding request; a retried call is recorded as `retried`.
- **Conversation summary (#74):** `app/chat/compaction.py`, `threads.summary`, `GET /threads/{id}/context` and `POST /threads/{id}/compact`, a "Summarise?" notice, the `/compact` command and a menu item in the chat, the "Earlier messages summarised" marker and the context meter on the Developer screen. Answers no longer show tokens or cost (`settings.show_usage` is gone).
