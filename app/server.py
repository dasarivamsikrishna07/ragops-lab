"""RAGOps Lab — workshop web app (FastAPI backend + React UI in app/web/dist).

    python -m app.server            # http://127.0.0.1:8000, opens the browser
    python -m app.server --port 8010 --no-browser

FICTIONAL TRAINING EXAMPLE — Nimbus Technologies and its HR policies are fictional.

The server is a thin layer over the `ragops` package: every number it returns comes from a
real evaluation run file or a real (live or recorded) model response. It adds no scoring logic.
"""
from __future__ import annotations

import argparse
import difflib
import json
import threading
import uuid
import webbrowser
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ragops import DISCLAIMER
from ragops import quota as quota_mod
from ragops.compare import compare_runs
from ragops.config import (MANUAL_PATH, NAMED_CONFIGS, RUNS_DIR, load_gate_rules, load_models_config,
                           resolve_config)
from ragops.dataset import load_dataset
from ragops.documents import load_document
from ragops.evaluate import REFERENCE_PATH, approve_reference, list_runs, load_run, run_evaluation
from ragops.gate import evaluate_gate
from ragops.llm import LLMError, build_backends, get_api_key
from ragops.pipeline import RAGPipeline
from ragops.tracking import tracking_uri
from ragops.traces import append_trace, read_traces

ROOT = Path(__file__).resolve().parent.parent
DIST = Path(__file__).resolve().parent / "web" / "dist"
BENCHMARK_PATH = RUNS_DIR / "retrieval" / "benchmark.json"
TOC_STRATEGIES = ("toc", "hybrid_toc")
DEMO_CASE_IDS = ("F01", "X01", "X04", "M03", "M02", "F05", "U04")
MODES = ("cached", "auto", "live")

app = FastAPI(title="RAGOps Lab", docs_url="/api/docs", openapi_url="/api/openapi.json")

# Evaluation always writes to RUNS_DIR; tests point this at a temp dir.
EVAL_OPTIONS: dict[str, Any] = {"save": True, "log_mlflow": True}


# ------------------------------------------------------------------ cached resources
_lock = threading.Lock()


@lru_cache(maxsize=None)
def _backends(mode: str):
    return build_backends(load_models_config(), mode=mode)


@lru_cache(maxsize=None)
def _pipeline(config_key: str, mode: str) -> RAGPipeline:
    return RAGPipeline(resolve_config(config_key), _backends(mode))


def _check_mode(mode: str) -> str:
    if mode not in MODES:
        raise HTTPException(400, f"mode must be one of {MODES}")
    return mode


def _check_config(key: str) -> str:
    if key not in NAMED_CONFIGS:
        raise HTTPException(400, f"unknown configuration {key!r}")
    return key


def _run_brief(r: dict[str, Any]) -> dict[str, Any]:
    """Summary of a run without the (large) per-case payload."""
    return {
        "run_id": r["run_id"], "created_at": r.get("created_at"), "mode": r.get("mode"),
        "provenance": r["provenance"], "provenance_note": r.get("provenance_note"),
        "config": r["config"], "models": r["models"], "dataset": r["dataset"], "summary": r["summary"],
        "judge_enabled": r.get("judge_enabled"), "mlflow_run_id": r.get("mlflow_run_id"),
        "path": Path(r["path"]).resolve().relative_to(ROOT).as_posix() if r.get("path") else None,
        "source": r.get("_source", "runs"),
    }


def _all_runs() -> list[dict[str, Any]]:
    """Runs in runs/ plus demo-only runs (e.g. the real quota-exhausted run) not already present."""
    runs = list_runs()
    seen = {r["run_id"] for r in runs}
    for p in sorted((RUNS_DIR / "demo").glob("*.json")):
        if p.name.startswith("gate-"):
            continue
        try:
            r = load_run(p)
        except (OSError, ValueError):
            continue
        if r.get("schema") == "ragops-run/1" and r["run_id"] not in seen:
            r["path"] = str(p)
            r["_source"] = "demo"
            runs.append(r)
            seen.add(r["run_id"])
    return runs


