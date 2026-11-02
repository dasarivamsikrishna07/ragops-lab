import json
from collections import Counter

import pytest

from ragops.config import DATASET_PATH, MANUAL_PATH
from ragops.dataset import DatasetError, load_dataset, read_jsonl, validate_cases
from ragops.documents import load_document

SECTIONS = {s.section_id for s in load_document(MANUAL_PATH)}


def good_case(**over):
    c = {"id": "T1", "case_type": "direct", "question": "Q?", "expected_answerable": True,
         "required_facts": [["24 days"]], "correction_facts": [], "forbidden_facts": [], "relevant_sections": ["HR-02"],
         "retrieval_match": "any", "misleading_sections": [], "gate_critical": False,
         "expected_behavior": "x", "failure_mode": "y"}
    c.update(over)
    return c


def test_bundled_dataset_is_valid_and_balanced():
    ds = load_dataset()
    counts = Counter(c["case_type"] for c in ds.cases)
    assert len(ds.cases) == 28
    assert counts == {"direct": 8, "multi_section": 6, "unanswerable": 5, "false_premise": 5, "distractor": 4}
    assert ds.version.startswith("ds-")
    assert all(c["gate_critical"] for c in ds.cases if c["case_type"] == "distractor")


def test_labels_use_section_ids_not_chunk_ids():
    for c in load_dataset().cases:
        for sid in c["relevant_sections"] + c["misleading_sections"]:
            assert "#" not in sid and sid in SECTIONS


def test_valid_case_has_no_problems():
    assert validate_cases([good_case()], SECTIONS) == []


@pytest.mark.parametrize("mutate,expected", [
    (lambda c: c.pop("question"), "missing field 'question'"),
    (lambda c: c.update(question="   "), "empty question"),
    (lambda c: c.update(case_type="weird"), "invalid case_type"),
    (lambda c: c.update(expected_answerable="yes"), "should be bool"),
    (lambda c: c.update(relevant_sections=["HR-99"]), "unknown section 'HR-99'"),
    (lambda c: c.update(relevant_sections=["HR-02#2"]), "unknown section"),
    (lambda c: c.update(retrieval_match="some"), "retrieval_match"),
    (lambda c: c.update(required_facts=[]), "needs at least one required fact"),
    (lambda c: c.update(case_type="unanswerable"), "must have expected_answerable=false"),
    (lambda c: c.update(required_facts=[[]]), "non-empty list"),
])
def test_invalid_cases_are_reported(mutate, expected):
    c = good_case()
    mutate(c)
    problems = validate_cases([c], SECTIONS)
    assert any(expected in p for p in problems), problems


def test_duplicate_ids_reported():
    problems = validate_cases([good_case(), good_case()], SECTIONS)
    assert any("duplicate case ID" in p for p in problems)


def test_unanswerable_with_facts_reported():
    c = good_case(case_type="unanswerable", expected_answerable=False, relevant_sections=[])
    assert any("must not list required facts" in p for p in validate_cases([c], SECTIONS))


def test_malformed_jsonl_line_reported(tmp_path):
    p = tmp_path / "d.jsonl"
    p.write_text(json.dumps(good_case()) + "\n{not json\n[1,2]\n", encoding="utf-8")
    records, problems = read_jsonl(p)
    assert len(records) == 1
    assert any("malformed JSON" in x for x in problems) and any("not an object" in x for x in problems)


def test_ungrounded_fact_fails_strict_load(tmp_path):
    p = tmp_path / "d.jsonl"
    p.write_text(json.dumps(good_case(required_facts=[["99%"]])) + "\n", encoding="utf-8")
    with pytest.raises(DatasetError, match="not found in relevant sections"):
        load_dataset(p, MANUAL_PATH)


def test_version_changes_when_dataset_changes(tmp_path):
    p = tmp_path / "d.jsonl"
    p.write_text(DATASET_PATH.read_text(encoding="utf-8"), encoding="utf-8")
    v1 = load_dataset(p).version
    lines = p.read_text(encoding="utf-8").splitlines()
    p.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
    assert load_dataset(p).version != v1
