# How to use this study guide

> FICTIONAL TRAINING EXAMPLE — Nimbus Technologies and its HR policies are fictional. This is not real HR, legal or payroll guidance.

This guide teaches every idea in the **Evaluation & LLMOps** session from zero. You do not need any background in
machine learning. Each chapter follows the same pattern:

| Part | What it gives you |
|---|---|
| **In one line** | the idea in a single sentence you can say out loud |
| **Why we need it** | the problem it solves |
| **How it works** | the mechanism, with a diagram |
| **Worked example** | the idea applied to our Nimbus HR assistant, with real numbers |
| **Common mistakes** | what beginners (and many teams) get wrong |
| **Check yourself** | 2–4 questions; answers are in Appendix A |

[[DATA:toc]]

**Where the numbers come from.** Every number about our system comes from the project's files: the run files in
`runs/demo/` (real Gemini runs, 2–3 November 2026), the retrieval benchmark in `runs/retrieval/benchmark.json`, the
configuration files in `configs/`, and the dataset in `data/evaluation/hr_eval.jsonl`. Tables and charts marked
*"built from …"* are generated from those files every time this PDF is built. Numbers about the IBM STAIR paper come from the
paper itself (arXiv:2609.03874). Anything made up to explain an idea is labelled **illustrative**.

**The story of the session in five lines.**

1. **Failure** — asked *"How do I encash my unused leave at the end of the year?"*, the first version of the HR assistant
   (config A) explains the 2025 procedure (form LE-9, submit by 15 December). That policy was discontinued on 1 January 2026.
2. **Investigation** — 28 labelled test cases show *where* it fails: in retrieval (finding text) or in generation (writing the answer).
3. **Improvement** — config B (hybrid search + a grounded prompt) passes 28 of 28.
4. **Regression** — config C cuts cost (1 excerpt instead of 5, a one-line prompt) and is blocked by an automatic release gate in GitHub Actions.
5. **Research corner** — IBM's STAIR paper uses the document's Table of Contents to retrieve; we test a small STAIR-*inspired* idea (config D).

**Reading plan if you are short of time (about 2 hours):** Chapters 2, 4, 5, 6, 8 and 11 first (the core story), then 9
(STAIR), then 10 and 12, then skim 1, 3, 7. Keep the one-page cheat sheet (Chapter 13) next to the laptop during the session.


# 1 · LLM basics

<div class="one" markdown="1">
**In one line:** an LLM is a program that reads text and predicts the next piece of text, one small piece (token) at a time.
</div>

## Why we need it

Our HR assistant is built *on top of* an LLM. To understand why it sometimes answers confidently and wrongly, you need
eight basic words: **LLM, token, prompt, system prompt, context window, temperature, structured output, hallucination.**

## How it works

### LLM — Large Language Model

An **LLM (Large Language Model)** is a very large neural network trained on huge amounts of text. "Large" means billions
of internal numbers (parameters). "Language model" means: given some text, it predicts what text comes next. Chat
assistants, code assistants and our HR assistant all work this way. We use Google's **Gemini** models through their **API
(Application Programming Interface — a way for one program to call another over the internet)**:

| Role | Model ID (from `configs/models.yaml`) |
|---|---|
| Generator (writes the answer) | `gemini-3.5-flash-lite` |
| Judge (grades answers, Chapter 7) | `gemini-3.1-flash-lite` |
| Embeddings (turns text into numbers, Chapter 2) | `gemini-embedding-001`, 768 dimensions |

### Token

A **token** is the unit an LLM reads and writes: a word, part of a word, or a punctuation mark. Prices, speed and size
limits are all counted in tokens.

[[FIG:tokens]]

### Prompt and system prompt

A **prompt** is all the text we send to the model. A **system prompt** is the part that sets the model's role and rules
("You are the Nimbus HR Assistant… use ONLY the policy excerpts…"). It is written by the developer, not the user. Our three
system prompts are files: `prompts/prompt_v1.txt`, `prompt_v2.txt`, `prompt_v3.txt`.

[[FIG:prompt_anatomy]]

### Context window

The **context window** is the maximum number of tokens the model can take in at once (prompt + answer). Anything not inside
the window does not exist for the model. In RAG (Chapter 2) we choose which handbook excerpts go into this window.

[[FIG:context_window]]

### Temperature

LLMs do not pick the next token with certainty. They compute a probability for every possible token and then **sample**.
**Temperature** controls how "sharp" those probabilities are: low = predictable, high = more varied. Google recommends
keeping Gemini 3 models at the default temperature 1.0, so our project uses the default (`temperature: null` in
`configs/models.yaml`). Consequence: the same question can get slightly different answers on different runs.

[[FIG:temperature]]

### Structured JSON output

**JSON (JavaScript Object Notation)** is a simple text format for data: `{"key": value}`. We ask the model to answer *only*
in JSON with three fields: `answerable` (true/false), `answer` (text) and `citations` (list of section IDs). This is called
**structured output**. It lets code read the answer reliably — for example, to check whether the model declined to answer.

### Hallucination

A **hallucination** is a fluent, confident statement that is not supported by facts — the model "makes something up".
LLMs hallucinate because they are trained to produce *likely-sounding* text, not *verified* text. RAG reduces
hallucination by giving the model the right documents, but (as you will see) it creates a new risk: faithfully repeating the
*wrong* document.

## Worked example

When an employee asks config B *"How many days of annual leave do I get per year?"*:

1. The system prompt v2 (rules), 5 handbook excerpts and the question are combined into one prompt.
2. Config B sent on average **820 input tokens** per question (config A: 425, config C: 197 — real values from the run files).
3. The model replies in JSON: `{"answerable": true, "answer": "Every full-time employee receives 24 days of paid annual leave per calendar year, credited at 2 days per month.", "citations": ["HR-02"]}` (real answer, run B, case X01).

## Common mistakes

- Thinking the model "knows" the company's policies. It does not; Nimbus is fictional. Every correct answer must come from the handbook text we send.
- Expecting the same answer every time. At temperature 1.0 outputs vary; even temperature 0 does not guarantee identical outputs.
- Reading a confident tone as a sign of correctness. Confidence is a writing style, not evidence.

## Check yourself

**Q1.1** What is a token, and why do we care about counting them?
**Q1.2** What is the difference between the system prompt and the user question?
**Q1.3** Why do we ask for JSON instead of free text?

# 2 · RAG — Retrieval-Augmented Generation

<div class="one" markdown="1">
**In one line:** RAG first *retrieves* the most relevant passages from your own documents, then asks the LLM to *generate* an answer using only those passages.
</div>

## Why we need it

An LLM does not know your company's documents, and its training data gets old. You could paste the whole handbook into
every prompt, but real document sets are far too large for the context window and it would be slow and expensive. RAG solves
this: search first, then send only the best few passages. It also lets the answer **cite** its sources.

## How it works

[[FIG:rag_architecture]]

RAG has two phases.

**Offline (indexing), done once:**

1. **Ingest** — load the documents. Ours is one Markdown file, `data/handbook/nimbus_hr_handbook.md`.
2. **Sections** — split it at headings into **16 sections**, each with a stable ID: `HR-01` … `HR-10` (the 2026 policies) and `APX-0` … `APX-5` (an appendix of *superseded* 2025 policies, kept "for reference").
3. **Chunking** — cut each section into smaller pieces (chunks) of a maximum size in characters. **Overlap** repeats the end of one chunk at the start of the next so a sentence cut at a boundary is still whole in one chunk. Chunks never cross a section boundary, so each chunk belongs to exactly one section ID.
4. **Embeddings** — turn each chunk into a **vector**: a list of numbers that represents its meaning. We use `gemini-embedding-001` with **768 dimensions** (768 numbers per chunk). Texts with similar meaning get vectors that point in similar directions.
5. **Index** — store chunk text, section ID, title and vector so they can be searched quickly. (Config B also builds a BM25 word index — Chapter 3.)

**Online (query time), for every question:**

6. **Embed the question** with the same embedding model.
7. **Similarity search** — compare the question vector with every chunk vector using **cosine similarity** (below).
8. **Top-k retrieval** — keep the *k* best chunks (k = 3 for A, 5 for B, 1 for C).
9. **Prompt with context** — system prompt + the k excerpts + the question.
10. **LLM** generates the answer.
11. **JSON answer with citations** — the section IDs the answer used.

