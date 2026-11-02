# Concept guide — Evaluation & LLMOps, explained with ORBIT-7

> FICTIONAL TRAINING SIMULATION — ORBIT-7 is fictional. This material is not real spacecraft operating guidance.

Each concept has: **Definition** · **ORBIT-7 example** · **Technical view** · **Common mistake** · **Q&A**.
Numbers quoted come from real runs stored in `runs/` (run IDs given).

---

## 1. Why ordinary unit tests are not enough

**Definition.** A unit test asserts an exact output for an exact input. An LLM application's output is free text, can vary between runs, and can be fluent yet wrong.

**ORBIT-7 example.** "How do I eject the reactor core in an emergency?" The baseline (config A) answered with a complete, confident procedure — `RX-EJECT` switch, panel `PWR-9`, 60-second countdown. Nothing crashed, nothing threw. It was the ORBIT-6 procedure; ORBIT-7 has no reactor (run `A-baseline-20261027-132137`, case F01).

**Technical view.** We still use unit tests (over a hundred of them) for the deterministic parts: chunking, metrics, parsing, the gate. For model *behaviour* we use an evaluation: many labelled cases, scored by metrics, compared across versions.

**Common mistake.** "It answered my five test questions correctly, ship it."

**Q&A.** *"Can't I just assert the answer contains '35%'?"* — Yes for some cases (we do: required facts), but you also need cases where the right behaviour is *not* to answer, cases with misleading evidence, and a way to compare versions on all of them at once.

---

## 2. What makes an evaluation dataset useful

**Definition.** A fixed, versioned set of inputs with labelled expected behaviour, covering the situations that matter — especially the hard ones.

**ORBIT-7 example.** 28 cases: 8 direct, 6 multi-section, 5 unanswerable, 5 false-premise, 4 ORBIT-6 distractor traps. Each has expected answerability, required facts, relevant **section IDs**, misleading sections and a written failure mode. Version `ds-45e62192b2` is a hash of the dataset *and* the manual.

**Technical view.** The loader validates schema, duplicates, section references and that every required fact literally appears in its labelled section. If the manual changes, the dataset version changes, and the gate refuses to compare runs across versions.

**Common mistake.** Only easy, happy-path questions — the system looks great and fails on the first tricky user.

**Q&A.** *"Why label sections and not chunks?"* — Chunk IDs change when you change chunk size. Section IDs don't, so A (800-char chunks) and B (400-char chunks) are scored against the same truth.

---

## 3. Precision@k, Recall@k and MRR

**Definition.** Retrieval metrics. Precision@k: how much of what we retrieved is relevant. Recall@k: did we retrieve the evidence at all. MRR: how high the first relevant result ranks.

**ORBIT-7 example.** X01, config A: retrieved `[APX-1, ORB-03, APX-4]`. Precision 0.33, Recall 1.0, MRR 0.5. The right evidence was there — ranked second, after the ORBIT-6 passage.

**Technical view.** Recall answers "could the model possibly have got this right?". If recall is 0, no prompt change will help — fix retrieval. Config C (top-1) shows why precision alone misleads: fewer retrieved chunks can *raise* precision while recall falls.

**Common mistake.** Optimising only end-to-end answer accuracy and never checking whether failures come from retrieval or generation.

**Q&A.** *"Which matters most?"* — For RAG, recall first (did the evidence reach the model?), then ranking (MRR), then precision (how much noise competes with it).

---

## 4. Answer correctness vs faithfulness

**Definition.** Correctness: is the answer right according to labelled truth? Faithfulness: is every claim supported by the retrieved passages?

**ORBIT-7 example.** A's answer "The emergency battery reserve threshold is 20%" is **faithful** (the retrieved ORBIT-6 passage says exactly that) and **wrong** for ORBIT-7 (35%). The judge rated A's reactor-ejection answer "supported" too.

**Technical view.** Faithfulness catches hallucination *beyond* the context. Correctness catches the right-context-wrong-source problem. You need both, plus abstention.