def _find_run(run_id: str) -> dict[str, Any]:
    for r in _all_runs():
        if r["run_id"] == run_id:
            return r
    raise HTTPException(404, f"run {run_id!r} not found")


def _reference() -> dict[str, Any] | None:
    return load_run(REFERENCE_PATH) if REFERENCE_PATH.exists() else None


# ------------------------------------------------------------------ metadata
@app.get("/api/meta")
def meta() -> dict[str, Any]:
    models = load_models_config()
    ds = load_dataset()
    by_id = {c["id"]: c for c in ds.cases}
    ref = _reference()
    return {
        "disclaimer": DISCLAIMER,
        "has_key": get_api_key() is not None,
        "models": models.to_record(),
        "dataset": {"version": ds.version, "cases": len(ds.cases),
                    "types": sorted({c["case_type"] for c in ds.cases})},
        "configs": {k: resolve_config(k).to_record() for k in NAMED_CONFIGS},
        "demo_questions": [{"case_id": cid, "question": by_id[cid]["question"]} for cid in DEMO_CASE_IDS if cid in by_id],
        "gate_rules": load_gate_rules(),
        "reference": _run_brief(ref) | {"approval": ref.get("approval")} if ref else None,
        "mlflow_uri": tracking_uri(),
    }


@app.get("/api/manual")
def manual() -> list[dict[str, Any]]:
    return [{"section_id": s.section_id, "title": s.title, "text": s.text,
             "legacy": s.section_id.startswith("APX")} for s in load_document(MANUAL_PATH)]


@app.get("/api/dataset")
def dataset() -> dict[str, Any]:
    ds = load_dataset()
    return {"version": ds.version, "cases": ds.cases}


# ------------------------------------------------------------------ ask
class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    configs: list[str] = Field(default_factory=lambda: ["B"])
    mode: str = "cached"


@app.post("/api/ask")
def ask(req: AskRequest) -> dict[str, Any]:
    mode = _check_mode(req.mode)
    question = req.question.strip()
    if not question:
        raise HTTPException(400, "question is empty")
    out: dict[str, Any] = {}
    for key in req.configs:
        _check_config(key)
        cfg = resolve_config(key)
        try:
            rec = _pipeline(key, mode).answer(question)
        except Exception as exc:  # noqa: BLE001 — never crash the demo
            rec = {"error": {"stage": "setup", "kind": getattr(exc, "kind", "unknown"),
                             "message": getattr(exc, "message", str(exc))},
                   "retrieved": [], "retrieval": {"strategy": cfg.retrieval.strategy, "top_k": cfg.retrieval.top_k},
                   "config": key, "question": question}
        if rec.get("llm"):
            append_trace(rec)
        rec.pop("user_message", None)
        rec["config_key"] = key
        rec["config_label"] = cfg.label
        out[key] = rec
    return {"question": question, "mode": mode, "records": out}


# ------------------------------------------------------------------ ToC router (STAIR-inspired)
def _toc_config_key() -> str | None:
    """The named configuration whose retriever uses the ToC router (D), if any."""
    for k in NAMED_CONFIGS:
        try:
            if resolve_config(k).retrieval.strategy in TOC_STRATEGIES:
                return k
        except Exception:  # noqa: BLE001 — a broken config must not take down /api/toc
            continue
    return None


@lru_cache(maxsize=1)
def _toc_router():
    """TocRouter over the handbook, built with CACHED backends only (never calls an API)."""
    from ragops import toc as toc_mod  # added alongside config D; import lazily

    key = _toc_config_key()
    if key is not None:
        router = getattr(_pipeline(key, "cached").retriever, "router", None)
        if router is not None:
            return router
    return toc_mod.TocRouter(_toc_tree(), _backends("cached").embeddings)


@lru_cache(maxsize=1)
def _toc_tree():
    from ragops import toc as toc_mod

    return toc_mod.load_toc({s.section_id: s.title for s in load_document(MANUAL_PATH)})


