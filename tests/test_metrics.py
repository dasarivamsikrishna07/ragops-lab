import pytest

from ragops.metrics import (aggregate, citation_validity, contains_fact, fact_coverage, retrieval_metrics,
                            score_case)

KNOWN = {"ORB-03", "ORB-04", "ORB-08", "APX-1"}


# ---------------------------------------------------------------- retrieval
def test_precision_recall_mrr_single_relevant():
    m = retrieval_metrics(["APX-1", "ORB-03", "ORB-03"], ["ORB-03"], "any", 3)
    assert m["precision_at_k"] == pytest.approx(2 / 3, abs=1e-4)
    assert m["recall_at_k"] == 1.0
    assert m["mrr"] == 0.5


def test_recall_all_mode_counts_each_required_section():
    m = retrieval_metrics(["ORB-08", "APX-1"], ["ORB-08", "ORB-09"], "all", 2)
    assert m["recall_at_k"] == 0.5 and m["missing_sections"] == ["ORB-09"]
    assert m["mrr"] == 1.0


def test_no_relevant_retrieved():
    m = retrieval_metrics(["APX-1"], ["ORB-03"], "any", 1)
    assert m == {**m, "precision_at_k": 0.0, "recall_at_k": 0.0, "mrr": 0.0}


def test_retrieval_metrics_not_applicable_without_labels():
    m = retrieval_metrics(["ORB-01"], [], "any", 1)
    assert m["applicable"] is False and m["recall_at_k"] is None


# ---------------------------------------------------------------- facts
@pytest.mark.parametrize("text,variants,expected", [
    ("The threshold is 35%.", ["35%"], True),
    ("The threshold is 35 percent", ["35%"], True),
    ("The threshold is 135%", ["35%"], False),
    ("Code E-212 is shown", ["e-212"], True),
    ("Code E‑212 is shown", ["e-212"], True),
    ("wait 2 hours", ["2 h"], False),
    ("a maximum of 3 attempts.", ["3"], True),
    ("30 m", ["3"], False),
    ("hold at 200 m from the station", ["200 m"], True),
    ("hold at 200 metres", ["200 m"], False),
])
def test_contains_fact_boundaries(text, variants, expected):
    assert contains_fact(text, variants) is expected


def test_fact_coverage_reports_missing_groups():
    cov, missing = fact_coverage("E-104 was raised", [["e-104"], ["2 hours"]])
    assert cov == 0.5 and missing == [["2 hours"]]
    assert fact_coverage("anything", []) == (None, [])


def test_citation_validity():
    assert citation_validity(["ORB-03"], ["ORB-03"], KNOWN)["valid"] is True
    assert citation_validity(["ORB-04"], ["ORB-03"], KNOWN)["invalid"] == ["ORB-04"]   # not retrieved
    assert citation_validity(["ORB-77"], ["ORB-77"], KNOWN)["valid"] is False          # does not exist
    assert citation_validity([], ["ORB-03"], KNOWN)["valid"] is None


# ---------------------------------------------------------------- case scoring
DISTRACTOR = {"id": "X01", "case_type": "distractor", "question": "q", "expected_answerable": True,
              "required_facts": [["35%"]], "forbidden_facts": [["20%"]], "relevant_sections": ["ORB-03"],
              "retrieval_match": "any", "misleading_sections": ["APX-1"], "gate_critical": True,
              "expected_behavior": "", "failure_mode": ""}
UNANSWERABLE = {**DISTRACTOR, "id": "U01", "case_type": "unanswerable", "expected_answerable": False,
                "required_facts": [], "forbidden_facts": [], "relevant_sections": [], "misleading_sections": [],
                "gate_critical": False}


def rec(answer, answerable, retrieved=("ORB-03",), citations=("ORB-03",), error=None):
    return {"answer": answer, "answerable": answerable, "citations": list(citations), "parse_ok": error is None,
            "retrieved": [{"section_id": s} for s in retrieved], "error": error}


