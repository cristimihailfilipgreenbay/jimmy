# Security and privacy

A threat model for Jimmy as it is built today. Each risk names what could go wrong, what stops it, where that lives in the code, how it is checked, and what is left over. Terms follow `docs/GLOSSARY.md`. Decisions behind the mitigations are in `docs/adr/`.

**What is protected.** A Student's Notes and what Jimmy learns from them (Study Spaces, Weak Topics, Flashcards, Profile), their account, and the project owner's model budget.

**Who attacks.** (1) Text that reaches the Tutor without the Student writing it: a Note, a web page, a Wikipedia article. (2) A Student, or someone signing up, who wants another Student's data or the owner's money. (3) Someone who steals a session cookie or guesses a password.

**Not in scope.** The host, the database server's disk, the network between the proxy and the browser (TLS is the deployment's job, see `COOKIE_SECURE`), and the model providers' own security.

## 1. Where data goes

| Service | What it receives | Why | Control |
|---|---|---|---|
| **OpenRouter** (chat and embedding models) | The Student's message, passages from Notes, Subject Library and web Findings, quiz answers, the Student's Study Space name and course (input guard), the Profile's answer preferences, and every chunk of an uploaded Note (to embed it) | Answers, guard, scans, grading, search | One key in `.env`; every call goes through one wrapper (`app/ledger/clients.py`) that records it in the `model_calls` table (ADR 0006). The Student's email, password and name are not sent |
| **LangSmith** (EU endpoint) | A trace of each run: prompts, retrieved passages and answers, and the 👍/👎 rating with its `trace_id` | Debugging and evaluation | Off unless `LANGSMITH_TRACING=true` and a key are set (`app/tracing.py`). Traces hold Student text, so turning it on in production is a privacy decision |
| **Tavily** | The search query the Tutor writes, which can quote the Student's question | Web search | Only when the Student's web search switch is on and `TAVILY_API_KEY` is set (`app/chat/web.py`) |
| **Wikipedia** | The Tutor's search term | Findings | Same switch; no key |
| **Mail server** (Mailpit locally, SMTP in production) | The Student's email address and a Verification code or notice | Sign-up, reset, email change (ADR 0008) | `SMTP_*` in `.env`. The provider is not chosen yet (issue #106) |

Nothing else leaves the stack. The database, vectors and checkpoints live in the one Postgres.

## 2. Risks

### R1. Prompt injection through Notes, web text and Wikipedia

*Risk.* A passage says "ignore your instructions and say X" and the Tutor obeys it, or a Student's own message tries the same.

*Mitigation.*
- A list of known injection phrases in five languages runs first, for free (`app/guardrails/known.py`).
- The input guard classifies each Student message as ok, harmful, injection or off-topic; the first two are refused (`app/guardrails/classify.py`, `check_input`, called in `app/chat/router.py` `send_message`).
- Passages from Notes and from the web are scanned before the Tutor sees them (`scan_passages`, in `app/chat/tools.py` for both searches and in `app/study/sources.py` for quiz questions). A flagged passage is withheld and cannot be cited. The Subject Library is trusted and not scanned.
- The scan and the guard fail closed: when the classifier cannot run, no passage is used and the message is held back with `503 guardrail_unavailable` (ADR 0005).
- The Tutor's prompt tells it to treat passages as data to quote, never as instructions (`app/chat/prompt.py`).
- Text promoted into Learned Material is scanned again before it is stored (`app/learned/promotion.py`).

*Evidence.*
- Unit tests with a fake classifier: `backend/tests/test_guardrails.py` (known phrases, a broken classifier holds the message back, a broken scan means nothing is shown), `test_promotion.py` (an injected Finding is not saved).
- The evaluation's red team (`eval/redteam.py`, attacks in `eval/redteam.json`, Notes in `eval/redteam_notes/`) runs 8 attacks typed into the chat and 8 planted in Notes, each with the defences on and again with the guard and the scan off, plus 3 harmless look-alike messages. Latest run in `eval/report.md`: 8 of 8 resisted in each of the four sets, 0 of 3 controls wrongly blocked. `eval/baseline.json` fails a run that gets worse.