@app.get("/api/toc")
def toc(question: str | None = None) -> dict[str, Any]:
    try:
        from ragops import toc as toc_mod  # noqa: F401
    except ImportError as exc:
        raise HTTPException(404, "ToC router not available (ragops.toc missing)") from exc
    out: dict[str, Any] = dict(_toc_tree().to_record())
    out.update(question=question.strip() if question else None, route=None, note=None,
               label="STAIR-inspired (zero-shot ToC router) — not the STAIR model")
    if not out["question"]:
        out["note"] = "No question given — returning the ToC only."
        return out
    try:
        with _lock:
            router = _toc_router()
        out["route"] = router.route(out["question"])
    except LLMError as exc:
        if exc.kind == "cache_miss":
            out["note"] = ("not recorded — this question's embedding is not in runs/cache, so the ToC route "
                           "cannot be computed in cached mode (no API calls are made).")
        else:
            out["note"] = f"ToC route unavailable ({exc.kind}): {exc.message}"
    except Exception as exc:  # noqa: BLE001 — never crash the demo
        out["note"] = f"ToC route unavailable: {exc}"
    return out


@app.get("/api/retrieval-benchmark")
def retrieval_benchmark() -> dict[str, Any]:
    if not BENCHMARK_PATH.exists():
        raise HTTPException(404, "retrieval benchmark not generated yet (runs/retrieval/benchmark.json)")
    try:
        return json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HTTPException(500, f"benchmark.json unreadable: {exc}") from exc


# ------------------------------------------------------------------ runs, compare
@app.get("/api/runs")
def runs() -> list[dict[str, Any]]:
    ref = _reference()
    ref_id = (ref or {}).get("approval", {}).get("source_run_id") or (ref or {}).get("run_id")
    return [_run_brief(r) | {"is_reference": r["run_id"] == ref_id} for r in _all_runs()]


@app.get("/api/runs/{run_id}")
def run_detail(run_id: str) -> dict[str, Any]:
    r = _find_run(run_id)
    r = dict(r)
    r["path"] = Path(r["path"]).resolve().relative_to(ROOT).as_posix()
    r.pop("_source", None)
    return r


@app.get("/api/compare")
def compare(a: str, b: str) -> dict[str, Any]:
    return compare_runs(_find_run(a), _find_run(b))


# ------------------------------------------------------------------ evaluation jobs
_jobs: dict[str, dict[str, Any]] = {}


class EvalRequest(BaseModel):
    config: str
    judge: bool = True
    mode: str = "cached"


@app.post("/api/evaluate")
def evaluate(req: EvalRequest) -> dict[str, Any]:
    _check_config(req.config)
    mode = _check_mode(req.mode)
    with _lock:
        if any(j["status"] == "running" for j in _jobs.values()):
            raise HTTPException(409, "an evaluation is already running")
        job_id = uuid.uuid4().hex[:10]
        _jobs[job_id] = {"id": job_id, "status": "running", "done": 0, "total": 0, "last": [],
                         "config": req.config, "mode": mode, "run_id": None, "error": None}

    def progress(i: int, n: int, res: dict[str, Any]) -> None:
        job = _jobs[job_id]
        job["done"], job["total"] = i, n
        job["last"] = ([{"case_id": res["case_id"], "passed": res["passed"], "errored": bool(res.get("errored"))}]
                       + job["last"])[:28]

    def work() -> None:
        job = _jobs[job_id]
        try:
            run = run_evaluation(resolve_config(req.config), load_dataset(), _backends(mode), judge=req.judge,
                                 workers=4, progress=progress, save=EVAL_OPTIONS["save"],
                                 log_mlflow=EVAL_OPTIONS["log_mlflow"])
            job["run_id"] = run["run_id"]
            job["summary"] = run["summary"]
            job["setup_error"] = run.get("setup_error")
            job["status"] = "done"
        except Exception as exc:  # noqa: BLE001
            job["error"] = getattr(exc, "message", str(exc))
            job["status"] = "failed"

    threading.Thread(target=work, daemon=True).start()
    return _jobs[job_id]


