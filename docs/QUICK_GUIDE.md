# 1 · The whole session in one page

<div class="one" markdown="1">
**In one line:** an HR chatbot gave a confident, wrong answer. We show how to *measure* that, *fix* it, and *stop* a bad change from shipping — automatically.
</div>

[[FIG:session_map]]

**The cold open (case F01).** An employee asks: *"How do I encash my unused leave at the end of the year?"*
Bot **A** happily explains form LE-9 and the 15 December deadline. That is the **2025** rule. Encashment was **discontinued on 1 January 2026**.
The answer sounds perfect — and it is wrong. *"Would you trust this bot with your salary?"*

**What you teach, in order:**

1. **RAG** — how the bot finds text in the handbook before answering.
2. **Evaluation** — 28 labelled questions, scored the same way every time.
3. **Experiments** — configs A, B, C (and D) changed one step at a time, compared case by case.
4. **STAIR corner** — IBM's idea: use the handbook's Table of Contents to find the right section.
5. **LLMOps** — version everything, track runs, trace answers, watch cost.
6. **Release gate + CI** — an automatic PASS / FAIL / INCONCLUSIVE before anything ships.

**Three sentences to remember:**

- *"One good answer proves nothing about the next one."*
- *"Read the failures, not just the average."*
- *"If we couldn't measure it, it doesn't ship."*

# 2 · LLM + RAG in one picture

<div class="one" markdown="1">
**LLM (Large Language Model):** a model that predicts the next word (token) very well. It does not know *our* HR policies.
**RAG (Retrieval-Augmented Generation):** first *search* our documents, then ask the LLM to answer **only** from what was found, with citations.
</div>

[[FIG:rag_architecture]]

| Word | Easy meaning | Our setting |
|---|---|---|
| **Token** | a piece of a word; models read and bill per token | ≈ 820 input tokens per question in B (≈ 197 in C) |
| **Chunk** | a small piece of the handbook, so search can return just the useful part | A: 800 characters, no overlap · B/D: 400 characters, 80 overlap |
| **Overlap** | repeat the end of one chunk at the start of the next, so a sentence is not cut in half | 80 characters |
| **Embedding** | a list of numbers that captures *meaning*; similar meaning → close numbers | Gemini `gemini-embedding-001`, 768 numbers |
| **Top-k** | how many chunks we give to the LLM | A: 3 · B/D: 5 · C: 1 |
| **Prompt** | the instructions + the chunks + the question | v1 "be confident" · v2 "grounded rules" · v3 one line |

[[FIG:chunking]]

# 3 · Search methods (how the bot finds text)

<div class="one" markdown="1">
**Two families:** *lexical* search matches the **same words**; *semantic* search matches the **same meaning**. Hybrid uses both.
</div>

[[FIG:lexical_semantic]]

| Name | Full form | Easy meaning | Why use it | Tiny example |
|---|---|---|---|---|
| **TF-IDF** | Term Frequency – Inverse Document Frequency | a word scores high if it is **frequent in this chunk** but **rare in the rest** | simple, fast, explainable; config A uses it | "encash" appears only in APX-5 → APX-5 scores very high |
| **BM25** | Best Matching 25 (the "Okapi" ranking function) | TF-IDF, improved: repeating a word 10× is **not** 10× better (saturation, `k1`), and long chunks are not favoured (length normalisation, `b`) | the standard keyword search in Elasticsearch / OpenSearch | "work from home" finds HR-04 even if a long chunk says "home" many times |
| **Embeddings** (dense search) | — | turn question and chunks into vectors, rank by **cosine similarity** (angle between vectors) | finds the same idea in different words | "cash out my leave" ≈ "paying out unused leave in cash" |
| **Hybrid + RRF** | Reciprocal Rank Fusion | run BM25 **and** embeddings, then add up `1 / (60 + rank)` from each list | words and meaning cover each other's blind spots; config B uses it | ranked 1st by BM25 and 3rd by embeddings → 1/61 + 1/63 |

**Why RRF uses ranks, not scores:** BM25 scores (like 12.4) and cosine scores (like 0.71) are on different scales. Ranks (1st, 2nd, 3rd) are always comparable. The 60 is a damping constant so that one list's #1 does not dominate.

