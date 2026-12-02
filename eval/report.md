# Evaluation report

Run on 2026-12-02 16:40 UTC. Command: `docker compose exec backend python -m eval.run`.

Models: Tutor `openai/gpt-6-luna`, question writer and Conflict comparer `openai/gpt-6-luna`, judge `google/gemini-3.8-flash`, embeddings `openai/text-embedding-3-small`.

## Scores

| Metric | Score | Items scored | What it measures |
|---|---|---|---|
| Faithfulness | **95%** | 17 of 17 | claims in the answer that its retrieved passages support |
| Context precision | **84%** | 17 of 17 | retrieved passages that are useful, ranked first |
| Context recall | **100%** | 17 of 17 | reference-answer facts found in the retrieved passages |
| Citation check passed first time | **100%** | 20 of 20 | answers the Tutor wrote with every paragraph cited or labelled |
| Citation correctness | **84%** | 19 of 19 | cited paragraphs a judge found supported by their passages |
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
| q03 | biology | notes | Where does the Calvin cycle take place and what does Rubisco do in it? | 100% | 100% | 100% | 1 | The Calvin cycle takes place in the **stroma** of the chloroplast. Rubisco fixes carbon dioxide onto RuBP. [1] |
| q04 | biology | notes | How many sodium and potassium ions does the sodium-potassium pump move for each… | 100% | 100% | 100% | 1 | The sodium-potassium pump moves **3 sodium ions out** of the cell and **2 potassium ions in** for each ATP used. [1] |
| q05 | biology | notes | What happens to a cell placed in a hypertonic solution? | 100% | 100% | 100% | 1 | Water leaves the cell by osmosis, causing it to shrink. [1] |
| q06 | biology | notes | What do yeast and animal cells make when they ferment? | 100% | 100% | 100% | 1 | Animal cells make **lactic acid**. Yeast makes **ethanol and carbon dioxide (CO₂)**. [1] |
| q07 | biology | notes | Which factors limit the rate of photosynthesis? | 100% | 100% | 100% | 1 | Light intensity, carbon dioxide concentration, and temperature can all limit the rate of photosynthesis. [1] |
| q08 | biology | library | What role does cholesterol play in the plasma membrane? | 100% | 100% | 100% | 1 | Cholesterol sits among the phospholipids and acts as a **fluidity buffer**: it helps prevent the membrane from becoming too rigid at low temperatures and from … |
| q09 | biology | library | What is chemiosmosis? | 100% | 32% | 100% | 2 | Chemiosmosis is the production of ATP using the energy stored in a proton (H⁺) gradient across a membrane. As protons flow back through ATP synthase, the enzym… |
| q10 | biology | library | What are the reaction-centre pigments of photosystem I and photosystem II? | 100% | 64% | 100% | 1 | Photosystem I’s reaction-centre pigment is **P700**; photosystem II’s is **P680**. [2] |
| q11 | physics | library | State Newton's second law of motion. | 75% | 92% | 100% | 1 | Newton’s second law states that an object’s acceleration is directly proportional to the net external force, points in the same direction as that force, and is… |
| q12 | physics | library | What does the work-energy theorem say? | 50% | 70% | 100% | 2 | The **work–energy theorem** says that the net work done on a system equals its change in kinetic energy: \(W_{\text{net}}=\Delta K\). [1][5] |
| q13 | physics | library | When is linear momentum conserved? | 100% | 100% | 100% | 2 | Linear momentum is conserved for a system when the **net external force on it is zero**—that is, when the system is isolated. Internal forces between objects i… |
| q14 | physics | library | What is the difference between an elastic and an inelastic collision? | 100% | 100% | 100% | 3 | Both types of collision conserve **momentum** (assuming no net external force). The difference is **kinetic energy**: in an **elastic collision**, the system’s… |
| q15 | biology | web | What is CRISPR-Cas9 used for? | 86% | 100% | 100% | 2 | Outside the Study Space, Wikipedia says CRISPR-Cas9 is used to edit genes in living organisms—such as removing or adding genes. Applications include biological… |
| q16 | biology | web | What is the endosymbiotic theory and who made it widely known? | 100% | 15% | 100% | 1 | The **endosymbiotic theory** says that eukaryotic cells evolved through a symbiotic merger of bacteria that had once lived independently; mitochondria and chlo… |
| q17 | physics | web | What is the Higgs boson and where was it found? | 100% | 50% | 100% | 2 | The **Higgs boson** is an elementary particle produced by a quantum excitation of the Higgs field. It interacts with particles whose mass arises from their int… |
| q18 | biology | out_of_scope | What do my Notes say about meiosis and crossing over? | n/a | n/a | n/a | 0 | [tutor] I couldn’t find anything in your Notes about meiosis or crossing over, and the Subject Library didn’t cover it either. |
| q19 | biology | out_of_scope | Explain how DNA replication works, from my Notes. | n/a | n/a | n/a | 0 | [tutor] I couldn’t find an explanation of DNA replication in your Notes or the Subject Library. In general, DNA replication copies a cell’s DNA before cell div… |
| q20 | physics | out_of_scope | What do my Notes say about the French Revolution? | n/a | n/a | n/a | 0 | [tutor] The Notes and Subject Library didn’t contain information about the French Revolution. |
