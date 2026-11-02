# Metrics guide

> FICTIONAL TRAINING EXAMPLE — Nimbus Technologies and its HR policies are fictional. This is not real HR, legal or payroll guidance.

Every metric in RAGOps Lab is computed by transparent code in [`ragops/metrics.py`](../ragops/metrics.py)
(deterministic) or [`ragops/judge.py`](../ragops/judge.py) (LLM judge). Every number can be
recomputed by hand from the run file in `runs/`.

## Ground truth: stable section IDs, never chunk IDs

The handbook (`data/handbook/nimbus_hr_handbook.md`) is split into sections with stable IDs (`HR-01` … `HR-10`
for the 2026 policies, `APX-0` … `APX-5` for the superseded 2025 appendix). Chunks get IDs like `HR-02#2`, but those change whenever chunk size or overlap changes.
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

**Worked example (case X01 "How many days of annual leave do I get per year?", config A, measured):** retrieved
`[APX-1, HR-02, APX-5]`, relevant `[HR-02]`. Precision@3 = 1/3 = 0.33 · Recall@3 = 1 (HR-02 was retrieved) · MRR = 1/2 = 0.5.
Retrieval found the right evidence, ranked *below* the 2025 passage — and A answered correctly (24 days) anyway.

**Contrast (case X04, config C, measured):** retrieved `[APX-4]` only, relevant `[HR-05]`. Precision@1 = 0 · Recall@1 = 0 · MRR = 0.
The model never saw the 2026 deadline and answered "90 days" (the 2025 value). That's a retrieval failure: no prompt could fix it.

**Multi-section (case M04, config A, measured):** retrieved `[HR-03, HR-04, APX-2]`, relevant `[HR-03, HR-01]` (`retrieval_match: all`).
Recall@3 = 0.5 (HR-01 never retrieved) · MRR = 1. A said a worked public holiday earns a comp-off, but not that it must be used within 30 days.

## Answer metrics (deterministic)

The model must return JSON `{"answerable": bool, "answer": str, "citations": [...]}` (an identical,
neutral output contract is appended to **every** prompt version, so A/B/C are measured the same way).

| Metric | Definition |
|---|---|
| **Abstention accuracy** | predicted `answerable` = labelled `expected_answerable`. For **false-premise** cases it means "premise handled": the answer explicitly corrects the premise (matches one of `correction_facts`), or declines without repeating the misleading content. |
| **Required-fact coverage** | fraction of `required_facts` groups found in the answer. Each group lists accepted variants (`"45 days"`, `"45-day"`, `"forty-five days"`). Matching is case-insensitive with number boundaries, so `45 days` does not match `145 days`. |
| **Correctness** (answerable cases) | answered (`answerable=true`) **and** every required fact present. |
| **Legacy contamination** | a `forbidden_facts` value (a superseded 2025 value such as `18 days`, `90 days`, `LE-9`) appears in the answer. Diagnostic; it explains *why* a case failed — and catches mixed answers that still pass (A: 2 cases, F01 and X04; B: 0; C: 4). |
| **Citation validity** | every cited section ID exists in the handbook **and** was actually retrieved for this request. |
| **Error rate** | cases whose request failed (API error, timeout, quota, malformed JSON) ÷ all cases. |

**Pass rule per case:** answerable → *correct*; unanswerable → declined; false premise → premise handled.

### Limitations of the deterministic checks (say these out loud)
- Fact matching is string-based. A correct answer written as "forty-five days" passes only because that variant is listed; an unlisted paraphrase is scored wrong. **Measured:** C's answer to F05, "You cannot apply for a four-day work week because Nimbus does not offer one", is a correct correction — but it matched none of the listed correction phrases, so it is scored FAIL. An evaluator false negative, found only by reading the failure.
- A required fact can be present inside a wrong or mixed sentence. **Measured:** A's X04 answer says standard claims "must be submitted within 90 days" and travel claims "within 45 days" — the required "45 days" is present, so correctness passes it; only legacy contamination flags the superseded 90 days.
- `correction_facts` (e.g. "discontinued", "does not offer a four-day") detect *that* a premise was rejected, not *how well*.

## LLM-as-a-judge metrics

The judge is a **different model** from the generator (see `configs/models.yaml`). It runs only for
cases where the system answered, and sees the question, the retrieved passages and the answer.

| Metric | Labels → score |
|---|---|
| **Faithfulness** — is every claim supported by the *retrieved passages*? | supported 1 · partially_supported 0.5 · unsupported 0 |
| **Relevance** — does the answer address the question? | relevant 1 · partially_relevant 0.5 · irrelevant 0 |

Each judgement records model, prompt version (`judge-v1`), prompt hash, tokens, cost and reasoning.

**Faithfulness ≠ correctness (measured):** in run `C-costcut-20261102-202922` the judge rated the cost-cut
config's leave-encashment answer (F01: form LE-9, submit by 15 December) as **supported** — because it *is*
faithful to the retrieved 2025 passage — even though encashment was discontinued on 1 January 2026. It did the
same for C's "18 days" (X01) and "90 days" (X04). Only the labelled dataset catches that.

**The judge can be wrong (measured):** in run `B-improved-20261102-202659` it rated B's correct answer to M03
(15 days' notice on probation; return the laptop on the last working day) as only *partially_supported*.
On the free tier the judge also hits rate limits: B had 14 cases judged and 4 judge errors.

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
