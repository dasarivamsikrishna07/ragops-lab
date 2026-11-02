"""Labelled evaluation dataset: loading, integrity validation and versioning."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import DATASET_PATH, MANUAL_PATH, sha256_text
from .documents import load_document

CASE_TYPES = {"direct", "multi_section", "unanswerable", "false_premise", "distractor"}
REQUIRED_FIELDS = {
    "id": str, "case_type": str, "question": str, "expected_answerable": bool,
    "required_facts": list, "correction_facts": list, "forbidden_facts": list, "relevant_sections": list,
    "retrieval_match": str, "misleading_sections": list, "gate_critical": bool,
    "expected_behavior": str, "failure_mode": str,
}


@dataclass(frozen=True)
class Dataset:
    cases: list[dict[str, Any]]
    version: str          # content hash of dataset + manual (ground truth depends on both)
    path: str
    manual_version: str

    def by_id(self) -> dict[str, dict[str, Any]]:
        return {c["id"]: c for c in self.cases}


class DatasetError(ValueError):
    def __init__(self, problems: list[str]):
        super().__init__("Dataset validation failed:\n- " + "\n- ".join(problems))
        self.problems = problems


def read_jsonl(path: Path | str) -> tuple[list[dict], list[str]]:
    records, problems = [], []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            problems.append(f"line {n}: malformed JSON ({exc.msg})")
            continue
        if not isinstance(obj, dict):
            problems.append(f"line {n}: record is not an object")
            continue
        records.append(obj)
    return records, problems


def validate_cases(cases: list[dict], section_ids: set[str]) -> list[str]:
    """Return a list of human-readable problems (empty list = valid)."""
    problems: list[str] = []
    seen: set[str] = set()
    for i, c in enumerate(cases):
        cid = c.get("id", f"<record {i + 1}>")
        for f, t in REQUIRED_FIELDS.items():
            if f not in c:
                problems.append(f"{cid}: missing field '{f}'")
            elif not isinstance(c[f], t):
                problems.append(f"{cid}: field '{f}' should be {t.__name__}")
        if problems and any(p.startswith(f"{cid}:") for p in problems):
            continue
        if cid in seen:
            problems.append(f"{cid}: duplicate case ID")
        seen.add(cid)
        if not c["question"].strip():
            problems.append(f"{cid}: empty question")
        if c["case_type"] not in CASE_TYPES:
            problems.append(f"{cid}: invalid case_type '{c['case_type']}'")
        if c["retrieval_match"] not in {"any", "all"}:
            problems.append(f"{cid}: retrieval_match must be 'any' or 'all'")
        for f in ("relevant_sections", "misleading_sections"):
            for sid in c[f]:
                if sid not in section_ids:
                    problems.append(f"{cid}: {f} references unknown section '{sid}'")
        overlap = set(c["relevant_sections"]) & set(c["misleading_sections"])
        if overlap:
            problems.append(f"{cid}: sections {sorted(overlap)} are both relevant and misleading")
        if c["case_type"] == "false_premise" and not c["correction_facts"]:
            problems.append(f"{cid}: false_premise case needs correction_facts")
        if c["case_type"] != "false_premise" and c["correction_facts"]:
            problems.append(f"{cid}: correction_facts are only used for false_premise cases")
        for f in ("required_facts", "correction_facts", "forbidden_facts"):
            for group in c[f]:
                if not isinstance(group, list) or not group or not all(isinstance(v, str) and v.strip() for v in group):
                    problems.append(f"{cid}: each entry of {f} must be a non-empty list of strings")
        # Answerability labels must be consistent with the other labels.
        if c["expected_answerable"]:
            if not c["required_facts"]:
                problems.append(f"{cid}: answerable case needs at least one required fact")
            if not c["relevant_sections"]:
                problems.append(f"{cid}: answerable case needs relevant_sections")
            if c["case_type"] in {"unanswerable", "false_premise"}:
                problems.append(f"{cid}: case_type '{c['case_type']}' must have expected_answerable=false")
        else:
            if c["required_facts"]:
                problems.append(f"{cid}: unanswerable case must not list required facts")
            if c["case_type"] not in {"unanswerable", "false_premise"}:
                problems.append(f"{cid}: expected_answerable=false only allowed for unanswerable/false_premise")
        if c["case_type"] == "distractor" and not c["misleading_sections"]:
            problems.append(f"{cid}: distractor case must name the misleading section")
    return problems


def check_facts_grounded(cases: list[dict], sections_text: dict[str, str]) -> list[str]:
    """Every required fact must literally appear (in one variant) in a relevant section."""
    from .metrics import contains_fact

    problems = []
    for c in cases:
        corpus = " ".join(sections_text.get(s, "") for s in c.get("relevant_sections", []))
        for group in c.get("required_facts", []):
            if not contains_fact(corpus, group):
                problems.append(f"{c['id']}: required fact {group} not found in relevant sections {c['relevant_sections']}")
        for group in c.get("forbidden_facts", []):
            mis = " ".join(sections_text.get(s, "") for s in c.get("misleading_sections", []))
            if mis and not contains_fact(mis, group):
                problems.append(f"{c['id']}: forbidden fact {group} not found in misleading sections")
    return problems


def load_dataset(path: Path | str = DATASET_PATH, manual_path: Path | str = MANUAL_PATH,
                 strict: bool = True) -> Dataset:
    path, manual_path = Path(path), Path(manual_path)
    cases, problems = read_jsonl(path)
    sections = load_document(manual_path)
    problems += validate_cases(cases, {s.section_id for s in sections})
    if not problems:
        problems += check_facts_grounded(cases, {s.section_id: s.text for s in sections})
    if problems and strict:
        raise DatasetError(problems)
    raw = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    manual_raw = manual_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    version = "ds-" + sha256_text(raw + "\x00" + manual_raw, 10)
    return Dataset(cases=cases, version=version, path=str(path), manual_version=sha256_text(manual_raw, 10))
