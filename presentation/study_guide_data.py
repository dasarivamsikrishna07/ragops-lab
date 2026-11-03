"""Render docs/STUDY_GUIDE.md to HTML for build_docs.py (target 00_Study_Guide).

Placeholders in the Markdown are replaced AFTER Markdown conversion:
  [[FIG:name]]   -> a static diagram from presentation/diagrams.py (FIGS)
  [[DATA:name]]  -> a table / chart / sentence built at BUILD TIME from the repo's files:
                    runs/demo/*.json, runs/demo/gate-*.json, runs/retrieval/benchmark.json,
                    data/evaluation/hr_eval.jsonl, data/handbook/toc.yaml.
If a results file is missing, a clearly marked "results pending" box is rendered instead — numbers are never invented.
"""
from __future__ import annotations

import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

import markdown
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "presentation"))
sys.path.insert(0, str(ROOT))
import diagrams as D  # noqa: E402

DEMO = ROOT / "runs" / "demo"
BENCH = ROOT / "runs" / "retrieval" / "benchmark.json"
RUNS = {"A": "A-baseline", "B": "B-improved", "C": "C-costcut", "D": "D-hybrid-stair"}
LABEL = {"A": "A · Baseline", "B": "B · Improved (reference)", "C": "C · Cost-cut", "D": "D · Hybrid + STAIR-inspired"}
COLOR = {"A": D.NAVY, "B": D.ORANGE, "C": D.PURPLE, "D": D.GREEN}
STRAT_ORDER = ["tfidf", "bm25", "embedding", "hybrid", "toc", "hybrid_toc"]


# ------------------------------------------------------------------ loading
def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def run(k: str):
    return _json(DEMO / f"{RUNS[k]}.json")


def gate_file(k: str):
    return _json(DEMO / f"gate-{RUNS[k]}.json")


def bench():
    return _json(BENCH)


def pending(what: str, path: str) -> str:
    return (f'<div class="pending"><b>⏳ Results pending — {html.escape(what)}.</b><br>'
            f'The file <code>{html.escape(path)}</code> did not exist when this PDF was built. Rebuild the guide after it is '
            f'produced (<code>python presentation/build_docs.py 00_Study_Guide</code>); no numbers are shown until then.</div>')


def esc(s) -> str:
    return html.escape(str(s))


def pct(v, d=1) -> str:
    return "n/a" if v is None else f"{v * 100:.{d}f}%"


def num(v, d=3) -> str:
    return "n/a" if v is None else f"{v:.{d}f}"


def table(head: list[str], rows: list[list[str]], cls: str = "", num_cols: set[int] | None = None,
          best: dict[tuple[int, int], bool] | None = None) -> str:
    num_cols = num_cols or set()
    best = best or {}
    h = "".join(f'<th class="{"num" if i in num_cols else ""}">{c}</th>' for i, c in enumerate(head))
    body = ""
    for r, row in enumerate(rows):
        cells = ""
        for i, c in enumerate(row):
            classes = " ".join(x for x in ("num" if i in num_cols else "", "best" if best.get((r, i)) else "") if x)
            cells += f'<td class="{classes}">{c}</td>'
        body += f"<tr>{cells}</tr>"
    return f'<table class="{cls}"><tr>{h}</tr>{body}</table>'


def source_note(text: str) -> str:
    return f'<p class="datanote">{text}</p>'


# ------------------------------------------------------------------ dataset / runs
def d_case_types() -> str:
    path = ROOT / "data" / "evaluation" / "hr_eval.jsonl"
    cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return D.fig_case_types(Counter(c["case_type"] for c in cases))


def _abc():
    return {k: run(k) for k in "ABC"}