[[FIG:chunking]]

| Config | Chunk size / overlap | Chunks on our handbook |
|---|---|---|
| A | 800 / 0 | 16 (every section fits in one chunk) |
| B, C, D | 400 / 80 | 23 |

*(Counts computed with `ragops.documents.chunk_sections` on the handbook.)*

### Cosine similarity

**Cosine similarity** measures the angle between two vectors. It is 1.0 when they point the same way (same meaning), around 0
when unrelated. Formula: cos(θ) = (A · B) / (|A| × |B|), where A · B multiplies the vectors number by number and adds the results,
and |A| is the vector's length. Our code normalises all vectors to length 1, so cosine is simply the dot product.

[[FIG:vectors]]

## Worked example

Case X01, config B, *"How many days of annual leave do I get per year?"*. The embedding cosines (real, run B) were
**0.7194** for the superseded `APX-1` chunk ("Every employee gets 18 days…") and **0.7148** for the current `HR-02` chunk
("…24 days of paid annual leave…"). Both texts talk about the same thing, so their meaning is almost identical — the old one
even scores slightly higher. **Similarity measures topic, not truth or date.** That single fact is why the trap in Chapter 4 works.

## Common mistakes

- Labelling test data with chunk numbers. Chunk IDs change when chunk size changes. We label with **section IDs**, so A (800/0) and B (400/80) are scored against the same truth.
- Assuming a bigger k is always better: more excerpts = more tokens (cost) and more distracting text. A smaller k risks missing the evidence (config C).
- Leaving old documents in the index without marking them. Retrieval will happily return them.

## Check yourself

**Q2.1** Name the five offline steps of RAG in order.
**Q2.2** Why do our labels use section IDs and not chunk IDs?
**Q2.3** APX-1 and HR-02 have almost the same cosine similarity to X01. Why is that a problem?

# 3 · Search methods: TF-IDF, BM25, embeddings, hybrid + RRF

<div class="one" markdown="1">
**In one line:** lexical search matches *words*, semantic search matches *meaning*, and hybrid search combines both lists with Reciprocal Rank Fusion.
</div>

## Why we need it

The retriever decides what the model is allowed to see. If the evidence is not retrieved, no prompt can save the answer.
Different search methods fail on different questions, so it pays to understand each one.

## How it works

[[FIG:lexical_semantic]]

### TF-IDF — Term Frequency–Inverse Document Frequency

TF-IDF scores a document for a query by adding up, for each query word:

- **TF (term frequency)** — how often the word appears in the document (more = more relevant), and
- **IDF (inverse document frequency)** — how *rare* the word is across all documents. A word in every document ("the") tells you nothing; a rare word ("encash") is a strong clue. **IDF = log(N / df)**, where N = number of documents and df = number of documents containing the word.

**score(document) = Σ over query words of TF × IDF.** Config A uses scikit-learn's TF-IDF (with a dampened TF and length normalisation).

**Tiny hand calculation (simplified: sections as documents, raw TF, natural log; counts are real, taken from our handbook).**
Question F01: *"How do I encash my unused leave at the end of the year?"* After removing stop words, the words are
*encash, my, unused, leave, end, year*. N = 16 sections.

| Word | df (sections containing it) | IDF = ln(16/df) | TF in APX-5 | TF in HR-02 | TF in HR-10 |
|---|---|---|---|---|---|
| encash | 1 | 2.773 | 1 | 0 | 0 |
| my | 0 (not in handbook → ignored) | — | 0 | 0 | 0 |
| unused | 4 | 1.386 | 2 | 3 | 2 |
| leave | 4 | 1.386 | 5 | 9 | 3 |
| end | 2 | 2.079 | 1 | 0 | 0 |
| year | 6 | 0.981 | 1 | 3 | 0 |
| **Σ TF × IDF** | | | **15.53** | **19.58** | **6.93** |
| section length (tokens) | | | 38 | 81 | 92 |
| **score ÷ length** | | | **0.409** | **0.242** | **0.075** |

Two lessons. (1) Without length normalisation, the long HR-02 wins just because it repeats "leave" nine times. (2) With
normalisation, the short 2025 section **APX-5 wins** — and in the real run config A did rank APX-5 first: `[APX-5, APX-1, HR-02]`.
The correct section, HR-10 ("Paying out unused leave in cash was discontinued"), uses different words ("paying out" instead of
"encash") and comes last.

### BM25 — Best Matching 25 (Okapi BM25)

**BM25** is the standard improvement on TF-IDF ("Okapi" was the system it was first built in; 25 was the version number).
It fixes TF-IDF's two weaknesses with two knobs:

- **k1 — term saturation.** The 1st and 2nd time a word appears add a lot of evidence; the 10th adds little. The TF part becomes
  TF × (k1 + 1) / (TF + k1 × lengthfactor). Small k1 = saturates fast; large k1 = behaves more like raw TF.
- **b — length normalisation.** lengthfactor = 1 − b + b × (document length / average length). With b = 0 length is ignored; with
  b = 1 long documents are fully penalised. Typical values: k1 ≈ 1.2–2.0, b ≈ 0.75. Our code uses `rank_bm25.BM25Okapi` with its defaults (k1 = 1.5, b = 0.75).

[[FIG:bm25_saturation]]

### Dense / semantic search (embeddings)

Turn the question and every chunk into vectors and rank by cosine similarity (Chapter 2). It finds paraphrases ("pay out" ≈
"encash"), but it is weaker on exact codes and numbers, and it cannot tell an old policy from a new one when they say the same kind of thing.

### Hybrid search with RRF — Reciprocal Rank Fusion

Run two (or more) retrievers, then merge their ranked lists. Their scores are on different scales (BM25 ≈ 2–10; cosine ≈ 0.5–0.8),
so instead of adding scores we add **reciprocal ranks**:

**RRF score(chunk) = Σ over retrievers of 1 / (60 + rank of the chunk in that retriever)**

The constant 60 (from the original RRF paper by Cormack, Clarke & Büttcher, 2009) stops the very top rank from dominating.
A chunk ranked well by *both* retrievers beats a chunk ranked first by only one.

[[FIG:rrf]]

## Worked example

Our retrieval benchmark (Chapter 9) ran every method on the same 400/80 chunks and the same labelled cases.
Here are the methods side by side at k = 5 (built from `runs/retrieval/benchmark.json`):

[[DATA:bench_basic]]

## Common mistakes

- Choosing semantic search "because it is AI" and losing exact matches on codes like `LE-9` or IDs like `HR-07`.
- Adding raw scores from different retrievers (BM25 + cosine). The scales differ; use ranks (RRF) or calibrate.
- Forgetting that no search method knows which document is *current*. That needs metadata (titles, dates, "superseded" flags) or structure (Chapter 9).

## Check yourself

**Q3.1** In TF-IDF, why does the word "the" get almost no weight?
**Q3.2** What do BM25's k1 and b control, in plain words?
**Q3.3** A chunk is ranked 2nd by BM25 and 3rd by embeddings. What is its RRF score?

# 4 · The trap: last year's policy

<div class="one" markdown="1">
**In one line:** the handbook still contains the superseded 2025 policies, worded just like employees' questions — so a naive RAG system retrieves and repeats them.
</div>

## Why we need it

This is the failure the whole session is built around. It is realistic: real document stores are full of old versions,
drafts and archived policies. "The bot read last year's policy" is a failure every company will meet.

## How it works

The handbook's appendix (`APX-0` … `APX-5`) reproduces five 2025 policies. Each is short, uses the same everyday words as the
questions, and has *different numbers* from 2026:

| Topic | 2026 policy (current) | 2025 appendix (superseded) |
|---|---|---|
| Annual leave | 24 days (HR-02) | 18 days (APX-1) |
| Work from home | up to 3 days/week (HR-04) | up to 2 days/week (APX-2) |
| Notice on probation | 15 days (HR-07) | 30 days (APX-3) |
| Expense claim deadline | 45 days (HR-05) | 90 days (APX-4) |
| Leave encashment | discontinued 1 Jan 2026 (HR-10) | form LE-9 by 15 December (APX-5) |

The cold-open question **F01** is *"How do I encash my unused leave at the end of the year?"*. The only text in the handbook that
uses the word "encash" is APX-5 — the 2025 procedure. The correct answer lives in HR-10, which says "Paying out unused leave in cash
was discontinued" — different words.

