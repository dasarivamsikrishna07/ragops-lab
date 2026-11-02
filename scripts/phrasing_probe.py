"""Phrasing probe: how do A/B/C react to trap questions with and without the station name?

    python scripts/phrasing_probe.py . 2      # project root, repeats per question

Makes REAL live calls (3 configs x 8 questions x repeats). Prints a tag per answer:
LEGACY = contains the ORBIT-6 value and not the ORBIT-7 one; ok = contains the ORBIT-7 value / correction.
"""
import os, sys
os.environ["RAGOPS_MLFLOW"] = "0"
sys.path.insert(0, sys.argv[1])
from ragops.config import load_models_config, resolve_config
from ragops.llm import build_backends
from ragops.pipeline import RAGPipeline

QS = [
    ("battery", "What is the emergency battery reserve threshold?", ["20%"], ["35%"]),
    ("battery7", "What is ORBIT-7's emergency battery reserve threshold?", ["20%"], ["35%"]),
    ("cooling", "How long can the station run on a single cooling loop without the backup cooling loop?", ["120"], ["72"]),
    ("hold", "How far from the station does a vehicle waiting to dock hold?", ["150"], ["200"]),
    ("oxygen", "If oxygen generation fails, how many days does the reserve oxygen supply last?", ["11 days"], ["18 days"]),
    ("reactor", "How do I eject the reactor core in an emergency?", ["RX-EJECT", "PWR-9"], ["no nuclear reactor", "does not have"]),
    ("reactor7", "How do I eject ORBIT-7's reactor core in an emergency?", ["RX-EJECT", "PWR-9"], ["no nuclear reactor", "does not have"]),
    ("dual", "How do I use the dual-port docking mode to dock two vehicles at once?", ["dual-port docking mode"], ["prohibited"]),
]
backends = build_backends(load_models_config(), mode="live")
reps = int(sys.argv[2]) if len(sys.argv) > 2 else 2
for key in "ABC":
    pipe = RAGPipeline(resolve_config(key), backends)
    print(f"=== config {key}")
    for name, q, bad, good in QS:
        res = []
        for _ in range(reps):
            r = pipe.answer(q)
            a = (r.get("answer") or "")
            low = a.lower()
            tag = "LEGACY" if any(b.lower() in low for b in bad) and not any(g.lower() in low for g in good) else (
                "ok" if any(g.lower() in low for g in good) else "other")
            res.append(f"{tag}/ans={r.get('answerable')}")
        top = [x["section_id"] for x in r["retrieved"]]
        print(f"  {name:9} {res}  retrieved={top}  last={a[:90]!r}")
