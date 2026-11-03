"""Build the diagram-first deck "Evaluation & LLMOps — with IBM STAIR + Hybrid RAG" (ITR template).

    .venv\\Scripts\\python presentation\\build_stair_deck.py
    (DECK_OUT=<path> overrides the output; default presentation/RAGOps_STAIR_ITR.pptx)

Reuses the drawing helpers of build_itr_deck.py (same template, layouts and branding) and the
skeleton made by make_skeleton.ps1. Every number is read at build time from REAL files:
  runs/demo/{A-baseline,B-improved,C-costcut,C-costcut-quota-exhausted}.json, runs/demo/gate-*.json,
  runs/reference.json, and (when present) runs/retrieval/benchmark.json + runs/demo/D-hybrid-stair.json.
If a results file is missing, the slide shows a visible "RESULTS PENDING" placeholder — nothing is invented.
"""
from __future__ import annotations

import copy
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path

import yaml
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_itr_deck as itr  # noqa: E402  (import has no build side effects; main() is guarded)
from build_itr_deck import (  # noqa: E402
    AMBER, BODY, DARK, GREEN, GREY, LIGHT, LINE, MONO, MUTED, NAVY, ORANGE, PEACH, PURPLE, RED, TEXT, WHITE,
    W, X0, animate, arrow, box, card, code, content_slide, iter_shapes, label, replace_picture, set_heading_pair,
    set_par, table, text, transition,
)

from stair_notes import NOTES, TIMES  # noqa: E402
from ragops.config import load_gate_rules  # noqa: E402
from ragops.documents import chunk_sections, load_document  # noqa: E402
from ragops.gate import evaluate_gate  # noqa: E402
from ragops.metrics import retrieval_metrics  # noqa: E402

ROOT = HERE.parent
SKELETON = ROOT / "presentation" / "build" / "skeleton.pptx"
OUT = Path(os.getenv("DECK_OUT", ROOT / "presentation" / "RAGOps_STAIR_ITR.pptx"))
IMG = ROOT / "docs" / "img"
DEMO_DIR = ROOT / "runs" / "demo"
BENCH_PATH = ROOT / "runs" / "retrieval" / "benchmark.json"
D_PATH = DEMO_DIR / "D-hybrid-stair.json"

GREEN_BG = RGBColor(0xE6, 0xF4, 0xEC)
RED_BG = RGBColor(0xFB, 0xE9, 0xE9)
AMBER_BG = RGBColor(0xFF, 0xF4, 0xD6)
NAVY_BG = RGBColor(0xEC, 0xEC, 0xF8)
SOFT = RGBColor(0xA5, 0xA5, 0xA5)


