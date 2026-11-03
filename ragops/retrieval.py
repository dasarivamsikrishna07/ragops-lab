"""Retrievers: TF-IDF (baseline), BM25, Gemini embeddings, hybrid (BM25 + embeddings via RRF),
and the STAIR-inspired ToC strategies: toc (structure only) and hybrid_toc (BM25 + embeddings + ToC route via RRF)."""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

import numpy as np

from .documents import Chunk

_TOKEN = re.compile(r"[a-z0-9]+(?:[.\-][a-z0-9]+)*")
_STOP = set("""a an and are as at be by can do does for from has have how i if in is it its of on or
that the this to was what when where which while who why will with""".split())


def tokenize(text: str) -> list[str]:
    """Lower-case tokens that keep codes like 'e-212', 'ls-4' and numbers like '21.3' intact."""
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOP]


def index_text(chunk: Chunk) -> str:
    """Text that is indexed for search: section title + chunk body (same for every strategy)."""
    return f"{chunk.section_title}\n{chunk.text}"


@dataclass
class Retrieved:
    chunk: Chunk
    rank: int                       # 1-based
    score: float                    # strategy's final score (higher = better)
    components: dict = field(default_factory=dict)  # e.g. {"bm25_rank": 2, "embedding_rank": 1}

    def to_record(self) -> dict:
        return {
            "rank": self.rank, "chunk_id": self.chunk.chunk_id, "section_id": self.chunk.section_id,
            "section_title": self.chunk.section_title, "score": round(float(self.score), 5),
            "components": self.components, "text": self.chunk.text,
        }


class TfidfRetriever:
    name = "tfidf"

    def __init__(self, chunks: list[Chunk]):
        from sklearn.feature_extraction.text import TfidfVectorizer

        self.chunks = chunks
        self.vec = TfidfVectorizer(stop_words="english", sublinear_tf=True)
        self.matrix = self.vec.fit_transform([index_text(c) for c in chunks])

    def scores(self, query: str) -> np.ndarray:
        q = self.vec.transform([query])
        return (self.matrix @ q.T).toarray().ravel()

    def retrieve(self, query: str, k: int) -> list[Retrieved]:
        return _top_k(self.chunks, self.scores(query), k)


class BM25Retriever:
    name = "bm25"

    def __init__(self, chunks: list[Chunk]):
        from rank_bm25 import BM25Okapi

        self.chunks = chunks
        self.bm25 = BM25Okapi([tokenize(index_text(c)) for c in chunks])

    def scores(self, query: str) -> np.ndarray:
        return np.asarray(self.bm25.get_scores(tokenize(query)), dtype=float)

    def retrieve(self, query: str, k: int) -> list[Retrieved]:
        return _top_k(self.chunks, self.scores(query), k)


class EmbeddingRetriever:
    name = "embedding"

    def __init__(self, chunks: list[Chunk], embedder):
        self.chunks = chunks
        self.embedder = embedder
        vecs = np.asarray(embedder.embed([index_text(c) for c in chunks], "RETRIEVAL_DOCUMENT"), dtype=float)
        self.matrix = _normalize(vecs)

    def scores(self, query: str) -> np.ndarray:
        q = _normalize(np.asarray(self.embedder.embed([query], "RETRIEVAL_QUERY"), dtype=float))[0]
        return self.matrix @ q

    def retrieve(self, query: str, k: int) -> list[Retrieved]:
        return _top_k(self.chunks, self.scores(query), k)


class HybridRetriever:
    """Reciprocal Rank Fusion of BM25 (exact terms/codes) and embeddings (meaning).

    RRF score = sum over retrievers of 1 / (rrf_k + rank). It only uses ranks, so the
    two very different score scales never need to be calibrated against each other.
    """
    name = "hybrid"

    def __init__(self, chunks: list[Chunk], embedder, rrf_k: int = 60):
        self.chunks = chunks
        self.bm25 = BM25Retriever(chunks)
        self.dense = EmbeddingRetriever(chunks, embedder)
        self.rrf_k = rrf_k

    def retrieve(self, query: str, k: int) -> list[Retrieved]:
        bm = self.bm25.scores(query)
        de = self.dense.scores(query)
        bm_rank = _ranks(bm)
        de_rank = _ranks(de)
        fused = np.array([1 / (self.rrf_k + bm_rank[i]) + 1 / (self.rrf_k + de_rank[i]) for i in range(len(self.chunks))])
        order = np.argsort(-fused, kind="stable")[:k]
        return [Retrieved(self.chunks[i], r + 1, float(fused[i]),
                          {"bm25_rank": int(bm_rank[i]), "embedding_rank": int(de_rank[i]),
                           "bm25_score": round(float(bm[i]), 4), "embedding_cosine": round(float(de[i]), 4)})
                for r, i in enumerate(order)]


def _chunk_toc_order(chunks: list[Chunk], route: list[dict], within: np.ndarray) -> list[int]:
    """Chunk indices in ToC-route order. Round-robin over routed sections (best chunk of section 1,
    best chunk of section 2, ... then second chunks), so a top-k list covers several sections."""
    by_section: dict[str, list[int]] = {}
    for i, c in enumerate(chunks):
        by_section.setdefault(c.section_id, []).append(i)
    for sid in by_section:
        by_section[sid].sort(key=lambda i: -within[i])
    queues = [by_section.get(r["section_id"], []) for r in route]
    order: list[int] = []
    depth = 0
    while any(len(q) > depth for q in queues):
        order.extend(q[depth] for q in queues if len(q) > depth)
        depth += 1
    return order