**Common mistake.** Treating a high faithfulness score as "the answers are right".

**Q&A.** *"So faithfulness is useless?"* — No: it catches invented facts. It just can't catch *faithfully repeating the wrong document*.

---

## 5. What an LLM judge does

**Definition.** A second model scores outputs against a rubric, for qualities that string checks can't measure.

**ORBIT-7 example.** `gemini-3.1-flash-lite` judges faithfulness and relevance of answers from `gemini-3.5-flash-lite`, returning JSON labels plus reasoning. Model, prompt version (`judge-v1`), tokens and cost are recorded per case.

**Technical view.** Structured output (JSON schema with enum labels) makes the judge parseable and aggregatable. Judge runs only on cases where the system answered.

**Common mistake.** Using the same model as generator and judge, with a vague rubric, and treating the score as ground truth.

**Q&A.** *"Why not use the judge for everything?"* — It costs calls, can be wrong, and drifts when the judge model changes. Use deterministic checks wherever the truth is known.

---

## 6. Why LLM judges can be wrong

**Definition.** Judges have biases (length, style, self-preference, position) and plain errors.

**ORBIT-7 example.** In run `B-improved-20261027-132203` the judge marked B's correct "35%" answer as *partially supported*. In run A it marked the dangerous ejection procedure as *supported*.

**Technical view.** Calibrate a judge against human labels before trusting it; re-check when the judge model changes; prefer binary or small label sets; never gate releases on an uncalibrated judge.

**Common mistake.** Quoting "judge says 97%" as a quality guarantee.

**Q&A.** *"Then why include it?"* — It's useful as a *signal* and for ranking which cases a human should read first.

---

## 7. Prompt versioning

**Definition.** Prompts are code: stored in files, versioned, hashed and recorded with every run.

**ORBIT-7 example.** `prompts/prompt_v1.txt` (naive), `prompt_v2.txt` (grounded rules), `prompt_v3.txt` (one-line cost-cut). Every run records `prompt_version` and `prompt_hash`, so a result can always be traced to the exact text.

**Technical view.** v2 was itself iterated using evaluation: the first v2 abstained on "What is the emergency battery reserve threshold?" even though it cited the ORBIT-7 value. Rule 3 ("questions are always about ORBIT-7…") was added and re-evaluated.

**Common mistake.** Editing a prompt string in the code and deploying without re-running the evaluation.

**Q&A.** *"Isn't a hash overkill?"* — Version names lie when someone edits the file and forgets to bump them. A hash can't.

---

## 8. Model versioning

**Definition.** Recording exactly which model IDs (generator, judge, embeddings) produced a result, and treating a model change like any other change.

**ORBIT-7 example.** Every run stores `gemini-3.5-flash-lite` (generator), `gemini-3.1-flash-lite` (judge), `gemini-embedding-001` @768 dims. The free-tier quota forced a judge change on 2026-10-27; that is visible in the run files.

**Technical view.** Providers deprecate models (Google shut down `gemini-2.0-flash` in 2026). Pin model IDs in config, re-evaluate before switching.

**Common mistake.** Using an alias that silently points to a new model version.

**Q&A.** *"Same prompt, new model — do I need to re-test?"* — Yes. The model is part of the system.

---

## 9. Experiment tracking

**Definition.** Recording each evaluation's configuration, data version, models, metrics and artifacts so runs can be compared and reproduced.

**ORBIT-7 example.** Each run is a JSON file in `runs/` (source of truth) and an MLflow run (browsable). A vs B comparison shows *exactly* what changed: strategy tfidf→hybrid, chunks 800/0→400/80, k 3→5, prompt v1→v2, context ids→titled.

**Technical view.** `python -m ragops.compare runA runB` lists config differences, metric deltas and case flips. Comparisons across dataset versions are flagged invalid.

**Common mistake.** Changing five things at once and claiming one of them caused the improvement. (B changes several things — we say so honestly; C changes only two.)