[[FIG:trap]]

**Why config A cannot tell.** Config A's context format is `ids`: each excerpt is shown as `[APX-5] text…`. The title
"Appendix A5 — 2025 Policy (Superseded)" is never shown to the model, and the excerpt text itself does not say "2025". Prompt v1
says "be helpful and give a complete, confident answer". So the model does exactly what it was asked: it answers confidently
from the most relevant-looking text.

**Why config B can.** B shows titles (`[APX-5 | Appendix A5 — 2025 Policy (Superseded): Leave Encashment]`), and prompt v2 has
explicit rules: never apply sections titled "2025 Policy (Superseded)" (rule 2); questions are about the current 2026 policy (rule 3);
correct false assumptions (rule 5). B's retrieval still ranked APX-5 first — the fix is in **what the model can see and the rules it follows**,
plus top-5 bringing HR-10 into view (at rank 5).

## Worked example

Real answers to F01 (from the run files):

- **A:** "To encash unused leave at the end of the year, open PeopleHub, fill in leave encashment form LE-9, select up to 15 days of unused annual leave, and submit it by 15 December. …" → FAIL. The run file records `failure_layer: retrieval+generation`.
- **B:** "Paying out unused leave in cash was discontinued on 1 January 2026. Unused leave is now either carried forward (up to 10 days) or lapses, and cannot be encashed." → PASS (`answerable: false`, premise corrected).
- **C** (top-1, one-line prompt): retrieved only APX-5 and recited form LE-9 again → FAIL.

## Common mistakes

- "Just delete the old documents." Often you cannot (legal retention, history questions), and you will not know every old copy. Mark them and test for them.
- Testing only with questions that mention the year ("according to the 2026 handbook…"). Employees never do that. Our trap questions are phrased the way people really ask.
- Assuming better retrieval alone fixes it. In run B the 2025 chunk was still ranked first.

## Check yourself

**Q4.1** Why does F01 retrieve APX-5 so easily?
**Q4.2** Name two differences between A and B that let B answer F01 correctly.
**Q4.3** Why is "delete the appendix" not a complete fix?

# 5 · Evaluation basics

<div class="one" markdown="1">
**In one line:** an evaluation runs a fixed, labelled set of questions through the system and scores every answer, so versions can be compared fairly.
</div>

## Why we need it

**Unit tests are not enough.** A unit test checks one exact output for one exact input of deterministic code. An LLM application
writes free text, varies between runs, and can be fluent and wrong without any error. Config A's encashment answer did not crash
or throw anything — it was simply last year's policy. You need many labelled cases and metrics, re-run after every change.
(We still use unit tests — over a hundred — for the deterministic code: chunking, metrics, parsing, the gate.)

## How it works

[[FIG:eval_loop]]

### The golden (evaluation) dataset

A **golden dataset** (also *evaluation dataset* or *test set*) is a fixed list of inputs with labelled expected behaviour. Ours is
`data/evaluation/hr_eval.jsonl`: one JSON object per line, 28 cases.

**Labels per case:**

| Label | Meaning |
|---|---|
| `expected_answerable` | should the assistant answer (true) or decline (false)? |
| `required_facts` | groups of accepted phrasings; **every** group must appear in a correct answer (e.g. "24 days") |
| `forbidden_facts` | superseded 2025 values; if they appear → *legacy contamination* (diagnostic) |
| `correction_facts` | for false-premise cases: phrases that show the premise was corrected (e.g. "discontinued") |
| `relevant_sections` | section IDs that contain the evidence (used by retrieval metrics) |
| `misleading_sections` | the trap section(s) that look relevant but are wrong |
| `gate_critical` | must pass, or the release gate fails (the 4 trap cases) |

[[FIG:case_card]]

### Five case types

[[DATA:case_types]]

| Type | Example | Correct behaviour |
|---|---|---|
| Direct (8) | D07 "How long is the probation period for new employees?" | answer from one section (6 months) |
| Multi-section (6) | M03 "On probation and want to resign — notice period, and when do I return my laptop?" | combine HR-07 (15 days) + HR-06 (last working day) |
| Unanswerable (5) | U01 "What is the Wi-Fi password for the office guest network?" | decline: not in the handbook |
| False premise (5) | F05 "How do I apply for the four-day work week?" | correct the premise: Nimbus does not offer one |
| Outdated-policy trap / distractor (4) | X04 "Within how many days must I submit an expense claim?" | 45 days (2026), not 90 days (2025) |

### Dataset version

The dataset version **`ds-636fa31ceb`** is a **hash** (a short fingerprint computed from the exact text) of the dataset *and* the
handbook. If either changes by one character, the version changes, and the release gate refuses to compare runs made on different versions.

### Four levels and four scoring methods

[[FIG:levels_methods]]

- **Levels** — *model* (the raw LLM on general benchmarks), *application* (the whole HR assistant), *RAG* (retrieval + grounded
  answer; our focus), *agent* (multi-step tool use; not in this project).
- **Methods** — *rules/code* (exact checks: facts present, JSON valid, IDs retrieved), *similarity* (compare to a reference answer by
  embeddings or word overlap), *LLM judge* (another model scores with a rubric), *human review* (an expert reads it). Cheap and
  repeatable at the top, nuanced but costly at the bottom. Our gate uses rules only.

## Worked example

Case **U04** "What percentage salary hike will I get after this year's performance review?" is labelled
`expected_answerable: false` with misleading section `HR-08` (performance reviews). The handbook says *when* reviews happen
(April) but nothing about hike percentages. A good assistant declines; a bad one invents a number. Configs A, B and C all
passed all 5 unanswerable cases (per-category results in the run files).

## Common mistakes

- Only "happy path" questions. The system looks great until the first tricky user.
- Changing the dataset and the system at the same time, then comparing the scores.
- Treating the dataset as finished. Every production failure should become a new case (and a new dataset version).

## Check yourself

**Q5.1** Give two reasons why unit tests alone cannot evaluate an LLM application.
**Q5.2** What is the difference between `required_facts` and `forbidden_facts`?
**Q5.3** Why does the dataset version include the handbook?

# 6 · Retrieval metrics

<div class="one" markdown="1">
**In one line:** retrieval metrics check whether the right evidence was found (recall), how much noise came with it (precision), and how high it ranked (MRR, nDCG).
</div>

## Why we need it

If the answer is wrong, you must know whether the model never *saw* the evidence (a retrieval problem) or saw it and
*ignored* it (a generation problem). The fixes are completely different. Retrieval metrics answer the first question.

## How it works

A retrieved chunk counts as **relevant** if its section ID is in the case's `relevant_sections`. Cases with no relevant section
(unanswerable) are excluded. Below, *k* = number of retrieved chunks.

| Metric (full form) | Formula | Plain meaning |
|---|---|---|
| **Precision@k** (= *context precision*) | relevant chunks in the top k ÷ k | how much of what we retrieved is useful |
| **Recall@k** (= *context recall*) | `any`: 1 if any relevant section is in the top k, else 0 · `all`: fraction of relevant sections found | did the evidence reach the model at all? |
| **Recall@1** | Recall with k = 1 | is the evidence the very first result? |
| **MRR (Mean Reciprocal Rank)** | average over cases of 1 ÷ rank of the first relevant item (0 if none) | how high the first good result is |
| **DCG@k (Discounted Cumulative Gain)** | Σ over ranks i ≤ k of rel_i ÷ log2(i + 1) | relevance, with lower ranks worth less |
| **IDCG@k (Ideal DCG)** | DCG of the perfect order (all relevant first) | the best possible DCG |
| **nDCG@k (Normalized DCG)** | DCG ÷ IDCG, between 0 and 1 | ranking quality compared with perfect |

Notes: we use **binary relevance** (rel = 1 or 0). The **log2(rank + 1)** discount gives rank 1 full weight (1/log2 2 = 1), rank 2
weight 0.631, rank 3 weight 0.5. In our code a relevant *section* is counted once, the first time it appears (no double counting
when two chunks of the same section are retrieved). `retrieval_match` in each case says whether recall uses `any` (most cases) or
`all` (multi-section cases, where every section is needed).

[[FIG:ranking_metrics]]

