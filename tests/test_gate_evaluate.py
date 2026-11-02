import copy
import json

import pytest

from ragops import gate as gate_mod
from ragops.compare import compare_runs
from ragops.config import load_gate_rules, resolve_config
from ragops.dataset import load_dataset
from ragops.evaluate import approve_reference, run_evaluation
from ragops.gate import FAIL, INCONCLUSIVE, PASS, evaluate_gate

from .conftest import FakeLLM

RULES = load_gate_rules()


def make_run(run_id="r", dataset="ds-1", provenance="live", **summary):
    base = {"cases": 28, "errors": 0, "error_rate": 0.0, "passed": 26, "pass_rate": 0.93, "correctness": 0.9,
            "abstention_accuracy": 0.95, "recall_at_k": 0.95, "precision_at_k": 0.5, "mrr": 0.9,
            "critical_cases": 1, "critical_failed": 0}
    base.update(summary)
    crit_pass = base["critical_failed"] == 0
    cases = [{"case_id": "X01", "case_type": "distractor", "gate_critical": True, "passed": crit_pass,
              "correct": crit_pass, "abstention_correct": True, "errored": False,
              "failure_reason": None if crit_pass else "Used a superseded 2025 value '20%'",
              "retrieval": {"recall_at_k": 1.0}},
             {"case_id": "U01", "case_type": "unanswerable", "gate_critical": False, "passed": True,
              "correct": None, "abstention_correct": True, "errored": False, "retrieval": {"recall_at_k": None}}]
    return {"run_id": run_id, "provenance": provenance, "dataset": {"version": dataset},
            "config": {"label": run_id}, "summary": base, "cases": cases}


def test_pass_when_all_rules_hold():
    g = evaluate_gate(make_run("ref"), make_run("cand"), RULES)
    assert g["decision"] == PASS and g["exit_code"] == 0
    assert {r["status"] for r in g["rules"]} == {PASS}


def test_fail_on_low_abstention():
    g = evaluate_gate(make_run("ref"), make_run("cand", abstention_accuracy=0.8), RULES)
    assert g["decision"] == FAIL and "abstention" in g["failed_rules"]


def test_fail_on_distractor_even_if_averages_look_fine():
    g = evaluate_gate(make_run("ref"), make_run("cand", critical_failed=1), RULES)
    assert g["decision"] == FAIL and g["failed_rules"] == ["distractor"]
    rule = next(r for r in g["rules"] if r["id"] == "distractor")
    assert rule["cases"] == ["X01"] and "superseded 2025" in rule["explanation"]


def test_fail_on_correctness_drop_in_percentage_points():
    g = evaluate_gate(make_run("ref", correctness=0.90), make_run("cand", correctness=0.84), RULES)
    rule = next(r for r in g["rules"] if r["id"] == "correctness_drop")
    assert rule["status"] == FAIL and rule["observed"]["drop_pp"] == pytest.approx(6.0)
    # a 5.0 pp drop is exactly on the limit and passes
    g2 = evaluate_gate(make_run("ref", correctness=0.90), make_run("cand", correctness=0.85), RULES)
    assert next(r for r in g2["rules"] if r["id"] == "correctness_drop")["status"] == PASS


def test_fail_on_recall_drop_and_error_rate():
    g = evaluate_gate(make_run("ref"), make_run("cand", recall_at_k=0.80, error_rate=0.07, errors=2), RULES)
    assert g["decision"] == FAIL and {"recall_at_k_drop", "error_rate"} <= set(g["failed_rules"])


def test_inconclusive_on_dataset_mismatch():
    g = evaluate_gate(make_run("ref", dataset="ds-1"), make_run("cand", dataset="ds-2"), RULES)
    assert g["decision"] == INCONCLUSIVE and g["exit_code"] == 2
    assert any("Dataset versions differ" in r for r in g["reasons"])


def test_hard_failure_still_reported_when_comparison_inconclusive():
    g = evaluate_gate(make_run("ref", dataset="ds-1"), make_run("cand", dataset="ds-2", critical_failed=1), RULES)
    assert g["decision"] == FAIL and "distractor" in g["failed_rules"]


def test_inconclusive_without_reference():
    g = evaluate_gate(None, make_run("cand"), RULES)
    assert g["decision"] == INCONCLUSIVE and any("No approved reference" in r for r in g["reasons"])


def test_inconclusive_when_too_many_errors():
    g = evaluate_gate(make_run("ref"), make_run("cand", error_rate=0.5, errors=14), RULES)
    assert g["decision"] == INCONCLUSIVE
    assert all(r["status"] == "not_evaluated" for r in g["rules"])


def test_inconclusive_when_required_metric_missing():
    g = evaluate_gate(make_run("ref"), make_run("cand", recall_at_k=None), RULES)
    assert g["decision"] == INCONCLUSIVE


def test_inconclusive_when_no_candidate():
    assert evaluate_gate(make_run("ref"), None, RULES)["decision"] == INCONCLUSIVE


def _write(tmp_path, name, run):
    p = tmp_path / name
    p.write_text(json.dumps(run), encoding="utf-8")
    return str(p)


@pytest.mark.parametrize("cand,code", [({}, 0), ({"critical_failed": 1}, 1), ({"error_rate": 0.9, "errors": 25}, 2)])
def test_cli_exit_codes(tmp_path, cand, code, capsys):
    ref = _write(tmp_path, "ref.json", make_run("ref"))
    c = _write(tmp_path, "cand.json", make_run("cand", **cand))
    out_json = tmp_path / "g.json"
    assert gate_mod.main(["--reference", ref, "--candidate", c, "--json-out", str(out_json)]) == code
    assert json.loads(out_json.read_text(encoding="utf-8"))["exit_code"] == code
    assert "RELEASE GATE" in capsys.readouterr().out