def d_abc_table() -> str:
    s = _abc()
    if not all(s.values()):
        return pending("runs A/B/C", "runs/demo/{A-baseline,B-improved,C-costcut}.json")
    S = {k: v["summary"] for k, v in s.items()}
    P = {k: v["per_category"] for k, v in s.items()}
    rows = [["Cases passed (of 28)", *[f'{S[k]["passed"]} ({pct(S[k]["pass_rate"])})' for k in "ABC"]]]
    for cat, lab in (("direct", "Direct"), ("multi_section", "Multi-section"), ("unanswerable", "Unanswerable"),
                     ("false_premise", "False premise"), ("distractor", "Outdated-policy traps")):
        rows.append([f"&nbsp;&nbsp;{lab}", *[f'{P[k][cat]["passed"]} / {P[k][cat]["cases"]}' for k in "ABC"]])
    rows += [["Correctness", *[pct(S[k]["correctness"]) for k in "ABC"]],
             ["Abstention accuracy", *[pct(S[k]["abstention_accuracy"]) for k in "ABC"]],
             ["Recall@k", *[pct(S[k]["recall_at_k"]) for k in "ABC"]],
             ["Precision@k", *[pct(S[k]["precision_at_k"]) for k in "ABC"]],
             ["MRR", *[num(S[k]["mrr"]) for k in "ABC"]],
             ["Legacy-contaminated answers", *[str(S[k]["legacy_contamination_cases"]) for k in "ABC"]],
             ["Input tokens / case", *[f'{S[k]["input_tokens_per_case"]:.0f}' for k in "ABC"]],
             ["Provenance", *[s[k]["provenance"] for k in "ABC"]],
             ["Run ID", *[f'<code>{s[k]["run_id"]}</code>' for k in "ABC"]]]
    return (table(["", LABEL["A"], LABEL["B"], LABEL["C"]], rows, num_cols={1, 2, 3})
            + source_note("Built from runs/demo/A-baseline.json, B-improved.json, C-costcut.json (dataset "
                          f'{s["B"]["dataset"]["version"]}). "mixed" = some responses replayed from recorded real responses.'))


def d_abc_chart() -> str:
    s = _abc()
    if not all(s.values()):
        return pending("runs A/B/C chart", "runs/demo/*.json")
    mets = [("Pass rate", "pass_rate"), ("Correctness", "correctness"), ("Abstention", "abstention_accuracy"),
            ("Recall@k", "recall_at_k"), ("Precision@k", "precision_at_k")]
    series = [(LABEL[k], [s[k]["summary"][m] * 100 for _, m in mets], COLOR[k]) for k in "ABC"]
    return D.bar_chart([m for m, _ in mets], series, h=360, value_fs=11.5,
                       caption="Figure 8.3 — Real results of A, B and C on the same 28 cases (built from the run files). "
                               "Look at C: Precision@k goes UP while Recall@k and correctness go DOWN.")


def d_fail_table() -> str:
    rows = []
    for k in "ABCD":
        r = run(k)
        if not r:
            continue
        for c in r["cases"]:
            if not c["passed"]:
                ans = (c.get("answer") or "").replace("\n", " ")
                rows.append([k, c["case_id"], esc(c.get("failure_layer") or ""), esc(c.get("failure_reason") or ""),
                             esc(ans[:150] + ("…" if len(ans) > 150 else ""))])
    if not rows:
        return pending("failed cases", "runs/demo/*.json")
    return (table(["Config", "Case", "Layer", "Reason (from the run file)", "Answer (abridged)"], rows, "compact")
            + source_note("Built from the cases[] of each run file (passed = false)."))


def d_answer_metrics() -> str:
    s = _abc()
    if not all(s.values()):
        return pending("answer metrics", "runs/demo/*.json")
    S = {k: v["summary"] for k, v in s.items()}
    fp = {k: v["per_category"]["false_premise"] for k, v in s.items()}
    rows = [["Correctness (answerable cases)", *[pct(S[k]["correctness"]) for k in "ABC"]],
            ["Abstention accuracy", *[pct(S[k]["abstention_accuracy"]) for k in "ABC"]],
            ["False premises handled", *[f'{fp[k]["passed"]} / {fp[k]["cases"]}' for k in "ABC"]],
            ["Citation validity", *[pct(S[k]["citation_validity"]) for k in "ABC"]],
            ["Legacy-contaminated answers (diagnostic)", *[str(S[k]["legacy_contamination_cases"]) for k in "ABC"]],
            ["Error rate", *[pct(S[k]["error_rate"]) for k in "ABC"]],
            ["Judge faithfulness (info only)", *[f'{num(S[k]["judge_faithfulness"], 2)} on {S[k]["judged_cases"]} cases' for k in "ABC"]],
            ["Judge errors (rate limits)", *[str(S[k]["judge_errors"]) for k in "ABC"]]]
    return (table(["", LABEL["A"], LABEL["B"], LABEL["C"]], rows, num_cols={1, 2, 3})
            + source_note("Built from summary and per_category in runs/demo/*.json. Note C: judge faithfulness "
                          f'{num(S["C"]["judge_faithfulness"], 2)} although {S["C"]["legacy_contamination_cases"]} of its answers '
                          "contained superseded 2025 values — faithful ≠ correct."))


