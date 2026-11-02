# Concept guide — Evaluation & LLMOps, explained with the Nimbus HR assistant

> FICTIONAL TRAINING EXAMPLE — Nimbus Technologies and its HR policies are fictional. This is not real HR, legal or payroll guidance.

Each concept has: **Definition** · **HR example** · **Technical view** · **Common mistake** · **Q&A**.
Numbers quoted come from real runs stored in `runs/` (run IDs given). Dataset version `ds-636fa31ceb`.

---

## 1. Why ordinary unit tests are not enough

**Definition.** A unit test asserts an exact output for an exact input. An LLM application's output is free text, can vary between runs, and can be fluent yet wrong.

**HR example.** "How do I encash my unused leave at the end of the year?" The baseline (config A) answered with a complete, confident procedure — open PeopleHub, fill in form LE-9, submit by 15 December, paid with the January salary. Nothing crashed, nothing threw. It was the superseded 2025 policy; leave encashment was discontinued on 1 January 2026 (run `A-baseline-20261102-202442`, case F01).

**Technical view.** We still use unit tests (over a hundred of them) for the deterministic parts: chunking, metrics, parsing, the gate. For model *behaviour* we use an evaluation: many labelled cases, scored by metrics, compared across versions.

**Common mistake.** "It answered my five test questions correctly, ship it."

**Q&A.** *"Can't I just assert the answer contains '24 days'?"* — Yes for some cases (we do: required facts), but you also need cases where the right behaviour is *not* to answer, cases with misleading evidence, and a way to compare versions on all of them at once.

---

## 2. What makes an evaluation dataset useful

**Definition.** A fixed, versioned set of inputs with labelled expected behaviour, covering the situations that matter — especially the hard ones.

**HR example.** 28 cases: 8 direct, 6 multi-section, 5 unanswerable, 5 false-premise, 4 outdated-policy traps. Each has expected answerability, required facts, relevant **section IDs**, misleading sections and a written failure mode. Version `ds-636fa31ceb` is a hash of the dataset *and* the handbook.

**Technical view.** The loader validates schema, duplicates, section references and that every required fact literally appears in its labelled section. If the handbook changes, the dataset version changes, and the gate refuses to compare runs across versions.

**Common mistake.** Only easy, happy-path questions — the system looks great and fails on the first tricky user.

**Q&A.** *"Why label sections and not chunks?"* — Chunk IDs change when you change chunk size. Section IDs don't, so A (800-char chunks) and B (400-char chunks) are scored against the same truth.

---

## 3. Precision@k, Recall@k and MRR

**Definition.** Retrieval metrics. Precision@k: how much of what we retrieved is relevant. Recall@k: did we retrieve the evidence at all. MRR: how high the first relevant result ranks.

**HR example.** X01 "How many days of annual leave do I get per year?", config A: retrieved `[APX-1, HR-02, APX-5]`. Precision 0.33, Recall 1.0, MRR 0.5. The 2025 section ranked first, the 2026 section second — and A preferred the 2026 one ("24 days"), so it passed. Config C, X04 (expense claim deadline): retrieved only `[APX-4]` — Recall 0. The model never saw the 2026 value and answered "90 days".

**Technical view.** Recall answers "could the model possibly have got this right?". If recall is 0, no prompt change will help — fix retrieval. Config C (top-1) shows why precision alone misleads: its Precision@k *rose* to 73.9% (B 38.3%) while Recall@k fell to 63.0% (B 100.0%).

**Common mistake.** Optimising only end-to-end answer accuracy and never checking whether failures come from retrieval or generation.

**Q&A.** *"Which matters most?"* — For RAG, recall first (did the evidence reach the model?), then ranking (MRR), then precision (how much noise competes with it).

---

## 4. Answer correctness vs faithfulness

**Definition.** Correctness: is the answer right according to labelled truth? Faithfulness: is every claim supported by the retrieved passages?

**HR example.** C's answer to X01, "Every employee gets 18 days of annual leave per year", is **faithful** (the only retrieved passage, the 2025 appendix, says exactly that) and **wrong** for 2026 (24 days). The judge rated it "supported", and rated C's LE-9 encashment answer "supported" too (run `C-costcut-20261102-202922`).

**Technical view.** Faithfulness catches hallucination *beyond* the context. Correctness catches the right-context-wrong-source problem. You need both, plus abstention. Correctness has its own blind spot: A's X04 answer said standard claims "must be submitted within 90 days" but travel claims "within 45 days" — the required "45 days" is present, so it scores correct; only the legacy-contamination diagnostic flags the mixed policy.

