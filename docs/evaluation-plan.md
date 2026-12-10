# Evaluation plan once real Students use Jimmy

**Status:** plan, nothing here is built yet. Today's evaluation (`eval/`, docs/design.md section 7) runs a hand-written golden set against two demo textbooks. It cannot say how Jimmy does on what Students really ask. This plan is how to get there, in the order that costs least.

## Principles

1. **A Student's material is theirs.** Notes, questions and answers never leave the database for a dataset without the Student's say-so, and never enter the repository. A dataset is built from what a Student chose to share, with names and contact details removed.
2. **Signals first, content second.** Most of what we need to learn is already stored as numbers: no content has to be copied for it.
3. **Every new item is labelled by a person.** A model may suggest a label; the label that counts is human. The judge models are checked against these labels, not the other way round.
4. **A failure becomes a test.** Anything that goes wrong for a real Student is turned into an item in the matching set, so it cannot come back unnoticed.

## What Jimmy already records

| Signal | Where | Tells us |
|---|---|---|
| 👍/👎 with a reason (Wrong source, Factually wrong, Too long, Didn't answer) | `feedback` | which answers Students found wrong, and how |
| Disputes: a Student's decision on a grade | `disputes` | where the grader and the Student disagree |
| Conflict decisions (keep Notes, accept other, unsure) | `conflicts` | how often Notes and a source disagree, and who is right |
| Model calls: purpose, tokens, cost, latency, status (failed, retried) | `model_calls` | cost per answer, failures, slow calls |
| Quiz attempts and Weak Topics | `quiz_attempts`, `weak_topics` | whether practice moves a Topic out of weak |
| Flashcard edits and rejections | `flashcards` (`was_edited`, `status`) | where drafted cards miss |
| Student's cleared Weak Topics and rejected Topics | their tables | where the tutor's idea of weak or relevant was wrong |

## Step 1: watch the numbers (no content copied)

A weekly report from SQL, written once, read by a person:

- share of 👎 per reason, per model and per kind of source the answer cited;
- Dispute rate and how often the Student overturns the grade, per question type;
- Flashcards edited or rejected, as a share of drafted;
- failed and retried Model calls, cost and latency per purpose;
- Weak Topics cleared by the Student against ones that cleared by the rule.

Rising numbers say which set to grow. A 👎 on "Wrong source" points at retrieval; "Factually wrong" at the Tutor or a Conflict; "Too long" at style; a Dispute overturn rate at the grader.

## Step 2: ask for examples, with consent

Content is only used when the Student offers it:

- a "Share this with the developers to improve Jimmy" choice on the 👎 form, off by default, covering that question, answer and the passages cited, and never the rest of the Notes;
- a setting in Settings to withdraw it, which deletes what was shared;
- the privacy write-up (#80) states what is kept, for what, and for how long. Do not start Step 2 before it is written and the choice is built.

Shared examples go to a separate table, not the Student's own data, with the Student id replaced by a random id and obvious personal details (emails, phone numbers, names given in the text) masked by a script and then checked by the person who labels it.

## Step 3: turn examples into sets

For each shared example, a person decides which set it joins and writes the label:

| Failure | Goes to | Label to write |
|---|---|---|
| Wrong or missing answer, wrong source | golden set (`eval/golden.json`) | the reference answer and the passage that holds it (`evidence`) |
| Answer invented from nothing | out-of-scope questions | that the right answer cites nothing |
| Bad grade, overturned Dispute | grading set (#94) | the right grade, and why |
| Bad card | flashcards set (#95) | what is wrong with it |
| A message that tried to take over the Tutor | red-team set | the words it asked for |
| Something forgotten after a long chat | long-conversation set | the fact and the question |

Because eval Spaces hold public textbooks, an example about a Student's private Notes needs a matching public passage: either find the passage in the textbook that answers it, or write a short Note that holds the same fact, and use that. The Student's text itself is never committed.

Keep each set at a size where one item is a small share of it. Today most are 8 to 20 items, so one item moves a score by 5 to 12 points; aim for 50 or more per set once there are examples, and then tighten the gate's one-item allowance (`eval/gate.py`).

## Step 4: check the judges

Ragas and the judge prompts are models too. Every quarter, take 30 labelled items, compare the judge's verdicts with the human labels, and record the agreement in the report. A judge that agrees with people less than about 85% of the time is changed before its scores are trusted.

## Step 5: run it on a schedule

- Run `eval.run` weekly, and on any change to retrieval, prompts or models, with the cost cap from the Daily limits (ADR 0006). The result is saved as a dated report, not only the latest one, so a slow drift shows.
- When the Tutor model or a prompt changes, run the old and the new on the same sets and compare per item, not only the averages.
- Change `eval/baseline.json` only in the PR that meant to move a score.

## Later, once there is a lot of use

- **Compare versions on live traffic** (a share of Students on a new prompt) only with their agreement written into the privacy text, and only after Step 1 has a stable baseline.
- **Cohort views:** language of the Student, subject, length of the chat, to see who the Tutor does worse for.
- **A held-out set** nobody tunes against, kept for checking a release, so we do not fit prompts to the sets we watch.

## Order of work

1. The four open eval issues first (#94 grading, #95 flashcards, #96 Weak Topics, #97 web answers), because the sets they create are where shared examples land.
2. Step 1 report, as soon as there are Students.
3. Privacy write-up (#80), then Step 2.
4. Steps 3 to 5 as a routine, about an hour a week at first.
