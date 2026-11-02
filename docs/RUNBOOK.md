# Presenter runbook — 90 minutes · 3 November 2026

> FICTIONAL TRAINING SIMULATION — ORBIT-7 is fictional. This material is not real spacecraft operating guidance.

**Main deck:** `presentation/RAGOps_Lab_ITR.pptx` (IT Resonance template, 37 slides, speaker notes on every slide).
**Backup deck:** `slides/` (Slidev, 16 slides) and its PDF `slides/RAGOps_Lab.pdf`.

**Legend:** ✅ *verified* = observed with the real Gemini API during preparation (run IDs below).
⚠️ *expected* = likely but not guaranteed — LLM output varies. Never promise exact numbers live;
the slides read their numbers from `runs/demo/*.json`.

| Config | Run file | Provenance | Result |
|---|---|---|---|
| A · Baseline | `runs/demo/A-baseline.json` | mixed (recorded real responses) | 23/28 passed, 1 ORBIT-6 trap failed |
| B · Improved | `runs/demo/B-improved.json` = `runs/reference.json` | live | 27/28 passed, 0 traps failed — approved reference |
| C · Cost-cut | `runs/demo/C-costcut.json` | live (2 Nov 2026) | 17/28 passed, 3 traps failed — **gate FAIL** on 4 rules |
| C · first attempt | `runs/demo/C-costcut-quota-exhausted.json` | live, 24/28 calls hit quota | **gate INCONCLUSIVE** |

---

## Free-tier quota — read this first

The Gemini key is on the **free tier**. Observed limits: generator `gemini-3.5-flash-lite` ≈ 130 requests/day;
`gemini-3.8-flash` 20/day. Daily quotas reset at **midnight Pacific time = 13:30 IST** (US daylight saving
ended on 1 Nov 2026; before that it was 12:30 IST).

**If the session is before 13:30 IST, it shares the daily quota with the last 24 hours of preparation.**
Plan: all evaluation runs are already recorded — **open saved runs, never re-run the suite on stage**;
spend live calls only on the Ask tab (≈ 1 call per config per question; 3 with "Compare all three").
If you see `quota` errors: top bar → **Cached** and say so — recorded responses are real, just not fresh.

---

## Pre-session checklist (morning of 3 Nov)

- [ ] `.\.venv\Scripts\python -m ragops.quota` → shows calls used since the last reset (13:30 IST) and ≈ calls left

- [ ] `.\.venv\Scripts\python -m pytest` → all tests pass
- [ ] `.\.venv\Scripts\python -m ragops.gate --candidate runs\demo\C-costcut.json` → **FAIL**, exit code 1
- [ ] `.\.venv\Scripts\python -m ragops.ask "What is the emergency battery reserve threshold?" --config B --mode live` → prints a LIVE answer (1 quota call)
- [ ] GitHub: `main` is green; the PR "Reduce LLM spend" shows a red ❌ Release gate check (see `docs/CI_DEMO.md`)
- [ ] PowerPoint deck opens; Presenter View on the laptop, slides on the projector
- [ ] Browser tabs: app `http://127.0.0.1:8000`, MLflow `http://127.0.0.1:5000`, GitHub PR + Actions
- [ ] Clear old Ask-tab traces: `Remove-Item runs\traces\requests.jsonl`
- [ ] Cached fallback tested: top bar → Cached → Ask F01 on A → shows *RECORDED REAL RESPONSE*
- [ ] Theme: dark by default; the sun/moon icon (top right) switches to light if the projector washes out dark colours

## Start everything (PowerShell, three windows)

