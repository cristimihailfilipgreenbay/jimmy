# Retrieval combines vector and full-text search with rank fusion

Vector search alone can miss an exact term such as a textbook keyword. In the evaluation (2026-11-17), q09 ("What is chemiosmosis?") scored 0% context precision and 0% recall. PDF chunks also carry no section title, because sections come only from Markdown `#` headings.

Decision:

- `chunks` gets a Postgres full-text column and a GIN index (a hand-written migration). The single retrieval function runs the vector query and the full-text query, both filtered by `space_id`, and merges the two ranked lists with Reciprocal Rank Fusion. ADR 0001 is unchanged: there is still exactly one function that queries chunks, and it still requires `space_id`.
- PDFs and the Subject Library chapters are parsed with PyMuPDF4LLM so chapter headings survive as `#` headings, which the existing chunker uses for the section in a Citation. The Library is re-seeded; existing Notes chunks keep no section until the Student uploads them again.
- The evaluation is re-run and the q09 before and after are recorded in `eval/report.md`.

Considered: a re-ranker model (extra cost per query); keyword search alone (loses paraphrased questions).

Consequences: a migration and a Library re-seed. Full-text uses one language configuration, so non-English Notes match keywords less well than vectors do, and RRF still falls back on the vector list.
