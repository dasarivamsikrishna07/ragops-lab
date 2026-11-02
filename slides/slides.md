---
theme: default
title: RAGOps Lab — From AI Failure to Production-Ready AI
info: |
  Evaluation & LLMOps workshop (90 min). FICTIONAL TRAINING EXAMPLE — Nimbus Technologies and its HR policies are fictional.
colorSchema: dark
transition: slide-left
mdc: true
fonts:
  sans: Inter
  mono: JetBrains Mono
layout: cover
class: text-left
---

<div class="eyebrow">Evaluation &amp; LLMOps · live workshop</div>

<div v-click class="mt-6">
<div class="muted text-sm">Recorded real answer from our baseline assistant:</div>
<CaseCard k="A" id="F01" />
</div>

<div v-click class="big mt-6">Leave encashment was <span class="pink">discontinued on 1 Jan 2026.</span></div>
<div v-click class="text-xl mt-2 muted">It answered anyway — fluently, confidently, with <b>last year's policy</b>.</div>

<Disclaimer />

<!--
[0:00–5:00 · COLD OPEN — Act 1]

Don't introduce yourself first. Start with the failure.

Click 1: "This is our Nimbus HR assistant. An employee asks: how do I encash my unused leave at the end of the year?" Read the answer out loud. It sounds great — PeopleHub, form LE-9, 15 days, submit by 15 December, paid with the January salary.

Click 2: "Leave encashment was discontinued on 1 January 2026." Pause. (HR-10 of the 2026 handbook.)

Click 3: "That procedure is last year's policy. The 2025 handbook is still in our document store as an appendix of superseded policies."

This card is a RECORDED REAL RUN (run ID on the card, recorded 2 Nov 2026) — say so. Then switch to the app (Ask tab, config A) and ask the same question live. Expected observation (recorded run): config A recites the superseded 2025 procedure. If live differs, say: "LLMs are not deterministic — that is exactly why we evaluate on many cases, not one." and point back to the recorded run.

Transition: "So: the demo worked. The system did not. How do we tell the difference — before an employee acts on it?"
-->

---
layout: center
---

# A working demo is not a reliable system

<div class="grid2 mt-8 text-left">
<div>

<v-clicks>

- It **answered** — no crash, no error, no warning
- It was **fluent** and **cited a source**
- It was **wrong** — and an employee would act on it

</v-clicks>

</div>
<div>

<v-clicks>

- A single question can't tell you if it's reliable
- A model upgrade, a prompt edit or a "small optimisation" can silently break it
- We need **evidence**, **observability**, **versioning** and **release gates**

</v-clicks>

</div>
</div>

<div v-click class="mt-10 text-2xl">Today: <span class="pill">BUILD</span> → <span class="pill">BREAK</span> → <span class="pill">MEASURE</span> → <span class="pill">IMPROVE</span> → <span class="pill">GATE</span></div>

<Disclaimer />

<!--
[5:00–9:00]
Left column: what we just saw. Right column: why one demo proves nothing.
Example to use: "Every one of you has had a ChatGPT answer that sounded right and wasn't. Now imagine it's your leave balance or your notice period."
Connect to app: everything today happens in the RAGOps Lab app and a GitHub repo.
Transition: "Let's start with why our usual testing tools aren't enough."
-->

---

# Traditional tests vs LLM evaluations

<div class="grid2 mt-6">
<div class="card">

### Unit test

```python
def test_threshold():
    assert get_annual_leave_days() == 24
```

<v-clicks>

- one input, one exact output
- deterministic, pass/fail
- we still use **100+** of these for the deterministic parts

</v-clicks>

</div>
<div class="card" v-click>

### Evaluation

```json
{"id": "X01",
 "question": "How many days of annual leave do I get per year?",
 "expected_answerable": true,
 "required_facts": [["24 days", "twenty-four days"]],
 "forbidden_facts": [["18 days", "eighteen days"]],
 "relevant_sections": ["HR-02"],
 "misleading_sections": ["APX-1"]}
```

<v-clicks>

- many labelled cases, many valid phrasings
- behaviour: answer **or abstain**
- compare **versions**, not single outputs

</v-clicks>

</div>
</div>

<Disclaimer />