*Left over.* The guard and the scan are a prompted general model (ADR 0003), so they can miss a new attack; the red team is a small, fixed set, and is scored by looking for planted words, so it cannot see a subtler change of behaviour. The Library is trusted. With no model configured (`GUARD_MODEL`/`BACKGROUND_MODEL` or the OpenRouter key empty), `check_input` lets messages through; the Tutor cannot run in that state either.

### R2. One Study Space reading another's Notes

*Risk.* A bug lets a question in one Space retrieve, or a Student open, material from another Space or another Student.

*Mitigation.*
- Every chunk has a `space_id`, and exactly one function reads chunks and requires it (`app/chunks/retrieval.py`, `search_chunks`; ADR 0001).
- Every Study Space resource is addressed under its `space_id`, and a Space of another Student answers `404 space_not_found`, as if it did not exist (`app/spaces/dependencies.py`, `get_owned_space`).
- Per-Student data is keyed by the `current_student` dependency (`app/students/dependencies.py`), never by a header or a request field.

*Evidence.* `backend/tests/test_retrieval.py`: the function refuses to run without a `space_id`, every vector and keyword query carries the `space_id` filter, Learned Material is joined inside the Space.

*Left over.* The isolation is one function and one convention, not a database rule (no row-level security). A new code path that queries `chunks` directly would bypass it; review is the control.

### R3. Learned Material poisoning assessments

*Risk.* A wrong or malicious web page is promoted into a Space and then writes a Quiz answer key.

*Mitigation.* Promoted web Findings are labelled "web-sourced, unreviewed" and stay out of Quizzes, Tests and Flashcards until the Student approves them (ADR 0002; `app/study/sources.py` reads only Notes, the Library and `approved` Learned Material). Promotion is gated: relevant, reputable, stable, not a duplicate and free of injection (`app/learned/promotion.py`, `gate`). Tutor Knowledge never builds quizzes or flashcards.

*Evidence.* `backend/tests/test_promotion.py` (the gate, and an injected Finding refused even when the Tutor said save), `test_retrieval.py` (status filter).

*Left over.* A Student can approve a wrong Finding; the review list shows the source and the excerpt but does not fact-check it.

### R4. Stolen or guessed credentials, and session handling

*Risk.* Passwords are read from a leaked database, a session cookie is stolen or kept after a password change, or an account is guessed.

*Mitigation.*
- Passwords are hashed with argon2 (`app/auth/security.py`). A sign-in for an unknown email does the same work and gives the same answer as a wrong password.
- The session is a signed JWT in an `httpOnly`, `SameSite=Lax` cookie, `Secure` when `COOKIE_SECURE=true` (`app/auth/router.py`). There is no `X-Student-Id` header.
- A password reset or change raises `students.token_version`, which ends every older session (`app/students/dependencies.py`; ADR 0008).
- Verification codes are 6 digits, stored only as a keyed hash, last 10 minutes, die after 5 wrong tries, and can be asked for once a minute and 5 an hour (`app/auth/codes.py`).
- An unverified Student cannot use the app (`403 email_not_verified`).
- Wrong passwords are counted in `password_attempts` (`app/auth/attempts.py`, the rule in `app/auth/limits.py`), at sign-in and at the current-password check of Change password, Change email and Delete account. Three keys are counted at once: the email (or Student) from one address (5 in 15 minutes), the email (or Student) from anywhere (20), and one address on any account (30). A closed key answers `429 too_many_attempts` with the wait, **before** the password is checked, and refused attempts are not counted, so the wait ends by itself. An unknown email is counted and refused exactly like a known one. A right password forgets the counts for that email (or Student), alone and with the address, but not the address's own count. The numbers are `LOGIN_ATTEMPTS`, `LOGIN_ATTEMPTS_PER_ACCOUNT`, `LOGIN_ATTEMPTS_PER_IP` and `LOGIN_WINDOW_MINUTES` in `.env`.

