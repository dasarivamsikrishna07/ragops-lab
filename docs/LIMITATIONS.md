# Limitations — what this project does **not** prove

> FICTIONAL TRAINING SIMULATION — ORBIT-7 is fictional. This material is not real spacecraft operating guidance.

RAGOps Lab is a teaching project. Passing its gate does not make anything production-ready.

## Evaluation
- **Small dataset.** 28 cases; one case ≈ 3.6 percentage points. Differences of one or two cases between runs are within noise. No confidence intervals are computed.
- **Hand-written, synthetic data.** The manual and questions were written by the author, who also designed the traps. Real users ask messier questions; real documents are longer and contradict themselves in less tidy ways.
- **String-based fact checks.** Required/forbidden facts are matched as strings with listed variants. Unlisted paraphrases are scored wrong; a fact embedded in a wrong sentence can be scored right. Failed cases must be read by a human.
- **Labels can be incomplete.** If a section that also answers a question is not labelled relevant, precision/recall are under-stated.
- **Offline evaluation ≠ production quality.** The dataset covers failure modes we thought of. Production traffic will contain ones we did not — which is why monitoring and turning production failures into new test cases matters.

## LLM judge
- The judge is a different model (`gemini-3.1-flash-lite` on the free tier) than the generator (`gemini-3.5-flash-lite`), which reduces — but does not remove — self-preference bias. Both are from the same model family.
- The free-tier judge is a *small* model. The preferred judge (`gemini-3.8-flash`) is limited to 20 requests/day on the free tier (observed 2026-10-27).
- Judges can be wrong, prefer certain styles, and disagree with each other. Measured examples are in `docs/METRICS_GUIDE.md`. The judge was not calibrated against human labels in this project — that is the next step a real team would take.
- Judge scores are informational only; the release gate does not use them.

## Nondeterminism
- Google recommends keeping Gemini 3 models at temperature 1.0 (lower values can cause looping), so this project uses the provider default. Even temperature 0 would not guarantee identical outputs.
- Consequence: re-running a configuration can flip individual cases. Demo cases were chosen from **repeated live probes** (`python -m ragops.probe`), and recorded real responses are kept in `runs/cache/` for reproducible replay. A replay is labelled `cache`, never presented as a fresh run.

## Operational
- **Free-tier quotas.** On the free tier the generator allowed roughly 130 requests/day and the 3.8-flash judge 20/day (observed). A full three-configuration evaluation with judge needs ~140 calls. Run evaluations the day before and replay them on stage, or use a paid key.
- **Latency** measured on the free tier (p50 ≈ 5–8 s per answer, p95 up to ~17 s) is not representative of paid-tier or production latency.
- **Cost** is estimated from provider-reported tokens × list prices in `configs/pricing.yaml` (checked 2026-10-27). Embedding cost is not priced (embeddings are computed once and cached). Free-tier calls are not actually billed.
- **Tracing** stores questions, retrieved text and answers. With real data this would need retention limits and PII redaction.
- **No authentication, rate limiting, or deployment.** The web app (FastAPI + React) is a local demo bound to 127.0.0.1.

## Release gate
- Thresholds (90% abstention, 5 pp drops, 5% errors) are illustrative and sized for 28 cases.
- The gate compares one candidate run with one reference run. A real gate would use repeated runs or larger datasets to separate regressions from noise.
- In CI the gate re-checks committed run artifacts produced locally with the real API; it does not re-run the model in CI (no key in the repository).