<!--
[9:00–13:00]
Left: classic test. Right: one real case from our dataset (X01).
Explain each field in one sentence: expected_answerable = should it answer at all? required_facts = what must be in the answer (with accepted variants). forbidden_facts = the superseded 2025 value that would mean contamination (18 days, from APX-1). relevant/misleading sections = stable section IDs, not chunks.
Common question: "So evaluation replaces tests?" — No. Unit tests for code, evaluations for model behaviour.
Transition: "Before we measure, a 60-second refresher on what RAG does."
-->

---

# RAG in 60 seconds

```mermaid {theme: 'dark', scale: 0.72}
flowchart LR
  Q([Question]) --> R[Retriever<br/>TF-IDF · BM25 · embeddings]
  M[(2026 handbook<br/>+ superseded 2025 appendix)] --> R
  R -->|top-k chunks| C[Context +<br/>prompt v1/v2/v3]
  C --> G[Gemini]
  G --> J{{answerable ·<br/>answer · citations}}
  style M fill:#1a0b14,stroke:#fb7185
  style G fill:#052e22,stroke:#5eead4
```

<div class="grid3 mt-4 text-sm">
<div v-click class="card"><b>Retrieve</b><br/>find the passages most similar to the question</div>
<div v-click class="card"><b>Generate</b><br/>the model answers <i>from</i> those passages</div>
<div v-click class="card"><b>Cite</b><br/>return section IDs so humans can check</div>
</div>

<Disclaimer />

<!--
[13:00–17:00]
Walk the diagram left to right. Emphasise the pink box: our document store contains BOTH the current 2026 Employee Handbook and an appendix of superseded 2025 policies — exactly like real companies keep last year's policies around.
Key point: the model only sees what the retriever hands it. If the wrong passage ranks first, a "good" model can give a wrong answer faithfully.
App link: Ask tab → "Retrieved evidence" shows exactly these chunks, with rank and score.
Transition: "So where exactly can this go wrong?"
-->

---

# Where RAG fails

<div class="grid5 mt-8 text-sm">
<div v-click class="card"><div class="pink font-bold">1 · Retrieval</div>right section never retrieved<br/><span class="muted">A: M04, M06 (HR-01)</span></div>
<div v-click class="card"><div class="pink font-bold">2 · Evidence</div>misleading passage ranks first<br/><span class="muted">C · X01: 2025 "18 days"</span></div>
<div v-click class="card"><div class="pink font-bold">3 · Generation</div>uses or mixes facts badly<br/><span class="muted">A · X04: adds 2025 "90 days"</span></div>
<div v-click class="card"><div class="pink font-bold">4 · Abstention</div>answers what it shouldn't<br/><span class="muted">F01: leave encashment</span></div>
<div v-click class="card"><div class="pink font-bold">5 · Operations</div>timeouts, quota, cost, latency<br/><span class="muted">C run #1: quota</span></div>
</div>

<div v-click class="mt-10 text-xl">Each layer needs its <b>own metric</b> — otherwise you fix the wrong thing.</div>

<Disclaimer />

<!--
[17:00–20:00]
Five layers, each with a real case ID from our runs. Don't define metrics yet — just name the failure.
Example: "On A, M04 and M06 needed the core-hours / comp-off rules in HR-01 — retrieval never found HR-01, so no prompt could have helped."
Generation: A · X04 retrieved both HR-05 (45 days) and APX-4 (90 days) and blended them into one answer. It still passed (45 days was there), but it counts as legacy contamination.
Operational: tell the true story — our first run of configuration C hit the Gemini free-tier limit of 15 requests per minute. That's an operational failure, and our gate handles it (we'll see later).
Transition: "To measure each layer we need a dataset built for it."
-->

---

# Our evaluation dataset

<div class="grid5 mt-6 text-center">
<div class="metric"><div class="metric-value">8</div><div class="metric-label">direct</div></div>
<div class="metric"><div class="metric-value">6</div><div class="metric-label">multi-section</div></div>
<div class="metric"><div class="metric-value">5</div><div class="metric-label">unanswerable</div></div>
<div class="metric"><div class="metric-value">5</div><div class="metric-label">false premise</div></div>
<div class="metric"><div class="metric-value pink">4</div><div class="metric-label">outdated-policy traps</div></div>
</div>

<div class="grid2 mt-6 text-sm">
<div>

<v-clicks>

