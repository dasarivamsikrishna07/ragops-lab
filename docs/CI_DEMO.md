# CI demo — a real GitHub Actions run that goes red

> FICTIONAL TRAINING SIMULATION — ORBIT-7 is fictional. This material is not real spacecraft operating guidance.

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
| `runs/reference.json` | the approved B run (real, live) |
| `release/candidate.json` | the currently released candidate = the approved B run → **PASS** |
| `runs/demo/C-costcut.json` | the real C run → gates to **FAIL** |
| `runs/demo/C-costcut-quota-exhausted.json` | the real C run that hit the free-tier quota → **INCONCLUSIVE** |

Regenerate all of these from real runs with `python scripts/prepare_demo_artifacts.py`.

## One-time setup (before the session)

```powershell
cd "C:\Users\dasari\Documents\Evaluation and LLMOps\ragops-lab"
gh auth login                       # once
git add -A
git commit -m "RAGOps Lab workshop"
gh repo create ragops-lab --private --source . --push
gh run watch                        # first run on main should be GREEN
```

Check first that `.env` is **not** staged (`git status` must not list it; it is in `.gitignore`).

## Option 1 — the teammate's pull request (most realistic; prepare the day before)

```powershell
git switch -c teammate/cost-cut
Copy-Item runs\demo\C-costcut.json release\candidate.json
git commit -am "Reduce LLM spend: top_k 5 -> 1, shorter prompt (prompt_v3)"
git push -u origin teammate/cost-cut
gh pr create --title "Reduce LLM spend" --body "Fewer retrieved chunks and a one-line prompt cut input tokens per request." --base main
git switch main
```

The push triggers the workflow on the branch; the PR shows a red ❌ check. On stage: open the PR →
**Checks** → *Release gate* → show the failed step and the summary table. Use **Re-run jobs** to show it live.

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
  the failed rules and case IDs (verify the exact rules on the day from `runs/demo/gate-C-costcut.json`).

## Troubleshooting

| Problem | Fix |
|---|---|
| `gh: not logged in` | `gh auth login` |
| Workflow not listed | push the `.github/workflows` folder to the default branch first |
| Run queued for long | GitHub-hosted runners can queue; show a previous red run from the Actions history |
| No internet | show the same command locally: `python -m ragops.gate --candidate runs/demo/C-costcut.json` (say clearly that this is the local CLI, not GitHub Actions) |
