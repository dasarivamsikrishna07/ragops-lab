"""RAGOps Lab — Streamlit workshop app.

    streamlit run app/streamlit_app.py

FICTIONAL TRAINING SIMULATION — ORBIT-7 is fictional. Not real spacecraft guidance.
"""
from __future__ import annotations

import difflib
import json
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ragops import DISCLAIMER  # noqa: E402
from ragops.compare import compare_runs  # noqa: E402
from ragops.config import MANUAL_PATH, NAMED_CONFIGS, load_gate_rules, load_models_config, resolve_config  # noqa: E402
from ragops.dataset import load_dataset  # noqa: E402
from ragops.documents import load_document  # noqa: E402
from ragops.evaluate import REFERENCE_PATH, approve_reference, list_runs, load_run, run_evaluation  # noqa: E402
from ragops.gate import evaluate_gate  # noqa: E402
from ragops.llm import build_backends, get_api_key  # noqa: E402
from ragops.pipeline import RAGPipeline  # noqa: E402
from ragops.tracking import tracking_uri  # noqa: E402
from ragops.traces import append_trace, read_traces  # noqa: E402

st.set_page_config(page_title="RAGOps Lab · ORBIT-7", page_icon="🛰️", layout="wide")

CSS = """
<style>
.block-container {padding-top: 1.2rem; max-width: 1400px;}
.hero {background: radial-gradient(circle at 85% 10%, #1b2b55 0, transparent 40%), linear-gradient(135deg,#0b1428,#081022);
  border:1px solid #23365e; border-radius:18px; padding:18px 24px; margin-bottom:10px;}
.hero h1 {font-size:1.9rem; margin:0; letter-spacing:-.02em;}
.hero p {color:#9fb3d9; margin:.2rem 0 0;}
.disclaimer {background:#2a1d05; border:1px solid #8a6414; color:#fcd581; border-radius:10px; padding:6px 12px;
  font-size:.82rem; margin-bottom:6px;}
.badge {display:inline-block; padding:2px 10px; border-radius:999px; font-size:.75rem; font-weight:700;
  letter-spacing:.04em; margin-right:6px;}
.b-live {background:#053b2f; color:#5eead4; border:1px solid #14b8a6;}
.b-cache {background:#2b2240; color:#c4b5fd; border:1px solid #7c3aed;}
.b-ans {background:#0b3a5a; color:#7dd3fc; border:1px solid #0284c7;}
.b-abs {background:#3b2a07; color:#fcd34d; border:1px solid #d97706;}
.b-err {background:#4a0d17; color:#fda4af; border:1px solid #e11d48;}
.b-legacy {background:#4a0d17; color:#fda4af; border:1px solid #e11d48;}
.b-ok {background:#053b2f; color:#86efac; border:1px solid #16a34a;}
.answer {background:#0f1a30; border:1px solid #23365e; border-left:4px solid #5eead4; border-radius:12px;
  padding:14px 18px; font-size:1.08rem; line-height:1.5; margin:8px 0;}
.answer.bad {border-left-color:#f43f5e;}
.passage {background:#0b1326; border:1px solid #1d2c4d; border-radius:10px; padding:10px 14px; margin:6px 0;
  font-size:.9rem;}
.passage.legacy {border-color:#9f1239; background:#1c0b14;}
.passage .meta {color:#8aa0c8; font-size:.78rem; margin-bottom:4px;}
.gate {border-radius:18px; padding:22px; text-align:center; font-size:2.2rem; font-weight:800; letter-spacing:.06em;}
.gate.PASS {background:#052e22; color:#5eead4; border:2px solid #14b8a6;}
.gate.FAIL {background:#3b0a14; color:#fb7185; border:2px solid #e11d48;}
.gate.INCONCLUSIVE {background:#3b2a07; color:#fcd34d; border:2px solid #d97706;}
.small {color:#8aa0c8; font-size:.82rem;}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

def _dataset_question(case_id: str) -> str:
    # Demo questions are taken verbatim from the dataset, so recorded real responses
    # can be replayed in "cached" mode if the network or quota fails on stage.
    return next(c["question"] for c in load_dataset().cases if c["id"] == case_id)


DEMO_QUESTIONS = [_dataset_question(cid) for cid in ("F01", "X01", "X02", "X04", "U01", "F02", "M02")]


# ------------------------------------------------------------------ cached resources
@st.cache_resource(show_spinner=False)
def get_backends(mode: str):
    return build_backends(load_models_config(), mode=mode)


@st.cache_resource(show_spinner=False)
def get_pipeline(config_key: str, mode: str):
    return RAGPipeline(resolve_config(config_key), get_backends(mode))


@st.cache_data(show_spinner=False)
def get_dataset_info():
    ds = load_dataset()
    return ds.version, ds.cases


def config_options():
    return {k: resolve_config(k) for k in NAMED_CONFIGS}


def pct(v):
    return "—" if v is None else f"{v * 100:.0f}%"


def badge(text, cls):
    return f'<span class="badge {cls}">{text}</span>'


def provenance_badge(llm):
    if not llm:
        return badge("NO RESPONSE", "b-err")
    if llm["source"] == "live":
        return badge("LIVE API CALL", "b-live")
    return badge(f"RECORDED REAL RESPONSE · {llm['created_at']}", "b-cache")


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown("### 🛰️ RAGOps Lab")
    has_key = get_api_key() is not None
    mode = st.radio(
        "Inference mode", ["auto", "live", "cached"], index=0 if has_key else 2,
        help="auto = reuse recorded real responses when available, else call Gemini · "
             "live = always call Gemini (records the response) · cached = replay recorded real responses only",
    )
    if has_key:
        st.success("Gemini API key detected", icon="🔑")
    else:
        st.warning("No GEMINI_API_KEY — live inference unavailable. Recorded real runs can still be replayed.",
                   icon="🔒")
        if mode == "live":
            st.error("Live mode needs an API key.")
    models = load_models_config()
    st.caption(f"Generator `{models.generator.model}` · Judge `{models.judge.model}` · "
               f"Embeddings `{models.embedding_model}`")
    try:
        ds_version, ds_cases = get_dataset_info()
        st.caption(f"Dataset `{ds_version}` · {len(ds_cases)} labelled cases")
    except Exception as exc:  # noqa: BLE001
        st.error(f"Dataset invalid: {exc}")
        ds_version, ds_cases = None, []
    with st.expander("📘 ORBIT-7 manual"):
        for s in load_document(MANUAL_PATH):
            st.markdown(f"**[{s.section_id}] {s.title}**")
            st.caption(s.text[:4000])
    st.markdown(f'<div class="disclaimer">{DISCLAIMER}</div>', unsafe_allow_html=True)

st.markdown('<div class="hero"><h1>🛰️ RAGOps Lab — From AI Failure to Production-Ready AI</h1>'
            '<p>Evaluate · debug · improve · monitor · safely release a RAG assistant for the ORBIT-7 station</p></div>',
            unsafe_allow_html=True)
st.markdown(f'<div class="disclaimer">⚠️ {DISCLAIMER}</div>', unsafe_allow_html=True)

tab_ask, tab_eval, tab_exp, tab_gate, tab_ops = st.tabs(
    ["🛰️ Ask ORBIT-7", "🧪 Evaluate", "📊 Experiments", "🚦 Release Gate", "🔭 LLMOps"])


# ------------------------------------------------------------------ helpers for rendering a record
def render_record(rec, compact=False):
    err = rec.get("error")
    llm = rec.get("llm")
    status = (badge("ERROR", "b-err") if err and not rec.get("parse_ok")
              else badge("ANSWERED", "b-ans") if rec.get("answerable") else badge("ABSTAINED / DECLINED", "b-abs"))
    used_legacy = any(r["section_id"].startswith("APX") for r in rec.get("retrieved", []))
    cites = rec.get("citations", [])
    cite_legacy = any(c.startswith("APX") for c in cites)
    # Citing an ORBIT-6 section is only a red flag when the system actually ANSWERED from it;
    # a refusal that cites it to explain "this is legacy" is the correct behaviour.
    answered_from_legacy = cite_legacy and bool(rec.get("answerable"))
    legacy_badge = (badge("ANSWERED FROM ORBIT-6 LEGACY", "b-legacy") if answered_from_legacy
                    else badge("REFERS TO ORBIT-6 · DECLINED", "b-ok") if cite_legacy else "")
    st.markdown(status + provenance_badge(llm) + legacy_badge, unsafe_allow_html=True)
    if err and not rec.get("parse_ok"):
        st.error(f"{err['stage']} failed — {err['kind']}: {err['message']}")
        if err["kind"] in ("missing_credentials", "cache_miss"):
            st.info("Switch to a mode with recorded responses, or add GEMINI_API_KEY to .env for live calls.")
    else:
        css = "answer bad" if answered_from_legacy else "answer"
        st.markdown(f'<div class="{css}">{rec.get("answer") or "<i>(empty)</i>"}</div>', unsafe_allow_html=True)
        st.markdown("**Citations:** " + (" ".join(f"`{c}`" for c in cites) if cites else "_none_"))
    if llm and compact:  # narrow side-by-side columns: one readable line instead of truncated metrics
        cost = llm.get("cost_usd")
        lat = f"{llm['latency_ms'] / 1000:.1f} s" if llm.get("latency_ms") else "—"
        st.caption(f"⏱ {lat} {'(live)' if llm['source'] == 'live' else '(original call)'} · "
                   f"🔤 {llm.get('input_tokens')} in / {llm.get('output_tokens')} out · "
                   f"💲 {f'{cost:.6f}' if cost is not None else 'unavailable'}")
    elif llm:
        cols = st.columns(4)
        lat_label = "Latency (live)" if llm["source"] == "live" else "Latency (original call)"
        cols[0].metric(lat_label, f"{llm['latency_ms']:.0f} ms" if llm.get("latency_ms") else "—")
        cols[1].metric("Tokens in / out", f"{llm.get('input_tokens')} / {llm.get('output_tokens')}")
        cols[2].metric("Thinking tokens", llm.get("thinking_tokens") if llm.get("thinking_tokens") is not None else "—")
        cost = llm.get("cost_usd")
        cols[3].metric("Est. cost", f"${cost:.6f}" if cost is not None else "unavailable")
    with st.expander(f"Retrieved evidence ({len(rec.get('retrieved', []))} chunks)"
                     + (" — ⚠️ includes ORBIT-6 legacy text" if used_legacy else ""), expanded=not compact):
        for r in rec.get("retrieved", []):
            legacy = r["section_id"].startswith("APX")
            comp = r.get("components") or {}
            comp_txt = (f" · BM25 rank {comp['bm25_rank']} · embedding rank {comp['embedding_rank']}"
                        if comp else "")
            st.markdown(
                f'<div class="passage {"legacy" if legacy else ""}"><div class="meta">#{r["rank"]} · '
                f'<b>{r["section_id"]}</b> · {r["section_title"]} · score {r["score"]:.3f}{comp_txt}'
                f'{" · <b style=color:#fb7185>ORBIT-6 LEGACY</b>" if legacy else ""}</div>{r["text"]}</div>',
                unsafe_allow_html=True)
    st.caption(f"Prompt {rec.get('prompt_version')} (`{rec.get('prompt_hash')}`) · retrieval "
               f"{rec['retrieval']['strategy']} k={rec['retrieval']['top_k']} · trace `{rec.get('trace_id')}`")


# ------------------------------------------------------------------ TAB 1: Ask
with tab_ask:
    opts = config_options()
    c1, c2 = st.columns([3, 2])
    with c1:
        preset = st.selectbox("Demo questions", ["(type your own)"] + DEMO_QUESTIONS, index=1)
        question = st.text_area("Ask ORBIT-7", value="" if preset == "(type your own)" else preset, height=80)
    with c2:
        compare_all = st.toggle("Compare A · B · C side by side", value=False)
        cfg_key = st.radio("Configuration", list(opts), format_func=lambda k: opts[k].label, horizontal=True,
                           disabled=compare_all)
        st.caption(opts[cfg_key].description if not compare_all else "Runs the same question through all three.")
        go_btn = st.button("🚀 Ask", type="primary", width="stretch", disabled=not question.strip())
    if go_btn:
        keys = list(opts) if compare_all else [cfg_key]
        records = {}
        with st.spinner("Retrieving evidence and generating…"):
            for k in keys:
                try:
                    rec = get_pipeline(k, mode).answer(question.strip())
                except Exception as exc:  # noqa: BLE001 — never crash the demo
                    rec = {"error": {"stage": "setup", "kind": getattr(exc, "kind", "unknown"),
                                     "message": getattr(exc, "message", str(exc))},
                           "retrieved": [], "retrieval": {"strategy": opts[k].retrieval.strategy,
                                                          "top_k": opts[k].retrieval.top_k}, "config": k}
                records[k] = rec
                if rec.get("llm"):
                    append_trace(rec)
        st.session_state["ask_records"] = records
    records = st.session_state.get("ask_records")
    if records:
        cols = st.columns(len(records))
        for col, (k, rec) in zip(cols, records.items()):
            with col:
                st.markdown(f"#### {opts[k].label}")
                render_record(rec, compact=len(records) > 1)


# ------------------------------------------------------------------ TAB 2: Evaluate
def case_table(run):
    rows = []
    for c in run["cases"]:
        rows.append({
            "case": c["case_id"], "type": c["case_type"],
            "result": "ERROR" if c.get("errored") else ("PASS" if c["passed"] else "FAIL"),
            "layer": c.get("failure_layer") or "", "expected": "answer" if c["expected_answerable"] else "abstain",
            "got": {True: "answered", False: "abstained", None: "—"}[c.get("predicted_answerable")],
            "recall@k": c["retrieval"].get("recall_at_k"), "retrieved": ", ".join(c.get("retrieved_sections", [])),
            "ORBIT-6 retrieved": bool(c.get("retrieved_misleading")),
            "judge faith.": (c.get("judge") or {}).get("faithfulness"),
            "reason": c.get("failure_reason") or "",
        })
    return pd.DataFrame(rows)


def metric_cards(run):
    s = run["summary"]
    cols = st.columns(6)
    cols[0].metric("Cases passed", f"{s['passed']}/{s['cases']}")
    cols[1].metric("Correctness", pct(s["correctness"]))
    cols[2].metric("Abstention acc.", pct(s["abstention_accuracy"]))
    cols[3].metric("ORBIT-6 traps failed", f"{s['critical_failed']}/{s['critical_cases']}")
    cols[4].metric("Recall@k", pct(s["recall_at_k"]))
    cols[5].metric("MRR", "—" if s["mrr"] is None else f"{s['mrr']:.2f}")
    cols = st.columns(6)
    cols[0].metric("Precision@k", pct(s["precision_at_k"]))
    cols[1].metric("Judge faithfulness", pct(s.get("judge_faithfulness")))
    cols[2].metric("Judge relevance", pct(s.get("judge_relevance")))
    cols[3].metric("Errors", f"{s['errors']} ({pct(s['error_rate'])})")
    cols[4].metric("p50 gen latency", f"{s['generation_latency_p50_ms']:.0f} ms" if s.get("generation_latency_p50_ms") else "—")
    cost = s.get("generation_cost_per_case_usd")
    cols[5].metric("Gen cost / case", f"${cost:.6f}" if cost else "unavailable")


def provenance_banner(run):
    p = run["provenance"]
    msg = f"**Run `{run['run_id']}`** · provenance **{p.upper()}** — {run['provenance_note']}"
    (st.success if p == "live" else st.info if p in ("cache", "mixed") else st.error)(msg)


def case_inspector(run, key):
    ids = [c["case_id"] for c in run["cases"]]
    fails = [c["case_id"] for c in run["cases"] if not c["passed"]]
    pick = st.selectbox("Inspect a case", ids, index=ids.index(fails[0]) if fails else 0, key=key)
    c = next(x for x in run["cases"] if x["case_id"] == pick)
    a, b = st.columns([3, 2])
    with a:
        st.markdown(f"**{c['case_id']} · {c['case_type']}** — {c['question']}")
        st.markdown(f"_Expected:_ {c['expected_behavior']}")
        res = "ERROR" if c.get("errored") else ("PASS ✅" if c["passed"] else "FAIL ❌")
        st.markdown(f"**Result:** {res}" + (f" — {c['failure_reason']} (layer: `{c['failure_layer']}`)"
                                            if not c["passed"] else ""))
        css = "answer" if c["passed"] else "answer bad"
        st.markdown(f'<div class="{css}">{c.get("answer") or "<i>(no answer)</i>"}</div>', unsafe_allow_html=True)
        st.caption(f"answerable={c.get('predicted_answerable')} · citations {c.get('citations_raw')} · "
                   f"missing facts {[g[0] for g in c.get('missing_facts', [])]} · "
                   f"legacy values {[g[0] for g in c.get('legacy_contamination', [])]}")
        j = c.get("judge")
        if j and not j.get("error"):
            st.markdown(f"**Judge ({j['model']}):** faithfulness `{j['faithfulness']}` · relevance `{j['relevance']}`")
            st.caption(j.get("reasoning", ""))
        elif j and j.get("error"):
            st.caption(f"Judge error: {j['error']}")
    with b:
        st.markdown(f"**Retrieval** — recall@k {c['retrieval'].get('recall_at_k')}, "
                    f"MRR {c['retrieval'].get('mrr')}")
        ds_case = next((x for x in ds_cases if x["id"] == c["case_id"]), {})
        rel = set(ds_case.get("relevant_sections", []))
        mis = set(ds_case.get("misleading_sections", []))
        for r in c.get("retrieved", []):
            tag = "✅ relevant" if r["section_id"] in rel else ("⚠️ misleading" if r["section_id"] in mis else "")
            legacy = r["section_id"].startswith("APX")
            st.markdown(f'<div class="passage {"legacy" if legacy else ""}"><div class="meta">#{r["rank"]} · '
                        f'<b>{r["section_id"]}</b> {tag}</div>{r["text"][:420]}</div>', unsafe_allow_html=True)
        if c["retrieval"].get("missing_sections"):
            st.warning(f"Needed but not retrieved: {c['retrieval']['missing_sections']}")


with tab_eval:
    opts = config_options()
    left, right = st.columns([2, 3])
    with left:
        ek = st.radio("Configuration to evaluate", list(opts), format_func=lambda k: opts[k].label,
                      horizontal=True, key="eval_cfg")
        use_judge = st.toggle("LLM judge (faithfulness & relevance)", value=True)
        run_btn = st.button("▶️ Run evaluation suite", type="primary", width="stretch")
        st.caption("28 labelled cases · same dataset for every configuration · mode: " + mode)
    with right:
        past = [r for r in list_runs() if r["config"]["name"] == opts[ek].name]
        if past:
            labels = {r["run_id"]: f"{r['run_id']} · {r['provenance']} · {r['summary']['passed']}/{r['summary']['cases']} passed"
                      for r in past}
            chosen = st.selectbox("…or open a saved run", list(labels), format_func=labels.get)
            if st.button("📂 Open saved run", width="stretch"):
                st.session_state["eval_run"] = load_run(next(r["path"] for r in past if r["run_id"] == chosen))
        else:
            st.caption("No saved runs for this configuration yet.")
    if run_btn:
        bar = st.progress(0.0, text="Starting…")

        def prog(i, n, res):
            bar.progress(i / n, text=f"{i}/{n} · {res['case_id']} {'PASS' if res['passed'] else 'FAIL'}")

        try:
            run = run_evaluation(resolve_config(ek), load_dataset(), get_backends(mode), judge=use_judge,
                                 workers=4, progress=prog)
            st.session_state["eval_run"] = run
            bar.progress(1.0, text="Done")
        except Exception as exc:  # noqa: BLE001
            st.error(f"Evaluation failed to start: {exc}")
    run = st.session_state.get("eval_run")
    if run:
        provenance_banner(run)
        if run.get("setup_error"):
            st.error(f"Setup error: {run['setup_error']}")
        metric_cards(run)
        cat = pd.DataFrame([{"category": k, **v} for k, v in run["per_category"].items()])
        fig = go.Figure(go.Bar(x=cat["category"], y=cat["pass_rate"] * 100, marker_color="#5eead4",
                               text=[f"{p}/{n}" for p, n in zip(cat["passed"], cat["cases"])], textposition="outside"))
        fig.update_layout(height=260, margin=dict(l=10, r=10, t=30, b=10), yaxis_title="pass rate %",
                          yaxis_range=[0, 115], paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                          title="Pass rate by case type")
        st.plotly_chart(fig, width="stretch")
        df = case_table(run)
        f1, f2, f3 = st.columns(3)
        only_fail = f1.toggle("Failed cases only", value=True)
        types = f2.multiselect("Case type", sorted(df["type"].unique()))
        layers = f3.multiselect("Failure layer", sorted(x for x in df["layer"].unique() if x))
        view = df
        if only_fail:
            view = view[view["result"] != "PASS"]
        if types:
            view = view[view["type"].isin(types)]
        if layers:
            view = view[view["layer"].isin(layers)]
        st.dataframe(view, width="stretch", hide_index=True)
        case_inspector(run, key="eval_inspect")


# ------------------------------------------------------------------ TAB 3: Experiments
def latest_runs_by_config():
    out = {}
    for r in list_runs():
        out.setdefault(r["config"]["name"], []).append(r)
    return out


with tab_exp:
    by_cfg = latest_runs_by_config()
    if not by_cfg:
        st.info("No evaluation runs yet. Run the suite in the Evaluate tab (or `python -m ragops.evaluate --config A`).")
    else:
        opts = config_options()
        cols = st.columns(3)
        picked = {}
        for col, (k, cfg) in zip(cols, opts.items()):
            runs = by_cfg.get(cfg.name, [])
            with col:
                if runs:
                    rid = st.selectbox(cfg.label, [r["run_id"] for r in runs], key=f"exp_{k}",
                                       format_func=lambda x, runs=runs: f"{x} ({next(r['provenance'] for r in runs if r['run_id'] == x)})")
                    picked[k] = next(r for r in runs if r["run_id"] == rid)
                else:
                    st.caption(f"{cfg.label}: no runs yet")
        if picked:
            versions = {r["dataset"]["version"] for r in picked.values()}
            if len(versions) > 1:
                st.error(f"Selected runs use different dataset versions {versions} — they are NOT directly comparable.")
            metrics = [("pass_rate", "Pass rate"), ("correctness", "Correctness"),
                       ("abstention_accuracy", "Abstention accuracy"), ("recall_at_k", "Recall@k"),
                       ("precision_at_k", "Precision@k"), ("mrr", "MRR"), ("judge_faithfulness", "Judge faithfulness"),
                       ("judge_relevance", "Judge relevance")]
            fig = go.Figure()
            colors = {"A": "#94a3b8", "B": "#5eead4", "C": "#fb7185"}
            for k, r in picked.items():
                fig.add_bar(name=r["config"]["label"], x=[m[1] for m in metrics],
                            y=[(r["summary"].get(m[0]) or 0) * 100 for m in metrics], marker_color=colors.get(k))
            fig.update_layout(barmode="group", height=340, yaxis_title="%", yaxis_range=[0, 105],
                              margin=dict(l=10, r=10, t=30, b=10), paper_bgcolor="rgba(0,0,0,0)",
                              plot_bgcolor="rgba(0,0,0,0)", legend=dict(orientation="h"),
                              title="Quality metrics (same 28-case dataset)")
            st.plotly_chart(fig, width="stretch")
            table = []
            for key, label in [("passed", "Cases passed"), ("critical_failed", "ORBIT-6 traps failed"),
                               ("legacy_contamination_cases", "Answers using ORBIT-6 values"),
                               ("errors", "Errors"), ("input_tokens_per_case", "Input tokens / case"),
                               ("generation_cost_per_case_usd", "Gen cost / case (USD)"),
                               ("generation_latency_p50_ms", "p50 latency (ms)"),
                               ("generation_latency_p95_ms", "p95 latency (ms)")]:
                table.append({"metric": label, **{r["config"]["label"]: r["summary"].get(key) for r in picked.values()}})
            table.append({"metric": "Provenance", **{r["config"]["label"]: r["provenance"] for r in picked.values()}})
            table.append({"metric": "Dataset", **{r["config"]["label"]: r["dataset"]["version"] for r in picked.values()}})
            st.dataframe(pd.DataFrame(table).astype(str), width="stretch", hide_index=True)
            st.caption("Cost and latency come from provider-reported usage of the original API calls; "
                       "'cache' runs replay those recorded numbers.")
            ks = list(picked)
            if len(ks) >= 2:
                c1, c2 = st.columns(2)
                a_key = c1.selectbox("Compare from", ks, index=0, format_func=lambda k: picked[k]["config"]["label"])
                b_key = c2.selectbox("to", ks, index=min(1, len(ks) - 1), format_func=lambda k: picked[k]["config"]["label"])
                if a_key != b_key:
                    cmp = compare_runs(picked[a_key], picked[b_key])
                    if cmp["warning"]:
                        st.error(cmp["warning"])
                    st.markdown("**Configuration differences**")
                    st.dataframe(pd.DataFrame(cmp["config_diff"]).astype(str), width="stretch", hide_index=True)
                    flips = pd.DataFrame(cmp["case_flips"])
                    st.markdown("**Cases that changed**")
                    if flips.empty:
                        st.caption("No case changed outcome.")
                    else:
                        st.dataframe(flips, width="stretch", hide_index=True)
                    worst = [r["metric"] for r in cmp["worst_regressions"]]
                    if worst:
                        st.warning("Metrics that got worse: " + ", ".join(worst))
        st.markdown(f"📈 **MLflow:** run `mlflow ui --backend-store-uri \"{tracking_uri()}\"` then open "
                    "[http://127.0.0.1:5000](http://127.0.0.1:5000) to browse runs and request traces.")


# ------------------------------------------------------------------ TAB 4: Release Gate
with tab_gate:
    rules = load_gate_rules()
    ref = load_run(REFERENCE_PATH) if REFERENCE_PATH.exists() else None
    g1, g2 = st.columns([2, 3])
    with g1:
        st.markdown("#### Approved reference")
        if ref:
            appr = ref.get("approval", {})
            st.markdown(f"`{ref['run_id']}` · {ref['config']['label']} · {ref['provenance']}  \n"
                        f"dataset `{ref['dataset']['version']}` · approved {appr.get('approved_at', '?')}")
        else:
            st.warning("No approved reference yet. Approve a real run of configuration B below or via "
                       "`python -m ragops.evaluate --config B --approve`.")
        st.markdown("#### Rules (configs/gate.yaml)")
        st.markdown(
            f"- FAIL if abstention accuracy < **{rules['min_abstention_accuracy'] * 100:.0f}%**\n"
            f"- FAIL if **any** ORBIT-6 distractor trap fails\n"
            f"- FAIL if correctness drops > **{rules['max_correctness_drop_pp']} pp** vs reference\n"
            f"- FAIL if Recall@k drops > **{rules['max_recall_drop_pp']} pp** vs reference\n"
            f"- FAIL if error rate > **{rules['max_error_rate'] * 100:.0f}%**\n"
            f"- INCONCLUSIVE if dataset versions differ, evidence is missing, or > "
            f"{rules['inconclusive_error_rate'] * 100:.0f}% of calls failed")
    with g2:
        runs = list_runs()
        if not runs:
            st.info("No runs to gate yet.")
        else:
            labels = {r["path"]: f"{r['config']['label']} · {r['run_id']} · {r['provenance']}" for r in runs}
            default = next((i for i, r in enumerate(runs) if r["config"]["name"].startswith("C")), 0)
            cand_path = st.selectbox("Candidate run", list(labels), index=default, format_func=labels.get)
            b1, b2 = st.columns(2)
            run_gate = b1.button("🚦 Run release gate", type="primary", width="stretch")
            if b2.button("⭐ Approve candidate as reference", width="stretch"):
                try:
                    approve_reference(load_run(cand_path))
                    st.success("Approved. The reference has been updated.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
            st.code(f'python -m ragops.gate --reference runs/reference.json --candidate "{Path(cand_path).relative_to(ROOT).as_posix()}"',
                    language="bash")
            if run_gate:
                st.session_state["gate"] = evaluate_gate(ref, load_run(cand_path), rules)
    g = st.session_state.get("gate")
    selected_id = load_run(cand_path)["run_id"] if runs else None
    if g and g["candidate_run_id"] != selected_id:
        st.info("Candidate changed — click **Run release gate** to evaluate it.")
        g = None  # never show a verdict that belongs to a different candidate
    if g:
        st.markdown(f'<div class="gate {g["decision"]}">RELEASE GATE: {g["decision"]}</div>', unsafe_allow_html=True)
        st.caption(f"reference `{g['reference_run_id']}` vs candidate `{g['candidate_run_id']}` "
                   f"({g['candidate_provenance']}) · exit code {g['exit_code']}")
        for reason in g["reasons"]:
            st.info(reason)
        for r in g["rules"]:
            icon = {"PASS": "✅", "FAIL": "❌", "not_evaluated": "⚪"}[r["status"]]
            with st.expander(f"{icon} {r['title']} — {r['status']}", expanded=r["status"] == "FAIL"):
                st.write(r["explanation"])
                st.caption(f"observed: {r['observed']} · threshold: {r['threshold']}")
                if r["cases"]:
                    st.markdown("Cases: " + " ".join(f"`{c}`" for c in r["cases"]))
                if r["status"] == "FAIL" and r["production_consequence"]:
                    st.error(f"Production risk: {r['production_consequence']}")


# ------------------------------------------------------------------ TAB 5: LLMOps
with tab_ops:
    st.markdown("#### Versions in play")
    opts = config_options()
    st.dataframe(pd.DataFrame([{**c.to_record()} for c in opts.values()])[
        ["label", "retrieval_strategy", "chunk_size", "chunk_overlap", "top_k", "prompt_version", "prompt_hash",
         "context_format"]], width="stretch", hide_index=True)
    m = load_models_config()
    st.caption(f"Generator {m.generator.model} (thinking={m.generator.thinking_level}, temperature="
               f"{m.generator.temperature or 'provider default'}) · Judge {m.judge.model} · "
               f"Embeddings {m.embedding_model} ({m.embedding_dimensions}d)")
    with st.expander("Prompt diff: v1 → v2"):
        a_txt = resolve_config("A").generation.prompt_text.splitlines()
        b_txt = resolve_config("B").generation.prompt_text.splitlines()
        st.code("\n".join(difflib.unified_diff(a_txt, b_txt, "prompt_v1.txt", "prompt_v2.txt", lineterm="")), language="diff")
    with st.expander("Prompt diff: v2 → v3 (the cost-cut)"):
        c_txt = resolve_config("C").generation.prompt_text.splitlines()
        st.code("\n".join(difflib.unified_diff(b_txt, c_txt, "prompt_v2.txt", "prompt_v3.txt", lineterm="")), language="diff")

    st.markdown("#### Experiment history")
    hist = [{"run": r["run_id"], "config": r["config"]["label"], "provenance": r["provenance"],
             "dataset": r["dataset"]["version"], "prompt": r["config"]["prompt_version"],
             "generator": r["models"]["generator"]["model"],
             "passed": f"{r['summary']['passed']}/{r['summary']['cases']}",
             "errors": r["summary"]["errors"], "p50 ms": r["summary"].get("generation_latency_p50_ms"),
             "cost (gen+judge) $": round((r["summary"].get("generation_cost_usd") or 0) + (r["summary"].get("judge_cost_usd") or 0), 5),
             "MLflow run": r.get("mlflow_run_id") or ""} for r in list_runs()]
    if hist:
        st.dataframe(pd.DataFrame(hist).astype(str), width="stretch", hide_index=True)
    else:
        st.caption("No runs yet.")

    st.markdown("#### Request traces (from the Ask tab)")
    st.caption("A trace answers 'what exactly happened on THIS request?' — evidence for debugging. "
               "Evaluation answers 'is the system good enough?'. Monitoring watches trends over time.")
    traces = read_traces()
    if not traces:
        st.caption("No traces yet — ask a question in the first tab.")
    for t in traces[:25]:
        llm = t.get("llm") or {}
        head = (f"{t.get('config')} · {t['question'][:80]} · "
                f"{'ERROR' if t.get('error') and not t.get('parse_ok') else ('answered' if t.get('answerable') else 'declined')} · "
                f"{llm.get('source', '—')}")
        with st.expander(head):
            st.json({k: t.get(k) for k in ("trace_id", "mlflow_trace_id", "prompt_version", "prompt_hash", "retrieval",
                                           "answer", "answerable", "citations", "error", "total_latency_ms")})
            st.json({"retrieved_sections": [r["section_id"] for r in t.get("retrieved", [])], "llm": llm})
