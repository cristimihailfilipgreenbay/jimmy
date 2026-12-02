# Retrieval combines vector and full-text search with rank fusion

Vector search alone can miss an exact term such as a textbook keyword. In the evaluation (2026-11-17), q09 ("What is chemiosmosis?") scored 0% context precision and 0% recall. PDF chunks also carry no section title, because sections come only from Markdown `#` headings.

Decision:

- `chunks` gets a Postgres full-text column and a GIN index (a hand-written migration). The single retrieval function runs the vector query and the full-text query, both filtered by `space_id`, and merges the two ranked lists with Reciprocal Rank Fusion. ADR 0001 is unchanged: there is still exactly one function that queries chunks, and it still requires `space_id`.
- PDFs and the Subject Library chapters are parsed with PyMuPDF4LLM so chapter headings survive as `#` headings, which the existing chunker uses for the section in a Citation. The Library is re-seeded; existing Notes chunks keep no section until the Student uploads them again.
- The evaluation is re-run and the q09 before and after are recorded in `eval/report.md`.

Considered: a re-ranker model (extra cost per query; built later as an option, see Result); keyword search alone (loses paraphrased questions).

Consequences: a migration and a Library re-seed. Full-text uses one language configuration, so non-English Notes match keywords less well than vectors do, and RRF still falls back on the vector list.

## Result (2026-12-02)

Built as decided, plus three changes found while measuring. Scores are Ragas over the 17 answerable golden questions (`eval/report.md`); one run each, and runs differ by a few points on their own.

| | Before | Hybrid + PDF headings | + section in the embedded and indexed text, Library prompt | + re-ranker (optional) |
|---|---|---|---|---|
| Faithfulness | 81% | 84% | **95%** | 90% |
| Context precision | 82% | 82% | 84% | **90%** |
| Context recall | 94% | 94% | **100%** | 97% |
| q09 faithfulness / precision / recall | 100 / 67 / 0 | 50 / 50 / 0 | 100 / 32 / 100 | 100 / 50 / 100 |

- The full-text query takes the question's content words with AND (`websearch_to_tsquery`). OR-ing them let weak passages into the top results and dropped precision to 74%.
- A passage the full-text search found is kept by the relevance filter whatever its distance (`Hit.keyword`), because a rare textbook term can sit far from the question's vector.
- Each chunk is embedded and indexed with its section title in front (`ChunkDraft.embedding_text`, `tsv` over `section || text`). A passage about chemiosmosis is found by that word even where its own text says "the process". This was the largest gain: it is Anthropic's contextual retrieval idea, with the heading we already have instead of a model-written summary.
- The Tutor prompt now says a Notes passage answers only if it states the answer, so a passage that merely mentions the topic no longer ends the search before the Library. q09's recall went from 0% to 100%.
- A re-ranker (`RERANK_MODEL`, for example `cohere/rerank-4-pro` through OpenRouter, about $0.002 per search, a `rerank` row in the ledger) scores each passage found against the question and drops those under `RERANK_MIN_SCORE`. It raised precision (84% to 90%) but not the other scores, which is within the noise, and it adds a cost to every search, so it is **off by default**. It is worth turning on if precision matters more than cost. The workspace's OpenRouter guardrails must allow the model: `cohere/rerank-v3.5` was blocked here, the 4 models were not.

Not fixed: precision on the web questions (q16, q17) is low because the Tutor also searches Notes and the Library for a topic neither has, and those passages count against it.
