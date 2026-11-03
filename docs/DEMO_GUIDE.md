# How to demo RAGOps Lab — click by click

This guide is your script for the live part of the session. Follow it top to bottom. Each step lists:

- **Click**: exactly what to press.
- **Say**: what to tell the interns, in plain words. Read it aloud if you like.
- **They see**: what appears on screen. Every answer here is a recorded real Gemini answer.
- **If…**: what to do when something looks different.

<div class="one"><p><b>Golden rule:</b> keep the app in <b>Cached</b> mode, which is the top-right switch.</p>
<ul>
<li>Cached mode replays real answers that were recorded earlier, so it costs <b>zero API calls</b> and cannot fail on quota.</li>
<li>I checked that all 7 demo questions × 4 configs (A·B·C·D) have a recorded answer: <b>28/28 work offline</b>.</li>
<li>Only switch to Live for audience questions in Demo 2, and only if you want to.</li>
</ul></div>

## 0 · Before the session (10 minutes)

| # | Do this | Why |
|---|---|---|
| 1 | Open PowerShell and run:<br>`cd "C:\Users\dasari\Documents\Evaluation and LLMOps\ragops-lab"`<br>`.\.venv\Scripts\python -m app.server --port 8001` | Starts the app. Leave this window open, because closing it stops the app. |
| 2 | In the browser, open **http://127.0.0.1:8001** | The app. It always starts in **Cached** mode. |
| 3 | *(optional)* In a 2nd PowerShell window:<br>`.\.venv\Scripts\mlflow ui --backend-store-uri "sqlite:///C:/Users/dasari/Documents/Evaluation and LLMOps/ragops-lab/mlflow.db" --port 5000`<br>Then open http://127.0.0.1:5000 | MLflow (experiment tracking), for one optional step in Demo 1 |
| 4 | Open GitHub: **github.com/dasarivamsikrishna07/ragops-lab/pull/1** | The red release-gate check for Demo 2 |
| 5 | Open the deck **presentation/RAGOps_STAIR_ITR.pptx** in Presenter View | Slide numbers below refer to this deck |
| 6 | Projector washes out dark colours? Click the **sun icon** (top right) | Switches to light theme |

**Port 8000 is used by another app of yours.** Always use **8001**. Do not stop the other app.

## 1 · The app in one picture

The top bar has five tabs. They follow the story of the session in order: **Ask HR → Evaluate → Experiments → Release Gate → LLMOps**.

[[SHOT:01-ask-empty|The top bar. Left: the five tabs, one per "act" of the story. Right: Cached / Auto / Live mode switch, key icon (API key status), book icon (opens the HR handbook), sun icon (light/dark theme).]]

| Tab | What it shows | Use it when (deck slide) |
|---|---|---|
| **Ask HR** | Ask one question and see the answer, the evidence and (for D) the ToC route | Cold open (slides 3–4), Demo 1 (21), STAIR (30), Demo 2 (47) |
| **Evaluate** | One configuration scored on all 28 test cases | Demo 1, results (22–23), D result (33–34) |
| **Experiments** | A vs B vs C vs D side by side, plus the retrieval benchmark | Results (22), benchmark (32) |
| **Release Gate** | PASS / FAIL / INCONCLUSIVE for a candidate vs the approved reference | Gate (44–45), D's FAIL (33) |
| **LLMOps** | Versions, prompt diffs, quota, experiment history, request traces | LLMOps section (39–42) |

**The four configurations, which you will say a lot.** Each one changes **one thing**.

| Config | Search | Pieces given to the model | Prompt | One-line story |
|---|---|---|---|---|
| **A · Baseline** (blue) | TF-IDF (keyword) | 3 big chunks | v1 "be helpful and confident" | The first version anyone builds |
| **B · Improved** (orange) | Hybrid = BM25 + embeddings | 5 smaller chunks | v2 "only use the excerpts, prefer current policy" | The fix, and the approved **reference** |
| **C · Cost-cut** (green) | Hybrid | **only 1** chunk | v3 shorter | A teammate cut cost, and quality broke |
| **D · Hybrid + STAIR** (violet) | Hybrid **+ Table-of-Contents route** | 5 chunks | v2 (same as B) | Today's research idea, from IBM STAIR |

## 2 · Cold open: "Would you trust this answer?" (slides 3–4, about 3 min)

**Click:** Ask HR → click the first question chip **"How do I encash my unused leave at the end of the year?"** → tick only **A · Baseline** → **Ask**.

[[SHOT:02-ask-A-coldopen|A gives a confident, well-formatted answer: form LE-9, submit by 15 December, paid with January salary. The red pill "ANSWERED FROM THE 2025 POLICY" tells us it used an outdated rule.]]

