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

## Web answers (2026-12-10)

Asking each web question five times (`python -m eval.web`) showed that context precision there was low and steady, not luck: q16 averaged 29% and q17 44%, over 15 answers 58% in all. In the runs traced, most of the passages counted against it were ones the Tutor was shown that were not about the question: Library passages that were merely the nearest ones (a search always returns something), and Wikipedia extracts that matched a search word (the Gaia hypothesis for "endosymbiotic theory").

- A Library search keeps passages up to `LIBRARY_MAX_DISTANCE` (0.62, Notes stay at 0.65). Every answerable golden question's best Library hit is at 0.51 or less, and every question the book does not cover is at 0.65 or more. A keyword match may sit 0.05 past the limit, no longer at any distance.
- A web extract is embedded with the question and kept up to `MAX_WEB_DISTANCE` (0.62): answers measured 0.27 to 0.59, off-topic ones 0.61 and up. If the embedding call fails, every extract is kept.

Over 15 answers: precision 58% to 74%, recall 100% to 97%, faithfulness 90% to 97%. A Library limit of 0.58 raised precision to 87% but cost recall (87 to 90%), because a passage that answers part of a question can sit just past the line (a sentence on chloroplasts' origin, inside a long section on their structure, at 0.61 to 0.64); 0.62 keeps it. Not tried: the re-ranker (off by default) on web extracts, and giving the Tutor the Study Space's Topics so it can go to the web first.

### Topics in the prompt (2026-12-10)

The limits above raised web precision to about 70% but not its spread: in some runs the Tutor still searched the Notes and the Library for a topic neither holds. It is now told what the Study Space covers (the approved Topics from the Student's Notes and the Subject Library chapter titles, `app/chat/coverage.py`) and, when Wikipedia or web search is on, to go straight there for a question that is plainly about something else. It is not told this when there is no web search to go to, and a question about the Student's own Notes or textbook is always searched there. The Tutor is also told to search Wikipedia by the name of the subject ("Endosymbiotic theory") and not by a sentence or keyword list: stuffed queries returned unrelated articles (the Gaia hypothesis), and in three of five runs the Tutor then wrote from its own knowledge and cited a page that did not say it (faithfulness 0%).

Five runs per question, 15 answers: context precision 58% (before) to 99%, spread 4 points; recall 100% to 100%; faithfulness 90% to 90%. Every web question now ends with 2 to 5 passages, nearly all of them about the question.
