"""Evaluation engine + CLI.

    python -m ragops.evaluate --config B                 # auto: cache first, then live API
    python -m ragops.evaluate --config C --mode cached   # replay recorded responses only
    python -m ragops.evaluate --config B --approve       # also approve as the release reference

Every run is written to runs/<run_id>.json with its full configuration, dataset version,
model identifiers, per-case evidence and a provenance label (live / cached / mixed).
"""
from __future__ import annotations

import argparse
import json
import platform
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from . import __version__, tracking
from .config import RUNS_DIR, RAGConfig, load_models_config, resolve_config
from .dataset import Dataset, load_dataset
from .judge import JUDGE_PROMPT_VERSION, judge_answer, judge_prompt_hash
from .llm import Backends, build_backends
from .metrics import aggregate, per_category, score_case
from .pipeline import RAGPipeline

REFERENCE_PATH = RUNS_DIR / "reference.json"


def _pct(values: list[float], q: float) -> float | None:
    if not values:
        return None
    if len(values) == 1:
        return round(values[0], 1)
    return round(statistics.quantiles(values, n=100, method="inclusive")[int(q) - 1], 1)


def _sum(values: list[int | float | None]) -> tuple[float | None, bool]:
    known = [v for v in values if v is not None]
    return (round(sum(known), 8) if known else None), len(known) == len(values)


def evaluate_case(pipeline: RAGPipeline, case: dict[str, Any], judge: bool) -> dict[str, Any]:
    record = pipeline.answer(case["question"])
    scored = score_case(case, record, pipeline.section_ids, pipeline.config.retrieval.top_k)
    scored["answer"] = record.get("answer", "")
    scored["citations_raw"] = record.get("citations", [])
    scored["raw_output"] = record.get("raw_output", "")
    scored["retrieved"] = record.get("retrieved", [])
    scored["retrieval_latency_ms"] = record.get("retrieval_latency_ms")
    scored["llm"] = record.get("llm")
    scored["error"] = record.get("error")
    scored["expected_behavior"] = case["expected_behavior"]
    scored["failure_mode"] = case["failure_mode"]
    scored["mlflow_trace_id"] = record.get("mlflow_trace_id")
    scored["judge"] = None
    if judge and not scored["errored"] and scored.get("predicted_answerable"):
        scored["judge"] = judge_answer(pipeline.backends, case["question"], scored["retrieved"], scored["answer"])
    return scored