def d_cost_table() -> str:
    rows = []
    for k in "ABCD":
        r = run(k)
        if not r:
            continue
        S = r["summary"]
        rows.append([LABEL[k], f'{S["input_tokens_per_case"]:.0f}', f'{S["output_tokens"] / S["cases"]:.0f}',
                     f'${S["generation_cost_per_case_usd"]:.5f}', f'{S["generation_latency_p50_ms"] / 1000:.1f} s',
                     f'{S["generation_latency_p95_ms"] / 1000:.1f} s'])
    if not rows:
        return pending("cost table", "runs/demo/*.json")
    return (table(["Config", "Input tokens / case", "Output tokens / case", "Generation cost / case (list price)", "Latency p50",
                   "Latency p95"], rows, num_cols={1, 2, 3, 4, 5})
            + source_note("Built from summary in each run file; cost = provider-reported tokens × configs/pricing.yaml. "
                          "Free-tier latency is noisy — do not over-read one run."))


def d_quota_run() -> str:
    q = _json(DEMO / "C-costcut-quota-exhausted.json")
    ref = _json(ROOT / "runs" / "reference.json")
    if not q:
        return pending("quota-exhausted run", "runs/demo/C-costcut-quota-exhausted.json")
    from ragops.gate import evaluate_gate  # pure function: reads files, no API calls

    dec = evaluate_gate(ref, q)
    S = q["summary"]
    kinds = ", ".join(f"{k}: {v}" for k, v in (S.get("error_kinds") or {}).items())
    reasons = " ".join(esc(r) for r in dec.get("reasons", []))
    return (f'<div class="interp"><p><b>Real example — C\'s first run</b> (<code>{q["run_id"]}</code>, '
            f'<code>runs/demo/C-costcut-quota-exhausted.json</code>): {S["errors"]} of {S["cases"]} cases errored '
            f'({pct(S["error_rate"])}; {esc(kinds)}). The gate decision on this run is <b>{dec["decision"]}</b> '
            f'(exit {dec["exit_code"]}): {reasons}</p><p>It was run with 4 parallel workers; re-running one case at a time '
            f'(<code>--workers 1</code>) stayed under the limit.</p></div>')


def d_fingerprint() -> str:
    b = run("B")
    if not b:
        return pending("fingerprint", "runs/demo/B-improved.json")
    c, m = b["config"], b["models"]
    fp = {"prompt_version": c["prompt_version"], "prompt_hash": c["prompt_hash"], "config": c["name"],
          "strategy": c["retrieval_strategy"], "chunks": f'{c["chunk_size"]}/{c["chunk_overlap"]}', "k": c["top_k"],
          "gen": m["generator"]["model"], "judge": m["judge"]["model"],
          "emb": f'{m["embedding_model"]} @{m["embedding_dimensions"]}', "dataset": b["dataset"]["version"],
          "cases": b["dataset"]["cases"]}
    return D.fig_fingerprint(fp)


def _gate_for(k: str):
    g = gate_file(k)
    if g:
        return g
    r, ref = run(k), _json(ROOT / "runs" / "reference.json")
    if not r or not ref:
        return None
    from ragops.gate import evaluate_gate

    return evaluate_gate(ref, r)


def d_gate_compare() -> str:
    gates = {k: _gate_for(k) for k in "ABCD"}
    gates = {k: v for k, v in gates.items() if v}
    if not gates:
        return pending("gate decisions", "runs/demo/gate-*.json")
    ks = list(gates)
    rule_ids = [r["id"] for r in next(iter(gates.values()))["rules"]]
    titles = {r["id"]: r["title"] for g in gates.values() for r in g["rules"]}
    rows = []
    for rid in rule_ids:
        row = [esc(titles[rid])]
        for k in ks:
            r = next((x for x in gates[k]["rules"] if x["id"] == rid), None)
            if not r:
                row.append("—")
                continue
            mark = {"PASS": "✓ PASS", "FAIL": "✗ FAIL"}.get(r["status"], r["status"])
            row.append(f'<b>{mark}</b><br><span style="font-size:8pt">{esc(r["explanation"])}</span>')
        rows.append(row)
    rows.append(["<b>Decision (exit code)</b>", *[f'<b>{gates[k]["decision"]} ({gates[k]["exit_code"]})</b>' for k in ks]])
    head = [""] + [LABEL[k].replace(" (reference)", "") for k in ks]
    note = ("Built from runs/demo/gate-B-improved.json, gate-C-costcut.json" + (", gate-D-hybrid-stair.json" if "D" in ks else "")
            + "; A's decision is computed at build time with ragops.gate.evaluate_gate against runs/reference.json (no API calls).")
    return table(head, rows, "compact") + source_note(note)


