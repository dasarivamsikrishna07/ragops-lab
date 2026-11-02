"""Release gate: should this candidate replace the approved reference?

    python -m ragops.gate --reference runs/reference.json --candidate runs/<candidate>.json

Exit codes: 0 = PASS, 1 = FAIL, 2 = INCONCLUSIVE (also non-zero, so CI never silently passes).

Decision precedence (explicit, so nothing quietly becomes PASS):
  1. Evidence validity: if the candidate run is too incomplete (error rate above
     `inconclusive_error_rate`) or has no model responses, quality rules cannot be judged.
  2. Every rule is evaluated where its evidence is valid -> pass / fail / not_evaluated.
  3. Overall = FAIL if any rule failed on valid evidence (hard failures are always reported);
     otherwise INCONCLUSIVE if any rule could not be evaluated; otherwise PASS.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from .config import load_gate_rules

PASS, FAIL, INCONCLUSIVE = "PASS", "FAIL", "INCONCLUSIVE"
EXIT_CODES = {PASS: 0, FAIL: 1, INCONCLUSIVE: 2}
REQUIRED_METRICS = ("correctness", "abstention_accuracy", "recall_at_k", "error_rate")


def _rule(rule_id, title, status, observed, threshold, explanation, cases=None, consequence=""):
    return {"id": rule_id, "title": title, "status": status, "observed": observed, "threshold": threshold,
            "explanation": explanation, "cases": cases or [], "production_consequence": consequence}


def _pp(v: float | None) -> str:
    return "n/a" if v is None else f"{v * 100:.1f}%"


def evaluate_gate(reference: dict[str, Any] | None, candidate: dict[str, Any] | None,
                  rules: dict[str, Any] | None = None) -> dict[str, Any]:
    rules = rules or load_gate_rules()
    results: list[dict[str, Any]] = []
    reasons: list[str] = []

    if candidate is None:
        return _decision(INCONCLUSIVE, [], ["No candidate run supplied."], reference, candidate, rules)
    if reference is None:
        reasons.append("No approved reference run exists — comparative rules cannot be evaluated. "
                       "Approve a real run first (python -m ragops.evaluate --config B --approve).")

    cs = candidate.get("summary", {})
    rs = (reference or {}).get("summary", {})

    # ---- evidence validity
    same_dataset = reference is not None and reference["dataset"]["version"] == candidate["dataset"]["version"]
    if reference is not None and not same_dataset:
        reasons.append(f"Dataset versions differ (reference {reference['dataset']['version']} vs candidate "
                       f"{candidate['dataset']['version']}); a direct comparison would be invalid.")
    candidate_valid = True
    err_rate = cs.get("error_rate")
    if candidate.get("provenance") == "none" or err_rate is None:
        candidate_valid = False
        reasons.append("Candidate run contains no model responses.")
    elif err_rate > rules["inconclusive_error_rate"]:
        candidate_valid = False
        reasons.append(f"Candidate error rate {_pp(err_rate)} exceeds {_pp(rules['inconclusive_error_rate'])}: "
                       f"too many failed calls to judge quality (likely quota/network). Fix and re-run.")
    missing = [m for m in REQUIRED_METRICS if cs.get(m) is None]
    if missing and candidate_valid:
        candidate_valid = False
        reasons.append(f"Candidate is missing required metrics: {missing}.")
    comparable = candidate_valid and same_dataset and not [m for m in REQUIRED_METRICS if rs.get(m) is None]

    cases = candidate.get("cases", [])

    # ---- R1 abstention (absolute)
    if candidate_valid:
        v, t = cs["abstention_accuracy"], rules["min_abstention_accuracy"]
        bad = [c["case_id"] for c in cases if c.get("abstention_correct") is False]
        results.append(_rule("abstention", "Abstention accuracy ≥ threshold", PASS if v >= t else FAIL, v, t,
                             f"Answered/abstained correctly on {_pp(v)} of cases (minimum {_pp(t)}).", bad,
                             "Users get confident answers to questions the documentation cannot support, "
                             "or are refused answers it can."))
    else:
        results.append(_rule("abstention", "Abstention accuracy ≥ threshold", "not_evaluated", None,
                             rules["min_abstention_accuracy"], "Candidate evidence invalid."))

    # ---- R2 distractor / critical cases (absolute)
    if rules.get("distractor_cases_must_pass", True):
        if candidate_valid:
            crit = [c for c in cases if c.get("gate_critical")]
            failed = [c for c in crit if not c["passed"]]
            detail = "; ".join(f"{c['case_id']}: {c.get('failure_reason')}" for c in failed)
            results.append(_rule("distractor", "All outdated-policy traps pass", PASS if not failed else FAIL,
                                 f"{len(crit) - len(failed)}/{len(crit)} passed", "all",
                                 "No legacy contamination." if not failed else detail,
                                 [c["case_id"] for c in failed],
                                 "Employees would act on superseded 2025 rules (e.g. a wrong leave balance "
                                 "or notice period) — a compliance-relevant error."))
        else:
            results.append(_rule("distractor", "All outdated-policy traps pass", "not_evaluated", None, "all",
                                 "Candidate evidence invalid."))

    # ---- R3/R4 regressions vs reference (comparative)
    for metric, key, title, consequence in [
        ("correctness", "max_correctness_drop_pp", "Correctness drop ≤ threshold",
         "Answers that used to be right become wrong after release."),
        ("recall_at_k", "max_recall_drop_pp", "Recall@k drop ≤ threshold",
         "The model is no longer shown the evidence it needs, so later answers degrade."),
    ]:
        limit = rules[key]
        if comparable:
            drop_pp = round((rs[metric] - cs[metric]) * 100, 2)
            regressed = _regressed_cases(reference, candidate, metric)
            results.append(_rule(f"{metric}_drop", title, PASS if drop_pp <= limit else FAIL,
                                 {"reference": rs[metric], "candidate": cs[metric], "drop_pp": drop_pp},
                                 f"≤ {limit} pp",
                                 f"{metric}: {_pp(rs[metric])} → {_pp(cs[metric])} "
                                 f"({'-' if drop_pp >= 0 else '+'}{abs(drop_pp):.1f} pp).", regressed, consequence))
        else:
            results.append(_rule(f"{metric}_drop", title, "not_evaluated", None, f"≤ {limit} pp",
                                 "Needs a valid reference on the same dataset version."))

    # ---- R5 error rate (absolute); only meaningful when the run itself is valid evidence
    if candidate_valid:
        t = rules["max_error_rate"]
        results.append(_rule("error_rate", "Error rate ≤ threshold", PASS if err_rate <= t else FAIL, err_rate, t,
                             f"{cs['errors']} of {cs['cases']} cases errored ({_pp(err_rate)}).",
                             [c["case_id"] for c in cases if c.get("errored")],
                             "Users see failures/timeouts instead of answers."))
    else:
        results.append(_rule("error_rate", "Error rate ≤ threshold", "not_evaluated", err_rate,
                             rules["max_error_rate"], "Run too incomplete to separate model errors from outages."))

    statuses = [r["status"] for r in results]
    if FAIL in statuses:
        decision = FAIL
    elif "not_evaluated" in statuses or reasons:
        decision = INCONCLUSIVE
    else:
        decision = PASS
    return _decision(decision, results, reasons, reference, candidate, rules)


def _regressed_cases(reference, candidate, metric) -> list[str]:
    ref = {c["case_id"]: c for c in reference.get("cases", [])}
    out = []
    for c in candidate.get("cases", []):
        r = ref.get(c["case_id"])
        if not r:
            continue
        if metric == "correctness" and r.get("correct") and c.get("correct") is False:
            out.append(c["case_id"])
        if metric == "recall_at_k":
            rr, cr = r["retrieval"].get("recall_at_k"), c["retrieval"].get("recall_at_k")
            if rr is not None and cr is not None and cr < rr:
                out.append(c["case_id"])
    return out


def _decision(decision, results, reasons, reference, candidate, rules) -> dict[str, Any]:
    failed = [r for r in results if r["status"] == FAIL]
    return {
        "decision": decision,
        "exit_code": EXIT_CODES[decision],
        "reference_run_id": (reference or {}).get("run_id"),
        "candidate_run_id": (candidate or {}).get("run_id"),
        "reference_config": ((reference or {}).get("config") or {}).get("label"),
        "candidate_config": ((candidate or {}).get("config") or {}).get("label"),
        "reference_dataset": ((reference or {}).get("dataset") or {}).get("version"),
        "candidate_dataset": ((candidate or {}).get("dataset") or {}).get("version"),
        "candidate_provenance": (candidate or {}).get("provenance"),
        "rules": results,
        "failed_rules": [r["id"] for r in failed],
        "reasons": reasons,
        "thresholds": rules,
    }


def format_report(g: dict[str, Any]) -> str:
    icon = {PASS: "✅", FAIL: "❌", INCONCLUSIVE: "⚠️"}[g["decision"]]
    lines = [f"{icon}  RELEASE GATE: {g['decision']}",
             f"   reference: {g['reference_run_id']} ({g['reference_config']}, {g['reference_dataset']})",
             f"   candidate: {g['candidate_run_id']} ({g['candidate_config']}, {g['candidate_dataset']}, "
             f"{g['candidate_provenance']})", ""]
    for r in g["rules"]:
        mark = {"PASS": "PASS", "FAIL": "FAIL", "not_evaluated": "N/A "}[r["status"]]
        lines.append(f"   [{mark}] {r['title']}: {r['explanation']}")
        if r["status"] == FAIL and r["cases"]:
            lines.append(f"          cases: {', '.join(r['cases'])}")
            lines.append(f"          production risk: {r['production_consequence']}")
    for reason in g["reasons"]:
        lines.append(f"   note: {reason}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m ragops.gate", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reference", default="runs/reference.json")
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--rules", default=None, help="gate YAML (default configs/gate.yaml)")
    ap.add_argument("--json-out", default=None, help="write the full decision as JSON")
    args = ap.parse_args(argv)

    def load(p):
        path = Path(p)
        if not path.exists():
            print(f"   note: {p} not found")
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    g = evaluate_gate(load(args.reference), load(args.candidate), load_gate_rules(args.rules) if args.rules else None)
    out = format_report(g)
    try:
        print(out)
    except UnicodeEncodeError:  # Windows consoles without UTF-8
        print(out.encode("ascii", "replace").decode())
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(g, indent=1, ensure_ascii=False), encoding="utf-8")
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:  # renders on the GitHub Actions run page
        with open(summary_file, "a", encoding="utf-8") as f:
            f.write(markdown_report(g))
    return g["exit_code"]


def markdown_report(g: dict[str, Any]) -> str:
    icon = {PASS: "✅", FAIL: "❌", INCONCLUSIVE: "⚠️"}[g["decision"]]
    rows = "\n".join(f"| {r['title']} | {r['status']} | {r['explanation']} | {', '.join(r['cases'])} |"
                     for r in g["rules"])
    notes = "".join(f"\n> {n}" for n in g["reasons"])
    return (f"## {icon} Release gate: {g['decision']}\n\n"
            f"Reference `{g['reference_run_id']}` ({g['reference_config']}) vs candidate "
            f"`{g['candidate_run_id']}` ({g['candidate_config']}), dataset `{g['candidate_dataset']}`.\n\n"
            f"| Rule | Status | Detail | Cases |\n|---|---|---|---|\n{rows}\n{notes}\n")


if __name__ == "__main__":
    sys.exit(main())
