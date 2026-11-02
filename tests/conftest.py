"""Shared fixtures. Nothing here calls a real API.

FakeLLM and FakeEmbedder are TEST DOUBLES only — they are never used by the app or the
evaluation CLI, and their output is never presented as model behaviour.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["RAGOPS_MLFLOW"] = "0"  # unit tests never touch MLflow

from ragops.config import load_models_config, resolve_config  # noqa: E402
from ragops.llm import Backends, LLMError, LLMResponse  # noqa: E402
from ragops.retrieval import tokenize  # noqa: E402


class FakeLLM:
    """Scripted responder for unit tests. `script` maps a substring of the question to a reply dict
    or to an LLMError to raise."""

    def __init__(self, script=None, default=None):
        self.script = script or {}
        self.default = default or {"answerable": True, "answer": "ok", "citations": []}
        self.calls = []

    def generate(self, system, user, settings, json_schema=None):
        self.calls.append((system, user))
        question = user.rsplit("Question:", 1)[-1]
        reply = self.default
        for key, val in self.script.items():
            if key in question:
                reply = val
                break
        if isinstance(reply, LLMError):
            raise reply
        text = reply if isinstance(reply, str) else json.dumps(reply)
        return LLMResponse(text=text, model=settings.model, source="live", created_at="2026-01-01T00:00:00Z",
                           latency_ms=12.0, input_tokens=100, output_tokens=20, thinking_tokens=0,
                           total_tokens=120)


class FakeEmbedder:
    """Deterministic bag-of-hashed-words vectors (64 dims)."""
    model = "fake-embedder"

    def embed(self, texts, task_type):
        out = []
        for t in texts:
            v = [0.0] * 64
            for tok in tokenize(t):
                v[int(hashlib.md5(tok.encode()).hexdigest(), 16) % 64] += 1.0
            out.append(v)
        return out


@pytest.fixture
def models():
    return load_models_config()


@pytest.fixture
def make_backends(models):
    def _make(llm=None, embedder=None):
        return Backends(mode="auto", llm=llm or FakeLLM(), embeddings=embedder or FakeEmbedder(),
                        models=models, live_available=False)
    return _make


@pytest.fixture
def config_a():
    return resolve_config("A")


@pytest.fixture
def config_b():
    return resolve_config("B")


@pytest.fixture(autouse=True)
def _isolated_usage_log(tmp_path, monkeypatch):
    """Tests must never write fake API calls into the real quota log (runs/usage.jsonl)."""
    from ragops import quota
    monkeypatch.setattr(quota, "USAGE_LOG", tmp_path / "usage.jsonl")
