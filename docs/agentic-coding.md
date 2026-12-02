# Agentic coding

How Jimmy is built with a coding agent (Claude Code), and how its output is checked.

## Instructions the agent reads

- **`AGENTS.md`** is the one short file every agent reads first: the invariants that must not be broken (Study Space isolation, Learned Material, one place that resolves the Student, migration rules), the feature-based layout, the commands, the testing rule and the issue workflow. `CLAUDE.md` only points to it, so there is a single source.
- **`docs/`** holds the detail (architecture, domain, API, database, spec, design, ADRs) and the agent is told to read the relevant one before it implements. Long history lives in `docs/build-status.md`, not in the instruction file.
- **`docs/GLOSSARY.md`** fixes the vocabulary, so code, docs and UI use the same names (Study Space, Student, Notes, Finding).
- The **design prototype** is the source for every screen: the agent reads its markup instead of improvising from component-library defaults.

## How a change is planned and built

1. **Grill the plan first.** Before a round of work, the `grilling` and `domain-modeling` skills interview the plan one decision at a time against the glossary and the code, and the answers are written straight into ADRs, the glossary and the spec (for example ADRs 0004 to 0008). Facts that can be looked up (what the code does, what a provider costs) are looked up by the agent or a research sub-agent, not asked of the person.
2. **One issue is one vertical slice.** Each GitHub issue has a "Done when" line and names the issues it needs, so the agent never builds on something that is not there yet.
3. **Small commits, one concern each,** with the issue number in the subject, so the history can be reviewed commit by commit.
4. **The person merges.** The agent opens the PR (body template from the `pr` skill: a summary view, before and after evidence, and the danger of merging) and never merges it.

## How generated code is verified

- **Unit tests on the seams** that matter, with a fake model: Weak Topic rule, Promotion gate, Citation check, cost calculation, chunking, grading and Dispute routing, the retrieval `space_id` guard.
- **Evaluation** (`eval/`): Ragas scores and custom checks on a golden set, run against the real models. A change to retrieval, prompts or models is judged by this report (see issue 76 for the regression gate).
- **Code review** with the `code-review` skill before a PR is opened, against the repo's own standards and the issue's spec.
- **Static checks in CI** on every PR: Ruff, Pyright, oxlint and the frontend build, plus a contract check that fails when a Zod schema stops matching the backend's OpenAPI types.
- **Running the app.** UI changes are checked in the running app, against the prototype, not only by type-checking.

## Limits

- The instructions file keeps invariants, not a description of the code: code structure is read from the code, so the file cannot go stale.
- A model's confident summary of its own work is not evidence. A fix counts when a test or an eval run shows it.
