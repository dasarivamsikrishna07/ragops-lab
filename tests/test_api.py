"""Web API (app/server.py) — exercised in CACHED mode only, so no test ever calls Gemini.

Recorded real responses live in runs/cache; these tests replay them and check that the API
returns exactly what the committed run files say (no numbers invented by the server).
"""
import json
import time
from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from app import server  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "runs" / "demo"


@pytest.fixture
def client(tmp_path, monkeypatch):
    # Never write traces, run files, MLflow entries or a new reference into the real repo.
    traces = tmp_path / "traces.jsonl"
    monkeypatch.setattr(server, "append_trace", lambda rec: traces.write_text(json.dumps(rec), encoding="utf-8"))
    monkeypatch.setattr(server, "EVAL_OPTIONS", {"save": False, "log_mlflow": False})
    original_approve = server.approve_reference
    monkeypatch.setattr(server, "approve_reference", lambda run: original_approve(run, path=tmp_path / "reference.json"))
    monkeypatch.setenv("RAGOPS_MLFLOW", "0")
    return TestClient(server.app)


def demo(name):
    return json.loads((DEMO / f"{name}.json").read_text(encoding="utf-8"))


def test_meta_describes_configs_dataset_and_demo_questions(client):
    m = client.get("/api/meta").json()
    assert set(m["configs"]) == {"A", "B", "C", "D"}
    assert m["configs"]["D"]["retrieval_strategy"] == "hybrid_toc"
    assert m["configs"]["D"]["label"] == "D · Hybrid + STAIR"
    assert m["dataset"]["cases"] == 28
    assert m["dataset"]["version"] == demo("B-improved")["dataset"]["version"]
    assert [d["case_id"] for d in m["demo_questions"]] == ["F01", "X01", "X04", "M03", "M02", "F05", "U04"]
    assert m["reference"]["run_id"] == demo("B-improved")["run_id"]
    assert "FICTIONAL" in m["disclaimer"]


def test_manual_marks_legacy_sections(client):
    sections = client.get("/api/manual").json()
    legacy = {s["section_id"] for s in sections if s["legacy"]}
    assert legacy and all(s.startswith("APX") for s in legacy)
    assert any(s["section_id"] == "HR-01" for s in sections)


def test_ask_cached_replays_recorded_answers_for_the_cold_open(client):
    q = next(d["question"] for d in client.get("/api/meta").json()["demo_questions"] if d["case_id"] == "F01")
    r = client.post("/api/ask", json={"question": q, "configs": ["A", "B", "C"], "mode": "cached"}).json()
    recs = r["records"]
    assert all(recs[k]["llm"]["source"] == "cache" for k in "ABC")
    # A and C answer from the superseded 2025 policy; B declines — the Act 1 story.
    assert recs["A"]["answerable"] is True and any(c.startswith("APX") for c in recs["A"]["citations"])
    assert recs["C"]["answerable"] is True and any(c.startswith("APX") for c in recs["C"]["citations"])
    assert recs["B"]["answerable"] is False
    assert "user_message" not in recs["A"]


def test_ask_unknown_question_in_cached_mode_is_a_clean_error_not_a_crash(client):
    r = client.post("/api/ask", json={"question": "A question nobody has ever recorded 12345?", "configs": ["A"], "mode": "cached"})
    assert r.status_code == 200
    rec = r.json()["records"]["A"]
    assert rec["error"] is not None and rec["llm"] is None


def test_ask_rejects_bad_input(client):
    assert client.post("/api/ask", json={"question": "hi", "configs": ["Z"], "mode": "cached"}).status_code == 400
    assert client.post("/api/ask", json={"question": "hi", "configs": ["A"], "mode": "turbo"}).status_code == 400
    assert client.post("/api/ask", json={"question": "", "configs": ["A"], "mode": "cached"}).status_code == 422


def test_runs_list_includes_the_quota_hit_demo_run_and_marks_the_reference(client):
    runs = client.get("/api/runs").json()
    ids = {r["run_id"] for r in runs}
    assert demo("C-costcut-quota-exhausted")["run_id"] in ids
    refs = [r for r in runs if r["is_reference"]]
    assert len(refs) == 1 and refs[0]["run_id"] == demo("B-improved")["run_id"]
    assert all("cases" not in r for r in runs)  # list is a summary, not the full payload


def test_run_detail_matches_the_file(client):
    b = demo("B-improved")
    r = client.get(f"/api/runs/{b['run_id']}").json()
    assert r["summary"] == b["summary"] and len(r["cases"]) == 28
    assert client.get("/api/runs/does-not-exist").status_code == 404


@pytest.mark.parametrize("name,decision,code", [
    ("B-improved", "PASS", 0),
    ("C-costcut", "FAIL", 1),
    ("A-baseline", "FAIL", 1),
    ("C-costcut-quota-exhausted", "INCONCLUSIVE", 2),
    ("D-hybrid-stair", "FAIL", 1),  # correctness_drop only: M03 is an evaluator false negative
])
def test_gate_verdicts_match_the_cli(client, name, decision, code):
    if not (DEMO / f"{name}.json").exists():
        pytest.skip(f"runs/demo/{name}.json not generated yet")
    g = client.post("/api/gate", json={"candidate": demo(name)["run_id"]}).json()
    assert g["decision"] == decision and g["exit_code"] == code
    assert g["cli"].startswith("python -m ragops.gate --reference runs/reference.json --candidate ")


