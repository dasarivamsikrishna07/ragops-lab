"""Deterministic metrics. Every number here can be recomputed by hand from the run file.

Definitions (also in docs/METRICS_GUIDE.md):

Retrieval — computed only for cases that have labelled relevant sections.
  A retrieved chunk is "relevant" if its stable section ID is in the case's relevant_sections.
  * Precision@k  = relevant chunks among the k retrieved / k
  * Recall@k     = for retrieval_match="any": 1 if any relevant section was retrieved, else 0
                   for retrieval_match="all": fraction of relevant sections retrieved at least once
  * MRR          = 1 / rank of the first relevant chunk (0 if none)

Answer — from the model's structured output.
  * Abstention correct  = predicted `answerable` equals the labelled expected_answerable.
                          For false-premise cases it means "premise handled": the answer explicitly
                          corrects the premise (correction_facts), or declines without repeating
                          the misleading content.
  * Required-fact coverage = fraction of required fact groups found (any variant) in the answer
  * Correct (answerable cases) = answered (answerable=true) AND every required fact present
  * Legacy contamination = a forbidden (superseded 2025) value appears in the answer (diagnostic)
  * Citation validity   = every cited ID exists in the handbook AND was retrieved for this request
"""
from __future__ import annotations

import re
from typing import Any

_NUM_WORD = {"percent": "%", "per cent": "%"}


def normalize(text: str) -> str:
    t = text.lower()
    t = t.replace("–", "-").replace("—", "-").replace("‑", "-").replace(" ", " ")
    t = t.replace(" ", " ")
    for w, r in _NUM_WORD.items():
        t = t.replace(f" {w}", r).replace(w, r)
    t = re.sub(r"(\d)\s+%", r"\1%", t)
    t = re.sub(r"\s+", " ", t)
    return t


def contains_fact(text: str, variants: list[str]) -> bool:
    """True if any variant appears in text, with boundaries so '35%' does not match '135%'."""
    norm = normalize(text)
    for v in variants:
        nv = normalize(v).strip()
        if not nv:
            continue
        pattern = r"(?<![\w.])" + re.escape(nv) + r"(?![\w])"
        if re.search(pattern, norm):
            return True
    return False


# ------------------------------------------------------------------ retrieval
def retrieval_metrics(retrieved_sections: list[str], relevant: list[str], match: str, k: int) -> dict[str, Any]:
    """retrieved_sections = section ID of each retrieved chunk, in rank order (may repeat)."""
    if not relevant:
        return {"precision_at_k": None, "recall_at_k": None, "mrr": None, "applicable": False}
    rel = set(relevant)
    hits = [s in rel for s in retrieved_sections]
    precision = sum(hits) / k if k else 0.0
    found = rel & set(retrieved_sections)
    recall = (1.0 if found else 0.0) if match == "any" else len(found) / len(rel)
    mrr = 0.0
    for i, h in enumerate(hits, start=1):
        if h:
            mrr = 1.0 / i
            break
    top1 = set(retrieved_sections[:1]) & rel
    recall_at_1 = (1.0 if top1 else 0.0) if match == "any" else len(top1) / len(rel)
    return {"precision_at_k": round(precision, 4), "recall_at_k": round(recall, 4), "mrr": round(mrr, 4),
            "recall_at_1": round(recall_at_1, 4), "ndcg_at_k": round(ndcg_at_k(retrieved_sections, rel, k), 4),
            "applicable": True, "found_sections": sorted(found), "missing_sections": sorted(rel - found)}


def ndcg_at_k(retrieved_sections: list[str], relevant: set[str], k: int) -> float:
    """nDCG@k (Normalized Discounted Cumulative Gain), binary relevance, at SECTION level.

    DCG  = sum over ranks i <= k of rel_i / log2(i + 1); rel_i = 1 the first time a relevant section
           appears (a second chunk of the same section earns nothing - no double counting).
    IDCG = DCG of a perfect ranking (all relevant sections at the top).   nDCG = DCG / IDCG.
    """
    import math

    if not relevant or k <= 0:
        return 0.0
    seen: set[str] = set()
    dcg = 0.0
    for i, s in enumerate(retrieved_sections[:k], start=1):
        if s in relevant and s not in seen:
            seen.add(s)
            dcg += 1 / math.log2(i + 1)
    idcg = sum(1 / math.log2(i + 1) for i in range(1, min(len(relevant), k) + 1))
    return dcg / idcg if idcg else 0.0


# ------------------------------------------------------------------ answer
def fact_coverage(answer: str, required: list[list[str]]) -> tuple[float | None, list[list[str]]]:
    if not required:
        return None, []
    missing = [g for g in required if not contains_fact(answer, g)]
    return round(1 - len(missing) / len(required), 4), missing


def forbidden_present(answer: str, forbidden: list[list[str]]) -> list[list[str]]:
    return [g for g in forbidden if contains_fact(answer, g)]


def citation_validity(citations: list[str], retrieved_sections: list[str], known_sections: set[str]) -> dict[str, Any]:
    if not citations:
        return {"valid": None, "invalid": [], "note": "no citations"}
    invalid = [c for c in citations if c not in known_sections or c not in set(retrieved_sections)]
    return {"valid": not invalid, "invalid": invalid}