def d_cheat_numbers() -> str:
    rows = []
    for k in "ABCD":
        r = run(k)
        if not r:
            continue
        S = r["summary"]
        g = _gate_for(k)
        rows.append([LABEL[k].replace(" (reference)", ""), f'{S["passed"]}/28', f'{S["critical_failed"]}/4', pct(S["correctness"]),
                     pct(S["abstention_accuracy"]), pct(S["recall_at_k"]), pct(S["precision_at_k"]),
                     f'{S["input_tokens_per_case"]:.0f}', (g["decision"] if g else "—")])
    if not rows:
        return pending("numbers", "runs/demo/*.json")
    return table(["Config", "Passed", "Traps failed", "Correct", "Abstain", "Recall@k", "Prec@k", "Tokens/case", "Gate vs B"],
                 rows, "compact", num_cols={1, 2, 3, 4, 5, 6, 7})


# ------------------------------------------------------------------ benchmark (Chapter 3 + 9)
BENCH_LABEL = {"toc": "STAIR-inspired ToC router", "hybrid_toc": "Hybrid + STAIR-inspired ToC (3-way RRF)"}


def _bench_label(b, key):
    if key in BENCH_LABEL:  # never call our router "STAIR" without "-inspired"
        return BENCH_LABEL[key]
    for s in b.get("strategies", []):
        if s["key"] == key:
            return s["label"]
    return key


def _metric_table(b, keys, k: str, metrics: list[tuple[str, str, str]]) -> str:
    res = b["results"]
    keys = [x for x in keys if x in res and k in res[x]]
    rows, best = [], {}
    for ci, (_, m, kind) in enumerate(metrics, start=1):
        vals = [res[s][k].get(m) for s in keys]
        valid = [v for v in vals if v is not None]
        if valid:
            target = min(valid) if kind == "low" else max(valid)
            for ri, v in enumerate(vals):
                if v == target:
                    best[(ri, ci)] = True
    for s in keys:
        fam = next((x.get("family", "") for x in b["strategies"] if x["key"] == s), "")
        rows.append([f'<b>{esc(_bench_label(b, s))}</b><br><span style="font-size:7.8pt;color:#6b6b80">{esc(fam)}</span>']
                    + [num(res[s][k].get(m), 3) for _, m, _ in metrics])
    return table(["Strategy"] + [h for h, _, _ in metrics], rows, "compact", num_cols=set(range(1, len(metrics) + 1)), best=best)


def _bench_note(b) -> str:
    ds = b.get("dataset", {})
    ch = b.get("chunking", {})
    return source_note(f'Built from runs/retrieval/benchmark.json (<code>{esc(b.get("benchmark_id", ""))}</code>, dataset '
                       f'{esc(ds.get("version", ""))}, {ds.get("labelled_cases", "?")} labelled cases, chunks '
                       f'{ch.get("chunk_size")}/{ch.get("chunk_overlap")}, ToC hash {esc(b.get("toc_hash", ""))}). '
                       'Highlighted = best value in the column. Retrieval only — no answer-model calls.')


def d_bench_basic() -> str:
    b = bench()
    if not b:
        return pending("retrieval benchmark", "runs/retrieval/benchmark.json")
    mets = [("Recall@1", "recall_at_1", "high"), ("Recall@5", "recall_at_k", "high"), ("MRR", "mrr", "high"),
            ("nDCG@5", "ndcg_at_k", "high"), ("Precision@5", "context_precision", "high")]
    return _metric_table(b, ["tfidf", "bm25", "embedding", "hybrid"], "5", mets) + _bench_note(b)


