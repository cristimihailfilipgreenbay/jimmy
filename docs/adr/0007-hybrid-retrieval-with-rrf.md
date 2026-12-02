# Retrieval combines vector and full-text search with rank fusion

Vector search alone can miss an exact term such as a textbook keyword. In the evaluation (2026-11-17), q09 ("What is chemiosmosis?") scored 0% context precision and 0% recall. PDF chunks also carry no section title, because sections come only from Markdown `#` headings.

Decision:

- `chunks` gets a Postgres full-text column and a GIN index (a hand-written migration). The single retrieval function runs the vector query and the full-text query, both filtered by `space_id`, and merges the two ranked lists with Reciprocal Rank Fusion. ADR 0001 is unchanged: there is still exactly one function that queries chunks, and it still requires `space_id`.
- PDFs and the Subject Library chapters are parsed with PyMuPDF4LLM so chapter headings survive as `#` headings, which the existing chunker uses for the section in a Citation. The Library is re-seeded; existing Notes chunks keep no section until the Student uploads them again.
- The evaluation is re-run and the q09 before and after are recorded in `eval/report.md`.

Considered: a re-ranker model (extra cost per query); keyword search alone (loses paraphrased questions).

Consequences: a migration and a Library re-seed. Full-text uses one language configuration, so non-English Notes match keywords less well than vectors do, and RRF still falls back on the vector list.

## Result (2026-12-02)

Built as decided, with two details found while measuring:

- The full-text query takes the question's content words with AND (`websearch_to_tsquery`). OR-ing them let weak passages into the top results and dropped context precision from 82% to 74%; with AND it is back at 82% and recall is 94% (17 questions, `eval/report.md`). A multi-word question that no passage matches in full simply falls back to the vector order.
- A passage the full-text search found is kept by the relevance filter whatever its distance (`Hit.keyword`), because a rare textbook term can sit far from the question's vector.

q09 ("What is chemiosmosis?"): retrieval now returns the "Chemiosmosis" section of the chapter (pp. 220–221) first, with the heading as the Citation's section. Its Ragas score did **not** improve in the full run (precision 67% to 50%, recall 0% to 0%). The Tutor sometimes stops after the Notes search, whose weak hits it accepts, and never reads the Library passage; that is the Tutor's search order, not retrieval, and is left for later.
