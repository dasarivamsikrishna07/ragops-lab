"""Ask the Nimbus HR Assistant a single question from the terminal.

    python -m ragops.ask "How do I encash my unused leave at the end of the year?" --config A
"""
from __future__ import annotations

import argparse
import json
import sys

from . import DISCLAIMER
from .config import load_models_config, resolve_config
from .llm import build_backends
from .pipeline import RAGPipeline
from .traces import append_trace


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m ragops.ask")
    ap.add_argument("question")
    ap.add_argument("--config", default="B")
    ap.add_argument("--mode", default="auto", choices=["auto", "live", "cached"])
    ap.add_argument("--json", action="store_true", help="print the full trace record")
    args = ap.parse_args(argv)
    cfg = resolve_config(args.config)
    rec = RAGPipeline(cfg, build_backends(load_models_config(), args.mode)).answer(args.question)
    append_trace(rec)
    if args.json:
        print(json.dumps(rec, indent=1, ensure_ascii=False))
        return 0
    print(DISCLAIMER)
    print(f"\n[{cfg.label}] Q: {args.question}")
    print("Retrieved:", ", ".join(f"{r['section_id']}" for r in rec["retrieved"]))
    if rec["error"]:
        print("ERROR:", rec["error"])
        return 1
    llm = rec["llm"]
    print(f"answerable={rec['answerable']}  citations={rec['citations']}")
    print(f"A: {rec['answer']}")
    print(f"({llm['source'].upper()} response from {llm['model']} recorded {llm['created_at']}, "
          f"{llm['latency_ms']} ms, tokens in/out {llm['input_tokens']}/{llm['output_tokens']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