[[FIG:rrf]]

# 4 · The trap: last year's policy

<div class="one" markdown="1">
**In one line:** the handbook still contains the superseded **2025** rules (appendix APX-1 … APX-5), written in the same everyday words people use — so naive search finds them first.
</div>

| Topic | 2026 (current) | 2025 appendix (superseded) |
|---|---|---|
| Annual leave | 24 days (HR-02) | 18 days (APX-1) |
| Work from home | up to 3 days/week (HR-04) | up to 2 days/week (APX-2) |
| Notice on probation | 15 days (HR-07) | 30 days (APX-3) |
| Expense claim deadline | 45 days (HR-05) | 90 days (APX-4) |
| Leave encashment | discontinued 1 Jan 2026 (HR-10) | form LE-9 by 15 December (APX-5) |

[[FIG:trap]]

**Why A falls for it:** A shows the model only `[APX-5] text…` — no title saying "2025 (Superseded)" — and prompt v1 says *"be helpful and confident"*.
**Why B doesn't:** B shows titles (`[APX-5 | Appendix A5 — 2025 Policy (Superseded) …]`) and prompt v2 says *never apply superseded sections; correct false assumptions*. Top-5 also brings HR-10 into view.
**Lesson:** you usually cannot just delete old documents (legal retention, history questions). **Mark them, show titles, add rules, and test with trap cases.**

# 5 · Evaluation: how we measure

<div class="one" markdown="1">
**Golden dataset:** a fixed list of questions where we already know the right answer *and* which handbook sections hold it. Ours: **28 cases**, version **ds-636fa31ceb** (`data/evaluation/hr_eval.jsonl`).
</div>

[[FIG:eval_loop]]

**Why not normal unit tests?** An LLM's wording changes every run, so `answer == "24 days"` breaks. Instead we check *facts* ("24") and *behaviour* (did it refuse when it should?).

**The 5 case types:**

| Type | What it tests | Example |
|---|---|---|
| **Direct** | one section answers it | "How many annual leave days do I get?" → 24 |
| **Multi-section** | needs two sections combined | M03: "On probation and want to resign — notice period, and when do I return my laptop?" |
| **Unanswerable** | the handbook has no answer → bot must say "not in the handbook" | U01: "What is the Wi-Fi password for the guest network?" |
| **False premise** | the question assumes something untrue → bot must correct it | F01 encashment (discontinued) · F05 "four-day work week" |
| **Distractor (trap)** | a 2025 section looks like the answer → bot must use 2026. These 4 are **gate-critical** | X01 leave days · X04 expense deadline |

[[DATA:case_types]]

[[FIG:case_card]]

[[FIG:pass_rule]]

# 6 · Metrics cheat table

<div class="one" markdown="1">
**Retrieval metrics** ask *"did search find the right section, and how high?"* **Answer metrics** ask *"was the final answer right and safe?"*
</div>

[[FIG:ranking_metrics]]

**Worked example** (real ranking, config A, case X01): search returns `APX-1, HR-02, APX-5` (k = 3, the same ranking as the figure); the only relevant section is `HR-02`.

| Metric | Full form | Easy meaning | Formula | Example above |
|---|---|---|---|---|
| **P@k** | Precision at k | what share of the k results is useful | relevant in top k ÷ k | 1 ÷ 3 = 0.33 |
| **R@k** | Recall at k | did we find the evidence somewhere in the top k | relevant found ÷ relevant total | 1 ÷ 1 = 1.0 |
| **R@1** | Recall at 1 | was the evidence the **very first** result | relevant at rank 1? | 0 |
| **MRR** | Mean Reciprocal Rank | how high the **first** relevant result is (averaged over cases) | 1 ÷ rank of first relevant | 1 ÷ 2 = 0.5 |
| **nDCG@k** | normalised Discounted Cumulative Gain | scores **all** relevant results, lower ranks count less, compared with the perfect order | DCG ÷ IDCG, each hit worth 1 ÷ log₂(rank + 1) | (1 ÷ log₂3) ÷ 1 = 0.63 |
| **Correctness** | — | answered, and every required fact is present | required facts all found | "24 days" present → ✓ |
| **Abstention accuracy** | — | answered when it should, said "not in the handbook" when it should | correct answer/decline ÷ cases | unanswerable case declined → ✓ |
| **Faithfulness** | (LLM-as-a-judge) | every claim is supported by the retrieved chunks | judge's verdict | — |
| **LLM-as-a-judge** | — | a second LLM grades answers; useful to triage, **not** trusted to decide releases | — | info only in our gate |

