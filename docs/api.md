# Jimmy: API

The HTTP contract between the frontend and the backend. Structure is in [architecture.md](./architecture.md), tables in [database.md](./database.md), vocabulary in [GLOSSARY.md](./GLOSSARY.md).

**Status:** draft. The resources and behaviour follow the agreed design. Exact paths, field names and error codes are proposals (marked *proposed*) until the first slice is built, and the OpenAPI schema FastAPI generates will become the source of truth once it exists.

## 1. Conventions

- **Base path:** `/api` (the dev proxy strips it, so the backend serves from the root; no version segment). JSON requests and responses, except file upload (multipart) and streaming (server-sent events).
- **Identity:** a Student signs up or signs in with an email and a password. The backend answers with a signed JWT in an `httpOnly`, `SameSite=Lax` cookie (`jimmy_session`), which the browser sends on every request. A request without a valid session, or with one from before the last password reset or change (the token carries the Student's `token_version`), gets `401 unauthenticated`. A signed-in Student whose email is not verified gets `403 email_not_verified` from every route except `/auth/me`, `/auth/verify-email`, `/auth/resend-code` and `/auth/sign-out`. Passwords are hashed with argon2. *(proposed)*
- **Ownership:** every resource a Student owns is checked against that header. A Study Space that belongs to another Student behaves as if it does not exist (`404`).
- **Study Space scoping:** everything that belongs to a Study Space is addressed under `/spaces/{space_id}/...`, so the isolation rule (ADR 0001) is visible in every route.
- **Identifiers:** UUIDs.
- **Timestamps:** ISO 8601, UTC.
- **Pagination:** list endpoints take `limit` (default 50, max 200) and an opaque `cursor`, and return `next_cursor`.
- **Status codes:** `200` read or update, `201` created, `202` accepted for background work, `204` deleted, `400` validation, `401` no Student, `404` not found, `409` conflict with current state, `413` file too large, `422` unprocessable, `429` guardrail or rate refusal, `502` upstream service failed.

### Pagination

Long lists are paged in one of two ways, by what the list is for:

- **Page-based** (`page` from 1, `page_size`): for lists the Student browses by page number, such as past sessions. The response is `{items, total, ...}`.
- **Cursor** (`limit`, `cursor`): for lists that grow at one end and are read in one direction, such as the deck, drafts, Topics and messages. The response is `{items, next_cursor, total}`; `next_cursor` is an opaque text to pass as `cursor` for the next page, and is `null` on the last one. A cursor that is not ours returns `422 invalid_cursor`.

### Error shape

```json
{ "error": { "code": "scanned_document", "message": "This PDF has no readable text...", "details": {} } }
```

`message` is written for the Student. `code` is stable for the frontend. *Proposed codes:* `unauthenticated`, `invalid_credentials`, `email_exists`, `email_not_verified`, `code_invalid`, `code_expired`, `too_many_attempts`, `resend_too_soon`, `already_verified`, `email_unavailable`, `too_many_attempts`, `wrong_password`, `email_unchanged`, `already_onboarded`, `space_not_found`, `file_too_large`, `too_many_pages`, `unsupported_type`, `scanned_document`, `guardrail_blocked`, `guardrail_unavailable`, `off_topic`, `step_limit_reached`, `daily_limit_reached`, `limit_too_high`, `tool_disabled`, `embedding_model_locked`, `nothing_to_resume`, `upstream_unavailable`.

## 2. Resources

### Health
| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Service and database status |

### Authentication
| Method | Path | Purpose |
|---|---|---|
| POST | `/auth/sign-up` | Create an account (`email`, `password` of 8 to 128 characters) and sign in. `201`, sets the session cookie. `409 email_exists` for a taken email (compared ignoring case) |
| POST | `/auth/sign-in` | Sign in (`email`, `password`, `remember`, default true). `remember` false gives a 12-hour token and a cookie that ends with the browser session. `401 invalid_credentials` for a wrong email or password, the same answer for both. Wrong passwords are counted; a closed key answers `429 too_many_attempts` with `details.retry_after_seconds`, even for the right password |
| POST | `/auth/sign-out` | Clear the session cookie (`204`) |
| POST | `/auth/verify-email` | Enter the 6-digit code emailed at sign-up (`code`). Returns the Student with `email_verified` true. `400 code_invalid` (with `attempts_left`), `400 code_expired`, `429 too_many_attempts` (the code is dead after 5 wrong tries; ask for a new one). Needs the session but not a verified email |
| POST | `/auth/resend-code` | Email a new sign-up code (`204`). `429 resend_too_soon` (`retry_after_seconds`) at more than once a minute or 5 an hour, `409 already_verified`, `502 email_unavailable` when the mail server is down |
| POST | `/auth/forgot-password` | Email a reset code to an address (`email`). Always `204`, whether or not the address has an account, whether the code was sent or the resend limit or the mail server stopped it |
| POST | `/auth/reset-password` | Set a new password (`email`, `code`, `new_password` of 8 to 128 characters). `204`, ends every session (`token_version` +1), emails a notice, and marks the email verified. Every failure (unknown email, wrong code, expired, too many tries) is the same `400 code_invalid`, so it reveals nothing about who has an account. The Student then signs in |
| POST | `/auth/change-password` | Needs a verified session (`current_password`, `new_password`). `204`; `400 wrong_password`, `429 too_many_attempts` (the same limit covers `/auth/change-email` and `/auth/delete-account`). Ends every other session and sets a new cookie on this device; emails a notice |
| POST | `/auth/delete-account` | Delete the account and everything in it, for good (`password`). `204`, clears the session cookie, emails a notice. `400 wrong_password`. A POST so the password in the body survives every proxy; works without a verified email. The ledger's spend rows stay with the Student set to null |
| POST | `/auth/change-email` | Needs a verified session (`new_email`, `password`). Emails a code to the new address and keeps the account's address as it is; asking again sends a new code (resend limits apply). `204`; `400 wrong_password`, `400 email_unchanged`, `409 email_exists`, `429 resend_too_soon`, `502 email_unavailable` |
| POST | `/auth/confirm-email-change` | Enter the code sent to the new address (`code`). The account switches to it and the old address gets a notice. Returns the Student. `400 code_invalid`, `400 code_expired`, `429 too_many_attempts`, `409 email_exists` if the address was taken meanwhile. Sessions stay signed in (the token holds the Student's id, not the email) |
| GET | `/auth/me` | The signed-in Student (`id`, `display_name`, `email`, `email_verified`, `onboarded`). `display_name` is null and `onboarded` false until onboarding is finished |

### Onboarding
| Method | Path | Purpose |
|---|---|---|
| POST | `/onboarding` | Finish setting up the account, once. One transaction sets the Student's `name`, saves their `studies` (`course`, `university`, `year`) and `preferences` (`goals`, `explanation_style` of `short`, `balanced` or `detailed`, `web_search`) in the Profile, and creates the Study Spaces from `subjects` (`name`, optional `course`, `accent`; 1 to 20, names unique ignoring case). Returns `201` with the updated Student and the created Spaces. `409 already_onboarded` if it was done before, `409 space_exists` if a name is taken (nothing is saved), `400` for invalid input |

The app is closed to a Student who has not finished onboarding: the frontend sends them to `/welcome` whenever `onboarded` is false.

### Profile
| Method | Path | Purpose |
|---|---|---|
| GET | `/profile` | The current Student's Profile: `name`, `course`, `university`, `year`, `web_search`, `remember_weak_topics`, `language`, `explanation_style`, `adaptive_difficulty` |
| PATCH | `/profile` | Only what is sent changes: `name` (not blank, up to 80), `course` and `university` (up to 120; blank clears), `year` (`1st`, `2nd`, `3rd`, `4th+`, `Master's`), `web_search`, `remember_weak_topics` (off pauses Weak Topics, see docs/domain.md), `language` (free text, up to 40 characters; empty answers in the Student's own language), `explanation_style` (`short`, `balanced`, `detailed`) or `adaptive_difficulty` (off: a Quiz or Test is written up front at one difficulty; on: each question follows the last answer) |
| GET | `/profile/facts` | Stored facts and style preferences, with status |
| POST | `/profile/facts/{id}/approve` | Approve a proposed fact or style change |
| DELETE | `/profile/facts/{id}` | Delete a fact |

Three 👎 with the reason `Too long` (each counted once) propose a style fact with origin `feedback`: "Keep explanations short and to the point." Only after `POST /profile/facts/{id}/approve` is it added to the Tutor's instructions, with the Profile's language and explanation style, for the next answers. Deleting a proposed fact is saying no.

When every draft of a batch is decided, the Student's edits are read for a style (for example "keep the front a short question") and saved as a proposed style fact with origin `flashcard_edits`. Only after `POST /profile/facts/{id}/approve` does it shape the next batch of cards.

### Study Spaces
| Method | Path | Purpose |
|---|---|---|
| GET | `/spaces` | The Student's Study Spaces, newest first, twelve at a time (`limit`, `cursor`). Returns `{items, next_cursor, total, accents}`; each item has `notes_count` (Notes, not library chapters), `flashcards_count` (approved cards) and `weak_topics_count`, and `accents` lists the colours the Spaces use |
| POST | `/spaces` | Create (`name`, optional `course`, `accent`). `accent` is one of `leaf-green`, `ink-blue`, `copper`, `rosewood`, `plum`, `teal`, `indigo`, `ochre`, `olive`, `slate` (default `slate`). `409 space_exists` for a name the Student already uses (ignoring case) |
| GET | `/spaces/{space_id}` | One Space |
| PATCH | `/spaces/{space_id}` | Change a Study Space. Only the fields that are sent change: `name` (rename, `409 space_exists` if another of the Student's Spaces has it, ignoring case), `course` (`null` or blank clears it) and `accent`. Returns the Space |
| DELETE | `/spaces/{space_id}` | Delete and cascade to everything it owns (`204`). The confirmation is a frontend dialog; the endpoint is not callable without it from the UI. |

### Documents (Notes and library)
| Method | Path | Purpose |
|---|---|---|
| POST | `/spaces/{space_id}/documents` | Upload Notes (multipart). Returns `202` with the document, which carries the ingestion `thread_id`. The run extracts Topics and then pauses for Topic review (section 4); the document is `awaiting_topic_review` until the Student answers. Rejects with `413`, `422 unsupported_type`, `422 too_many_pages` or `422 scanned_document` |
| GET | `/spaces/{space_id}/documents` | List with processing status. Notes by default; `?kind=library` lists the attached Subject Library chapters |
| GET | `/spaces/{space_id}/documents/{id}` | One document |
| DELETE | `/spaces/{space_id}/documents/{id}` | Delete the document and its chunks |
| GET | `/libraries` | The catalogue of Subject Library packs (title, author, licence), as registered by the seed command, by title, twenty at a time (`limit`, `cursor`). Returns `{items, next_cursor, total}`. `?q=` keeps only the packs matching those words (title, subject, author), best match first, with the same paging; the cursor then carries the score of the last pack (as double precision text) so a page never repeats or skips a pack |
| GET | `/spaces/{space_id}/library` | The state of the Space's Subject Library, without the shelf: `enabled`, an overall `status` (`none`, `indexing`, `ready`, `failed`), `book_count`, `chapters_ready`, `chapters_total` and `pack_ids` (the textbooks on the shelf, so the catalogue can mark them) |
| GET | `/spaces/{space_id}/library/books` | The textbooks on the shelf by title, twenty at a time (`limit`, `cursor`). Returns `{items, next_cursor, total}`; each item has its `pack`, `status`, indexing progress, chapters and how many answers cited it |
| PUT | `/spaces/{space_id}/library` | `{enabled}` switches the whole Library on or off; the chapters stay, but nothing in them is searched while it is off. `409 no_library` without a textbook. Returns the same shape as GET |
| PUT | `/spaces/{space_id}/library/packs/{pack_id}` | Add a textbook to the Space (a Space can hold several). Its chapters are indexed in the background; adding it again retries failed chapters. Switches the Library on. `404 pack_not_found`; `409 library_not_seeded` if the seed command has not downloaded it. Returns the same shape as GET |
| DELETE | `/spaces/{space_id}/library/packs/{pack_id}` | Remove a textbook and delete its chapters. The Library switches itself off when the last one goes. Returns the same shape as GET |

Document status values: `uploaded`, `extracting`, `rejected`, `awaiting_topic_review`, `embedding`, `ready`, `failed`.

### Topics
| Method | Path | Purpose |
|---|---|---|
| GET | `/spaces/{space_id}/topics` | List Topics by name, thirty at a time (`limit`, `cursor`); merged ones are left out. Returns `{items, next_cursor, total}`; the message a Conversation summary ends on has `summarised_through: true` (the chat shows "Earlier messages summarised" after it) |
| PATCH | `/spaces/{space_id}/topics/{id}` | Rename. `409 topic_exists` if the Space has a Topic with that name (ignoring case) |
| DELETE | `/spaces/{space_id}/topics` | Delete every Topic of the Space, merged ones included, as deleting them one by one would (`204`). Their Flashcards, weak-topic records and quiz questions are deleted with them |
| DELETE | `/spaces/{space_id}/topics/{id}` | Delete a Topic (`204`), and any Topics merged into it. The confirmation is a frontend dialog |
| POST | `/spaces/{space_id}/topics/merge` | Merge several Topics into the first of `ids`, which takes `name`. `409 topic_exists` as above |

Topic review after an upload is not a plain edit; it is a pause in the ingestion run (section 4).

### Threads and chat
| Method | Path | Purpose |
|---|---|---|
| GET | `/spaces/{space_id}/threads` | The Space's chats, the most recently active first, twenty at a time (`limit`, `cursor`). Returns `{items, next_cursor, total}`; each item has `title` (the Student's name, else the first question trimmed), `created_at`, `updated_at` (its last message) and `message_count`. A chat with no message yet is not listed |
| POST | `/spaces/{space_id}/threads` | Start a chat (the app does it with the first question) |
| GET | `/threads/{thread_id}` | Metadata and any pending pause |
| PATCH | `/threads/{thread_id}` | Rename a chat (`title`, up to 80 characters); an empty or missing title goes back to the first question. Returns the list item |
| DELETE | `/threads/{thread_id}` | Delete a chat, its messages and what its run saved at its pauses (`204`). Notes, Flashcards and Weak Topics stay |
| GET | `/threads/{thread_id}/messages` | Message history with Citations, cost and trace id. The newest thirty first (`limit`, `cursor`): a page is oldest first and `next_cursor` fetches the ones before it. Returns `{items, next_cursor, total}` |
| POST | `/threads/{thread_id}/messages` | Send a message. Response is an event stream (section 3) |
| POST | `/threads/{thread_id}/cancel` | Stop a run in progress |
| POST | `/threads/{thread_id}/resume` | Answer a pause (section 4) |
| POST | `/messages/{message_id}/feedback` | Rate one of the Student's answers: `rating` up or down, optional `comment` (the reason chosen on a 👎: `Wrong source`, `Factually wrong`, `Too long`, `Didn’t answer`, or free text). One rating per answer; a new one replaces it. The rating is sent to LangSmith as feedback on the answer's trace (`trace_id`) and stored. Returns `{message_id, rating, comment, style_proposed}`; `style_proposed` is true when this rating made Jimmy propose a style change. `404 message_not_found` for any answer but the Student's own |
| DELETE | `/messages/{message_id}/feedback` | Take a rating back (`204`) |

### Study sessions
| Method | Path | Purpose |
|---|---|---|
| POST | `/spaces/{space_id}/sessions` | Start a Quick Quiz, a Short Quiz, an Essay or a Test (`kind` `quiz` or `test`, `format` `multiple_choice`, `short_answer`, `essay` or `mixed` (a Test is always mixed; default `mixed`), `topic_ids` (none means every Topic), `question_count` 1 to 20). The first question is written before it returns. `409 no_topics` without approved Topics, `409 no_sources` when nothing can be asked about. |
| GET | `/spaces/{space_id}/sessions` | Past sessions, one page of the finished sessions, newest first. Query: `page` (from 1), `page_size` (default 10, up to 50), `mode` (`quiz`, `essay` or `test`, optional; `quiz` keeps Quick and Short Quizzes, and mixed sessions saved before formats existed). Returns `{items, total, total_all}`: `total` matches the filter, `total_all` does not. Each item has `kind`, `format`, `finished_at`, `score`, `total`, the `topics` asked and `weak_left` (the Topics that were weak when it finished) |
| GET | `/sessions/{session_id}` | State: current question, progress, results so far |
| POST | `/sessions/{session_id}/answers` | Submit an answer (`question_id`, `answer`: an option number for multiple choice, text for a short answer). A Quiz returns `{feedback, session}`: right or not, the correct answer, the explanation, the source passage, whether the Topic is now weak, and the next question inside `session.current`. A Test acknowledges: `feedback` is `null`, there is no Dispute; the results come from the recap. A written answer the grader is unsure of pauses the run as a Dispute: `feedback` is `null` and `session.dispute` holds the pause (`interrupt_id`, the question, the Student's answer, the reference answer, the automatic score and confidence, the Source passage). `session.thread_id` is the thread to resume. `409 question_not_current` for any question but the one waiting, `409 dispute_pending` while a Dispute waits; `422 invalid_answer` for a bad option |
| GET | `/sessions/{session_id}/history` | What the session already showed, to go on after a reload: a Quiz returns its `feedback`, a Test the `taken` answers with their questions |
| GET | `/sessions/{session_id}/recap` | Final recap with the per-Topic breakdown, `kind`, `format`, `finished_at` and `weak_left`; also served for a past session |

A pending Dispute is answered with `POST /threads/{session.thread_id}/resume` (`interrupt_id`, `decision`: `correct`, `incorrect` or `unsure`), which returns the same `{feedback, session}` as an answer, with `feedback.graded_by` `student` and `feedback.decision`. `GET /sessions/{id}` shows a pending Dispute again after a reload. `409 nothing_to_resume` for a Dispute that is not waiting, `422 invalid_decision` for any other word.

### Weak Topics, Conflicts, Disputes
| Method | Path | Purpose |
|---|---|---|
| GET | `/spaces/{space_id}/weak-topics` | Current Weak Topics by name, thirty at a time (`limit`, `cursor`). Returns `{items, next_cursor, total}` |
| DELETE | `/spaces/{space_id}/weak-topics` | Clear every weak Topic of the Space |
| DELETE | `/spaces/{space_id}/weak-topics/{topic_id}` | Clear one |
| DELETE | `/weak-topics` | Clear every weak Topic in every one of the Student's Study Spaces (`204`) |
| GET | `/spaces/{space_id}/conflicts` | Stored Conflict decisions, each with the two passages' documents and excerpts |
| DELETE | `/spaces/{space_id}/conflicts/{id}` | Forget a decision so it is asked again |
| GET | `/spaces/{space_id}/disputes` | Past Disputes, newest first: the Topic, question, the Student's answer, the automatic score and confidence, and the decision |

### Flashcards
| Method | Path | Purpose |
|---|---|---|
| POST | `/spaces/{space_id}/flashcards/drafts` | Ask Jimmy to draft cards (`topic_ids`, none means every Topic; `count` 1 to 10). Each card is written from one passage of the Notes, Subject Library or approved Learned Material. The drafts are saved with status `draft` and the run pauses for review (section 4). Returns `201 {thread_id, interrupt_id, cards}`. `409 no_topics`, `409 no_sources`. The Tutor's `save_flashcards` tool starts the same run from a chat |
| GET | `/spaces/{space_id}/flashcards/drafts` | The drafts still waiting, oldest first, ten at a time (`limit`, `cursor`). Returns `{items, next_cursor, total}`; each item is a card with the `thread_id` and `interrupt_id` of the pause it answers at. Pass `next_cursor` as `cursor` for the next page |
| GET | `/spaces/{space_id}/flashcards` | The deck: approved cards, oldest first, thirty at a time (`limit`, `cursor`, `topic_id` to filter). Returns `{items, next_cursor, total, total_all, topics}`: `total` follows the filter, `total_all` does not, `topics` are the Topics that have cards |
| DELETE | `/spaces/{space_id}/flashcards/{id}` | Delete a card |

### Learned Material
| Method | Path | Purpose |
|---|---|---|
| GET | `/spaces/{space_id}/learned-material` | List, filter by `status` (unreviewed or approved). Each item has `title`, `publisher`, `url`, `excerpt`, `reason`, `fetched_at` and `used_in_answers` |
| POST | `/spaces/{space_id}/learned-material/{id}/approve` | Approve so it may feed assessments |
| DELETE | `/spaces/{space_id}/learned-material/{id}` | Delete it and its chunks |

### Settings, usage, events
| Method | Path | Purpose |
|---|---|---|
| GET | `/settings` | The Student's Tutor settings with the defaults filled in: `tutor_model` (their choice, else `TUTOR_MODEL`), `temperature` (default 0.3), `max_tokens` (default 2048), `tools` (a list of `{name, label, description, enabled}`), and the embedding model (`embedding_model`, `embedding_dimensions`, `embedding_locked`), and the Daily limit: `daily_limit_usd` (the one in force, 0 for none), `max_daily_limit_usd` (the environment's) and `spent_today_usd` |
| PUT | `/settings` | Change what is sent: `tutor_model` (one of the models in `GET /settings/models`, or the environment's; empty goes back to the default; `422 unknown_model` otherwise), `temperature` (0 to 1), `max_tokens` (128 to 8192), `tools` (name to on or off), `daily_limit_usd` (above 0 and no higher than the environment's `DAILY_LIMIT_USD`: a Student can lower their limit, not raise it; `422 limit_too_high`). `422 unknown_tool` for a tool that cannot be switched (`search_notes` is always on). The embedding model is set in the environment and is not changed here: it is locked once Notes exist, because changing it means embedding them again |
| GET | `/settings/models` | The three models Jimmy offers (a list in `app/settings/service.py`), each with `id`, `name`, `description`, OpenRouter's list prices in dollars per token (`prompt`, `completion`) and `supports_temperature` (from OpenRouter's `supported_parameters`). OpenRouter's data is kept for an hour; if it cannot be reached the list still comes, with those three fields null |
| GET | `/usage` | The Student's Model calls from the ledger, newest first (`limit`, up to 100, default 20; optional `space_id` and `since`): `{total_usd, calls, today_usd, daily_limit_usd, resets_at, items}`, each item with `id`, `created_at`, `purpose`, `model`, `tokens_in`, `tokens_out`, `cost_usd` (OpenRouter's own figure; null when unknown), `cost_estimated`, `latency_ms` and `status` (ok, failed, retried). `daily_limit_usd` 0 means no limit; `resets_at` is the next midnight UTC. `context` is the context meter, null before the Student has chatted: `{model, window_tokens, used_tokens, threshold_tokens, summarised}` for their latest chat against their Tutor model's window |
| GET | `/spaces/{space_id}/events` | Event stream for background work (Promotion toasts, ingestion progress) |

## 3. Streaming

`POST /threads/{thread_id}/messages` and `GET /spaces/{space_id}/events` return `text/event-stream`. Each event has a `type` and a JSON `data` payload.

| Event | Payload (summary) | Used for |
|---|---|---|
| `token` | `text` | Streamed answer text. A paragraph ends with Citation markers like `[1]`, or starts with `[tutor]` for Tutor Knowledge |
| `reset` | none | The Citation check rejected the answer being streamed; discard the text, a rewrite follows |
| `tool_call` | `tool`, `status` (started, finished, failed), short description, `found` (passages returned, on finished) | "Searching your notes..." |
| `segment` | `source_type`, `citation_ids` | Marks which Source the text just streamed came from, so the UI can style it |
| `citation` | `id`, `source_type` (`notes`, `library`, `learned`, `wikipedia`, `web`), `document`, `author`, `page_or_section`, `passage`, and for a web Finding `url` and `fetched_at` | Citation chips and the passage viewer |
| `interrupt` | `interrupt_id`, `kind`, `payload` | A pause the Student must answer (section 4) |
| `cost` | `tokens_in`, `tokens_out`, `usd` | Cost under the answer |
| `job` | `job_id`, `kind`, `status`, `message`, `outcome` (`saved`, `kept`, `refused` or `failed` for a Promotion) | Background Promotion toast; sent on `GET /spaces/{space_id}/events` only for work that finishes while the stream is open |
| `error` | `code`, `message` | A failure mid-stream |
| `done` | `message_id`, `trace_id`, `content` (the stored answer, which can differ from the streamed text if the backend had to label a paragraph) | End of the run; enables the 👍/👎 and the trace link |

The stream ends after `done`, `error`, or an `interrupt`. After an interrupt the client answers with resume and opens a new stream from the resume response.

## 4. Pauses and resume

A pause is a LangGraph interrupt saved to the checkpointer. The client learns about it from an `interrupt` event, or from `GET /threads/{thread_id}` if it reconnects later. It answers with:

```
POST /threads/{thread_id}/resume
{ "interrupt_id": "...", "decision": { ... } }
```

The route answers every kind of pause and looks at the thread's kind: a chat thread continues the paused question; an ingestion thread takes the Topic review. A `conflict` decision is one word (`keep_notes`, `accept_other`, `unsure`); anything else returns `422 invalid_decision`. The pause belongs to the thread's latest question, so asking something new abandons it.

The response is an event stream that continues the run, except for `topic_review`: indexing is a background job, so that answer returns `202` with the document and the Student follows its `status`. Resuming an interrupt that was already answered or no longer exists returns `409 nothing_to_resume`.

| `kind` | Payload shown to the Student | `decision` |
|---|---|---|
| `conflict` | The Topic; the Notes passage and the other passage (Library, Learned Material or Tutor Knowledge), each with its Citation | `keep_notes`, `accept_other` or `unsure` |
| `dispute` | The question, the Student's answer, the Source passage, the automatic score and confidence | `correct`, `incorrect` or `unsure` (not right, so the Topic is reviewed) |
| `flashcard_review` | The ids of the drafts waiting (`card_ids`); the cards and their Source passages come from `GET /spaces/{id}/flashcards/drafts` | A list with an entry for any of the waiting cards: `{id, action}` with `action` `approve`, `reject` or `edit` (with `front` and `back`; an edit approves the card). Cards without an entry stay waiting and the run pauses again. Returns `{approved, rejected, remaining, style}`; `style` is a card style the edits showed, waiting for Approval. `422 invalid_flashcard_review` for a card that is not waiting or an edit without a front and a back |
| `topic_review` | `document_id`, `proposed` (each with `id`, `name` and `existing_id`, set when the Space already has a Topic of that name) and `existing` (the Space's Topics) | A list with one entry per Topic: `{id, action}` where `action` is `approve`, `rename` (with `name`), `merge` (with `into`: the id of another proposed Topic or of an existing one) or `remove`. A Topic with no entry is approved. A review that makes no sense returns `422 invalid_topic_review` and the run stays paused |

Deleting Notes or a Study Space, approving Learned Material and approving a Profile change are plain requests with a frontend confirmation, not interrupts.

## 5. Behaviour the API guarantees

- **Isolation:** no response contains data from a Study Space other than the one in the path. A resource id from another Space returns `404`.
- **Citations:** every assistant message either carries Citations for its Notes, Library and Learned Material statements, or labels those statements as Tutor Knowledge. The backend rejects its own answer and retries if neither holds.
- **Assessments:** questions, answer keys and drafted Flashcards come only from Notes, Subject Library and approved Learned Material.
- **Guardrails:** a message the guardrail blocks returns `429 guardrail_blocked`; a message the guardrail could not check (the model was unreachable or its reply unusable, after a retry) returns `503 guardrail_unavailable` and is not sent to the Tutor; an off-topic message gets a normal friendly assistant reply, not an error.
- **Limits:** uploads over 20 MB return `413`; over 200 pages return `422 too_many_pages`. A run stops after eight agent steps or three identical tool calls and ends with `error: step_limit_reached`.
- **Tool toggles:** a disabled tool is not offered to the agent and the prompt does not mention it. The Tutor has no endpoint that runs a tool directly, so `409 tool_disabled` is not used.
- **Temperature:** a model that does not list `temperature` as a supported parameter (GPT and Claude at the time of writing) is not sent one, and the Developer screen switches the slider off for it.
- **Cost:** an answer's `cost_usd` is its tokens times the model's OpenRouter list price, and is null when the price is unknown. The `cost` event and `GET /threads/{id}/messages` carry it.
- **Background work:** Promotion never blocks a response. It is reported afterwards through `job` events and is visible in Learned Material.
- **Daily limit (ADR 0006):** every Model call checks the Student's spend since midnight UTC against their Daily limit, and the whole app's against `GLOBAL_DAILY_LIMIT_USD`, before it starts. A request that cannot go on returns `429 daily_limit_reached` ("Daily limit reached, resets at midnight UTC."); in a chat stream the same code arrives as an `error` event; an upload's indexing marks the document failed with that message. One call can overshoot the limit by its own cost.
- **Conversation summary (#74):** a chat is never summarised on its own. `GET /threads/{id}/context` returns `{model, window_tokens, used_tokens, threshold_tokens, summarised, compactable}` (the history is estimated at four characters to a token); past `COMPACTION_THRESHOLD` (0.6) of the Tutor model's context window the chat asks the Student. `POST /threads/{id}/compact` (from the notice, the `/compact` command or the chat menu) has the background model summarise every message but the last `COMPACTION_KEEP_MESSAGES` (6) and keeps the summary with the thread; `409 nothing_to_compact` when there is nothing older, `502 upstream_unavailable` when the summary cannot be written (the chat is unchanged). The Tutor is then sent the summary (marked as memory, never a source) and the messages after it. The summary call is a Model call with the purpose `summary`.
- **Upstream failures:** Every model call (chat and embeddings) times out after `MODEL_TIMEOUT_SECONDS` (60) and is retried up to `MODEL_MAX_RETRIES` (2) times with backoff on a 429 or 5xx (the ledger records it as `retried`, or `failed` when it gives up); there is no automatic fallback to another model. A chat turn that still fails ends with an `error` event, "Jimmy couldn't answer. Try again in a moment.". OpenRouter, Tavily, Wikipedia or LangSmith failing returns `502 upstream_unavailable` where the request cannot proceed. A failed search tool inside an agent run does not fail the whole run; the agent is told the tool failed and carries on.

## 6. Open items

- Whether profile creation needs any validation beyond a unique display name.
- Whether the event stream for a Space should be one long-lived connection or opened per page.
- Cancellation semantics for a run paused at an interrupt: discard the checkpoint, or keep it so the Student can resume later.