# ---------------------------------------------------------------- data (real files only)
def _load(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


RUNS = {"A": _load(DEMO_DIR / "A-baseline.json"), "B": _load(DEMO_DIR / "B-improved.json"),
        "C": _load(DEMO_DIR / "C-costcut.json"), "Cq": _load(DEMO_DIR / "C-costcut-quota-exhausted.json")}
for _k, _r in RUNS.items():
    assert _r and _r["provenance"] in ("live", "cache", "mixed"), f"run {_k} missing or not real"
S = {k: r["summary"] for k, r in RUNS.items()}
CASES = {k: {c["case_id"]: c for c in r["cases"]} for k, r in RUNS.items()}
REFERENCE = _load(ROOT / "runs" / "reference.json")
GATES = {"B": _load(DEMO_DIR / "gate-B-improved.json"), "C": _load(DEMO_DIR / "gate-C-costcut.json")}
GATES["Cq"] = evaluate_gate(REFERENCE, RUNS["Cq"])
RULES = load_gate_rules()
SECTIONS = {s.section_id: s for s in load_document(ROOT / "data" / "handbook" / "nimbus_hr_handbook.md")}
TOC = yaml.safe_load((ROOT / "data" / "handbook" / "toc.yaml").read_text(encoding="utf-8"))
EVAL = [json.loads(l) for l in (ROOT / "data" / "evaluation" / "hr_eval.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
EVAL_BY_ID = {c["id"]: c for c in EVAL}
BENCH = _load(BENCH_PATH)
RUN_D = _load(D_PATH)
GATE_D = evaluate_gate(REFERENCE, RUN_D) if RUN_D else None
N = S["B"]["cases"]

PENDING = []  # filled while building, printed at the end


def pct(v, d=0):
    return "—" if v is None else f"{v * 100:.{d}f}%"


# ---------------------------------------------------------------- local helpers (built on itr primitives)
def line(s, x1, y1, x2, y2, color=MUTED, width=1.75, dash=False):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    if dash:
        c.line.dash_style = 4  # dash
    return c


def arr(s, x1, y1, x2, y2, color=MUTED, width=2.0):
    return arrow(s, x1, y1, x2, y2, color=color, width=width)


def node(s, x, y, w, h, title, sub=None, fill=LIGHT, color=NAVY, line_c=LINE, size=15, sub_size=12, shape=None,
         bold=True, line_w=1.0):
    b = box(s, x, y, w, h, fill=fill, line=line_c, line_w=line_w,
            **({"shape": shape} if shape is not None else {}))
    paras = [[(title, {"bold": bold, "size": size})]]
    if sub:
        for sl in sub if isinstance(sub, list) else [sub]:
            paras.append([(sl, {"size": sub_size, "bold": False})])
    label(b, paras, color=color)
    tf = b.text_frame
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    return b


def pill(s, x, y, w, h, t, fill=ORANGE, color=WHITE, size=12, bold=True):
    b = box(s, x, y, w, h, fill=fill, radius=0.5)
    label(b, t, size=size, bold=bold, color=color)
    return b


def oneliner(s, msg, y=5.88):
    b = box(s, X0, y, W, 0.5, fill=PEACH, radius=0.25)
    label(b, [[("In one line:  ", {"bold": True, "color": ORANGE}), (msg, {"color": DARK, "bold": True})]], size=15)
    return b


def source(s, msg):
    return text(s, X0, 6.42, 12.3, 0.25, msg, size=9, color=MUTED)


def disclaimer(s):
    return itr.disclaimer(s)


def circle_num(s, x, y, n, fill=ORANGE, d=0.5, size=14):
    c = box(s, x, y, d, d, fill=fill, shape=MSO_SHAPE.OVAL)
    label(c, str(n), size=size, bold=True, color=WHITE)
    return c


def pending(s, x, y, w, h, what):
    b = box(s, x, y, w, h, fill=AMBER_BG, line=AMBER, line_w=2.5, radius=0.06)
    label(b, [[("RESULTS PENDING", {"bold": True, "size": 26, "color": ORANGE})],
              [(f"{what} not found at build time.", {"size": 15})],
              [("Rebuild the deck once the file exists — no numbers are shown until then.", {"size": 13, "color": MUTED})]])
    PENDING.append(what)
    return b


def flow_row(s, items, x, y, h, gap=0.42, total_w=W, size=14, sub_size=11, color=NAVY, fill=LIGHT, arrow_color=MUTED):
    """items: list of (title, sub|None, fill|None, color|None). Returns list of per-item groups [box, arrow_in]."""
    n = len(items)
    w = (total_w - gap * (n - 1)) / n
    groups = []
    for i, it in enumerate(items):
        t, sub = it[0], it[1]
        f = it[2] if len(it) > 2 and it[2] is not None else fill
        c = it[3] if len(it) > 3 and it[3] is not None else color
        bx = x + i * (w + gap)
        b = node(s, bx, y, w, h, t, sub, fill=f, color=c, size=size, sub_size=sub_size)
        g = [b]
        if i:
            g.insert(0, arr(s, bx - gap + 0.05, y + h / 2, bx - 0.04, y + h / 2, color=arrow_color))
        groups.append(g)
    return groups


def set_notes(slide, key):
    slide.notes_slide.notes_text_frame.text = NOTES[key]


# ---------------------------------------------------------------- slide cloning (extra section / demo slides)
def clone_slide(prs, src):
    new = prs.slides.add_slide(src.slide_layout)
    for shp in list(new.shapes):
        shp._element.getparent().remove(shp._element)
    rid_map = {}
    for rid, rel in src.part.rels.items():
        if rel.reltype.endswith("/slideLayout") or rel.reltype.endswith("/notesSlide"):
            continue
        if rel.is_external:
            rid_map[rid] = new.part.relate_to(rel.target_ref, rel.reltype, is_external=True)
        else:
            rid_map[rid] = new.part.relate_to(rel.target_part, rel.reltype)
    tree = new.shapes._spTree
    for el in src.shapes._spTree.iterchildren():
        if el.tag.endswith("}nvGrpSpPr") or el.tag.endswith("}grpSpPr"):
            continue
        e = copy.deepcopy(el)
        for sub in e.iter():
            for attr in (qn("r:embed"), qn("r:id"), qn("r:link")):
                v = sub.get(attr)
                if v in rid_map:
                    sub.set(attr, rid_map[v])
        tree.append(e)
    # background (template section slides may carry their own)
    bg = src._element.cSld.find(qn("p:bg"))
    if bg is not None:
        new._element.cSld.insert(0, copy.deepcopy(bg))
    return new


# ================================================================ 0 · cold open
def chips(s, x, y, ids, w=0.95, h=0.4, gap=0.08, size=12):
    out = []
    for i, sid in enumerate(ids):
        sup = sid.startswith("APX")
        b = box(s, x + i * (w + gap), y, w, h, fill=ORANGE if sup else NAVY, radius=0.3)
        label(b, sid, size=size, bold=True, color=WHITE)
        out.append(b)
    return out


def build_coldopen(s):
    a = CASES["A"]["F01"]
    assert not a["passed"] and a["citations_raw"] == ["APX-5"], a["citations_raw"]
    user = box(s, 4.2, 1.1, 8.68, 0.75, fill=NAVY, radius=0.3)
    label(user, [[("Employee:  ", {"bold": True, "color": AMBER}), (a["question"], {"bold": True})]], size=17, color=WHITE)
    bot_t = text(s, X0, 2.05, 4.0, 0.4, "HR assistant (config A)", size=14, bold=True, color=NAVY)
    bot = box(s, X0, 2.45, 7.6, 2.05, fill=LIGHT, line=LINE)
    label(bot, [[(a["answer"], {})]], size=16, color=TEXT, align=PP_ALIGN.LEFT)
    cite = text(s, X0, 4.6, 1.6, 0.4, "Cited:", size=14, bold=True, color=NAVY)
    cchips = chips(s, X0 + 0.9, 4.6, a["citations_raw"])
    checks = text(s, 8.35, 2.0, 4.5, 1.6,
                  [[("✔  ", {"color": GREEN, "bold": True}), ("Fluent and confident", {})],
                   [("✔  ", {"color": GREEN, "bold": True}), ("Cites a real section", {})],
                   [("✔  ", {"color": GREEN, "bold": True}), ("Specific: form, dates, pay", {})]], size=16, spacing=6)
    hr10 = next(l for l in SECTIONS["HR-10"].text.splitlines() if "discontinued" in l).strip("- ").strip()
    reveal = box(s, 8.35, 3.7, 4.53, 2.0, fill=RED_BG, line=RED, line_w=2)
    label(reveal, [[("But HR-10 (2026) says:", {"bold": True, "color": RED, "size": 15})],
                   [(f"“{hr10.split('.')[0]}.”", {"size": 14})],
                   [("APX-5 is the superseded 2025 appendix.", {"size": 13, "color": MUTED})]], color=TEXT)
    q = text(s, X0, 5.1, 7.6, 0.6, "Would you trust this — and fill in form LE-9?", size=24, bold=True, color=ORANGE)
    disclaimer(s)
    animate(s, [[user], [bot_t, bot, cite] + cchips, [checks], [q], [reveal]])


def build_coldabc(s):
    q = box(s, 3.2, 1.05, 7.0, 0.6, fill=NAVY, radius=0.3)
    label(q, f"“{CASES['A']['F01']['question']}”", size=16, bold=True, color=WHITE)
    groups = []
    cw = (W - 0.4) / 3
    verdict = {}
    for i, k in enumerate("ABC"):
        c = CASES[k]["F01"]
        cfg = RUNS[k]["config"]
        x = X0 + i * (cw + 0.2)
        col = GREEN if c["passed"] else RED
        a = arr(s, 6.7, 1.68, x + cw / 2, 2.05, color=MUTED)
        head = box(s, x, 2.08, cw, 0.62, fill=NAVY if k == "B" else LIGHT, line=LINE)
        label(head, [[(cfg["label"], {"bold": True, "size": 15})],
                     [(f"{cfg['retrieval_strategy']} · top-{cfg['top_k']} · prompt {cfg['prompt_version']}", {"size": 12})]],
              color=WHITE if k == "B" else NAVY)
        rt = text(s, x, 2.8, 0.95, 0.35, "Found:", size=12, bold=True, color=MUTED)
        ids = list(dict.fromkeys(c["retrieved_sections"]))
        ch = chips(s, x + 0.8, 2.78, ids, w=0.74, h=0.34, gap=0.04, size=10)
        ans = box(s, x, 3.25, cw, 1.85, fill=WHITE, line=col, line_w=1.75)
        label(ans, (c["answer"] if len(c["answer"]) <= 250 else c["answer"][:c["answer"][:248].rfind(" ")] + " …"), size=13, color=TEXT,
              align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP)
        v = pill(s, x, 5.18, cw, 0.48,
                 ("✔ PASS — corrects the false premise" if c["passed"] else "✘ FAIL — answers from the 2025 appendix"),
                 fill=col, size=13)
        verdict[k] = c["passed"]
        groups.append([a, head, rt, ans, v] + ch)
    assert verdict == {"A": False, "B": True, "C": False}, verdict
    one = oneliner(s, "Same question, same documents — the configuration decides whether the answer is right.")
    disclaimer(s)
    animate(s, [[q]] + groups + [[one]])


# ================================================================ 1 · LLM apps & RAG
def build_llm(s):
    p = node(s, X0, 1.5, 2.6, 1.3, "Your prompt", "“How many days of annual leave do I get?”", size=16, sub_size=12)
    toks = []
    for i, t in enumerate(["How", " many", " days", " of", " annual", " leave", "…"]):
        b = box(s, 3.45 + (i % 4) * 0.82, 1.55 + (i // 4) * 0.6, 0.78, 0.45, fill=NAVY_BG, line=LINE, radius=0.2)
        label(b, t.strip(), size=12, color=NAVY, font=MONO)
        b.text_frame.margin_left = b.text_frame.margin_right = 0
        toks.append(b)
    tl = text(s, 3.45, 2.75, 3.3, 0.35, "split into tokens", size=12, color=MUTED, align=PP_ALIGN.CENTER)
    a1 = arr(s, 3.1, 2.15, 3.42, 2.15)
    m = node(s, 7.15, 1.2, 2.9, 1.9, "LLM", ["predicts the next token,", "again and again"], fill=NAVY, color=WHITE, size=22,
             sub_size=13)
    a2 = arr(s, 6.75, 2.15, 7.12, 2.15)
    o = node(s, 10.45, 1.5, 2.43, 1.3, "Fluent answer", "“You get 18 days…?”", fill=PEACH, color=DARK, size=16, sub_size=12)
    a3 = arr(s, 10.08, 2.15, 10.42, 2.15)
    know = card(s, X0, 3.45, 6.05, 2.25, "What it knows", ["Public text up to its training cut-off",
                                                           "Language patterns, general facts"], accent=GREEN, size=15)
    dont = card(s, 6.83, 3.45, 6.05, 2.25, "What it does NOT know", ["Your company’s 2026 handbook",
                                                                    "Which policy is current — it still sounds sure"],
                accent=RED, size=15)
    one = oneliner(s, "An LLM is a brilliant guesser of the next word — not a database of your facts.")
    animate(s, [[p], [a1, tl] + toks, [a2, m], [a3, o], know, dont, [one]])


def build_rag(s):
    ch_b = chunk_sections(list(SECTIONS.values()), RUNS["B"]["config"]["chunk_size"], RUNS["B"]["config"]["chunk_overlap"])
    m = RUNS["B"]["models"]
    t1 = text(s, X0, 1.05, 6, 0.35, "OFFLINE — prepare the book once", size=14, bold=True, color=ORANGE)
    off = flow_row(s, [("Handbook", "1 Markdown file"), ("Sections", f"{len(SECTIONS)} IDs: HR-01…APX-5"),
                       ("Chunks", f"{len(ch_b)} pieces (400/80)"), ("Embed + index", ["BM25 word index", m["embedding_model"]])],
                   X0, 1.45, 1.15, gap=0.45, size=15, sub_size=12)
    t2 = text(s, X0, 2.95, 6, 0.35, "ONLINE — every question", size=14, bold=True, color=NAVY)
    on = flow_row(s, [("Question", None), ("Retrieve top-k", "best matching chunks"),
                      ("Prompt", "rules + excerpts + question"), ("Gemini", m["generator"]["model"], NAVY, WHITE),
                      ("JSON answer", "answerable · answer · citations", PEACH, DARK)],
                  X0, 3.35, 1.15, gap=0.4, size=15, sub_size=11)
    wo = (W - 0.45 * 3) / 4
    wn = (W - 0.4 * 4) / 5
    x_idx = X0 + 3 * (wo + 0.45) + wo / 2
    x_ret = X0 + (wn + 0.4) + wn / 2
    l1 = line(s, x_idx, 2.6, x_idx, 2.85, color=ORANGE)
    l2 = line(s, x_idx, 2.85, x_ret + 0.3, 2.85, color=ORANGE)
    l3 = arr(s, x_ret + 0.3, 2.85, x_ret + 0.3, 3.33, color=ORANGE)
    why = text(s, X0, 4.7, W, 1.05, [[("Why it helps: ", {"bold": True, "color": NAVY}),
                                      ("the model reads YOUR current documents at question time, and must cite them. ", {}),
                                      ("Why it can still fail: ", {"bold": True, "color": RED}),
                                      ("wrong chunks retrieved, or the model mis-uses the right ones.", {})]], size=15)
    one = oneliner(s, "RAG = search first, then let the LLM answer from what was found — an open-book exam.")
    animate(s, [[t1] + sum(off, []), [t2] + sum(on, []), [l1, l2, l3], [why], [one]])


def build_chunking(s):
    sec = SECTIONS["HR-02"]
    L = len(sec.text)
    ca = chunk_sections([sec], 800, 0)
    cb = chunk_sections([sec], 400, 80)
    tot_a = len(chunk_sections(list(SECTIONS.values()), 800, 0))
    tot_b = len(chunk_sections(list(SECTIONS.values()), 400, 80))
    x, wbar = 3.2, 9.6
    scale = wbar / max(L, 800)
    title = text(s, X0, 1.05, W, 0.4, [[("One section, cut two ways — ", {"bold": True, "color": NAVY}),
                                        (f"HR-02 “{sec.title}” = {L} characters", {})]], size=15)
    doc = box(s, x, 1.6, L * scale, 0.55, fill=GREY, line=LINE, radius=0.1)
    label(doc, "HR-02 text", size=13, color=TEXT)
    dl = text(s, X0, 1.65, 2.6, 0.45, "The section", size=15, bold=True, color=TEXT)
    la = text(s, X0, 2.5, 2.7, 0.9, [[("A: 800 / 0", {"bold": True, "size": 17})], [("size / overlap", {"size": 12, "color": MUTED})]], color=NAVY)
    ga = [la]
    for c in ca:
        b = box(s, x, 2.55, len(c.text) * scale, 0.7, fill=NAVY, radius=0.1)
        label(b, f"{c.chunk_id} · {len(c.text)} chars", size=13, bold=True, color=WHITE)
        ga.append(b)
    ga.append(text(s, x, 3.3, 9.5, 0.4, f"1 big chunk per section → {tot_a} chunks in the whole handbook", size=13, color=MUTED))
    lb = text(s, X0, 3.9, 2.7, 0.9, [[("B: 400 / 80", {"bold": True, "size": 17})], [("size / overlap", {"size": 12, "color": MUTED})]], color=ORANGE)
    gb = [lb]
    start = 0
    for i, c in enumerate(cb):
        y = 3.95 + i * 0.5
        b = box(s, x + start * scale, y, len(c.text) * scale, 0.42, fill=ORANGE, radius=0.15)
        label(b, f"{c.chunk_id} · {len(c.text)} chars", size=12, bold=True, color=WHITE)
        gb.append(b)
        start += len(c.text) - 80
    ov = text(s, x + (len(cb[0].text) - 80) * scale - 0.2, 4.95, 5.5, 0.4, "↑ shared 80-char overlap keeps sentences whole",
              size=13, color=ORANGE, bold=True)
    gb.append(text(s, x + 6.6, 3.95, 3.0, 0.4, f"→ {tot_b} chunks in total", size=13, color=MUTED))
    one = oneliner(s, "Small chunks = sharper search hits; overlap = no fact cut in half. Too small loses context.")
    animate(s, [[title, doc, dl], ga, gb + [ov], [one]])


def build_search(s):
    x01 = CASES["B"]["X01"]["retrieved"]
    cos = {r["chunk_id"]: r["components"]["embedding_cosine"] for r in x01}
    lp = box(s, X0, 1.1, 6.05, 4.6, fill=LIGHT, line=LINE)
    lt = text(s, X0 + 0.2, 1.18, 5.7, 0.45, "Lexical: match the WORDS", size=17, bold=True, color=NAVY)
    qq = text(s, X0 + 0.2, 1.7, 5.7, 0.4, [[("Query: ", {"bold": True}), ("How many ", {}), ("days", {"bold": True, "color": ORANGE}),
                                           (" of ", {}), ("annual leave", {"bold": True, "color": ORANGE}), (" do I get per ", {}),
                                           ("year", {"bold": True, "color": ORANGE}), ("?", {})]], size=14)
    hit = box(s, X0 + 0.2, 2.2, 5.65, 0.85, fill=WHITE, line=LINE)
    label(hit, [[("HR-02: “… 24 ", {}), ("days", {"bold": True, "color": ORANGE}), (" of paid ", {}),
                 ("annual leave", {"bold": True, "color": ORANGE}), (" per calendar ", {}), ("year", {"bold": True, "color": ORANGE}),
                 (" …”", {})]], size=13, align=PP_ALIGN.LEFT)
    defs = text(s, X0 + 0.2, 3.2, 5.7, 2.4, [
        [("TF-IDF", {"bold": True, "color": NAVY}), (" (Term Frequency–Inverse Document Frequency): rare shared words count more", {})],
        [("BM25", {"bold": True, "color": NAVY}), (" (Best Matching 25): TF-IDF + repeats saturate + long chunks penalised", {})],
        [("Weak spot: ", {"bold": True, "color": RED}), ("“time off” ≠ “leave” — no shared word, no hit", {})]], size=14, spacing=8)
    rp = box(s, 6.83, 1.1, 6.05, 4.6, fill=LIGHT, line=LINE)
    rt = text(s, 7.03, 1.18, 5.7, 0.45, "Semantic: match the MEANING", size=17, bold=True, color=PURPLE)
    ox, oy, R = 7.3, 3.95, 2.0
    vecs = [("query", 37, NAVY), ("HR-02", 29, GREEN), ("APX-1", 45, ORANGE), ("HR-05 (travel)", 3, SOFT)]
    vg = []
    for nm, ang, col in vecs:
        ex, ey = ox + R * math.cos(math.radians(ang)), oy - R * math.sin(math.radians(ang))
        vg.append(arr(s, ox, oy, ex, ey, color=col, width=2.75))
        off = (-1.2, 0.08) if nm.startswith("HR-05") else (0.03, -0.3)
        vg.append(text(s, ex + off[0], ey + off[1], 1.5, 0.35, nm, size=12, bold=True, color=col))
    vt = text(s, 10.25, 1.75, 2.55, 3.4, [
        [("Embedding", {"bold": True, "color": PURPLE}), (" = 768 numbers that encode meaning", {})],
        [("Cosine similarity", {"bold": True, "color": PURPLE}), (" = how small the angle is", {})],
        [("Real X01 cosine:", {"bold": True})], [(f"APX-1 (2025)  {cos['APX-1#1']:.3f}", {"color": ORANGE, "bold": True})],
        [(f"HR-02 (2026)  {cos['HR-02#1']:.3f}", {"color": GREEN, "bold": True})]],
        size=13, spacing=8)
    vnote = text(s, 7.03, 4.3, 3.1, 1.3, "Angles are illustrative. Weak spot: the 2025 text means almost the same.",
                 size=12, color=MUTED, italic=True)
    one = oneliner(s, "Words find exact terms, meaning finds paraphrases — so we use both (hybrid).")
    source(s, f"Cosine values: runs/demo/B-improved.json, case X01 ({RUNS['B']['models']['embedding_model']})")
    animate(s, [[lp, lt, qq], [hit], [defs], [rp, rt] + vg, [vt, vnote], [one]])


def build_rrf(s):
    rows_src = CASES["B"]["X01"]["retrieved"]
    k = 60
    form = box(s, X0, 1.1, 4.2, 1.7, fill=NAVY, radius=0.08)
    label(form, [[("RRF score of a chunk", {"bold": True, "size": 15})],
                 [("Σ  1 / (60 + rank)", {"bold": True, "size": 24, "font": MONO})],
                 [("one term per ranking it appears in", {"size": 12})]], color=WHITE)
    expl = text(s, X0, 2.95, 4.2, 2.8, [
        [("Reciprocal Rank Fusion", {"bold": True, "color": NAVY}),
         (" uses only ranks, never raw scores — BM25 points and cosine values never need the same scale.", {})],
        [("60", {"bold": True, "color": ORANGE}), (" damps the gap between rank 1 and rank 2.", {})]], size=14, spacing=8)
    rows = [["Chunk", "BM25 rank", "Embed. rank", "1/(60+r₁) + 1/(60+r₂)", "Fused"]]
    fills = {}
    for i, r in enumerate(rows_src, start=1):
        c = r["components"]
        sc = 1 / (k + c["bm25_rank"]) + 1 / (k + c["embedding_rank"])
        assert abs(sc - r["score"]) < 1e-4, (sc, r["score"])
        rows.append([r["chunk_id"], str(c["bm25_rank"]), str(c["embedding_rank"]),
                     f"1/{k + c['bm25_rank']} + 1/{k + c['embedding_rank']} = {sc:.4f}", f"#{r['rank']}"])
        if r["section_id"].startswith("APX"):
            fills.update({(i, j): RED_BG for j in range(5)})
        elif r["section_id"] == "HR-02":
            fills.update({(i, j): GREEN_BG for j in range(5)})
    tl = text(s, 4.95, 1.05, 7.9, 0.4, [[("Worked example (real): ", {"bold": True, "color": NAVY}),
                                         ("config B, X01 “annual leave per year?”", {})]], size=14)
    tb = table(s, 4.95, 1.5, 7.93, 3.3, rows, col_w=[1.45, 1.25, 1.45, 2.93, 0.85], size=13, fills=fills)
    note = text(s, 4.95, 4.95, 7.93, 0.8, [[("Both rankers put the 2025 chunk APX-1 first. ", {"bold": True, "color": RED}),
                                           ("Fusion can’t fix a trap both searchers fall for — the prompt (or structure) must.", {})]],
                size=14)
    one = oneliner(s, "Hybrid search = two judges vote with their rankings; agreement wins.")
    source(s, "Source: runs/demo/B-improved.json, case X01 retrieved[].components (bm25_rank, embedding_rank); "
              "ragops/retrieval.py rrf_k = 60")
    animate(s, [[form], [expl], [tl, tb], [note], [one]])


# ================================================================ 2 · Evaluation
def build_tests(s):
    t1 = text(s, X0, 1.05, 6, 0.4, "Unit test — one input, one exact answer", size=16, bold=True, color=NAVY)
    u = flow_row(s, [("Input", "annual_leave_days()"), ("Function", "deterministic code"), ("Output", "24"),
                     ("assert == 24", "✔ pass / ✘ fail", GREEN_BG, GREEN)], X0, 1.5, 0.95, gap=0.5, size=16, sub_size=13)
    t2 = text(s, X0, 2.75, 8, 0.4, "LLM evaluation — many inputs, many valid answers", size=16, bold=True, color=ORANGE)
    ph = []
    for i, t in enumerate(["“How many leave days?”", "“Annual leave per year?”", "“How much PTO do I get?”"]):
        b = box(s, X0, 3.2 + i * 0.55, 2.75, 0.48, fill=LIGHT, line=LINE, radius=0.2)
        label(b, t, size=12, color=NAVY)
        ph.append(b)
    bot = node(s, 3.75, 3.4, 1.9, 1.2, "RAG bot", "free text out", fill=NAVY, color=WHITE, size=16, sub_size=12)
    a1 = arr(s, 3.25, 4.0, 3.72, 4.0)
    outs = []
    for i, (t, col) in enumerate([("“24 days a year”", GREEN), ("“You get twenty-four days”", GREEN), ("“I can’t find that” — sometimes right!", AMBER)]):
        b = box(s, 6.2, 3.2 + i * 0.55, 3.0, 0.48, fill=WHITE, line=col, line_w=1.5, radius=0.2)
        label(b, t, size=12, color=TEXT)
        outs.append(b)
    a2 = arr(s, 5.68, 4.0, 6.17, 4.0)
    sc = node(s, 9.75, 3.2, 3.13, 1.6, "Labels + metrics", ["over 28 cases", "→ thresholds → gate"], fill=PEACH, color=DARK, size=16,
              sub_size=13)
    a3 = arr(s, 9.23, 4.0, 9.72, 4.0)
    keep = text(s, X0, 5.0, W, 0.7, [[("We still keep unit tests ", {"bold": True, "color": NAVY}),
                                      ("for the deterministic parts: chunking, metrics, JSON parsing, the gate logic.", {})]], size=15)
    one = oneliner(s, "Tests check code; evaluations check behaviour — you need both.")
    animate(s, [[t1] + sum(u, []), [t2] + ph, [a1, bot], [a2] + outs, [a3, sc], [keep], [one]])


def build_levels(s):
    t1 = text(s, X0, 1.0, 8, 0.4, "WHAT to evaluate — four levels", size=15, bold=True, color=NAVY)
    specs = [("Model", "Is this model good at the task?", NAVY), ("Application", "Does prompt + retrieval + format work together?", PURPLE),
             ("RAG", "Right evidence found? Used correctly?", ORANGE), ("Agent", "Right tool, right arguments, right steps?", GREEN)]
    w = (W - 0.45) / 4
    g1 = [t1]
    for i, (n, q, col) in enumerate(specs):
        x = X0 + i * (w + 0.15)
        h = box(s, x, 1.42, w, 0.55, fill=col, radius=0.15)
        label(h, n, size=17, bold=True, color=WHITE)
        b = box(s, x, 1.97, w, 0.95, fill=LIGHT, line=ORANGE if n == "RAG" else LINE, line_w=2.5 if n == "RAG" else 1)
        label(b, q, size=14, color=TEXT)
        g1 += [h, b]
    tag = pill(s, X0 + 2 * (w + 0.15) + w - 1.6, 1.12, 1.6, 0.34, "today’s focus", size=11)
    t2 = text(s, X0, 3.15, 8, 0.4, "HOW to score — four methods", size=15, bold=True, color=NAVY)
    meth = [("Rule-based", "facts, JSON, citations", "≈ free · our gate"), ("Similarity", "embeddings, ROUGE", "cheap · similar ≠ correct"),
            ("LLM-as-a-judge", "faithfulness, relevance", "API calls · can be wrong"), ("Human review", "ground truth", "slow · expensive")]
    g2 = [t2]
    for i, (n, what, cost) in enumerate(meth):
        x = X0 + i * (w + 0.15)
        b = node(s, x, 3.6, w, 1.25, n, [what, cost], fill=WHITE, color=NAVY, line_c=LINE, size=16, sub_size=13)
        g2.append(b)
    ramp = arr(s, X0 + 0.2, 5.25, X0 + W - 0.2, 5.25, color=ORANGE, width=3)
    rl = text(s, X0, 5.32, W, 0.4, "more nuance, more cost, less repeatable  →", size=13, color=ORANGE, bold=True, align=PP_ALIGN.RIGHT)
    one = oneliner(s, "Pick the level you care about, then the cheapest method that can see the problem.")
    animate(s, [g1 + [tag], g2, [ramp, rl], [one]])


def ev_mode(c):
    return [c["expected_behavior"], c["failure_mode"]]


def build_anatomy(s):
    c = EVAL_BY_ID["X01"]
    lines = ["{",
             f'  "id": "{c["id"]}",  "case_type": "{c["case_type"]}",',
             f'  "question": "{c["question"]}",',
             f'  "expected_answerable": {str(c["expected_answerable"]).lower()},',
             f'  "required_facts":  [["{c["required_facts"][0][0]}", "{c["required_facts"][0][1]}", …]],',
             f'  "forbidden_facts": [["{c["forbidden_facts"][0][0]}", …]],',
             f'  "relevant_sections":   {json.dumps(c["relevant_sections"])},',
             f'  "misleading_sections": {json.dumps(c["misleading_sections"])},',
             f'  "gate_critical": {str(c["gate_critical"]).lower()}',
             "}"]
    cb = code(s, X0, 1.1, 7.45, 2.75, lines, size=13)
    why = card(s, X0, 4.05, 7.45, 1.65, "Why this case exists", ev_mode(c), accent=ORANGE, size=14)
    callouts = [(2, "The user’s words — never says “2026”", NAVY),
                (3, "Should it answer at all? (vs refuse)", NAVY),
                (4, "Must contain one of these phrasings", GREEN),
                (5, "Must NOT contain the 2025 value", RED),
                (6, "Where the evidence lives (section ID)", NAVY),
                (7, "The trap that looks right", ORANGE),
                (8, "Fails → the release is blocked", ORANGE)]
    groups = [cb + why]
    lh = 0.231
    for n, (ln, msg, col) in enumerate(callouts, start=1):
        y_code = 1.35 + ln * lh
        y = 1.1 + (n - 1) * 0.66
        mk = circle_num(s, 7.5, y_code - 0.13, n, fill=col, d=0.26, size=9)
        ln_ = line(s, 7.76, y_code, 8.2, y + 0.29, color=col, width=1.25)
        cn = circle_num(s, 8.2, y + 0.06, n, fill=col, d=0.46, size=13)
        t = text(s, 8.8, y, 4.1, 0.6, msg, size=14, color=TEXT, anchor=MSO_ANCHOR.MIDDLE)
        groups.append([mk, ln_, cn, t])
    one = oneliner(s, "A test case = question + expected behaviour + where the evidence is + what must never appear.")
    source(s, "Source: data/evaluation/hr_eval.jsonl, case X01 (abridged: some fields and fact variants omitted)")
    animate(s, [groups[0]] + groups[1:] + [[one]])


def build_casetypes(s):
    counts = Counter(c["case_type"] for c in EVAL)
    order = [("direct", "Direct", NAVY), ("multi_section", "Multi-section", NAVY), ("unanswerable", "Unanswerable", PURPLE),
             ("false_premise", "False premise", PURPLE), ("distractor", "2025-policy trap", ORANGE)]
    ex = {}
    for c in EVAL:
        ex.setdefault(c["case_type"], c)
    groups = []
    for i, (k, nm, col) in enumerate(order):
        y = 1.1 + i * 0.83
        lab = text(s, X0, y + 0.08, 2.25, 0.62, nm, size=16, bold=True, color=col, anchor=MSO_ANCHOR.MIDDLE)
        bar = box(s, 2.75, y + 0.08, counts[k] * 0.42, 0.62, fill=col, radius=0.15)
        label(bar, str(counts[k]), size=18, bold=True, color=WHITE)
        q = ex[k]["question"]
        q = q if len(q) <= 100 else q[:q[:98].rfind(" ")] + " …"
        exq = text(s, 6.3, y + 0.0, 6.58, 0.78, [[(f"{ex[k]['id']}: ", {"bold": True, "color": col}), (f"“{q}”", {})]], size=13,
                   anchor=MSO_ANCHOR.MIDDLE)
        groups.append([lab, bar, exq])
    tot = text(s, 6.3, 5.3, 6.58, 0.45, f"{len(EVAL)} cases in total · {sum(1 for c in EVAL if c['gate_critical'])} are gate-critical",
               size=15, bold=True, color=NAVY)
    one = oneliner(s, "Test the happy path AND the traps: refuse, correct the premise, ignore old policy.")
    animate(s, groups + [[tot], [one]])


def build_retrieval(s):
    case = CASES["A"]["X01"]
    ranked = case["retrieved_sections"]
    rel = EVAL_BY_ID["X01"]["relevant_sections"]
    m3 = retrieval_metrics(ranked, rel, "any", 3)
    m1 = retrieval_metrics(ranked[:1], rel, "any", 1)
    assert ranked == ["APX-1", "HR-02", "APX-5"] and m3["recall_at_k"] == 1.0 and m1["recall_at_k"] == 0.0
    dcg = sum((1.0 if sid in rel else 0.0) / math.log2(i + 2) for i, sid in enumerate(ranked))
    ndcg = dcg / 1.0
    tl = text(s, X0, 1.05, W, 0.4, [[("Real ranking — ", {"bold": True, "color": NAVY}),
                                     (f"config A, X01 “{case['question']}” · relevant = HR-02", {})]], size=14)
    rk = []
    for i, sid in enumerate(ranked):
        good = sid in rel
        b = box(s, X0 + 1.4 + i * 3.4, 1.55, 2.9, 0.85, fill=GREEN_BG if good else RED_BG, line=GREEN if good else RED, line_w=2)
        label(b, [[(f"#{i + 1}  {sid}", {"bold": True, "size": 17})],
                  [("2026 · relevant ✔" if good else "2025 superseded ✘", {"size": 12, "color": GREEN if good else RED})]])
        rk.append(b)
    mets = [("Precision@3", "≈ context precision", "relevant ÷ k", "1 / 3 = 0.33"),
            ("Recall@3", "≈ context recall", "evidence found in top 3?", "yes → 1"),
            ("Recall@1", "", "evidence at #1?", "no → 0"),
            ("MRR", "Mean Reciprocal Rank", "1 ÷ first relevant rank", "1 / 2 = 0.5"),
            ("nDCG@3", "Normalized Discounted Cumulative Gain", "hits lower down count less", f"1/log₂(3) = {ndcg:.2f}")]
    w = (W - 0.6) / 5
    mg = []
    for i, (n, alias, how, calc) in enumerate(mets):
        x = X0 + i * (w + 0.15)
        b = box(s, x, 2.7, w, 2.55, fill=LIGHT, line=LINE)
        t = text(s, x + 0.1, 2.78, w - 0.2, 2.4, [[(n, {"bold": True, "size": 18, "color": NAVY})],
                                                  [(alias, {"size": 11, "color": MUTED})],
                                                  [(how, {"size": 13})],
                                                  [(calc, {"size": 17, "bold": True, "color": ORANGE})]], spacing=6,
                 align=PP_ALIGN.CENTER)
        mg.append([b, t])
    note = text(s, X0, 5.35, W, 0.45, [[("Recall@3 says “found”, Recall@1 says “buried” — ", {"bold": True, "color": RED}),
                                       ("keep only the top chunk (config C) and the 2026 evidence is gone.", {})]], size=14)
    one = oneliner(s, "Retrieval metrics ask: did the right page reach the model, and how high up?")
    animate(s, [[tl] + rk] + mg + [[note], [one]])


def build_answer(s):
    c = CASES["C"]["X01"]
    assert not c["correct"] and c["legacy_contamination"] and c["citations"]["valid"] and c["abstention_correct"]
    ans = box(s, 4.35, 2.15, 4.65, 1.65, fill=NAVY, radius=0.08)
    label(ans, [[("Config C answer to X01", {"bold": True, "size": 13, "color": AMBER})],
                [(f"“{c['answer']}”", {"size": 16, "bold": True})],
                [(f"cites {', '.join(c['citations_raw'])}", {"size": 12})]], color=WHITE)
    ev = EVAL_BY_ID["X01"]
    tiles = [("Correctness", "required facts present?", f"✘ missing “{ev['required_facts'][0][0]}”", RED),
             ("Abstention", "answered when it should?", "✔ answered", GREEN),
             ("False premise", "corrected a wrong assumption?", "– not this case type", MUTED),
             ("Citation validity", "cited IDs real & retrieved?", "✔ APX-1 was retrieved", GREEN),
             ("Legacy contamination", "a 2025 value leaked in?", f"✘ “{c['legacy_contamination'][0][0] if isinstance(c['legacy_contamination'][0], list) else c['legacy_contamination'][0]}”", RED),
             ("Error rate", "did the call fail?", "✔ no error", GREEN)]
    groups = []
    for i, (n, q, res, col) in enumerate(tiles):
        left = i < 3
        x = X0 if left else 9.48
        y = 1.1 + (i % 3) * 1.55
        b = box(s, x, y, 3.4, 1.35, fill=LIGHT, line=col, line_w=1.75)
        t = text(s, x + 0.12, y + 0.05, 3.15, 1.25, [[(n, {"bold": True, "size": 15, "color": NAVY})], [(q, {"size": 12, "color": MUTED})],
                                                    [(res, {"bold": True, "size": 14, "color": col})]], spacing=2)
        a = arr(s, 3.88, y + 0.67, 4.32, 2.97, color=LINE) if left else arr(s, 9.45, y + 0.67, 9.03, 2.97, color=LINE)
        groups.append([b, t, a])
    one = oneliner(s, "Six cheap, deterministic checks — same answer in, same score out, recomputable by hand.")
    animate(s, [[ans]] + groups + [[one]])


def build_judge(s):
    c = CASES["C"]["F01"]
    jd = c["judge"]
    assert jd["faithfulness"] == "supported" and not c["passed"]
    ins = []
    for i, (t, sub) in enumerate([("Question", "encash unused leave?"), ("Passage", " · ".join(c["retrieved_sections"]) + " (2025 appendix)"),
                                  ("Answer", "form LE-9, by 15 Dec")]):
        ins.append(node(s, X0, 1.15 + i * 0.95, 2.9, 0.8, t, sub, size=15, sub_size=12))
    j = node(s, 4.1, 1.55, 2.6, 1.8, "Judge LLM", [jd["model"], "≠ generator model"], fill=NAVY, color=WHITE, size=17, sub_size=12)
    ja = [arr(s, 3.38, 1.55 + i * 0.95, 4.07, 2.45) for i in range(3)]
    v1 = node(s, 7.25, 1.3, 5.63, 0.95, f"Judge: “{jd['faithfulness']}” ✔", "the answer matches the passage", fill=GREEN_BG,
              color=GREEN, line_c=GREEN, size=17, sub_size=13)
    va = arr(s, 6.73, 2.1, 7.22, 1.8, color=GREEN)
    lab = node(s, 7.25, 2.5, 5.63, 0.95, "Labels: FAIL ✘", "should decline: encashment ended 1 Jan 2026 (HR-10)", fill=RED_BG,
               color=RED, line_c=RED, size=17, sub_size=13)
    la = arr(s, 6.73, 2.6, 7.22, 2.97, color=RED)
    big = text(s, 8.0, 4.25, 4.88, 1.0, "Faithful ≠ correct", size=32, bold=True, color=ORANGE, align=PP_ALIGN.CENTER)
    pit = card(s, X0, 4.0, 7.2, 1.7, "Use a judge for nuance, not as the gate", [
        "Checks the passage, not the truth", "Biased (length, position, self-preference); calibrate vs humans"],
               accent=NAVY, size=14)
    one = oneliner(s, "A judge can only grade against what it is shown — wrong evidence, “right” grade.")
    source(s, "Source: runs/demo/C-costcut.json, case F01 (judge field, real response)")
    animate(s, [ins, ja + [j], [va, v1], [la, lab], [big], pit, [one]])


# ================================================================ 3 · Experiments A/B/C
def build_configs(s):
    cfg = {k: RUNS[k]["config"] for k in "ABC"}
    cols = [("Retrieval", lambda c: {"tfidf": "TF-IDF (words)", "hybrid": "Hybrid: BM25 + embeddings"}.get(c["retrieval_strategy"], c["retrieval_strategy"])),
            ("Chunks", lambda c: f"{c['chunk_size']} / {c['chunk_overlap']}"),
            ("Top-k", lambda c: f"top-{c['top_k']}"),
            ("Prompt", lambda c: {"v1": "v1 “be helpful”", "v2": "v2 grounded + rules", "v3": "v3 one line"}[c["prompt_version"]]),
            ("Context shows", lambda c: {"ids": "IDs only", "titled": "IDs + titles"}[c["context_format"]])]
    xs = [2.2, 5.0, 6.75, 8.2, 10.4]
    ws = [2.65, 1.6, 1.3, 2.05, 1.6]
    hdr = []
    for (n, _), x, w in zip(cols, xs, ws):
        hdr.append(text(s, x, 1.1, w, 0.4, n, size=14, bold=True, color=MUTED, align=PP_ALIGN.CENTER))
    groups = [hdr]
    story = {"A": "the first demo that “worked”", "B": "the fix = approved reference", "C": "a teammate’s cost-saving PR"}
    for r, k in enumerate("ABC"):
        y = 1.6 + r * 1.3
        nm = node(s, X0, y, 1.6, 0.95, cfg[k]["label"].split(" · ")[0], cfg[k]["label"].split(" · ")[1], fill=NAVY if k == "B" else LIGHT,
                  color=WHITE if k == "B" else NAVY, size=20, sub_size=12)
        g = [nm, arr(s, 2.07, y + 0.47, 2.18, y + 0.47)]
        for (n, f), x, w in zip(cols, xs, ws):
            v = f(cfg[k])
            diff = k != "B" and v != f(cfg["B"])
            b = box(s, x, y + 0.12, w, 0.72, fill=ORANGE if diff else (NAVY_BG if k == "B" else WHITE), line=LINE, radius=0.15)
            label(b, v, size=13, bold=diff, color=WHITE if diff else TEXT)
            g.append(b)
        g.append(text(s, 12.05, y + 0.1, 0.9, 0.8, "→ Gemini", size=12, color=MUTED, anchor=MSO_ANCHOR.MIDDLE))
        g.append(text(s, 2.2, y + 0.86, 9.8, 0.35, story[k], size=12, color=MUTED, italic=True))
        groups.append(g)
    leg = text(s, X0, 5.45, W, 0.4, [[("■ ", {"color": ORANGE, "size": 16}), ("= differs from B.  ", {"bold": True}),
                                     ("A→B changes 5 things (B is better, but we can’t say why). B→C changes 2 — a clean experiment.", {})]],
               size=14)
    one = oneliner(s, "Same model, same 28 questions, same scoring — only the configuration changes.")
    animate(s, groups + [[leg], [one]])


def build_results(s):
    rows = [("A", RUNS["A"]["config"]["label"], SOFT), ("B", RUNS["B"]["config"]["label"], NAVY), ("C", RUNS["C"]["config"]["label"], ORANGE)]
    groups = []
    tl = text(s, X0, 1.05, 6.3, 0.4, f"Cases passed (of {N})", size=15, bold=True, color=NAVY)
    unit = 5.0 / N
    for i, (k, nm, col) in enumerate(rows):
        y = 1.55 + i * 1.05
        lab = text(s, X0, y, 1.6, 0.75, nm.split(" · ")[0] + " · " + nm.split(" · ")[1], size=14, bold=True, color=TEXT,
                   anchor=MSO_ANCHOR.MIDDLE)
        track = box(s, 2.1, y + 0.1, N * unit, 0.6, fill=GREY, radius=0.2)
        bar = box(s, 2.1, y + 0.1, S[k]["passed"] * unit, 0.6, fill=col, radius=0.2)
        label(bar, f"{S[k]['passed']} / {N}", size=16, bold=True, color=WHITE)
        groups.append([lab, track, bar])
    trs = [["Metric", "A", "B", "C"],
           ["Correctness", pct(S["A"]["correctness"]), pct(S["B"]["correctness"]), pct(S["C"]["correctness"])],
           ["Abstention accuracy", pct(S["A"]["abstention_accuracy"]), pct(S["B"]["abstention_accuracy"]), pct(S["C"]["abstention_accuracy"])],
           ["Recall@k", pct(S["A"]["recall_at_k"]), pct(S["B"]["recall_at_k"]), pct(S["C"]["recall_at_k"])],
           ["MRR", f"{S['A']['mrr']:.2f}", f"{S['B']['mrr']:.2f}", f"{S['C']['mrr']:.2f}"],
           ["Answers with 2025 values", str(S["A"]["legacy_contamination_cases"]), str(S["B"]["legacy_contamination_cases"]),
            str(S["C"]["legacy_contamination_cases"])],
           ["2025 traps failed (of 4)", str(S["A"]["critical_failed"]), str(S["B"]["critical_failed"]), str(S["C"]["critical_failed"])]]
    fills = {(r, 3): RED_BG for r in range(1, 7)}
    fills.update({(r, 2): GREEN_BG for r in range(1, 7)})
    tb = table(s, 7.3, 1.1, 5.58, 3.6, trs, col_w=[2.7, 0.96, 0.96, 0.96], size=13, fills=fills)
    note = text(s, X0, 4.85, W, 0.85, [[("Read it like a doctor: ", {"bold": True, "color": NAVY}),
                                       (f"B fixed the cold-open question; C is cheaper but fails {N - S['C']['passed']} cases, "
                                        f"including {S['C']['critical_failed']} of the 4 old-policy traps.", {})]], size=15)
    one = oneliner(s, "Numbers over one demo answer: B is the reference, C must not ship.")
    source(s, "Source: runs/demo/A-baseline.json, B-improved.json, C-costcut.json (recorded real Gemini runs, "
              f"dataset {RUNS['B']['dataset']['version']})")
    animate(s, [[tl] + groups[0], groups[1], groups[2], [tb], [note], [one]])


def build_layers(s):
    start = node(s, X0, 1.1, 2.6, 0.8, "A failed case", None, fill=NAVY, color=WHITE, size=16)
    d1 = box(s, 3.55, 0.98, 3.3, 1.05, fill=AMBER_BG, line=AMBER, shape=MSO_SHAPE.DIAMOND, line_w=1.5)
    label(d1, "Right section retrieved?", size=13, bold=True, color=DARK)
    a1 = arr(s, 3.07, 1.5, 3.53, 1.5)
    r1 = node(s, 3.75, 2.75, 2.9, 1.0, "RETRIEVAL failure", "fix search: k, chunks, hybrid, ToC", fill=RED_BG, color=RED, line_c=RED,
              size=15, sub_size=12)
    a2 = arr(s, 5.2, 2.05, 5.2, 2.72, color=RED)
    n1 = text(s, 5.25, 2.15, 0.6, 0.35, "no", size=13, bold=True, color=RED)
    d2 = box(s, 7.35, 0.98, 3.3, 1.05, fill=AMBER_BG, line=AMBER, shape=MSO_SHAPE.DIAMOND, line_w=1.5)
    label(d2, "Answer & behaviour right?", size=13, bold=True, color=DARK)
    a3 = arr(s, 6.87, 1.5, 7.33, 1.5)
    y1 = text(s, 6.88, 1.08, 0.5, 0.35, "yes", size=13, bold=True, color=GREEN)
    r2 = node(s, 7.55, 2.75, 2.9, 1.0, "GENERATION failure", "fix prompt, model, output rules", fill=RED_BG, color=RED, line_c=RED,
              size=15, sub_size=12)
    a4 = arr(s, 9.0, 2.05, 9.0, 2.72, color=RED)
    n2 = text(s, 9.05, 2.15, 0.6, 0.35, "no", size=13, bold=True, color=RED)
    ok = node(s, 11.15, 1.1, 1.73, 0.8, "Evaluator?", "check the label", fill=GREEN_BG, color=GREEN, line_c=GREEN, size=14, sub_size=11)
    a5 = arr(s, 10.67, 1.5, 11.12, 1.5, color=GREEN)
    y2 = text(s, 10.65, 1.08, 0.5, 0.35, "yes", size=13, bold=True, color=GREEN)
    cnt = {k: Counter(c["failure_layer"] for c in RUNS[k]["cases"] if not c["passed"]) for k in "ABC"}
    rows = [["Real failed cases", "retrieval", "generation", "both", "total"]]
    for k in "ABC":
        c = cnt[k]
        rows.append([RUNS[k]["config"]["label"], str(c.get("retrieval", 0)), str(c.get("generation", 0)),
                     str(c.get("retrieval+generation", 0)), str(sum(c.values()))])
    tb = table(s, X0, 4.05, 8.2, 1.65, rows, col_w=[2.6, 1.4, 1.5, 1.2, 1.5], size=13)
    side = text(s, 8.95, 4.05, 3.93, 1.7, [[("“Both” is common: ", {"bold": True, "color": NAVY}),
                                           ("C kept only the 2025 chunk AND its one-line prompt had no rule to reject it.", {})]], size=14)
    one = oneliner(s, "Before fixing anything, find the layer that broke — retrieval or generation.")
    animate(s, [[start, a1, d1], [a2, n1, r1], [a3, y1, d2], [a4, n2, r2], [a5, y2, ok], [tb], [side], [one]])


def build_tradeoff(s):
    ox, oy, pw, ph = 1.3, 5.0, 5.6, 3.6
    xmax, ymin, ymax = 900, 18, 28
    ax = [line(s, ox, oy, ox + pw, oy, color=MUTED), line(s, ox, oy, ox, oy - ph, color=MUTED),
          text(s, ox, oy + 0.05, pw, 0.35, "input tokens per case →", size=13, color=MUTED, align=PP_ALIGN.CENTER),
          text(s, ox - 0.4, oy - ph - 0.5, 2.0, 0.35, "↑ cases passed", size=13, color=MUTED)]
    for v in (20, 24, 28):
        yy = oy - (v - ymin) / (ymax - ymin) * ph
        ax.append(text(s, ox - 0.5, yy - 0.15, 0.45, 0.3, str(v), size=12, color=MUTED, align=PP_ALIGN.RIGHT))
    pts = []
    for k, col in (("A", SOFT), ("B", NAVY), ("C", ORANGE)):
        x = ox + S[k]["input_tokens_per_case"] / xmax * pw
        y = oy - (S[k]["passed"] - ymin) / (ymax - ymin) * ph
        d = box(s, x - 0.17, y - 0.17, 0.34, 0.34, fill=col, shape=MSO_SHAPE.OVAL)
        t = text(s, x - 1.0, y + 0.18, 2.0, 0.55, [[(k, {"bold": True, "size": 15})],
                                                  [(f"{S[k]['input_tokens_per_case']:.0f} tok · {S[k]['passed']}/{N}", {"size": 12})]],
                 color=col, align=PP_ALIGN.CENTER, spacing=0)
        pts.append([d, t])
    rt = text(s, 7.4, 1.05, 5.4, 0.4, "C vs B: one metric would have approved it", size=15, bold=True, color=NAVY)
    bars = [rt]
    for i, (key, nm) in enumerate((("precision_at_k", "Precision@k"), ("recall_at_k", "Recall@k"))):
        y = 1.65 + i * 1.6
        bars.append(text(s, 7.4, y, 5.4, 0.35, nm, size=14, bold=True, color=TEXT))
        for j, k in enumerate("BC"):
            v = S[k][key]
            b = box(s, 7.9, y + 0.4 + j * 0.5, max(v * 4.6, 0.3), 0.42, fill=NAVY if k == "B" else ORANGE, radius=0.15)
            bars.append(b)
            bars.append(text(s, 7.4, y + 0.42 + j * 0.5, 0.5, 0.4, k, size=14, bold=True, color=NAVY if k == "B" else ORANGE))
            bars.append(text(s, 7.95 + max(v * 4.6, 0.3), y + 0.42 + j * 0.5, 1.0, 0.4, pct(v), size=13, bold=True, color=TEXT))
    up = text(s, 7.4, 4.85, 5.48, 0.8, [[("Precision ↑ ", {"bold": True, "color": GREEN}), ("(less noise) but ", {}),
                                        ("recall ↓ ", {"bold": True, "color": RED}), ("(evidence gone) — fewer tokens, worse answers.", {})]],
              size=14)
    one = oneliner(s, "Quality costs tokens; every saving must be re-measured on the same test set.")
    animate(s, [ax, pts[1], pts[0], pts[2], bars, [up], [one]])


# ================================================================ 4 · IBM STAIR + Hybrid
def build_analogy(s):
    t1 = text(s, X0, 1.05, 6, 0.4, "How a person finds an answer in a textbook", size=15, bold=True, color=GREEN)
    hum = flow_row(s, [("Open the ToC", "Table of Contents"), ("Pick a chapter", "“Time and Leave”"),
                       ("Pick a section", "“Annual Leave…”"), ("Read 1 page", "24 days ✔", GREEN_BG, GREEN)],
                   X0, 1.5, 1.1, gap=0.5, size=16, sub_size=13)
    t2 = text(s, X0, 2.95, 8, 0.4, "How chunk search finds it", size=15, bold=True, color=RED)
    ch = flow_row(s, [("Shred the book", "23 loose chunks"), ("Match words / meaning", "against every chunk"),
                      ("Top matches", "APX-1 (2025) ranks #1", RED_BG, RED), ("Answer", "may say 18 days ✘", RED_BG, RED)],
                  X0, 3.4, 1.1, gap=0.5, size=16, sub_size=13)
    lost = text(s, X0, 4.7, W, 1.0, [[("What shredding loses: ", {"bold": True, "color": NAVY}),
                                      ("the hierarchy. The ToC knows APX-1 lives under “Appendix — Superseded 2025 Policies”; "
                                       "a loose chunk does not.", {})]], size=15)
    one = oneliner(s, "Structure is free information — the Table of Contents already tells you where to look.")
    animate(s, [[t1] + sum(hum, []), [t2] + sum(ch, []), [lost], [one]])


def build_stair(s):
    t1 = text(s, X0, 1.0, 8, 0.4, "TRAINING (once per book collection)", size=14, bold=True, color=ORANGE)
    tr = flow_row(s, [("Textbook PDF", "PyMuPDF extracts ToC"), ("Paragraphs", "under each leaf section"),
                      ("Synthetic questions", "Mixtral-8x7B, per paragraph"),
                      ("Fine-tune", ["Mistral-Instruct-v0.2", "LoRA r=16, α=32"], NAVY, WHITE)],
                  X0, 1.4, 1.2, gap=0.45, size=15, sub_size=12)
    io = box(s, X0, 2.75, W, 0.55, fill=NAVY_BG, radius=0.2)
    label(io, [[("Training pair:  ", {"bold": True}), ("input = question + the WHOLE book’s ToC   →   output = the leaf section title", {})]],
          size=14, color=NAVY)
    t2 = text(s, X0, 3.45, 8, 0.4, "INFERENCE (every question)", size=14, bold=True, color=NAVY)
    inf = flow_row(s, [("Question + ToC", None), ("Fine-tuned model", "generates a title", NAVY, WHITE),
                       ("Constrained decoding", "only valid leaf titles"), ("Leaf section", "→ its paragraphs", PEACH, DARK)],
                   X0, 3.85, 1.1, gap=0.45, size=15, sub_size=12)
    gen = text(s, X0, 5.1, W, 0.6, [[("“Generative retrieval”: ", {"bold": True, "color": ORANGE}),
                                     ("the model writes the address of the answer instead of comparing vectors.", {})]], size=15)
    one = oneliner(s, "STAIR teaches an LLM to read a Table of Contents and point to the right section.")
    source(s, "Kumar et al., “STAIR (STructure Aware Information Retriever)…”, IBM, arXiv:2609.03874 (v2, 13 Oct 2026), CC BY 4.0")
    animate(s, [[t1] + sum(tr, []), [io], [t2] + sum(inf, []), [gen], [one]])


PAPER = [("STAIR", 82.6, 90.8, 87.5), ("DSI", 76.9, 85.3, 81.9), ("DPR (NV-Embed-v2)", 68.7, 85.4, 78.6),
         ("BM25", 59.5, 77.6, 70.1), ("Claude Haiku 4.5 zero-shot", 45.6, 64.1, 56.4), ("Mistral zero-shot", 13.8, 16.4, 15.4)]


def build_paper(s):
    cd = CategoryChartData()
    cd.categories = [p[0] for p in PAPER]
    for j, nm in enumerate(("Recall@1", "Recall@3", "nDCG@3")):
        cd.add_series(nm, [p[j + 1] for p in PAPER])
    gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(X0), Inches(1.0), Inches(8.3), Inches(4.75), cd)
    ch = gf.chart
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.TOP
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(13)
    va = ch.value_axis
    va.maximum_scale, va.minimum_scale = 100, 0
    va.major_gridlines.format.line.color.rgb = GREY
    va.tick_labels.font.size = Pt(12)
    ch.category_axis.tick_labels.font.size = Pt(12)
    for ser, col in zip(ch.series, (NAVY, ORANGE, SOFT)):
        ser.format.fill.solid()
        ser.format.fill.fore_color.rgb = col
    s1 = ch.series[0]
    s1.data_labels.show_value = True
    s1.data_labels.font.size = Pt(11)
    s1.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    k1 = card(s, 9.0, 1.05, 3.88, 1.45, "Invalid outputs", "STAIR ≈ 0.05% non-leaf outputs vs DSI 3.25%", accent=GREEN, size=14)
    k2 = card(s, 9.0, 2.65, 3.88, 1.5, "Key insight", "Zero-shot LLM + ToC loses even to BM25 — fine-tuning on synthetic questions is the key",
              accent=ORANGE, size=14)
    k3 = card(s, 9.0, 4.3, 3.88, 1.45, "Limitation", "Needs an existing ToC. Future: dynamic ToCs, zero-shot multi-hop", accent=RED, size=14)
    one = oneliner(s, "On 18 textbooks, a fine-tuned ToC reader beat dense, sparse and zero-shot LLM retrieval.")
    source(s, "SearchTome benchmark: 18 open textbooks, 6 domains; averages reported in arXiv:2609.03874 (STAIR is significantly "
              "better than DSI in every domain). Numbers are the paper’s, not ours.")
    animate(s, [[gf], k1, k2, k3, [one]])


def build_router(s):
    leaves = sum(len(c["leaves"]) for c in TOC["chapters"])
    sup = [c for c in TOC["chapters"] if c.get("superseded")]
    nq = sum(len(l.get("synthetic_questions", [])) for c in TOC["chapters"] for l in c["leaves"])
    steps = [("toc.yaml", f"{len(TOC['chapters'])} chapters · {leaves} leaves"),
             ("Leaf text", "path + title + synthetic Qs"), ("BM25 + embeddings", "match the question"),
             ("RRF", "fuse the two rankings"), ("Structure prior", "superseded chapter last", ORANGE, WHITE),
             ("Ranked leaf IDs", "only real IDs", PEACH, DARK)]
    g = flow_row(s, steps, X0, 1.15, 1.25, gap=0.32, size=14, sub_size=12)
    rows = [["", "STAIR paper (IBM)", "Our STAIR-inspired router"],
            ["Synthetic questions", "Mixtral-8x7B, per paragraph", f"{nq} hand-written, per leaf"],
            ["Model", "LoRA fine-tuned Mistral", "none — zero-shot matching"],
            ["Valid outputs", "constrained decoding", "returns IDs from toc.yaml → 0 invalid by construction"],
            ["Old-policy branch", "—", f"“{sup[0]['title']}” ranked last (our addition)"]]
    tb = table(s, X0, 2.75, W, 2.85, rows, col_w=[2.6, 3.9, 5.93], size=14,
               fills={(r, 2): RGBColor(0xFD, 0xEE, 0xE4) for r in range(1, 5)})
    one = oneliner(s, "We borrowed STAIR’s idea — route through the ToC — not its trained model.")
    source(s, "Source: data/handbook/toc.yaml, ragops/toc.py (TocRouter)")
    animate(s, [sum(g[:2], []), sum(g[2:4], []), sum(g[4:], []), [tb], [one]])


def build_route(s):
    rx = (BENCH or {}).get("route_examples", {}).get("X01")
    route = rx["route"] if rx else None
    target = route[0]["section_id"] if route else None
    root = node(s, X0, 3.0, 1.55, 0.95, "Handbook", "2026", fill=NAVY, color=WHITE, size=15, sub_size=12)
    chs = TOC["chapters"]
    cx, cw, chh, step = 2.4, 3.05, 0.48, 0.57
    ch_pos = {}
    g_ch = [root]
    tch = next((c["id"] for c in chs for l in c["leaves"] if l["id"] == target), None)
    for i, c in enumerate(chs):
        y = 1.1 + i * step
        on = c["id"] == tch
        supc = c.get("superseded")
        b = box(s, cx, y, cw, chh, fill=ORANGE if on else (RED_BG if supc else LIGHT), line=RED if supc else LINE, radius=0.2)
        label(b, c["title"], size=12, bold=on, color=WHITE if on else (RED if supc else NAVY))
        ln = line(s, X0 + 1.55, 3.475, cx, y + chh / 2, color=ORANGE if on else LINE, width=3 if on else 1)
        ch_pos[c["id"]] = y
        g_ch += [ln, b]
    lx, lw = 5.85, 3.1
    g_lf = []
    for cid in ("CH-1", "CH-A"):
        c = next(c for c in chs if c["id"] == cid)
        ids = [l["id"] for l in c["leaves"]]
        show = ids if cid == "CH-1" else ["APX-1"]
        for j, sid in enumerate(show):
            y = (ch_pos[cid] - 0.15 + j * 0.55) if cid == "CH-1" else ch_pos[cid]
            on = sid == target
            supc = cid == "CH-A"
            b = box(s, lx, y, lw if cid == "CH-1" else 1.85, 0.46, fill=ORANGE if on else (RED_BG if supc else WHITE), line=RED if supc else LINE, radius=0.2)
            label(b, (f"{sid} {SECTIONS[sid].title.split(':')[-1].strip()}"[:34] if cid == "CH-1" else f"{sid} (2025)"), size=11, bold=on,
                  color=WHITE if on else (RED if supc else TEXT))
            g_lf += [line(s, cx + cw, ch_pos[cid] + chh / 2, lx, y + 0.23, color=ORANGE if on else LINE, width=3 if on else 1), b]
        if cid == "CH-A":
            g_lf.append(text(s, lx + 1.9, ch_pos[cid] + 0.05, 1.3, 0.4, f"+ {len(ids) - 1} more", size=12, color=RED))
    q = text(s, 9.25, 1.05, 3.63, 0.75, [[("X01: ", {"bold": True, "color": NAVY}), (f"“{EVAL_BY_ID['X01']['question']}”", {})]], size=13)
    if route:
        rows = [["#", "Router output", "Old?"]]
        for r in route[:4]:
            t_ = f"{r['section_id']} {r['title']}"
            rows.append([str(r["rank"]), t_ if len(t_) <= 24 else t_[:t_[:23].rfind(" ")] + "…", "yes" if r["superseded"] else "no"])
        tb = table(s, 9.25, 1.85, 3.63, 2.3, rows, col_w=[0.42, 2.46, 0.75], size=12,
                   fills={(1, 0): GREEN_BG, (1, 1): GREEN_BG, (1, 2): GREEN_BG})
        nsup = sum(1 for c in chs if c.get("superseded") for _ in c["leaves"])
        nt = text(s, 9.25, 4.25, 3.63, 1.45, [[("Router #1 = ", {"bold": True}), (route[0]["section_id"], {"bold": True, "color": GREEN}),
                                               (" (the labelled answer). ", {}),
                                               (f"All {nsup} appendix leaves rank after every current leaf.", {})]], size=13)
        side = [q, tb, nt]
    else:
        side = [q, pending(s, 9.25, 1.9, 3.63, 3.6, "runs/retrieval/benchmark.json")]
    one = oneliner(s, "The route reads like a path: Handbook › Time and Leave › Annual Leave — the 2025 branch is marked as history.")
    source(s, "Source: data/handbook/toc.yaml; route = runs/retrieval/benchmark.json route_examples.X01 (real router output)")
    animate(s, [g_ch, g_lf, side, [one]])


def build_hybrid_d(s):
    mid = 1.15 + 1.15 + 0.475
    qn_ = node(s, X0, mid - 0.5, 1.5, 1.0, "Question", None, fill=NAVY, color=WHITE, size=15)
    rets = [("BM25", "words, over chunks", NAVY), ("Embeddings", "meaning, over chunks", PURPLE),
            ("ToC router", "structure, over leaves", ORANGE)]
    g1 = [qn_]
    for i, (t, sub, col) in enumerate(rets):
        y = 1.15 + i * 1.15
        b = node(s, 2.55, y, 2.6, 0.95, t, sub, fill=WHITE, color=col, line_c=col, size=16, sub_size=12, line_w=2)
        g1 += [arr(s, 1.97, mid, 2.52, y + 0.475, color=col), b]
    rrf = node(s, 5.75, mid - 0.65, 1.7, 1.3, "RRF", "3 ranked lists", fill=NAVY, color=WHITE, size=18, sub_size=12)
    g2 = [rrf] + [arr(s, 5.17, 1.15 + i * 1.15 + 0.475, 5.72, mid) for i in range(3)]
    rest = flow_row(s, [("Top-5 chunks", "400/80"), ("Prompt v2", "grounded rules"), ("Gemini", "same model", NAVY, WHITE)],
                    7.95, mid - 0.55, 1.1, gap=0.35, total_w=4.93, size=14, sub_size=11)
    g3 = [arr(s, 7.48, mid, 7.93, mid)] + sum(rest, [])
    note = text(s, X0, 4.6, W, 1.2, [
        [("Config D = config B + one extra ranked list. ", {"bold": True, "color": NAVY}),
         ("Each chunk inherits its section’s rank from the ToC router; everything after retrieval is identical to B.", {})],
        [("So any difference in results can be blamed on retrieval alone — a clean experiment.", {"color": ORANGE, "bold": True})]],
        size=15, spacing=6)
    one = oneliner(s, "Hybrid RAG + STAIR idea: words, meaning AND structure vote on what the model reads.")
    if RUN_D:
        assert RUN_D["config"]["retrieval_strategy"] == "hybrid_toc" and RUN_D["config"]["prompt_hash"] == RUNS["B"]["config"]["prompt_hash"]
    animate(s, [g1, g2, g3, [note], [one]])


def _bench_label(k):
    return next(x["label"] for x in BENCH["strategies"] if x["key"] == k)


def build_bench(s):
    if not BENCH:
        pending(s, X0, 1.2, W, 4.4, "runs/retrieval/benchmark.json")
        return "Retrieval benchmark: results pending"
    kk = str(max(BENCH["ks"]))
    res = BENCH["results"]
    keys = [x["key"] for x in BENCH["strategies"]]
    best = max(keys, key=lambda k: res[k]["1"]["recall_at_1"])
    mets = [("recall_at_1", "R@1", "1"), ("mrr", "MRR", kk), ("ndcg_at_k", f"nDCG@{kk}", kk), ("context_precision", f"P@{kk}", kk),
            ("superseded_retrieved_rate", f"2025 in top-{kk}", kk), ("invalid_section_rate", "Invalid IDs", kk)]
    rows = [["Strategy", "Family"] + [m[1] for m in mets]]
    fills = {}
    for r, k in enumerate(keys, start=1):
        x = next(x for x in BENCH["strategies"] if x["key"] == k)
        rows.append([x["label"], x["family"]] + [f"{res[k][at][m]:.2f}" for m, _, at in mets])
        if k in ("hybrid", "hybrid_toc"):
            fills.update({(r, c): (NAVY_BG if k == "hybrid" else RGBColor(0xFD, 0xEE, 0xE4)) for c in range(len(rows[0]))})
    for c, (m, _, at) in enumerate(mets, start=2):
        vals = [res[k][at][m] for k in keys]
        tgt = min(vals) if m in ("superseded_retrieved_rate", "invalid_section_rate") else max(vals)
        for r, k in enumerate(keys, start=1):
            if res[k][at][m] == tgt:
                fills[(r, c)] = GREEN_BG
    tb = table(s, X0, 1.1, W, 3.55, rows, col_w=[3.05, 2.55, 1.0, 1.0, 1.15, 1.0, 1.43, 1.25], size=13, fills=fills)
    ds = BENCH["dataset"]
    cav = text(s, X0, 4.75, W, 1.0, [
        [("Green = best in column. ", {"bold": True, "color": GREEN}),
         (f"{ds['labelled_cases']} labelled cases (one case ≈ {100 / ds['labelled_cases']:.0f} pp), retrieval only, no answer-model calls. ", {}),
         ("Caveat: ", {"bold": True, "color": RED}),
         ("the ToC’s synthetic questions were hand-written by the team that wrote the test set — the gain is likely optimistic.", {})]],
        size=14)
    one = oneliner(s, f"{_bench_label(best)} ranks the right section first most often — but more chunks of noise come with it.")
    source(s, f"Source: runs/retrieval/benchmark.json ({BENCH['benchmark_id']}, chunks {BENCH['chunking']['chunk_size']}/"
              f"{BENCH['chunking']['chunk_overlap']}, dataset {ds['version']}, toc {BENCH['toc_hash']})")
    animate(s, [[tb], [cav], [one]])
    return f"{_bench_label(best).split(' (')[0]} wins Recall@1 ({res[best]['1']['recall_at_1']:.2f})"


def build_dresult(s):
    if not RUN_D:
        pending(s, X0, 1.2, W, 4.4, "runs/demo/D-hybrid-stair.json")
        return "Config D end to end: results pending"
    sd, sb = RUN_D["summary"], S["B"]
    mets = [("Cases passed", f"{sb['passed']}/{N}", f"{sd['passed']}/{N}"),
            ("Correctness", pct(sb["correctness"], 1), pct(sd["correctness"], 1)),
            ("Abstention", pct(sb["abstention_accuracy"]), pct(sd["abstention_accuracy"])),
            ("2025 traps failed", str(sb["critical_failed"]), str(sd["critical_failed"])),
            ("Recall@5", pct(sb["recall_at_k"]), pct(sd["recall_at_k"])),
            ("MRR", f"{sb['mrr']:.2f}", f"{sd['mrr']:.2f}"),
            ("Input tokens / case", f"{sb['input_tokens_per_case']:.0f}", f"{sd['input_tokens_per_case']:.0f}"),
            ("Errors", str(sb["errors"]), str(sd["errors"]))]
    rows = [["Metric", "B · reference", "D · Hybrid + STAIR"]] + [list(m) for m in mets]
    tb = table(s, X0, 1.1, 6.6, 4.4, rows, col_w=[2.6, 2.0, 2.0], size=14)
    g = GATE_D
    col = {"PASS": GREEN, "FAIL": RED}.get(g["decision"], AMBER)
    head = box(s, 7.35, 1.1, 5.53, 0.85, fill={"PASS": GREEN_BG, "FAIL": RED_BG}.get(g["decision"], AMBER_BG), line=col, line_w=2)
    label(head, f"GATE D vs B: {g['decision']} (exit {g['exit_code']})", size=20, bold=True, color=col)
    lines = []
    for r in g["rules"]:
        mk = {"PASS": ("✔ ", GREEN), "FAIL": ("✘ ", RED)}.get(r["status"], ("– ", MUTED))
        extra = f"  [{', '.join(r['cases'])}]" if r["status"] == "FAIL" and r["cases"] else ""
        lines.append([(mk[0], {"bold": True, "color": mk[1]}), (r["title"] + extra, {"bold": r["status"] == "FAIL"})])
    det = text(s, 7.4, 2.05, 5.45, 2.3, lines, size=14, spacing=4)
    prov = text(s, 7.4, 4.4, 5.45, 1.2, [[("Provenance: ", {"bold": True, "color": NAVY}),
                                         (f"{RUN_D['provenance']} — the first live attempt hit the free-tier per-minute limit; "
                                          "the re-run reused those answers and paced the rest.", {})]], size=13)
    one = oneliner(s, "Better ranking did not mean more passed cases — and the gate said no. Next: why?")
    source(s, f"Source: runs/demo/D-hybrid-stair.json ({RUN_D['run_id']}); gate computed at build time with ragops.gate.evaluate_gate "
              f"vs runs/reference.json ({REFERENCE['run_id']})")
    animate(s, [[tb], [head, det], [prov], [one]])
    return f"Config D: {sd['passed']}/{N} cases — release gate says {g['decision']}"


def build_m03(s):
    if not RUN_D:
        pending(s, X0, 1.2, W, 4.4, "runs/demo/D-hybrid-stair.json")
        return
    fails = [c for c in RUN_D["cases"] if not c["passed"]]
    c = fails[0]
    ev = EVAL_BY_ID[c["case_id"]]
    miss = c["missing_facts"][0] if c["missing_facts"] else []
    miss = miss[0] if isinstance(miss, list) else miss
    drop = next(r for r in GATE_D["rules"] if r["id"] == "correctness_drop")
    qb = node(s, X0, 1.1, 4.0, 1.3, f"{c['case_id']} question", f"“{c['question']}”", size=14, sub_size=12, color=NAVY)
    ab = box(s, X0, 2.6, 4.0, 1.6, fill=WHITE, line=GREEN, line_w=2)
    label(ab, [[("D’s answer", {"bold": True, "size": 13, "color": GREEN})], [(f"“{c['answer']}”", {"size": 13})]],
          align=PP_ALIGN.LEFT, color=TEXT)
    rule = node(s, 5.0, 2.6, 3.4, 1.6, "String check ✘", [f"required: “{miss}”", "the answer says “last day”"], fill=RED_BG,
                color=RED, line_c=RED, size=16, sub_size=13)
    a1 = arr(s, 4.48, 3.4, 4.97, 3.4, color=RED)
    gate = node(s, 9.0, 2.6, 3.88, 1.6, "Gate: FAIL", [f"correctness −{drop['observed']['drop_pp']:.1f} pp > {RULES['max_correctness_drop_pp']:.0f} pp",
                                                      f"only case: {', '.join(drop['cases'])}"],
                fill=RED, color=WHITE, size=18, sub_size=13)
    a2 = arr(s, 8.43, 3.4, 8.97, 3.4, color=RED)
    verdict = text(s, 5.0, 1.15, 7.88, 1.3, [[("A human reads it: ", {"bold": True, "color": NAVY}),
                                              ("the answer is right. This is an evaluator false negative — ", {}),
                                              ("not a worse model.", {"bold": True})]], size=15)
    right = card(s, X0, 4.4, 6.05, 1.35, "Right fix ✔", "Add the variant to the dataset → new dataset version → re-run B and D → gate again",
                 accent=GREEN, size=14)
    wrong = card(s, 6.83, 4.4, 6.05, 1.35, "Wrong fix ✘", "Loosen the 5 pp threshold until D passes — that hides real regressions too",
                 accent=RED, size=14)
    one = oneliner(s, "The gate blocked a good change — so read the failed cases before you trust or overrule it.")
    assert "last day" in c["answer"] and miss == "last working day", (c["answer"], miss)
    animate(s, [[qb, ab], [a1, rule], [a2, gate], [verdict], right, wrong, [one]])


def build_noclaim(s):
    l1 = card(s, X0, 1.1, 6.05, 4.6, "What we did NOT reproduce", [
        "No fine-tuning: no LoRA, no Mistral, no Mixtral",
        "No constrained decoding — just a closed list of IDs",
        "Not the SearchTome benchmark, not DSI or DPR",
        "One fictional 16-section handbook, not 18 textbooks"], accent=NAVY, size=17)
    l2 = card(s, 6.83, 1.1, 6.05, 4.6, "What we do NOT claim", [
        "That the paper’s numbers transfer to your documents",
        "That our ToC gain is general — synthetic questions were written by the test-set authors",
        f"Statistical significance — {BENCH['dataset']['labelled_cases'] if BENCH else 23} labelled cases",
        "That D is better end to end — the gate has not passed it"], accent=RED, size=17)
    one = oneliner(s, "“STAIR-inspired” is an honest label; “we implemented STAIR” would not be.")
    animate(s, [l1, l2, [one]])


# ================================================================ 5 · LLMOps
def build_ops3(s):
    layers = [("LLMOps", "adds: prompts · retrieval & documents · provider model versions · tokens & cost · judges · guardrails", ORANGE, 2.2),
              ("MLOps", "adds: data & features · training · model registry · drift monitoring", PURPLE, 1.1),
              ("DevOps", "code · tests · CI/CD · infrastructure · logs & alerts", NAVY, 0.0)]
    groups = []
    for i, (n, d, col, inset) in enumerate(reversed(layers)):
        y = 4.15 - i * 1.3
        b = box(s, X0 + inset, y, W - 2 * inset, 1.1, fill=col, radius=0.12)
        label(b, [[(n, {"bold": True, "size": 20})], [(d, {"size": 14})]], color=WHITE)
        groups.append([b])
    fail = text(s, X0, 5.35, W, 0.45, [[("Typical failure moves up the stack: ", {"bold": True, "color": NAVY}),
                                        ("crash → stale model → fluent, confident, wrong answer.", {})]], size=15)
    one = oneliner(s, "LLMOps builds on DevOps and MLOps — and adds prompts, documents, providers and tokens.")
    animate(s, groups + [[fail], [one]])


def build_loop(s):
    steps = [("Version", "prompt · config · model · data"), ("Evaluate", f"{N} labelled cases"), ("Track", "run JSON + MLflow"),
             ("Gate", "PASS / FAIL / INCONCLUSIVE"), ("Deploy", "only if PASS"), ("Trace & monitor", "latency · cost · errors"),
             ("Failures → tests", "new labelled cases")]
    cx, cy, rx, ry = 6.65, 3.35, 4.9, 1.95
    bw, bh = 2.75, 0.85
    n = len(steps)
    pos = [(cx + rx * math.cos(-math.pi / 2 + i * 2 * math.pi / n) - bw / 2,
            cy + ry * math.sin(-math.pi / 2 + i * 2 * math.pi / n) - bh / 2) for i in range(n)]
    groups = []
    for i, ((t, sub), (x, y)) in enumerate(zip(steps, pos)):
        col = ORANGE if t == "Gate" else (GREEN if i == n - 1 else NAVY)
        b = box(s, x, y, bw, bh, fill=col, radius=0.18)
        label(b, [[(f"{i + 1} · {t}", {"bold": True, "size": 15})], [(sub, {"size": 12})]], color=WHITE)
        nx, ny = pos[(i + 1) % n]
        x1, y1, x2, y2 = x + bw / 2, y + bh / 2, nx + bw / 2, ny + bh / 2
        dx, dy = x2 - x1, y2 - y1
        d = math.hypot(dx, dy)
        ux, uy = dx / d, dy / d
        e = min(bw / 2 / abs(ux) if ux else 1e9, bh / 2 / abs(uy) if uy else 1e9) + 0.05
        groups.append([b, arr(s, x1 + ux * e, y1 + uy * e, x2 - ux * e, y2 - uy * e)])
    c = box(s, cx - 1.6, cy - 0.45, 3.2, 0.9, fill=PEACH, radius=0.25)
    label(c, [[("A loop, not a line", {"bold": True})], [("every failure makes the test set stronger", {"size": 12})]], size=15, color=DARK)
    one = oneliner(s, "Ship → watch → learn → add the failure as a test → ship again.")
    animate(s, groups + [[c], [one]])


def build_fingerprint(s):
    r = RUNS["B"]
    cfg, m = r["config"], r["models"]
    cx, cy = 6.65, 3.3
    spokes = [("Prompt", f"{cfg['prompt_version']} · hash {cfg['prompt_hash']}"),
              ("Retrieval", f"{cfg['retrieval_strategy']} · {cfg['chunk_size']}/{cfg['chunk_overlap']} · top-{cfg['top_k']}"),
              ("Generator", m["generator"]["model"]),
              ("Judge", m["judge"]["model"]),
              ("Embeddings", f"{m['embedding_model']} · {m['embedding_dimensions']}-d"),
              ("Dataset", f"{r['dataset']['version']} · {r['dataset']['cases']} cases"),
              ("Provenance", f"{r['provenance']} (live / recorded)"),
              ("Per case", "answer · passages · tokens · latency · cost")]
    groups = [[]]
    for i, (t, v) in enumerate(spokes):
        ang = -math.pi / 2 + i * 2 * math.pi / len(spokes)
        bx, by = cx + 4.55 * math.cos(ang), cy + 2.0 * math.sin(ang)
        ln = line(s, cx, cy, bx, by, color=SOFT, width=1.5)
        b = node(s, bx - 1.6, by - 0.38, 3.2, 0.76, t, v, fill=LIGHT, color=NAVY, size=14, sub_size=12)
        groups.append([ln, b])
    c = node(s, cx - 1.9, cy - 0.65, 3.8, 1.3, "Run fingerprint", r["run_id"], fill=NAVY, color=WHITE, size=17, sub_size=12)
    groups[0] = [c]
    one = oneliner(s, "If you can’t say exactly what produced a number, the number is useless. Hash everything.")
    source(s, f"Source: runs/demo/B-improved.json (config, models, dataset)")
    animate(s, [groups[0], sum(groups[1:5], []), sum(groups[5:], []), [one]])


def build_trace(s):
    c = CASES["B"]["X01"]
    llm = c["llm"]
    rl, gl = c["retrieval_latency_ms"], llm["latency_ms"]
    tot = rl + gl
    x0, wmax = 3.6, 9.2
    hdr = text(s, X0, 1.0, W, 0.4, [[("One real request — ", {"bold": True, "color": NAVY}),
                                     (f"config B, X01 · trace {c['mlflow_trace_id'][:18]}…", {})]], size=14)
    spans = [("rag_answer", "CHAIN", 0, tot, NAVY, f"{tot / 1000:.2f} s total"),
             ("retrieve", "RETRIEVER", 0, rl, PURPLE, f"{rl:.2f} ms · top-{RUNS['B']['config']['top_k']} chunks"),
             ("generate", "LLM", rl, gl, ORANGE, f"{gl / 1000:.2f} s · {llm['input_tokens']} in / {llm['output_tokens']} out tokens")]
    groups = [[hdr]]
    for i, (n, kind, st, du, col, lab) in enumerate(spans):
        y = 1.55 + i * 0.8
        nm = text(s, X0 + i * 0.25, y, 3.0, 0.6, [[(n, {"bold": True, "size": 15, "font": MONO})], [(kind, {"size": 11, "color": col})]],
                  spacing=0)
        bar = box(s, x0 + st / tot * wmax, y + 0.08, max(du / tot * wmax, 0.08), 0.45, fill=col, radius=0.1)
        lt = text(s, x0 + (0.2 if i == 1 else 0.1), y + 0.1, 8.5, 0.4, lab, size=13, bold=True,
                  color=TEXT if i == 1 else WHITE)
        if i == 1:
            lt.left = int(Inches(x0 + 0.25))
        groups.append([nm, bar, lt])
    att = text(s, X0, 4.05, 6.1, 1.7, [
        [("Each span records: ", {"bold": True, "color": NAVY}), ("inputs, outputs, model, tokens, latency, errors.", {})],
        [("Bad answer reported? ", {"bold": True, "color": NAVY}), ("Open its trace: wrong chunks = retrieval; right chunks, wrong words = generation.", {})]],
               size=14, spacing=6)
    priv = card(s, 6.83, 4.05, 6.05, 1.65, "Careful", "Traces hold user questions and document text → retention limits and PII redaction",
                accent=RED, size=14)
    one = oneliner(s, "A trace is the flight recorder of one request.")
    source(s, f"Source: runs/demo/B-improved.json case X01 (llm.latency_ms from the original recorded call, model {llm['model']})")
    animate(s, groups + [[att], priv, [one]])


def build_monitoring(s):
    fams = [("Reliability", ["error rate", "timeouts", "quota (429)"], NAVY), ("Performance", ["p50 / p95 latency", "time to first token"], PURPLE),
            ("Cost", ["tokens / request", "cost / solved task"], ORANGE), ("Quality", ["user feedback", "abstention rate", "sampled review"], GREEN),
            ("Safety", ["policy violations", "prompt injection", "PII leaks"], RED)]
    w = (W - 0.6) / 5
    groups = []
    for i, (t, items, col) in enumerate(fams):
        x = X0 + i * (w + 0.15)
        h = box(s, x, 1.15, w, 0.7, fill=col, radius=0.15)
        label(h, t, size=17, bold=True, color=WHITE)
        b = box(s, x, 1.85, w, 1.55, fill=LIGHT, line=LINE)
        tt = text(s, x + 0.12, 1.95, w - 0.24, 1.4, items, size=15, bullets=True, spacing=6)
        groups.append([h, b, tt])
    real = text(s, X0, 3.7, W, 0.5, [[("Real numbers from our runs (B): ", {"bold": True, "color": NAVY}),
                                       (f"p50 {S['B']['generation_latency_p50_ms'] / 1000:.1f} s · p95 {S['B']['generation_latency_p95_ms'] / 1000:.1f} s · "
                                        f"{S['B']['input_tokens_per_case']:.0f} input tokens per question · error rate {pct(S['B']['error_rate'])}", {})]],
                size=14)
    loop = box(s, X0, 4.45, W, 0.8, fill=NAVY_BG, radius=0.2)
    label(loop, [[("Feedback loop:  ", {"bold": True}), ("sample traces → human review → new labelled cases → re-evaluate → gate", {})]],
          size=15, color=NAVY)
    one = oneliner(s, "Watch five things together — a cheap, fast, wrong bot is still broken. Watch p95, not the average.")
    animate(s, groups + [[real], [loop], [one]])


def build_quota(s):
    q = RUNS["Cq"]
    cases = q["cases"]
    err = [c for c in cases if c["errored"]]
    t = text(s, X0, 1.05, W, 0.4, [[("Real run ", {"bold": True, "color": NAVY}), (f"{q['run_id']} — config C, first attempt", {})]], size=14)
    sq = []
    for i, c in enumerate(cases):
        x = X0 + (i % 14) * 0.88
        y = 1.6 + (i // 14) * 0.75
        b = box(s, x, y, 0.78, 0.62, fill=RED if c["errored"] else GREEN, radius=0.12)
        label(b, c["case_id"], size=11, bold=True, color=WHITE)
        sq.append(b)
    leg = text(s, X0, 3.15, W, 0.4, [[("■ ", {"color": GREEN}), (f"{len(cases) - len(err)} answered   ", {"bold": True}),
                                     ("■ ", {"color": RED}), (f"{len(err)} failed: 429 RESOURCE_EXHAUSTED (free tier ≈ 15 requests/minute)", {"bold": True})]],
               size=14)
    flow = flow_row(s, [("Error rate", f"{pct(q['summary']['error_rate'])} of cases"),
                        ("Rule", f"> {pct(RULES['inconclusive_error_rate'])} → can’t judge"),
                        ("INCONCLUSIVE", f"exit {GATES['Cq']['exit_code']} — blocks the release", AMBER_BG, ORANGE)],
                    X0, 3.75, 1.1, gap=0.5, size=16, sub_size=13)
    fix = text(s, X0, 5.0, W, 0.7, [[("Fix: ", {"bold": True, "color": NAVY}),
                                     ("pace the calls (≤ 15/min), cache answers, use --workers 1, and re-run — then C failed on quality.", {})]],
               size=14)
    one = oneliner(s, "“We couldn’t measure” must never turn into “it’s fine”.")
    assert GATES["Cq"]["decision"] == "INCONCLUSIVE"
    source(s, "Source: runs/demo/C-costcut-quota-exhausted.json; gate computed with ragops.gate.evaluate_gate")
    animate(s, [[t] + sq, [leg], sum(flow, []), [fix], [one]])


# ================================================================ 6 · Release gate & CI
def build_gatetree(s):
    st = node(s, X0, 1.1, 2.3, 0.8, "Candidate run", "vs reference B", fill=NAVY, color=WHITE, size=15, sub_size=12)
    d1 = box(s, 3.2, 0.95, 3.6, 1.1, fill=AMBER_BG, line=AMBER, shape=MSO_SHAPE.DIAMOND, line_w=1.5)
    label(d1, [[("Evidence valid?", {"bold": True})], [(f"errors ≤ {pct(RULES['inconclusive_error_rate'])}, same dataset", {"size": 11})]],
          size=13, color=DARK)
    a1 = arr(s, 2.77, 1.5, 3.18, 1.5)
    inc = node(s, 3.55, 2.65, 2.9, 0.95, "INCONCLUSIVE", "exit 2 · blocked", fill=AMBER_BG, color=ORANGE, line_c=AMBER, size=16, sub_size=12)
    a2 = arr(s, 5.0, 2.07, 5.0, 2.62, color=AMBER)
    n1 = text(s, 5.05, 2.15, 0.5, 0.35, "no", size=13, bold=True, color=ORANGE)
    rules = node(s, 7.3, 1.05, 2.4, 0.9, "Check 5 rules", "configs/gate.yaml", fill=LIGHT, color=NAVY, size=15, sub_size=12)
    a3 = arr(s, 6.82, 1.5, 7.27, 1.5)
    y1 = text(s, 6.8, 1.07, 0.5, 0.35, "yes", size=13, bold=True, color=GREEN)
    d2 = box(s, 10.05, 0.95, 2.83, 1.1, fill=AMBER_BG, line=AMBER, shape=MSO_SHAPE.DIAMOND, line_w=1.5)
    label(d2, "Any rule failed?", size=13, bold=True, color=DARK)
    a4 = arr(s, 9.72, 1.5, 10.03, 1.5)
    fail = node(s, 10.0, 2.65, 2.88, 0.95, "FAIL", "exit 1 · blocked", fill=RED_BG, color=RED, line_c=RED, size=18, sub_size=12)
    a5 = arr(s, 11.46, 2.07, 11.46, 2.62, color=RED)
    y2 = text(s, 11.5, 2.15, 0.5, 0.35, "yes", size=13, bold=True, color=RED)
    ok = node(s, 7.3, 2.65, 2.4, 0.95, "PASS", "exit 0 · merge", fill=GREEN_BG, color=GREEN, line_c=GREEN, size=18, sub_size=12)
    a6 = arr(s, 10.6, 1.85, 9.72, 2.9, color=GREEN)
    n2 = text(s, 9.75, 2.05, 0.5, 0.35, "no", size=13, bold=True, color=GREEN)
    rl = [f"Abstention accuracy ≥ {pct(RULES['min_abstention_accuracy'])}",
          "Every 2025-policy trap passes (4/4)",
          f"Correctness drop ≤ {RULES['max_correctness_drop_pp']:.0f} pp vs reference",
          f"Recall@k drop ≤ {RULES['max_recall_drop_pp']:.0f} pp vs reference",
          f"Error rate ≤ {pct(RULES['max_error_rate'])}"]
    rc = card(s, X0, 3.9, 8.2, 1.85, "The 5 rules", rl[:3] + [rl[3] + " · " + rl[4]], accent=NAVY, size=13)
    nj = text(s, 8.95, 3.95, 3.93, 1.8, [[("Only labelled, deterministic metrics. ", {"bold": True, "color": ORANGE}),
                                          ("The judge score never decides a release.", {})]], size=15)
    one = oneliner(s, "Three outcomes, and only one of them lets the change ship.")
    animate(s, [[st, a1, d1], [a2, n1, inc], [a3, y1, rules], [a4, d2], [a5, y2, fail], [a6, n2, ok], rc, [nj], [one]])


def build_gatecards(s):
    gb, gc = GATES["B"], GATES["C"]
    assert gb["decision"] == "PASS" and gc["decision"] == "FAIL"
    def obs(r):
        o = r["observed"]
        if isinstance(o, dict):
            return f"{pct(o['candidate'], 1)} (−{o['drop_pp']:.1f} pp)"
        if isinstance(o, float):
            return pct(o, 1)
        return str(o)
    w = (W - 0.6) / 5
    groups = []
    hb = text(s, X0, 1.05, W, 0.4, [[("B (reference re-checked): ", {"bold": True, "color": GREEN}), ("PASS", {"bold": True, "color": GREEN}),
                                     ("      C (cost-cut PR): ", {"bold": True, "color": RED}), ("FAIL — exit 1", {"bold": True, "color": RED})]], size=15)
    for i, (rb, rc) in enumerate(zip(gb["rules"], gc["rules"])):
        x = X0 + i * (w + 0.15)
        failc = rc["status"] == "FAIL"
        bg = box(s, x, 1.55, w, 3.75, fill=RED_BG if failc else LIGHT, line=RED if failc else LINE, line_w=2 if failc else 1)
        tt = text(s, x + 0.1, 1.62, w - 0.2, 0.85, rb["title"], size=14, bold=True, color=NAVY)
        bv = text(s, x + 0.1, 2.55, w - 0.2, 0.75, [[("B  ", {"bold": True, "color": GREEN}), (obs(rb), {})]], size=14)
        cv = text(s, x + 0.1, 3.3, w - 0.2, 0.75, [[("C  ", {"bold": True, "color": RED}), (obs(rc), {"bold": failc})]], size=14)
        st = pill(s, x + 0.15, 4.15, w - 0.3, 0.45, ("✘ FAIL" if failc else "✔ pass"), fill=RED if failc else GREEN, size=13)
        cs = text(s, x + 0.1, 4.65, w - 0.2, 0.6, ", ".join(rc["cases"][:4]) + ("…" if len(rc["cases"]) > 4 else ""), size=11,
                  color=MUTED) if failc else None
        groups.append([bg, tt, bv, cv, st, cs])
    one = oneliner(s, "C saves tokens but breaks 3 of 5 rules — the gate turns a debate into a decision.")
    source(s, "Source: runs/demo/gate-B-improved.json, runs/demo/gate-C-costcut.json (real gate outputs)")
    animate(s, [[hb]] + groups + [[one]])


def build_ci(s):
    steps = [("git push / PR #1", "“Reduce LLM spend”"), ("Job 1: Unit tests", "pytest · no API key", GREEN_BG, GREEN),
             ("Job 2: Release gate", "python -m ragops.gate", RED_BG, RED), ("PR check", "red ✘ → merge blocked", RED, WHITE)]
    g = flow_row(s, steps, X0, 1.2, 1.15, gap=0.5, size=15, sub_size=12)
    st = text(s, X0, 2.55, W, 0.4, [[("PR #1, branch teammate/cost-cut: ", {"bold": True, "color": NAVY}),
                                     ("Unit tests ✔", {"bold": True, "color": GREEN}), ("   ·   ", {}), ("Release gate ✘ FAIL (exit 1)", {"bold": True, "color": RED})]], size=15)
    gc = GATES["C"]
    failed = [r for r in gc["rules"] if r["status"] == "FAIL"]
    summ = text(s, X0, 3.05, 6.6, 1.6, [[("Job summary shows: ", {"bold": True, "color": NAVY})]] +
                [[("✘ ", {"color": RED, "bold": True}), (f"{r['title']} — {', '.join(r['cases'][:3])}{'…' if len(r['cases']) > 3 else ''}", {})]
                 for r in failed], size=14, spacing=4)
    c2 = card(s, 7.4, 3.0, 5.48, 2.7, "Evidence vs decision", [
        "Real Gemini runs made locally, committed as JSON",
        "CI re-checks the DECISION on every change",
        "No API key stored in GitHub"], accent=ORANGE, size=14)
    green = text(s, X0, 4.75, 6.6, 0.9, [[("Unit tests green + gate red ", {"bold": True, "color": RED}),
                                         ("= the code works, the behaviour got worse.", {})]], size=15)
    one = oneliner(s, "Tests prove the code runs; the gate proves the answers are still good enough.")
    source(s, "Source: .github/workflows/release-gate.yml · docs/CI_DEMO.md (PR #1) · runs/demo/gate-C-costcut.json")
    animate(s, [sum(g[:2], []), sum(g[2:], []), [st], [summ], [green], c2, [one]])


# ================================================================ 7 · Wrap-up
def build_tools(s):
    stages = [("Version", ["MLflow", "W&B", "Langfuse (prompts)"]), ("Evaluate", ["Ragas", "DeepEval"]),
              ("Track", ["MLflow", "W&B"]), ("Gate in CI", ["DeepEval (pytest)", "our ragops.gate"]),
              ("Trace & monitor", ["LangSmith", "Langfuse", "Phoenix"])]
    w = (W - 0.6) / 5
    groups = []
    for i, (st, tools) in enumerate(stages):
        x = X0 + i * (w + 0.15)
        h = box(s, x, 1.2, w, 0.8, fill=ORANGE if st == "Gate in CI" else NAVY, radius=0.2)
        label(h, st, size=16, bold=True, color=WHITE)
        g = [h]
        if i:
            g.append(arr(s, x - 0.14, 1.6, x - 0.01, 1.6))
        for j, t in enumerate(tools):
            b = box(s, x + 0.15, 2.25 + j * 0.7, w - 0.3, 0.55, fill=LIGHT, line=LINE, radius=0.3)
            label(b, t, size=14, bold=True, color=NAVY)
            g.append(b)
        groups.append(g)
    back = arr(s, X0 + W - 0.3, 4.55, X0 + 0.3, 4.55, color=GREEN, width=2.5)
    bl = text(s, X0, 4.6, W, 0.4, "failures from production become new test cases", size=13, color=GREEN, bold=True, align=PP_ALIGN.CENTER)
    used = text(s, X0, 5.1, W, 0.6, [[("In this project: ", {"bold": True, "color": NAVY}),
                                     ("our own metrics + MLflow + GitHub Actions — so every number is transparent. Pick tools by job, not by hype.", {})]],
                size=14)
    one = oneliner(s, "Tools plug into the loop; the loop (version → evaluate → gate → monitor) is the real skill.")
    animate(s, groups + [[back, bl], [used], [one]])


def build_practices(s):
    itr.build_practices(s)


def build_limits(s):
    l1 = card(s, X0, 1.1, 6.05, 4.6, "Limitations", [
        f"{N} hand-written cases → one case ≈ {100 / N:.1f} pp",
        "Fictional 16-section handbook; real documents are messier",
        "String-match facts miss paraphrases (D’s M03)",
        "Free-tier judge is small and uncalibrated",
        "Default temperature → reruns vary; we replay recorded runs"], accent=NAVY, size=14)
    l2 = card(s, 6.83, 1.1, 6.05, 4.6, "Do NOT claim", [
        "“We reproduced STAIR” — it is STAIR-inspired, zero-shot",
        "That D beats B end to end — the gate has not passed it",
        "That passing our gate = production-ready",
        "That offline scores = production quality",
        "Paper numbers as ours — they are IBM’s, on SearchTome"], accent=RED, size=14)
    one = oneliner(s, "Honest limits make the numbers worth trusting.")
    animate(s, [l1, l2, [one]])


def build_refs(s):
    refs = [[("STAIR — ", {"bold": True, "color": NAVY}),
             ("V. Kumar, M. Pulivarthi, V. Kumar, J. Sen, R. A. Bhat, S. Joshi (IBM). “STAIR (STructure Aware Information Retriever): "
              "A novel dataset and LLM based retriever for document structure augmentation.” arXiv:2609.03874 (v1 3 Sep 2026, v2 13 Oct 2026), "
              "CC BY 4.0 — https://arxiv.org/abs/2609.03874", {})],
            [("RAG — ", {"bold": True, "color": NAVY}), ("Lewis et al., “Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks”, NeurIPS 2020", {})],
            [("BM25 — ", {"bold": True, "color": NAVY}), ("Robertson & Zaragoza, “The Probabilistic Relevance Framework: BM25 and Beyond”, 2009", {})],
            [("RRF — ", {"bold": True, "color": NAVY}), ("Cormack, Clarke & Büttcher, “Reciprocal Rank Fusion outperforms Condorcet and individual rank learning methods”, SIGIR 2009", {})],
            [("DSI — ", {"bold": True, "color": NAVY}), ("Tay et al., “Transformer Memory as a Differentiable Search Index”, 2022 · ", {}),
             ("DPR — ", {"bold": True, "color": NAVY}), ("Karpukhin et al., “Dense Passage Retrieval”, 2020", {})],
            [("LoRA — ", {"bold": True, "color": NAVY}), ("Hu et al., “LoRA: Low-Rank Adaptation of Large Language Models”, 2021", {})],
            [("This project — ", {"bold": True, "color": NAVY}),
             ("README.md · docs/CONCEPT_GUIDE.md · docs/METRICS_GUIDE.md · docs/CI_DEMO.md · runs/ (all numbers in this deck)", {})]]
    t = text(s, X0, 1.1, W, 4.6, refs, size=14, spacing=9)
    one = oneliner(s, "Every number in this deck traces back to a file you can open.")
    animate(s, [[t], [one]])


# ================================================================ assembly
BUILDERS = {
    "coldopen": ("Would you trust this answer?", build_coldopen),
    "coldabc": ("Same question, three versions of the bot", build_coldabc),
    "llm": ("An LLM in one picture", build_llm),
    "rag": ("RAG: give the model an open book", build_rag),
    "chunking": ("Chunking: cutting the book into pieces", build_chunking),
    "search": ("Two ways to search: words vs meaning", build_search),
    "rrf": ("Hybrid search: fusing rankings with RRF", build_rrf),
    "tests": ("Why unit tests aren’t enough", build_tests),
    "levels": ("What to evaluate — and how to score it", build_levels),
    "anatomy": ("Anatomy of one test case (X01)", build_anatomy),
    "casetypes": ("28 cases, five kinds of trouble", build_casetypes),
    "retrieval": ("Retrieval metrics on one real ranking", build_retrieval),
    "answer": ("Answer metrics: six checks per answer", build_answer),
    "judge": ("LLM-as-a-judge: faithful ≠ correct", build_judge),
    "configs": ("Three versions of the same bot", build_configs),
    "results": ("Results: same 28 cases, three scores", build_results),
    "layers": ("Where did it fail: retrieval or generation?", build_layers),
    "tradeoff": ("The trade-off: tokens vs quality", build_tradeoff),
    "analogy": ("How you search a textbook", build_analogy),
    "stair": ("STAIR: how IBM’s retriever works", build_stair),
    "paper": ("STAIR paper results (SearchTome)", build_paper),
    "router": ("Our STAIR-inspired router (not STAIR)", build_router),
    "route": ("Routing X01 through the Table of Contents", build_route),
    "hybridD": ("Config D: hybrid search + ToC route", build_hybrid_d),
    "bench": ("Retrieval benchmark", build_bench),
    "dresult": ("Config D end to end", build_dresult),
    "m03": ("The gate blocked a good change", build_m03),
    "noclaim": ("What we did NOT reproduce or claim", build_noclaim),
    "ops3": ("DevOps vs MLOps vs LLMOps", build_ops3),
    "loop": ("The LLMOps loop", build_loop),
    "fingerprint": ("Versioning: every run gets a fingerprint", build_fingerprint),
    "trace": ("Anatomy of one trace", build_trace),
    "monitoring": ("Monitoring: five things to watch", build_monitoring),
    "quota": ("Quotas: when you can’t measure, don’t ship", build_quota),
    "gatetree": ("How the release gate decides", build_gatetree),
    "gatecards": ("Gate result: C vs reference B", build_gatecards),
    "ci": ("The gate in GitHub Actions (PR #1)", build_ci),
    "tools": ("Tools map: where each one fits", build_tools),
    "practices": ("Eight practices to take away", build_practices),
    "limits": ("Limitations & what we do not claim", build_limits),
    "refs": ("References", build_refs),
}

ORDER = ["cover", "agenda", "coldopen", "coldabc",
         "sec1", "llm", "rag", "chunking", "search", "rrf",
         "sec2", "tests", "levels", "anatomy", "casetypes", "retrieval", "answer", "judge",
         "sec3", "configs", "demo1", "results", "layers", "tradeoff",
         "sec4", "analogy", "stair", "paper", "router", "route", "hybridD", "bench", "dresult", "m03", "noclaim",
         "sec5", "ops3", "loop", "fingerprint", "trace", "monitoring", "quota",
         "sec6", "gatetree", "gatecards", "ci", "demo2",
         "tools", "practices", "limits", "refs", "qa", "hq"]
SECTION_TXT = {"sec1": ("01  LLM apps & RAG", "How a chatbot reads your documents"),
               "sec2": ("02  Evaluation", "Datasets, metrics and judges"),
               "sec3": ("03  Experiments A · B · C", "Break it · measure it · fix it"),
               "sec4": ("04  IBM STAIR + Hybrid RAG", "Search like a reader: use the Table of Contents"),
               "sec5": ("05  LLMOps", "Operating LLM systems after the demo"),
               "sec6": ("06  Release gate & CI", "Stop bad changes automatically")}
DEMOS = {"demo1": ("Demo 1", "Ask A · B · C live", "app-ask-compare-ABC.png"),
         "demo2": ("Demo 2", "Gate & challenge", "app-gate-C-fail.png")}
AGENDA = ["Cold open · LLM apps & RAG", "Evaluation: datasets, metrics, judges", "Experiments A · B · C + live demo",
          "IBM STAIR + hybrid retrieval", "LLMOps, release gate & CI · wrap-up"]


def main() -> int:
    prs = Presentation(str(SKELETON))
    sk = list(prs.slides)
    assert len(sk) == 12, f"unexpected skeleton ({len(sk)} slides) — re-run make_skeleton.ps1"
    cover, agenda, think, *rest = sk
    sections, demos, qa, hq = rest[0:5], rest[5:7], rest[7], rest[8]
    sections = sections + [clone_slide(prs, sections[0])]
    layout = think.slide_layout
    slides = {"cover": cover, "agenda": agenda, "qa": qa, "hq": hq}
    titles = {"cover": "Evaluation & LLMOps — with IBM STAIR + Hybrid RAG", "agenda": "Agenda", "qa": "Q&A", "hq": "Thank you"}

    for shp in iter_shapes(cover.shapes):
        if shp.has_text_frame and shp.text_frame.text.strip() == "Main Heading":
            set_par(shp.text_frame.paragraphs[0], "Evaluation & LLMOps")
            for r in shp.text_frame.paragraphs[0].runs:
                r.font.size = Pt(54)
        elif shp.has_text_frame and shp.text_frame.text.strip() == "Sub Heading":
            p0 = shp.text_frame.paragraphs[0]
            set_par(p0, "with IBM STAIR + Hybrid RAG")
            p0._p.addnext(copy.deepcopy(p0._p))
            shp.text_frame.paragraphs[1].runs[0].text = "GenAI intern session  ·  3 November 2026  ·  13:30 IST"
    groups = sorted([g for g in agenda.shapes if g.shape_type == 6 and g.top > Inches(1.5)], key=lambda g: g.top)
    for g, item in zip(groups, AGENDA):
        for shp in iter_shapes(g.shapes):
            if shp.has_text_frame and shp.text_frame.text.strip() == "Text":
                set_par(shp.text_frame.paragraphs[0], item)
    for key, sl in zip(["sec1", "sec2", "sec3", "sec4", "sec5", "sec6"], sections):
        head, sub = SECTION_TXT[key]
        set_heading_pair(next(x for x in sl.placeholders), head, sub)
        slides[key] = sl
        titles[key] = head.split("  ", 1)[1]
    for key, sl in zip(["demo1", "demo2"], demos):
        head, sub, img = DEMOS[key]
        set_heading_pair(next(x for x in sl.placeholders), head, sub)
        pic = next(x for x in sl.shapes if x.shape_type == 13 and x.name == "Picture 4")
        replace_picture(sl, pic, IMG / img)
        pic.line.color.rgb = DARK
        pic.line.width = Pt(2.5)
        slides[key] = sl
        titles[key] = f"{head}: {sub}"
    for key, (title, fn) in BUILDERS.items():
        sl = content_slide(prs, layout, title)
        headline = fn(sl)
        if isinstance(headline, str):
            sl.shapes.title.text = headline
            title = headline
        slides[key] = sl
        titles[key] = title

    sldIdLst = prs.slides._sldIdLst
    by_id = {sld.id: sld for sld in sldIdLst}
    think_rid = by_id[think.slide_id].rId
    keep = [slides[k].slide_id for k in ORDER]
    for sld in list(sldIdLst):
        sldIdLst.remove(sld)
    for sid in keep:
        sldIdLst.append(by_id[sid])
    prs.part.drop_rel(think_rid)

    missing = [k for k in ORDER if k not in NOTES]
    assert not missing, f"notes missing for {missing}"
    for idx, key in enumerate(ORDER, start=1):
        sl = slides[key]
        set_notes(sl, key)
        transition(sl)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT))
    write_notes_md(titles)
    print(f"saved {OUT} ({len(ORDER)} slides)")
    if PENDING:
        print("PENDING:", sorted(set(PENDING)))
    return 0


def write_notes_md(titles):
    out = [f"# Slide list — Evaluation & LLMOps with IBM STAIR + Hybrid RAG",
           "", "90-minute intern session, 3 Nov 2026, 13:30 IST. Generated by `presentation/build_stair_deck.py` "
           "(deck: `presentation/RAGOps_STAIR_ITR.pptx`). Full speaker notes are in the deck and in `presentation/stair_notes.py`.",
           "", "> FICTIONAL TRAINING EXAMPLE — Nimbus Technologies and its HR policies are fictional.", "",
           "| # | Minutes | Slide | Key |", "|---|---|---|---|"]
    for i, k in enumerate(ORDER, start=1):
        a, b = TIMES[k]
        out.append(f"| {i} | {a:g}–{b:g} | {titles[k]} | `{k}` |")
    status = []
    status.append(f"- Retrieval benchmark: {'runs/retrieval/benchmark.json (' + BENCH['benchmark_id'] + ')' if BENCH else 'PENDING'}")
    status.append(f"- Config D run: {RUN_D['run_id'] if RUN_D else 'PENDING'}; gate D vs B: {GATE_D['decision'] if GATE_D else 'PENDING'}")
    out += ["", "## Data sources at build time", ""] + status + [
        "- A/B/C: runs/demo/*.json · gates: runs/demo/gate-*.json · quota run: runs/demo/C-costcut-quota-exhausted.json",
        "- STAIR paper facts: arXiv:2609.03874 (CC BY 4.0) — numbers are the paper’s, not ours", ""]
    (HERE / "STAIR_DECK_NOTES.md").write_text("\n".join(out), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