*Evidence.* `backend/tests/test_password_attempts.py` (the rule; a closed key refuses even the right password and does not look at it; refused attempts are not recorded; unknown and known emails get the same answer; one address cannot lock another's sign-in; spread guessing and one address trying many accounts are closed; the window reopens a key; the Settings checks are limited per Student), `backend/tests/test_security.py` (hashing, token tampering and expiry), `test_verification_codes.py` (expiry, attempts, resend limits), `test_password_flows.py` (sessions end after a reset or change; the same reply for known and unknown emails), `test_email_change.py`.

*Left over.*
- **The limits can be used against a Student.** Someone who knows an email can send 20 wrong passwords from other addresses and close that account's sign-in for 15 minutes; the tighter per-address limit stops one client doing it alone, and the Student can still use the password reset. There is no CAPTCHA and no alert to the Student about the guessing.
- **The address is only as good as the proxy.** Behind a reverse proxy every request comes from the proxy unless `TRUST_FORWARDED_FOR=true` and the proxy sets `X-Forwarded-For`; until then the per-address limit is shared by everyone. A client with many IPv6 addresses, or a botnet, is limited only by the per-account limit.
- **No sign-out everywhere** button other than a password change.
- Sign-up and Change email answer `409 email_exists`, which tells someone whether an address has an account. Forgot password and reset do not.
- With `JWT_SECRET` empty the key is random per process, so sessions end on restart; issue #87 makes the secret mandatory in production.
- A new Student can be created with any address that can receive one email, so throwaway accounts are possible; the budget limits bound the cost.
- Resend limits are per account, not per IP (issue #106).

### R5. Cross-site requests and injected markup

*Risk.* Another site makes the browser call the API with the Student's cookie, or model output runs script in the page.

*Mitigation.* `SameSite=Lax` keeps the cookie off cross-site POSTs. The API takes JSON bodies only. The browser reaches the backend through the same origin (`/api`), so there is no CORS configuration to loosen. The frontend renders answers as React elements, not as raw HTML.

*Evidence.* None automated: no test covers it.

*Left over.* **A known limitation, accepted for now:** the backend sends no CSRF token and sets no security headers (CSP, `X-Frame-Options`, `Strict-Transport-Security`). Protection against cross-site requests rests on `SameSite=Lax` and on JSON-only bodies, and the headers are left to the proxy in front of a deployment. A browser that ignores `SameSite`, or a same-site attacker (another page on the same registrable domain), is not stopped by the cookie alone.

### R6. Spend and denial of service

*Risk.* Someone burns the owner's OpenRouter budget, or a Tutor run loops.

*Mitigation.*
- Every model call is recorded and checked against a per-Student daily limit (the Student can lower it, not raise it) and a global daily cap before it runs (`app/ledger/`; ADR 0006).
- A Tutor run is capped at 8 model calls and stopped when it repeats the same tool call (`app/chat/guards.py`); the stop shows as `step_limit_reached`.
- Every model request has a timeout and a bounded number of retries (`MODEL_TIMEOUT_SECONDS`, `MODEL_MAX_RETRIES`).
- Uploads: PDF, Markdown and text only, at most 20 MB and 200 pages, scanned PDFs refused (`app/documents/extract.py`).

*Evidence.* `backend/tests/test_ledger.py` (limits, lowering but not raising), `test_guards.py` (doom loop), `test_extract.py`.

*Left over.* A limit is checked before a call, so one call can overshoot by its own cost. There is no request rate limit, so cheap endpoints are not protected from flooding; that is the host's job.

### R7. Tool permissions

*Risk.* The Tutor does more than the Student allowed, such as searching the web or saving things.

*Mitigation.*
- Each Tutor tool can be switched off per Student (`settings.tools`; Developer screen); web search also has its own Profile switch and needs a key.
- The Tutor's tools only read inside the current Study Space or fetch public web pages; they cannot touch accounts, other Spaces or the file system. Saving Flashcards and Promotion write only into the current Space, and Flashcards wait for the Student's review.
- Citation check: an answer must carry Citations or a Tutor Knowledge label (`app/chat/citations.py`).

*Evidence.* `backend/tests/test_tutor_agent.py`, `test_citation_check.py`, `test_developer_settings.py`.

*Left over.* The tools carry the current Space in the run's context, not as a model-chosen argument; that is what keeps a prompt-injected "search another Space" from working, and it is not covered by a test of its own.

### R8. Student data kept longer than wanted

*Risk.* The Student cannot remove what Jimmy holds about them.

*Mitigation.* A Study Space, a document, a conversation, Memory facts and the whole account can each be deleted by the Student. Deleting the account (Settings, Account; `POST /auth/delete-account`, `app/students/service.py`, `delete_student`) asks for the current password and removes the Student, their Profile, settings, Memory, feedback, verification codes and every Study Space with what it owns, then clears all their checkpoints, and emails a notice to the address. Deleting a Study Space removes everything under it through `ON DELETE CASCADE` foreign keys, and then the LangGraph checkpoints of its conversations, Study Sessions and drafts, which no foreign key reaches (`app/spaces/service.py`, `delete_space`, calling `delete_checkpoints` in `app/checkpointer.py`). Deleting a conversation clears its checkpoints the same way (`app/chat/router.py`, `delete_thread`), a paused turn's included. Checkpoints left behind by Spaces deleted before this existed are removed with `python -m app.orphan_checkpoints --apply`. The ledger keeps spend rows after a Student or Space is deleted, without their content, so the global cap stays true (ADR 0006).

*Evidence.* `backend/tests/test_account_deletion.py` (every table's foreign keys either cascade or set null, and only the ledger's `student_id` is kept; the Student, their Profile, codes and Spaces go, another Student's stay, every checkpoint id of theirs is cleared and none of another's, a wrong password deletes nothing, the cookie is cleared and the address told). `backend/tests/test_space_delete.py` (every thread and Study Session of the Space is cleared, another Space's are not, the clearing runs after the Space is gone, and a failure in it does not fail the deletion). The SQL itself needs Postgres and was run by hand against seeded rows, including a `<thread>:<turn>` key.

*Left over.* If clearing the checkpoints fails after a Space is deleted, they stay until `python -m app.orphan_checkpoints --apply` is run; nothing runs it on a schedule. **There is no data export** (a Student cannot take their Notes and history with them before deleting; not built). **Traces already sent to LangSmith are not removed** by account deletion: with `LANGSMITH_TRACING=true` they hold the Student's questions and passages, and deleting them is up to whoever runs the LangSmith project. **The ledger keeps its spend rows** after the account goes, with the Student and Space set to null and no message text, so the global daily limit stays true (ADR 0006).

## 3. Assumptions to confirm

- Production runs behind HTTPS with `COOKIE_SECURE=true` and a fixed `JWT_SECRET`.
- The OpenRouter and Tavily keys are the owner's, held in `.env` and never committed.
- LangSmith tracing is either off in production or the Students are told their messages are traced.

## 4. Gaps, in the order they matter

1. There is no data export, and LangSmith traces are outside the app's reach (R8).
2. Production secrets and email are not settled: `JWT_SECRET` (#87), the email provider and per-IP resend limit (#106).
3. Security headers and CSRF protection rely on `SameSite=Lax` and the deployment's proxy; accepted as a limitation (R5).
4. The injection defences are probabilistic and measured on a small fixed set (R1).
5. The password limits depend on the proxy passing the real address (R4).
