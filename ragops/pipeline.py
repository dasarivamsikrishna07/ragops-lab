"""The RAG pipeline: retrieve -> build context -> generate -> parse structured output."""
from __future__ import annotations

import json
import re
import time
import uuid
from dataclasses import dataclass
from functools import cached_property
from typing import Any

from . import tracking
from .config import MANUAL_PATH, RAGConfig
from .documents import Section, chunk_sections, load_document
from .llm import Backends, LLMError, estimate_cost_usd
from .retrieval import Retrieved, build_retriever, timed_retrieve

# Appended to EVERY prompt version, so all configurations are measured the same way.
# It is deliberately neutral: it does not tell the model when it should abstain —
# that guidance only exists in prompt v2.
OUTPUT_CONTRACT = """
Return ONLY a JSON object with exactly these keys:
- "answerable": true if you are answering the question, false if you are not answering it.
- "answer": your answer as plain text.
- "citations": a list of the source IDs (shown in square brackets before each excerpt) that support your answer.
""".strip()

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "answerable": {"type": "boolean"},
        "answer": {"type": "string"},
        "citations": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["answerable", "answer", "citations"],
}


def build_system_prompt(prompt_text: str) -> str:
    return f"{prompt_text.strip()}\n\n{OUTPUT_CONTRACT}"


def format_context(hits: list[Retrieved], context_format: str) -> str:
    blocks = []
    for h in hits:
        c = h.chunk
        label = f"[{c.section_id}]" if context_format == "ids" else f"[{c.section_id} | {c.section_title}]"
        blocks.append(f"{label}\n{c.text}")
    return "\n\n".join(blocks)


def build_user_message(question: str, context: str) -> str:
    return f"Documentation excerpts:\n\n{context}\n\nQuestion: {question}"


@dataclass
class ParsedAnswer:
    ok: bool
    answerable: bool | None
    answer: str
    citations: list[str]
    error: str | None = None


_ID = re.compile(r"[A-Z]{2,4}-\d{1,2}")


def parse_model_output(text: str) -> ParsedAnswer:
    """Defensive parsing: strips code fences, extracts the first JSON object, validates types."""
    if not text or not text.strip():
        return ParsedAnswer(False, None, "", [], "empty output")
    raw = text.strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if not m:
            return ParsedAnswer(False, None, text.strip(), [], "no JSON object found")
        try:
            data = json.loads(m.group(0))
        except json.JSONDecodeError as exc:
            return ParsedAnswer(False, None, text.strip(), [], f"malformed JSON: {exc.msg}")
    if not isinstance(data, dict):
        return ParsedAnswer(False, None, text.strip(), [], "JSON is not an object")
    answerable = data.get("answerable")
    if isinstance(answerable, str) and answerable.lower() in {"true", "false"}:
        answerable = answerable.lower() == "true"
    if not isinstance(answerable, bool):
        return ParsedAnswer(False, None, str(data.get("answer", "")), [], "missing/invalid 'answerable'")
    answer = data.get("answer", "")
    answer = answer if isinstance(answer, str) else json.dumps(answer)
    cites_raw = data.get("citations", [])
    if isinstance(cites_raw, str):
        cites_raw = [cites_raw]
    citations: list[str] = []
    for c in cites_raw if isinstance(cites_raw, list) else []:
        for found in _ID.findall(str(c).upper()):
            if found not in citations:
                citations.append(found)
    return ParsedAnswer(True, answerable, answer.strip(), citations)


class RAGPipeline:
    def __init__(self, config: RAGConfig, backends: Backends, sections: list[Section] | None = None):
        self.config = config
        self.backends = backends
        self.sections = sections if sections is not None else load_document(MANUAL_PATH)
        self.section_ids = {s.section_id for s in self.sections}
        self.system_prompt = build_system_prompt(config.generation.prompt_text)

    @cached_property
    def chunks(self):
        r = self.config.retrieval
        return chunk_sections(self.sections, r.chunk_size, r.chunk_overlap)

    @cached_property
    def retriever(self):
        needs_embeddings = self.config.retrieval.strategy in ("embedding", "hybrid", "toc", "hybrid_toc")
        return build_retriever(self.config.retrieval.strategy, self.chunks,
                               self.backends.embeddings if needs_embeddings else None)

    def answer(self, question: str) -> dict[str, Any]:
        """Run one question end to end and return a fully inspectable record (a 'trace')."""
        cfg = self.config
        record: dict[str, Any] = {
            "trace_id": uuid.uuid4().hex[:12], "question": question, "config": cfg.name,
            "prompt_version": cfg.generation.prompt_version, "prompt_hash": cfg.generation.prompt_hash,
            "retrieval": {"strategy": cfg.retrieval.strategy, "top_k": cfg.retrieval.top_k,
                          "chunk_size": cfg.retrieval.chunk_size, "chunk_overlap": cfg.retrieval.chunk_overlap},
            "retrieved": [], "retrieval_latency_ms": None, "answer": "", "answerable": None,
            "citations": [], "raw_output": "", "parse_ok": False, "parse_error": None,
            "llm": None, "error": None,
        }
        t0 = time.perf_counter()
        with tracking.span("rag_answer", "CHAIN", {"question": question, "config": cfg.name,
                                                   "prompt_version": cfg.generation.prompt_version}) as root:
            # 1) retrieval
            try:
                with tracking.span("retrieve", "RETRIEVER", {"query": question, "strategy": cfg.retrieval.strategy,
                                                             "top_k": cfg.retrieval.top_k}) as sp:
                    hits, r_ms = timed_retrieve(self.retriever, question, cfg.retrieval.top_k)
                    record["retrieved"] = [h.to_record() for h in hits]
                    record["retrieval_latency_ms"] = round(r_ms, 2)
                    sp.set_outputs({"documents": record["retrieved"]})
            except LLMError as exc:  # embedding failures surface here
                record["error"] = {"stage": "retrieval", "kind": exc.kind, "message": exc.message}
                record["total_latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
                root.set_outputs({"error": record["error"]})
                return record

            # 2) generation
            user = build_user_message(question, format_context(hits, cfg.generation.context_format))
            record["user_message"] = user
            try:
                with tracking.span("generate", "LLM", {"system": self.system_prompt, "user": user,
                                                       "model": self.backends.models.generator.model}) as sp:
                    resp = self.backends.llm.generate(self.system_prompt, user, self.backends.models.generator,
                                                      ANSWER_SCHEMA)
                    sp.set_outputs({"text": resp.text, "source": resp.source,
                                    "input_tokens": resp.input_tokens, "output_tokens": resp.output_tokens})
            except LLMError as exc:
                record["error"] = {"stage": "generation", "kind": exc.kind, "message": exc.message}
                record["total_latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
                root.set_outputs({"error": record["error"]})
                return record

            llm_rec = resp.to_record()
            llm_rec["cost_usd"] = estimate_cost_usd(resp.model, resp.input_tokens, resp.output_tokens,
                                                    resp.thinking_tokens)
            record["llm"] = llm_rec
            record["raw_output"] = resp.text
            parsed = parse_model_output(resp.text)
            record.update(answer=parsed.answer, answerable=parsed.answerable, citations=parsed.citations,
                          parse_ok=parsed.ok, parse_error=parsed.error)
            if not parsed.ok:
                record["error"] = {"stage": "parsing", "kind": "invalid_response", "message": parsed.error}
            record["total_latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
            root.set_outputs({"answer": parsed.answer, "answerable": parsed.answerable,
                              "citations": parsed.citations, "source": resp.source})
        record["mlflow_trace_id"] = tracking.last_trace_id()
        return record