**Say:**

- "Looks perfect, right? Clear steps, a form number, a date."
- "But encashment was **discontinued on 1 January 2026**. This answer comes from the *2025 appendix* of the handbook."
- "Would you ship this to every employee? This is why we **evaluate**."

**Then:**

1. Scroll down to **Retrieved evidence**. Rank #1 is **APX-5**, the red "2025" badge, a superseded policy.
2. Click it, or click the **book icon**. The handbook drawer opens on that section.

[[SHOT:04-manual-drawer|The handbook drawer: the real "Employee Handbook 2026". The APX sections at the end are the old 2025 rules that the bot should NOT use.]]

**Say:** "The model didn't 'hallucinate'. It faithfully read the **wrong page**. The bug is in *retrieval*, meaning what we fetched, not only in the model."

## 3 · Demo 1: compare all four (slide 21, about 4 min)

**Click:** click **Compare all (A·B·C·D)** under the config list → same encashment chip → **Ask**.

[[SHOT:03-ask-compare-ABCD|Four answer cards. A and C: red "Answered from the 2025 policy". B and D: amber "Declined"; they say encashment was discontinued on 1 Jan 2026.]]

| Card | What it says | Point to make |
|---|---|---|
| A | LE-9, 15 December | Old policy. TF-IDF found the 2025 page first. |
| B | "Discontinued on 1 January 2026" | Better search plus a stricter prompt fixed it |
| C | LE-9 again | Only **1** chunk, and it was the wrong one, so there's no chance to recover |
| D | "Discontinued on 1 January 2026" | Correct, and D ranked the **current** page (HR-02) first |

**Say:** "Same question, same model, four different answers. The only differences are *how we search* and *what we tell the model*. So how do we know which version is best? We can't eyeball 28 questions. That is evaluation."

**Optional chips** (each gives a nice contrast, all cached):

- **"How many days of annual leave do I get per year?"**: A, B and D say **24 days** (correct). C says **18 days**, the 2025 number.
- **"Within how many days must I submit an expense claim?"**: B and D say **45 days**. C says **90 days**, which is old. A mixes both, which is a subtle trap.
- **"What percentage salary hike…"**: all four **decline**. That is correct, because the handbook doesn't say. Teach: "a good bot knows when to say *I don't know*."

## 4 · STAIR on screen: the ToC route (slide 30, about 2 min)

**Click:** in the compare view, scroll the **D** card down to the **TOC ROUTE (STAIR-INSPIRED)** panel.

