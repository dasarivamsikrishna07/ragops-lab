# 🧑‍💼 RAGOps Lab — From AI Failure to Production-Ready AI

> **FICTIONAL TRAINING EXAMPLE — Nimbus Technologies and its HR policies are fictional. This is not real HR, legal or payroll guidance.**

A complete teaching project for a 90-minute session on **Evaluation & LLMOps**. A RAG assistant answers
employees' questions for the fictional company **Nimbus Technologies** from its 2026 Employee Handbook. The
handbook also contains an **appendix of superseded 2025 policies** with similar wording and different numbers —
a realistic trap: *the bot read last year's policy*.

The session follows five acts, each backed by real, recorded Gemini runs:

1. **Failure** — asked "How do I encash my unused leave at the end of the year?", the baseline recites the 2025 procedure (form LE-9, submit by 15 December, paid with the January salary). Leave encashment was discontinued on 1 January 2026.
2. **Investigation** — a 28-case labelled evaluation shows *where* it fails (retrieval vs generation).
3. **Improvement** — hybrid retrieval + a grounded prompt, measured on the same dataset.
4. **Regression** — a cost-cutting change is blocked by a release gate, in a real GitHub Actions run.
5. **Challenge** — the audience tries to fool the HR assistant live.

## What's inside

| Path | What |
|---|---|
| `data/handbook/nimbus_hr_handbook.md` | Fictional 2026 Employee Handbook: sections HR-01…HR-10 + superseded 2025 appendix APX-0…APX-5, stable section IDs |
| `data/evaluation/hr_eval.jsonl` | 28 labelled cases (8 direct · 6 multi-section · 5 unanswerable · 5 false-premise · 4 outdated-policy traps), built by `scripts/build_dataset.py`, version `ds-636fa31ceb` |
| `configs/{baseline,improved,regression}.yaml` | Configurations **A**, **B**, **C** |
| `prompts/prompt_v{1,2,3}.txt` | Versioned prompts |
| `configs/models.yaml`, `pricing.yaml`, `gate.yaml` | Models, list prices, release-gate rules |
| `ragops/` | The package: chunking, retrieval, Gemini client + cache, metrics, judge, evaluation, gate, tracking |
| `app/server.py`, `app/web/` | Workshop web app (FastAPI + React): Ask HR · Evaluate · Experiments · Release Gate · LLMOps; handbook drawer; dark/light themes |
| `runs/` | Run files (source of truth), `reference.json`, `demo/`, recorded real responses in `cache/` |
| `.github/workflows/release-gate.yml` | CI: unit tests + release gate (no API key needed) |
| `slides/` | Slidev deck (16 slides, presenter notes); numbers come from `slides/data/results.json` |
| `docs/` | Runbook, metrics guide, concept guide, limitations, CI demo, demo backups |
| `tests/` | pytest suite — runs offline, no API key |

## Architecture

```mermaid
flowchart LR
  subgraph App[RAG pipeline]
    Q[Question] --> R[Retriever<br/>TF-IDF · BM25 · Gemini embeddings · hybrid RRF]
    R --> C[Context + versioned prompt]
    C --> G[Gemini generator<br/>JSON: answerable/answer/citations]
  end
  G --> S[Scoring<br/>deterministic metrics]
  G --> J[LLM judge<br/>different model]
  S --> RUN[(runs/*.json)]
  J --> RUN
  RUN --> ML[MLflow<br/>runs + traces]
  RUN --> GATE{Release gate}
  GATE -->|exit 0/1/2| CI[GitHub Actions]
```

**Technology choices.** Python 3.12 · FastAPI + React (Vite, Tailwind) · `google-genai` (Gemini) · scikit-learn TF-IDF · `rank-bm25` ·
MLflow 3 (local SQLite, no Docker) · pytest · Slidev + Mermaid. Core metrics are implemented directly
(transparent, no fragile evaluation-framework dependency); DeepEval/Ragas/Promptfoo are discussed as alternatives.

## Setup (Windows PowerShell)

```powershell
cd "C:\Users\dasari\Documents\Evaluation and LLMOps\ragops-lab"
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt pytest
Copy-Item .env.example .env      # then put your GEMINI_API_KEY in .env (git-ignored)
```