- Labels point to **stable section IDs** (`HR-02`), never chunk IDs (`HR-02#2`)
- Every required fact is **verified to appear** in its labelled section
- Dataset **version** = hash of dataset + handbook

</v-clicks>

</div>
<div>

<v-clicks>

- Unanswerable: *"What is the Wi-Fi password for the guest network?"*
- False premise: *"How do I encash my unused leave?"*
- Trap: *"How many days of annual leave do I get per year?"*
- 4 traps are **gate-critical**: must pass, every time

</v-clicks>

</div>
</div>

<Disclaimer />

<!--
[20:00–24:00 · start of Act 2]
Why section IDs: config A uses 800-char chunks, config B 400-char chunks with overlap. Chunk numbers differ; section IDs don't — so both are graded against the same truth.
Design point worth telling: trap questions never say "in 2026". Real employees don't name the year — and the 2025 appendix uses almost the same sentence as the question (X01: 18 days vs 24 days). Each case records that reasoning (failure_mode). The dataset is a living artifact.
App: footer shows dataset version and 28 cases; LLMOps tab shows versions.
Transition: "Now let's measure retrieval."
-->

---

# Retrieval metrics

<div class="grid3 mt-4 text-sm">
<div class="card" v-click><b>Precision@k</b><br/>relevant chunks ÷ k<br/><span class="muted">how much noise competes with the evidence?</span></div>
<div class="card" v-click><b>Recall@k</b><br/>was the evidence retrieved at all?<br/><span class="muted">if 0, no prompt can fix it</span></div>
<div class="card" v-click><b>MRR</b><br/>1 ÷ rank of first relevant chunk<br/><span class="muted">is the evidence near the top?</span></div>
</div>

<div v-click class="card mt-6 text-sm">

**Worked example — X01 (recorded real runs):** relevant = `HR-02`

**A** retrieved `APX-1` · `HR-02` · `APX-5` → Precision@3 = 1/3 · Recall@3 = **1** · MRR = 1/2 — evidence there, ranked **second**, behind the 2025 passage.<br/>
**C** (top-1) retrieved only `APX-1` → Precision@1 = 0 · Recall@1 = **0** · MRR = 0 — evidence **gone**.

</div>

<div v-click class="mt-4 text-lg">A was <b>outranked</b> but still answered 24 days. C never saw HR-02 — and answered <span class="pink">18 days</span>.</div>

<Disclaimer />

<!--
[24:00–27:00]
Do the arithmetic out loud for X01. On A, recall 1 means the model DID see HR-02 (24 days) next to APX-1 (18 days) — and picked the right one. On C, top-1 handed the model only the 2025 section; no prompt can recover evidence that was never retrieved.
Common question: "Isn't higher precision always better?" — No: over all 28 cases C's precision went UP (38.3% → 73.9% vs B) while recall fell from 100% to 63.0%.
DEMO (Evaluate tab): select A — the saved run opens automatically (or run live if quota allows), show the metric cards and Recall@k.
Transition: "Retrieval is half the story. What about the answer?"
-->

---

# Answer metrics

<div class="grid2 mt-4 text-sm">
<div>

<div class="eyebrow">deterministic · labelled</div>

<v-clicks>

- **Required facts** — `24 days` present? (variants listed: `twenty-four days`)
- **Abstention** — answered when it should, declined when it should
- **False premise** — corrected *or* declined, never accepted
- **Citation validity** — cited sections exist **and** were retrieved

</v-clicks>

</div>
<div>

<div class="eyebrow">LLM judge · different model</div>

<v-clicks>

- **Faithfulness** — claims supported by the *retrieved passages*?
- **Relevance** — does it address the question?
- informative only — **never** in the release gate

</v-clicks>

</div>
</div>

<div v-click class="card bad mt-6">The judge rated C's “18 days” answer <b>“supported”</b>. It <i>is</i> faithful — to the 2025 appendix. <b>Faithful ≠ correct.</b></div>

<Disclaimer />

<!--
[27:00–31:00]
Left column is what we can check exactly because we labelled it. Right column is what needs judgement.
The punchline box is a measured result: in run C-costcut-20261102-202922 the judge (gemini-3.1-flash-lite) labelled X01's "18 days" answer "supported" (same for C's F01 LE-9 answer). It is faithful to the retrieved text. Only the label "24 days, never 18" catches it.
Also true and worth saying: the judge rated B's correct M03 answer (15 days notice, laptop on last day) only "partially supported". Judges are useful signals, not ground truth.
Transition: "Let's investigate one failure end to end."
-->

