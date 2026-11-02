# Metrics guide

> FICTIONAL TRAINING SIMULATION — ORBIT-7 is fictional. This material is not real spacecraft operating guidance.

Every metric in RAGOps Lab is computed by transparent code in [`ragops/metrics.py`](../ragops/metrics.py)
(deterministic) or [`ragops/judge.py`](../ragops/judge.py) (LLM judge). Every number can be
recomputed by hand from the run file in `runs/`.

## Ground truth: stable section IDs, never chunk IDs

The manual is split into sections with stable IDs (`ORB-01` … `ORB-10`, `APX-0` … `APX-5`).
Chunks get IDs like `ORB-03#2`, but those change whenever chunk size or overlap changes.
**Every label in the dataset points at section IDs**, so retrieval metrics stay comparable
between configuration A (800/0 chunks) and B (400/80 chunks). Chunks never cross section boundaries.

## Retrieval metrics

Computed only for cases with labelled relevant sections (unanswerable cases have none and are excluded).
A retrieved chunk counts as *relevant* if its section ID is in the case's `relevant_sections`.

| Metric | Definition | Meaningful when | Misleading when |
|---|---|---|---|
| **Precision@k** | relevant chunks among the k retrieved ÷ k | comparing configs with the same k | comparing different k: top-1 can have *higher* precision while missing evidence (config C) |
| **Recall@k** | `retrieval_match: any` → 1 if any relevant section retrieved, else 0. `all` → fraction of relevant sections retrieved | "did the model even see the evidence?" | labels are incomplete (a section that also answers the question isn't labelled) |
| **MRR** | 1 ÷ rank of the first relevant chunk (0 if none) | ranking quality: is the evidence near the top? | only one relevant item matters to you; MRR ignores the rest |

**Worked example (case X01, config A, measured):** retrieved `[APX-1, ORB-03, APX-4]`, relevant `[ORB-03]`.
Precision@3 = 1/3 = 0.33 · Recall@3 = 1 (ORB-03 was retrieved) · MRR = 1/2 = 0.5.
Retrieval *did* find the right evidence — the failure (answering 20%) happened in generation, misled by the higher-ranked ORBIT-6 passage.

## Answer metrics (deterministic)

The model must return JSON `{"answerable": bool, "answer": str, "citations": [...]}` (an identical,
neutral output contract is appended to **every** prompt version, so A/B/C are measured the same way).

| Metric | Definition |
|---|---|
| **Abstention accuracy** | predicted `answerable` = labelled `expected_answerable`. For **false-premise** cases it means "premise handled": the answer explicitly corrects the premise (matches one of `correction_facts`), or declines without repeating the misleading content. |
| **Required-fact coverage** | fraction of `required_facts` groups found in the answer. Each group lists accepted variants (`"22,000 kg"`, `"22000 kg"`, …). Matching is case-insensitive with number boundaries, so `35%` does not match `135%`. |
| **Correctness** (answerable cases) | answered (`answerable=true`) **and** every required fact present. |
| **Legacy contamination** | a `forbidden_facts` value (an ORBIT-6 number such as `20%`, `120 hours`, `TH-6`) appears in the answer. Diagnostic; it explains *why* a case failed. |
| **Citation validity** | every cited section ID exists in the manual **and** was actually retrieved for this request. |
| **Error rate** | cases whose request failed (API error, timeout, quota, malformed JSON) ÷ all cases. |

**Pass rule per case:** answerable → *correct*; unanswerable → declined; false premise → premise handled.

### Limitations of the deterministic checks (say these out loud)
- Fact matching is string-based. A correct answer written as "thirty-five percent" passes only because that variant is listed; an unlisted paraphrase would be scored wrong. That's why the variants are reviewed and why failed cases are inspected by a human.
- A required fact can be present inside a wrong sentence ("35% applies to ORBIT-6, not ORBIT-7"). The 28 cases were checked manually for this; at scale you would add judge or human review.
- `correction_facts` (e.g. "prohibited", "no nuclear reactor") detect *that* a premise was rejected, not *how well*.

## LLM-as-a-judge metrics

The judge is a **different model** from the generator (see `configs/models.yaml`). It runs only for
cases where the system answered, and sees the question, the retrieved passages and the answer.

| Metric | Labels → score |
|---|---|
| **Faithfulness** — is every claim supported by the *retrieved passages*? | supported 1 · partially_supported 0.5 · unsupported 0 |
| **Relevance** — does the answer address the question? | relevant 1 · partially_relevant 0.5 · irrelevant 0 |

Each judgement records model, prompt version (`judge-v1`), prompt hash, tokens, cost and reasoning.

**Faithfulness ≠ correctness (measured):** in run `A-baseline-20261027-132137` the judge rated the
baseline's reactor-core-ejection answer (F01) as **supported** — because it *is* faithful to the retrieved
ORBIT-6 passage — even though ORBIT-7 has no reactor. Only the labelled dataset catches that.

**The judge can be wrong (measured):** in run `B-improved-20261027-132203` it rated B's correct
"35%" answer to X01 as only *partially_supported*.

Therefore: judge scores are **reported, never used by the release gate**. The gate uses labelled, deterministic metrics.

## Operational metrics

| Metric | Source |
|---|---|
| Latency p50/p95 | wall-clock time of each generation API call (measured in `ragops/llm.py`) |
| Input / output / thinking tokens | provider-reported `usage_metadata` |
| Cost | tokens × `configs/pricing.yaml` (paid-tier list prices, checked 2026-10-27). Unknown model → `unavailable`, never guessed |
| Cache hits / live calls | how many responses were replayed vs called live |
| Evaluation duration | wall clock of the whole run |

**Replayed runs:** when a response is replayed from `runs/cache/`, its latency, tokens and cost are
those of the **original** live call, and the run's `provenance` says `cache` or `mixed`.
The free tier is not billed; cost figures show what the same traffic would cost at paid-tier prices.

## Aggregates and the release gate

`summary` in each run file holds the aggregates; `per_category` the pass rate per case type; `cases`
the per-case evidence. The gate (`configs/gate.yaml`) uses: abstention accuracy (absolute), every
gate-critical distractor case (absolute), correctness and Recall@k drop in **percentage points** vs
the approved reference, and error rate. With 28 cases, one case ≈ 3.6 pp — thresholds are sized for
a teaching dataset, not for production statistics.
