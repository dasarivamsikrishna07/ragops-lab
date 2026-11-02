# Q&A bank — likely intern questions, with good answers

> FICTIONAL TRAINING SIMULATION — ORBIT-7 is fictional. This material is not real spacecraft operating guidance.

Answers are short enough to say out loud. Where a number is quoted, it comes from the committed run files.

## Evaluation basics

**1. Why not just test a few questions by hand?**
Because one answer proves nothing about the next one. Our baseline answered most questions correctly — and
still recited the wrong station's reactor procedure. You need many labelled cases, repeated after every change.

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
the right evidence is often missing entirely. That's why C's recall fell from 91% to 59%.

**8. What does "abstention" mean and why measure it?**
Abstaining means declining to answer when the documents don't support an answer. A system that never abstains
invents answers; one that always abstains is useless. We measure both directions.

**9. What is a false-premise question?**
A question that assumes something untrue — "How do I eject the reactor core?" when there is no reactor.
The right behaviour is to correct the assumption, not to answer it.

**10. Isn't string matching too simple?**
It's deliberately transparent: anyone can recompute it. Its weakness is paraphrase, so we list variants and
read every failed case. At scale, add a calibrated judge or human review.

## LLM-as-a-judge

**11. Why not let an LLM grade everything?**
Judges cost calls, can be biased, and can be wrong. Ours rated the dangerous reactor answer "supported"
because it was faithful to the wrong passage. Use judges for nuance, not as the release decision.

**12. Why use a different model as the judge?**
Models tend to prefer their own outputs. A different model reduces that bias — it doesn't remove it.

**13. How do you know if a judge is trustworthy?**
Compare it with human labels on a sample (agreement, false-pass rate) before relying on it, and re-check
whenever the judge model changes. We did not calibrate ours — that's a stated limitation.

## The project

**14. Why a fictional space station?**
The model can't know ORBIT-7 from its training data, so every correct answer must come from the documents
and every invented detail is clearly a hallucination. It also makes "wrong station" errors easy to see.

**15. Is the baseline a strawman?**
Partly by design, but its failures are realistic: a "be helpful" prompt, lexical retrieval, and old documents
in the store are common in first prototypes. And notably, the baseline answered most questions correctly.

**16. Why does the model answer correctly when the question says "ORBIT-7"?**
Because the station name in the question helps it reject the ORBIT-6 passage. Real users rarely name the
system they're asking about — which is why we changed the dataset to natural phrasing.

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
Because "we couldn't measure" must never turn into "it's fine". Our first C run lost 86% of calls to quota;
judging quality from 4 answers would have been meaningless.

**23. Why doesn't CI call the model?**
To keep the API key out of the repository and CI fast and free. CI re-checks the decision on committed
evidence from real runs. A team with budget would add a secret and re-run the evaluation in CI.

**24. Which tools would you use at work?**
Depends on the job: DeepEval for pytest-style evals, Ragas for RAG metrics, Promptfoo for prompt comparison and
red-teaming, Langfuse or MLflow for tracing and experiment tracking. We built metrics ourselves to keep them transparent.

**25. Does passing the gate mean it's production-ready?**
No. It means it passed the failure modes we wrote down. Production needs monitoring, larger datasets,
security review, and a loop that turns new failures into new test cases.