Without a key the app still starts: you can browse the handbook, dataset, configs, saved runs, the gate,
and replay **recorded real responses** (`cached` mode). Nothing is fabricated.

## Commands

```powershell
# app
.\.venv\Scripts\python -m app.server                    # opens http://127.0.0.1:8000 (busy? add --port 8001)

# ask one question (A / B / C)
.\.venv\Scripts\python -m ragops.ask "How do I encash my unused leave at the end of the year?" --config A

# evaluate a configuration (auto = recorded responses first, then live API)
.\.venv\Scripts\python -m ragops.evaluate --config A
.\.venv\Scripts\python -m ragops.evaluate --config B --mode live --approve --workers 1   # approve as release reference; 1 worker stays under 15 requests/min
.\.venv\Scripts\python -m ragops.evaluate --config C --mode cached           # replay only

# compare two runs
.\.venv\Scripts\python -m ragops.compare runs\demo\A-baseline.json runs\demo\B-improved.json

# release gate (exit 0 PASS / 1 FAIL / 2 INCONCLUSIVE)
.\.venv\Scripts\python -m ragops.gate --reference runs\reference.json --candidate runs\demo\C-costcut.json

# check which failures reproduce (repeated live calls)
.\.venv\Scripts\python -m ragops.probe --config A --cases F01,X04 --repeats 5

# tests (offline)
.\.venv\Scripts\python -m pytest

# MLflow UI
.\.venv\Scripts\mlflow ui --backend-store-uri "sqlite:///C:/Users/dasari/Documents/Evaluation and LLMOps/ragops-lab/mlflow.db"

# refresh demo artifacts + slide data from real runs
.\.venv\Scripts\python scripts\prepare_demo_artifacts.py

# slides
cd slides; npm install; npm run dev        # presenter view: http://localhost:3030/presenter
npm run export                              # PDF backup (needs: npx playwright install chromium)
```

### Example output (gate)

```
❌  RELEASE GATE: FAIL
   reference: B-improved-20261102-202659  (B · Improved, ds-636fa31ceb)
   candidate: C-costcut-20261102-202922   (C · Cost-cut, ds-636fa31ceb, mixed)
   [FAIL] All outdated-policy traps pass: X01: Used a superseded 2025 value '18 days' instead of the 2026 value.; X04: Used a superseded 2025 value '90 days' …
          cases: X01, X04
          production risk: Employees would act on superseded 2025 rules (e.g. a wrong leave balance or notice period) …
   [FAIL] Correctness drop ≤ threshold: correctness: 100.0% → 66.7% (-33.3 pp).
   [FAIL] Recall@k drop ≤ threshold: recall_at_k: 100.0% → 63.0% (-37.0 pp).
```
(Abridged — the full output lists every rule and case; it is generated from the run files.)

## The configurations (A · B · C; D below)

| | A · Baseline | B · Improved | C · Cost-cut |
|---|---|---|---|
| Retrieval | TF-IDF | hybrid BM25 + Gemini embeddings (RRF) | hybrid |
| Chunks | 800 / 0 | 400 / 80 | 400 / 80 |
| top-k | 3 | 5 | **1** |
| Prompt | v1 "be helpful & confident" | v2 grounded, abstains, never applies superseded 2025 policies, cites | v3 one line |
| Context | section IDs | IDs + titles | IDs + titles |

All three use the same models and the same neutral JSON output contract, so they are measured identically.

Recorded results (dataset `ds-636fa31ceb`, 2 Nov 2026): **A 25/28 · B 28/28 · C 20/28**. Gate vs the approved B
reference: B PASS (exit 0) · C FAIL (exit 1: outdated-policy traps X01/X04, correctness drop, recall drop) · A FAIL
(correctness and recall drop) · the first C attempt, which hit the free-tier per-minute limit, INCONCLUSIVE (exit 2).

## D · Hybrid + STAIR-inspired structure-aware retrieval

