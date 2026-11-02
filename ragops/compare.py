"""Compare two evaluation runs.

    python -m ragops.compare runs/<a>.json runs/<b>.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

# (metric, higher_is_better)
METRICS = [
    ("pass_rate", True), ("correctness", True), ("abstention_accuracy", True), ("critical_failed", False),
    ("recall_at_k", True), ("precision_at_k", True), ("mrr", True), ("citation_validity", True),
    ("judge_faithfulness", True), ("judge_relevance", True), ("legacy_contamination_cases", False),
    ("error_rate", False), ("generation_latency_p50_ms", False), ("generation_latency_p95_ms", False),
    ("input_tokens_per_case", False), ("generation_cost_per_case_usd", False),
]
CONFIG_KEYS = ["retrieval_strategy", "chunk_size", "chunk_overlap", "top_k", "prompt_version", "prompt_hash",
               "context_format"]


def compare_runs(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    sa, sb = a["summary"], b["summary"]
    rows = []
    for m, higher_better in METRICS:
        va, vb = sa.get(m), sb.get(m)
        delta = None if va is None or vb is None else round(vb - va, 6)
        verdict = "n/a"
        if delta is not None:
            verdict = "same" if abs(delta) < 1e-9 else ("better" if (delta > 0) == higher_better else "worse")
        rows.append({"metric": m, "a": va, "b": vb, "delta": delta, "verdict": verdict})
    config_diff = [{"key": k, "a": a["config"].get(k), "b": b["config"].get(k)}
                   for k in CONFIG_KEYS if a["config"].get(k) != b["config"].get(k)]
    for k in ("generator", "judge"):
        ma, mb = a["models"][k]["model"], b["models"][k]["model"]
        if ma != mb:
            config_diff.append({"key": f"{k}_model", "a": ma, "b": mb})
    ca = {c["case_id"]: c for c in a["cases"]}
    flips = []
    for c in b["cases"]:
        prev = ca.get(c["case_id"])
        if prev and prev["passed"] != c["passed"]:
            flips.append({"case_id": c["case_id"], "case_type": c["case_type"],
                          "change": "fixed" if c["passed"] else "regressed",
                          "reason_now": c.get("failure_reason"), "reason_before": prev.get("failure_reason")})
    same_dataset = a["dataset"]["version"] == b["dataset"]["version"]
    return {
        "a": a["run_id"], "b": b["run_id"], "a_label": a["config"]["label"], "b_label": b["config"]["label"],
        "same_dataset": same_dataset,
        "warning": None if same_dataset else "Different dataset versions: metric differences are NOT a valid comparison.",
        "provenance": {"a": a["provenance"], "b": b["provenance"]},
        "metrics": rows, "config_diff": config_diff, "case_flips": flips,
        "worst_regressions": [r for r in rows if r["verdict"] == "worse"],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m ragops.compare")
    ap.add_argument("run_a")
    ap.add_argument("run_b")
    args = ap.parse_args(argv)
    a = json.loads(Path(args.run_a).read_text(encoding="utf-8"))
    b = json.loads(Path(args.run_b).read_text(encoding="utf-8"))
    cmp = compare_runs(a, b)
    print(f"{cmp['a_label']} ({cmp['a']}, {cmp['provenance']['a']})  →  {cmp['b_label']} ({cmp['b']}, {cmp['provenance']['b']})")
    if cmp["warning"]:
        print("WARNING:", cmp["warning"])
    print("\nConfiguration differences:")
    for d in cmp["config_diff"]:
        print(f"  {d['key']:20} {d['a']!s:>12} → {d['b']}")
    print("\nMetrics:")
    for r in cmp["metrics"]:
        print(f"  {r['metric']:30} {r['a']!s:>12} → {r['b']!s:<12} {r['verdict']}")
    print("\nCases that changed:")
    for f in cmp["case_flips"]:
        print(f"  {f['case_id']:4} {f['change']:9} {f['reason_now'] or ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
