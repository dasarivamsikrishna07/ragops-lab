# Cheat sheet — keep next to the laptop

> FICTIONAL TRAINING EXAMPLE — Nimbus Technologies and its HR policies are fictional. This is not real HR, legal or payroll guidance.

## The story in one line each
1. **Fail** — A explains how to encash unused leave with form LE-9 by 15 December. Encashment was discontinued on 1 January 2026 (HR-10); that was the superseded 2025 policy.
2. **Measure** — 28 labelled cases; separate retrieval from generation.
3. **Fix** — B: hybrid retrieval + grounded prompt → 28/28, all outdated-policy traps pass.
4. **Regress** — C cuts cost (top-1, one-line prompt) → gate FAIL in CI.
5. **Challenge** — audience tries to fool the HR assistant.

## Numbers (from run files)
| | A | B (reference) | C |
|---|---|---|---|
| Passed / 28 | 25 | 28 | 20 |
| Outdated-policy traps failed / 4 | 0 | 0 | 2 |
| Correctness | 88.9% | 100.0% | 66.7% |
| Abstention accuracy | 96.4% | 100.0% | 92.9% |
| Recall@k | 91.3% | 100.0% | 63.0% |
| Precision@k | 37.7% | 38.3% | 73.9% ↑ |
| Input tokens / case | 425 | 820 | 197 |
| Gate vs B | FAIL (2 rules) | PASS | **FAIL** (3 rules) |

A's failures: F01 (cold open) and M04/M06 (HR-01 never retrieved). A passed all 4 traps, but X04 mixes both policies ("90 days … but 45 days for travel"): only legacy contamination flags it (A: 2 cases).
C's F05 is a correct correction scored FAIL: an evaluator false negative. Read failures.

## Metric one-liners
- **Precision@k** — relevant passages ÷ k. **Recall@k** — was the evidence retrieved at all? **MRR** — 1 ÷ rank of first relevant.
- **Correctness** — answered + all required facts. **Abstention** — answered/declined correctly. **False premise** — corrected, not accepted.
- **Faithfulness** (judge) — supported by retrieved passages. *Faithful ≠ correct* (C's LE-9 answer: "supported").

## Gate rules (`configs/gate.yaml`)
FAIL: abstention < 90% · any outdated-policy trap fails · correctness or recall drop > 5 pp · error rate > 5%.
INCONCLUSIVE: datasets differ · > 25% calls failed · missing metrics. Exit codes 0 / 1 / 2.
C fails: traps (X01 18 days, X04 90 days) · correctness −33.3 pp · recall −37.0 pp.

## Commands
```powershell
.\.venv\Scripts\python -m ragops.quota                                     # free-tier calls left today
.\.venv\Scripts\python -m app.server                      # app -> http://127.0.0.1:8000  (busy? add --port 8001)
.\.venv\Scripts\mlflow ui --backend-store-uri "sqlite:///C:/Users/dasari/Documents/Evaluation and LLMOps/ragops-lab/mlflow.db" --port 5000
.\.venv\Scripts\python -m ragops.gate --candidate runs\demo\C-costcut.json        # FAIL, exit 1
gh workflow run release-gate.yml -f candidate=runs/demo/C-costcut.json; gh run watch
```

## If something breaks
- `quota` / 429 → top bar **Cached** (recorded real responses). Limits: 15 requests/minute, ~130/day. Daily reset 13:30 IST.
- `cache_miss` → click one of the demo-question chips (F01, X01, X04, M03, M02, F05, U04).
- Never re-run the full suite on stage — Evaluate opens the saved run automatically.
- Slow answer → talk through the retrieved evidence while it loads.
