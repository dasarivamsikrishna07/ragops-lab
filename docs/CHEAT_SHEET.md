# Cheat sheet — keep next to the laptop

> FICTIONAL TRAINING SIMULATION — ORBIT-7 is fictional.

## The story in one line each
1. **Fail** — A recites ORBIT-6's reactor procedure (ORBIT-7 has no reactor).
2. **Measure** — 28 labelled cases; separate retrieval from generation.
3. **Fix** — B: hybrid retrieval + grounded prompt → traps pass.
4. **Regress** — C cuts cost (top-1, one-line prompt) → gate FAIL in CI.
5. **Challenge** — audience tries to fool ORBIT-7.

## Numbers (from run files)
| | A | B (reference) | C |
|---|---|---|---|
| Passed / 28 | 23 | 27 | 17 |
| ORBIT-6 traps failed / 4 | 1 | 0 | 3 |
| Correctness | 77.8% | 94.4% | 44.4% |
| Abstention accuracy | 92.9% | 96.4% | 67.9% |
| Recall@k | 87.0% | 91.3% | 58.7% |
| Precision@k | 37.7% | 40.0% | 69.6% ↑ |
| Input tokens / case | 553 | 870 | 214 |
| Gate vs B | — | PASS | **FAIL** (4 rules) |

## Metric one-liners
- **Precision@k** — relevant passages ÷ k. **Recall@k** — was the evidence retrieved at all? **MRR** — 1 ÷ rank of first relevant.
- **Correctness** — answered + all required facts. **Abstention** — answered/declined correctly. **False premise** — corrected, not accepted.
- **Faithfulness** (judge) — supported by retrieved passages. *Faithful ≠ correct.*

## Gate rules (`configs/gate.yaml`)
FAIL: abstention < 90% · any ORBIT-6 trap fails · correctness or recall drop > 5 pp · error rate > 5%.
INCONCLUSIVE: datasets differ · > 25% calls failed · missing metrics. Exit codes 0 / 1 / 2.

## Commands
```powershell
.\.venv\Scripts\python -m ragops.quota                                     # free-tier calls left today
.\.venv\Scripts\python -m app.server                      # app -> http://127.0.0.1:8000
.\.venv\Scripts\mlflow ui --backend-store-uri "sqlite:///C:/Users/dasari/Documents/Evaluation and LLMOps/ragops-lab/mlflow.db" --port 5000
.\.venv\Scripts\python -m ragops.gate --candidate runs\demo\C-costcut.json        # FAIL, exit 1
gh workflow run release-gate.yml -f candidate=runs/demo/C-costcut.json; gh run watch
```

## If something breaks
- `quota` / 429 → top bar **Cached** (recorded real responses). Resets 13:30 IST.
- `cache_miss` → click one of the demo-question chips.
- Never re-run the full suite on stage — Evaluate opens the saved run automatically.
- Slow answer → talk through the retrieved evidence while it loads.
