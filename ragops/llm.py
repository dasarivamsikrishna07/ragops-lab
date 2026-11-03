"""LLM + embedding access with honest provenance.

* GeminiClient talks to the real Gemini API (google-genai SDK).
* ResponseCache stores GENUINE API responses on disk, so a workshop can be replayed
  without network/quota. Every response carries `source` = "live" or "cache" and the
  timestamp of the original API call. Nothing here ever fabricates a model response.
* Tests use a separate, explicitly-named FakeLLM (see tests/) — never the app.
"""
from __future__ import annotations

import json
import os
import random
import re
import threading
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from .config import CACHE_DIR, ModelSettings, ModelsConfig, load_pricing, sha256_text

MODES = ("live", "cached", "auto")


class LLMError(Exception):
    """A classified failure. `kind` is one of:
    missing_credentials, rate_limit, quota, timeout, network, server, bad_request,
    invalid_response, cache_miss, unknown
    """

    def __init__(self, kind: str, message: str):
        super().__init__(f"[{kind}] {message}")
        self.kind = kind
        self.message = message


@dataclass
class LLMResponse:
    text: str
    model: str
    source: str                          # "live" | "cache"
    created_at: str                      # when the real API call happened (UTC ISO)
    latency_ms: float | None             # latency of the ORIGINAL live call
    input_tokens: int | None = None
    output_tokens: int | None = None
    thinking_tokens: int | None = None
    total_tokens: int | None = None
    attempts: int = 1
    cache_key: str = ""

    def to_record(self) -> dict[str, Any]:
        return asdict(self)


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_api_key() -> str | None:
    """Read the key from the environment (or a local .env). Never logged or stored."""
    try:
        from dotenv import load_dotenv

        load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)
    except ImportError:
        pass
    return os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or None


# --------------------------------------------------------------------------- cost
def estimate_cost_usd(model: str, input_tokens: int | None, output_tokens: int | None,
                      thinking_tokens: int | None = None, pricing: dict | None = None) -> float | None:
    """Cost from provider-reported tokens and the pricing file. None = unavailable (never guessed)."""
    if input_tokens is None or output_tokens is None:
        return None
    table = (pricing or load_pricing()).get("models", {})
    price = table.get(model)
    if not price:
        return None
    billed_output = output_tokens + (thinking_tokens or 0)  # thinking is billed at the output rate
    return round(input_tokens / 1e6 * price["input"] + billed_output / 1e6 * price["output"], 8)


# --------------------------------------------------------------------------- client protocol
class TextLLM(Protocol):
    def generate(self, system: str, user: str, settings: ModelSettings,
                 json_schema: dict | None = None) -> LLMResponse: ...


class Embedder(Protocol):
    model: str

    def embed(self, texts: list[str], task_type: str) -> list[list[float]]: ...


# --------------------------------------------------------------------------- Gemini
_PACE_LOCK = threading.Lock()
_LAST_CALL = [0.0]


def _pace() -> None:
    """Optional client-side pacing for free-tier per-minute limits.
    RAGOPS_MIN_CALL_INTERVAL=4.5 keeps generation under ~13 requests/minute. Off (0) by default."""
    try:
        gap = float(os.environ.get("RAGOPS_MIN_CALL_INTERVAL", "0") or 0)
    except ValueError:
        gap = 0.0
    if gap <= 0:
        return
    with _PACE_LOCK:
        wait = _LAST_CALL[0] + gap - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _LAST_CALL[0] = time.monotonic()