[STAIR](https://arxiv.org/abs/2609.03874) (STructure Aware Information Retriever, IBM, 2026) retrieves by predicting
the most relevant **leaf section of a document's Table of Contents**. It fine-tunes Mistral-Instruct-v0.2 (LoRA) on
synthetic questions and uses constrained decoding to output only valid leaves. On the SearchTome benchmark
(18 textbooks, 6 domains) it reports Recall@1 82.6%, compared with DSI 76.9%, DPR 68.7% and BM25 59.5%.

Our version is a **zero-shot, STAIR-inspired** router. It is *not* the STAIR model: there is no fine-tuning.

- `data/handbook/toc.yaml` defines 8 chapters over the section IDs, with hand-written synthetic questions per leaf.
- `ragops/toc.py` matches the question to *path + title + synthetic questions*, using BM25 plus embeddings fused with RRF.
- It can only return real section IDs.
- The superseded 2025 chapter is ranked last. This structure prior is our addition, not part of the paper.

Config **D** (`configs/D-hybrid-stair.yaml`) = B with retrieval `hybrid_toc`: a three-way RRF of BM25 + embeddings + the ToC route.

```powershell
.\.venv\Scripts\python scripts\retrieval_benchmark.py       # retrieval only, 0 LLM calls -> runs/retrieval/benchmark.json
.\.venv\Scripts\python -m ragops.evaluate --config D --workers 1
$env:RAGOPS_MIN_CALL_INTERVAL="4.5"                         # optional pacing for the free tier's 15 requests/minute
```

**Recorded results, 3 Nov 2026.** All numbers come from `runs/retrieval/benchmark.json` and `runs/demo/D-hybrid-stair.json`.

Retrieval benchmark, k=5, 23 labelled cases:

| Retrieval | Recall@1 | MRR | nDCG |
|---|---|---|---|
| B's hybrid | 0.63 | 0.85 | 0.88 |
| D's hybrid + ToC | 0.78 | 0.95 | 0.96 |

End to end, D passed **27/28** with all four traps passed. The gate D vs B is **FAIL (exit 1)**: correctness dropped 5.6 pp on one case, M03. On review this is an evaluator false negative. D wrote "last day", but the fact rule requires the exact string "last working day".

Caveat: the synthetic ToC questions were written by the same team that wrote the evaluation set, so the routing gain is probably optimistic.

## Metrics (details: `docs/METRICS_GUIDE.md`)

Retrieval: Precision@k (context precision), Recall@k (context recall), Recall@1, MRR, nDCG@k (on stable section IDs). Answers: required-fact coverage,
correctness, abstention accuracy (incl. false-premise handling), citation validity, legacy contamination,
error rate. LLM judge (different model, informational only): faithfulness, relevance. Operations: latency
p50/p95, provider-reported tokens, cost from list prices, cache hits.

## Limitations (details: `docs/LIMITATIONS.md`)

28 hand-written cases (≈3.6 pp each) · synthetic handbook · string-based fact checks · small uncalibrated
free-tier judge · Gemini 3 runs at temperature 1.0 so outputs vary · free-tier quotas (~130 generator
calls/day and 15/minute observed) · cost estimated from list prices. **Passing this gate does not make anything production-ready.**

## Future improvements

Calibrate the judge against human labels · repeated runs with confidence intervals · live evaluation in CI
with a repository secret · production feedback capture → new cases · PII redaction for traces ·
compare with DeepEval/Ragas metrics on the same dataset.

## References

- Gemini models, pricing, rate limits, Gemini 3 temperature guidance: <https://ai.google.dev/gemini-api/docs/models>, <https://ai.google.dev/gemini-api/docs/pricing>, <https://ai.google.dev/gemini-api/docs/rate-limits>, <https://ai.google.dev/gemini-api/docs/gemini-3>
- Gemini embeddings (normalisation below 3072 dims): <https://ai.google.dev/gemini-api/docs/embeddings>
- MLflow tracing: <https://mlflow.org/docs/latest/genai/tracing/>
- Reciprocal Rank Fusion: Cormack, Clarke & Büttcher, *SIGIR 2009*
- BM25: Robertson & Zaragoza, *The Probabilistic Relevance Framework: BM25 and Beyond* (2009)
- Error analysis before evals: Hamel Husain, *Your AI Product Needs Evals* (2024), <https://hamel.dev/blog/posts/evals/>
- Alternatives discussed: DeepEval <https://github.com/confident-ai/deepeval>, Ragas <https://github.com/vibrantlabsai/ragas>, Promptfoo <https://github.com/promptfoo/promptfoo>, Langfuse <https://github.com/langfuse/langfuse>, Slidev <https://github.com/slidevjs/slidev>