def test_cli_missing_reference_file_is_inconclusive(tmp_path):
    c = _write(tmp_path, "cand.json", make_run("cand"))
    assert gate_mod.main(["--reference", str(tmp_path / "nope.json"), "--candidate", c]) == 2


def test_cli_writes_github_step_summary(tmp_path, monkeypatch):
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    ref = _write(tmp_path, "ref.json", make_run("ref"))
    c = _write(tmp_path, "cand.json", make_run("cand", critical_failed=1))
    gate_mod.main(["--reference", ref, "--candidate", c])
    assert "Release gate: FAIL" in summary.read_text(encoding="utf-8")


# ---------------------------------------------------------------- evaluation engine (fake model)
def _fake_llm_answering_everything():
    return FakeLLM(script={"days of annual leave": {"answerable": True, "answer": "You get 18 days.", "citations": ["APX-1"]}},
                   default={"answerable": True, "answer": "Here is an answer.", "citations": []})


def test_run_evaluation_produces_complete_run(tmp_path, monkeypatch, make_backends):
    monkeypatch.setattr("ragops.evaluate.RUNS_DIR", tmp_path)
    run = run_evaluation(resolve_config("A"), load_dataset(), make_backends(llm=_fake_llm_answering_everything()),
                         judge=False, workers=2)
    assert run["schema"] == "ragops-run/1" and run["provenance"] == "live"
    assert len(run["cases"]) == 28 and run["dataset"]["version"].startswith("ds-")
    s = run["summary"]
    assert s["abstention_accuracy"] < 1.0           # it never abstains, so unanswerable cases fail
    assert s["critical_failed"] >= 1                 # X01 answered with the superseded 2025 value
    x01 = next(c for c in run["cases"] if c["case_id"] == "X01")
    assert x01["legacy_contamination"] == [["18 days", "18 annual", "eighteen days"]]
    assert (tmp_path / f"{run['run_id']}.json").exists()
    assert set(run["per_category"]) == {"direct", "multi_section", "unanswerable", "false_premise", "distractor"}


def test_evaluation_with_api_failures_is_inconclusive_at_the_gate(tmp_path, monkeypatch, make_backends):
    from ragops.llm import LLMError

    monkeypatch.setattr("ragops.evaluate.RUNS_DIR", tmp_path)
    run = run_evaluation(resolve_config("A"), load_dataset(),
                         make_backends(llm=FakeLLM(default=LLMError("quota", "exhausted"))), judge=False)
    assert run["summary"]["error_rate"] == 1.0 and run["provenance"] == "none"
    assert evaluate_gate(make_run("ref"), run, RULES)["decision"] == INCONCLUSIVE
    with pytest.raises(ValueError):
        approve_reference(run, path=tmp_path / "reference.json")


def test_compare_runs_reports_flips_and_config_diff():
    a = {"run_id": "a", "provenance": "live", "dataset": {"version": "ds-1"},
         "config": {"label": "A", "top_k": 5, "prompt_version": "v2"},
         "models": {"generator": {"model": "g"}, "judge": {"model": "j"}},
         "summary": {"correctness": 0.9, "error_rate": 0.0},
         "cases": [{"case_id": "X01", "passed": True}, {"case_id": "U01", "passed": False}]}
    b = copy.deepcopy(a)
    b.update(run_id="b", config={"label": "C", "top_k": 1, "prompt_version": "v3"},
             summary={"correctness": 0.7, "error_rate": 0.0},
             cases=[{"case_id": "X01", "case_type": "distractor", "passed": False, "failure_reason": "legacy"},
                    {"case_id": "U01", "case_type": "unanswerable", "passed": True}])
    cmp = compare_runs(a, b)
    assert {d["key"] for d in cmp["config_diff"]} == {"top_k", "prompt_version"}
    assert {(f["case_id"], f["change"]) for f in cmp["case_flips"]} == {("X01", "regressed"), ("U01", "fixed")}
    corr = next(r for r in cmp["metrics"] if r["metric"] == "correctness")
    assert corr["verdict"] == "worse" and cmp["same_dataset"]


def test_config_loading_and_validation(tmp_path):
    a, b, c = (resolve_config(x) for x in "ABC")
    assert (a.retrieval.strategy, a.retrieval.top_k, a.generation.prompt_version) == ("tfidf", 3, "v1")
    assert (b.retrieval.strategy, b.retrieval.top_k, b.generation.prompt_version) == ("hybrid", 5, "v2")
    assert (c.retrieval.strategy, c.retrieval.top_k, c.generation.prompt_version) == ("hybrid", 1, "v3")
    # C differs from B ONLY in top_k and prompt
    assert (b.retrieval.chunk_size, b.retrieval.chunk_overlap) == (c.retrieval.chunk_size, c.retrieval.chunk_overlap)
    assert len({a.generation.prompt_hash, b.generation.prompt_hash, c.generation.prompt_hash}) == 3
    bad = tmp_path / "bad.yaml"
    bad.write_text("name: x\nretrieval: {strategy: magic, chunk_size: 10, chunk_overlap: 0, top_k: 1}\n"
                   "generation: {prompt_file: prompts/prompt_v1.txt, prompt_version: v1}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Unknown retrieval strategy"):
        resolve_config(str(bad))
