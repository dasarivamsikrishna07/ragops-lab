"""MLflow experiment tracking + request tracing, with a no-op fallback.

Tracing must never break the demo: if MLflow is missing, disabled (RAGOPS_MLFLOW=0), or
errors, every helper silently degrades to a no-op. The run JSON files under runs/ remain
the source of truth; MLflow is the browsable view of them.
"""
from __future__ import annotations

import contextlib
import json
import os
import threading
from pathlib import Path
from typing import Any

from .config import ROOT

EXPERIMENT_NAME = "RAGOps Lab — Nimbus HR"
_state = {"ready": None, "last_trace": None}
_lock = threading.Lock()


def tracking_uri() -> str:
    env = os.getenv("MLFLOW_TRACKING_URI")
    if env:
        return env
    return "sqlite:///" + (ROOT / "mlflow.db").as_posix()


def enabled() -> bool:
    if os.getenv("RAGOPS_MLFLOW", "1").lower() in {"0", "false", "no", "off"}:
        return False
    if _state["ready"] is not None:
        return bool(_state["ready"])
    with _lock:  # one-time init; concurrent set_experiment calls would reset the tracer
        if _state["ready"] is not None:
            return bool(_state["ready"])
        try:
            os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
            import mlflow

            mlflow.set_tracking_uri(tracking_uri())
            mlflow.set_experiment(EXPERIMENT_NAME)
            _state["ready"] = True
        except Exception as exc:  # noqa: BLE001
            print(f"[ragops] MLflow disabled: {exc}")
            _state["ready"] = False
        return bool(_state["ready"])


class _NoSpan:
    def set_outputs(self, *_a, **_k):
        pass

    def set_attribute(self, *_a, **_k):
        pass


@contextlib.contextmanager
def span(name: str, span_type: str, inputs: dict[str, Any]):
    """MLflow span when tracing is on; otherwise a harmless stand-in."""
    if not enabled():
        yield _NoSpan()
        return
    import mlflow

    try:
        cm = mlflow.start_span(name=name, span_type=span_type)
        s = cm.__enter__()
    except Exception:  # noqa: BLE001
        yield _NoSpan()
        return
    try:
        s.set_inputs(inputs)
        yield s
    finally:
        try:
            cm.__exit__(None, None, None)
            if span_type == "CHAIN":
                _state["last_trace"] = mlflow.get_last_active_trace_id()
        except Exception:  # noqa: BLE001
            pass


def last_trace_id() -> str | None:
    return _state["last_trace"]


def log_evaluation_run(run: dict[str, Any], run_path: Path) -> str | None:
    """Log one evaluation run (params, metrics, tags, artifacts). Returns the MLflow run ID."""
    if not enabled():
        return None
    import mlflow

    try:
        s = run["summary"]
        cfg = run["config"]
        with mlflow.start_run(run_name=run["run_id"]) as active:
            mlflow.log_params({
                "config": cfg["name"], "retrieval_strategy": cfg["retrieval_strategy"],
                "chunk_size": cfg["chunk_size"], "chunk_overlap": cfg["chunk_overlap"], "top_k": cfg["top_k"],
                "prompt_version": cfg["prompt_version"], "prompt_hash": cfg["prompt_hash"],
                "context_format": cfg["context_format"], "dataset_version": run["dataset"]["version"],
                "generator_model": run["models"]["generator"]["model"],
                "judge_model": run["models"]["judge"]["model"] if run.get("judge_enabled") else "disabled",
                "embedding_model": run["models"]["embedding_model"], "mode": run["mode"],
            })
            metrics = {k: v for k, v in s.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
            mlflow.log_metrics(metrics)
            mlflow.set_tags({"provenance": run["provenance"], "run_id": run["run_id"],
                             "dataset_version": run["dataset"]["version"]})
            mlflow.log_artifact(str(run_path))
            per_case = [{k: c.get(k) for k in ("case_id", "case_type", "passed", "failure_reason")}
                        for c in run["cases"]]
            mlflow.log_text(json.dumps(per_case, indent=1), "per_case.json")
            return active.info.run_id
    except Exception as exc:  # noqa: BLE001
        print(f"[ragops] MLflow logging skipped: {exc}")
        return None