**Common mistake.** Treating a high faithfulness score as "the answers are right".

**Q&A.** *"So faithfulness is useless?"* — No: it catches invented facts. It just can't catch *faithfully repeating last year's policy*.

---

## 5. What an LLM judge does

**Definition.** A second model scores outputs against a rubric, for qualities that string checks can't measure.

**HR example.** `gemini-3.1-flash-lite` judges faithfulness and relevance of answers from `gemini-3.5-flash-lite`, returning JSON labels plus reasoning. Model, prompt version (`judge-v1`), tokens and cost are recorded per case.

**Technical view.** Structured output (JSON schema with enum labels) makes the judge parseable and aggregatable. Judge runs only on cases where the system answered.

**Common mistake.** Using the same model as generator and judge, with a vague rubric, and treating the score as ground truth.

**Q&A.** *"Why not use the judge for everything?"* — It costs calls, can be wrong, and drifts when the judge model changes. Use deterministic checks wherever the truth is known.

---

## 6. Why LLM judges can be wrong

**Definition.** Judges have biases (length, style, self-preference, position) and plain errors.

**HR example.** In run `B-improved-20261102-202659` the judge marked B's correct answer to M03 (probation notice period 15 days; return the laptop on the last working day) as *partially supported*. In run C it marked the superseded 18-days and 90-days answers as *supported*. Free-tier rate limits also cost judgements: only 14 of B's cases were judged (4 judge errors).

**Technical view.** Calibrate a judge against human labels before trusting it; re-check when the judge model changes; prefer binary or small label sets; never gate releases on an uncalibrated judge.

**Common mistake.** Quoting "judge says 96%" as a quality guarantee.

**Q&A.** *"Then why include it?"* — It's useful as a *signal* and for ranking which cases a human should read first.

---

## 7. Prompt versioning

**Definition.** Prompts are code: stored in files, versioned, hashed and recorded with every run.

**HR example.** `prompts/prompt_v1.txt` ("be helpful & confident"), `prompt_v2.txt` (grounded rules), `prompt_v3.txt` (one-line cost-cut). Every run records `prompt_version` and `prompt_hash` (v1 `d114f800a78f`, v2 `85c13f5a2c0b`, v3 `777a4bd1236a`), so a result can always be traced to the exact text.

**Technical view.** v2's rules encode lessons from evaluation: never apply sections titled "2025 Policy (Superseded)" (rule 2); questions are always about the *current* 2026 policy, even when the wording matches a superseded section more closely (rule 3); correct false assumptions instead of answering them (rule 5). Every such edit is a new hash and needs a re-run.

**Common mistake.** Editing a prompt string in the code and deploying without re-running the evaluation.

**Q&A.** *"Isn't a hash overkill?"* — Version names lie when someone edits the file and forgets to bump them. A hash can't.

---

## 8. Model versioning

**Definition.** Recording exactly which model IDs (generator, judge, embeddings) produced a result, and treating a model change like any other change.

**HR example.** Every run stores `gemini-3.5-flash-lite` (generator), `gemini-3.1-flash-lite` (judge), `gemini-embedding-001` @768 dims. The judge choice itself was forced by the free tier: the preferred `gemini-3.8-flash` allowed only 20 requests/day.

**Technical view.** Providers deprecate models (Google shut down `gemini-2.0-flash` in 2026). Pin model IDs in config, re-evaluate before switching.

**Common mistake.** Using an alias that silently points to a new model version.

**Q&A.** *"Same prompt, new model — do I need to re-test?"* — Yes. The model is part of the system.

---

## 9. Experiment tracking

**Definition.** Recording each evaluation's configuration, data version, models, metrics and artifacts so runs can be compared and reproduced.

**HR example.** Each run is a JSON file in `runs/` (source of truth) and an MLflow run (browsable). A vs B comparison shows *exactly* what changed: strategy tfidf→hybrid, chunks 800/0→400/80, k 3→5, prompt v1→v2, context ids→titled — and which cases flipped: M04, M06 and F01 fixed.

**Technical view.** `python -m ragops.compare runA runB` lists config differences, metric deltas and case flips. Comparisons across dataset versions are flagged invalid.

**Common mistake.** Changing five things at once and claiming one of them caused the improvement. (B changes several things — we say so honestly; C changes only two.)

**Q&A.** *"Why both JSON and MLflow?"* — JSON is diff-able, committed and works in CI without a server; MLflow gives a UI and traces.