class TocRetriever:
    """STAIR-inspired structure-only retrieval: route the question to ToC leaves, then return those
    sections' chunks (ordered inside each section by the hybrid BM25+embedding score)."""
    name = "toc"

    def __init__(self, chunks: list[Chunk], embedder, toc=None, rrf_k: int = 60):
        from .toc import TocRouter, load_toc

        self.chunks = chunks
        titles = {c.section_id: c.section_title for c in chunks}
        self.toc = toc or load_toc(titles)
        self.router = TocRouter(self.toc, embedder, rrf_k=rrf_k)
        self.inner = HybridRetriever(chunks, embedder, rrf_k=rrf_k)
        self.rrf_k = rrf_k

    def _toc_ranks(self, query: str):
        route = self.router.route(query)
        bm = self.inner.bm25.scores(query)
        de = self.inner.dense.scores(query)
        bm_rank, de_rank = _ranks(bm), _ranks(de)
        within = np.array([1 / (self.rrf_k + bm_rank[i]) + 1 / (self.rrf_k + de_rank[i]) for i in range(len(self.chunks))])
        order = _chunk_toc_order(self.chunks, route, within)
        toc_rank = np.empty(len(self.chunks), dtype=int)
        toc_rank[order] = np.arange(1, len(order) + 1)
        paths = {r["section_id"]: (r["rank"], r["path"]) for r in route}
        return route, order, toc_rank, bm_rank, de_rank, paths

    def retrieve(self, query: str, k: int) -> list[Retrieved]:
        route, order, toc_rank, bm_rank, de_rank, paths = self._toc_ranks(query)
        out = []
        for r, i in enumerate(order[:k]):
            sid = self.chunks[i].section_id
            out.append(Retrieved(self.chunks[i], r + 1, 1.0 / (r + 1),
                                 {"toc_rank": int(toc_rank[i]), "toc_section_rank": paths[sid][0],
                                  "toc_path": paths[sid][1], "bm25_rank": int(bm_rank[i]),
                                  "embedding_rank": int(de_rank[i])}))
        return out


class HybridTocRetriever(TocRetriever):
    """Hybrid + STAIR-inspired: Reciprocal Rank Fusion of THREE ranked lists -
    BM25 (words), embeddings (meaning) and the ToC route (document structure)."""
    name = "hybrid_toc"

    def retrieve(self, query: str, k: int) -> list[Retrieved]:
        route, order, toc_rank, bm_rank, de_rank, paths = self._toc_ranks(query)
        n = len(self.chunks)
        fused = np.array([1 / (self.rrf_k + bm_rank[i]) + 1 / (self.rrf_k + de_rank[i]) + 1 / (self.rrf_k + toc_rank[i])
                          for i in range(n)])
        top = np.argsort(-fused, kind="stable")[:k]
        out = []
        for r, i in enumerate(top):
            sid = self.chunks[i].section_id
            out.append(Retrieved(self.chunks[i], r + 1, float(fused[i]),
                                 {"bm25_rank": int(bm_rank[i]), "embedding_rank": int(de_rank[i]),
                                  "toc_rank": int(toc_rank[i]), "toc_section_rank": paths[sid][0],
                                  "toc_path": paths[sid][1]}))
        return out


def build_retriever(strategy: str, chunks: list[Chunk], embedder=None):
    if strategy == "tfidf":
        return TfidfRetriever(chunks)
    if strategy == "bm25":
        return BM25Retriever(chunks)
    if strategy in ("toc", "hybrid_toc"):
        if embedder is None:
            raise ValueError(f"Strategy {strategy!r} needs an embedder")
        return TocRetriever(chunks, embedder) if strategy == "toc" else HybridTocRetriever(chunks, embedder)
    if strategy in ("embedding", "hybrid"):
        if embedder is None:
            raise ValueError(f"Strategy {strategy!r} needs an embedder")
        return EmbeddingRetriever(chunks, embedder) if strategy == "embedding" else HybridRetriever(chunks, embedder)
    raise ValueError(f"Unknown strategy {strategy!r}")


def timed_retrieve(retriever, query: str, k: int) -> tuple[list[Retrieved], float]:
    t0 = time.perf_counter()
    hits = retriever.retrieve(query, k)
    return hits, (time.perf_counter() - t0) * 1000


# ---------------------------------------------------------------- helpers
def _normalize(m: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(m, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return m / norms


def _ranks(scores: np.ndarray) -> np.ndarray:
    order = np.argsort(-scores, kind="stable")
    ranks = np.empty(len(scores), dtype=int)
    ranks[order] = np.arange(1, len(scores) + 1)
    return ranks


def _top_k(chunks: list[Chunk], scores: np.ndarray, k: int) -> list[Retrieved]:
    order = np.argsort(-scores, kind="stable")[:k]
    return [Retrieved(chunks[i], r + 1, float(scores[i])) for r, i in enumerate(order)]
