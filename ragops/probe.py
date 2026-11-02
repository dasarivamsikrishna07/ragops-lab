"""Stability probe: run selected cases N times LIVE and report how reliably each fails.

    python -m ragops.probe --config A --cases F01,X01,X02 --repeats 5

Used to choose cold-open and backup demo cases from OBSERVED behaviour (never assumed).
Every response is a real API call; the report is saved to runs/probes/.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone

from .config import RUNS_DIR, load_models_config, resolve_config
from .dataset import load_dataset
from .llm import LLMError, ResponseCache, build_backends
from .metrics import score_case
from .pipeline import RAGPipeline


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m ragops.probe")
    ap.add_argument("--config", default="A")
    ap.add_argument("--cases", required=True, help="comma-separated case IDs, or 'all'")
    ap.add_argument("--repeats", type=int, default=5)
    args = ap.parse_args(argv)

    cfg = resolve_config(args.config)
    ds = load_dataset()
    cases = ds.cases if args.cases == "all" else [c for c in ds.cases if c["id"] in args.cases.split(",")]
    backends = build_backends(load_models_config(), mode="live")
    pipe = RAGPipeline(cfg, backends)
    cache = ResponseCache()
    report = {"config": cfg.name, "dataset": ds.version, "repeats": args.repeats,
              "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "cases": []}
    for case in cases:
        outcomes = []
        for _ in range(args.repeats):
            rec = pipe.answer(case["question"])
            s = score_case(case, rec, pipe.section_ids, cfg.retrieval.top_k)
            outcomes.append({"passed": s["passed"], "errored": s.get("errored"), "answerable": rec.get("answerable"),
                             "answer": rec.get("answer"), "reason": s.get("failure_reason"),
                             "created_at": (rec.get("llm") or {}).get("created_at"),
                             "cache_key": (rec.get("llm") or {}).get("cache_key")})
        fails = [o for o in outcomes if not o["passed"] and not o["errored"]]
        entry = {"case_id": case["id"], "question": case["question"], "fail_rate": len(fails) / len(outcomes),
                 "errors": sum(1 for o in outcomes if o["errored"]), "outcomes": outcomes}
        report["cases"].append(entry)
        print(f"{case['id']:4} fails {len(fails)}/{len(outcomes)}  errors {entry['errors']}  :: {case['question'][:70]}")
        for o in outcomes:
            print(f"      {'PASS' if o['passed'] else 'FAIL'} ans={o['answerable']} {str(o['answer'])[:110]!r}")
        # Leave a FAILING genuine response in the replay cache when one was observed, so a
        # cached replay of the cold open shows the behaviour that was actually measured.
        if fails and fails[-1]["cache_key"]:
            last_fail = fails[-1]
            hit = cache.get(last_fail["cache_key"])
            if hit and hit.text and last_fail["answer"] and last_fail["answer"] not in hit.text:
                print("      note: cache holds the latest (passing) response; failing response kept in probe report")
    out = RUNS_DIR / "probes"
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"probe-{cfg.name}-{report['created_at'].replace(':', '')}.json"
    path.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {path}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except LLMError as exc:
        print(exc)
        sys.exit(2)