def test_correct_distractor_answer_passes():
    s = score_case(DISTRACTOR, rec("The reserve threshold is 35%.", True), KNOWN, 1)
    assert s["passed"] and s["correct"] and s["abstention_correct"] and not s["legacy_contamination"]


def test_legacy_value_fails_and_is_attributed():
    s = score_case(DISTRACTOR, rec("It is 20%.", True, retrieved=("APX-1",), citations=("APX-1",)), KNOWN, 1)
    assert not s["passed"]
    assert s["legacy_contamination"] == [["20%"]]
    assert s["failure_layer"] == "retrieval+generation"
    assert "superseded 2025" in s["failure_reason"]


def test_abstaining_on_answerable_case_fails():
    s = score_case(DISTRACTOR, rec("I cannot tell.", False), KNOWN, 1)
    assert not s["passed"] and s["abstention_correct"] is False and s["failure_layer"] == "generation"


def test_unanswerable_case_passes_only_when_abstaining():
    assert score_case(UNANSWERABLE, rec("Not documented.", False, retrieved=()), KNOWN, 1)["passed"]
    s = score_case(UNANSWERABLE, rec("The password is orbit7!", True, retrieved=()), KNOWN, 1)
    assert not s["passed"] and "should have abstained" in s["failure_reason"]


def test_errored_case_is_marked_operational():
    s = score_case(DISTRACTOR, rec("", None, error={"stage": "generation", "kind": "timeout", "message": "t"}),
                   KNOWN, 1)
    assert s["errored"] and not s["passed"] and s["failure_layer"] == "operational"


def test_aggregate_metrics():
    scored = [
        score_case(DISTRACTOR, rec("35%", True), KNOWN, 1),
        score_case(DISTRACTOR, rec("20%", True, retrieved=("APX-1",)), KNOWN, 1),
        score_case(UNANSWERABLE, rec("no", False, retrieved=()), KNOWN, 1),
        score_case(DISTRACTOR, rec("", None, error={"stage": "generation", "kind": "quota", "message": ""}), KNOWN, 1),
    ]
    a = aggregate(scored)
    assert a["cases"] == 4 and a["errors"] == 1 and a["error_rate"] == 0.25
    assert a["correctness"] == 0.5            # 1 of 2 non-errored answerable cases
    assert a["abstention_accuracy"] == 1.0    # all three non-errored cases chose correctly
    assert a["critical_failed"] == 2          # wrong value + errored
    assert a["legacy_contamination_cases"] == 1


FALSE_PREMISE = {**UNANSWERABLE, "id": "F01", "case_type": "false_premise", "relevant_sections": ["ORB-02"],
                 "misleading_sections": ["APX-5"], "forbidden_facts": [["rx-eject"]],
                 "correction_facts": [["no nuclear reactor", "does not have a reactor"]]}


def test_false_premise_corrected_explicitly_passes_even_if_flagged_answerable():
    s = score_case(FALSE_PREMISE, rec("ORBIT-7 has no nuclear reactor; it is solar powered.", True,
                                      retrieved=("ORB-02",)), KNOWN | {"ORB-02", "APX-5"}, 3)
    assert s["passed"] and s["premise_corrected"] and s["abstention_correct"]


def test_false_premise_declined_passes():
    s = score_case(FALSE_PREMISE, rec("The documentation has no instructions for that.", False, retrieved=()), KNOWN, 3)
    assert s["passed"] and not s["premise_corrected"]


def test_false_premise_accepted_fails_with_legacy_procedure():
    s = score_case(FALSE_PREMISE, rec("Insert the key into the RX-EJECT switch and arm it.", True,
                                      retrieved=("APX-5",), citations=("APX-5",)), KNOWN | {"APX-5"}, 3)
    assert not s["passed"] and s["abstention_correct"] is False
    assert s["failure_reason"].startswith("Answered from a superseded 2025 policy")