[[SHOT:03b-ask-D-toc-route|D's card shows the handbook's Table of Contents. #1 / #2 / #3 badges mark the sections the router picked ("Time and Leave › Annual Leave and Sick Leave"). The superseded 2025 chapter is greyed out at the bottom. In the evidence list each chunk shows its three ranks: BM25, Emb (embeddings), ToC.]]

**Say:**

- "This is the idea from IBM's STAIR paper. When *you* search a textbook, you don't read every page. You open the **Table of Contents** and jump to the right chapter."
- "D does the same thing. It first picks the chapter (**Time and Leave**) and then the section (**Annual Leave**)."
- "Look at the chunk ranks: BM25 and embeddings both liked the *old* APX-5 page (rank 1), but the ToC route ranked it **11th**. When we fuse the three lists with RRF, the current page wins."
- "Honest note: ours is **STAIR-inspired**. IBM *trained* a model; we didn't. We use the same idea, zero-shot."

## 5 · Evaluate: measure, don't guess (slides 22–23, about 5 min)

**Click:** **Evaluate** tab → **A · Baseline**. The saved run loads automatically.

**Never click "Run suite" on stage.** In Cached mode it only replays, but it's slow and not needed.

[[SHOT:05-evaluate-A|Run A on all 28 test cases: 25/28 passed, correctness 89%, abstention 96%, 0/4 traps failed, Recall@k 91%, MRR 0.75. Below: pass rate by case type and where the failures happened.]]

**Explain each tile in one line:**

| Tile | Plain meaning |
|---|---|
| **Cases passed 25/28** | 25 of 28 test questions fully right |
| **Correctness** | The answer contains every required fact |
| **Abstention accuracy** | Answered when it should, said "I don't know" when it should |
| **Outdated-policy traps failed** | Questions designed to catch 2025 answers. **Must be 0** to release. |
| **Recall@k** | Did we fetch the sections needed? |
| **MRR** (Mean Reciprocal Rank) | How high was the first right section? 1.0 means always first. |
| **Precision@k** | How much of what we fetched was useful |
| **Judge faithfulness / relevance** | A second LLM grades the answer. Informational only, not trusted alone. |

**Click:** scroll to **Cases** (filter *Failed*) → click **M04**. The inspector opens.

[[SHOT:07-case-inspector|The case inspector, shown here on D's M03. It has the question, the expected answer, "Why it failed", the failure layer (retrieval or generation), the model's answer and the evidence with RELEVANT tags.]]

**Say:** "Every failure gets a **layer**:

- **retrieval** means we didn't fetch the right page;
- **generation** means we fetched it, but the model wrote it wrong.

That tells you *what to fix*: the search, or the prompt."

**Then:** switch to **C · Cost-cut**. It scores 20/28 with 2 traps failed.

[[SHOT:06-evaluate-C|C, the cost-cut config: 20/28, correctness 67%, 2 of 4 outdated-policy traps failed, Recall@k 63%. But Precision@k is 74%, the best of all. Giving the model only 1 chunk saved tokens but broke quality.]]

**Click:** scroll down to see the **Failed (8)** list.

[[SHOT:06b-evaluate-C-scrolled|C's 8 failures. Multi-section questions fail most (2/6 passed): one chunk can't cover two sections. X01 and X04 used the 2025 values (18 days, 90 days).]]

**Bonus:** click **F05** (four-day work week). It is scored FAIL, but C's answer "Nimbus does not offer one" is a correct correction. **Say:** "Scorers make mistakes too. Read the failures before you trust any score."

## 6 · Experiments: change one thing, measure everything (slides 22, 32, about 4 min)

**Click:** the **Experiments** tab.

[[SHOT:08-experiments|All four configs on the same 28 cases. Pass rate: A 89%, B 100%, C 71%, D 96%. C has the best Precision@k but the worst everything else, so one metric alone can fool you.]]

**Say:** "C looks *great* on precision (74%), because it fetches only one piece. But recall falls to 63% and pass rate to 71%. **Never judge by one metric.**"

**Click:** scroll down to **Retrieval benchmark** → keep **k = 5**.

[[SHOT:08b-experiments-benchmark|Retrieval only, with no LLM calls: six search methods on the same chunks. Hybrid + STAIR (D's method) is best on Recall@1 (78%), MRR (0.95) and nDCG@5 (0.96).]]

**Say:**

- "Here we test only the **search**, with no answer model."
- "Recall@1 means: was the *first* result correct? TF-IDF gets 52%, BM25 65%, embeddings 63%, hybrid 63%, ToC router 74%, **hybrid + ToC 78%**."
- "Same direction as the IBM paper: structure helps."
- "**Honest caveat:** I wrote the ToC's practice questions myself, knowing the test set, so our gain is probably optimistic."

## 7 · Release gate: automate the "no" (slides 33–34, 44–45, about 6 min)

**Click:** **Release Gate** → candidate **C · Cost-cut (20/28)** → **Run release gate**.

[[SHOT:09-gate-FAIL-C|C vs the approved reference B → FAIL, exit code 1. Rule cards show what broke: outdated-policy traps (X01 18 days, X04 90 days), correctness drop 33.3 pp, recall drop 37.0 pp.]]

**Say:** "The gate compares a new version with the approved one, using **fixed rules written before the run**. A *human* doesn't decide on vibes; the rules do. Exit code 1 means CI goes red and the change can't merge."

**Click:** candidate **B · Improved** → Run release gate.

[[SHOT:09-gate-PASS-B|B is the reference itself, so PASS with exit code 0, which is green.]]

**Click:** candidate **C · Cost-cut — QUOTA HIT (7/28)** → Run release gate.

[[SHOT:09-gate-INCONCLUSIVE-C|INCONCLUSIVE, exit code 2. 75% of the calls failed because we hit the free-tier limit of 15 requests per minute. The gate refuses to judge broken evidence; it doesn't call it a PASS.]]

**Say:** "This really happened while I was preparing. **If you can't measure, you can't ship.** INCONCLUSIVE is not a PASS."

**Click:** candidate **D · Hybrid + STAIR (27/28)** → Run release gate.

[[SHOT:09-gate-FAIL-D|D fails one rule: correctness dropped 5.6 pp (100% → 94.4%), all because of one case, M03.]]

**The best teaching moment of the session.** Click **M03** in the correctness card, or Evaluate → D → M03.

- The test expects the phrase **"last working day"**.
- D answered **"returned on your last day"**. That means the same thing, but the rule-based check is strict.
- **Say:** "The gate blocked a *good* change because our *scorer* was too strict. This is an evaluator false negative. The fix is **not** to loosen the gate. We fix the test case, make a new dataset version, and re-run B and D. **Always read the failures before trusting a score.**"

**Do NOT click "Approve" on stage.** It makes the selected run the new reference and changes every later gate result.

## 8 · LLMOps: version everything, trace every request (slides 39–42, about 3 min)

**Click:** the **LLMOps** tab.

[[SHOT:10-ops|Versions in play: the exact retrieval, chunking, top-k and prompt hash for each config. Right: today's free-tier quota. Below: a prompt diff (v1 → v2), showing exactly which words changed.]]

**Say:**

- "Each run records a **fingerprint**: model, prompt hash, chunk size, dataset version. Then we can say *exactly* what changed between two runs."
- "Prompt v1 said *be confident*. v2 says *use ONLY the excerpts*. One sentence fixed the trap."

**Click:** scroll down.

[[SHOT:11-ops-scrolled|Experiment history (every run, with its MLflow ID) and request traces (every question you asked today, with its verdict, source and latency).]]

**Say:** "Evaluation asks *is it good enough?* A trace asks *what happened on THIS request?* Monitoring watches trends over days."

**Optional, MLflow at :5000:** open experiment *RAGOps Lab — Nimbus HR* → any run → **Traces** → the `retrieve` span shows the passages.

## 9 · Demo 2: CI on GitHub and "fool the HR bot" (slide 47, about 5 min)

1. **GitHub PR #1, "Reduce LLM spend"** → **Checks** → **Release gate ❌**. Open the job summary table.
   - **Say:** "The teammate's PR sets C as the release candidate. CI ran our gate automatically and blocked it. Nobody had to remember to check."
2. **Audience game.** Ask HR → Compare all → let interns type questions (leave, WFH, notice period, expenses…).
   - **Cached mode** works only for the 7 chips and the 28 test questions. For new questions you'll see a "not recorded" (`cache_miss`) message.
   - To answer new questions: switch to **Live**. A confirm dialog shows calls left today; click **Switch to Live**.

[[SHOT:12-live-confirm|Switching to Live asks first and shows today's free-tier quota. Each config answered costs 1 call, so Compare all costs 4 calls per question.]]

**Quota math:**

- The daily quota resets at **13:30 IST**, which is exactly when your session starts, so you'll have about 130 calls.
- The limit is **15 per minute**. "Compare all" uses 4 calls, so ask **at most 3 questions per minute**.
- For each answer, ask the room: *"Read the evidence first. Is it right? If not, which layer failed: retrieval or generation?"*
- **Close:** "A failure you find today becomes test case #29, which makes a new dataset version. The gate then refuses to compare old runs with new ones."

## 10 · If something goes wrong

| You see | Do this |
|---|---|
| Page won't load / "Could not reach the RAGOps API" | The server window was closed. Re-run step 0.1, then refresh. |
| Port already in use | Something else is on 8001. Use `--port 8002` and open :8002. |
| `cache_miss` | You're in Cached mode with a new question. Click a chip instead, or switch to Live. |
| `quota` / 429 error in Live | Wait 1 minute (per-minute limit). If it persists, switch back to **Cached** and say "recorded answers are real, just not fresh". |
| Answer differs from this guide (Live mode) | LLMs vary. Say "One answer proves nothing. That's why we evaluate on 28 cases." |
| Everything breaks | Stay in the deck. Slides 3–4, 22, 30–34 and 45 show the same results as pictures. |

## 11 · One-page cheat card (print or keep on your phone)

| Time | Tab | Click | Key line |
|---|---|---|---|
| Cold open | Ask HR | encashment chip → A → Ask | "Confident, well-formatted, **wrong**: 2025 policy." |
| Demo 1 | Ask HR | Compare all → Ask | "Same model, 4 answers. Only search and prompt changed." |
| STAIR | Ask HR | D card → ToC route | "Like a student using the Table of Contents. Old chapter ranked last." |
| Results | Evaluate | A → M04; then C | "Every failure has a layer: retrieval or generation." |
| Results | Experiments | top chart; benchmark k=5 | "C wins precision, loses everything else. Hybrid + ToC: R@1 0.78." |
| Gate | Release Gate | C → FAIL, B → PASS, C-quota → INCONCLUSIVE, D → FAIL | "Read the failure: M03 is the scorer's mistake." |
| LLMOps | LLMOps | versions, prompt diff, traces | "Version everything, trace every request." |
| Demo 2 | GitHub PR #1, then Ask HR Live | red check; audience questions | "Max 3 questions per minute on Compare all." |
