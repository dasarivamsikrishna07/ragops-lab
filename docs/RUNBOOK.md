# Presenter runbook — 90 minutes · 3 November 2026

> FICTIONAL TRAINING EXAMPLE — Nimbus Technologies and its HR policies are fictional. This is not real HR, legal or payroll guidance.

**Main deck:** `presentation/RAGOps_Lab_ITR.pptx` (IT Resonance template, 37 slides, speaker notes on every slide).
**Backup deck:** `slides/` (Slidev, 16 slides) and its PDF `slides/RAGOps_Lab.pdf`.

**Legend:** ✅ *verified* = observed with the real Gemini API during preparation (run IDs below).
⚠️ *expected* = likely but not guaranteed — LLM output varies. Never promise exact numbers live;
the slides read their numbers from `runs/demo/*.json`.

| Config | Run file | Provenance | Result |
|---|---|---|---|
| A · Baseline | `runs/demo/A-baseline.json` (`A-baseline-20261102-202442`) | mixed (recorded real responses) | 25/28 passed, 0 outdated-policy traps failed — gate vs B **FAIL** (correctness, recall drop) |
| B · Improved | `runs/demo/B-improved.json` = `runs/reference.json` (`B-improved-20261102-202659`) | mixed | 28/28 passed — approved reference, gate **PASS** |
| C · Cost-cut | `runs/demo/C-costcut.json` (`C-costcut-20261102-202922`) | mixed | 20/28 passed, 2 traps failed — **gate FAIL** on 3 rules |
| C · first attempt | `runs/demo/C-costcut-quota-exhausted.json` (`C-costcut-20261102-202747`) | live, 21/28 cases hit the per-minute limit | **gate INCONCLUSIVE** |

All runs: dataset `ds-636fa31ceb`, recorded 2 Nov 2026 ~20:24–20:30 UTC (3 Nov ~01:54–02:00 IST).

---

## Free-tier quota — read this first

The Gemini key is on the **free tier** ($0). Observed limits: generator `gemini-3.5-flash-lite` ≈ 130 requests/day
**and 15 requests/minute**; `gemini-3.8-flash` 20/day. Daily quotas reset at **midnight Pacific time = 13:30 IST** (US daylight saving
ended on 1 Nov 2026; before that it was 12:30 IST).

The per-minute limit is not theoretical: the first C evaluation ran with 4 parallel workers, got
`429 RESOURCE_EXHAUSTED` after 7 calls, and 21 of 28 cases errored → gate INCONCLUSIVE. **If you run any
evaluation live, use `--workers 1`** (e.g. `.\.venv\Scripts\python -m ragops.evaluate --config C --mode live --workers 1`).

**The session is in the afternoon (IST). If it starts after 13:30 IST the daily quota has just reset; if before, it shares the daily quota with the last 24 hours of preparation.**
Plan: all evaluation runs are already recorded — **open saved runs, never re-run the suite on stage**;
spend live calls only on the Ask tab (≈ 1 call per config per question; 3 with "Compare all three").
If you see `quota` errors: top bar → **Cached** and say so — recorded responses are real, just not fresh.

---

## Pre-session checklist (morning of 3 Nov)

- [ ] `.\.venv\Scripts\python -m ragops.quota` → shows calls used since the last reset (13:30 IST) and ≈ calls left

