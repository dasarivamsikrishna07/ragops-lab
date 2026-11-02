import json

import pytest

from ragops.config import ModelSettings, load_models_config
from ragops.llm import (CachedLLM, EmbeddingStore, LLMError, LLMResponse, ResponseCache, build_backends,
                        estimate_cost_usd)
from ragops.pipeline import OUTPUT_CONTRACT, RAGPipeline, format_context, parse_model_output

from .conftest import FakeLLM


# ---------------------------------------------------------------- output parsing
def test_parse_valid_json():
    p = parse_model_output('{"answerable": true, "answer": "35%", "citations": ["ORB-03"]}')
    assert p.ok and p.answerable is True and p.citations == ["ORB-03"]


def test_parse_code_fenced_json_and_bracketed_citations():
    p = parse_model_output('```json\n{"answerable": false, "answer": "n/a", "citations": ["[ORB-02 | Power]"]}\n```')
    assert p.ok and p.answerable is False and p.citations == ["ORB-02"]


def test_parse_string_boolean():
    assert parse_model_output('{"answerable": "false", "answer": "x", "citations": []}').answerable is False


@pytest.mark.parametrize("text,err", [
    ("", "empty"),
    ("Sure! The answer is 35%.", "no JSON"),
    ('{"answerable": true, "answer": "x", ', "no JSON"),
    ('{"answer": "x"}', "answerable"),
    ("[1, 2]", "not an object"),
])
def test_parse_malformed_outputs_safely(text, err):
    p = parse_model_output(text)
    assert not p.ok and err in p.error


# ---------------------------------------------------------------- pipeline
def test_pipeline_records_everything(config_b, make_backends):
    llm = FakeLLM(default={"answerable": True, "answer": "The threshold is 35%.", "citations": ["ORB-03"]})
    rec = RAGPipeline(config_b, make_backends(llm=llm)).answer("emergency battery reserve threshold")
    assert rec["answer"] == "The threshold is 35%." and rec["answerable"] is True
    assert len(rec["retrieved"]) == config_b.retrieval.top_k
    assert rec["llm"]["input_tokens"] == 100 and rec["llm"]["cost_usd"] is not None
    assert rec["prompt_version"] == "v2" and rec["error"] is None
    system, user = llm.calls[0]
    assert OUTPUT_CONTRACT in system
    assert "2025 Policy (Superseded)" in user or "|" in user  # v2 shows section titles


def test_context_formats_differ(config_a, config_b, make_backends):
    pa = RAGPipeline(config_a, make_backends())
    hits = pa.retriever.retrieve("battery", 2)
    assert format_context(hits, "ids").startswith(f"[{hits[0].chunk.section_id}]\n")
    assert f"| {hits[0].chunk.section_title}]" in format_context(hits, "titled")


def test_api_error_is_recorded_not_raised(config_a, make_backends):
    llm = FakeLLM(default=LLMError("rate_limit", "429 Too Many Requests"))
    rec = RAGPipeline(config_a, make_backends(llm=llm)).answer("anything")
    assert rec["error"] == {"stage": "generation", "kind": "rate_limit", "message": "429 Too Many Requests"}
    assert rec["llm"] is None


def test_malformed_model_output_is_an_error(config_a, make_backends):
    rec = RAGPipeline(config_a, make_backends(llm=FakeLLM(default="I think 35%"))).answer("q")
    assert rec["parse_ok"] is False and rec["error"]["kind"] == "invalid_response"


