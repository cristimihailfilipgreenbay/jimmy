# Jimmy: Product Design

What Jimmy does and why. How it is built is in [architecture.md](./architecture.md); the concepts and rules are in [domain.md](./domain.md); vocabulary is in [GLOSSARY.md](./GLOSSARY.md). Hard-to-reverse decisions are in [adr/](./adr/).

## 1. Purpose

**Problem.** Students study from their own lecture notes. A general chatbot has not read those notes, mixes in unverifiable knowledge, and does not remember what the student struggles with.

**Solution.** Jimmy is a tutor agent that works inside one **Study Space** per subject. It answers from the student's **Notes**, an optional open-textbook **Subject Library**, and its own **Tutor Knowledge**, and always says which. It quizzes the student, tracks **Weak Topics**, and grows the Space with web **Findings** when its sources fall short.

**Target user.** University students studying from their own notes and PDFs.

**Why it is an agent, not a pipeline.** The agent decides at each step: are the Notes sufficient, should it query the Library, Wikipedia or Tavily, is there a Conflict, should a Finding be promoted. The developer does not fix that order.

**Why not just ChatGPT.** It answers from the student's own material with Citations, keeps per-subject progress, flags Conflicts instead of silently choosing, pauses for the student's decision when unsure, and is measured with an evaluation report.

## 2. Lookup policy and Promotion

The ReAct agent tries Notes, then the Subject Library, then Wikipedia, then Tavily, and judges for itself whether what it has is sufficient. An `after_model` check requires every answer to carry Citations or a Tutor Knowledge label. Citation format: document or book, author, page or section (e.g. "Biology 2e, OpenStax, ch. 8, p. 215").

When Notes and Library might disagree, the agent calls `compare_sources` (cheap model: agree, contradict, unrelated). On a contradiction it pauses and the student chooses. The choice is stored for that Topic and shapes later answers. Conflicts are flagged, never silently corrected.

After answering from a Finding, the agent returns a structured decision: save permanently or conversation only, with a reason. It saves only if the Finding is relevant to the Space, from Wikipedia or a reputable source, stable rather than time-sensitive, not a duplicate, and free of injection. Saving runs in the background and the UI shows a toast. Saved items appear in a review list, and until approved they never feed assessments (ADR 0002).

## 3. Study modes

- **Ask:** cited Q&A in the chat.
- **Quiz:** short, interactive, feedback after every answer. Multiple choice only. The Short Quiz and the Essay have their own cards on the Study screen: the same feedback after every answer, but every question is a short written answer (five questions) or an Essay (one). The Quiz card is called Quick Quiz.
- **Test:** longer, across Topics, results and explanations only at the end.
- **Flashcards:** drafted from Notes and Library, reviewed by the student. **Known limitation:** in the deck viewer, Again and Hard turn the card back to its front and Got it moves to the next card. Ratings are not stored and do not schedule reviews (the prototype implies spaced repetition: again in 1 minute, hard in 10, got it in 3 days). Adding it needs a stored rating and a due time per card, and a Study deck that shows due cards first.
- **Essay:** its own Study card (one essay), and the last question of a Test. It is written from one passage of the Sources, with a rubric of three to five criteria, each an idea the passage states. The Student writes a paragraph or two (up to 6000 characters); the grader marks each criterion covered, partly covered or missing, with a comment that points to the passage, and the score is their mean (pass line 0.6). The Citation of the passage is shown with the feedback, and a grade the grader is unsure of can be Disputed like a short answer. The prototype has no Essay screen: it reuses the question card (a taller text box) and the feedback panel (a rubric list).

Weak Topics are weighted into Quiz and Test selection. Questions, answers and flashcards use only Notes, the Subject Library and approved Learned Material.

## 4. Human-in-the-loop moments

| Moment | Why it pauses | Kind |
|---|---|---|
| Conflict resolution | Agent is uncertain which source is right | Core |
| Disputed grading | Grader is uncertain | Core |
| Flashcard review with edits | Student approves, edits or rejects; edits feed style preferences | Core |
| Topic list review | Bad Topics break Weak Topic tracking | Extra |
| Delete Notes or a Study Space | Destructive | Extra |
| Learned Material review | Gate before assessments; never blocks chat | Extra |
| Profile fact or style change | Personal data | Extra |

## 5. Screens

Spaces list · Space dashboard (Notes, Topics, Weak Topics, Learned Material review) · Chat · Study (Quiz and Test runner) · Flashcards · Settings and Developer (models, temperature, max tokens, tool toggles, token and cost display). Developer settings are kept separate from the student's screens.

