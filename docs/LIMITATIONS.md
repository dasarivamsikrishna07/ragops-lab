# Limitations — what this project does **not** prove

> FICTIONAL TRAINING EXAMPLE — Nimbus Technologies and its HR policies are fictional. This is not real HR, legal or payroll guidance.

RAGOps Lab is a teaching project. Passing its gate does not make anything production-ready.

## Evaluation
- **Small dataset.** 28 cases; one case ≈ 3.6 percentage points. Differences of one or two cases between runs are within noise. No confidence intervals are computed.
- **Hand-written, synthetic data.** The handbook and questions were written by the author, who also designed the traps. Real employees ask messier questions; real HR policies are longer, have regional variants and exceptions, and contradict themselves in less tidy ways than a clearly labelled 2025 appendix.
- **String-based fact checks.** Required/forbidden facts are matched as strings with listed variants. Unlisted paraphrases are scored wrong (measured: C's correct F05 correction "…because Nimbus does not offer one" scored FAIL); a fact embedded in a wrong or mixed sentence can be scored right (A's X04 answer gives both 90 and 45 days and scores correct). Failed cases must be read by a human.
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
- **Free-tier quotas.** On the free tier ($0) the generator allowed roughly 130 requests/day and 15 requests/minute, and the 3.8-flash judge 20/day (observed). A full three-configuration evaluation with judge needs ~140 calls. The per-minute limit made one real C run INCONCLUSIVE (21 of 28 cases errored with 4 parallel workers); run with `--workers 1`. Run evaluations the day before and replay them on stage, or use a paid key.
- **Latency** measured on the free tier (p50 ≈ 0.9–2.7 s per answer, p95 up to ~8.3 s across A/B/C) is noisy and not representative of paid-tier or production latency.
- **Cost** is estimated from provider-reported tokens × list prices in `configs/pricing.yaml` (checked 2026-10-27). Embedding cost is not priced (embeddings are computed once and cached). Free-tier calls are not actually billed.
- **Tracing** stores questions, retrieved text and answers. With real HR data (names, salaries, health or resignation questions) this would need retention limits, access control and PII redaction.
- **No authentication, rate limiting, or deployment.** The web app (FastAPI + React) is a local demo bound to 127.0.0.1.

## Release gate
- Thresholds (90% abstention, 5 pp drops, 5% errors) are illustrative and sized for 28 cases.
- The gate compares one candidate run with one reference run. A real gate would use repeated runs or larger datasets to separate regressions from noise.
- In CI the gate re-checks committed run artifacts produced locally with the real API; it does not re-run the model in CI (no key in the repository).
