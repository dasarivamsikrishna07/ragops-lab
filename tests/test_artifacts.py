"""Consistency checks between documentation/decks and the real run files.

These catch hand-typed numbers drifting away from the evidence. They read committed files only.
"""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "runs" / "demo"


def run(name):
    p = DEMO / f"{name}.json"
    if not p.exists():
        pytest.skip(f"{p.name} not generated yet")
    return json.loads(p.read_text(encoding="utf-8"))


def pct(v):
    return f"{v * 100:.1f}%"


def test_demo_runs_are_real_and_share_one_dataset():
    runs = [run(n) for n in ("A-baseline", "B-improved", "C-costcut")]
    assert {r["provenance"] for r in runs} <= {"live", "cache", "mixed"}
    assert len({r["dataset"]["version"] for r in runs}) == 1
    assert all(r["summary"]["errors"] == 0 for r in runs)


def test_reference_is_the_approved_b_run():
    ref = json.loads((ROOT / "runs" / "reference.json").read_text(encoding="utf-8"))
    assert ref["approval"]["source_run_id"] == run("B-improved")["run_id"]
    # NOTE: whether release/candidate.json may ship is decided by the release-gate CI job,
    # not by unit tests — otherwise a bad candidate shows up as "tests failed" instead of "gate failed".


def test_gate_decisions_match_the_story():
    from ragops.gate import evaluate_gate
    ref = json.loads((ROOT / "runs" / "reference.json").read_text(encoding="utf-8"))
    assert evaluate_gate(ref, run("B-improved"))["decision"] == "PASS"
    g = evaluate_gate(ref, run("C-costcut"))
    assert g["decision"] == "FAIL" and "distractor" in g["failed_rules"]
    assert evaluate_gate(ref, run("C-costcut-quota-exhausted"))["decision"] == "INCONCLUSIVE"


def test_cheat_sheet_numbers_match_run_files():
    text = (ROOT / "docs" / "CHEAT_SHEET.md").read_text(encoding="utf-8")
    rows = {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 4:
            rows[cells[0]] = cells[1:]
    s = {k: run(n)["summary"] for k, n in zip("ABC", ("A-baseline", "B-improved", "C-costcut"))}
    expected = {
        "Passed / 28": [str(s[k]["passed"]) for k in "ABC"],
        "Outdated-policy traps failed / 4": [str(s[k]["critical_failed"]) for k in "ABC"],
        "Correctness": [pct(s[k]["correctness"]) for k in "ABC"],
        "Abstention accuracy": [pct(s[k]["abstention_accuracy"]) for k in "ABC"],
        "Recall@k": [pct(s[k]["recall_at_k"]) for k in "ABC"],
        "Input tokens / case": [f"{s[k]['input_tokens_per_case']:.0f}" for k in "ABC"],
    }
    for label, values in expected.items():
        assert label in rows, label
        got = [re.sub(r"[^\d.%]", "", c) for c in rows[label]]
        assert got == values, (label, got, values)
    prec = [re.sub(r"[^\d.%]", "", c) for c in rows["Precision@k"]]
    assert prec == [pct(s[k]["precision_at_k"]) for k in "ABC"]


def test_slide_data_is_generated_from_demo_runs():
    data = json.loads((ROOT / "slides" / "data" / "results.json").read_text(encoding="utf-8"))
    for k, n in zip("ABC", ("A-baseline", "B-improved", "C-costcut")):
        assert data["runs"][k]["run_id"] == run(n)["run_id"]
    assert data["gates"]["C"]["decision"] == "FAIL"


def test_deck_script_covers_every_slide_with_a_90_minute_timeline():
    import sys
    sys.path.insert(0, str(ROOT / "presentation"))
    from deck_script import SCRIPT
    assert SCRIPT[0]["time"][0] == 0 and SCRIPT[-1]["time"][1] == 90
    for prev, cur in zip(SCRIPT, SCRIPT[1:]):
        assert cur["time"][0] == prev["time"][1], (prev["key"], cur["key"])  # no gaps, no overlaps
    assert all(s["say"].strip() for s in SCRIPT)


def test_itr_deck_has_notes_and_expected_slides():
    pptx = pytest.importorskip("pptx")
    path = ROOT / "presentation" / "RAGOps_Lab_ITR.pptx"
    if not path.exists():
        pytest.skip("deck not built")
    prs = pptx.Presentation(str(path))
    slides = list(prs.slides)
    assert len(slides) == 37
    for i, sl in enumerate(slides, 1):
        assert sl.has_notes_slide and len(sl.notes_slide.notes_text_frame.text) > 80, f"slide {i} notes"
    alltext = " ".join(sh.text_frame.text for sl in slides for sh in sl.shapes if sh.has_text_frame)
    a, b = run("A-baseline")["summary"], run("B-improved")["summary"]
    assert f"{a['passed']} → {b['passed']}" in alltext
    assert "was discontinued" in alltext and "RELEASE GATE: FAIL" in alltext


def test_itr_deck_titles_match_the_speaker_script():
    """The handbook/notes must name every slide exactly as it appears on screen."""
    pptx = pytest.importorskip("pptx")
    import sys
    sys.path.insert(0, str(ROOT / "presentation"))
    from build_itr_deck import ORDER
    from deck_script import BY_KEY
    path = ROOT / "presentation" / "RAGOps_Lab_ITR.pptx"
    if not path.exists():
        pytest.skip("deck not built")
    slides = list(pptx.Presentation(str(path)).slides)
    for key, sl in zip(ORDER, slides):
        if key in ("cover", "agenda", "qa", "hq"):
            continue
        shown = " ".join(sh.text_frame.text for sh in sl.shapes if sh.has_text_frame and sh.text_frame.text.strip())
        if key.startswith(("sec", "demo")):
            head = BY_KEY[key]["title"].split(" — ")[0]
            assert head.strip() in shown.replace("\v", " ").replace("\n", " "), (key, head)
        else:
            assert sl.shapes.title.text == BY_KEY[key]["title"], (key, sl.shapes.title.text)
