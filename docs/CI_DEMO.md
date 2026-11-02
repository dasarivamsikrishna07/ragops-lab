# CI demo — a real GitHub Actions run that goes red

> FICTIONAL TRAINING EXAMPLE — Nimbus Technologies and its HR policies are fictional. This is not real HR, legal or payroll guidance.

The workflow [`.github/workflows/release-gate.yml`](../.github/workflows/release-gate.yml) runs on every
push and pull request, and on demand:

1. **Unit tests (no API key)** — `pytest` (dataset integrity, metrics, gate logic, parsing, cache…)
2. **Release gate** — `python -m ragops.gate --reference runs/reference.json --candidate <candidate>`
   Exit 0 = PASS (green) · 1 = FAIL (red) · 2 = INCONCLUSIVE (red). A Markdown summary table is
   written to the job's summary page and `gate-decision.json` is uploaded as an artifact.

**No Gemini key is stored in GitHub.** The gate re-checks evaluation artifacts that were produced by
real Gemini runs locally (`runs/reference.json`, `runs/demo/*.json`, `release/candidate.json`).
That is a deliberate design choice: the CI job verifies the *decision*, the local run produced the *evidence*.
(Extension: add a `GEMINI_API_KEY` repository secret and a job that re-runs the evaluation live.)

## State of the default branch (stays green)

| File | Content |
|---|---|
| `runs/reference.json` | the approved B run `B-improved-20261102-202659` (real; 28/28) |
| `release/candidate.json` | the currently released candidate = the approved B run → **PASS** |
| `runs/demo/C-costcut.json` | the real C run `C-costcut-20261102-202922` (20/28) → gates to **FAIL** |
| `runs/demo/C-costcut-quota-exhausted.json` | the real C run `C-costcut-20261102-202747` that hit the free-tier per-minute limit (21 of 28 cases errored) → **INCONCLUSIVE** |

Regenerate all of these from real runs with `python scripts/prepare_demo_artifacts.py`.

## Already set up — verified in real GitHub Actions

- Repository (private): https://github.com/dasarivamsikrishna07/ragops-lab
- `main`: **Unit tests ✅ · Release gate ✅ PASS**
- Pull request **#1 "Reduce LLM spend"** (branch `teammate/cost-cut`, which sets
  `release/candidate.json` = the real C run): https://github.com/dasarivamsikrishna07/ragops-lab/pull/1
  → **Unit tests ✅ · Release gate ❌ FAIL** (exit code 1; outdated-policy traps X01/X04, correctness drop 33.3 pp, recall drop 37.0 pp)

Because the example domain moved to the Nimbus HR handbook, push the regenerated run files to `main` and to
`teammate/cost-cut` before the session and check that the latest PR run shows the outdated-policy rule failing.

## Option 1 — show the pull request (most realistic)

Open PR #1 → **Checks** → *Release gate* → the failed step and the summary table.
Click **Re-run jobs** to show it running live (~1–2 minutes).

To recreate it from scratch on another repository:

```powershell
git switch -c teammate/cost-cut
Copy-Item runs\demo\C-costcut.json release\candidate.json
git commit -am "Reduce LLM spend: top_k 5 -> 1, shorter prompt (prompt_v3)"
git push -u origin teammate/cost-cut
gh pr create --title "Reduce LLM spend" --body "Fewer chunks + one-line prompt." --base main
git switch main
```

## Option 2 — run it on demand (works any time, ~1 minute)

```powershell
gh workflow run release-gate.yml -f candidate=runs/demo/C-costcut.json
gh run watch
```

or GitHub → **Actions** → *RAGOps release gate* → **Run workflow** → candidate `runs/demo/C-costcut.json`.
Run it again with `runs/demo/B-improved.json` to show a green run for contrast.

## What the audience should see

- *Unit tests* job: green (the code is fine).
- *Release gate* job: red, with `RELEASE GATE: FAIL` in the log and a table in the run summary naming
  the failed rules and case IDs: **All outdated-policy traps pass** (X01 answered the 2025 value "18 days",
  X04 "90 days"), **Correctness drop** (100.0% → 66.7%) and **Recall@k drop** (100.0% → 63.0%).
  Abstention (92.9%) and error rate (0%) pass. Source: `runs/demo/gate-C-costcut.json`.
- Talking point: C is cheaper (197 vs 820 input tokens per case) and its Precision@k even *rose* (38.3% → 73.9%) —
  the gate still blocks it, because with top-1 the 2025 appendix section was often the only thing the model saw.

## Troubleshooting

| Problem | Fix |
|---|---|
| `gh: not logged in` | `gh auth login` |
| Workflow not listed | push the `.github/workflows` folder to the default branch first |
| Run queued for long | GitHub-hosted runners can queue; show a previous red run from the Actions history |
| No internet | show the same command locally: `python -m ragops.gate --candidate runs/demo/C-costcut.json` (say clearly that this is the local CLI, not GitHub Actions) |
