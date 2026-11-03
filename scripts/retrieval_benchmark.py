"""Retrieval-only benchmark: six retrieval strategies on the same chunks and the same 28 labelled cases.

    .venv\\Scripts\\python scripts\\retrieval_benchmark.py [--mode auto|cached] [--no-mlflow]

No answer-model (LLM) calls at all: retrieval metrics only need the retrieved section IDs and the
labels. The only API use is embeddings, and those are cached on disk (runs/cache/embeddings), so a
second run is free and gives identical numbers.

Strategies (all on 400/80 chunks so that only the retrieval method differs):
  tfidf       TF-IDF (Term Frequency-Inverse Document Frequency), lexical       - config A's method
  bm25        BM25 (Okapi "Best Matching 25"), lexical
  embedding   Gemini embeddings + cosine similarity, semantic
  hybrid      BM25 + embeddings fused with RRF (Reciprocal Rank Fusion)         - config B's method
  toc         STAIR-inspired ToC router only (document structure)
  hybrid_toc  BM25 + embeddings + ToC route fused with RRF                      - config D's method

Writes runs/retrieval/benchmark.json (latest) and runs/retrieval/benchmark-<timestamp>.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ragops.config import MANUAL_PATH, RUNS_DIR, load_models_config  # noqa: E402
from ragops.dataset import load_dataset  # noqa: E402
from ragops.documents import chunk_sections, load_document  # noqa: E402
from ragops.llm import build_backends  # noqa: E402
from ragops.metrics import retrieval_metrics  # noqa: E402
from ragops.retrieval import build_retriever  # noqa: E402

STRATEGIES = [
    {"key": "tfidf", "label": "TF-IDF", "family": "lexical (words)"},
    {"key": "bm25", "label": "BM25", "family": "lexical (words)"},
    {"key": "embedding", "label": "Embeddings", "family": "semantic (meaning)"},
    {"key": "hybrid", "label": "Hybrid (BM25 + embeddings)", "family": "hybrid - config B"},
    {"key": "toc", "label": "STAIR-inspired ToC router", "family": "structure"},
    {"key": "hybrid_toc", "label": "Hybrid + STAIR (3-way RRF)", "family": "hybrid + structure - config D"},
]
KS = [1, 3, 5]
CHUNK_SIZE, CHUNK_OVERLAP = 400, 80
ROUTE_EXAMPLES = ["X01", "F01", "M03", "X04"]


def mean(vals):
    vals = [v for v in vals if v is not None]
    return round(sum(vals) / len(vals), 4) if vals else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", default="auto", choices=["auto", "cached", "live"])
    ap.add_argument("--no-mlflow", action="store_true")
    args = ap.parse_args(argv)

    ds = load_dataset()
    sections = load_document(MANUAL_PATH)
    superseded = {s.section_id for s in sections if s.section_id.startswith("APX")}
    known = {s.section_id for s in sections}
    chunks = chunk_sections(sections, CHUNK_SIZE, CHUNK_OVERLAP)
    backends = build_backends(load_models_config(), mode=args.mode)
    emb = backends.embeddings

    results: dict = {}
    per_case: dict = {}
    route_examples: dict = {}
    toc_hash = None
    for st in STRATEGIES:
        key = st["key"]
        retr = build_retriever(key, chunks, emb if key not in ("tfidf", "bm25") else None)
        if hasattr(retr, "toc"):
            toc_hash = retr.toc.toc_hash
        results[key], per_case[key] = {}, {}
        hits_by_case = {c["id"]: retr.retrieve(c["question"], max(KS)) for c in ds.cases}
        if key == "toc":
            for cid in ROUTE_EXAMPLES:
                case = next(c for c in ds.cases if c["id"] == cid)
                route_examples[cid] = {"question": case["question"], "relevant_sections": case["relevant_sections"],
                                       "misleading_sections": case["misleading_sections"],
                                       "route": retr.router.route(case["question"])[:6]}
        for k in KS:
            rows = []
            for c in ds.cases:
                secs = [h.chunk.section_id for h in hits_by_case[c["id"]][:k]]
                m = retrieval_metrics(secs, c["relevant_sections"], c["retrieval_match"], k)
                rows.append({"id": c["id"], "case_type": c["case_type"], "relevant": c["relevant_sections"],
                             "retrieved_sections": secs, "applicable": m["applicable"],
                             "recall_at_1": m.get("recall_at_1"), "recall_at_k": m.get("recall_at_k"),
                             "mrr": m.get("mrr"), "ndcg_at_k": m.get("ndcg_at_k"),
                             "precision_at_k": m.get("precision_at_k"),
                             "superseded_retrieved": sorted(set(secs) & superseded),
                             "invalid_sections": sorted(set(secs) - known)})
            lab = [r for r in rows if r["applicable"]]
            results[key][str(k)] = {
                "recall_at_1": mean([r["recall_at_1"] for r in lab]),
                "recall_at_k": mean([r["recall_at_k"] for r in lab]),
                "mrr": mean([r["mrr"] for r in lab]),
                "ndcg_at_k": mean([r["ndcg_at_k"] for r in lab]),
                "context_precision": mean([r["precision_at_k"] for r in lab]),
                "context_recall": mean([r["recall_at_k"] for r in lab]),
                "superseded_retrieved_rate": round(sum(1 for r in rows if r["superseded_retrieved"]) / len(rows), 4),
                "invalid_section_rate": round(sum(1 for r in rows if r["invalid_sections"]) / len(rows), 4),
                "fully_recalled_cases": sum(1 for r in lab if r["recall_at_k"] == 1.0),
            }
            per_case[key][str(k)] = rows

    now = datetime.now(timezone.utc)
    out = {
        "benchmark_id": "retrieval-" + now.strftime("%Y%m%d-%H%M%S"),
        "created_at": now.isoformat(timespec="seconds"),
        "dataset": {"version": ds.version, "cases": len(ds.cases),
                    "labelled_cases": sum(1 for c in ds.cases if c["relevant_sections"])},
        "chunking": {"chunk_size": CHUNK_SIZE, "chunk_overlap": CHUNK_OVERLAP, "chunks": len(chunks)},
        "embedding_model": backends.models.embedding_model,
        "toc_hash": toc_hash, "ks": KS, "strategies": STRATEGIES,
        "notes": ["Retrieval only: no answer-model calls.",
                  "context_precision = Precision@k and context_recall = Recall@k at section level (rule-based, from labels).",
                  "Unanswerable cases have no relevant section, so they are excluded from rank metrics but included in superseded_retrieved_rate.",
                  "'toc' and 'hybrid_toc' use a zero-shot STAIR-INSPIRED router, not the fine-tuned STAIR model."],
        "results": results, "route_examples": route_examples, "per_case": per_case,
        "embedding_calls": {"live": emb.live_calls, "cache_hits": emb.cache_hits},
    }
    d = RUNS_DIR / "retrieval"
    d.mkdir(parents=True, exist_ok=True)
    text = json.dumps(out, indent=1, ensure_ascii=False)
    (d / f"{out['benchmark_id']}.json").write_text(text, encoding="utf-8")
    (d / "benchmark.json").write_text(text, encoding="utf-8")

    if not args.no_mlflow:
        try:
            from ragops import tracking
            if tracking.enabled():
                import mlflow
                mlflow.set_tracking_uri(tracking.tracking_uri())
                mlflow.set_experiment("RAGOps Lab — Retrieval benchmark")
                for st in STRATEGIES:
                    with mlflow.start_run(run_name=f"{st['key']}"):
                        mlflow.log_params({"strategy": st["key"], "chunk_size": CHUNK_SIZE, "chunk_overlap": CHUNK_OVERLAP,
                                           "dataset_version": ds.version, "toc_hash": toc_hash or ""})
                        for k in KS:
                            for m, v in results[st["key"]][str(k)].items():
                                if isinstance(v, (int, float)):
                                    mlflow.log_metric(f"{m}_k{k}", v)
        except Exception as exc:  # tracking must never break the benchmark
            print(f"(MLflow logging skipped: {exc})")

    print(f"dataset {ds.version} | {len(chunks)} chunks {CHUNK_SIZE}/{CHUNK_OVERLAP} | embeddings live={emb.live_calls} cached={emb.cache_hits}")
    hdr = f"{'strategy':<12}" + "".join(f"  k={k}: R@1  R@k   MRR  nDCG  P@k  supers" for k in KS)
    print(hdr)
    for st in STRATEGIES:
        line = f"{st['key']:<12}"
        for k in KS:
            r = results[st["key"]][str(k)]
            line += (f"  {r['recall_at_1']:.2f} {r['recall_at_k']:.2f} {r['mrr']:.2f} {r['ndcg_at_k']:.2f} "
                     f"{r['context_precision']:.2f} {r['superseded_retrieved_rate']:.2f}  ")
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