def d_bench_full() -> str:
    b = bench()
    if not b:
        return pending("retrieval benchmark", "runs/retrieval/benchmark.json")
    mets = [("Recall@1", "recall_at_1", "high"), ("Recall@5", "recall_at_k", "high"), ("MRR", "mrr", "high"),
            ("nDCG@5", "ndcg_at_k", "high"), ("Precision@5", "context_precision", "high"),
            ("Superseded retrieved", "superseded_retrieved_rate", "low"), ("Invalid IDs", "invalid_section_rate", "low")]
    out = "<h3>All strategies at k = 5</h3>" + _metric_table(b, STRAT_ORDER, "5", mets)
    ks = [str(k) for k in b.get("ks", [1, 3, 5])]
    rows = []
    for s in STRAT_ORDER:
        if s in b["results"]:
            rows.append([esc(_bench_label(b, s))] + [pct(b["results"][s].get(k, {}).get("superseded_retrieved_rate"), 0) for k in ks])
    out += ("<h3>How often a superseded 2025 section is in the top k (lower is safer)</h3>"
            + table(["Strategy"] + [f"k = {k}" for k in ks], rows, "compact", num_cols=set(range(1, len(ks) + 1))))
    return out + _bench_note(b)


def d_bench_chart() -> str:
    b = bench()
    if not b:
        return pending("benchmark chart", "runs/retrieval/benchmark.json")
    keys = [s for s in STRAT_ORDER if s in b["results"]]
    r5 = {s: b["results"][s]["5"] for s in keys}
    short = {"tfidf": "TF-IDF", "bm25": "BM25", "embedding": "Embeddings", "hybrid": "Hybrid\n(B)", "toc": "ToC router\n(STAIR-insp.)",
             "hybrid_toc": "Hybrid+ToC\n(D)"}
    series = [("Recall@1", [r5[s]["recall_at_1"] * 100 for s in keys], D.NAVY),
              ("MRR", [r5[s]["mrr"] * 100 for s in keys], D.ORANGE),
              ("nDCG@5", [r5[s]["ndcg_at_k"] * 100 for s in keys], D.PURPLE),
              ("Superseded in top-5", [r5[s]["superseded_retrieved_rate"] * 100 for s in keys], D.AMBER)]
    return D.bar_chart([short.get(s, s) for s in keys], series, h=400, value_fs=10.5, fmt="{:.0f}",
                       caption="Figure 9.6 — Our retrieval benchmark at k = 5 (values × 100, built from runs/retrieval/benchmark.json). "
                               "Higher is better except the amber bar (superseded 2025 sections in the top 5).")


def d_bench_sentence() -> str:
    b = bench()
    if not b:
        return pending("benchmark interpretation", "runs/retrieval/benchmark.json")
    res = b["results"]
    keys = [s for s in STRAT_ORDER if s in res and "5" in res[s]]

    def best(metric, low=False):
        vals = {s: res[s]["5"][metric] for s in keys}
        t = (min if low else max)(vals.values())
        return [s for s in keys if vals[s] == t], t

    r1, r1v = best("recall_at_1")
    mrr, mrrv = best("mrr")
    nd, ndv = best("ndcg_at_k")
    sup, supv = best("superseded_retrieved_rate", low=True)
    names = lambda ks: " and ".join(_bench_label(b, k) for k in ks)  # noqa: E731
    parts = [f"<b>Highest Recall@1:</b> {names(r1)} ({r1v:.3f})", f"<b>highest MRR:</b> {names(mrr)} ({mrrv:.3f})",
             f"<b>highest nDCG@5:</b> {names(nd)} ({ndv:.3f})",
             f"<b>fewest superseded sections in the top 5:</b> {names(sup)} ({pct(supv, 0)})"]
    txt = "; ".join(parts) + "."
    if "hybrid" in res and "hybrid_toc" in res:
        h, ht = res["hybrid"]["5"], res["hybrid_toc"]["5"]
        txt += (f" Compared with B's hybrid method, adding the ToC route (D) changes Recall@1 from {h['recall_at_1']:.3f} to "
                f"{ht['recall_at_1']:.3f}, MRR from {h['mrr']:.3f} to {ht['mrr']:.3f}, and the superseded-retrieved rate from "
                f"{pct(h['superseded_retrieved_rate'], 0)} to {pct(ht['superseded_retrieved_rate'], 0)}.")
    inv = max(res[s]["5"].get("invalid_section_rate", 0) or 0 for s in keys)
    txt += f" Invalid section IDs across all strategies: {pct(inv, 0)}."
    return f'<div class="interp"><p><b>What the data says (generated from the file):</b> {txt}</p></div>'