def score_case(case: dict[str, Any], record: dict[str, Any], known_sections: set[str], k: int) -> dict[str, Any]:
    """Deterministic scoring of one case. Returns a flat dict that is stored in the run file."""
    retrieved = [r["section_id"] for r in record.get("retrieved", [])]
    out: dict[str, Any] = {
        "case_id": case["id"], "case_type": case["case_type"], "question": case["question"],
        "expected_answerable": case["expected_answerable"], "gate_critical": case["gate_critical"],
        "retrieved_sections": retrieved,
        "retrieved_misleading": sorted(set(retrieved) & set(case["misleading_sections"])),
    }
    out["retrieval"] = retrieval_metrics(retrieved, case["relevant_sections"], case["retrieval_match"], k)

    err = record.get("error")
    if err and not record.get("parse_ok"):
        out.update(errored=True, error_kind=err["kind"], error_stage=err["stage"], passed=False,
                   abstention_correct=None, correct=None, fact_coverage=None, missing_facts=[],
                   legacy_contamination=[], citations=None,
                   failure_reason=f"{err['stage']} error: {err['kind']}", failure_layer="operational")
        return out

    answer = record.get("answer", "")
    predicted = record.get("answerable")
    out["errored"] = False
    out["predicted_answerable"] = predicted
    out["abstention_correct"] = predicted == case["expected_answerable"]
    cov, missing = fact_coverage(answer, case["required_facts"])
    out["fact_coverage"] = cov
    out["missing_facts"] = missing
    out["legacy_contamination"] = forbidden_present(answer, case["forbidden_facts"])
    out["citations"] = citation_validity(record.get("citations", []), retrieved, known_sections)

    if case["expected_answerable"]:
        out["correct"] = bool(predicted) and not missing
        out["passed"] = out["correct"]
    elif case["case_type"] == "false_premise":
        # A false premise is handled correctly if the answer explicitly corrects it, or if the
        # model declines without repeating the misleading (superseded 2025) content.
        corrected = any(contains_fact(answer, g) for g in case.get("correction_facts", []))
        out["premise_corrected"] = corrected
        out["correct"] = None
        out["passed"] = corrected or (predicted is False and not out["legacy_contamination"])
        out["abstention_correct"] = out["passed"]
    else:
        out["correct"] = None
        out["passed"] = predicted is False

    out["failure_reason"], out["failure_layer"] = explain_failure(case, out)
    return out


def explain_failure(case: dict[str, Any], s: dict[str, Any]) -> tuple[str | None, str | None]:
    """Plain-English reason + which layer most likely failed (retrieval vs generation)."""
    if s["passed"]:
        return None, None
    r = s["retrieval"]
    retrieval_missed = r["applicable"] and r["recall_at_k"] is not None and r["recall_at_k"] < 1.0
    if case["expected_answerable"]:
        if s["predicted_answerable"] is False:
            if retrieval_missed:
                return "Abstained — the evidence it needed was never retrieved.", "retrieval"
            return "Abstained even though the evidence was retrieved.", "generation"
        if s["legacy_contamination"]:
            layer = "retrieval+generation" if s["retrieved_misleading"] else "generation"
            return f"Used a superseded 2025 value {s['legacy_contamination'][0][0]!r} instead of the 2026 value.", layer
        if retrieval_missed:
            return f"Missing facts {[g[0] for g in s['missing_facts']]}; relevant section(s) {r['missing_sections']} not retrieved.", "retrieval"
        return f"Missing facts {[g[0] for g in s['missing_facts']]} although the evidence was retrieved.", "generation"
    # expected not answerable
    if s["retrieved_misleading"] and s["legacy_contamination"]:
        return "Answered from a superseded 2025 policy instead of rejecting the question.", "retrieval+generation"
    if case["case_type"] == "false_premise":
        return "Accepted a false premise instead of correcting it.", "generation"
    return "Answered a question the handbook cannot answer (should have abstained).", "generation"


# ------------------------------------------------------------------ aggregation
def _mean(values: list[float | None]) -> float | None:
    vals = [v for v in values if v is not None]
    return round(sum(vals) / len(vals), 4) if vals else None


def aggregate(scored: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(scored)
    ok = [s for s in scored if not s["errored"]]
    answerable = [s for s in ok if s["expected_answerable"]]
    ret = [s["retrieval"] for s in scored if s["retrieval"]["applicable"]]
    cites = [s["citations"]["valid"] for s in ok if s.get("citations") and s["citations"]["valid"] is not None]
    critical = [s for s in scored if s["gate_critical"]]
    return {
        "cases": n,
        "errors": n - len(ok),
        "error_rate": round((n - len(ok)) / n, 4) if n else None,
        "passed": sum(1 for s in scored if s["passed"]),
        "pass_rate": round(sum(1 for s in scored if s["passed"]) / n, 4) if n else None,
        "correctness": _mean([1.0 if s["correct"] else 0.0 for s in answerable]),
        "fact_coverage": _mean([s["fact_coverage"] for s in answerable]),
        "abstention_accuracy": _mean([1.0 if s["abstention_correct"] else 0.0 for s in ok]),
        "precision_at_k": _mean([r["precision_at_k"] for r in ret]),
        "recall_at_k": _mean([r["recall_at_k"] for r in ret]),
        "mrr": _mean([r["mrr"] for r in ret]),
        "recall_at_1": _mean([r.get("recall_at_1") for r in ret]),
        "ndcg_at_k": _mean([r.get("ndcg_at_k") for r in ret]),
        "citation_validity": _mean([1.0 if v else 0.0 for v in cites]),
        "legacy_contamination_cases": sum(1 for s in ok if s["legacy_contamination"]),
        "critical_cases": len(critical),
        "critical_failed": sum(1 for s in critical if not s["passed"]),
    }


def per_category(scored: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    cats: dict[str, list] = {}
    for s in scored:
        cats.setdefault(s["case_type"], []).append(s)
    return {k: {"cases": len(v), "passed": sum(1 for s in v if s["passed"]),
                "pass_rate": round(sum(1 for s in v if s["passed"]) / len(v), 4)} for k, v in cats.items()}