class GeminiClient:
    """Thin wrapper over google-genai with retries and error classification."""

    def __init__(self, models: ModelsConfig, api_key: str | None = None):
        key = api_key or get_api_key()
        if not key:
            raise LLMError("missing_credentials",
                           "No GEMINI_API_KEY found. Copy .env.example to .env and add your key, "
                           "or run in 'cached' mode to replay recorded runs.")
        from google import genai

        self._genai = genai
        self.client = genai.Client(api_key=key)
        self.models = models

    # ---- helpers
    def _classify(self, exc: Exception) -> LLMError:
        from google.genai import errors as gerr

        msg = str(exc)
        # keep the informative part of quota errors ("limit: N, model: X, description: ...")
        detail = re.search(r"limit: \d+, model: [\w.\-]+, description: [^.'\"]+", msg)
        msg = (msg[:300] + (" | " + detail.group(0) if detail else ""))[:600]
        if isinstance(exc, gerr.APIError):
            code = getattr(exc, "code", None)
            low = msg.lower()
            if code == 429:
                # Per-minute limits recover in seconds (retry); per-day quota does not (fail fast).
                if "per minute" in low or "perminute" in low:
                    kind = "rate_limit"
                else:
                    kind = "quota" if ("quota" in low and "exhaust" in low) or "per day" in low else "rate_limit"
                return LLMError(kind, msg)
            if code in (401, 403):
                return LLMError("missing_credentials", f"Authentication failed ({code}). Check GEMINI_API_KEY.")
            if code == 404:
                return LLMError("bad_request", f"Model not found ({code}): {msg}")
            if code and 400 <= code < 500:
                return LLMError("bad_request", msg)
            if code and code >= 500:
                return LLMError("server", msg)
        name = type(exc).__name__.lower()
        if "timeout" in name or "timed out" in msg.lower():
            return LLMError("timeout", msg)
        if "connect" in name or "network" in name or "connection" in msg.lower():
            return LLMError("network", msg)
        return LLMError("unknown", f"{type(exc).__name__}: {msg}")

    def _with_retries(self, fn):
        m = self.models
        delay = m.retry_initial_backoff
        last: LLMError | None = None
        for attempt in range(1, m.retry_max_attempts + 1):
            try:
                return fn(), attempt
            except Exception as exc:  # noqa: BLE001 — classified below
                err = exc if isinstance(exc, LLMError) else self._classify(exc)
                last = err
                retryable = err.kind in {"rate_limit", "server", "timeout", "network", "unknown"}
                if not retryable or attempt == m.retry_max_attempts:
                    raise err
                time.sleep(min(delay, m.retry_max_backoff) * (0.8 + 0.4 * random.random()))
                delay *= 2
        raise last or LLMError("unknown", "retry loop exited")

    # ---- generation
    def generate(self, system: str, user: str, settings: ModelSettings,
                 json_schema: dict | None = None) -> LLMResponse:
        from google.genai import types

        cfg: dict[str, Any] = {
            "system_instruction": system,
            "max_output_tokens": settings.max_output_tokens,
            "http_options": types.HttpOptions(timeout=int(settings.timeout_seconds * 1000)),
        }
        if settings.temperature is not None:
            cfg["temperature"] = settings.temperature
        if settings.thinking_level:
            cfg["thinking_config"] = types.ThinkingConfig(thinking_level=settings.thinking_level.upper())
        if json_schema:
            cfg["response_mime_type"] = "application/json"
            cfg["response_json_schema"] = json_schema

        def call():
            _pace()
            t0 = time.perf_counter()
            resp = self.client.models.generate_content(
                model=settings.model, contents=user, config=types.GenerateContentConfig(**cfg))
            return resp, (time.perf_counter() - t0) * 1000

        (resp, latency_ms), attempts = self._with_retries(call)
        text = resp.text
        if text is None:
            reason = None
            try:
                reason = resp.candidates[0].finish_reason
            except Exception:  # noqa: BLE001
                pass
            raise LLMError("invalid_response", f"Empty response (finish_reason={reason})")
        u = resp.usage_metadata
        return LLMResponse(
            text=text, model=settings.model, source="live", created_at=now_iso(),
            latency_ms=round(latency_ms, 1),
            input_tokens=getattr(u, "prompt_token_count", None),
            output_tokens=getattr(u, "candidates_token_count", None),
            thinking_tokens=getattr(u, "thoughts_token_count", None),
            total_tokens=getattr(u, "total_token_count", None),
            attempts=attempts,
        )

    # ---- embeddings
    def embed(self, texts: list[str], task_type: str, model: str, dimensions: int) -> list[list[float]]:
        from google.genai import types

        out: list[list[float]] = []
        for i in range(0, len(texts), 50):  # keep batches small
            batch = texts[i:i + 50]

            def call(batch=batch):
                return self.client.models.embed_content(
                    model=model, contents=batch,
                    config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=dimensions))

            resp, _ = self._with_retries(call)
            if not resp.embeddings or len(resp.embeddings) != len(batch):
                raise LLMError("invalid_response", "Embedding count mismatch")
            out.extend(list(e.values) for e in resp.embeddings)
        return out


# --------------------------------------------------------------------------- cache
class ResponseCache:
    """Disk cache of genuine responses, keyed by everything that influences the output."""

    def __init__(self, root: Path | None = None):
        self.root = (root or CACHE_DIR) / "llm"
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def key(system: str, user: str, settings: ModelSettings, json_schema: dict | None) -> str:
        payload = json.dumps({
            "model": settings.model, "temperature": settings.temperature,
            "thinking_level": settings.thinking_level, "max_output_tokens": settings.max_output_tokens,
            "system": system, "user": user, "schema": json_schema,
        }, sort_keys=True, ensure_ascii=False)
        return sha256_text(payload, 24)

    def get(self, key: str) -> LLMResponse | None:
        p = self.root / f"{key}.json"
        if not p.exists():
            return None
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
            resp = LLMResponse(**rec["response"])
        except (json.JSONDecodeError, KeyError, TypeError):
            return None
        resp.source = "cache"
        resp.cache_key = key
        return resp

    def put(self, key: str, resp: LLMResponse, user_preview: str = "") -> None:
        rec = {"key": key, "note": "Genuine API response recorded for offline replay.",
               "user_preview": user_preview[:160], "response": {**resp.to_record(), "source": "live"}}
        (self.root / f"{key}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")