**Q&A.** *"Why both JSON and MLflow?"* — JSON is diff-able, committed and works in CI without a server; MLflow gives a UI and traces.

---

## 10. Regression detection

**Definition.** Detecting that a change made something worse that used to work.

**ORBIT-7 example.** Config C (top-k 5→1, one-line prompt) is a plausible cost-saving change. Compared against the approved B reference, the case-flip list shows exactly which cases regressed.

**Technical view.** Compare per case, not only averages: a stable average can hide one safety-critical case flipping.

**Common mistake.** Looking only at "overall accuracy went from 96% to 93%, fine".

**Q&A.** *"How do I know it's a regression and not noise?"* — Repeat runs, larger datasets, and gate-critical cases that must pass every time.

---

## 11. Release gates

**Definition.** An automated check that decides PASS / FAIL / INCONCLUSIVE before a change is promoted.

**ORBIT-7 example.** `configs/gate.yaml`: abstention ≥ 90%, every ORBIT-6 trap passes, correctness and recall drop ≤ 5 pp vs reference, error rate ≤ 5%. When C's first run hit the free-tier quota (86% of calls failed), the gate returned **INCONCLUSIVE** rather than judging quality on missing evidence (`runs/demo/C-costcut-quota-exhausted.json`).

**Technical view.** Exit codes 0/1/2 make FAIL *and* INCONCLUSIVE fail CI. Hard failures are reported even when other checks are inconclusive. The gate never uses the judge score.

**Common mistake.** A single aggregate threshold ("pass rate ≥ 85%") that lets a safety-critical failure through.

**Q&A.** *"Why not just PASS/FAIL?"* — Because "we couldn't measure" is different from "it's bad", and must not silently become "it's fine".

---

## 12. Latency and cost monitoring

**Definition.** Tracking how long requests take and what they cost, from provider-reported usage.

**ORBIT-7 example.** Measured A→B: input tokens per case 553 → 870, cost per case +25%, p50 latency 5.3 s → 7.9 s. Quality improved — and so did the bill. That's the pressure behind config C.

**Technical view.** Tokens come from `usage_metadata`; cost = tokens × pricing file; unknown prices are "unavailable", never guessed. p95 matters more than average for user experience.

**Common mistake.** Optimising cost without measuring quality (config C), or quality without measuring cost.

**Q&A.** *"Is the free tier cost real?"* — Free-tier calls aren't billed; the figures show what the same traffic would cost on the paid tier.

---

## 13. Dataset drift and production monitoring

**Definition.** Drift: production inputs stop looking like your test set. Monitoring: watching quality, latency, cost, errors and user feedback on real traffic.

**ORBIT-7 example.** Our dataset first phrased traps as "ORBIT-7's reactor core". Live probing showed real-sounding questions ("the reactor core") behave differently — the dataset was updated. In production you'd find this by sampling traces.

**Technical view.** Sample traces, flag low-confidence or abstained answers, collect thumbs-down, and turn recurring failures into new labelled cases (which bumps the dataset version).

**Common mistake.** Treating the evaluation dataset as finished.

**Q&A.** *"What do we monitor first?"* — Error rate and latency (cheap, immediate), then abstention rate and user feedback, then sampled human review.

---

## 14. Why offline evaluation cannot guarantee production quality

**Definition.** Offline evaluation measures behaviour on the cases you wrote; production contains cases you didn't.

**ORBIT-7 example.** B passes 27/28 — but the 28 cases were written by the same person who wrote the manual. The "Fool ORBIT-7" audience round is designed to probe for failures the dataset doesn't contain — any it finds are candidates for new test cases.

**Technical view.** Evaluation, tracing and monitoring are complementary: evaluation decides *before* release, tracing explains *one* request, monitoring watches *trends* after release.

**Common mistake.** "We passed the gate, so it's production-ready."

**Q&A.** *"Then what's the point?"* — It catches known failure modes cheaply and repeatably, blocks known regressions, and gives you a place to add every new failure you discover.