def d_route_tree() -> str:
    toc = yaml.safe_load((ROOT / "data" / "handbook" / "toc.yaml").read_text(encoding="utf-8"))
    from ragops.documents import load_document

    titles = {s.section_id: s.title for s in load_document(ROOT / "data" / "handbook" / "nimbus_hr_handbook.md")}
    b = bench()
    ex = (b or {}).get("route_examples") or {}
    if not ex:
        return D.fig_toc_tree(toc, None, "Our 2-level ToC (data/handbook/toc.yaml)", titles) + pending(
            "router examples", "runs/retrieval/benchmark.json")
    cid = "X01" if "X01" in ex else next(iter(ex))
    e = ex[cid]
    route = [r["section_id"] for r in e["route"][:3]]
    fig = D.fig_toc_tree(toc, route, f'Router route for {cid}: "{e["question"]}"', titles,
                         caption=f"Figure 9.3 — Our 2-level ToC (data/handbook/toc.yaml); the orange leaves are the router's real "
                                 f"top-3 for case {cid} (route_examples in runs/retrieval/benchmark.json). Amber = the chapter "
                                 f"marked superseded: true, which the structure prior ranks last.")
    rows = []
    for c, e2 in ex.items():
        top = " → ".join(f'{r["section_id"]}' + (" (2025)" if r.get("superseded") else "") for r in e2["route"][:4])
        rows.append([f"<b>{esc(c)}</b>", esc(e2["question"]), esc(top)])
    return (fig + "<h3>Router routes for a few cases (top 4)</h3>" + table(["Case", "Question", "Route (rank 1 → 4)"], rows, "compact")
            + source_note("Built from route_examples in runs/retrieval/benchmark.json. Relevant sections: see each case's "
                          "relevant_sections in hr_eval.jsonl (e.g. F01 → HR-10, X01 → HR-02)."))


def d_config_d() -> str:
    d, b = run("D"), run("B")
    if not d:
        return pending("config D end-to-end run", "runs/demo/D-hybrid-stair.json")
    S, R = d["summary"], (b or {}).get("summary", {})
    mets = [("Cases passed (of 28)", lambda s: str(s.get("passed"))), ("Errors", lambda s: str(s.get("errors"))),
            ("Correctness", lambda s: pct(s.get("correctness"))), ("Abstention accuracy", lambda s: pct(s.get("abstention_accuracy"))),
            ("Outdated-policy traps failed (of 4)", lambda s: str(s.get("critical_failed"))),
            ("Recall@k", lambda s: pct(s.get("recall_at_k"))), ("Recall@1", lambda s: num(s.get("recall_at_1"))),
            ("MRR", lambda s: num(s.get("mrr"))), ("nDCG@k", lambda s: num(s.get("ndcg_at_k"))),
            ("Precision@k", lambda s: pct(s.get("precision_at_k"))),
            ("Legacy-contaminated answers", lambda s: str(s.get("legacy_contamination_cases"))),
            ("Input tokens / case", lambda s: f'{s["input_tokens_per_case"]:.0f}' if s.get("input_tokens_per_case") else "n/a")]
    rows = [[lab, f(R) if R else "n/a", f(S)] for lab, f in mets]
    out = table(["", "B · Improved (reference)", "D · Hybrid + STAIR-inspired"], rows, num_cols={1, 2})
    out += source_note(f'Built from runs/demo/B-improved.json and runs/demo/D-hybrid-stair.json (<code>{esc(d["run_id"])}</code>, '
                       f'provenance {esc(d["provenance"])}). B\'s summary predates the Recall@1/nDCG fields, shown as n/a.')
    g = _gate_for("D")
    fails = [c for c in d["cases"] if not c["passed"]]
    txt = (f"D passed <b>{S['passed']} of {S['cases']}</b> cases with {S['errors']} errors; "
           f"{S['critical_failed']} of {S['critical_cases']} outdated-policy traps failed. ")
    if g:
        failed_rules = [r for r in g["rules"] if r["status"] == "FAIL"]
        txt += f"Release gate D vs B: <b>{g['decision']}</b> (exit {g['exit_code']})"
        txt += (": " + "; ".join(f"{esc(r['title'])} — {esc(r['explanation'])} (cases {', '.join(r['cases'])})" for r in failed_rules)
                + "." if failed_rules else ".")
    out += f'<div class="interp"><p><b>What the data says (generated from the files):</b> {txt}</p>'
    for c in fails:
        out += (f'<p><b>{esc(c["case_id"])}</b> ({esc(c.get("failure_layer"))}): {esc(c.get("failure_reason"))}<br>'
                f'D answered: <i>"{esc(c.get("answer", ""))}"</i></p>')
    m03 = next((c for c in fails if c["case_id"] == "M03"), None)
    if m03 and any("last working day" in v for g2 in m03.get("missing_facts", []) for v in g2):
        out += ("<p><b>Human review:</b> the handbook (HR-06) says the laptop must be returned on your <i>last working day</i>; "
                "D said <i>\"on your last day\"</i>. That is the same fact in different words, so this is an <b>evaluator false "
                "negative</b> — the string-match rule was too strict, not the model wrong.</p>")
    out += "</div>"
    out += ("<p><b>Lessons.</b> (1) Better retrieval ranking does not automatically change answers: B already passed every case, so there was "
            "little room to improve end to end. (2) A single case can decide a gate when one case is worth several percentage points. "
            "(3) <b>Always read the failure before acting.</b> The right fix for a too-strict check is to add the missing variant to the dataset "
            "(which creates a new dataset version) and re-run <i>both</i> B and D on it — never to loosen the gate threshold to let one run through.</p>")
    return out