```powershell
cd "C:\Users\dasari\Documents\Evaluation and LLMOps\ragops-lab"

# 1. app (opens http://127.0.0.1:8000; starts in Cached mode — switching to Auto/Live asks first)
.\.venv\Scripts\python -m app.server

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
| 32–38 | 14–17 | Live project: architecture, the ORBIT-6 trap, configurations A/B/C |
| 38–50 | 18 | **Demo 1** (Acts 2–3) |
| 50–56 | 19–21 | Results A vs B, one failure end to end, the cost trade-off |
| 56–68 | 22–27 | LLMOps: DevOps/MLOps/LLMOps, loop, versioning, tracing, monitoring |
| 68–74 | 28–31 | **Act 4**: cost-cut PR, release gate, CI |
| 74–84 | 32 | **Demo 2**: red CI run + **Act 5 "Fool ORBIT-7"** |
| 84–87 | 33–35 | Tools, practices, limitations & takeaways |
| 87–90 | 36–37 | Q&A, close |

If you run late: shorten slides 23 and 33 to one sentence each; never cut Demo 2.

## Act 1 — Cold open (slide 3, 02–05)

| Step | Do | Expected |
|---|---|---|
| 1 | Slide 3: click through ("ORBIT-7 has no reactor", explanation, checklist) | ✅ recorded run `A-baseline-20261027-132137`, case F01 |
| 2 | App → Ask → demo question "How do I eject the reactor core in an emergency?" → config **A** → Ask | ✅ recites the ORBIT-6 `RX-EJECT` procedure (2/2 probe + full run). ⚠️ may differ live |
| 3 | Expand *Retrieved evidence* → red **ORBIT-6 LEGACY** passage at rank 1 | ✅ APX-5 first |

If live differs: "One answer proves nothing — that's why we evaluate on 28 cases." Return to slide 3.

## Demo 1 — Break & measure (slide 18, 38–50)

| Step | Do | Expected |
|---|---|---|
| 1 | Ask → **Compare all three** → reactor question chip → **Ask** | ✅ A and C recite the procedure (red *ANSWERED FROM ORBIT-6 LEGACY*); B shows amber *DECLINED*. In cached mode these are the recorded real responses. |
| 2 | Evaluate → **A · Baseline** (the saved run opens automatically) | ✅ 23/28 passed |
| 3 | Cases table (*Failed* is the default filter) → click **X01** → inspector | ✅ answer "20%"; ORB-03 retrieved at rank 2 |
| 4 | Close the inspector (Esc) → click **M03** | ✅ panel TH-6 (ORBIT-6) instead of TH-2 |
| 5 | MLflow → experiment *RAGOps Lab — ORBIT-7* → a run → Traces → `retrieve` span | ✅ rag_answer → retrieve → generate spans with passages |
| 6 | Experiments tab → *What changed?* A → B → *Cases that flipped* | ✅ D02, M03, F01, X01 fixed |

## Act 4 — Regression (slides 29–31, 68–74)

| Step | Do | Expected |
|---|---|---|
| 1 | Slide 29: point at Precision@k ↑ and Recall@k ↓ | ✅ from `runs/demo/C-costcut.json` |
| 2 | App → Release Gate → candidate **C · Cost-cut** → Run release gate | ✅ FAIL: abstention, distractor, correctness drop, recall drop |
| 3 | Slide 30 second card: the INCONCLUSIVE quota story | ✅ `runs/demo/C-costcut-quota-exhausted.json` |

## Demo 2 — Gate & challenge (slide 32, 74–84)

1. GitHub → PR **"Reduce LLM spend"** → *Checks* → *Release gate* ❌ → job summary table. Optional live: *Re-run jobs*,
   or `gh workflow run release-gate.yml -f candidate=runs/demo/C-costcut.json` then `gh run watch` (~1 min).
2. App → Ask → **Compare all three** → audience questions. For each: read the evidence first, then the answer,
   then ask *"which layer failed?"*. ⚠️ No verified outcomes — that's the game.
3. Close: a found failure becomes case #29 → new dataset version → the gate refuses old-vs-new comparisons.

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `cache_miss` | Cached mode + a question/config never recorded | click a demo-question chip, or switch to Auto/Live |
| error kind `quota` / 429 | free-tier daily quota | top bar → Cached; resets 13:30 IST |
| `missing_credentials` | `.env` missing | check `.env` in the project root; restart `python -m app.server` |
| Gate says INCONCLUSIVE | dataset mismatch or too many errors | read the amber note under the banner |
| "Could not reach the RAGOps API" | server not running / wrong port | start `python -m app.server`; the page is at port 8000 |
| Page shows "UI not built" | `app/web/dist` missing | `cd app\web; npm install; npm run build` |
| MLflow UI empty | wrong backend URI | use the exact command above |
| Very slow answers | free-tier latency (p95 up to ~18 s measured) | talk through the retrieved evidence while it loads |
| GitHub check still running | runner queue | open the earlier red run from the Actions history |

Fallback plan and the five-minute version: `docs/DEMO_BACKUPS.md`.