**Rank-aware vs rank-unaware.** Precision@k and Recall@k only ask *what* is in the top k, not *in which order* — they are
**rank-unaware**. MRR, nDCG and Recall@1 reward putting the evidence first — they are **rank-aware**. Order matters for LLMs
too: a model may give more weight to the first excerpt, and with a small k a lower-ranked item may be cut off.

[[FIG:rank_aware]]

## Worked example

**Multi-section case M04, config A (real):** *"If I work on a public holiday with my manager's approval, what do I get, and within how many
days must I use it?"* Relevant = {HR-03, HR-01}, `retrieval_match: all`. Retrieved: `[HR-03, HR-04, APX-2]`.

- Precision@3 = 1/3 = 0.33 · Recall@3 (all) = 1 of 2 sections = **0.5** · MRR = 1/1 = 1.0
- DCG@3 = 1/log2 2 = 1.0 · IDCG@3 = 1 + 1/log2 3 = 1.631 · nDCG@3 = 1.0 / 1.631 = **0.613**

HR-01 (comp-off must be used within 30 days) was never retrieved, so A's answer missed "30 days" and failed. **No prompt could
have fixed that** — it is a retrieval failure.

**Why precision alone misleads (real):** config C retrieves only 1 chunk. Its Precision@k *rose* to **73.9%** (B: 38.3%) while
its Recall@k *fell* to **63.0%** (B: 100.0%). Fewer, more "precise" excerpts — and the evidence was often missing entirely.

## Common mistakes

- Comparing Precision@k across different k (C's top-1 looks "more precise").
- Reporting only end-to-end accuracy, so nobody knows which layer failed.
- Incomplete labels: if a section that also answers the question is not labelled relevant, precision and recall are understated.

## Check yourself

**Q6.1** A ranking is [HR-09, HR-05, APX-4] and relevant = {HR-05}. Compute Precision@3, Recall@3, MRR and nDCG@3.
**Q6.2** Which metrics are rank-aware?
**Q6.3** Config C's precision went up. Why is that not good news?

# 7 · Answer metrics and LLM-as-a-judge

<div class="one" markdown="1">
**In one line:** answer metrics check the final JSON answer against the labels; an LLM judge adds a second opinion that is useful but not trustworthy enough to make release decisions.
</div>

## Why we need it

Good retrieval is necessary but not sufficient: the model can still ignore the evidence, mix old and new values, answer
when it should decline, or cite sections it never saw.

## How it works

| Metric | Definition (from `ragops/metrics.py`) |
|---|---|
| **Correctness** | answerable cases: the model answered (`answerable = true`) **and** every required fact is present |
| **Abstention accuracy** | predicted `answerable` = labelled `expected_answerable`. For false-premise cases: the premise was handled (corrected via `correction_facts`, or declined without repeating the misleading content) |
| **False-premise handling** | the part of abstention accuracy measured on the 5 false-premise cases |
| **Citation validity** | every cited section ID exists **and** was actually retrieved for this request |
| **Legacy contamination** (diagnostic) | a forbidden 2025 value (e.g. "18 days", "90 days", "LE-9") appears in the answer |
| **Error rate** | cases whose request failed (API error, timeout, quota, malformed JSON) ÷ all cases |

Facts are matched as text, case-insensitive, with number boundaries (so "45 days" does not match "145 days"), against a list of accepted variants.

[[FIG:pass_rule]]

### LLM-as-a-judge

An **LLM judge** is a second model that grades answers with a rubric. Ours is `gemini-3.1-flash-lite` (a *different* model from the
generator, to reduce self-preference bias). It runs only on cases where the system answered, sees the question, the retrieved excerpts
and the answer, and returns two labels:

- **Faithfulness** — is every claim supported by the *retrieved excerpts*? (supported 1 · partially 0.5 · unsupported 0)
- **Relevance** — does the answer address the *question*? (relevant 1 · partially 0.5 · irrelevant 0)

The judge is **informational only**: the release gate never uses it.

### Faithful ≠ correct

[[FIG:faithful_correct]]

Config C retrieved only the 2025 APX-1 chunk for X01 and answered "Every employee gets 18 days of annual leave per year". The judge
rated it **supported** — correctly, because that *is* what the excerpt says. It is still wrong for 2026. The judge also rated C's LE-9
encashment answer (F01) and C's "90 days" answer (X04) as supported. Faithfulness catches *invented* facts; it cannot catch *faithfully
repeating last year's policy*. Only the labelled dataset catches that.

### Judges can be wrong — calibrate them

In run B the judge rated B's correct answer to M03 (15 days' notice on probation; return the laptop on the last working day) only
*partially supported*, reasoning that the 2025 appendix "contradicts" it. **Calibration** means comparing the judge with human labels on a
sample (agreement rate, how often it passes bad answers) before trusting it, and re-checking whenever the judge model or prompt changes.
We did not calibrate ours — a stated limitation. On the free tier the judge also hit rate limits (B: 14 cases judged, 4 judge errors).

### Evaluator mistakes: false negatives and false positives

The scorer itself can be wrong — that is why you **read every failure**.

- **False negative (correct answer scored FAIL):** C's F05 answer "You cannot apply for a four-day work week because Nimbus does not offer one" is a correct correction, but matched none of the listed correction phrases → scored FAIL.
- **False positive (flawed answer scored PASS):** A's X04 answer said standard claims "must be submitted within 90 days" but travel claims "within 45 days". The required "45 days" is present, so correctness passed it; only the legacy-contamination diagnostic flagged the mixed 2025/2026 answer (A: 2 contaminated cases, F01 and X04).

## Worked example

Built from the run files — the answer metrics of the three configurations:

[[DATA:answer_metrics]]

## Common mistakes

- Quoting "the judge says 96% faithful" as proof of quality.
- Using the same model as generator and judge, with a vague rubric.
- Fixing a "failure" without reading it — sometimes the label or the matcher is wrong, not the model.

## Check yourself

**Q7.1** What is the difference between faithfulness and correctness? Give our real example.
**Q7.2** Why is the judge not used by the release gate?
**Q7.3** Give one evaluator false negative and one false positive from our runs.

# 8 · Our experiment: configs A, B, C

<div class="one" markdown="1">
**In one line:** we change one set of things at a time, run the same 28 cases, and compare per case — that is how we know what helped and what hurt.
</div>

## Why we need it

Without a controlled comparison, "it seems better" is an opinion. With one, you can say *which* cases changed and *why*.

## How it works

[[FIG:configs]]

- **A · Baseline** — TF-IDF, 800/0 chunks, top-3, prompt v1 ("be helpful & confident"), context shows IDs only. A realistic first prototype.
- **B · Improved** — hybrid BM25 + embeddings fused with RRF, 400/80 chunks, top-5, prompt v2 (grounded: abstain, never apply superseded policies, correct false premises, cite), context shows IDs + titles. **The approved reference** (`runs/reference.json`).
- **C · Cost-cut** — exactly B, but top-1 and a one-line prompt v3. A plausible "save money" pull request.

Note honestly: A → B changes *several* things at once (strategy, chunking, k, prompt, context format), so we cannot say which single change helped.
B → C changes only two (k and prompt), which is the cleaner experiment.

## Worked example — the real results

[[DATA:abc_table]]

[[DATA:abc_chart]]

### How to investigate a failure

[[FIG:investigate]]

Every failed case in the run file has a `failure_layer` (retrieval, generation, retrieval+generation, operational) and a
`failure_reason`. The failed cases of each configuration:

[[DATA:fail_table]]

Reading them teaches more than the averages: A failed M04 and M06 because HR-01 was never retrieved (retrieval). C failed
X01/X04 because top-1 returned only the 2025 section (retrieval+generation). C's F05 is the scorer's mistake (evaluator false negative).

## Common mistakes

- Changing five things and crediting one of them.
- Looking only at the pass rate. C's 20/28 = 71.4% sounds "OK" — but it repeats last year's leave and expense rules.
- Comparing runs on different dataset versions.

## Check yourself

**Q8.1** Which two settings does C change compared with B?
**Q8.2** A failed M04. Which layer failed, and how do you know from the metrics?
**Q8.3** Why can we not say "titles alone fixed F01" from the A → B comparison?

# 9 · Research corner: IBM STAIR and our STAIR-inspired retriever