def d_toc(md_text: str) -> str:
    heads = [h.strip() for h in re.findall(r"^# (.+)$", md_text, flags=re.M)][1:]
    items = "".join(f"<li>{esc(h)}</li>" for h in heads)
    return f'<div class="contents"><h2>Contents</h2><ul>{items}</ul></div>'


DATA = {
    "case_types": d_case_types, "abc_table": d_abc_table, "abc_chart": d_abc_chart, "fail_table": d_fail_table,
    "answer_metrics": d_answer_metrics, "cost_table": d_cost_table, "quota_run": d_quota_run, "fingerprint": d_fingerprint,
    "gate_compare": d_gate_compare, "cheat_numbers": d_cheat_numbers, "bench_basic": d_bench_basic, "bench_full": d_bench_full,
    "bench_chart": d_bench_chart, "bench_sentence": d_bench_sentence, "route_tree": d_route_tree, "config_d": d_config_d,
}


def render_study_guide(name: str = "STUDY_GUIDE.md", breaks: tuple[str, ...] = ("9 · Research corner", "13 · Glossary", "Appendix A"),
                       strip_fig_numbers: bool = False) -> str:
    md_text = (ROOT / "docs" / name).read_text(encoding="utf-8")
    md_body = re.sub(r"\n(\*\*Q\d)", r"\n\n\1", md_text)  # each "Check yourself" question on its own line
    out = markdown.markdown(md_body, extensions=["tables", "fenced_code", "sane_lists", "md_in_html"])
    out = out.replace("<h1>", '<h1 class="first">', 1)
    # chapters flow on (saves half-empty pages); force a new page only before these
    for start in breaks:
        out = out.replace(f"<h1>{start}", f'<h1 class="brk">{start}', 1)

    def sub(m):
        kind, name = m.group(1), m.group(2)
        if kind == "FIG":
            return D.FIGS[name]()
        if name == "toc":
            return d_toc(md_text)
        return DATA[name]()

    out = re.sub(r"(?:<p>)?\[\[(FIG|DATA):(\w+)\]\](?:</p>)?", sub, out)
    left = re.findall(r"\[\[(?:FIG|DATA):\w+\]\]", out)
    if left:
        raise ValueError(f"Unresolved placeholders: {left}")
    if strip_fig_numbers:  # the quick guide reuses the big guide's figures; drop their "Figure 9.6 — " numbering
        out = re.sub(r"(?<=<figcaption>)Figure [0-9]+[.][0-9]+ [—-] ", "", out)
    return out


def render_quick_guide() -> str:
    return render_study_guide("QUICK_GUIDE.md", breaks=(), strip_fig_numbers=True)