def test_compare_a_to_b_shows_fixed_cases(client):
    a, b = demo("A-baseline")["run_id"], demo("B-improved")["run_id"]
    c = client.get("/api/compare", params={"a": a, "b": b}).json()
    assert c["same_dataset"] is True
    assert any(f["change"] == "fixed" for f in c["case_flips"])


def test_cached_evaluation_job_reproduces_the_recorded_b_run(client):
    j = client.post("/api/evaluate", json={"config": "B", "judge": False, "mode": "cached"}).json()
    for _ in range(600):
        j = client.get(f"/api/jobs/{j['id']}").json()
        if j["status"] != "running":
            break
        time.sleep(0.1)
    assert j["status"] == "done", j
    assert j["done"] == j["total"] == 28
    assert j["summary"]["passed"] == demo("B-improved")["summary"]["passed"]
    assert j["summary"]["errors"] == 0


def test_approve_writes_only_to_the_patched_path(client, tmp_path):
    b = demo("B-improved")["run_id"]
    assert client.post("/api/approve", json={"candidate": b}).json() == {"approved": b}
    assert json.loads((tmp_path / "reference.json").read_text(encoding="utf-8"))["approval"]["source_run_id"] == b


def test_prompts_traces_quota(client):
    p = client.get("/api/prompts").json()
    assert [d["from"] + d["to"] for d in p["diffs"]] == ["AB", "BC"]
    assert any(line.startswith("+") for line in p["diffs"][0]["lines"])
    assert isinstance(client.get("/api/traces").json(), list)
    q = client.get("/api/quota").json()
    assert q["generator_model"] in {m["model"] for m in q["models"]}


def test_unknown_api_route_is_404_not_the_spa(client):
    assert client.get("/api/nope").status_code == 404


# ------------------------------------------------------------------ config D (Hybrid + STAIR-inspired ToC)
D_RUN = DEMO / "D-hybrid-stair.json"


def test_toc_endpoint_returns_the_tree_and_never_crashes(client):
    t = client.get("/api/toc").json()
    assert t["route"] is None and t["toc_hash"] and "not the STAIR model" in t["label"]
    chapters = t["chapters"]
    assert chapters and all({"id", "title", "superseded", "leaves"} <= set(c) for c in chapters)
    superseded = [c for c in chapters if c["superseded"]]
    assert superseded and all(l["id"].startswith("APX") for c in superseded for l in c["leaves"])
    leaf_ids = {l["id"] for c in chapters for l in c["leaves"]}
    assert leaf_ids == {s["section_id"] for s in client.get("/api/manual").json()}
    # An unrecorded question in cached mode: route is null with a clear note, not a 500.
    r = client.get("/api/toc", params={"question": "A question nobody has ever recorded 12345?"})
    assert r.status_code == 200
    body = r.json()
    assert body["route"] is None and "not recorded" in body["note"]


def test_toc_route_for_a_recorded_question_ranks_current_leaves_first(client):
    q = next(d["question"] for d in client.get("/api/meta").json()["demo_questions"] if d["case_id"] == "F01")
    t = client.get("/api/toc", params={"question": q}).json()
    if t["route"] is None:
        pytest.skip(f"ToC leaf/question embeddings not recorded yet: {t['note']}")
    route = t["route"]
    n_leaves = sum(len(c["leaves"]) for c in t["chapters"])
    assert len(route) == n_leaves and [r["rank"] for r in route] == list(range(1, n_leaves + 1))
    assert {"section_id", "title", "path", "chapter_id", "superseded", "score"} <= set(route[0])
    flags = [r["superseded"] for r in route]
    assert flags == sorted(flags)  # every current leaf before every superseded one


def test_retrieval_benchmark_endpoint(client, monkeypatch, tmp_path):
    path = server.BENCHMARK_PATH
    if path.exists():
        b = client.get("/api/retrieval-benchmark").json()
        assert b == json.loads(path.read_text(encoding="utf-8"))
        assert {"hybrid", "hybrid_toc"} <= set(b["results"])
        for s in b["strategies"]:
            assert set(map(str, b["ks"])) <= set(b["results"][s["key"]])
    monkeypatch.setattr(server, "BENCHMARK_PATH", tmp_path / "missing.json")
    assert client.get("/api/retrieval-benchmark").status_code == 404


def test_gate_and_compare_accept_the_d_run(client):
    if not D_RUN.exists():
        pytest.skip("runs/demo/D-hybrid-stair.json not generated yet")
    d = demo("D-hybrid-stair")
    assert d["run_id"] in {r["run_id"] for r in client.get("/api/runs").json()}
    g = client.post("/api/gate", json={"candidate": d["run_id"]}).json()
    assert g["decision"] in {"PASS", "FAIL", "INCONCLUSIVE"} and g["candidate_config"]
    c = client.get("/api/compare", params={"a": demo("B-improved")["run_id"], "b": d["run_id"]}).json()
    assert c["same_dataset"] is True


def test_ask_d_cached_shows_three_component_ranks(client):
    if not D_RUN.exists():
        pytest.skip("runs/demo/D-hybrid-stair.json not generated yet")
    q = next(d["question"] for d in client.get("/api/meta").json()["demo_questions"] if d["case_id"] == "F01")
    rec = client.post("/api/ask", json={"question": q, "configs": ["D"], "mode": "cached"}).json()["records"]["D"]
    assert rec["error"] is None and rec["llm"]["source"] == "cache"
    assert rec["retrieval"]["strategy"] == "hybrid_toc"
    for hit in rec["retrieved"]:
        assert {"bm25_rank", "embedding_rank", "toc_rank", "toc_path"} <= set(hit["components"])