class CachedLLM:
    """Mode-aware front door used by the pipeline, the judge and the app.

    live   — always call the API; record the response in the cache.
    cached — never call the API; a missing entry is an error (cache_miss).
    auto   — use the cache when available, otherwise call the API.
    """

    def __init__(self, mode: str, client: GeminiClient | None, cache: ResponseCache | None = None):
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        self.mode = mode
        self.client = client
        self.cache = cache or ResponseCache()

    def generate(self, system: str, user: str, settings: ModelSettings,
                 json_schema: dict | None = None) -> LLMResponse:
        key = self.cache.key(system, user, settings, json_schema)
        if self.mode in ("cached", "auto"):
            hit = self.cache.get(key)
            if hit:
                return hit
            if self.mode == "cached":
                raise LLMError("cache_miss", "No recorded response for this exact prompt/config. "
                                             "Run once in live mode with an API key to record it.")
        if self.client is None:
            raise LLMError("missing_credentials", "Live inference unavailable: no GEMINI_API_KEY configured.")
        resp = self.client.generate(system, user, settings, json_schema)
        from .quota import log_call
        log_call(settings.model, "generate")
        resp.cache_key = key
        self.cache.put(key, resp, user_preview=user[-300:])
        return resp


class EmbeddingStore:
    """Embeddings for chunks and queries, cached on disk by (model, dims, task_type, text)."""

    def __init__(self, mode: str, client: GeminiClient | None, model: str, dimensions: int,
                 root: Path | None = None):
        self.mode, self.client, self.model, self.dimensions = mode, client, model, dimensions
        root = (root or CACHE_DIR) / "embeddings"
        root.mkdir(parents=True, exist_ok=True)
        self.path = root / f"{model}-{dimensions}.json"
        self._data: dict[str, list[float]] = {}
        if self.path.exists():
            try:
                self._data = json.loads(self.path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                self._data = {}
        self.live_calls = 0
        self.cache_hits = 0

    def _key(self, text: str, task_type: str) -> str:
        return sha256_text(f"{task_type}\x00{text}", 24)

    def embed(self, texts: list[str], task_type: str) -> list[list[float]]:
        keys = [self._key(t, task_type) for t in texts]
        # Embeddings of identical text are deterministic, so they are always reused from
        # the store (even in live mode); only unseen texts are sent to the API.
        missing = [i for i, k in enumerate(keys) if k not in self._data]
        self.cache_hits += len(texts) - len(missing)
        if missing:
            if self.mode == "cached":
                raise LLMError("cache_miss", f"{len(missing)} embedding(s) not recorded; run in live mode once.")
            if self.client is None:
                raise LLMError("missing_credentials", "Embeddings need GEMINI_API_KEY (or recorded embeddings).")
            vecs = self.client.embed([texts[i] for i in missing], task_type, self.model, self.dimensions)
            from .quota import log_call
            log_call(self.model, "embed", (len(missing) + 49) // 50)
            self.live_calls += len(missing)
            for i, v in zip(missing, vecs):
                self._data[keys[i]] = [round(x, 6) for x in v]
            self.path.write_text(json.dumps(self._data), encoding="utf-8")
        return [self._data[k] for k in keys]


@dataclass
class Backends:
    """Everything that talks to a model, bundled so the pipeline can be built once."""
    mode: str
    llm: CachedLLM
    embeddings: EmbeddingStore
    models: ModelsConfig
    live_available: bool
    notes: list[str] = field(default_factory=list)


def build_backends(models: ModelsConfig, mode: str = "auto", api_key: str | None = None) -> Backends:
    """Create backends without ever failing app start-up for lack of a key."""
    client = None
    notes = []
    try:
        client = GeminiClient(models, api_key=api_key)
    except LLMError as exc:
        notes.append(exc.message)
        if mode == "live":
            raise
    return Backends(
        mode=mode,
        llm=CachedLLM(mode, client),
        embeddings=EmbeddingStore(mode, client, models.embedding_model, models.embedding_dimensions),
        models=models,
        live_available=client is not None,
        notes=notes,
    )
