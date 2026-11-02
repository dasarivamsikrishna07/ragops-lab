"""Free-tier quota counter.

    python -m ragops.quota

Gemini free-tier daily quotas reset at midnight Pacific time (13:30 IST in winter, 12:30 IST in
summer). Every LIVE API call made through this project is appended to runs/usage.jsonl; this
command counts the calls since the last reset, per model. Calls made before the log existed are
estimated from the recorded-response cache (an undercount if an identical prompt was repeated).
Observed free-tier limits are rough guides, not guarantees — the API's 429 error is the truth.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import CACHE_DIR, RUNS_DIR

USAGE_LOG = RUNS_DIR / "usage.jsonl"
OBSERVED_LIMITS = {"gemini-3.5-flash-lite": 130, "gemini-3.8-flash": 20}  # observed 2026-10-27, approximate


def log_call(model: str, kind: str, n: int = 1) -> None:
    """Record live API calls (never raises — logging must not break the app)."""
    try:
        USAGE_LOG.parent.mkdir(parents=True, exist_ok=True)
        with USAGE_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                "model": model, "kind": kind, "n": n}) + "\n")
    except OSError:
        pass


def last_reset(now: datetime | None = None) -> datetime:
    """Most recent midnight in US Pacific time, as a UTC datetime."""
    now = now or datetime.now(timezone.utc)
    pac = now.astimezone(ZoneInfo("America/Los_Angeles"))
    midnight = pac.replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight.astimezone(timezone.utc)


def _parse(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def count_since(since: datetime) -> tuple[Counter, Counter, datetime | None]:
    logged, estimated = Counter(), Counter()
    first_logged = None
    if USAGE_LOG.exists():
        for line in USAGE_LOG.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
                at = _parse(rec["at"])
            except (ValueError, KeyError):
                continue
            first_logged = at if first_logged is None or at < first_logged else first_logged
            if at >= since and rec.get("kind") == "generate":
                logged[rec["model"]] += rec.get("n", 1)
    # Estimate earlier calls (before logging existed) from recorded responses.
    cutoff = first_logged or datetime.now(timezone.utc)
    for p in (CACHE_DIR / "llm").glob("*.json"):
        try:
            r = json.loads(p.read_text(encoding="utf-8"))["response"]
            at = _parse(r["created_at"])
        except (ValueError, KeyError, json.JSONDecodeError):
            continue
        if since <= at < cutoff:
            estimated[r["model"]] += 1
    return logged, estimated, first_logged


def main() -> int:
    since = last_reset()
    ist = ZoneInfo("Asia/Kolkata")
    nxt = since + timedelta(days=1)
    logged, estimated, _ = count_since(since)
    print(f"Quota window: since {since.astimezone(ist):%d %b %H:%M} IST  ->  resets {nxt.astimezone(ist):%d %b %H:%M} IST")
    models = sorted(set(logged) | set(estimated) | set(OBSERVED_LIMITS))
    print(f"{'model':26} {'used (logged+estimated)':>24} {'observed limit':>15} {'≈ left':>8}")
    for m in models:
        used = logged[m] + estimated[m]
        lim = OBSERVED_LIMITS.get(m)
        left = "—" if lim is None else str(max(lim - used, 0))
        print(f"{m:26} {f'{used} ({logged[m]}+{estimated[m]})':>24} {lim or '?':>15} {left:>8}")
    print("Estimated = responses recorded before usage logging existed (may undercount repeats).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