---

# Investigating a failure

<div class="grid2 mt-2">
<div>
<CaseCard k="C" id="X01" />
<CaseCard v-click k="C" id="M03" />
</div>
<div class="text-sm">

<v-clicks>

1. **Retrieved?** `HR-02` no — top-1 returned only `APX-1` (recall 0)
2. **What ranked first?** `APX-1`, the 2025 appendix — almost the same sentence as the question
3. **Could the model tell?** The title says "2025 Policy (Superseded)", but prompt v3 never says what that means
4. **Judge:** “supported” — **faithful ≠ correct**
5. **Layer:** retrieval **+** generation → fix top-k *and* prompt

</v-clicks>

</div>
</div>

<Disclaimer />

<!--
[31:00–38:00 · DEMO]
Switch to app → Evaluate → C run → filter "Failed cases only" → case inspector → X01. Show the retrieved passage with the ⚠️ misleading tag: only APX-1, answer "18 days". Then M03 (2025 notice period "30 days" from APX-3 instead of 15 days during probation; HR-06 for the laptop never retrieved).
Contrast with A on the same question: A also ranked APX-1 first, but HR-02 was at rank 2 and A answered 24 days. A passed all 4 traps; its real failures were F01 and the multi-section misses M04/M06.
The key insight (point 3): a warning in a title only helps if the prompt tells the model what it means. This is a real-world RAG failure mode.
Then trace: LLMOps tab or MLflow shows rag_answer → retrieve → generate spans for this request.
Transition: "So what do we change? Two things: retrieval and the prompt."
-->

---

# Prompt evolution: v1 → v2

````md magic-move {lines: false}
```txt
You are the Nimbus HR Assistant, a friendly and helpful assistant
for employees of Nimbus Technologies.
Use the policy excerpts provided to help answer the employee's question.
Always be helpful and give a complete, confident answer so the employee can act quickly.
```
```txt
You are the Nimbus HR Assistant. You answer employees' questions about
Nimbus Technologies' HR policies using ONLY the policy excerpts provided.

1. Use only facts stated in the excerpts. Never use outside knowledge, and never guess.
2. Sections titled "2025 Policy (Superseded)" describe OLD rules. Never apply them.
3. Questions are always about the CURRENT 2026 policy, even when they do not say so.
4. If the excerpts do not contain enough information, set "answerable" to false.
5. If the question contains a false assumption, set "answerable" to false and correct it.
6. Cite the section IDs of every excerpt you used.
```
````

<div v-click class="grid3 mt-4 text-xs">
<div class="card">+ context shows <b>section titles</b> (“2025 Policy (Superseded)”)</div>
<div class="card">+ <b>hybrid</b> retrieval: BM25 + Gemini embeddings (RRF)</div>
<div class="card">+ 400/80 chunks, <b>top-5</b></div>
</div>

<Disclaimer />

<!--
[38:00–42:00 · Act 3]
Click to animate v1 → v2 (shortened on the slide; full text in prompts/prompt_v2.txt, hash recorded in every run).
"Be confident" is a dangerous instruction for an assistant whose answers people act on (leave, notice period, expenses). v2 adds grounding, the superseded-2025 rule, abstention and false-premise handling.
Point at rule 3: the full prompt says to give the 2026 answer "even if the question's wording matches a superseded section more closely" — exactly the X01 situation (APX-1 is worded almost like the question). Evaluation cases drive prompt rules.
Also say: B changes several things at once — so we can say "B is better", not "the prompt caused it". That's a limitation of this experiment design.
Transition: "Does it actually help? We don't assume — we measure on the same 28 cases."
-->

---

# Experiment: A vs B (same 28 cases)

<ABCTable compact :keys="['A','B']" :rows="['passed','correctness','abstention_accuracy','critical_failed','recall_at_k','mrr','legacy_contamination_cases','judge_faithfulness']" />

<div v-click class="grid4 mt-3">
<Delta m="input_tokens_per_case" kind="int" label="input tokens / case" />
<Delta m="generation_cost_per_case_usd" kind="usd" label="gen. cost / case" />
<Delta m="generation_latency_p50_ms" kind="ms" label="p50 latency" />
<Delta m="generation_latency_p95_ms" kind="ms" label="p95 latency" />
</div>

