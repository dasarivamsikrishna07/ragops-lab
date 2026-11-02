"""LLM-as-a-judge for the two qualities that string checks cannot measure.

* Faithfulness — is every claim in the answer supported by the RETRIEVED passages?
  (Note: an answer can be faithful to a retrieved superseded 2025 policy and still be wrong
  in 2026. Faithfulness is not correctness — that is why we also keep labelled facts.)
* Relevance — does the answer address the question that was asked?

The judge is a different model from the generator. Its scores are informative only:
the release gate deliberately relies on deterministic, labelled metrics.
"""
from __future__ import annotations

from typing import Any

from .config import sha256_text
from .llm import Backends, LLMError, estimate_cost_usd

JUDGE_PROMPT_VERSION = "judge-v1"
JUDGE_SYSTEM = """You are a strict evaluator of a retrieval-augmented question-answering system.
You receive a QUESTION, the PASSAGES that were retrieved for it, and the system's ANSWER.

Judge two things independently:
1. faithfulness — Is every factual claim in the ANSWER supported by the PASSAGES?
   Judge only against the passages, not against your own knowledge.
   "supported" = all claims are stated in the passages; "partially_supported" = some claims are not;
   "unsupported" = the main claim is not in the passages.
2. relevance — Does the ANSWER address what the QUESTION asks?
   "relevant", "partially_relevant" or "irrelevant".

List any claims that are not supported by the passages. Be concise.""".strip()

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "faithfulness": {"type": "string", "enum": ["supported", "partially_supported", "unsupported"]},
        "relevance": {"type": "string", "enum": ["relevant", "partially_relevant", "irrelevant"]},
        "unsupported_claims": {"type": "array", "items": {"type": "string"}},
        "reasoning": {"type": "string"},
    },
    "required": ["faithfulness", "relevance", "unsupported_claims", "reasoning"],
}

_FAITH = {"supported": 1.0, "partially_supported": 0.5, "unsupported": 0.0}
_REL = {"relevant": 1.0, "partially_relevant": 0.5, "irrelevant": 0.0}


def judge_prompt_hash() -> str:
    return sha256_text(JUDGE_SYSTEM)


def judge_answer(backends: Backends, question: str, passages: list[dict[str, Any]], answer: str) -> dict[str, Any]:
    """Return judge verdict + provenance. Errors are captured, never raised."""
    import json

    ctx = "\n\n".join(f"[{p['section_id']} | {p['section_title']}]\n{p['text']}" for p in passages) or "(no passages)"
    user = f"QUESTION:\n{question}\n\nPASSAGES:\n{ctx}\n\nANSWER:\n{answer}"
    settings = backends.models.judge
    out: dict[str, Any] = {"model": settings.model, "prompt_version": JUDGE_PROMPT_VERSION,
                           "faithfulness": None, "relevance": None, "faithfulness_score": None,
                           "relevance_score": None, "unsupported_claims": [], "reasoning": "", "error": None}
    try:
        resp = backends.llm.generate(JUDGE_SYSTEM, user, settings, JUDGE_SCHEMA)
    except LLMError as exc:
        out["error"] = {"kind": exc.kind, "message": exc.message}
        return out
    out.update(source=resp.source, created_at=resp.created_at, latency_ms=resp.latency_ms,
               input_tokens=resp.input_tokens, output_tokens=resp.output_tokens,
               thinking_tokens=resp.thinking_tokens,
               cost_usd=estimate_cost_usd(resp.model, resp.input_tokens, resp.output_tokens, resp.thinking_tokens))
    try:
        data = json.loads(resp.text)
        out["faithfulness"] = data.get("faithfulness")
        out["relevance"] = data.get("relevance")
        out["faithfulness_score"] = _FAITH.get(out["faithfulness"])
        out["relevance_score"] = _REL.get(out["relevance"])
        out["unsupported_claims"] = [str(c) for c in data.get("unsupported_claims", [])][:5]
        out["reasoning"] = str(data.get("reasoning", ""))[:600]
        if out["faithfulness_score"] is None or out["relevance_score"] is None:
            out["error"] = {"kind": "invalid_response", "message": "judge returned unexpected labels"}
    except (json.JSONDecodeError, AttributeError) as exc:
        out["error"] = {"kind": "invalid_response", "message": f"judge output not JSON: {exc}"}
    return out