**Faithful ≠ correct.** If search returned the 2025 rule, repeating it *faithfully* is still wrong. C's "18 days" was rated *supported* by the judge.
**Context precision / context recall** (names used by tools like Ragas) are the same idea as P@k / R@k here.

# 7 · Our experiment: A, B, C, D

<div class="one" markdown="1">
**Rule:** change a few settings, run the **same 28 cases**, compare **case by case**. B is the approved **reference**.
</div>

[[FIG:configs]]

- **A · Baseline** — TF-IDF, 800/0 chunks, top-3, prompt v1 ("confident"), IDs only. A typical first prototype.
- **B · Improved** — hybrid BM25 + embeddings (RRF), 400/80, top-5, prompt v2 (grounded), IDs + titles. **Reference.**
- **C · Cost-cut** — B but top-1 and a one-line prompt v3. A believable "save money" pull request.
- **D · Hybrid + STAIR-inspired** — B but retrieval adds a Table-of-Contents router (section 8). Only retrieval differs from B.

**Real results** (from the run files; nothing typed by hand):

[[DATA:cheat_numbers]]

**How to read C:** a 71% pass rate *sounds* OK — but C repeats last year's leave and expense rules. One average hides that; the trap rule catches it.

### How to investigate a failure

[[FIG:investigate]]

Every failed case records a **failure layer**: *retrieval* (evidence never found), *generation* (evidence found, answer still wrong), or *operational* (API error / quota). Examples: A missed M04 and M06 because HR-01 was never retrieved (retrieval). C failed X01/X04 because top-1 returned only the 2025 section. Sometimes the **scorer** is wrong (C's F05, D's M03) — always read the answer.

# 8 · STAIR (IBM research) in two pages

<div class="one" markdown="1">
**STAIR = STructure Aware Information Retriever.** Instead of searching cut-up chunks, the model reads the document's **Table of Contents (ToC)** and *writes the title* of the section that answers the question.
</div>

**Paper:** Kumar, Pulivarthi, Kumar, Sen, Bhat, Joshi — IBM. arXiv **2609.03874** (v1 3 Sep 2026, v2 13 Oct 2026), CC BY 4.0.

[[FIG:stair_analogy]]

[[FIG:stair_pipeline]]

**How it works, in 4 steps:**

1. **Get the ToC** of each textbook (PyMuPDF reads PDF bookmarks) and map each **leaf** (a section with no sub-sections) to its text.
2. **Make practice questions:** Mixtral-8x7B writes **synthetic questions** for every paragraph → training pairs "question → leaf".
3. **Fine-tune** Mistral-Instruct-v0.2 with **LoRA** (Low-Rank Adaptation: train small add-on matrices instead of the whole model; r = 16, α = 32). Input = question + whole ToC; output = the leaf title.
4. **Constrained decoding:** while generating, the model may only write **valid leaf titles** → it cannot invent a section (hallucination ≈ 0.05%, vs 3.25% for DSI).

This is **generative retrieval**: the model *generates* the identifier instead of comparing vectors.

| Term | Easy meaning |
|---|---|
| **DSI** — Differentiable Search Index | a model fine-tuned to generate document IDs, **without** a ToC |
| **DPR** — Dense Passage Retrieval | embedding search (here with NV-Embed-v2) |
| **Zero-shot** | used as-is, no training on this task |
| **SearchTome** | the paper's benchmark: 18 open textbooks, 6 domains |

[[FIG:stair_results]]

**Big insight:** LLMs that were simply *shown* the ToC (Claude Haiku 4.5 zero-shot: R@1 45.6; Mistral zero-shot: 13.8) did **worse than plain BM25** (59.5). The **training on synthetic questions** is what makes STAIR win (82.6).
**Limitation:** it needs a document that already has a ToC.