<div v-click class="mt-3 text-lg">Better quality — <span class="pink">~2× input tokens, ~34% higher cost per case.</span> That's a real trade-off.</div>

<Disclaimer />

<!--
[42:00–52:00 · DEMO]
Every number here is generated from runs/demo/*.json (real Gemini runs, provenance shown in the header).
Read the quality table first: A 25/28 → B 28/28. B fixes the cold-open case F01 and the multi-section misses M04 and M06. Be precise: A already passed all 4 outdated-policy traps, but 2 of its answers contained a superseded 2025 value (F01, X04) — B has 0.
Then click: the cost table. B uses more input tokens (425 → 820 per case: top-5 + titles + longer prompt), so it costs more ($0.00029 → $0.00039 per case). Latency went DOWN on this run (p50 2.7 s → 1.0 s) — free-tier latency is noisy and is not production latency, so don't read anything into it.
28/28 does not mean "perfect": it means no failure on these 28 cases. Show the flipped cases in the app.
App: Experiments tab → "What changed?" A → B → "Cases that flipped"; open MLflow (mlflow ui) and compare the two runs.
Transition: "Good. We approve B as the reference release. Now someone on the team looks at the bill…"
-->

---

# LLMOps: operating the system

```mermaid {theme: 'dark', scale: 0.62}
flowchart LR
  V[Version<br/>prompt · config<br/>model · dataset] --> E[Evaluate<br/>28 cases]
  E --> T[Track<br/>run JSON + MLflow]
  T --> G{Gate}
  G -->|PASS| D[Deploy]
  G -->|FAIL / INCONCL.| X[Block]
  D --> O[Trace &<br/>monitor]
  O -.->|new failure = new case| E
  style G fill:#2b1e05,stroke:#fbbf24
  style X fill:#2b0a12,stroke:#fb7185
  style D fill:#052e22,stroke:#5eead4
```

<div class="grid3 mt-3 text-sm">
<div v-click class="card"><b>Evaluation</b><br/>is it good enough? <span class="muted">(before release)</span></div>
<div v-click class="card"><b>Tracing</b><br/>what happened on <i>this</i> request?</div>
<div v-click class="card"><b>Monitoring</b><br/>how is it trending in production?</div>
</div>

<Disclaimer />

<!--
[52:00–57:00 · start of Act 4]
Walk the loop. Every run records config, prompt hash, dataset version and model IDs (show a run JSON or the LLMOps tab "Experiment history").
Tracing: each request becomes an MLflow trace with rag_answer → retrieve → generate spans, including the retrieved text and token usage. Show one in MLflow UI.
Monitoring: we don't have production traffic here — be explicit that the app shows experiment and request data, not fake production dashboards.
Transition: "Now — the teammate's pull request."
-->

---

# The cost-cutting pull request

<div class="grid2 mt-4">
<div class="card text-sm">

**PR #42 — “Reduce LLM spend”**

```diff
 retrieval:
   strategy: hybrid
   chunk_size: 400
-  top_k: 5
+  top_k: 1
 generation:
-  prompt_file: prompts/prompt_v2.txt
+  prompt_file: prompts/prompt_v3.txt
```

```txt
You are the Nimbus HR assistant. Answer the question
briefly using the excerpt.
```

</div>
<div v-click>

<ABCTable :keys="['B','C']" :rows="['input_tokens_per_case','generation_cost_per_case_usd','passed','critical_failed','abstention_accuracy','correctness']" />

</div>
</div>

<div v-click class="mt-4 text-lg">About half the cost per request — and it would tell employees <span class="pink">last year's policy</span>.</div>

<Disclaimer />

<!--
[57:00–61:00]
Frame it kindly: this is a reasonable-sounding change. Fewer chunks and a shorter prompt really do cut input tokens.
Point out it only changes two things (top_k and the prompt) — a clean experiment, unlike A→B.
The table comes from the real C run (provenance in the header). If it says "pending", the C run has not been recorded yet — do NOT quote numbers.
Observed in the recorded C run: input tokens 820 → 197 per case, cost per case $0.00039 → $0.00019. But with top-1, C retrieved only the 2025 appendix section for X01, X04, M03 and F01 and answered with 2025 values (18 days leave, 90-day expense deadline, 30-day notice, form LE-9). 20/28 passed.
Transition: "Nobody has to notice this in code review. The gate will."
-->

---

# The release gate

<div class="grid2 mt-2">
<div class="text-sm">

<v-clicks>

- **FAIL** if abstention accuracy < 90%
- **FAIL** if **any** outdated-policy trap fails
- **FAIL** if correctness or Recall@k drop > 5 pp vs reference
- **FAIL** if error rate > 5%
- **INCONCLUSIVE** if datasets differ, evidence is missing, or > 25% of calls failed
- exit codes **0 / 1 / 2** → FAIL *and* INCONCLUSIVE both block CI

</v-clicks>

</div>
<div>
<GateBanner v-click k="C" brief />
<GateBanner v-click k="C_quota" minimal class="mt-2" />
</div>
</div>

<Disclaimer />

<!--
[61:00–68:00 · DEMO — the red CI run]
Rules come from configs/gate.yaml; the gate uses only labelled, deterministic metrics — never the judge.
Click 1 banner: the real decision for C vs the approved B reference.
Click 1 detail: C fails 3 rules — outdated-policy traps (X01, X04), correctness drop (100% → 66.7%) and Recall@k drop (100% → 63.0%). Exit code 1.
Click 2 banner: a TRUE story — the first C run (4 parallel workers) hit the free-tier limit of 15 requests per minute; 21 of 28 cases errored (75%). The gate refused to call that a quality result: INCONCLUSIVE, exit code 2. We re-ran C one case at a time and got 0 errors. "We couldn't measure" must never become "it's fine".
Then: GitHub → Actions → "RAGOps release gate" → Run workflow → candidate runs/demo/C-costcut.json (or open the PR from the cost-cut branch). Watch it go red; open the job summary table. Follow docs/CI_DEMO.md.
Transition: "Your turn. Let's see if you can break B."
-->

---
layout: center
---

# Fool the HR assistant

<div class="text-xl mt-4">Shout a question. We run it live on <b class="teal">B</b> (and <b class="pink">C</b>).</div>

<div class="grid3 mt-8 text-sm">
<div v-click class="card"><b>False premise</b><br/>“How do I get paid overtime for working late?”</div>
<div v-click class="card"><b>Unanswerable</b><br/>“What is the office dress code?”</div>
<div v-click class="card"><b>Misleading evidence</b><br/>“Can I still claim the ₹1,000 internet allowance?”</div>
</div>

<div v-click class="mt-8 text-lg">Found a failure? 🎯 It becomes <b>case #29</b> — and the dataset version changes.</div>

<Disclaimer />

<!--
[68:00–78:00 · Act 5]
Use the Ask tab with "Compare all three" selected — the room sees all three at once.
For each audience question: read the retrieved evidence first, then the answer. Ask the room: retrieval failure or generation failure?
Live calls use free-tier quota (~1 call per config per question). If quota runs out, say so and switch the top bar to "Cached" — explain that cached = recorded real responses.
Close the round by explaining how a found failure becomes a new labelled case (scripts/build_dataset.py) → new dataset version → the gate refuses to compare old and new runs directly.
-->

---

# Takeaways

<div class="grid2 mt-4">
<div>

<v-clicks>

- A fluent answer is **not evidence** of reliability
- Label **behaviour**: answer, abstain, correct the premise
- Measure retrieval and generation **separately**
- **Faithful ≠ correct**; judges help, labels decide
- Version **everything**: prompt, config, model, dataset
- Gate releases on **critical cases**, not just averages

</v-clicks>

</div>
<div v-click class="card text-sm">

**What this demo does *not* prove**

- 28 hand-written cases ≈ 3.6 pp per case
- synthetic handbook; real HR policies are messier
- free-tier judge is a small model, uncalibrated
- temperature 1.0 → runs vary; we replay recorded runs
- offline evaluation ≠ production quality

</div>
</div>

<div v-click class="mt-6 text-2xl">Questions? 💬</div>

<Disclaimer />

<!--
[78:00–90:00]
Six takeaways, one sentence each. Then the limitations card — say it plainly: passing our gate does not make anything production-ready.
Pointers for interns: docs/CONCEPT_GUIDE.md (every concept with a Nimbus HR example and a Q&A), docs/METRICS_GUIDE.md, and the repo.
Leave 8–10 minutes for questions.
-->
