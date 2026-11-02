"""Promote verified real runs to demo artifacts and regenerate the slide data.

    python scripts/prepare_demo_artifacts.py                       # latest run of each config
    python scripts/prepare_demo_artifacts.py --a runs/A-....json --b runs/B-....json --c runs/C-....json

What it does:
  1. copies the chosen A/B/C runs to runs/demo/{A-baseline,B-improved,C-costcut}.json
  2. sets release/candidate.json = the approved reference's run (default branch stays green)
  3. runs the release gate for B and C against runs/reference.json and stores the decisions
  4. writes slides/data/results.json — the ONLY source of numbers used by the slides

Nothing here calls a model; it only reorganises real, existing run files.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ragops.compare import compare_runs  # noqa: E402
from ragops.config import load_gate_rules  # noqa: E402
from ragops.evaluate import REFERENCE_PATH, list_runs, load_run  # noqa: E402
from ragops.gate import evaluate_gate  # noqa: E402

DEMO = ROOT / "runs" / "demo"
NAMES = {"A": "A-baseline", "B": "B-improved", "C": "C-costcut"}
SHOWCASE = ["F01", "X01", "X02", "X03", "X04", "M02", "M03", "U04", "D02"]


def latest(prefix: str) -> str | None:
    for r in list_runs():  # newest first
        if r["config"]["name"] == prefix and r["provenance"] != "none" and r["summary"]["error_rate"] < 0.25:
            return r["path"]
    return None


def case_view(run: dict, cid: str) -> dict | None:
    c = next((x for x in run["cases"] if x["case_id"] == cid), None)
    if not c:
        return None
    return {"passed": c["passed"], "answer": c.get("answer", ""), "retrieved": c.get("retrieved_sections", []),
            "citations": c.get("citations_raw", []), "reason": c.get("failure_reason"),
            "layer": c.get("failure_layer"), "answerable": c.get("predicted_answerable"),
            "judge": (c.get("judge") or {}).get("faithfulness"), "question": c["question"],
            "legacy": [g[0] for g in c.get("legacy_contamination", [])]}


def slim(run: dict | None) -> dict | None:
    if not run:
        return None
    return {"run_id": run["run_id"], "created_at": run["created_at"], "provenance": run["provenance"],
            "dataset": run["dataset"]["version"], "config": run["config"], "models": run["models"],
            "summary": run["summary"], "per_category": run["per_category"],
            "cases": {cid: case_view(run, cid) for cid in SHOWCASE},
            "failures": [{"id": c["case_id"], "type": c["case_type"], "reason": c.get("failure_reason"),
                          "layer": c.get("failure_layer")} for c in run["cases"] if not c["passed"]]}


def main() -> int:
    ap = argparse.ArgumentParser()
    for k in "abc":
        ap.add_argument(f"--{k}")
    args = ap.parse_args()
    DEMO.mkdir(parents=True, exist_ok=True)
    runs: dict[str, dict | None] = {}
    for key, name in NAMES.items():
        src = getattr(args, key.lower()) or latest(name)
        if src:
            run = load_run(src)
            shutil.copyfile(src, DEMO / f"{name}.json")
            runs[key] = run
            print(f"{key}: {run['run_id']} ({run['provenance']}) -> runs/demo/{name}.json")
        else:
            runs[key] = None
            print(f"{key}: no complete run found")

    reference = load_run(REFERENCE_PATH) if REFERENCE_PATH.exists() else None
    if reference:
        (ROOT / "release").mkdir(exist_ok=True)
        shutil.copyfile(REFERENCE_PATH, ROOT / "release" / "candidate.json")
        print(f"release/candidate.json = approved reference {reference['run_id']}")
    rules = load_gate_rules()
    gates = {}
    for key in ("B", "C"):
        if runs.get(key):
            g = evaluate_gate(reference, runs[key], rules)
            gates[key] = g
            (DEMO / f"gate-{NAMES[key]}.json").write_text(json.dumps(g, indent=1, ensure_ascii=False), encoding="utf-8")
            print(f"gate {key}: {g['decision']} {g['failed_rules']}")
    quota = DEMO / "C-costcut-quota-exhausted.json"
    if quota.exists():
        gates["C_quota"] = evaluate_gate(reference, load_run(quota), rules)

    data = {
        "reference": {"run_id": reference["run_id"], "approval": reference.get("approval")} if reference else None,
        "runs": {k: slim(v) for k, v in runs.items()},
        "compare_AB": compare_runs(runs["A"], runs["B"]) if runs.get("A") and runs.get("B") else None,
        "compare_BC": compare_runs(runs["B"], runs["C"]) if runs.get("B") and runs.get("C") else None,
        "gates": {k: {"decision": g["decision"], "failed_rules": g["failed_rules"], "rules": g["rules"],
                      "reasons": g["reasons"], "candidate": g["candidate_run_id"]} for k, g in gates.items()},
        "thresholds": rules,
    }
    out = ROOT / "slides" / "data" / "results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