# ---------------------------------------------------------------- credentials, cache, cost
def test_missing_credentials_does_not_crash_startup(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setattr("ragops.llm.get_api_key", lambda: None)
    b = build_backends(load_models_config(), mode="auto")
    assert b.live_available is False and b.notes
    with pytest.raises(LLMError) as e:
        build_backends(load_models_config(), mode="live")
    assert e.value.kind == "missing_credentials"


SETTINGS = ModelSettings(model="gemini-3.5-flash-lite")


class CountingClient:
    def __init__(self):
        self.n = 0

    def generate(self, system, user, settings, json_schema=None):
        self.n += 1
        return LLMResponse(text='{"x": 1}', model=settings.model, source="live", created_at="2026-10-27T10:00:00Z",
                           latency_ms=420.0, input_tokens=10, output_tokens=5)


def test_cache_records_real_response_and_replays_with_provenance(tmp_path):
    cache = ResponseCache(tmp_path)
    client = CountingClient()
    live = CachedLLM("live", client, cache).generate("sys", "user", SETTINGS)
    assert live.source == "live" and client.n == 1
    replay = CachedLLM("cached", None, cache).generate("sys", "user", SETTINGS)
    assert replay.source == "cache"
    assert replay.created_at == "2026-10-27T10:00:00Z"   # original call time is preserved
    assert replay.latency_ms == 420.0                      # ORIGINAL live latency, labelled as such
    auto = CachedLLM("auto", client, cache).generate("sys", "user", SETTINGS)
    assert auto.source == "cache" and client.n == 1        # auto uses the cache first


def test_cached_mode_miss_is_an_explicit_error(tmp_path):
    with pytest.raises(LLMError) as e:
        CachedLLM("cached", None, ResponseCache(tmp_path)).generate("sys", "never seen", SETTINGS)
    assert e.value.kind == "cache_miss"


def test_cache_key_depends_on_prompt_and_model():
    k1 = ResponseCache.key("s", "u", SETTINGS, None)
    assert k1 != ResponseCache.key("s2", "u", SETTINGS, None)
    assert k1 != ResponseCache.key("s", "u", ModelSettings(model="other"), None)


def test_live_without_client_is_missing_credentials(tmp_path):
    with pytest.raises(LLMError) as e:
        CachedLLM("auto", None, ResponseCache(tmp_path)).generate("s", "u", SETTINGS)
    assert e.value.kind == "missing_credentials"


def test_corrupt_cache_entry_is_ignored(tmp_path):
    cache = ResponseCache(tmp_path)
    key = cache.key("s", "u", SETTINGS, None)
    (cache.root / f"{key}.json").write_text("{broken", encoding="utf-8")
    assert cache.get(key) is None


def test_embedding_store_cached_mode_miss(tmp_path):
    store = EmbeddingStore("cached", None, "m", 8, root=tmp_path)
    with pytest.raises(LLMError) as e:
        store.embed(["hello"], "RETRIEVAL_QUERY")
    assert e.value.kind == "cache_miss"


def test_cost_uses_pricing_and_never_guesses():
    c = estimate_cost_usd("gemini-3.5-flash-lite", 1_000_000, 100_000, 0)
    assert c == pytest.approx(0.30 + 0.25)
    assert estimate_cost_usd("unknown-model", 10, 10) is None
    assert estimate_cost_usd("gemini-3.5-flash-lite", None, 10) is None
    # thinking tokens are billed at the output rate
    assert estimate_cost_usd("gemini-3.5-flash-lite", 0, 0, 1_000_000) == pytest.approx(2.50)


def test_gemini_error_classification():
    from google.genai import errors as gerr

    from ragops.llm import GeminiClient

    client = GeminiClient.__new__(GeminiClient)
    mk = lambda code, msg: gerr.APIError(code, {"error": {"message": msg}})  # noqa: E731
    assert client._classify(mk(429, "Resource exhausted: rate")).kind == "rate_limit"
    assert client._classify(mk(429, "Quota exceeded per day")).kind == "quota"
    assert client._classify(mk(403, "denied")).kind == "missing_credentials"
    assert client._classify(mk(503, "unavailable")).kind == "server"
    assert client._classify(TimeoutError("timed out")).kind == "timeout"


def test_cache_files_are_plain_json(tmp_path):
    cache = ResponseCache(tmp_path)
    CachedLLM("live", CountingClient(), cache).generate("s", "u", SETTINGS)
    rec = json.loads(next(cache.root.glob("*.json")).read_text(encoding="utf-8"))
    assert rec["response"]["source"] == "live" and "Genuine API response" in rec["note"]


def test_live_calls_are_logged_for_quota_tracking(tmp_path, monkeypatch):
    from ragops import quota
    monkeypatch.setattr(quota, "USAGE_LOG", tmp_path / "usage.jsonl")
    CachedLLM("live", CountingClient(), ResponseCache(tmp_path)).generate("s", "u", SETTINGS)
    CachedLLM("cached", None, ResponseCache(tmp_path)).generate("s", "u", SETTINGS)  # replay: not logged
    logged, _, _ = quota.count_since(quota.last_reset())
    assert logged["gemini-3.5-flash-lite"] == 1


def test_quota_reset_is_midnight_pacific():
    from datetime import datetime, timezone
    from ragops.quota import last_reset
    # 2 Nov 2026 10:00 UTC (after US DST ended) -> reset at 08:00 UTC = 13:30 IST
    assert last_reset(datetime(2026, 11, 2, 10, 0, tzinfo=timezone.utc)) == datetime(2026, 11, 2, 8, 0, tzinfo=timezone.utc)
    # 27 Oct 2026 (DST) -> reset at 07:00 UTC = 12:30 IST
    assert last_reset(datetime(2026, 10, 27, 13, 0, tzinfo=timezone.utc)) == datetime(2026, 10, 27, 7, 0, tzinfo=timezone.utc)