---

## 10. Regression detection

**Definition.** Detecting that a change made something worse that used to work.

**HR example.** Config C (top-k 5→1, one-line prompt) is a plausible cost-saving change. Compared against the approved B reference, the case-flip list shows exactly which 8 cases regressed: M01, M03, M04, M06, F01, F05, X01, X04.

**Technical view.** Compare per case, not only averages: a stable average can hide one compliance-critical case flipping — like an employee being told last year's notice period.

**Common mistake.** Looking only at "overall accuracy went down a little, fine".

**Q&A.** *"How do I know it's a regression and not noise?"* — Repeat runs, larger datasets, and gate-critical cases that must pass every time. And read the failures: one of C's 8 regressions (F05, "You cannot apply for a four-day work week because Nimbus does not offer one") is actually a correct correction that the string-match scorer missed — an evaluator false negative.

---

## 11. Release gates

**Definition.** An automated check that decides PASS / FAIL / INCONCLUSIVE before a change is promoted.

**HR example.** `configs/gate.yaml`: abstention ≥ 90%, every outdated-policy trap passes, correctness and recall drop ≤ 5 pp vs reference, error rate ≤ 5%. C fails three rules (traps X01/X04, correctness −33.3 pp, recall −37.0 pp). When C's first run hit the free-tier **per-minute** limit (15 requests/minute; 21 of 28 cases errored, 75%), the gate returned **INCONCLUSIVE** rather than judging quality on missing evidence (`runs/demo/C-costcut-quota-exhausted.json`).

**Technical view.** Exit codes 0/1/2 make FAIL *and* INCONCLUSIVE fail CI. Hard failures are reported even when other checks are inconclusive. The gate never uses the judge score.

**Common mistake.** A single aggregate threshold ("pass rate ≥ 70%") that lets a compliance-critical failure through — C's 20/28 is 71.4%.

**Q&A.** *"Why not just PASS/FAIL?"* — Because "we couldn't measure" is different from "it's bad", and must not silently become "it's fine".

---

## 12. Latency and cost monitoring

**Definition.** Tracking how long requests take and what they cost, from provider-reported usage.

**HR example.** Measured A→B: input tokens per case 425 → 820, generation cost per case +34% ($0.00029 → $0.00039 at list prices). Quality improved — and so did the bill. That's the pressure behind config C (197 tokens per case). Latency moved the other way in these runs (p50 2.7 s → 1.0 s): free-tier latency is noisy, so don't read too much into one run.

**Technical view.** Tokens come from `usage_metadata`; cost = tokens × pricing file; unknown prices are "unavailable", never guessed. p95 matters more than average for user experience.

**Common mistake.** Optimising cost without measuring quality (config C), or quality without measuring cost.

**Q&A.** *"Is the free tier cost real?"* — Free-tier calls aren't billed ($0); the figures show what the same traffic would cost on the paid tier.

---

## 13. Dataset drift and production monitoring

**Definition.** Drift: production inputs stop looking like your test set. Monitoring: watching quality, latency, cost, errors and user feedback on real traffic.

**HR example.** Employees never say "according to the 2026 handbook" — they ask "How many days can I work from home?". The traps are phrased that way on purpose. After a new policy year, the questions shift again (new benefits, new deadlines); in production you'd find this by sampling traces.

**Technical view.** Sample traces, flag low-confidence or abstained answers, collect thumbs-down, and turn recurring failures into new labelled cases (which bumps the dataset version).

**Common mistake.** Treating the evaluation dataset as finished.

**Q&A.** *"What do we monitor first?"* — Error rate and latency (cheap, immediate), then abstention rate and user feedback, then sampled human review.

---

## 14. Why offline evaluation cannot guarantee production quality

**Definition.** Offline evaluation measures behaviour on the cases you wrote; production contains cases you didn't.

**HR example.** B passes 28/28 — but the 28 cases were written by the same person who wrote the handbook. The audience challenge round ("fool the HR assistant") is designed to probe for failures the dataset doesn't contain — any it finds are candidates for new test cases.

**Technical view.** Evaluation, tracing and monitoring are complementary: evaluation decides *before* release, tracing explains *one* request, monitoring watches *trends* after release.

**Common mistake.** "We passed the gate, so it's production-ready."

**Q&A.** *"Then what's the point?"* — It catches known failure modes cheaply and repeatably, blocks known regressions, and gives you a place to add every new failure you discover.