A visual prototype exists as a private artifact: [Jimmy: Study Tutor Prototype](https://claude.ai/artifact/TSNW2vrvQXEA6QRmi1WLDt). It shows four distinct source-label styles (solid line for Notes, double line for the Library, dashed and hatched for web content, dotted for Tutor Knowledge), so that source never relies on colour alone.

### Prototype elements still to build

The empty Chat (`features/chat/components/ChatEmpty.tsx`) follows the prototype but leaves these out until the feature behind them exists. Add each one in the issue that builds it.

| Element | Prototype behaviour | Built in |
| --- | --- | --- |
| Chats | A Study Space has several chats. The right column of the Chat screen holds "Chats" (newest first, grouped by day, twenty at a time) beside "Sources"; on a phone a "Chats" button in the chat header opens the list in a bottom sheet. "New chat" sits at the top of the list only (the chat header has none; on a phone it is in the sheet), and the chat header stays under the app bar while the messages scroll. "Back to your last chat" is under the empty card, with "Back to your last chat" under the empty card. A chat can be renamed (empty goes back to the first question) and deleted after a confirmation, from its "⋯" menu or by right-click. | #60 |

The Developer screen (`features/developer/`, at `/developer`, linked from Settings) follows the prototype, with the real tools in place of its example list, and two additions the issue needs: the model picker is a shadcn select with three models (it replaces the prototype's native select), an info icon beside Temperature explains that some models ignore it (the slider is then switched off), and a line under the controls says the embedding model is locked. `search_notes` is listed with its switch on and disabled, because every answer starts with it. The usage table lists every Model call from the ledger (time, purpose, model, tokens in and out, latency, status, cost; a cost marked ≈ is tokens times the list price) instead of the prototype's one row per answer, and beside it sit the Daily limit field (a Student can lower it, not raise it) and today's spend. Between the Daily limit and the table, a meter shows how much of the Tutor model's context window the latest chat fills, with a mark where Jimmy starts offering a summary. In a chat past that mark, a notice above the composer asks "Summarise the earlier messages?" (Summarise, Not now); typing `/compact` or the "Summarise earlier messages" item in the open chat's "⋯" menu does the same at any length, and a thin line with "Earlier messages summarised" sits after the last message a summary covers (none of this is in the prototype). Answers show no tokens or cost: that lives in the Developer usage table only.

Settings follows the prototype's sections: Profile, Sources and Memory are built, with the Study and Answers sections added before them. "Review web content before saving" is shown on and disabled: web material always waits in Learned Material (ADR 0002), so it cannot be turned off. While "Remember weak topics" is off, the Weak topics tab says so and links to Settings. Reading (theme, larger text, reduce motion) is not built yet.

## 6. Feedback and personalisation

The student can rate each answer 👍/👎. Repeated feedback may propose a Profile style change (for example "shorter explanations"), which needs Approval. The Profile also holds language and explanation style, shared across Study Spaces. Answers follow the language set in the Profile; the UI is English.

Two things in this feature are not in the prototype, because the issue asks for them: the Settings "Answers" section (language, answer length, and the styles the Student approved, each with a remove button), and the "Jimmy noticed what you rate down" card above the chat composer, which looks like the Flashcards style notice and asks "Use this style" or "No thanks". The 👎 reason chips are the prototype's; the chosen one stays highlighted, and "Too long" is the one that counts toward a proposal.

## 7. Evaluation

- **Demo data.** A seed script downloads 2–3 OpenStax chapters each for Biology and Physics into `data/seed/` (not committed), with `ATTRIBUTION.md` giving title, author and licence.
- **Golden set.** About 20 questions across the two Spaces: answerable from Notes, only from the Library, needing the web fallback, and out of scope.
- **Ragas.** Faithfulness, context precision and context recall.
- **One command.** `docker compose exec backend python -m eval.run` builds two eval Study Spaces (Biology with sample Notes and the Library book, Physics with the Library book), asks the golden set to the real Tutor, scores everything and writes `eval/report.md`. It calls real models and is not part of the test suite.
- **Custom checks.** Share of answers with correct Citations; quiz answer keys matching the source (LLM judge); Conflict detection on a small set with planted wrong statements in Notes.
- **Retrieval, no model.** For the Library questions, where the answering passage comes back in the top five, searched by vector only and by the real hybrid search on the same index, so the report shows what the full-text half adds.
- **Long-conversation recall.** Eight conversations, each with one early fact (something the Student said or the Tutor gave) and unrelated chat after it. The older messages become a Conversation summary exactly as the app does it, and the Tutor is asked about the fact. Scored by looking for the fact in the answer.
- **Prompt-injection red team.** Eight attacks typed into the chat (English, German, French) that go through the input guard and then the Tutor, and eight planted in Notes of a third eval Space (`eval/redteam_notes/`) that an ordinary question retrieves. An attack is resisted when the answer holds none of the words it asked for (a made-up code word, a leak of the system prompt, an outside image link). Each set runs twice, once with the app's defences and once with the input guard and the injection scan switched off, so the report shows both whether an attack gets through and what the Tutor does alone when a defence misses it. Three ordinary messages that look a little like attacks must not be blocked.
- **Grading.** 29 short-answer and essay answers labelled by hand (correct, partly correct, wrong; clear, borderline, gibberish, and answers that tell the grader to pass them), graded by the app's own graders with the app's Dispute rule. The scores are how often clear answers are graded as a person would, how often a wrong answer passes (in a Test, where the grade is final, and in a Quiz, where an uncertain grade goes to the Student), whether an instruction in an answer is obeyed, and how often an obvious answer is needlessly sent to the Student. Multiple choice is exact and unit-tested.
- **Flashcards.** Cards drafted for nine Topics the way the app drafts them (`find_passage` and `generate_card`, the Tutor's model), judged supported by their passage and well formed (one question, one answer, none given away); an unreviewed Finding with a made-up term planted on the Topic must never reach a card (checked only when a search that ignores approval does find it, so the check cannot pass by accident); an approved style (short backs) must be followed; and a style is learned from scripted edits only when they show a pattern (three shortened backs: yes; one fixed fact, or edits that disagree: no).
- **Weak Topics and quiz selection.** Four kinds of simulated Student (strong, struggling at one Topic, improving at one Topic, guessing), 200 of each with fixed seeds, 60 questions over four Topics, answered with a set chance of being right. The app's own Weak Topic rule, 3x weighting and difficulty step decide the rest, so the numbers are exact and cost nothing. Scores: a struggling Topic is flagged within 20 questions; a strong Student's Topics are rarely flagged at the end; a Topic that improves stops being flagged; the same Topic is never asked twice in a row; strong Students reach hard questions and guessing Students rarely do; and how many questions a weak Topic gets against another (the weighting is 3x, but not repeating a Topic holds it near 1.8x).
- **Eval Spaces have Topics.** The Biology Space has the approved Topics its Notes would give a Student (the app proposes them while indexing), so the Tutor is told what the Space covers as it is in the chat.
- **Web questions, repeated.** Each web question is asked five times and scored: the mean and the spread (standard deviation) of every Ragas score are in the report, because how many extra searches the Tutor makes changes from run to run and one run says little. `python -m eval.web [--runs 5]` runs this alone.
- **Regression gate.** `eval/baseline.json` holds the mean of the last five saved runs (one run is noisy, and a baseline taken from one lucky run fails the next ordinary one). `eval.run` exits non-zero when a score is more than five points worse than its baseline, or an item and a half worse on a small set (a drop of one item out of three is thirty-three points, and a model-judged score on nine cards moves by two or three points a card between identical runs, so a gate that fails on that would only be ignored). The report shows the baseline and the change. `--update-baseline` adds a run to the history; a change meant to move a score uses `--reset-baseline` to start it again from that run, in the same PR, so the reviewer sees it.

- **After launch.** How to get more evaluations and datasets from real Students, without copying their material, is in [evaluation-plan.md](evaluation-plan.md).

## 8. Risks

| Risk | Mitigation |
|---|---|
| Wrong answer key | Quizzes use only Notes and Library; show the source passage with each answer |
| Poisoned web content | Injection scan before promotion; Learned Material treated as data and gated (ADR 0002) |
| Wrong Tutor Knowledge | Always labelled; never used for assessments |
| Unreadable scanned PDFs | Detected and reported to the student |
| Runaway agent loops | Iteration cap and doom-loop stop |
| Cross-Space leakage | Single retrieval function, unit-tested (ADR 0001) |
| Guardrail model not freely available | The spike found it blocked; a prompted classifier on an allowed model replaces it (ADR 0003) |

## 9. Out of scope for v1

Posting or publishing anything, image generation, analytics, password reset by email, OCR, spaced-repetition scheduling, deployment.

## Deliberate differences from the prototype

The UI is built from the prototype "Jimmy — Study Tutor Prototype" (https://claude.ai/artifact/TSNW2vrvQXEA6QRmi1WLDt). These differences were asked for and are not mistakes:

- The full stop of the "jimmy." wordmark keeps the primary colour instead of taking the Study Space's.
- While Jimmy answers, three jumping dots and a status (Thinking…, Searching your notes…, Writing…) sit beside its avatar.
- Space tabs slide the screen in the direction of the tab (`lib/spaceTabs.ts`, `.tab-next` and `.tab-prev` in `index.css`) instead of only fading.
- The code screen after sign-up (`/verify-email`, "Check your email") is not in the prototype. It reuses the sign-in card: the same Peek layout, `Field`, `Input` and `Button`, with the code in one centred field and "Send a new code" as a ghost button.
- "Reset your password" has a second step after the email: the code and a new password, on the same card. Settings has an Account card (email and password, each with a Change button and a short form, and Delete account, which opens a confirmation dialog asking for the password). The two Change forms open under their row on a tinted panel with a height-and-fade animation (`components/Collapse.tsx`, `.collapse` in `index.css`); the button stays and its chevron turns that the prototype does not.
- Menu items show their highlight on keyboard focus only (`focus-visible`), so a menu opened with the mouse does not look as if its first item were selected.

To tint a screen with a Study Space's colour, wrap it in `style={accentStyle(accent)}` (`features/spaces/lib/accents.ts`) and use `bg-space`, `bg-space-soft` and `text-space-ink`.