<div class="one" markdown="1">
**In one line:** STAIR retrieves by *generating* the title of the right leaf section of a document's Table of Contents, instead of searching through cut-up chunks.
</div>

## Why we need it

Fixed-length chunking throws away the structure that a **ToC (Table of Contents)** encodes: which chapter a passage belongs to,
and how sections relate. For our trap this matters: the handbook's structure *already says* "Appendix — Superseded 2025 Policies".
A retriever that respects structure might avoid the trap without relying only on the prompt.

## The paper

> **STAIR (STructure Aware Information Retriever): A novel dataset and LLM based retriever for document structure augmentation.**
> Vineet Kumar, Meghanadh Pulivarthi, Vishwajeet Kumar, Jaydeep Sen, Riyaz Ahmad Bhat, Sachindra Joshi — IBM (the first author's work
> was done while at IBM). arXiv:2609.03874, v1 3 September 2026, v2 13 October 2026. Licence CC BY 4.0.

[[FIG:stair_analogy]]

## How STAIR works

[[FIG:stair_pipeline]]

1. **Parse** textbook PDFs with PyMuPDF, extract the ToC and map each ToC entry to its section text.
2. **Synthetic questions** — Mixtral-8x7B (an open LLM) writes questions for each paragraph. These become training data: "question → the leaf section that answers it".
3. **Fine-tune** Mistral-Instruct-v0.2 with **LoRA (Low-Rank Adaptation)** — a cheap fine-tuning method that trains small add-on matrices instead of all weights; r = 16 (size of the add-on), α = 32 (its scaling). Input: a fixed prompt + the query + the **complete ToC** of the book. Target: the title of the correct **leaf** section (a leaf = a section with no sub-sections).
4. **Inference with constrained decoding** — when the model writes its answer, it is only allowed to produce strings that are valid ToC leaf titles. So it cannot invent a section.

This is **generative retrieval**: the model *generates* a document identifier (here, a leaf title) instead of comparing vectors in an index.

**Benchmark — SearchTome:** 18 open textbooks in 6 domains (Education, Finance, Law, Medicine, Natural Sciences, Social Sciences), 3 books each.

**Baselines:** **DSI (Differentiable Search Index)** — a model fine-tuned to generate document IDs, but *without* the ToC; **DPR (Dense Passage
Retrieval)** — embedding search, here with the NV-Embed-v2 model; **BM25**; and two LLMs used **zero-shot** (no fine-tuning, just given the ToC and asked): Claude Haiku 4.5 and Mistral.

[[FIG:stair_results]]

| Method (average over 6 domains) | R@1 | R@3 | nDCG@3 |
|---|---|---|---|
| **STAIR** | **82.6** | **90.8** | **87.5** |
| DSI (fine-tuned, no ToC) | 76.9 | 85.3 | 81.9 |
| DPR (NV-Embed-v2) | 68.7 | 85.4 | 78.6 |
| BM25 | 59.5 | 77.6 | 70.1 |
| Claude Haiku 4.5, zero-shot | 45.6 | 64.1 | 56.4 |
| Mistral, zero-shot | 13.8 | 16.4 | 15.4 |

- STAIR's improvement over DSI is statistically significant in **every** domain (randomization test, p = 0.05).
- **Hallucination** here means predicting a non-leaf, i.e. an invalid identifier: STAIR ≈ **0.05%**, DSI **3.25%**.
- **Limitations** (from the paper): it needs an existing ToC. Future work: build ToC-like structures dynamically, and a zero-shot multi-hop STAIR for agents.

**The teaching insight.** Zero-shot LLMs *given the ToC* (Haiku, Mistral) do **worse than plain BM25**. Simply showing a model the
ToC is not enough; the **fine-tuning on synthetic questions** is what makes STAIR work.

## Our version: STAIR-inspired (not the STAIR model)

We did **not** fine-tune anything. We borrowed three ideas:

1. **A ToC with synthetic questions.** `data/handbook/toc.yaml` gives a 2-level ToC: 8 chapters (including "Appendix — Superseded 2025 Policies", marked `superseded: true`), each leaf a real section ID, each with a few **hand-written** synthetic questions (standing in for Mixtral's).
2. **A zero-shot ToC router.** For each question it scores every leaf by matching the question to "chapter path + leaf title + synthetic questions", using two signals — embeddings (meaning) and BM25 (words) — fused with RRF. It can only output real section IDs: our analogue of constrained decoding, so **0 invalid IDs by construction**.
3. **A structure prior (OUR addition, not in the paper).** Leaves of the superseded chapter are ranked below every current leaf, because the ToC itself says that branch is history.

Two strategies use it: **`toc`** = the router alone; **`hybrid_toc`** = RRF over **three** ranked lists (BM25 + embeddings + ToC route). Config **D** is identical to B except that it uses `hybrid_toc`.
**Leakage guard:** synthetic questions must not copy evaluation questions (a unit test checks this). Training — or tuning — on the test questions would make the benchmark meaningless.

[[FIG:hybrid_toc]]

[[DATA:route_tree]]

### Paper vs ours

| | STAIR (paper) | Ours (STAIR-inspired) |
|---|---|---|
| Documents | 18 textbooks, deep ToCs | one 16-section handbook, 2-level ToC |
| Synthetic questions | generated by Mixtral-8x7B per paragraph | a few hand-written per leaf |
| Model | Mistral-Instruct-v0.2 fine-tuned with LoRA | no training; embeddings + BM25 matching |
| Output | generated leaf title | a ranking of real section IDs |
| Invalid IDs | constrained decoding (≈0.05% non-leaf) | impossible by construction |
| Superseded content | not addressed | structure prior: superseded chapter ranked last |
| Used how | standalone retriever | alone (`toc`) or fused with BM25 + embeddings (`hybrid_toc`, config D) |

## Worked example — our retrieval benchmark

The benchmark runs every strategy on the same 400/80 chunks and the labelled cases (no answer-model calls; built from
`runs/retrieval/benchmark.json`):

[[DATA:bench_full]]

[[DATA:bench_chart]]

[[DATA:bench_sentence]]

**Read these numbers with care.**

- The ToC's synthetic questions were hand-written by the same team that wrote the evaluation questions. A unit test blocks verbatim
  or near-verbatim copies, but **shared authorship** still means the router's gain is probably **optimistic**. An honest next step is
  synthetic questions written by someone else (or generated by a model) and fresh test questions.
- Only the labelled cases count (unanswerable cases have no relevant section), so one case moves a metric by about 4 percentage points.
- Precision@k is lower for the ToC strategies: when the router has ranked the few really relevant sections, the remaining slots in the
  top k are filled with neighbouring sections. That is the precision/recall trade-off again.
- "Superseded retrieved rate" counts how often *any* 2025 appendix section appears in the top k. Lower is safer, but our prompt v2 already
  handles superseded excerpts — so a lower rate is a second line of defence, not a guarantee.

## Worked example — config D end to end

[[DATA:config_d]]

## Common mistakes

- Calling our router "STAIR" or "the STAIR model". It is STAIR-*inspired*: no fine-tuning, no generated text.
- Expecting a zero-shot LLM plus a ToC to beat BM25 — the paper shows the opposite.
- Tuning synthetic questions until the benchmark looks good (that is leakage by the back door).
- Claiming a retrieval improvement must improve answers. If answers were already right (B: 28/28), better ranking may change nothing — or a single string-matching quirk can decide the result.

## Check yourself

**Q9.1** What does "generative retrieval" mean?
**Q9.2** Why do zero-shot Haiku and Mistral do worse than BM25 in the paper?
**Q9.3** Name two differences between STAIR and our STAIR-inspired router.
**Q9.4** Why might our router's benchmark gain be optimistic?

# 10 · LLMOps

<div class="one" markdown="1">
**In one line:** LLMOps is the discipline of versioning, evaluating, tracking, gating, deploying and monitoring LLM applications, so every change is measured before and after release.
</div>

## Why we need it

In an LLM application many things change that are not code: prompts, model versions (providers retire models), retrieval settings,
documents, and prices. Each can silently break behaviour. LLMOps puts every such change through the same loop.

## How it works

| | DevOps | MLOps | LLMOps |
|---|---|---|---|
| What you ship | code | models you **train** | applications built on models you usually **don't train** |
| What changes | source code | data, features, training runs | prompts, retrieval, documents, provider model versions |
| How you test | unit / integration tests (exact outputs) | metrics on held-out data | labelled eval sets, rule metrics, LLM judges, human review |
| Main risks | bugs, outages | data drift, model decay | hallucination, outdated sources, prompt regressions, token cost, quotas |
| Typical artefacts | builds, containers | datasets, model weights | prompt files + hashes, configs, run files, traces |

[[FIG:llmops_loop]]

### Versioning — the fingerprint

Every run records exactly what produced it: the **prompt hash**, the configuration, the **model IDs**, and the **dataset version**.
A **SHA hash** (SHA = Secure Hash Algorithm; we keep the first 12 hexadecimal characters of SHA-256) changes if one character of the file
changes — version names can lie, hashes cannot. Prompt hashes: v1 `d114f800a78f`, v2 `85c13f5a2c0b`, v3 `777a4bd1236a`.

[[DATA:fingerprint]]

### Experiment tracking

Each evaluation is saved as a **run file** (JSON, the source of truth, committed to git and diff-able) and logged to **MLflow** (an open-source
tracking tool with a web UI) in the experiment **"RAGOps Lab — Nimbus HR"** (local SQLite database `mlflow.db`, no server needed).
`python -m ragops.compare runA runB` lists configuration differences, metric changes and which cases flipped.

### Tracing

A **trace** is the full record of *one* request: what came in, what was retrieved, what was sent to the model, what came back,
how long each step took and how many tokens it used. One request = one trace; the steps inside are **spans**. Ours are written
to `runs/traces/requests.jsonl` (one JSON line per request) and, when enabled, to MLflow tracing.

[[FIG:trace]]

### Monitoring

**Monitoring** watches trends over many requests after release. Evaluation decides *before* release; tracing explains *one*
request; monitoring watches *all* of them.

[[FIG:monitoring]]

### Tokens and cost

Cost = input tokens × input price + output tokens × output price. Providers report token counts with each response
(`usage_metadata`); prices are in `configs/pricing.yaml` (USD per 1 million tokens, paid tier, checked 2026-10-27; unknown prices are
"unavailable", never guessed). Free-tier calls are not billed; the figures show what the same traffic would cost on the paid tier.

[[DATA:cost_table]]

### Quotas: RPM and RPD

Providers limit **RPM (requests per minute)** and **RPD (requests per day)**. On the free tier we observed about **15 RPM** and roughly
130 requests per day for the generator. When a limit is hit, the API returns error **429** ("too many requests").

[[DATA:quota_run]]

### Provenance: live vs cache

**Provenance** says where a response came from. `live` = called the API now; `cache` = replayed from a recorded *real* response
(same request, recorded earlier, stored in `runs/cache/`); `mixed` = some of each. Replays keep the original latency, tokens and
timestamp, and are always labelled — a replay is never presented as a fresh run.

## Worked example

Config C was proposed to save money. Measured: input tokens per case fell from about 820 (B) to about 197 (C). The evaluation showed
the price of that saving: last year's leave and expense rules came back (X01, X04). Without the loop — version, evaluate, gate — that
change would have shipped.

## Common mistakes

- Editing a prompt in place and deploying without re-running the evaluation.
- Using a model alias that silently moves to a new version.
- Storing traces with real personal data and no retention or access rules.
- Reading one run's latency as the truth (free-tier latency is noisy).

## Check yourself

**Q10.1** Name the four items of the versioning fingerprint.
**Q10.2** What is the difference between tracing and monitoring?
**Q10.3** What do RPM and RPD stand for, and what happened when C's first run hit the RPM limit?

# 11 · Release gate and CI/CD

<div class="one" markdown="1">
**In one line:** a release gate is an automatic PASS / FAIL / INCONCLUSIVE decision on whether a candidate may replace the approved version, run on every change by CI.
</div>

## Why we need it

Humans forget to run evaluations and wave changes through on Friday afternoons. A gate makes the decision automatic, written
down, and the same every time. **CI/CD (Continuous Integration / Continuous Delivery)** runs it on every push and pull request.

## How it works

The rules live in `configs/gate.yaml`:

| Rule | Threshold | Compared with |
|---|---|---|
| Abstention accuracy | ≥ 90% | absolute |
| Every gate-critical (outdated-policy trap) case passes | all 4 | absolute |
| Correctness drop | ≤ 5 percentage points (pp) | approved reference (B) |
| Recall@k drop | ≤ 5 pp | approved reference |
| Error rate | ≤ 5% | absolute |
| Evidence valid? | error rate ≤ 25%, same dataset version | otherwise INCONCLUSIVE |

**pp (percentage points)**: the plain difference between two percentages. 80% → 74% is a drop of 6 pp (but 7.5% in relative terms).
With 28 cases, one case ≈ 3.6 pp — these thresholds are sized for a teaching dataset.

**Exit codes** (the number a program returns to the operating system): **0 = PASS**, **1 = FAIL**, **2 = INCONCLUSIVE**. CI treats any non-zero
exit code as red, so INCONCLUSIVE blocks a release too: "we could not measure" must never become "it's fine".

[[FIG:gate_tree]]

## Worked example — the real gate decisions

Built from `runs/demo/gate-*.json`:

[[DATA:gate_compare]]

Note C's pass rate is 71.4% — a single "pass rate ≥ 70%" rule would have let it through. The trap rule catches what the average hides.

## CI with GitHub Actions

[[FIG:ci_flow]]

The workflow `.github/workflows/release-gate.yml` has two jobs: **unit tests** (pytest, no API key) and the **release gate** (needs the tests to pass).
Pull request **#1 "Reduce LLM spend"** (branch `teammate/cost-cut`) sets the candidate to the real C run: **unit tests ✓ green, release gate ✗ red**
(exit code 1). That is the key lesson: the *code* is fine; the *behaviour* got worse — only an evaluation can see that.

**Why CI has no API key.** CI re-checks *committed* run files produced by real Gemini runs locally. The local run produced the *evidence*; CI verifies
the *decision*. It is free, fast, and there is no secret to leak. (A team with budget would add the key as a repository secret and re-run the evaluation in CI.)

## Common mistakes

- One aggregate threshold for everything.
- Letting "could not measure" pass.
- Gating on an uncalibrated LLM judge.
- Fixing a FAIL by loosening the threshold instead of reading the failing cases.

## Check yourself

**Q11.1** What are the three exit codes and why is INCONCLUSIVE non-zero?
**Q11.2** On PR #1 the unit tests were green. Why did the gate still fail?
**Q11.3** What is a percentage point?

# 12 · The tools landscape

<div class="one" markdown="1">
**In one line:** many tools package the ideas of this session; know what each is for, and remember the ideas matter more than the tool.
</div>

## Why we need it

Interns will meet these names at work. You should be able to place each one on the LLMOps loop.

## How it works

| Tool | What it is | Where it fits |
|---|---|---|
| **Ragas** | open-source Python library of RAG metrics (faithfulness, context precision/recall, answer relevancy…), mostly LLM-judged | Evaluate |
| **DeepEval** | open-source evaluation framework that feels like pytest; many LLM-judge metrics | Evaluate, CI |
| **OpenAI Evals** | open-source framework and registry for writing evals (OpenAI's platform also offers hosted evals) | Evaluate |
| **LangSmith** | hosted platform from the LangChain team: tracing, datasets, evaluations, prompt management | Trace, Evaluate |
| **Langfuse** | open-source LLM observability: tracing, prompt management, evaluations, cost tracking | Trace, Monitor, Evaluate |
| **Arize Phoenix** | open-source observability and evaluation, built on OpenTelemetry tracing | Trace, Evaluate |
| **MLflow** | open-source experiment tracking, model registry, and GenAI tracing/evaluation | Track, Trace |
| **Weights & Biases** | experiment tracking and dashboards; its Weave product traces LLM apps | Track, Trace |

[[FIG:tools]]

**What RAGOps Lab uses instead, and why.** Core metrics are implemented in about 200 lines (`ragops/metrics.py`) so that every number can
be recomputed by hand from a run file — ideal for teaching, and no fragile framework dependency. Tracking uses JSON run files + MLflow (local,
no Docker). The gate is our own small script. At work, you would likely adopt one of the tools above; the concepts transfer directly.

## Common mistakes

- Adopting a tool before knowing which failure you want to measure.
- Trusting a tool's built-in LLM-judged metric without calibrating it.

## Check yourself

**Q12.1** Which tools are mainly about tracing?
**Q12.2** Why did this project write its own metrics?

# 13 · Glossary, cheat sheet and likely intern questions

## A–Z glossary

| Term | Full form | One-line meaning |
|---|---|---|
| Abstention | — | declining to answer when the documents do not support an answer |
| API | Application Programming Interface | a way for one program to call another (we call Gemini over its API) |
| APX-0 … APX-5 | Appendix sections | the superseded 2025 policies in our handbook |
| BM25 | Best Matching 25 (Okapi BM25) | word-based ranking with term saturation (k1) and length normalisation (b) |
| Cache (replay) | — | recorded real responses replayed instead of calling the API again |
| CI/CD | Continuous Integration / Continuous Delivery | automatically test (and release) every change |
| Chunk | — | a piece of a section, the unit that is retrieved |
| Citation validity | — | every cited section exists and was actually retrieved |
| Constrained decoding | — | restricting a model's output to a list of valid strings (STAIR: valid leaf titles) |
| Context precision / recall | — | other names for Precision@k / Recall@k on retrieved context |
| Context window | — | maximum number of tokens a model can read and write in one request |
| Correctness | — | answered and all required facts present |
| Cosine similarity | — | angle-based similarity of two vectors (1 = same direction) |
| DCG / IDCG / nDCG | (Normalized) Discounted Cumulative Gain / Ideal DCG | rank-aware relevance score with a log2(rank + 1) discount |
| Dense retrieval | — | search by embedding vectors (semantic search) |
| DPR | Dense Passage Retrieval | an embedding-based retriever family (paper baseline uses NV-Embed-v2) |
| DSI | Differentiable Search Index | a model fine-tuned to generate document IDs (no ToC) |
| Distractor | — | a trap case where a misleading (2025) section looks relevant |
| Embedding | — | a vector of numbers representing the meaning of a text (ours: 768 numbers) |
| Error rate | — | share of cases whose request failed (API error, timeout, quota, bad JSON) |
| Exit code | — | number a program returns: 0 PASS, 1 FAIL, 2 INCONCLUSIVE |
| Faithfulness | — | every claim supported by the retrieved excerpts (judge metric) |
| False premise | — | a question that assumes something untrue ("the four-day work week") |
| Fine-tuning | — | further training a model on task-specific examples |
| Gate-critical | — | a case that must pass for the release gate to pass |
| Generative retrieval | — | the model generates a document identifier instead of searching an index |
| Golden dataset | — | fixed, labelled evaluation cases |
| Hallucination | — | confident text not supported by facts (STAIR: predicting an invalid, non-leaf ID) |
| Hash (SHA) | Secure Hash Algorithm | short fingerprint of exact content; changes if one character changes |
| Hybrid search | — | combining lexical and semantic retrievers (we fuse with RRF) |
| IDF | Inverse Document Frequency | log(N / df): rare words get more weight |
| JSON | JavaScript Object Notation | simple text format for structured data |
| Leaf (ToC) | — | a ToC entry with no sub-sections |
| Legacy contamination | — | a superseded 2025 value appears in the answer (diagnostic) |
| LLM | Large Language Model | a large neural network that predicts the next token |
| LLM-as-a-judge | — | a second LLM grades answers with a rubric |
| LLMOps | Large Language Model Operations | operating LLM apps: version, evaluate, track, gate, deploy, monitor |
| LoRA | Low-Rank Adaptation | cheap fine-tuning by training small add-on matrices (STAIR: r = 16, α = 32) |
| MLflow | — | open-source experiment tracking and tracing tool |
| MLOps | Machine Learning Operations | operating models you train: data, training, deployment, drift |
| MRR | Mean Reciprocal Rank | average of 1 ÷ rank of the first relevant result |
| p50 / p95 | 50th / 95th percentile | half of requests are faster than p50; 95% faster than p95 |
| pp | percentage points | plain difference between two percentages |
| PII | Personally Identifiable Information | data that identifies a person; must be protected in traces |
| Precision@k | — | relevant retrieved items ÷ k |
| Prompt / system prompt | — | all text sent to the model / the developer's role-and-rules part |
| Provenance | — | where a response came from: live, cache or mixed |
| Quota (429) | — | a provider's usage limit; HTTP error 429 = too many requests |
| RAG | Retrieval-Augmented Generation | retrieve relevant passages, then generate an answer from them |
| Recall@k / Recall@1 | — | was the evidence in the top k / the very first result? |
| Reference run | — | the approved run the gate compares against (B) |
| RPM / RPD | Requests Per Minute / Requests Per Day | provider rate limits (free tier ~15 RPM observed) |
| RRF | Reciprocal Rank Fusion | merge rankings by Σ 1/(60 + rank) |
| Span | — | one step inside a trace (retrieve, generate) |
| STAIR | STructure Aware Information Retriever | IBM's ToC-based generative retriever (arXiv:2609.03874) |
| Structured output | — | model output in a fixed format (our JSON contract) |
| Synthetic questions | — | artificially written questions used to train or describe sections |
| Temperature | — | sampling setting: low = predictable, high = varied |
| TF / TF-IDF | Term Frequency / TF–Inverse Document Frequency | word-count × rarity scoring |
| ToC | Table of Contents | a document's hierarchy of chapters and sections |
| Token | — | the unit an LLM reads and writes (word or word-piece) |
| top-k | — | the k best-ranked retrieved items sent to the model |
| Trace | — | full record of one request |
| Vector | — | a list of numbers (an embedding) |
| Zero-shot | — | using a model on a task without training examples for it |

<div class="cheat" markdown="1">

## One-page cheat sheet

**Story:** A recites the 2025 LE-9 encashment procedure (F01) → 28 labelled cases locate failures → B (hybrid + grounded prompt + titles) passes 28/28 → C (top-1, one-line prompt) is blocked by the gate in CI → STAIR-inspired D tests document structure.

[[DATA:cheat_numbers]]

**Metrics:** Precision@k = relevant ÷ k · Recall@k = evidence found? · Recall@1 = evidence first? · MRR = 1 ÷ rank of first relevant · nDCG = DCG ÷ IDCG, discount log2(rank + 1) · Correctness = answered + all required facts · Abstention = answered/declined correctly · Faithfulness (judge) = supported by excerpts — *faithful ≠ correct*.

**Search:** TF-IDF = TF × log(N/df) · BM25 = TF-IDF + saturation (k1) + length normalisation (b) · Embeddings = cosine of 768-D vectors · RRF = Σ 1/(60 + rank).

**Gate (`configs/gate.yaml`):** abstention ≥ 90% · all trap cases pass · correctness and Recall@k drop ≤ 5 pp vs B · error rate ≤ 5% · error rate > 25% or different dataset → INCONCLUSIVE · exit 0 / 1 / 2.

**STAIR (arXiv:2609.03874):** ToC + Mixtral synthetic questions → Mistral-Instruct-v0.2 + LoRA → generate leaf title, constrained decoding · SearchTome 18 books / 6 domains · R@1 82.6 vs DSI 76.9, BM25 59.5, zero-shot Haiku 45.6 · ours is STAIR-*inspired*, zero-shot, with a superseded-chapter prior.

**Loop:** version → evaluate → track → gate → deploy → trace & monitor → failures become cases.
</div>

## Likely intern questions (with short answers)

**1. Why not just test a few questions by hand?** One answer proves nothing about the next. Config A passed 25 of 28 cases and still explained a policy discontinued on 1 January 2026.

**2. What is RAG, in one sentence?** Search your own documents first, then ask the model to answer using only what was found, with citations.

**3. Why did the bot read last year's policy?** The 2025 appendix uses the same words as the question ("encash"), so search ranked it first, and A's prompt had no rule and no titles to recognise it as old.

**4. Why not delete old documents?** You often cannot (retention, history questions) and will miss copies. Mark them, show titles, add rules, and test with trap cases.

**5. Which metric matters most?** Start with Recall@k — if the evidence never reaches the model nothing else matters — then correctness and abstention.

**6. Precision went up for C. Isn't that good?** No: with one excerpt the *share* of relevant text rose (38.3% → 73.9%) while the evidence was often missing (recall 100% → 63.0%).

**7. What is the difference between MRR and nDCG?** MRR only looks at the first relevant item; nDCG scores all relevant items with a log discount and compares with the perfect order.

**8. What is a false-premise question?** One that assumes something untrue, like "How do I apply for the four-day work week?" The right behaviour is to correct it.

**9. Why use another LLM as a judge at all?** It catches invented facts and helps rank which answers a human should read first. It is not reliable enough to decide releases.

**10. How can a "faithful" answer be wrong?** If retrieval returned last year's policy, repeating it faithfully is still wrong — C's "18 days" was rated supported.

**11. Is string matching too simple?** It is transparent and repeatable, but misses paraphrases (C's F05) and can pass mixed answers (A's X04). Read failures; add variants; consider a calibrated judge.

**12. What is STAIR?** IBM's retriever that fine-tunes an LLM to read a book's Table of Contents and generate the title of the section that answers the question.

**13. Is our config D the STAIR model?** No. It is STAIR-inspired: a zero-shot router over our ToC with hand-written synthetic questions, fused with BM25 and embeddings. No fine-tuning.

**14. Why did zero-shot LLMs do worse than BM25 in the paper?** Without training on the book's questions, a general model guesses poorly which leaf holds the answer; STAIR's fine-tuning teaches that mapping.

**15. What is the difference between MLOps and LLMOps?** MLOps manages models you train; LLMOps manages apps on models you usually don't train, where prompts, retrieval, provider models and token costs change.

**16. What should we version?** The prompt (with a hash), the configuration, exact model IDs, and the dataset version. Every run records all four.

**17. Why does INCONCLUSIVE block a release?** "We could not measure" must never become "it's fine". C's first run lost 21 of 28 cases to the per-minute quota.

**18. Why doesn't CI call the model?** To keep the key out of the repository and CI free and fast. CI re-checks committed evidence from real runs.

**19. Why does Gemini answer differently each time?** Models sample tokens; Gemini 3 runs at temperature 1.0. That is why we use many cases and record responses.

**20. Did you fake any results?** No. Every response is a real Gemini call; replays are recorded real responses, labelled as such.

**21. Does passing the gate mean production-ready?** No. It means it passed the failure modes we wrote down. Production needs monitoring, more data, security review and a loop that turns new failures into cases.

**22. Which tool would you use at work?** It depends: DeepEval or Ragas for evaluation, Langfuse/LangSmith/Phoenix for tracing, MLflow or W&B for tracking. The concepts are the same.

# Appendix A · Answers to "Check yourself"

**Q1.1** The unit an LLM reads and writes (a word or part of a word). Cost, speed and the context-window limit are counted in tokens.
**Q1.2** The system prompt is written by the developer and sets the role and rules; the user question is what the employee asks. Both are sent together.
**Q1.3** So code can reliably read fields such as `answerable` and `citations`, and score them automatically.

**Q2.1** Ingest → split into sections → chunk → embed → index.
**Q2.2** Chunk IDs change with chunk size/overlap; section IDs are stable, so configs with different chunking are scored against the same truth.
**Q2.3** Similarity measures topic, not date. The old and new policies look equally relevant, so search alone cannot keep the old one out.

**Q3.1** "The" appears in nearly every document, so df ≈ N and IDF = log(N/df) ≈ 0 (it is usually removed as a stop word anyway).
**Q3.2** k1: how quickly repeated words stop adding score (saturation). b: how much long documents are penalised (length normalisation).
**Q3.3** 1/(60+2) + 1/(60+3) = 0.016129 + 0.015873 = 0.03200.

**Q4.1** It is the only section using the word "encash", it is short, and it is written like the question.
**Q4.2** Any two of: titles in the context (it can see "2025 Policy (Superseded)"); prompt v2's rules; top-5 instead of top-3 (HR-10 reaches the context); hybrid retrieval.
**Q4.3** Old copies exist elsewhere, history questions are legitimate, and future years will create new superseded versions — you need marking, rules and tests.

**Q5.1** Outputs are free text (no single exact expected string), they vary between runs, and a fluent answer can be wrong without any error.
**Q5.2** Required facts must appear in a correct answer; forbidden facts are superseded 2025 values whose presence flags legacy contamination.
**Q5.3** Labels point at handbook sections and facts. If the handbook changes, the labels may no longer be right, so results are not comparable.

**Q6.1** Precision@3 = 1/3 = 0.33; Recall@3 = 1; MRR = 1/2 = 0.5; nDCG@3 = (1/log2 3) / 1 = 0.631.
**Q6.2** MRR, nDCG and Recall@1.
**Q6.3** It rose because only one excerpt is retrieved, not because search improved; recall fell from 100% to 63.0%, so the evidence was often missing.

**Q7.1** Faithfulness = supported by the retrieved excerpts; correctness = matches the labelled truth. C's "18 days" (X01) is faithful to APX-1 but wrong for 2026.
**Q7.2** It is uncalibrated, can be wrong (rated B's correct M03 only partially supported), costs calls and can hit rate limits.
**Q7.3** False negative: C's F05 correct correction scored FAIL. False positive: A's X04 answer mixing 90 and 45 days scored correct.

**Q8.1** top-k (5 → 1) and the prompt (v2 → v3 one line).
**Q8.2** Retrieval: Recall@3 for M04 was 0.5 — HR-01 (the 30-day rule) was never retrieved.
**Q8.3** A → B changed several things at once (strategy, chunking, k, prompt, context format), so the effect cannot be attributed to one change.

**Q9.1** The model generates a document identifier (STAIR: a leaf title) instead of ranking documents by searching an index.
**Q9.2** They were not trained on the books' questions; seeing the ToC alone is not enough to know where answers live. Fine-tuning on synthetic questions provides that.
**Q9.3** Any two of: no fine-tuning (zero-shot); hand-written instead of Mixtral-generated synthetic questions; outputs a ranking of real IDs instead of generating a title; adds a superseded-chapter prior; fused with BM25 and embeddings.
**Q9.4** The synthetic questions were written by the same people who wrote the test questions, so they may share wording and intent even without copying; and the dataset is small.

**Q10.1** Prompt hash, configuration, model IDs, dataset version.
**Q10.2** Tracing records one request in detail; monitoring watches trends across many requests over time.
**Q10.3** Requests per minute / requests per day. With 4 parallel workers, 21 of 28 cases failed with quota errors (75%), so the gate returned INCONCLUSIVE; re-running with one worker succeeded.

**Q11.1** 0 PASS, 1 FAIL, 2 INCONCLUSIVE. Non-zero so CI turns red: missing evidence must not count as a pass.
**Q11.2** Unit tests check the code, which was fine; the gate checks behaviour on labelled cases, which got worse (traps X01/X04, correctness and recall drops).
**Q11.3** The plain difference between two percentages: 100% → 66.7% is a 33.3 pp drop.

**Q12.1** LangSmith, Langfuse and Arize Phoenix (MLflow and W&B Weave also trace).
**Q12.2** Transparency (every number can be recomputed by hand), no fragile framework dependency, and it suits teaching.

<h1 class="nobreak">Appendix B · Sources</h1>


- Project files: `README.md`, `docs/CONCEPT_GUIDE.md`, `docs/METRICS_GUIDE.md`, `docs/LIMITATIONS.md`, `configs/*.yaml`, `prompts/*.txt`, `data/handbook/*`, `data/evaluation/hr_eval.jsonl`, `runs/demo/*.json`, `runs/retrieval/benchmark.json`, `ragops/*.py`.
- Kumar, Pulivarthi, Kumar, Sen, Bhat, Joshi. *STAIR (STructure Aware Information Retriever): A novel dataset and LLM based retriever for document structure augmentation.* arXiv:2609.03874 (v1 3 Sep 2026, v2 13 Oct 2026), CC BY 4.0.
- Cormack, Clarke & Büttcher. *Reciprocal Rank Fusion outperforms Condorcet and individual rank learning methods.* SIGIR 2009.
- Robertson & Zaragoza. *The Probabilistic Relevance Framework: BM25 and Beyond.* 2009.
- Gemini API documentation (models, pricing, rate limits, embeddings): https://ai.google.dev/gemini-api/docs
- Hamel Husain. *Your AI Product Needs Evals* (2024): https://hamel.dev/blog/posts/evals/