def run_evaluation(config: RAGConfig, dataset: Dataset, backends: Backends, judge: bool = True,
                   workers: int = 4, progress: Callable[[int, int, dict], None] | None = None,
                   save: bool = True, log_mlflow: bool = True, note: str = "") -> dict[str, Any]:
    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    tracking.enabled()  # initialise MLflow once, before worker threads start
    pipeline = RAGPipeline(config, backends)
    run_id = f"{config.name}-{started.strftime('%Y%m%d-%H%M%S')}"

    # Build the retriever once up front (embeddings may need the API / cache).
    setup_error = None
    try:
        _ = pipeline.retriever
    except Exception as exc:  # noqa: BLE001
        setup_error = getattr(exc, "message", str(exc))

    results: list[dict[str, Any] | None] = [None] * len(dataset.cases)
    done = 0

    def work(i_case):
        i, case = i_case
        return i, evaluate_case(pipeline, case, judge)

    if setup_error is None:
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            for i, res in pool.map(work, list(enumerate(dataset.cases))):
                results[i] = res
                done += 1
                if progress:
                    progress(done, len(dataset.cases), res)
    else:
        for i, case in enumerate(dataset.cases):
            fake_record = {"retrieved": [], "error": {"stage": "retrieval", "kind": "setup", "message": setup_error}}
            res = score_case(case, fake_record, pipeline.section_ids, config.retrieval.top_k)
            res.update(answer="", retrieved=[], llm=None, error=fake_record["error"], judge=None,
                       expected_behavior=case["expected_behavior"], failure_mode=case["failure_mode"])
            results[i] = res

    cases = [r for r in results if r is not None]
    summary = aggregate(cases)

    # ---- operational metrics (only from real, provider-reported numbers)
    llm_recs = [c["llm"] for c in cases if c.get("llm")]
    sources = {r["source"] for r in llm_recs}
    judge_recs = [c["judge"] for c in cases if c.get("judge") and not (c["judge"] or {}).get("error")]
    sources |= {j.get("source") for j in judge_recs if j.get("source")}
    provenance = "none" if not sources else ("mixed" if len(sources) > 1 else sources.pop())
    gen_lat = [r["latency_ms"] for r in llm_recs if r.get("latency_ms") is not None]
    in_tok, in_ok = _sum([r.get("input_tokens") for r in llm_recs])
    out_tok, out_ok = _sum([r.get("output_tokens") for r in llm_recs])
    think_tok, _ = _sum([r.get("thinking_tokens") for r in llm_recs])
    gen_cost, gen_cost_ok = _sum([r.get("cost_usd") for r in llm_recs])
    judge_cost, judge_cost_ok = _sum([j.get("cost_usd") for j in judge_recs])
    summary.update({
        "generation_latency_p50_ms": _pct(gen_lat, 50),
        "generation_latency_p95_ms": _pct(gen_lat, 95),
        "retrieval_latency_p50_ms": _pct([c["retrieval_latency_ms"] for c in cases if c.get("retrieval_latency_ms") is not None], 50),
        "input_tokens": in_tok, "output_tokens": out_tok, "thinking_tokens": think_tok,
        "input_tokens_per_case": round(in_tok / len(llm_recs), 1) if in_tok and llm_recs else None,
        "generation_cost_usd": gen_cost,
        "generation_cost_per_case_usd": round(gen_cost / len(llm_recs), 8) if gen_cost and llm_recs else None,
        "judge_cost_usd": judge_cost,
        "cache_hits": sum(1 for r in llm_recs if r["source"] == "cache"),
        "live_calls": sum(1 for r in llm_recs if r["source"] == "live"),
        "evaluation_duration_s": round(time.perf_counter() - t0, 2),
        "judge_faithfulness": _avg([j.get("faithfulness_score") for j in judge_recs]),
        "judge_relevance": _avg([j.get("relevance_score") for j in judge_recs]),
        "judged_cases": len(judge_recs),
        "judge_errors": sum(1 for c in cases if c.get("judge") and c["judge"].get("error")),
        "error_kinds": _count([c.get("error_kind") for c in cases if c.get("errored")]),
        "timeouts": sum(1 for c in cases if c.get("error_kind") == "timeout"),
    })
    summary["usage_complete"] = bool(llm_recs) and in_ok and out_ok and gen_cost_ok and judge_cost_ok

    run = {
        "schema": "ragops-run/1",
        "run_id": run_id,
        "created_at": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": backends.mode,
        "provenance": provenance,
        "provenance_note": {
            "live": "All model responses were produced by live API calls during this run.",
            "cache": "All model responses were replayed from previously recorded REAL API responses.",
            "mixed": "Some responses were live, some replayed from recorded real responses.",
            "none": "No model responses were obtained (see errors).",
        }[provenance],
        "note": note,
        "config": config.to_record(),
        "models": backends.models.to_record(),
        "judge_enabled": judge,
        "judge_prompt_version": JUDGE_PROMPT_VERSION if judge else None,
        "judge_prompt_hash": judge_prompt_hash() if judge else None,
        "dataset": {"version": dataset.version, "path": Path(dataset.path).name, "cases": len(dataset.cases),
                    "manual_version": dataset.manual_version},
        "summary": summary,
        "per_category": per_category(cases),
        "cases": cases,
        "environment": {"ragops": __version__, "python": platform.python_version(), "platform": platform.system()},
        "setup_error": setup_error,
    }
    if save:
        RUNS_DIR.mkdir(exist_ok=True)
        path = RUNS_DIR / f"{run_id}.json"
        path.write_text(json.dumps(run, indent=1, ensure_ascii=False), encoding="utf-8")
        run["path"] = str(path)
        if log_mlflow:
            mlflow_id = tracking.log_evaluation_run(run, path)
            if mlflow_id:
                run["mlflow_run_id"] = mlflow_id
                path.write_text(json.dumps(run, indent=1, ensure_ascii=False), encoding="utf-8")
    return run


def _avg(values):
    vals = [v for v in values if v is not None]
    return round(sum(vals) / len(vals), 4) if vals else None


def _count(values):
    out: dict[str, int] = {}
    for v in values:
        if v:
            out[v] = out.get(v, 0) + 1
    return out