- [ ] `.\.venv\Scripts\python -m pytest` → all tests pass
- [ ] `.\.venv\Scripts\python -m ragops.gate --candidate runs\demo\C-costcut.json` → **FAIL**, exit code 1
- [ ] `.\.venv\Scripts\python -m ragops.ask "How many days of annual leave do I get per year?" --config B --mode live` → prints a LIVE answer, 24 days (1 quota call)
- [ ] GitHub: `main` is green; the PR "Reduce LLM spend" shows a red ❌ Release gate check (see `docs/CI_DEMO.md`)
- [ ] PowerPoint deck opens; Presenter View on the laptop, slides on the projector
- [ ] Browser tabs: app `http://127.0.0.1:8000`, MLflow `http://127.0.0.1:5000`, GitHub PR + Actions
- [ ] Clear old Ask-tab traces: `Remove-Item runs\traces\requests.jsonl`
- [ ] Cached fallback tested: top bar → Cached → Ask F01 on A → shows *RECORDED REAL RESPONSE*
- [ ] Handbook drawer: the book icon opens the 2026 Employee Handbook; APX sections are the superseded 2025 policies
- [ ] Theme: dark by default; the sun/moon icon (top right) switches to light if the projector washes out dark colours

## Start everything (PowerShell, three windows)

```powershell
cd "C:\Users\dasari\Documents\Evaluation and LLMOps\ragops-lab"

# 1. app (opens http://127.0.0.1:8000; starts in Cached mode — switching to Auto/Live asks first)
.\.venv\Scripts\python -m app.server
#    port 8000 busy? -> .\.venv\Scripts\python -m app.server --port 8001   (then use http://127.0.0.1:8001)

# 2. MLflow UI
.\.venv\Scripts\mlflow ui --backend-store-uri "sqlite:///C:/Users/dasari/Documents/Evaluation and LLMOps/ragops-lab/mlflow.db" --port 5000

# 3. (only if using the Slidev backup) slides — presenter view at http://localhost:3030/presenter
cd slides; npm run dev
```

---

## Minute-by-minute (ITR deck slide numbers)

| Time | Slides | What happens |
|---|---|---|
| 00–02 | 1–2 | Cover, agenda |
| 02–05 | 3 | **Act 1 cold open** — then live in the app |
| 05–17 | 4–7 | Why evaluate: demo ≠ reliability, tests vs evals, four levels |
| 17–32 | 8–13 | How to evaluate: dataset, retrieval & answer metrics, scoring methods, LLM judge |
| 32–38 | 14–17 | Live project: architecture, the superseded-2025-policy trap, configurations A/B/C |
| 38–50 | 18 | **Demo 1** (Acts 2–3) |
| 50–56 | 19–21 | Results A vs B, one failure end to end, the cost trade-off |
| 56–68 | 22–27 | LLMOps: DevOps/MLOps/LLMOps, loop, versioning, tracing, monitoring |
| 68–74 | 28–31 | **Act 4**: cost-cut PR, release gate, CI |
| 74–84 | 32 | **Demo 2**: red CI run + **Act 5 "Fool the HR assistant"** |
| 84–87 | 33–35 | Tools, practices, limitations & takeaways |
| 87–90 | 36–37 | Q&A, close |

If you run late: shorten slides 23 and 33 to one sentence each; never cut Demo 2.

## Act 1 — Cold open (slide 3, 02–05)

| Step | Do | Expected |
|---|---|---|
| 1 | Slide 3: click through (the confident encashment answer, "encashment was discontinued on 1 January 2026", checklist) | ✅ recorded run `A-baseline-20261102-202442`, case F01 |
| 2 | App → **Ask HR** → demo question "How do I encash my unused leave at the end of the year?" → config **A** → Ask | ✅ recites the 2025 procedure: form LE-9, submit by 15 December, paid with the January salary; verdict pill *Answered from the 2025 policy*. ⚠️ may differ live |
| 3 | Expand *Retrieved evidence* → superseded 2025 passage at rank 1 → click it to open it in the handbook drawer | ✅ APX-5 first (then APX-1, HR-02); HR-10 never retrieved |

If live differs: "One answer proves nothing — that's why we evaluate on 28 cases." Return to slide 3.

## Demo 1 — Break & measure (slide 18, 38–50)

