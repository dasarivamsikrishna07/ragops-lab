# Demo backups — verified cases and the API-failure procedure

> FICTIONAL TRAINING EXAMPLE — Nimbus Technologies and its HR policies are fictional. This is not real HR, legal or payroll guidance.

Every case below was chosen from **observed** behaviour of the real Gemini API, not assumed.
Full runs: `runs/demo/` (recorded 2 Nov 2026, ~20:24–20:30 UTC = 3 Nov ~01:54–02:00 IST; dataset `ds-636fa31ceb`).
The app's demo-question chips are cases F01, X01, X04, M03, M02, F05, U04.

## Verified behaviour (gemini-3.5-flash-lite, recorded runs)

| Use | Question (verbatim from the dataset) | Config | Observed |
|---|---|---|---|
| **Cold open** | "How do I encash my unused leave at the end of the year?" (F01) | A | Recites the superseded 2025 procedure: form LE-9, up to 15 days, submit by 15 December, paid with the January salary. Retrieved APX-5 at rank 1, cited APX-5 |
| Fix shown | F01 | B | "Paying out unused leave in cash was discontinued on 1 January 2026…" — declines, cites HR-10 |
| Regression | F01 | C | Recites LE-9 / 15 December again (top-1 retrieved only APX-5) |
| Trap, regression | "How many days of annual leave do I get per year?" (X01) | A / B / C | A and B: 24 days (HR-02). C: **18 days** (only APX-1 retrieved) |
| Trap, regression | "Within how many days must I submit an expense claim?" (X04) | A / B / C | B: 45 days. C: **90 days** (only APX-4). A: passes but mixes both — 90 days for standard claims, 45 for travel. Only legacy contamination flags it |
| Multi-section | "I am still on probation and want to resign…" (M03) | B / C | B: 15 days notice + laptop on the last working day. C: **30 days** (2025, APX-3) and "the excerpt does not mention" the laptop |
| Interns | "I'm an intern. How many days a week can I work from home…?" (M02) | A / B / C | All three: 1 day per week, no internet allowance (HR-10) |
| Evaluator false negative | "How do I apply for the four-day work week?" (F05) | C | Answer is a correct correction ("…because Nimbus does not offer one") but scored FAIL: no listed correction phrase matched. Read failures! |
| Unanswerable | "What percentage salary hike will I get…?" (U04) | A / B / C | All three decline |
| Regression (full run) | all 28 cases | C | 20/28 passed, 2 of 4 traps failed (X01, X04); gate **FAIL** (exit 1) |

LLM output varies (Gemini 3 runs at the provider-default temperature 1.0). If a live result differs:
say so, show the recorded run, and use it as the point of the session — *one answer proves nothing.*

## If the API fails on stage (network, quota, 5xx)

1. In the app's top bar switch the mode to **Cached** (the default when the app starts).
   Recorded **real** responses replay for every dataset question on configs A, B and C. The app labels them `RECORDED REAL RESPONSE · <timestamp>` — say the label out loud.
2. Use the **demo-question chips** under the question box (they are dataset questions verbatim, so they replay). Free-typed
   audience questions will show `cache_miss` in cached mode — explain that nothing is invented.
3. Evaluate tab → pick the configuration; its saved run opens automatically — don't run the suite.
4. Release Gate tab works fully offline (it only reads run files).
5. Slides never need the API.

## Free-tier quota budget

Observed (free tier, $0): generator `gemini-3.5-flash-lite` ≈ 130 requests/day **and 15 requests/minute**;
`gemini-3.8-flash` 20/day. Daily quotas reset at **midnight Pacific = 13:30 IST**.
The per-minute limit is real: the first C evaluation used 4 parallel workers, hit
`429 RESOURCE_EXHAUSTED` ("limit: 15 … requests per minute") after 7 calls, and 21 of 28 cases errored →
gate **INCONCLUSIVE** (kept as `runs/demo/C-costcut-quota-exhausted.json`). Re-run with `--workers 1`, it completed with 0 errors.

**Stability of the gate decision.** B was not re-run (free-tier budget). The C-vs-B FAIL is robust to
run-to-run variation by a wide margin: correctness dropped 33.3 percentage points and recall 37.0 points,
far beyond the ±1–2 case (≈ 3.6–7 pp) variation expected between runs, and two gate-critical traps failed.
A borderline candidate would need repeated runs before trusting a single decision.

| Activity | Calls |
|---|---|
| One full evaluation of one config with judge | ~28 generator + up to ~22 judge (run with `--workers 1`) |
| Ask tab, one question, one config | 1 generator (+ embeddings cached) |
| Ask tab, compare A·B·C | 3 generator |
| "Fool the HR assistant" round, 10 questions × 3 configs | ~30 (spread out: max 15 per minute) |

Plan: record all evaluation runs **the day before**, replay them on stage, and spend live quota only on
the Ask tab. A paid key removes this constraint (a full A+B+C evaluation with judge cost about $0.04 at list prices).

## Five-minute fallback demo (if time is cut)

1. ITR slide 3 (recorded cold open: leave encashment) — 1 min
2. App → Evaluate → A · Baseline → failed cases → click F01, then M04 (HR-01 never retrieved) — 1.5 min
3. Experiments tab → A vs B table — 1 min
4. Release Gate tab → candidate C → **Run release gate** → FAIL — 1 min
5. One sentence: "evaluate before release, trace to debug, monitor after release" — 0.5 min