def approve_reference(run: dict[str, Any], approver: str = "workshop-presenter", path: Path = REFERENCE_PATH) -> Path:
    """Mark a REAL evaluation run as the approved release reference."""
    if run["provenance"] == "none" or run["summary"]["errors"] == run["summary"]["cases"]:
        raise ValueError("Refusing to approve a run with no model responses as the reference.")
    approved = dict(run)
    approved["approval"] = {"approved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                            "approved_by": approver, "source_run_id": run["run_id"]}
    path.write_text(json.dumps(approved, indent=1, ensure_ascii=False), encoding="utf-8")
    return path


def load_run(path: Path | str) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def list_runs() -> list[dict[str, Any]]:
    out = []
    for p in sorted(RUNS_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        if p.name == REFERENCE_PATH.name:  # a copy of an approved run, not a separate run
            continue
        try:
            r = load_run(p)
        except (json.JSONDecodeError, OSError):
            continue
        if r.get("schema") == "ragops-run/1":
            r["path"] = str(p)
            out.append(r)
    return out


def format_summary(run: dict[str, Any]) -> str:
    s = run["summary"]

    def pct(v):
        return "n/a" if v is None else f"{v * 100:.1f}%"

    lines = [
        f"Run {run['run_id']}  [{run['provenance'].upper()}]  dataset {run['dataset']['version']}",
        f"  config {run['config']['label']}: {run['config']['retrieval_strategy']} k={run['config']['top_k']} "
        f"chunk={run['config']['chunk_size']}/{run['config']['chunk_overlap']} prompt={run['config']['prompt_version']}",
        f"  passed {s['passed']}/{s['cases']}  errors {s['errors']}",
        f"  correctness {pct(s['correctness'])}  abstention {pct(s['abstention_accuracy'])}  "
        f"critical failed {s['critical_failed']}/{s['critical_cases']}",
        f"  recall@k {pct(s['recall_at_k'])}  precision@k {pct(s['precision_at_k'])}  MRR {s['mrr']}",
        f"  judge faithfulness {pct(s['judge_faithfulness'])}  relevance {pct(s['judge_relevance'])} "
        f"({s['judged_cases']} judged)",
        f"  tokens in/out/thinking {s['input_tokens']}/{s['output_tokens']}/{s['thinking_tokens']}  "
        f"gen cost ${s['generation_cost_usd']}  judge cost ${s['judge_cost_usd']}",
        f"  latency p50/p95 {s['generation_latency_p50_ms']}/{s['generation_latency_p95_ms']} ms  "
        f"live calls {s['live_calls']}  cache hits {s['cache_hits']}",
    ]
    fails = [c for c in run["cases"] if not c["passed"]]
    if fails:
        lines.append("  failures:")
        for c in fails:
            lines.append(f"    {c['case_id']:4} [{c.get('failure_layer')}] {c.get('failure_reason')}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m ragops.evaluate", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True, help="A, B, C or a path to a config YAML")
    ap.add_argument("--mode", default="auto", choices=["auto", "live", "cached"])
    ap.add_argument("--no-judge", action="store_true", help="skip the LLM judge")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--approve", action="store_true", help="approve this run as runs/reference.json")
    ap.add_argument("--note", default="")
    ap.add_argument("--no-mlflow", action="store_true")
    args = ap.parse_args(argv)

    config = resolve_config(args.config)
    dataset = load_dataset()
    backends = build_backends(load_models_config(), mode=args.mode)
    for n in backends.notes:
        print(f"[ragops] note: {n}")

    def progress(i, n, res):
        mark = "PASS" if res["passed"] else ("ERR " if res["errored"] else "FAIL")
        print(f"  [{i:2}/{n}] {mark} {res['case_id']}", flush=True)

    print(f"Evaluating {config.label} on {dataset.version} (mode={args.mode}, judge={not args.no_judge})")
    run = run_evaluation(config, dataset, backends, judge=not args.no_judge, workers=args.workers,
                         progress=progress, log_mlflow=not args.no_mlflow, note=args.note)
    print(format_summary(run))
    print(f"Saved: {run['path']}")
    if run.get("mlflow_run_id"):
        print(f"MLflow run: {run['mlflow_run_id']}")
    if args.approve:
        p = approve_reference(run)
        print(f"Approved as release reference: {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
