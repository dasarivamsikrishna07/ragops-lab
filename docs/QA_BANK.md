# Q&A bank — likely intern questions, with good answers

> FICTIONAL TRAINING EXAMPLE — Nimbus Technologies and its HR policies are fictional. This is not real HR, legal or payroll guidance.

Answers are short enough to say out loud. Where a number is quoted, it comes from the committed run files.

## Evaluation basics

**1. Why not just test a few questions by hand?**
Because one answer proves nothing about the next one. Our baseline passed 25 of 28 cases — and still explained,
step by step, how to encash leave under a policy that was discontinued on 1 January 2026. You need many labelled cases, repeated after every change.

**2. How many test cases do I need?**
Enough to cover the failure modes that matter, then grow from real failures. We used 28, which is small:
one case is about 3.6 percentage points. Big decisions need more cases or repeated runs.

**3. Where do test cases come from in a real project?**
Start with error analysis: read real outputs, group the failures, and write cases for the failures that matter.
Add every production failure you find. Hand-written "happy path" questions alone make systems look better than they are.

**4. What's the difference between a unit test and an evaluation?**
A unit test checks one exact output of deterministic code. An evaluation measures behaviour of a non-deterministic
system over a labelled dataset and compares versions. We still use unit tests for the code: over a hundred of them.

**5. Why label section IDs instead of chunks?**
Chunk numbers change when you change chunk size. Section IDs don't, so configurations with different chunking
are scored against the same ground truth.

## Metrics

**6. What's the single most important RAG metric?**
There isn't one. Start with recall@k — if the evidence never reaches the model, nothing else matters — then
answer correctness and abstention. Our cost-cut config raised precision@k while recall collapsed.

**7. Precision went up for C. Isn't that good?**
Precision is the share of retrieved passages that are relevant. With only one passage, the share can rise while
the right evidence is often missing entirely. C's precision rose from 38.3% to 73.9% while its recall fell from 100.0% to 63.0%.

**8. What does "abstention" mean and why measure it?**
Abstaining means declining to answer when the documents don't support an answer. A system that never abstains
invents answers; one that always abstains is useless. We measure both directions.

**9. What is a false-premise question?**
A question that assumes something untrue — "How do I apply for the four-day work week?" when Nimbus doesn't
offer one, or "How do I encash my unused leave?" after encashment was discontinued. The right behaviour is to
correct the assumption, not to answer it.

**10. Isn't string matching too simple?**
It's deliberately transparent: anyone can recompute it. Its weakness is paraphrase: C's answer "You cannot apply
for a four-day work week because Nimbus does not offer one" is correct, but matched no listed phrase and was scored
FAIL. That's why we read every failed case. At scale, add a calibrated judge or human review.

## LLM-as-a-judge

**11. Why not let an LLM grade everything?**
Judges cost calls, can be biased, and can be wrong. Ours rated C's outdated LE-9 encashment answer "supported"
because it was faithful to the 2025 passage it retrieved. Use judges for nuance, not as the release decision.

**12. Why use a different model as the judge?**
Models tend to prefer their own outputs. A different model reduces that bias — it doesn't remove it.

**13. How do you know if a judge is trustworthy?**
Compare it with human labels on a sample (agreement, false-pass rate) before relying on it, and re-check
whenever the judge model changes. We did not calibrate ours — that's a stated limitation.

## The project

**14. Why a fictional company?**
The model can't know Nimbus Technologies' policies from its training data, so every correct answer must come from
the handbook and every invented detail is clearly a hallucination. HR questions — leave, work from home, notice
period, expense claims — are ones everyone recognises, and "the bot read last year's policy" is a very real failure.

**15. Is the baseline a strawman?**
Partly by design, but its failures are realistic: a "be helpful & confident" prompt, lexical retrieval, and old
documents in the store are common in first prototypes. And notably, the baseline passed 25/28 — including all 4
outdated-policy traps. It failed the cold open and two multi-part questions where it never retrieved HR-01.

**16. If A passed all four traps, why does it still fail the gate?**
Because the gate compares it with the approved reference B: correctness dropped 11.1 pp and recall 8.7 pp — more
than the 5 pp allowed. And "passed" can hide problems: A's expense-claim answer gave both the 2025 value (90 days)
and the 2026 one (45 days). Correctness passed it; only the legacy-contamination diagnostic flagged it.

**17. Why does Gemini give different answers each time?**
LLMs sample tokens. Google recommends the default temperature 1.0 for Gemini 3 models. Even at temperature 0,
outputs aren't guaranteed identical. That's why we evaluate many cases and replay recorded runs.

**18. Did you fake any results?**
No. Every response is a real Gemini API call. Replays come from a cache of real responses and are labelled
"recorded" with the original timestamp. When the quota ran out mid-run, we kept that run as an INCONCLUSIVE example.

## LLMOps

**19. What's the difference between MLOps and LLMOps?**
MLOps manages models you train: data, training, drift. LLMOps operates applications built on models you
usually don't train: prompts, retrieval, provider model versions and token costs change instead.

**20. What should we version?**
Prompts (with a text hash), configuration, exact model IDs, and the dataset version. Every run records all four.

**21. What's the difference between tracing, monitoring and evaluation?**
Evaluation asks "is the system good enough?" before release. Tracing asks "what happened on this one request?".
Monitoring asks "how is it trending in production?".

**22. Why does INCONCLUSIVE block the release too?**
Because "we couldn't measure" must never turn into "it's fine". Our first C run used 4 parallel workers and hit
the free-tier limit of 15 requests per minute: 21 of 28 cases errored (75%). Judging quality from 7 answers would
have been meaningless. Re-run one case at a time (`--workers 1`), it completed with 0 errors.

**23. Why doesn't CI call the model?**
To keep the API key out of the repository and CI fast and free. CI re-checks the decision on committed
evidence from real runs. A team with budget would add a secret and re-run the evaluation in CI.

**24. Which tools would you use at work?**
Depends on the job: DeepEval for pytest-style evals, Ragas for RAG metrics, Promptfoo for prompt comparison and
red-teaming, Langfuse or MLflow for tracing and experiment tracking. We built metrics ourselves to keep them transparent.

**25. Does passing the gate mean it's production-ready?**
No. It means it passed the failure modes we wrote down. Production needs monitoring, larger datasets,
security review, and a loop that turns new failures into new test cases.