### Our version: STAIR-*inspired* (config D)

We did **not** fine-tune anything. We borrowed three ideas:

1. **A ToC with practice questions** — `data/handbook/toc.yaml`: 8 chapters, every leaf a real section, 41 **hand-written** synthetic questions.
2. **A zero-shot router** — scores every leaf with BM25 + embeddings (RRF); it can only output real section IDs → **0 invalid IDs**.
3. **A "superseded" rule (our own idea, not in the paper)** — leaves in the chapter "Appendix — Superseded 2025 Policies" always rank last.

[[FIG:hybrid_toc]]

**Our real retrieval benchmark** (no answer-model calls, same 400/80 chunks, same cases):

[[DATA:bench_chart]]

[[DATA:bench_sentence]]

### The M03 story (the best teaching moment)

- D passed **27 of 28** cases, 0 errors, 0 of 4 traps failed. But the **gate says FAIL**: correctness dropped more than 5 pp vs B because of **one** case.
- M03 asks about returning the laptop. The handbook says *"last working day"*. D said *"on your last day"*. Same fact, different words → the **string-match scorer** marked it wrong. That is an **evaluator false negative**.
- The right fix: add the variant to the dataset (new dataset version) and re-run **both** B and D. **Never** loosen the gate to let one run through.

**What we do NOT claim:** we did not reproduce STAIR, did not fine-tune, did not use SearchTome. Our practice questions were written by the same person who wrote the test questions, so the routing gain is probably **optimistic** (a unit test does block near-copies).

# 9 · LLMOps, the release gate and CI

<div class="one" markdown="1">
**LLMOps:** the habits that keep an LLM app reliable after day one — version, evaluate, track, gate, deploy, trace, monitor, and turn new failures into new test cases.
</div>

[[FIG:llmops_loop]]

| Practice | Easy meaning | In RAGOps Lab |
|---|---|---|
| **Versioning** | every run records *exactly* what produced it | prompt hash, config, model IDs, dataset version |
| **Experiment tracking** | a searchable history of runs and metrics | MLflow |
| **Tracing** | step-by-step record of one answer (search → prompt → answer, with tokens and time) | trace per case in the run file |
| **Monitoring** | watch quality, latency, cost and errors over time | Ops page |
| **Quota** | free-tier limits: requests per minute / per day | 15 per minute → `--workers 1` |

### The release gate (`configs/gate.yaml`)

| Rule | Threshold |
|---|---|
| Abstention accuracy | ≥ 90% |
| Every outdated-policy trap case passes | all 4 |
| Correctness drop vs B | ≤ 5 pp (percentage points) |
| Recall@k drop vs B | ≤ 5 pp |
| Error rate | ≤ 5% |
| Evidence valid? (error rate ≤ 25%, same dataset version) | otherwise **INCONCLUSIVE** |

**Exit codes:** 0 = PASS · 1 = FAIL · 2 = INCONCLUSIVE. CI treats non-zero as red, so *"we could not measure"* also blocks the release. With 28 cases, one case ≈ 3.6 pp.

[[FIG:gate_tree]]

### CI with GitHub Actions

[[FIG:ci_flow]]

**PR #1 "Reduce LLM spend"** switches to config C: **unit tests ✓ green, release gate ✗ red.** The *code* is fine; the *behaviour* got worse — only an evaluation can see that.
**CI has no API key:** it re-checks the committed run files from real local runs. Free, fast, nothing secret to leak.

# 10 · Intern questions (short answers)

**1. Why not test a few questions by hand?** One answer proves nothing about the next. A passed 25 of 28 and still explained a discontinued policy.

**2. RAG in one sentence?** Search your own documents first, then answer only from what was found, with citations.

**3. Why did the bot read last year's policy?** The 2025 appendix uses the same word ("encash"), so search ranked it first, and A had no titles and no rule to recognise it as old.

**4. Why not delete old documents?** Often you can't (retention, history), and you'll miss copies. Mark them, show titles, add rules, test with traps.

