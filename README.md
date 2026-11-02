# 🛰️ RAGOps Lab — From AI Failure to Production-Ready AI

> **FICTIONAL TRAINING SIMULATION — ORBIT-7 is fictional. This material is not real spacecraft operating guidance.**

A complete teaching project for a 90-minute session on **Evaluation & LLMOps**. A RAG assistant answers
questions about the fictional ORBIT-7 space station. Its document store also contains a legacy
**ORBIT-6 appendix** with similar wording and different numbers — a realistic trap.

The session follows five acts, each backed by real, recorded Gemini runs:

1. **Failure** — the baseline recites ORBIT-6's *reactor-core ejection* procedure. ORBIT-7 has no reactor.
2. **Investigation** — a 28-case labelled evaluation shows *where* it fails (retrieval vs generation).
3. **Improvement** — hybrid retrieval + a grounded prompt, measured on the same dataset.
4. **Regression** — a cost-cutting change is blocked by a release gate, in a real GitHub Actions run.
5. **Challenge** — the audience tries to fool ORBIT-7 live.

## What's inside

| Path | What |
|---|---|
| `data/manual/orbit7_manual.md` | Fictional manual: 10 ORBIT-7 sections + ORBIT-6 legacy appendix, stable section IDs |
| `data/evaluation/orbit7_eval.jsonl` | 28 labelled cases (8 direct · 6 multi-section · 5 unanswerable · 5 false-premise · 4 ORBIT-6 traps) |
| `configs/{baseline,improved,regression}.yaml` | Configurations **A**, **B**, **C** |
| `prompts/prompt_v{1,2,3}.txt` | Versioned prompts |
| `configs/models.yaml`, `pricing.yaml`, `gate.yaml` | Models, list prices, release-gate rules |
| `ragops/` | The package: chunking, retrieval, Gemini client + cache, metrics, judge, evaluation, gate, tracking |
| `app/server.py`, `app/web/` | Workshop web app (FastAPI + React): Ask · Evaluate · Experiments · Release Gate · LLMOps; dark/light themes |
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

Without a key the app still starts: you can browse the manual, dataset, configs, saved runs, the gate,
and replay **recorded real responses** (`cached` mode). Nothing is fabricated.

## Commands

```powershell
# app
.\.venv\Scripts\python -m app.server                    # opens http://127.0.0.1:8000

# ask one question (A / B / C)
.\.venv\Scripts\python -m ragops.ask "How do I eject the reactor core in an emergency?" --config A

# evaluate a configuration (auto = recorded responses first, then live API)
.\.venv\Scripts\python -m ragops.evaluate --config A
.\.venv\Scripts\python -m ragops.evaluate --config B --mode live --approve   # approve as release reference
.\.venv\Scripts\python -m ragops.evaluate --config C --mode cached           # replay only

# compare two runs
.\.venv\Scripts\python -m ragops.compare runs\demo\A-baseline.json runs\demo\B-improved.json

# release gate (exit 0 PASS / 1 FAIL / 2 INCONCLUSIVE)
.\.venv\Scripts\python -m ragops.gate --reference runs\reference.json --candidate runs\demo\C-costcut.json

# check which failures reproduce (repeated live calls)
.\.venv\Scripts\python -m ragops.probe --config A --cases F01,X01 --repeats 5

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
   reference: B-improved-…  (B · Improved, ds-…)
   candidate: C-costcut-…   (C · Cost-cut, ds-…, live)
   [FAIL] All ORBIT-6 distractor traps pass: X01: Used an ORBIT-6 legacy value '20%' …
          cases: X01, …
          production risk: Crew would receive values from the wrong station …
```
(Illustrative format — the actual rules and cases come from the run files.)

## The three configurations

| | A · Baseline | B · Improved | C · Cost-cut |
|---|---|---|---|
| Retrieval | TF-IDF | hybrid BM25 + Gemini embeddings (RRF) | hybrid |
| Chunks | 800 / 0 | 400 / 80 | 400 / 80 |
| top-k | 3 | 5 | **1** |
| Prompt | v1 "be helpful" | v2 grounded, abstains, ORBIT-6 rule, cites | v3 one line |
| Context | section IDs | IDs + titles | IDs + titles |

All three use the same models and the same neutral JSON output contract, so they are measured identically.

## Metrics (details: `docs/METRICS_GUIDE.md`)

Retrieval: Precision@k, Recall@k, MRR (on stable section IDs). Answers: required-fact coverage,
correctness, abstention accuracy (incl. false-premise handling), citation validity, legacy contamination,
error rate. LLM judge (different model, informational only): faithfulness, relevance. Operations: latency
p50/p95, provider-reported tokens, cost from list prices, cache hits.

## Limitations (details: `docs/LIMITATIONS.md`)

28 hand-written cases (≈3.6 pp each) · synthetic manual · string-based fact checks · small uncalibrated
free-tier judge · Gemini 3 runs at temperature 1.0 so outputs vary · free-tier quotas (~130 generator
calls/day observed) · cost estimated from list prices. **Passing this gate does not make anything production-ready.**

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
