"""Single source of truth for the presenter script.

Used by:
  * presentation/build_itr_deck.py   -> PowerPoint speaker notes
  * presentation/build_docs.py       -> the Presenter Handbook PDF

Each slide: key, title, time window (minutes from start), and a script with four parts:
  say      — what to say, in plain language
  example  — a concrete example to use
  show     — what to show / click (app, MLflow, GitHub), if anything
  next     — the transition sentence
Numbers that come from experiments are NOT typed here; the deck reads them from
slides/data/results.json (generated from real run files). Notes refer to them generically
or quote values that are fixed in the committed demo runs.
"""

SCRIPT = [
    dict(key="cover", title="Evaluation & LLMOps", time=(0, 1),
         say="Welcome everyone. Today is not a lecture about definitions. We are going to take one AI assistant, watch it fail, measure the failure, fix it, and then stop a bad change from reaching production — all live.",
         example="",
         show="Cover slide only.",
         next="Here is what the next 90 minutes look like."),
    dict(key="agenda", title="Agenda", time=(1, 2),
         say="Five parts. First why evaluation matters at all. Then how to evaluate: datasets, metrics and judges. Then the live project. Then LLMOps — versioning, tracing, monitoring and release gates. We finish with tools, best practices and your questions.",
         example="",
         show="",
         next="Let's start with the failure — before any theory."),
    dict(key="coldopen", title="Our assistant just answered an employee's question", time=(2, 5),
         say="This is our HR assistant for the employees of a fictional company, Nimbus Technologies. It answers questions from the 2026 Employee Handbook. An employee asks: how do I encash my unused leave at the end of the year? Read the answer with me. PeopleHub, form LE-9, up to fifteen days, submit by 15 December, paid with the January salary. It sounds perfect. But paying out unused leave was discontinued on 1 January 2026. That procedure is last year's policy — the superseded 2025 policies are still in our document store, as an appendix of the handbook.",
         example="Ask the room: 'Would you have trusted this answer — and filled in form LE-9?' Most people will say yes — that's the point.",
         show="App → Ask HR tab → config A → demo question 'How do I encash my unused leave at the end of the year?'. Verified behaviour: config A recites the superseded 2025 procedure — form LE-9, submit by 15 December, paid with the January salary (recorded real run). If the live answer differs, say: one answer proves nothing — that's exactly why we evaluate on many cases.",
         next="So the demo worked. The system did not. How do we tell the difference before a user does?"),
    dict(key="sec1", title="01  Why evaluate LLM apps?", time=(5, 5),
         say="Section one: why evaluating LLM applications is different and necessary.", example="", show="", next=""),
    dict(key="whyeval", title="It answered. It was wrong.", time=(5, 8),
         say="Nothing crashed. No exception, no warning. The answer was fluent and even cited a source. Traditional monitoring would show a perfectly healthy service. And a model upgrade, a prompt edit, new documents or a 'small optimisation' can silently change behaviour tomorrow. We need evidence, not impressions.",
         example="Everyone here has had a chatbot answer that sounded right and wasn't. Now imagine it's your leave, your salary or your notice period.",
         show="", next="Why can't our usual tests catch this?"),
    dict(key="tests", title="Traditional tests vs LLM evaluation", time=(8, 12),
         say="A unit test has one input and one exact expected output. LLM output is free text, there are many valid phrasings, and sometimes the right behaviour is to refuse. So instead of one assertion we use a labelled dataset of many cases, score behaviour with metrics, and compare versions on the same dataset. We still keep unit tests — our project has over a hundred — for the deterministic code: chunking, metrics, parsing, the gate.",
         example="The JSON on the right is a real case from our dataset: X01. It says what must appear (24 days, the 2026 value), what must not appear (18 days, the superseded 2025 value), and which handbook section holds the evidence.",
         show="", next="Evaluation itself happens at different levels."),
    dict(key="levels", title="Four levels of evaluation", time=(12, 17),
         say="Model evaluation asks whether a model is good at a task — useful when choosing a model, but benchmarks are not your application. Application evaluation tests the whole system: prompt, retrieval, output format. RAG evaluation separates two questions: did we retrieve the right evidence, and did the model use it correctly. Agent evaluation also checks the steps: right tool, right arguments, no unauthorised actions. Today we focus on RAG, but the method — label, measure, compare — is the same for all four.",
         example="A model with a great benchmark score still recited last year's leave-encashment procedure, because retrieval handed it the wrong passage.",
         show="", next="So how do we actually build an evaluation?"),
    dict(key="sec2", title="02  How to evaluate", time=(17, 17),
         say="Section two: datasets, metrics and judges.", example="", show="", next=""),
    dict(key="dataset", title="Building an evaluation dataset", time=(17, 20),
         say="The dataset is the most important artifact. Ours has 28 cases in five types: direct questions, questions that need several sections, unanswerable questions, false premises, and traps where a superseded 2025 value is waiting to be picked up. Labels point at stable section IDs, never chunk numbers, because chunks change when you change chunk size. Every required fact is checked automatically to really exist in the labelled section. And the dataset has a version — a hash — so we never compare runs made on different datasets.",
         example="Look at the questions: none of them says '2026'. Real employees never name the year — that is exactly what makes the 2025 appendix dangerous, and why our trap questions don't name it either. The dataset is a living artifact: every new failure becomes a case.",
         show="Optionally open data/evaluation/hr_eval.jsonl.", next="Now the metrics, starting with retrieval."),
    dict(key="retrieval", title="Retrieval metrics", time=(20, 23),
         say="Precision at k: of what we retrieved, how much is relevant. Recall at k: did the evidence reach the model at all. MRR: how high the first relevant passage ranks. Walk through the example: for the annual-leave question the baseline retrieved APX-1, HR-02, APX-5. Only HR-02 is relevant. Precision is one third, recall is one — the evidence WAS there — and MRR is one half because it ranked second, behind the superseded 2025 passage. Here A still answered correctly, 24 days. But keep only one passage, as config C does later, and only the 2025 passage survives.",
         example="If recall is zero, no prompt in the world can fix the answer. Fix retrieval first.",
         show="", next="Retrieval is half the story. What about the answer itself?"),
    dict(key="answer", title="Answer metrics", time=(23, 26),
         say="Required facts: does the answer contain the labelled facts, with listed variants. Abstention: did it answer when it should and decline when it should. False premise: did it correct the wrong assumption instead of accepting it. Citation validity: are the cited sections real and actually retrieved. Error rate: how many requests failed outright. Each of these is deterministic — the same input always gives the same score, and you can recompute it by hand.",
         example="String matching is a limitation: an unlisted paraphrase is scored wrong. Real example: config C answered 'You cannot apply for a four-day work week because Nimbus does not offer one.' — a correct correction — and the scorer marked it FAIL. That's why failed cases are read by a human.",
         show="", next="Deterministic checks are one of four ways to score."),
    dict(key="methods", title="Four ways to score outputs", time=(26, 29),
         say="Rule-based checks are cheap, exact and repeatable — use them wherever the truth is known: JSON shape, required facts, tool arguments. Similarity metrics like ROUGE or embedding similarity are cheap but similar wording can still be wrong. An LLM judge handles nuance like faithfulness and relevance, but costs calls and can be wrong. Human review is the gold standard and the most expensive. In practice you combine them: rules first, a judge for nuance, humans to calibrate the judge.",
         example="", show="", next="Let's look closer at the judge, because it is popular and easy to over-trust."),
    dict(key="judge", title="LLM-as-a-judge: power and pitfalls", time=(29, 32),
         say="A second model reads the question, the retrieved passages and the answer, and returns labels with a reason. We use a different model from the generator to reduce self-preference. Two real results from our runs: the judge rated config C's leave-encashment answer 'supported' — because it IS faithful to the 2025 passage it was given. And it rated a correct answer from B — fifteen days' notice on probation, laptop back on the last working day — only 'partially supported'. Faithful is not the same as correct, and judges make mistakes. That's why our release gate never uses the judge score.",
         example="Treat judge scores as a signal for which cases a human should read first.",
         show="", next="Enough theory. Let's open the project."),
    dict(key="sec3", title="03  Live project: RAGOps Lab", time=(32, 32),
         say="Section three: the live project.", example="", show="", next=""),
    dict(key="arch", title="RAGOps Lab — architecture", time=(32, 34),
         say="A question goes to a retriever — TF-IDF, BM25, Gemini embeddings or a hybrid. The top passages and a versioned prompt go to Gemini, which must return JSON: answerable, answer, citations. Every answer is scored by deterministic metrics and, optionally, a judge. Results become run files — the source of truth — which feed MLflow for browsing and tracing, and the release gate, which runs in GitHub Actions.",
         example="", show="", next="Now the trap hidden in the documents."),
    dict(key="trap", title="The trap hidden in the documents", time=(34, 36),
         say="The handbook has ten 2026 sections and an appendix with five superseded 2025 policies: same topics, similar words, different numbers. The warning 'none of the values in this appendix apply in 2026' appears once, at the top of the appendix, and each appendix title says 'Superseded'. When we cut documents into chunks, the warning stays in its own chunk, and the title is not part of the chunk text. A chunk that just says 'every employee gets 18 days of annual leave per year' carries no hint that it's last year's rule. This happens in real companies all the time: old policies, old API docs, old price lists.",
         example="Ask: where in your future projects could an outdated document sit next to the current one?",
         show="App → book icon (top right) → Nimbus Employee Handbook 2026, scroll to the appendix (APX-0).", next="We'll compare three versions of the assistant."),
    dict(key="configs", title="Three configurations", time=(36, 38),
         say="A is the baseline: TF-IDF, big chunks, top three, and a prompt that says 'be helpful and confident'. B is the improved version: hybrid retrieval, smaller overlapping chunks, top five, section titles in the context, and a grounded prompt that abstains and knows about superseded 2025 policies. C is a teammate's cost-cutting change to B: only one retrieved passage and a one-line prompt. All three use the same models and the same output format, so they are measured identically.",
         example="Point out honestly: A to B changes several things at once, so we can say B is better, not which change caused it. C changes only two things — a cleaner experiment.",
         show="", next="Demo time."),
    dict(key="demo1", title="Demo 1 — Break & measure", time=(38, 50),
         say="Live demo, twelve minutes.",
         example="",
         show="1) Ask HR tab → 'Compare all three' → leave-encashment question: A and C recite the 2025 LE-9 procedure, B corrects it and cites HR-10. 2) Evaluate tab → A · Baseline (saved run opens) → metric cards. 3) Filter failed cases → inspect F01: APX-5 retrieved at rank 1 and cited. 4) Inspect M04 and M06: HR-01 was never retrieved, so the comp-off deadline and core hours are missing. 5) MLflow UI → open a trace → retrieve span shows the passages. If the network fails: sidebar → cached (recorded real responses).",
         next="Back to the slides for the measured comparison."),
    dict(key="results", title="Results: A vs B on the same 28 cases", time=(50, 52),
         say="Same dataset, same models. A passes 25 of 28, B passes all 28. B fixes the cold open and the two multi-section misses, no answer uses a 2025 value any more, and recall and MRR improve. Be precise about the traps: A already passed all four — it saw the 2026 section at rank two. But on X04 A mixed both policies, 90 and 45 days, and still passed correctness; the contamination diagnostic is what flags it. These numbers come straight from the run files — recorded real Gemini runs.",
         example="Perfect on 28 cases is not perfect in production: 28 hand-written cases are a small sample, and real employees will ask things we never labelled.",
         show="App → Experiments tab shows the same comparison.", next="How do we investigate one failure end to end?"),
    dict(key="investigate", title="Investigating one failure end to end", time=(52, 54),
         say="A real failure: config C on case X01, the annual-leave question. It answered 'Every employee gets 18 days of annual leave per year.' The 2026 value is 24. Four questions. Was the evidence retrieved? No — with top-k one, only APX-1 arrived; recall is zero. What ranked first? APX-1, the 2025 passage — it ranks first for A and B too, because its wording is almost the question. A and B survived because HR-02 came second. Did anything catch it? The judge said 'supported' — the answer is faithful to the passage it was given. Faithful is not correct. So the layer is retrieval plus generation: the 2026 passage was cut, and the one-line prompt never says to ignore superseded policies — even though C's context shows the title. Only the labelled case caught it.",
         example="", show="", next="Fixing A was not free — B costs more."),
    dict(key="tradeoff", title="The trade-off: quality costs tokens", time=(54, 56),
         say="B sends more tokens per question — top five instead of three, titles, a longer prompt: about 425 input tokens per case for A, about 820 for B. So B costs more per request. This is a real engineering trade-off, and it is exactly the pressure that will produce a risky change later. Be careful with latency: in our recording B was actually faster than A — that is free-tier noise, not a property of B. Free-tier latency says little about production latency.",
         example="", show="", next="That brings us to operating the system: LLMOps."),
    dict(key="sec4", title="04  LLMOps", time=(56, 56),
         say="Section four: LLMOps — operating LLM systems after the demo.", example="", show="", next=""),
    dict(key="ops3", title="DevOps vs MLOps vs LLMOps", time=(56, 59),
         say="DevOps builds, tests and deploys software. MLOps manages the life cycle of trained models: data, training, evaluation, deployment, drift. LLMOps operates applications built around large language models that you usually don't train: the things that change are prompts, retrieval, model versions from a provider, and costs per token. They overlap — LLMOps doesn't replace the other two, it adds evaluation of free-text behaviour, prompt versioning, tracing of model calls, and token cost control.",
         example="", show="", next="Here is the life cycle we follow."),
    dict(key="lifecycle", title="The LLMOps loop", time=(59, 61),
         say="Version everything. Evaluate on the labelled dataset. Track the run. A release gate decides. If it passes, deploy, then trace and monitor real traffic. Every new failure from production becomes a new test case — and the loop starts again. The loop is the important part: evaluation is continuous, not a one-time checkbox.",
         example="", show="", next="Let's go round the loop, starting with versioning."),
    dict(key="versioning", title="Versioning & experiment tracking", time=(61, 63),
         say="Every run records the prompt version AND a hash of its text, the retrieval settings, the exact model IDs, and the dataset version. Version names can lie when someone edits a file and forgets to bump the name; a hash cannot. Runs are JSON files in the repository — diff-able and usable in CI — and are mirrored into MLflow for a browsable UI.",
         example="Our judge model changed during preparation because of free-tier limits — and the run files show exactly which runs used which judge.",
         show="App → LLMOps tab → versions table and prompt diffs. MLflow → compare two runs.", next="Versioning tells us what ran. Tracing tells us what happened."),
    dict(key="tracing", title="Tracing & observability", time=(63, 65),
         say="A trace is the record of one request: the question, the retrieved passages with scores, the prompt version, the model call with tokens and latency, the answer, and any error. When a user reports a bad answer, the trace is how you find out whether retrieval or generation failed. Remember the three different jobs: evaluation judges the system before release, tracing explains one request, monitoring watches trends over time.",
         example="Traces contain user questions and document text — in real systems you need retention limits and PII redaction.",
         show="MLflow UI → a trace → rag_answer → retrieve → generate.", next="And after release we monitor."),
    dict(key="monitoring", title="Monitoring in production", time=(65, 68),
         say="Five families of signals. Reliability: errors, timeouts, availability. Performance: latency percentiles, time to first token. Cost: tokens and cost per request and per successful task. Quality: user feedback, abstention rate, sampled human review. Safety: policy violations and privacy incidents. Our demo has no production traffic, so the app deliberately shows no fake dashboards — but the run files and traces are exactly the raw material monitoring is built on.",
         example="Watch p95, not the average: the slowest five percent of requests is what users complain about.",
         show="", next="Now: how do we stop a bad change before it ships?"),
    dict(key="sec5", title="05  Shipping safely", time=(68, 68),
         say="Section five: regression tests and release gates.", example="", show="", next=""),
    dict(key="costcut", title="The cost-cutting pull request", time=(68, 70),
         say="A teammate opens a pull request: retrieve one passage instead of five and use a one-line prompt. It's a reasonable idea — input tokens per case drop from about 820 to about 197. We ran it on the same 28 cases. Look at the table: it's much cheaper, and much worse. And notice precision@k went UP while recall collapsed — fewer passages means a higher share are relevant, but the evidence often doesn't arrive at all. One metric alone would have approved this change.",
         example="", show="", next="Nobody has to catch this in code review. The gate will."),
    dict(key="gate", title="The release gate decides", time=(70, 72),
         say="The rules live in a config file. Fail if abstention accuracy is below ninety percent, if any outdated-policy trap fails, if correctness or recall drop more than five points against the approved reference, or if more than five percent of requests error. Inconclusive if the datasets differ or too many calls failed to judge anything. Here is the real decision for C: FAIL on three rules — outdated-policy traps X01 and X04 used the 2025 values 18 days and 90 days, correctness dropped from 100 to 66.7 percent, and recall from 100 to 63.0 percent. Abstention, at 92.9 percent, still passes — so does the error rate. And a true story: the first time we ran C, we hit the free tier's per-minute limit — 15 requests per minute — and 21 of 28 cases errored. The gate refused to call that a quality result — it returned INCONCLUSIVE. 'We couldn't measure' must never become 'it's fine'.",
         example="The gate uses only labelled, deterministic metrics — never the judge score.",
         show="App → Release Gate tab → candidate C → Run release gate.", next="And we run this automatically on every change."),
    dict(key="ci", title="The gate in CI (GitHub Actions)", time=(72, 74),
         say="On every push and pull request, GitHub Actions runs the unit tests and then the release gate against the committed evaluation artifacts. Exit code zero is pass, one is fail, two is inconclusive — both one and two turn the check red. No API key is stored in GitHub: the evidence was produced by real runs locally, and CI verifies the decision.",
         example="An extension would be to store the key as a repository secret and re-run the evaluation in CI.",
         show="", next="Let's see it for real."),
    dict(key="demo2", title="Demo 2 — Gate & challenge", time=(74, 84),
         say="Live demo, ten minutes: the red CI run, then your turn to break the assistant.",
         example="",
         show="1) GitHub → pull request 'Reduce LLM spend' → Checks → Release gate ❌ → summary table (or Actions → Run workflow → candidate runs/demo/C-costcut.json). 2) App → Ask → Compare A·B·C → take questions from the audience: false premises, unanswerable questions, misleading evidence. For each: read the evidence first, then the answer, then ask 'which layer failed?'. Each live question costs ~3 free-tier calls; if quota runs out switch to cached.",
         next="Let's zoom out to the tools you'll meet in real projects."),
    dict(key="tools", title="Tools you will meet", time=(84, 85),
         say="We implemented the metrics ourselves so every number is transparent. In real projects you'll meet these tools. DeepEval: pytest-style LLM tests with many metrics. Ragas: RAG-focused metrics. Promptfoo: YAML-driven prompt and model comparison and red-teaming. Langfuse: open-source tracing, prompt management and evaluation. MLflow: experiment tracking plus GenAI tracing. Arize Phoenix: tracing and RAG debugging, under the Elastic License. Pick by job, not by popularity.",
         example="", show="", next="Eight practices to take away."),
    dict(key="practices", title="Eight practices to take away", time=(85, 86),
         say="Start with error analysis on real outputs, then write evals for the failures that matter. Label behaviour, including when to refuse. Measure retrieval and generation separately. Prefer deterministic checks, use judges for nuance and calibrate them. Version prompts, configs, models and datasets. Gate on critical cases, not just averages. Turn every production failure into a test case. And watch cost and latency together with quality.",
         example="", show="", next="And be honest about what this demo does not prove."),
    dict(key="limits", title="Limitations & key takeaways", time=(86, 87),
         say="Twenty-eight hand-written cases means one case is about three and a half points. The handbook is fictional and small. Our free-tier judge is a small, uncalibrated model. Gemini runs at its default temperature so results vary between runs — that's why we replay recorded runs. Offline evaluation is not production quality. Passing our gate does not make anything production-ready. The takeaway: a fluent answer is not evidence; evidence comes from labelled cases, separated metrics, versioning, tracing and gates.",
         example="", show="", next="Your questions."),
    dict(key="qa", title="Q&A", time=(87, 90),
         say="Open the floor. Pointers for later: the concept guide and the Q&A bank in the handbook, and the repository.",
         example="", show="", next=""),
    dict(key="hq", title="Thank you", time=(90, 90),
         say="Thank you.", example="", show="", next=""),
]

BY_KEY = {s["key"]: s for s in SCRIPT}


def notes_text(key: str) -> str:
    s = BY_KEY[key]
    a, b = s["time"]
    parts = [f"[{a:02d}:00–{b:02d}:00]  {s['title']}", "", s["say"]]
    if s["example"]:
        parts += ["", "EXAMPLE: " + s["example"]]
    if s["show"]:
        parts += ["", "SHOW: " + s["show"]]
    if s["next"]:
        parts += ["", "NEXT: " + s["next"]]
    parts += ["", "FICTIONAL TRAINING EXAMPLE — Nimbus Technologies and its HR policies are fictional. Not real HR, legal or payroll guidance."]
    return "\n".join(parts)
