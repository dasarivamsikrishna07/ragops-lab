"""Local request-trace store (JSONL). Always on; complements MLflow tracing.

Each line is the full record produced by RAGPipeline.answer(): question, retrieved
sections + excerpts, prompt version, answer, citations, latency, usage, errors.
Traces contain only the fictional Nimbus HR content and user questions — review before sharing.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import RUNS_DIR

TRACE_PATH = RUNS_DIR / "traces" / "requests.jsonl"


def append_trace(record: dict[str, Any], path: Path = TRACE_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    slim = {k: v for k, v in record.items() if k != "user_message"}
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(slim, ensure_ascii=False) + "\n")


def read_traces(path: Path = TRACE_PATH, limit: int = 200) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines()[-limit:]:
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return list(reversed(out))
