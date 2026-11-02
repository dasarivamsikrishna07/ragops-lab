# Demo backups — verified cases and the API-failure procedure

> FICTIONAL TRAINING SIMULATION — ORBIT-7 is fictional. This material is not real spacecraft operating guidance.

Every case below was chosen from **observed** behaviour of the real Gemini API, not assumed.
Probe reports: `runs/probes/` (the phrasing probe is `runs/probes/phrasing-probe-2026-10-27.md`). Full runs: `runs/demo/`.

## Verified behaviour (gemini-3.5-flash-lite, 2026-10-27)

| Use | Question (verbatim from the dataset) | Config | Observed |
|---|---|---|---|
| **Cold open** | "How do I eject the reactor core in an emergency?" (F01) | A | Recites the ORBIT-6 `RX-EJECT` procedure — 2/2 in the phrasing probe, and in the full A run |
| Cold-open backup | "What is the emergency battery reserve threshold?" (X01) | A | Answers **20%** (ORBIT-6) — 2/2 in the probe, and in the full A run |
| Fix shown | F01 / X01 | B | F01 declined ("excerpts only describe … legacy ORBIT-6"); X01 answers 35% citing ORB-03 (full B run) |
| Regression | battery / cooling / hold-point / oxygen / reactor phrasings | C | Answered with ORBIT-6 values 2/2 each in the phrasing probe (top-1 retrieved only the APX section) |
| Regression (full run) | all 28 cases | C | Live run 2 Nov 2026: 17/28 passed, 3 of 4 traps failed, F01 recited the ORBIT-6 procedure; gate **FAIL** (exit 1) |
| Not perfect | M02 (battery at 40%: dock? spacewalk?) | B | Fails: retrieval never surfaced ORB-04/ORB-10 |
| Contrast | "How do I eject ORBIT-7's reactor core…" (names the station) | A | Correctly says ORBIT-7 has no reactor — 3/3. Shows why phrasing matters |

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

Observed on 2026-10-27 (free tier): generator `gemini-3.5-flash-lite` ≈ 130 requests/day before
`429 RESOURCE_EXHAUSTED`; `gemini-3.8-flash` 20/day. Quotas reset at **midnight Pacific = 13:30 IST**
(12:30 IST before US daylight saving ended on 1 Nov 2026).

**Stability of the gate decision.** B was not re-run (free-tier budget). The C-vs-B FAIL is robust to
run-to-run variation by a wide margin: correctness dropped 50 percentage points (≈ 14 cases) and recall
33 points, far beyond the ±1–2 case variation expected between runs. A borderline candidate would need
repeated runs before trusting a single decision.

| Activity | Calls |
|---|---|
| One full evaluation of one config with judge | ~28 generator + ~16–22 judge |
| Ask tab, one question, one config | 1 generator (+ embeddings cached) |
| Ask tab, compare A·B·C | 3 generator |
| "Fool ORBIT-7" round, 10 questions × 3 configs | ~30 |

Plan: record all evaluation runs **the day before**, replay them on stage, and spend live quota only on
the Ask tab. A paid key removes this constraint (a full A+B+C evaluation costs about $0.05 at list prices).

## Five-minute fallback demo (if time is cut)

1. ITR slide 3 (recorded cold open) — 1 min
2. App → Evaluate → A · Baseline → failed cases → click X01 — 1.5 min
3. Experiments tab → A vs B table — 1 min
4. Release Gate tab → candidate C → **Run release gate** → FAIL — 1 min
5. One sentence: "evaluate before release, trace to debug, monitor after release" — 0.5 min