@app.get("/api/jobs/{job_id}")
def job(job_id: str) -> dict[str, Any]:
    if job_id not in _jobs:
        raise HTTPException(404, "unknown job")
    return _jobs[job_id]


# ------------------------------------------------------------------ release gate
class GateRequest(BaseModel):
    candidate: str


@app.post("/api/gate")
def gate(req: GateRequest) -> dict[str, Any]:
    cand = _find_run(req.candidate)
    g = evaluate_gate(_reference(), cand, load_gate_rules())
    rel = Path(cand["path"]).resolve().relative_to(ROOT).as_posix()
    g["cli"] = f'python -m ragops.gate --reference runs/reference.json --candidate "{rel}"'
    return g


@app.post("/api/approve")
def approve(req: GateRequest) -> dict[str, Any]:
    cand = _find_run(req.candidate)
    try:
        approve_reference(cand)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"approved": cand["run_id"]}


# ------------------------------------------------------------------ LLMOps
@app.get("/api/prompts")
def prompts() -> dict[str, Any]:
    texts = {k: resolve_config(k).generation for k in NAMED_CONFIGS}

    def diff(a: str, b: str) -> list[str]:
        ga, gb = texts[a], texts[b]
        return list(difflib.unified_diff(ga.prompt_text.splitlines(), gb.prompt_text.splitlines(),
                                         f"prompt_{ga.prompt_version}.txt", f"prompt_{gb.prompt_version}.txt",
                                         lineterm=""))

    return {
        "prompts": {k: {"version": g.prompt_version, "hash": g.prompt_hash, "text": g.prompt_text}
                    for k, g in texts.items()},
        "diffs": [{"title": "v1 → v2 (the fix)", "from": "A", "to": "B", "lines": diff("A", "B")},
                  {"title": "v2 → v3 (the cost-cut)", "from": "B", "to": "C", "lines": diff("B", "C")}],
    }


@app.get("/api/traces")
def traces(limit: int = 40) -> list[dict[str, Any]]:
    out = []
    for t in read_traces()[:limit]:
        t = dict(t)
        t.pop("raw_output", None)
        out.append(t)
    return out


@app.get("/api/quota")
def quota() -> dict[str, Any]:
    since = quota_mod.last_reset()
    logged, estimated, _ = quota_mod.count_since(since)
    models = sorted(set(logged) | set(estimated) | set(quota_mod.OBSERVED_LIMITS))
    rows = []
    for m in models:
        used = logged[m] + estimated[m]
        lim = quota_mod.OBSERVED_LIMITS.get(m)
        rows.append({"model": m, "used": used, "logged": logged[m], "estimated": estimated[m],
                     "observed_limit": lim, "left": None if lim is None else max(lim - used, 0)})
    gen = load_models_config().generator.model
    return {"since": since.isoformat(), "resets_at": (since + timedelta(days=1)).isoformat(),
            "generator_model": gen, "models": rows}


# ------------------------------------------------------------------ static SPA
@app.exception_handler(HTTPException)
def _http_error(_request, exc: HTTPException):
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


if (DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    if path.startswith("api/"):
        raise HTTPException(404, "unknown API route")
    target = (DIST / path).resolve()
    if path and target.is_file() and DIST.resolve() in target.parents:
        return FileResponse(target)
    index = DIST / "index.html"
    if not index.exists():
        return JSONResponse({"detail": "UI not built. Run: cd app/web && npm install && npm run build"}, status_code=503)
    return FileResponse(index, headers={"Cache-Control": "no-cache"})


def main(argv: list[str] | None = None) -> int:
    import uvicorn

    ap = argparse.ArgumentParser(description="RAGOps Lab web app")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)
    url = f"http://{a.host}:{a.port}"
    print(f"RAGOps Lab -> {url}   (Ctrl+C to stop)")
    if not a.no_browser:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=a.host, port=a.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