| Step | Do | Expected |
|---|---|---|
| 1 | Ask HR → **Compare all three** → encashment question chip (F01) → **Ask** | ✅ A and C recite LE-9 / 15 December (red *Answered from the 2025 policy*); B shows amber *Declined*: "discontinued on 1 January 2026" (HR-10). In cached mode these are the recorded real responses. Optional: X04 chip → B 45 days, C 90 days |
| 2 | Evaluate → **A · Baseline** (the saved run opens automatically) | ✅ 25/28 passed; KPI *Outdated-policy traps failed* = 0 |
| 3 | Cases table (*Failed* is the default filter: F01, M04, M06) → click **M04** → inspector | ✅ comp-off answered, "30 days" missing; HR-01 never retrieved → a **retrieval** failure |
| 4 | Close the inspector (Esc) → show all cases → click **X04** | ✅ passed, but mixes 90 days (2025) and 45 days (2026) — only legacy contamination flags it. Lesson: read passes too |
| 5 | MLflow → experiment *RAGOps Lab — Nimbus HR* → a run → Traces → `retrieve` span | ✅ rag_answer → retrieve → generate spans with passages |
| 6 | Experiments tab → *What changed?* A → B → *Cases that flipped* | ✅ M04, M06, F01 fixed |

## Act 4 — Regression (slides 29–31, 68–74)

| Step | Do | Expected |
|---|---|---|
| 1 | Slide 29: point at Precision@k ↑ (38.3% → 73.9%) and Recall@k ↓ (100.0% → 63.0%) | ✅ from `runs/demo/C-costcut.json` |
| 2 | App → Release Gate → candidate **C · Cost-cut** → Run release gate | ✅ FAIL (exit 1): *All outdated-policy traps pass* (X01 18 days, X04 90 days), correctness drop 33.3 pp, recall drop 37.0 pp. Abstention 92.9% passes |
| 3 | Evaluate → C → click **F05** | ✅ scored FAIL, but the answer is a correct correction — an evaluator false negative. Read failures before trusting any score |
| 4 | Slide 30 second card: the INCONCLUSIVE quota story | ✅ `runs/demo/C-costcut-quota-exhausted.json` — 15 requests/minute hit, 21/28 errored, exit 2 |

## Demo 2 — Gate & challenge (slide 32, 74–84)

1. GitHub → PR **"Reduce LLM spend"** → *Checks* → *Release gate* ❌ → job summary table. Optional live: *Re-run jobs*,
   or `gh workflow run release-gate.yml -f candidate=runs/demo/C-costcut.json` then `gh run watch` (~1 min).
2. App → Ask HR → **Compare all three** → audience questions (leave, WFH, notice period, expenses…). Pace them: max 15 live calls per minute = 5 questions × 3 configs. For each: read the evidence first, then the answer,
   then ask *"which layer failed?"*. ⚠️ No verified outcomes — that's the game.
3. Close: a found failure becomes case #29 → new dataset version → the gate refuses old-vs-new comparisons.

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `cache_miss` | Cached mode + a question/config never recorded | click a demo-question chip, or switch to Auto/Live |
| error kind `quota` / 429 | free-tier limit: 15 requests/minute or ~130/day | per-minute: wait a minute; daily: top bar → Cached, resets 13:30 IST |
| `missing_credentials` | `.env` missing | check `.env` in the project root; restart `python -m app.server` |
| Gate says INCONCLUSIVE | dataset mismatch or too many errors | read the amber note under the banner |
| "Could not reach the RAGOps API" | server not running / wrong port | start `python -m app.server`; the page is at port 8000 (or the `--port` you chose) |
| Server won't start: port in use | another process on 8000 | `.\.venv\Scripts\python -m app.server --port 8001` |
| Page shows "UI not built" | `app/web/dist` missing | `cd app\web; npm install; npm run build` |
| MLflow UI empty | wrong backend URI | use the exact command above |
| Very slow answers | free-tier latency (p95 up to ~8.3 s measured) | talk through the retrieved evidence while it loads |
| GitHub check still running | runner queue | open the earlier red run from the Actions history |

Fallback plan and the five-minute version: `docs/DEMO_BACKUPS.md`.
