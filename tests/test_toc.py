"""STAIR-inspired ToC router, the toc / hybrid_toc strategies, and the new rank metrics (no API calls)."""
import math
import re

import numpy as np
import pytest

from ragops.config import MANUAL_PATH, resolve_config
from ragops.dataset import load_dataset
from ragops.documents import chunk_sections, load_document
from ragops.metrics import ndcg_at_k, retrieval_metrics
from ragops.retrieval import HybridTocRetriever, TocRetriever, _chunk_toc_order
from ragops.toc import TocRouter, load_toc


class FakeEmbedder:
    """Deterministic bag-of-words 'embeddings' so the router can be tested offline."""
    def __init__(self, dim=256):
        self.dim = dim

    def embed(self, texts, task_type):
        out = []
        for t in texts:
            v = np.zeros(self.dim)
            for w in re.findall(r"[a-z0-9]+", t.lower()):
                v[hash(w) % self.dim] += 1.0
            out.append(v.tolist())
        return out


@pytest.fixture(scope="module")
def sections():
    return load_document(MANUAL_PATH)


@pytest.fixture(scope="module")
def toc(sections):
    return load_toc({s.section_id: s.title for s in sections})


def test_toc_covers_every_section_exactly_once(toc, sections):
    assert set(toc.leaves) == {s.section_id for s in sections}
    sup = {l.id for l in toc.leaves.values() if l.superseded}
    assert sup == {s.section_id for s in sections if s.section_id.startswith("APX")}
    assert toc.to_record()["toc_hash"] == toc.toc_hash


def test_toc_rejects_unknown_section(tmp_path):
    p = tmp_path / "toc.yaml"
    p.write_text("chapters:\n  - id: C\n    title: X\n    leaves:\n      - id: HR-99\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_toc({"HR-01": "a"}, p)


def test_router_returns_only_valid_leaves_current_first(toc):
    for emb in (None, FakeEmbedder()):
        route = TocRouter(toc, emb).route("How many days of annual leave do I get per year?")
        assert [r["section_id"] for r in route] and {r["section_id"] for r in route} == set(toc.leaves)
        flags = [r["superseded"] for r in route]
        assert flags == sorted(flags), "superseded leaves must come after every current leaf"
        assert route[0]["section_id"] == "HR-02"


def test_no_eval_question_leaks_into_synthetic_questions(toc):
    """Data leakage guard: the router's 'training' questions must not copy the test set."""
    norm = lambda s: " ".join(re.findall(r"[a-z0-9]+", s.lower()))
    synth = {norm(q) for l in toc.leaves.values() for q in l.synthetic_questions}
    for case in load_dataset().cases:
        q = norm(case["question"])
        assert q not in synth
        qs = set(q.split())
        for s in synth:
            ss = set(s.split())
            assert len(qs & ss) / len(qs | ss) < 0.75, (case["id"], s)


def test_round_robin_order_covers_several_sections():
    from ragops.documents import Chunk
    ch = [Chunk(f"{s}#{i}", s, s, "x", 0, 1) for s, i in [("A", 0), ("A", 1), ("B", 0), ("C", 0)]]
    order = _chunk_toc_order(ch, [{"section_id": "A"}, {"section_id": "B"}, {"section_id": "C"}],
                             np.array([0.1, 0.9, 0.5, 0.5]))
    assert order == [1, 2, 3, 0]


def test_toc_and_hybrid_toc_retrievers(sections):
    chunks = chunk_sections(sections, 400, 80)
    emb = FakeEmbedder()
    for cls in (TocRetriever, HybridTocRetriever):
        hits = cls(chunks, emb).retrieve("How many days a week can I work from home?", 5)
        assert len(hits) == 5 and [h.rank for h in hits] == [1, 2, 3, 4, 5]
        assert {"toc_rank", "bm25_rank", "embedding_rank", "toc_path"} <= set(hits[0].components)
    toc_only = TocRetriever(chunks, emb).retrieve("How many days a week can I work from home?", 5)
    assert not any(h.chunk.section_id.startswith("APX") for h in toc_only)


def test_config_d_differs_from_b_only_in_retrieval_strategy():
    b, d = resolve_config("B").to_record(), resolve_config("D").to_record()
    assert d["retrieval_strategy"] == "hybrid_toc" and "toc_hash" in d
    for key in ("chunk_size", "chunk_overlap", "top_k", "prompt_version", "prompt_hash", "context_format"):
        assert b[key] == d[key], key


def test_ndcg_and_recall_at_1_hand_computed():
    # relevant section found at rank 2 only -> DCG = 1/log2(3); IDCG = 1
    assert ndcg_at_k(["APX-1", "HR-02", "APX-5"], {"HR-02"}, 3) == pytest.approx(1 / math.log2(3))
    # duplicate chunk of the same relevant section earns nothing extra
    assert ndcg_at_k(["HR-02", "HR-02"], {"HR-02"}, 2) == pytest.approx(1.0)
    # two relevant sections, one at rank 1 and one at rank 3
    assert ndcg_at_k(["HR-06", "APX-4", "HR-05"], {"HR-06", "HR-05"}, 3) == pytest.approx(
        (1 + 1 / math.log2(4)) / (1 + 1 / math.log2(3)))
    m = retrieval_metrics(["APX-1", "HR-02"], ["HR-02"], "any", 2)
    assert m["recall_at_1"] == 0.0 and m["recall_at_k"] == 1.0 and m["mrr"] == 0.5
    m = retrieval_metrics(["HR-06", "HR-05"], ["HR-06", "HR-05"], "all", 2)
    assert m["recall_at_1"] == 0.5 and m["ndcg_at_k"] == 1.0
