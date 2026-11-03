"""Loading of versioned configuration files (configs/*.yaml, prompts/*.txt).

Everything that changes behaviour lives in a file under version control, so every
experiment can record exactly what it ran with.
"""
from __future__ import annotations

import hashlib
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "configs"
RUNS_DIR = ROOT / "runs"
CACHE_DIR = RUNS_DIR / "cache"
MANUAL_PATH = ROOT / "data" / "handbook" / "nimbus_hr_handbook.md"
DATASET_PATH = ROOT / "data" / "evaluation" / "hr_eval.jsonl"

# The demonstration configurations, in story order (D = hybrid + STAIR-inspired ToC routing).
NAMED_CONFIGS = {
    "A": CONFIG_DIR / "baseline.yaml",
    "B": CONFIG_DIR / "improved.yaml",
    "C": CONFIG_DIR / "regression.yaml",
    "D": CONFIG_DIR / "D-hybrid-stair.yaml",
}

VALID_STRATEGIES = {"tfidf", "bm25", "embedding", "hybrid", "toc", "hybrid_toc"}
VALID_CONTEXT_FORMATS = {"ids", "titled"}


def sha256_text(text: str, length: int = 12) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:length]


def load_yaml(path: Path | str) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


@dataclass(frozen=True)
class RetrievalConfig:
    strategy: str
    chunk_size: int
    chunk_overlap: int
    top_k: int

    def __post_init__(self):
        if self.strategy not in VALID_STRATEGIES:
            raise ValueError(f"Unknown retrieval strategy {self.strategy!r}; expected one of {sorted(VALID_STRATEGIES)}")
        if self.chunk_size <= 0 or self.top_k <= 0:
            raise ValueError("chunk_size and top_k must be positive")
        if not 0 <= self.chunk_overlap < self.chunk_size:
            raise ValueError("chunk_overlap must be >= 0 and smaller than chunk_size")


@dataclass(frozen=True)
class GenerationConfig:
    prompt_file: str
    prompt_version: str
    context_format: str
    prompt_text: str = field(repr=False, default="")

    def __post_init__(self):
        if self.context_format not in VALID_CONTEXT_FORMATS:
            raise ValueError(f"Unknown context_format {self.context_format!r}")

    @property
    def prompt_hash(self) -> str:
        return sha256_text(self.prompt_text)


@dataclass(frozen=True)
class RAGConfig:
    name: str
    label: str
    description: str
    retrieval: RetrievalConfig
    generation: GenerationConfig
    source_file: str = ""

    def to_record(self) -> dict[str, Any]:
        """Flat, JSON-friendly description recorded with every run."""
        return {
            "name": self.name,
            "label": self.label,
            "description": self.description.strip(),
            "source_file": self.source_file,
            "retrieval_strategy": self.retrieval.strategy,
            "chunk_size": self.retrieval.chunk_size,
            "chunk_overlap": self.retrieval.chunk_overlap,
            "top_k": self.retrieval.top_k,
            "prompt_version": self.generation.prompt_version,
            "prompt_file": self.generation.prompt_file,
            "prompt_hash": self.generation.prompt_hash,
            "context_format": self.generation.context_format,
            **({"toc_hash": _toc_hash()} if self.retrieval.strategy in ("toc", "hybrid_toc") else {}),
        }


def _toc_hash() -> str:
    return sha256_text((ROOT / "data" / "handbook" / "toc.yaml").read_text(encoding="utf-8"))


def load_rag_config(path: Path | str) -> RAGConfig:
    path = Path(path)
    if not path.is_absolute():
        path = ROOT / path
    raw = load_yaml(path)
    try:
        r, g = raw["retrieval"], raw["generation"]
        prompt_path = ROOT / g["prompt_file"]
        prompt_text = prompt_path.read_text(encoding="utf-8").strip()
        return RAGConfig(
            name=raw["name"],
            label=raw.get("label", raw["name"]),
            description=raw.get("description", ""),
            retrieval=RetrievalConfig(
                strategy=r["strategy"],
                chunk_size=int(r["chunk_size"]),
                chunk_overlap=int(r["chunk_overlap"]),
                top_k=int(r["top_k"]),
            ),
            generation=GenerationConfig(
                prompt_file=g["prompt_file"],
                prompt_version=str(g["prompt_version"]),
                context_format=g.get("context_format", "ids"),
                prompt_text=prompt_text,
            ),
            source_file=str(path.relative_to(ROOT)).replace("\\", "/"),
        )
    except KeyError as exc:
        raise ValueError(f"Config {path} is missing required key {exc}") from exc


def resolve_config(name_or_path: str) -> RAGConfig:
    """Accept 'A'/'B'/'C' or a path to a YAML file."""
    key = name_or_path.strip().upper()
    if key in NAMED_CONFIGS:
        return load_rag_config(NAMED_CONFIGS[key])
    return load_rag_config(name_or_path)


@dataclass(frozen=True)
class ModelSettings:
    model: str
    temperature: float | None = None
    thinking_level: str | None = None
    max_output_tokens: int = 1024
    timeout_seconds: int = 60


@dataclass(frozen=True)
class ModelsConfig:
    provider: str
    generator: ModelSettings
    judge: ModelSettings
    embedding_model: str
    embedding_dimensions: int
    retry_max_attempts: int = 5
    retry_initial_backoff: float = 2.0
    retry_max_backoff: float = 40.0

    def to_record(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "generator": asdict(self.generator),
            "judge": asdict(self.judge),
            "embedding_model": self.embedding_model,
            "embedding_dimensions": self.embedding_dimensions,
        }


def load_models_config(path: Path | str | None = None) -> ModelsConfig:
    raw = load_yaml(path or CONFIG_DIR / "models.yaml")
    # Environment variables may override model IDs without editing files.
    gen = dict(raw["generator"])
    gen["model"] = os.getenv("RAGOPS_GENERATOR_MODEL", gen["model"])
    judge = dict(raw["judge"])
    judge["model"] = os.getenv("RAGOPS_JUDGE_MODEL", judge["model"])
    retry = raw.get("retry", {})
    return ModelsConfig(
        provider=raw.get("provider", "gemini"),
        generator=ModelSettings(**gen),
        judge=ModelSettings(**judge),
        embedding_model=os.getenv("RAGOPS_EMBEDDING_MODEL", raw["embedding"]["model"]),
        embedding_dimensions=int(raw["embedding"].get("dimensions", 768)),
        retry_max_attempts=int(retry.get("max_attempts", 5)),
        retry_initial_backoff=float(retry.get("initial_backoff_seconds", 2)),
        retry_max_backoff=float(retry.get("max_backoff_seconds", 40)),
    )


def load_pricing(path: Path | str | None = None) -> dict[str, Any]:
    return load_yaml(path or CONFIG_DIR / "pricing.yaml")


def load_gate_rules(path: Path | str | None = None) -> dict[str, Any]:
    return load_yaml(path or CONFIG_DIR / "gate.yaml")
