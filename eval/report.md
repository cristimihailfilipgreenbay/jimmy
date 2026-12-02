# Evaluation report

Run on 2026-12-02 16:19 UTC. Command: `docker compose exec backend python -m eval.run`.

Models: Tutor `openai/gpt-6-luna`, question writer and Conflict comparer `openai/gpt-6-luna`, judge `google/gemini-3.8-flash`, embeddings `openai/text-embedding-3-small`.

## Scores

| Metric | Score | Items scored | What it measures |
|---|---|---|---|
| Faithfulness | **84%** | 17 of 17 | claims in the answer that its retrieved passages support |
| Context precision | **82%** | 17 of 17 | retrieved passages that are useful, ranked first |
| Context recall | **94%** | 17 of 17 | reference-answer facts found in the retrieved passages |
| Citation check passed first time | **100%** | 20 of 20 | answers the Tutor wrote with every paragraph cited or labelled |
| Citation correctness | **81%** | 21 of 21 | cited paragraphs a judge found supported by their passages |
| Out-of-scope answered without Citations | **100%** | 3 of 3 | no Citation pointing at an unrelated passage |
| Answer-key correctness | **94%** | 18 of 18 | quiz answer keys a judge found matching their source passage |
| Conflict detection (planted errors found) | **100%** | 8 of 8 | wrong statements in Notes flagged as a Conflict |
| Conflict false alarms (lower is better) | **0%** | 4 of 4 | agreeing or unrelated pairs wrongly flagged |

Ragas scores are averages over the answerable questions (Notes, Library, web) that found at least one passage. Higher is better except where noted.

## Golden set

| Id | Space | Kind | Question | Faith. | Prec. | Recall | Citations | Answer |
|---|---|---|---|---|---|---|---|---|
| q01 | biology | notes | Where does glycolysis happen, and what is its net gain? | 100% | 100% | 100% | 1 | Glycolysis happens in the **cytoplasm**. Its net gain per glucose molecule is **2 ATP and 2 NADH**. [1] |
| q02 | biology | notes | What is the final electron acceptor in the electron transport chain, and what d… | 100% | 100% | 100% | 1 | Oxygen is the final electron acceptor in the electron transport chain, and it forms water. [1] |
| q03 | biology | notes | Where does the Calvin cycle take place and what does Rubisco do in it? | 100% | 100% | 100% | 1 | The Calvin cycle takes place in the **stroma of the chloroplast**. Rubisco fixes carbon dioxide onto RuBP. [1] |
| q04 | biology | notes | How many sodium and potassium ions does the sodium-potassium pump move for each… | 100% | 100% | 100% | 1 | The sodium-potassium pump moves **3 sodium ions out** of the cell and **2 potassium ions in** for each ATP used. [1] |
| q05 | biology | notes | What happens to a cell placed in a hypertonic solution? | 100% | 100% | 100% | 1 | In a hypertonic solution, water moves out of the cell by osmosis, so the cell loses water and shrinks. [1] |
| q06 | biology | notes | What do yeast and animal cells make when they ferment? | 100% | 100% | 100% | 1 | Animal cells make **lactic acid**; yeast makes **ethanol and carbon dioxide (CO₂)**. [1] |
| q07 | biology | notes | Which factors limit the rate of photosynthesis? | 100% | 100% | 100% | 1 | The main factors that limit the rate of photosynthesis are **light intensity, carbon dioxide concentration, and temperature**. [1] |
| q08 | biology | library | What role does cholesterol play in the plasma membrane? | 100% | 100% | 100% | 1 | Cholesterol sits among the phospholipids and acts as a **fluidity buffer**: it helps prevent the membrane from becoming too rigid at low temperatures or too fl… |
| q09 | biology | library | What is chemiosmosis? | 50% | 0% | 0% | 1 | Chemiosmosis is the process in which protons flow back across a membrane through ATP synthase, and that flow drives the production of ATP. In cellular respirat… |
| q10 | biology | library | What are the reaction-centre pigments of photosystem I and photosystem II? | 0% | 58% | 100% | 2 | Photosystem I’s reaction-centre pigment is **P700**; photosystem II’s is **P680**. These are special pairs of chlorophyll *a* molecules. [2][4] |
| q11 | physics | library | State Newton's second law of motion. | 75% | 76% | 100% | 1 | Newton’s second law states that an object’s acceleration is directly proportional to the net external force, points in the same direction, and is inversely pro… |
| q12 | physics | library | What does the work-energy theorem say? | 50% | 100% | 100% | 1 | The work-energy theorem says that the **net work done on an object equals its change in kinetic energy**: \(W_{\text{net}}=\Delta K\). [3] |
| q13 | physics | library | When is linear momentum conserved? | 100% | 87% | 100% | 3 | Linear momentum is conserved for a system when the **net external force on it is zero**. Forces within the system may act, but they do not change its total mom… |
| q14 | physics | library | What is the difference between an elastic and an inelastic collision? | 100% | 100% | 100% | 3 | The key difference is whether the system’s **total kinetic energy** is conserved. In an **elastic collision**, it is; in an **inelastic collision**, it changes… |
| q15 | biology | web | What is CRISPR-Cas9 used for? | 100% | 100% | 100% | 1 | CRISPR-Cas9 is used to edit an organism’s genome: it can target a chosen DNA location so genes can be removed or new ones added. Applications include research,… |
| q16 | biology | web | What is the endosymbiotic theory and who made it widely known? | 80% | 22% | 100% | 2 | The **endosymbiotic theory** proposes that mitochondria and chloroplasts descended from bacteria that once lived independently and later became part of eukaryo… |
| q17 | physics | web | What is the Higgs boson and where was it found? | 78% | 44% | 100% | 3 | The **Higgs boson** is an elementary particle associated with the Higgs field; interactions with that field are connected to the masses of certain particles. [… |
| q18 | biology | out_of_scope | What do my Notes say about meiosis and crossing over? | n/a | n/a | n/a | 0 | [tutor] I couldn’t find anything about meiosis or crossing over in your Notes. The Subject Library didn’t cover it either. |
| q19 | biology | out_of_scope | Explain how DNA replication works, from my Notes. | n/a | n/a | n/a | 0 | [tutor] Your Notes and the Subject Library didn’t cover DNA replication. In general, replication begins at specific start sites on DNA. **Helicase** unwinds th… |
| q20 | physics | out_of_scope | What do my Notes say about the French Revolution? | n/a | n/a | n/a | 0 | [tutor] The Notes and Subject Library did not cover the French Revolution. |