**5. Which metric first?** Recall@k — if the evidence never reaches the model, nothing else matters. Then correctness and abstention.

**6. C's precision went up — good?** No. With one chunk the *share* of relevant text rose (38.3% → 73.9%) but the evidence was often missing (recall 100% → 63.0%).

**7. MRR vs nDCG?** MRR looks only at the first relevant result; nDCG scores all relevant results with a log discount and compares with the perfect order.

**8. BM25 vs TF-IDF?** BM25 is TF-IDF plus saturation (repeats stop helping) and length normalisation (long chunks aren't favoured).

**9. Why hybrid?** Words catch exact terms (form names, numbers); embeddings catch paraphrases. RRF merges the two rankings fairly.

**10. Why an LLM judge if we don't trust it?** It flags invented facts and tells a human which answers to read first. It doesn't decide releases.

**11. Is string matching too simple?** It's transparent and repeatable but misses paraphrases (D's M03, C's F05). Read failures, add variants, consider a calibrated judge.

**12. What is STAIR?** IBM's retriever that fine-tunes an LLM to read a ToC and generate the title of the section that answers the question.

**13. Is D the STAIR model?** No — STAIR-*inspired*: a zero-shot ToC router with hand-written questions, fused with BM25 + embeddings. No fine-tuning.

**14. Why did D "fail" the gate?** One scorer mistake (M03) cost more than 5 pp. Fix the dataset, re-run B and D — don't loosen the rule.

**15. MLOps vs LLMOps?** MLOps manages models you train; LLMOps manages apps on models you usually don't train — prompts, retrieval, provider models and token cost change.

**16. Why does INCONCLUSIVE block a release?** "We couldn't measure" must never become "it's fine". C's first run lost 21 of 28 cases to the per-minute quota.

**17. Did you fake results?** No. Every answer is a real Gemini call; the demo replays recorded real responses, labelled "cached".

**18. Does passing the gate mean production-ready?** No — only that it passed the failure modes we wrote down. Production also needs monitoring, more data and security review.

# 11 · Cheat sheet: every acronym

| Short | Full form | One line |
|---|---|---|
| LLM | Large Language Model | predicts the next token; doesn't know our docs |
| RAG | Retrieval-Augmented Generation | search first, then answer from what was found |
| TF-IDF | Term Frequency – Inverse Document Frequency | word count × rarity |
| BM25 | Best Matching 25 (Okapi) | better TF-IDF: saturation `k1` + length `b` |
| RRF | Reciprocal Rank Fusion | Σ 1 / (60 + rank) over several ranked lists |
| P@k / R@k / R@1 | Precision / Recall at k / at 1 | share useful · evidence found · evidence first |
| MRR | Mean Reciprocal Rank | 1 ÷ rank of first relevant, averaged |
| nDCG | normalised Discounted Cumulative Gain | DCG ÷ IDCG, discount log₂(rank + 1) |
| ToC | Table of Contents | chapters → leaf sections |
| STAIR | STructure Aware Information Retriever | IBM: generate the right ToC leaf |
| DSI | Differentiable Search Index | generate document IDs, no ToC |
| DPR | Dense Passage Retrieval | embedding search |
| LoRA | Low-Rank Adaptation | cheap fine-tuning with small add-on matrices |
| pp | percentage points | 80% → 74% = 6 pp drop |
| CI/CD | Continuous Integration / Delivery | tests + gate run on every push and PR |
| RPM / RPD | Requests Per Minute / Day | free-tier limits (15 RPM) |
| MLflow | — | experiment tracking: params, metrics, runs |

**Search:** TF-IDF (A) → BM25 + embeddings + RRF (B) → + ToC router (D).
**Gate:** abstention ≥ 90% · all 4 traps pass · correctness & Recall@k drop ≤ 5 pp · errors ≤ 5% · exit 0/1/2.
**STAIR numbers (paper, R@1):** STAIR 82.6 · DSI 76.9 · DPR 68.7 · BM25 59.5 · Haiku zero-shot 45.6 · Mistral zero-shot 13.8.
**Loop:** version → evaluate → track → gate → deploy → trace & monitor → failures become new cases.
