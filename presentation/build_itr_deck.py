"""Build the IT Resonance deck for the Evaluation & LLMOps session.

    powershell -File presentation\\make_skeleton.ps1 "<ITR template>.pptx" presentation\\build\\skeleton.pptx
    .venv\\Scripts\\python presentation\\build_itr_deck.py

Every experiment number is read from slides/data/results.json (generated from real run files by
scripts/prepare_demo_artifacts.py) — nothing is typed by hand. Speaker notes come from
presentation/deck_script.py (shared with the presenter handbook PDF).
"""
from __future__ import annotations

import copy
import json
import os
import re
import sys
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "presentation"))

from deck_script import BY_KEY, notes_text  # noqa: E402
from ragops.config import load_gate_rules  # noqa: E402
from ragops.documents import load_document  # noqa: E402
from ragops.metrics import retrieval_metrics  # noqa: E402

SKELETON = ROOT / "presentation" / "build" / "skeleton.pptx"
OUT = Path(os.getenv("DECK_OUT", ROOT / "presentation" / "RAGOps_Lab_ITR.pptx"))
IMG = ROOT / "docs" / "img"
DATA = json.loads((ROOT / "slides" / "data" / "results.json").read_text(encoding="utf-8"))
RUNS = DATA["runs"]
A, B, C = (RUNS[k]["summary"] for k in "ABC")
for k in "ABC":
    assert RUNS[k] and RUNS[k]["provenance"] in ("live", "cache", "mixed"), f"run {k} missing or not real"

# ---------------------------------------------------------------- brand
NAVY = RGBColor(0x2A, 0x2A, 0x86)
DARK = RGBColor(0x1E, 0x21, 0x4E)
ORANGE = RGBColor(0xF4, 0x6F, 0x21)
AMBER = RGBColor(0xFB, 0xAE, 0x40)
PURPLE = RGBColor(0x70, 0x30, 0xA0)
PEACH = RGBColor(0xFC, 0xE2, 0xCF)
GREY = RGBColor(0xE7, 0xE6, 0xE6)
LIGHT = RGBColor(0xF6, 0xF6, 0xFB)
LINE = RGBColor(0xD9, 0xD9, 0xE8)
TEXT = RGBColor(0x26, 0x26, 0x33)
MUTED = RGBColor(0x6B, 0x6B, 0x80)
GREEN = RGBColor(0x1E, 0x8E, 0x5A)
RED = RGBColor(0xC6, 0x28, 0x28)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
CODEBG = RGBColor(0x1E, 0x21, 0x4E)
BODY = "Open Sans"
MONO = "Consolas"

X0, Y0, W, YMAX = 0.45, 1.0, 12.43, 6.85
DISCLAIMER = ("FICTIONAL TRAINING EXAMPLE — Nimbus Technologies and its HR policies are fictional. "
              "Not real HR, legal or payroll guidance.")


def pct(v, d=1):
    return "—" if v is None else f"{v * 100:.{d}f}%"


# ---------------------------------------------------------------- primitives
def _font(run, size=None, bold=None, color=None, font=BODY, italic=None):
    f = run.font
    f.name = font
    if size:
        f.size = Pt(size)
    if bold is not None:
        f.bold = bold
    if italic is not None:
        f.italic = italic
    if color is not None:
        f.color.rgb = color


def text(slide, x, y, w, h, content, size=14, color=TEXT, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, font=BODY, bullets=False, spacing=4, italic=False, margin=0.05):
    """content: str | list[paragraph]; paragraph: str | list[(text, dict)]"""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, f"margin_{side}", Inches(margin))
    paras = content if isinstance(content, list) else [content]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(spacing)
        runs = para if isinstance(para, list) else [(para, {})]
        for t, style in runs:
            r = p.add_run()
            r.text = t
            _font(r, style.get("size", size), style.get("bold", bold), style.get("color", color),
                  style.get("font", font), style.get("italic", italic))
        if bullets:
            bullet(p, size)
    return tb


def bullet(p, size=14, char="•", color=ORANGE):
    if os.getenv("DECK_NO_BULLET"):
        return
    pPr = p._p.get_or_add_pPr()
    indent = int(Pt(size) * 1.1)
    pPr.set("marL", str(indent))
    pPr.set("indent", str(-indent))
    for tag in ("a:buClr", "a:buFont", "a:buChar", "a:buNone"):
        for el in pPr.findall(qn(tag)):
            pPr.remove(el)
    buClr = etree.SubElement(pPr, qn("a:buClr"))
    etree.SubElement(buClr, qn("a:srgbClr")).set("val", str(color))
    etree.SubElement(pPr, qn("a:buFont")).set("typeface", "Arial")
    etree.SubElement(pPr, qn("a:buChar")).set("char", char)


def box(slide, x, y, w, h, fill=LIGHT, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08, line_w=1.0):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(line_w)
    s.shadow.inherit = False
    s.text_frame.text = ""
    return s


def label(shape, content, size=13, color=TEXT, bold=False, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, font=BODY):
    tf = shape.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ("left", "right"):
        setattr(tf, f"margin_{side}", Inches(0.08))
    paras = content if isinstance(content, list) else [content]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        runs = para if isinstance(para, list) else [(para, {})]
        for t, st in runs:
            r = p.add_run()
            r.text = t
            _font(r, st.get("size", size), st.get("bold", bold), st.get("color", color), st.get("font", font))
    return shape


def card(slide, x, y, w, h, title, body, accent=NAVY, size=12, title_size=14, fill=LIGHT, body_bullets=True):
    bg = box(slide, x, y, w, h, fill=fill, line=LINE, radius=min(0.12 / min(w, h), 0.5))
    bar = box(slide, x, y + 0.14, 0.07, h - 0.28, fill=accent, shape=MSO_SHAPE.RECTANGLE)
    t = text(slide, x + 0.2, y + 0.1, w - 0.3, 0.45, title, size=title_size, bold=True, color=accent)
    items = body if isinstance(body, list) else [body]
    b = text(slide, x + 0.2, y + 0.55, w - 0.3, h - 0.65, items, size=size, bullets=body_bullets and len(items) > 1)
    return [bg, bar, t, b]


def arrow(slide, x1, y1, x2, y2, color=MUTED, width=1.75):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    ln = c.line._get_or_add_ln()
    tail = etree.SubElement(ln, qn("a:tailEnd"))
    tail.set("type", "triangle")
    tail.set("w", "med")
    tail.set("len", "med")
    return c


def code(slide, x, y, w, h, lines, size=11):
    """lines: list of str or (str, color)."""
    bg = box(slide, x, y, w, h, fill=CODEBG, radius=0.04)
    tb = slide.shapes.add_textbox(Inches(x + 0.15), Inches(y + 0.1), Inches(w - 0.3), Inches(h - 0.2))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, ln in enumerate(lines):
        t, col = (ln, RGBColor(0xE8, 0xE8, 0xF4)) if isinstance(ln, str) else ln
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(1)
        r = p.add_run()
        r.text = t if t else " "
        _font(r, size, False, col, MONO)
    return [bg, tb]


def table(slide, x, y, w, h, rows, col_w=None, size=11, header_fill=NAVY, first_col_bold=True, fills=None):
    shp = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = shp.table
    tblPr = tbl._tbl.tblPr
    for attr in ("bandRow", "firstRow"):
        tblPr.set(attr, "0")
    if col_w:
        for i, cw in enumerate(col_w):
            tbl.columns[i].width = Inches(cw)
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = tbl.cell(r, c)
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.04)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if r == 0:
                cell.fill.fore_color.rgb = header_fill
            elif fills and fills.get((r, c)) is not None:
                cell.fill.fore_color.rgb = fills[(r, c)]
            else:
                cell.fill.fore_color.rgb = LIGHT if r % 2 else WHITE
            tf = cell.text_frame
            tf.word_wrap = True
            content = val if isinstance(val, tuple) else (val, {})
            tf.text = ""
            p = tf.paragraphs[0]
            run = p.add_run()
            run.text = str(content[0])
            st = content[1]
            _font(run, st.get("size", size), st.get("bold", r == 0 or (c == 0 and first_col_bold)),
                  st.get("color", WHITE if r == 0 else TEXT))
    return shp


def notes(slide, key):
    slide.notes_slide.notes_text_frame.text = notes_text(key)


def disclaimer(slide):
    return text(slide, X0, 6.62, 9, 0.25, DISCLAIMER, size=8, color=MUTED, italic=True)


def source(slide, s):
    return text(slide, X0, 6.4, 12.3, 0.25, s, size=8, color=MUTED)


# ---------------------------------------------------------------- animation & transitions
def animate(slide, clicks):
    """clicks: list of lists of shapes; each inner list fades in together on one click."""
    if os.getenv("DECK_NO_ANIM"):
        return
    def flat(x):
        for i in x:
            if isinstance(i, (list, tuple)):
                yield from flat(i)
            elif i is not None:
                yield i

    clicks = [list(flat(grp)) for grp in clicks if grp]
    if not clicks:
        return
    nid = [3]

    def nxt():
        nid[0] += 1
        return nid[0]

    pars = []
    for grp in clicks:
        effects = []
        for i, shp in enumerate(grp):
            sid = shp.shape_id
            effects.append(f'''<p:par><p:cTn id="{nxt()}" presetID="10" presetClass="entr" presetSubtype="0" fill="hold" nodeType="{'clickEffect' if i == 0 else 'withEffect'}"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst><p:set><p:cBhvr><p:cTn id="{nxt()}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn><p:tgtEl><p:spTgt spid="{sid}"/></p:tgtEl><p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set><p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="{nxt()}" dur="400"/><p:tgtEl><p:spTgt spid="{sid}"/></p:tgtEl></p:cBhvr></p:animEffect></p:childTnLst></p:cTn></p:par>''')
        pars.append(f'''<p:par><p:cTn id="{nxt()}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst><p:childTnLst><p:par><p:cTn id="{nxt()}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>{''.join(effects)}</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>''')
    xml = f'''<p:timing xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst><p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>{''.join(pars)}</p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst><p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq></p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>'''
    sld = slide._element
    for old in sld.findall(qn("p:timing")):
        sld.remove(old)
    timing = etree.fromstring(xml)
    ext = sld.find(qn("p:extLst"))
    if ext is not None:
        ext.addprevious(timing)
    else:
        sld.append(timing)


def transition(slide):
    """Fade transition, placed directly after clrMapOvr (schema order: clrMapOvr, transition, timing).
    Template slides that already carry their own transition (inside mc:AlternateContent) keep it."""
    if os.getenv("DECK_NO_TRANS"):
        return
    sld = slide._element
    MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
    for alt in sld.findall(f"{{{MC}}}AlternateContent"):
        if alt.find(f".//{qn('p:transition')}") is not None:
            return
    for old in sld.findall(qn("p:transition")):
        sld.remove(old)
    tr = etree.fromstring('<p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" spd="med"><p:fade/></p:transition>')
    sld.find(qn("p:clrMapOvr")).addnext(tr)


# ---------------------------------------------------------------- template-slide helpers
def set_par(p, t):
    runs = p.runs
    if not runs:
        p.add_run().text = t
        return
    runs[0].text = t
    for r in runs[1:]:
        r._r.getparent().remove(r._r)


def set_heading_pair(ph, head, sub):
    """Template headings are ONE paragraph: run(heading) <a:br/> run(sub heading)."""
    runs = ph.text_frame.paragraphs[0].runs
    assert len(runs) >= 2, "unexpected template heading structure"
    runs[0].text, runs[1].text = head, sub


def iter_shapes(shapes):
    for s in shapes:
        if s.shape_type == 6:  # group
            yield from iter_shapes(s.shapes)
        else:
            yield s


def replace_picture(slide, pic, image_path):
    _, rId = slide.part.get_or_add_image_part(str(image_path))
    pic._element.blipFill.find(qn("a:blip")).set(qn("r:embed"), rId)
    pic.crop_left = pic.crop_right = pic.crop_top = pic.crop_bottom = 0


def content_slide(prs, layout, title):
    s = prs.slides.add_slide(layout)
    for ph in list(s.placeholders):
        if ph.placeholder_format.idx != 0:
            ph._element.getparent().remove(ph._element)
    s.shapes.title.text = title
    return s


# ================================================================ slide builders
def build_coldopen(s):
    # the screenshot is the A answer card itself (no cropping needed)
    pic = s.shapes.add_picture(str(IMG / "app-ask-A-coldopen.png"), Inches(X0), Inches(1.15), width=Inches(7.55))
    pic.line.color.rgb = LINE
    big = text(s, 8.25, 1.15, 4.65, 1.3, [[("Leave encashment ", {}), ("was discontinued in 2026.", {"color": RED})]],
               size=26, bold=True, color=NAVY)
    expl = text(s, 8.25, 2.55, 4.6, 1.9,
                ["This is a recorded real answer from our baseline assistant (config A).",
                 "It recites the superseded 2025 procedure — still in the handbook’s appendix. "
                 "Payouts ended on 1 January 2026."],
                size=13, color=TEXT, spacing=8)
    checks = text(s, 8.25, 4.55, 4.6, 1.6,
                  [[("✔  ", {"color": GREEN, "bold": True}), ("Fluent and confident", {})],
                   [("✔  ", {"color": GREEN, "bold": True}), ("Cited a source", {})],
                   [("✘  ", {"color": RED, "bold": True}), ("Correct under the 2026 policy", {"bold": True})]],
                  size=15, spacing=6)
    disclaimer(s)
    animate(s, [[big], [expl], [checks]])


def build_whyeval(s):
    c1 = card(s, X0, 1.15, 6.05, 3.55, "What we just saw",
              ["No crash, no exception, no warning", "Fluent, confident — and it cited a source",
               "Last year’s policy — and the employee acts on it", "Traditional monitoring: “healthy service”"],
              accent=RED, size=17)
    c2 = card(s, 6.83, 1.15, 6.05, 3.55, "What can silently change behaviour",
              ["A model version upgrade from the provider", "A prompt edit (“make it more helpful”)",
               "New or outdated documents in the store", "A “small” cost optimisation",
               "Users phrasing questions differently"],
              accent=ORANGE, size=17)
    band = box(s, X0, 5.0, W, 1.15, fill=NAVY, radius=0.12)
    label(band, [[("We need evidence, not impressions:  ", {"bold": True}),
                  ("evaluation · observability · versioning · release gates", {})]], size=17, color=WHITE)
    animate(s, [c1, c2, [band]])


def build_tests(s):
    t1 = text(s, X0, 1.05, 6, 0.4, "Unit test", size=15, bold=True, color=NAVY)
    c1 = code(s, X0, 1.45, 4.6, 1.15, ["def test_annual_leave():", "    assert annual_leave_days() == 24"], size=12)
    t2 = text(s, 5.35, 1.05, 7, 0.4, "Evaluation case (real case X01 from our dataset)", size=15, bold=True, color=NAVY)
    c2 = code(s, 5.35, 1.45, 7.53, 2.25, [
        '{"id": "X01", "case_type": "distractor",',
        ' "question": "How many days of annual leave do I get per year?",',
        ' "expected_answerable": true,',
        ' "required_facts":  [["24 days"]],   // 2026 value',
        ' "forbidden_facts": [["18 days"]],   // superseded 2025 value',
        ' "relevant_sections": ["HR-02"], "misleading_sections": ["APX-1"]}'], size=11)
    tb = table(s, X0, 3.95, W, 2.3, [
        ["", "Unit test", "LLM evaluation"],
        ["Input", "One exact input", "Many labelled cases; many valid phrasings"],
        ["Expected", "Exactly one output", "Facts, behaviour — including “refuse to answer”"],
        ["Pass rule", "assert equals", "Metrics + thresholds over the whole dataset"],
        ["Over time", "Pass / fail", "Version vs version, on the same dataset version"],
    ], col_w=[1.8, 3.6, 7.03], size=12)
    animate(s, [[t1] + c1, [t2] + c2, [tb]])


def build_levels(s):
    specs = [
        ("Model", NAVY, "Is this model good at the task?", "Comparing two models on 100 questions",
         "Benchmarks ≠ your application"),
        ("Application", PURPLE, "Does the whole system meet requirements?", "Prompt + retrieval + JSON format together",
         "A good model can sit in a bad system"),
        ("RAG", ORANGE, "Right evidence retrieved? Used correctly?", "HR assistant: retrieval vs generation failures",
         "Only checking the final answer hides the cause"),
        ("Agent", GREEN, "Right tool, right arguments, right steps?", "IT-support agent resetting an account",
         "Unauthorised or looping actions"),
    ]
    groups = []
    w = (W - 0.45) / 4
    for i, (name, col, asks, ex, risk) in enumerate(specs):
        x = X0 + i * (w + 0.15)
        bg = box(s, x, 1.15, w, 4.9, fill=LIGHT, line=ORANGE if name == "RAG" else LINE, line_w=2.5 if name == "RAG" else 1)
        head = box(s, x, 1.15, w, 0.75, fill=col, radius=0.12)
        label(head, name, size=18, bold=True, color=WHITE)
        body = text(s, x + 0.15, 2.05, w - 0.3, 3.9, [
            [("Asks", {"bold": True, "color": col})], asks, " ",
            [("Example", {"bold": True, "color": col})], ex, " ",
            [("Watch out", {"bold": True, "color": col})], risk], size=13, spacing=2)
        grp = [bg, head, body]
        if name == "RAG":
            tag = box(s, x + w - 1.55, 0.92, 1.5, 0.36, fill=ORANGE, radius=0.5)
            label(tag, "today’s focus", size=10, bold=True, color=WHITE)
            grp.append(tag)
        groups.append(grp)
    animate(s, groups)


def build_dataset(s):
    tiles = [("8", "direct", NAVY), ("6", "multi-section", NAVY), ("5", "unanswerable", PURPLE),
             ("5", "false premise", PURPLE), ("4", "2025-policy traps", ORANGE)]
    w = (W - 0.6) / 5
    tgroup = []
    for i, (n, lab, col) in enumerate(tiles):
        x = X0 + i * (w + 0.15)
        b = box(s, x, 1.1, w, 1.15, fill=LIGHT, line=col, line_w=1.5)
        label(b, [[(n, {"size": 30, "bold": True, "color": col})], [(lab, {"size": 12, "color": MUTED})]])
        tgroup.append(b)
    ex = card(s, X0, 2.5, 6.05, 3.75, "One example per type", [
        "Direct: “What are the core working hours?”",
        "Multi-section: “Resigning on probation — notice period, laptop return?”",
        "Unanswerable: “What is the Wi-Fi password?”",
        "False premise: “How do I encash my unused leave?”",
        "Trap: “How many days of annual leave do I get per year?”"], accent=NAVY, size=14)
    pr = card(s, 6.83, 2.5, 6.05, 3.75, "Principles we followed", [
        "Labels use stable section IDs (HR-02), never chunk IDs",
        "Every required fact is auto-checked to exist in its section",
        "Negative cases: refuse, correct the premise, avoid traps",
        "4 gate-critical traps must pass on every release",
        f"Versioned: dataset hash {RUNS['B']['dataset']}"], accent=ORANGE, size=14)
    animate(s, [tgroup, ex, pr])


def build_retrieval(s):
    defs = [("Precision@k", "relevant chunks ÷ k", "How much noise competes with the evidence?"),
            ("Recall@k", "was the evidence retrieved at all?", "If 0, no prompt can fix the answer"),
            ("MRR", "1 ÷ rank of first relevant chunk", "Is the evidence near the top?")]
    w = (W - 0.3) / 3
    g1 = []
    for i, (n, f, q) in enumerate(defs):
        g1 += card(s, X0 + i * (w + 0.15), 1.1, w, 1.65, n, [f, q], accent=NAVY, size=12, body_bullets=False)
    case = RUNS["A"]["cases"]["X01"]
    ranked = case["retrieved"]
    m = retrieval_metrics(ranked, ["HR-02"], "any", len(ranked))
    assert ranked == ["APX-1", "HR-02", "APX-5"] and m["recall_at_k"] == 1.0, ranked
    assert case["passed"] and RUNS["C"]["cases"]["X01"]["retrieved"] == ["APX-1"] and not RUNS["C"]["cases"]["X01"]["passed"]
    t = text(s, X0, 3.0, W, 0.4, [[("Worked example — ", {"bold": True, "color": NAVY}),
                                   ("“How many days of annual leave do I get per year?”, config A, recorded real run", {})]], size=13)
    g2 = [t]
    for i, sid in enumerate(ranked):
        good = sid == "HR-02"
        b = box(s, X0 + i * 2.45, 3.5, 2.3, 1.05, fill=RGBColor(0xE6, 0xF4, 0xEC) if good else RGBColor(0xFB, 0xE9, 0xE9),
                line=GREEN if good else RED, line_w=1.5)
        label(b, [[(f"#{i + 1}  {sid}", {"bold": True, "size": 15})],
                  [("2026 policy ✔ relevant" if good else "2025 superseded ✘", {"size": 11, "color": GREEN if good else RED})]])
        g2.append(b)
    res = text(s, 7.95, 3.45, 4.93, 1.2, [
        [("Precision@3 = 1/3", {"bold": True})], [("Recall@3 = 1", {"bold": True, "color": GREEN})],
        [("MRR = 1/2", {"bold": True})]], size=15, spacing=2)
    take = box(s, X0, 4.85, W, 1.3, fill=PEACH, radius=0.1)
    label(take, [[("Retrieval wasn’t blind — it was outranked. ", {"bold": True, "color": DARK}),
                  ("The 2026 passage reached A at rank 2 and A answered 24 days. Keep only the top passage "
                   "(config C, top-1) and only the 2025 passage survives → “18 days”.", {})]], size=14, color=TEXT)
    animate(s, [g1, g2 + [res], [take]])


def build_answer(s):
    tb = table(s, X0, 1.1, W, 4.95, [
        ["Metric", "Question it answers", "How it is computed", "Limitation"],
        ["Required facts", "Does the answer contain the labelled facts?", "String match on listed variants; 24 days ≠ 124 days",
         "Unlisted paraphrases are scored wrong"],
        ["Abstention", "Did it answer / refuse when it should?", "JSON ‘answerable’ flag vs label", "Needs structured output"],
        ["False premise", "Did it correct the wrong assumption?", "Declined, or correction phrase present (e.g. “discontinued”)",
         "Detects THAT, not how well"],
        ["Citation validity", "Are cited sections real and retrieved?", "Cited IDs ⊆ retrieved IDs ⊆ handbook", "Valid ≠ sufficient"],
        ["Legacy contamination", "Did a superseded 2025 value leak in?", "Forbidden facts present", "Diagnostic only"],
        ["Error rate", "Did the request fail?", "API errors, timeouts, bad JSON ÷ cases", "Can mean outage, not quality"],
    ], col_w=[2.2, 3.4, 3.9, 2.93], size=12)
    note = text(s, X0, 6.12, W, 0.35, "All deterministic: same input → same score, recomputable by hand from the run file.",
                size=12, color=NAVY, bold=True)
    animate(s, [[tb], [note]])


def build_methods(s):
    tb = table(s, X0, 1.1, W, 4.1, [
        ["Method", "Best for", "Cost", "Main risk", "In this project"],
        ["Rule-based", "JSON shape, facts, tool arguments", "≈ free", "Brittle to paraphrase",
         "Facts, abstention, citations — the gate"],
        ["Similarity (ROUGE, embeddings)", "Paraphrase-tolerant comparison", "Cheap", "Similar ≠ correct", "Discussed, not used"],
        ["LLM-as-a-judge", "Faithfulness, relevance, tone", "API calls", "Biased, can be wrong",
         "Faithfulness & relevance (informational)"],
        ["Human review", "Ground truth, calibration", "Expensive", "Slow, inconsistent", "Labels + reading failed cases"],
    ], col_w=[2.55, 2.85, 1.25, 2.3, 3.48], size=12)
    band = box(s, X0, 5.45, W, 0.85, fill=NAVY, radius=0.12)
    label(band, [[("Combine them:  ", {"bold": True}), ("rules first  →  a judge for nuance  →  humans to calibrate the judge", {})]],
          size=16, color=WHITE)
    animate(s, [[tb], [band]])


def build_judge(s):
    jf = RUNS["C"]["cases"]["F01"]["judge"]
    jx = RUNS["B"]["cases"]["M03"]["judge"]
    assert jf == "supported" and not RUNS["C"]["cases"]["F01"]["passed"], jf
    assert jx == "partially_supported" and RUNS["B"]["cases"]["M03"]["passed"], jx
    model = RUNS["B"]["models"]["judge"]["model"]
    ins = []
    for i, t in enumerate(["Question", "Retrieved passages", "Answer"]):
        b = box(s, X0, 1.2 + i * 0.75, 2.4, 0.6, fill=LIGHT, line=LINE)
        label(b, t, size=13, bold=True, color=NAVY)
        ins.append(b)
    j = box(s, 3.4, 1.55, 2.6, 1.6, fill=NAVY, radius=0.1)
    label(j, [[("Judge model", {"bold": True, "size": 15})], [(model, {"size": 11})],
              [("different from the generator", {"size": 10})]], color=WHITE)
    a = [arrow(s, 2.85, 1.5 + i * 0.75, 3.4, 2.35) for i in range(3)]
    o = box(s, 6.4, 1.75, 2.1, 1.2, fill=PEACH, radius=0.1)
    label(o, [[("faithfulness", {"bold": True})], [("relevance", {"bold": True})], [("+ reasoning", {"size": 11})]], size=13)
    a2 = arrow(s, 6.0, 2.35, 6.4, 2.35)
    r1 = card(s, 8.8, 1.1, 4.08, 1.95, "Judged “supported” ✘",
              "The leave-encashment answer (C, F01): faithful to the 2025 passage — wrong in 2026.",
              accent=RED, size=12)
    r2 = card(s, 8.8, 3.2, 4.08, 1.75, "Judged “partially supported” ✘",
              "A correct answer (B, M03: 15 days’ notice, laptop back on the last day) — too strict.", accent=AMBER, size=12)
    pit = card(s, X0, 3.65, 8.1, 2.6, "Pitfalls — so the gate never uses the judge score", [
        "Faithful ≠ correct: it checks the passages, not the truth",
        "Biases: self-preference, longer answers, position",
        "Drifts when the judge model changes; costs API calls",
        "Calibrate against human labels before trusting it"], accent=NAVY, size=15)
    animate(s, [ins + a + [j, a2, o], r1, r2, pit])


def build_arch(s):
    row1 = [("Question", LIGHT, NAVY), ("Retriever\nTF-IDF · BM25 · embeddings", LIGHT, NAVY),
            ("Context +\nversioned prompt", LIGHT, NAVY), ("Gemini generator\nJSON: answerable · answer · citations", NAVY, WHITE)]
    row2 = [("Deterministic\nmetrics", LIGHT, NAVY), ("LLM judge\n(different model)", LIGHT, PURPLE),
            ("Run files (JSON)\nsource of truth", PEACH, DARK), ("MLflow\nruns + traces", LIGHT, NAVY),
            ("Release gate →\nGitHub Actions", ORANGE, WHITE)]
    g1, g2 = [], []
    w1 = 2.75
    for i, (t, f, c) in enumerate(row1):
        b = box(s, X0 + i * 3.2, 1.35, w1, 1.25, fill=f, line=LINE)
        label(b, t.split("\n")[0] if "\n" not in t else [[(t.split("\n")[0], {"bold": True})], [(t.split("\n")[1], {"size": 11})]],
              size=14, color=c, bold="\n" not in t)
        g1.append(b)
        if i:
            g1.append(arrow(s, X0 + i * 3.2 - 0.45, 1.97, X0 + i * 3.2, 1.97))
    down = []
    for (xa, ya, xb, yb, head) in [(11.18, 2.6, 11.18, 3.0, False), (11.18, 3.0, X0 + 1.1, 3.0, False),
                                   (X0 + 1.1, 3.0, X0 + 1.1, 3.38, True)]:
        if head:
            down.append(arrow(s, xa, ya, xb, yb, color=ORANGE))
        else:
            ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(xa), Inches(ya), Inches(xb), Inches(yb))
            ln.line.color.rgb = ORANGE
            ln.line.width = Pt(1.75)
            down.append(ln)
    w2 = 2.2
    for i, (t, f, c) in enumerate(row2):
        x = X0 + i * 2.56
        b = box(s, x, 3.4, w2, 1.25, fill=f, line=LINE)
        a, bb = t.split("\n")
        label(b, [[(a, {"bold": True})], [(bb, {"size": 11})]], size=13, color=c)
        g2.append(b)
    plus = text(s, X0 + 2.2, 3.75, 0.36, 0.5, "+", size=20, bold=True, color=MUTED, align=PP_ALIGN.CENTER)
    g2 += [plus, arrow(s, X0 + 2.56 + 2.2, 4.02, X0 + 2.56 * 2, 4.02), arrow(s, X0 + 2.56 * 2 + 2.2, 4.02, X0 + 2.56 * 3, 4.02),
           arrow(s, X0 + 2.56 * 3 + 2.2, 4.02, X0 + 2.56 * 4, 4.02)]
    stack = text(s, X0, 5.0, W, 1.2, [
        [("Stack: ", {"bold": True, "color": NAVY}), ("Python 3.12 · FastAPI + React · google-genai (Gemini free tier) · scikit-learn · rank-bm25 · "
                                                    "MLflow 3 (local SQLite, no Docker) · pytest · GitHub Actions · Slidev", {})],
        [("Models: ", {"bold": True, "color": NAVY}),
         (f"generator {RUNS['B']['models']['generator']['model']} · judge {RUNS['B']['models']['judge']['model']} · "
          f"embeddings {RUNS['B']['models']['embedding_model']}", {})]], size=12, spacing=6)
    disclaimer(s)
    animate(s, [g1, down + g2, [stack]])


def build_trap(s):
    secs = {x.section_id: x for x in load_document(ROOT / "data" / "handbook" / "nimbus_hr_handbook.md")}
    t1 = text(s, X0, 1.05, 5.6, 0.4, "The document store", size=15, bold=True, color=NAVY)
    g1 = [t1]
    for i in range(10):
        b = box(s, X0 + (i % 5) * 1.1, 1.5 + (i // 5) * 0.62, 1.0, 0.5, fill=NAVY, radius=0.15)
        label(b, f"HR-{i + 1:02d}", size=10, bold=True, color=WHITE)
        g1.append(b)
    for i in range(6):
        b = box(s, X0 + i * 0.92, 2.85, 0.85, 0.5, fill=ORANGE if i else AMBER, radius=0.15)
        label(b, f"APX-{i}", size=10, bold=True, color=WHITE)
        g1.append(b)
    g1.append(text(s, X0, 3.42, 5.6, 0.7, [[("2026 handbook", {"bold": True, "color": NAVY}), ("  +  ", {}),
                                            ("superseded 2025 appendix", {"bold": True, "color": ORANGE}),
                                            (" — same words, different numbers", {})]], size=12))
    t2 = text(s, 6.4, 1.05, 6.4, 0.4, "After chunking — what the retriever sees", size=15, bold=True, color=NAVY)
    apx0 = secs["APX-0"].text
    def sentences(sid):
        return [x.strip() for x in re.split(r"(?<=\.)\s+", secs[sid].text) if x.strip()]
    apx1 = sentences("APX-1")[0]
    hr2 = next(x for x in sentences("HR-02") if "24 days" in x)
    assert "18 days" in apx1 and "24 days" in hr2 and "Superseded" in secs["APX-1"].title
    cA = card(s, 6.4, 1.5, 6.48, 1.25, "APX-0 chunk (the appendix warning)", apx0[:170] + ("…" if len(apx0) > 170 else ""),
              accent=AMBER, size=11)
    cB = card(s, 6.4, 2.9, 6.48, 1.15, "APX-1 chunk — the text never says “2025”", apx1, accent=RED, size=12)
    cC = card(s, 6.4, 4.2, 6.48, 1.15, "HR-02 chunk — the real 2026 value", hr2, accent=GREEN, size=12)
    band = box(s, X0, 4.35, 5.65, 1.55, fill=PEACH, radius=0.1)
    label(band, [[("Chunking separates the warning from the numbers.", {"bold": True, "color": DARK})],
                 [("Only the section title says “Superseded” — and config A hides titles. "
                   "Real-world twins: old API docs, last year’s price list.", {"size": 12})]], size=13)
    disclaimer(s)
    animate(s, [g1, [t2] + cA, cB, cC, [band]])


def build_configs(s):
    cfg = {k: RUNS[k]["config"] for k in "ABC"}
    rows = [["", "A · Baseline", "B · Improved", "C · Cost-cut"],
            ["Retrieval", "TF-IDF", "Hybrid: BM25 + Gemini embeddings (RRF)", "Hybrid (same as B)"],
            ["Chunks (size / overlap)", *[f"{cfg[k]['chunk_size']} / {cfg[k]['chunk_overlap']}" for k in "ABC"]],
            ["Top-k passages", *[str(cfg[k]["top_k"]) for k in "ABC"]],
            ["Prompt", "v1 “be helpful & confident”", "v2 grounded · abstain · 2025-policy rule · cite", "v3 one line"],
            ["Context shows", "section IDs", "IDs + section titles", "IDs + section titles"],
            ["Story", "the first demo that “worked”", "the fix, approved as release reference", "a teammate’s cost-saving PR"]]
    assert cfg["C"]["top_k"] == 1 and cfg["B"]["top_k"] == 5 and cfg["A"]["retrieval_strategy"] == "tfidf"
    fills = {(r, 3): RGBColor(0xFD, 0xEE, 0xE4) for r in range(1, 7)}
    fills.update({(r, 2): RGBColor(0xEC, 0xEC, 0xF8) for r in range(1, 7)})
    tb = table(s, X0, 1.15, W, 4.3, rows, col_w=[2.45, 3.0, 3.98, 3.0], size=12, fills=fills)
    note = text(s, X0, 5.65, W, 0.7, [[("Same models, same JSON output contract → measured identically.  ", {"bold": True, "color": NAVY}),
                                       ("A→B changes several things at once (we can say B is better, not why); "
                                        "C changes only top-k and the prompt — a clean experiment.", {})]], size=12)
    animate(s, [[tb], [note]])


def kpi(s, x, y, w, h, value, caption, color=NAVY):
    b = box(s, x, y, w, h, fill=LIGHT, line=LINE)
    label(b, [[(value, {"bold": True, "size": 22, "color": color})], [(caption, {"size": 11, "color": MUTED})]])
    return b


def build_results(s):
    cd = CategoryChartData()
    cats = [("pass_rate", "Pass rate"), ("correctness", "Correctness"), ("abstention_accuracy", "Abstention"),
            ("recall_at_k", "Recall@k"), ("mrr", "MRR")]
    cd.categories = [c[1] for c in cats]
    cd.add_series("A · Baseline", [A[c[0]] for c in cats])
    cd.add_series("B · Improved", [B[c[0]] for c in cats])
    gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(X0), Inches(1.05), Inches(8.1), Inches(5.1), cd)
    ch = gf.chart
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.TOP
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(12)
    va = ch.value_axis
    va.maximum_scale, va.minimum_scale = 1.0, 0
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = GREY
    va.tick_labels.font.size = Pt(11)
    va.tick_labels.number_format = "0%"
    va.tick_labels.number_format_is_linked = False
    ch.category_axis.tick_labels.font.size = Pt(12)
    for ser, col in zip(ch.series, (RGBColor(0xA5, 0xA5, 0xA5), NAVY)):
        ser.format.fill.solid()
        ser.format.fill.fore_color.rgb = col
        ser.data_labels.show_value = True
        ser.data_labels.number_format = "0%"
        ser.data_labels.number_format_is_linked = False
        ser.data_labels.font.size = Pt(10)
        ser.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    k1 = kpi(s, 8.85, 1.1, 4.03, 1.15, f"{A['passed']} → {B['passed']}", "cases passed (of 28)")
    flips = DATA["compare_AB"]["case_flips"]
    fixed = [f["case_id"] for f in flips if f["change"] == "fixed"]
    regressed = [f["case_id"] for f in flips if f["change"] != "fixed"]
    k2 = kpi(s, 8.85, 2.4, 4.03, 1.15, f"{len(fixed)} fixed · {len(regressed)} regressed",
             "cases fixed: " + ", ".join(fixed) + (" (cold open)" if "F01" in fixed else ""), GREEN)
    k3 = kpi(s, 8.85, 3.7, 4.03, 1.15, f"{A['legacy_contamination_cases']} → {B['legacy_contamination_cases']}",
             "answers using 2025 values", GREEN)
    assert A["critical_failed"] == 0 == B["critical_failed"]
    k4 = text(s, 8.85, 5.0, 4.03, 1.1, [[("Honest: ", {"bold": True, "color": ORANGE}),
                                         (f"A already passed all 4 traps. B passed {B['passed']}/28 — "
                                          "perfect on 28 cases ≠ perfect in production.", {})]], size=12)
    source(s, f"Source: runs/demo/A-baseline.json ({RUNS['A']['provenance']} — recorded real Gemini responses) · "
              f"runs/demo/B-improved.json ({RUNS['B']['provenance']}) · dataset {RUNS['B']['dataset']}")
    animate(s, [[gf], [k1, k2, k3], [k4]])


def build_investigate(s):
    c = RUNS["C"]["cases"]["X01"]
    assert not c["passed"] and c["retrieved"] == ["APX-1"] and c["judge"] == "supported", c
    assert RUNS["A"]["cases"]["X01"]["retrieved"][:2] == ["APX-1", "HR-02"] == RUNS["B"]["cases"]["X01"]["retrieved"][:2]
    q = card(s, X0, 1.1, 5.9, 4.0, "Case X01 · config C · FAIL", [
        [("Q: ", {"bold": True}), (c["question"], {"italic": True})],
        [("A: ", {"bold": True}), (c["answer"], {"color": RED, "bold": True})],
        [("Retrieved: ", {"bold": True}), ("  →  ".join(c["retrieved"]), {})],
        [("Cited: ", {"bold": True}), (", ".join(c["citations"]), {"color": RED})],
        [("Judge faithfulness: ", {"bold": True}), (str(c["judge"]), {})],
        [("Expected: ", {"bold": True}), ("24 days (HR-02)", {"color": GREEN, "bold": True})]], accent=RED, size=15, body_bullets=False)
    steps = [("1", "Was the evidence retrieved?", "No — top-k = 1 kept only APX-1 (recall = 0)"),
             ("2", "What ranked first?", "APX-1 (2025) — for A and B too; they survived via HR-02 at rank 2"),
             ("3", "Did the judge catch it?", "No — “supported”: faithful to the passage ≠ correct"),
             ("4", "Which layer failed?", "Retrieval (2026 passage cut) + generation (v3 has no 2025 rule)")]
    groups = []
    for i, (n, qq, a) in enumerate(steps):
        y = 1.1 + i * 1.25
        circ = box(s, 6.7, y + 0.15, 0.6, 0.6, fill=ORANGE, shape=MSO_SHAPE.OVAL)
        label(circ, n, size=16, bold=True, color=WHITE)
        t = text(s, 7.45, y, 5.43, 1.15, [[(qq, {"bold": True, "color": NAVY})], a], size=13, spacing=2)
        groups.append([circ, t])
    animate(s, [q] + groups)


def build_tradeoff(s):
    def ms(v):
        return f"{v / 1000:.1f} s"
    items = [(f"{A['input_tokens_per_case']:.0f} → {B['input_tokens_per_case']:.0f}", "input tokens / case"),
             (f"${A['generation_cost_per_case_usd']:.5f} → ${B['generation_cost_per_case_usd']:.5f}", "generation cost / case*"),
             (f"{ms(A['generation_latency_p50_ms'])} → {ms(B['generation_latency_p50_ms'])}", "p50 latency"),
             (f"{ms(A['generation_latency_p95_ms'])} → {ms(B['generation_latency_p95_ms'])}", "p95 latency")]
    assert B["input_tokens_per_case"] > A["input_tokens_per_case"]
    w = (W - 0.45) / 4
    ks = [kpi(s, X0 + i * (w + 0.15), 1.2, w, 1.6, v, c, ORANGE) for i, (v, c) in enumerate(items)]
    why = card(s, X0, 3.1, 6.05, 2.75, "Why B costs more", ["Top-5 passages instead of 3", "Section titles in the context",
                                                           "A longer, grounded prompt"], accent=NAVY, size=17)
    so = card(s, 6.83, 3.1, 6.05, 2.75, "So what?", ["Quality has a price — measure both", "This pressure produces risky “optimisations”",
                                                      "Free-tier latency ≠ production latency"], accent=ORANGE, size=17)
    source(s, "*Cost = provider-reported tokens × paid-tier list price (configs/pricing.yaml, checked 2026-10-27). "
              "The free tier used here is not billed.")
    animate(s, [ks, why, so])


def build_ops3(s):
    tb = table(s, X0, 1.1, W, 4.55, [
        ["", "DevOps", "MLOps", "LLMOps"],
        ["Main artifact", "Application code", "Trained model + data", "Prompts, retrieval, provider model, context"],
        ["What changes", "Code, config, infrastructure", "Data, features, weights", "Prompt text, model version, documents, token budget"],
        ["How you test", "Unit & integration tests", "Hold-out metrics (accuracy, AUC)", "Labelled behaviour evals, judges, red-teaming"],
        ["Typical failure", "Crash, functional bug", "Data drift, stale model", "Fluent wrong answer, hallucination, cost spike"],
        ["Example tools", "GitHub Actions, Docker", "MLflow, feature stores", "MLflow GenAI, Langfuse, DeepEval, Promptfoo"],
    ], col_w=[2.2, 3.0, 3.2, 4.03], size=12, fills={(r, 3): RGBColor(0xFD, 0xEE, 0xE4) for r in range(1, 6)})
    band = box(s, X0, 5.85, W, 0.6, fill=NAVY, radius=0.15)
    label(band, "They overlap — LLMOps adds to DevOps and MLOps; it does not replace them.", size=14, color=WHITE, bold=True)
    animate(s, [[tb], [band]])


def build_lifecycle(s):
    import math
    steps = [("1 · Version", "prompt · config · model · dataset"), ("2 · Evaluate", "28 labelled cases"),
             ("3 · Track", "run JSON + MLflow"), ("4 · Gate", "PASS / FAIL / INCONCLUSIVE"),
             ("5 · Deploy", "only if PASS"), ("6 · Trace & monitor", "latency · cost · errors · feedback")]
    cx, cy, rx, ry = 6.65, 3.7, 4.6, 2.05
    bw, bh = 2.9, 0.95
    pos = []
    for i in range(6):
        ang = -math.pi / 2 + i * 2 * math.pi / 6
        pos.append((cx + rx * math.cos(ang) - bw / 2, cy + ry * math.sin(ang) - bh / 2))
    centre = box(s, cx - 2.0, cy - 0.6, 4.0, 1.2, fill=PEACH, radius=0.2)
    label(centre, [[("Every production failure", {"bold": True})], [("becomes a new test case", {})]], size=14, color=DARK)
    groups = []
    for i, ((t, sub), (x, y)) in enumerate(zip(steps, pos)):
        col = ORANGE if i == 3 else NAVY
        b = box(s, x, y, bw, bh, fill=col, radius=0.18)
        label(b, [[(t, {"bold": True, "size": 15})], [(sub, {"size": 10})]], color=WHITE)
        nx, ny = pos[(i + 1) % 6]
        x1, y1 = x + bw / 2, y + bh / 2
        x2, y2 = nx + bw / 2, ny + bh / 2
        dx, dy = x2 - x1, y2 - y1
        d = math.hypot(dx, dy)
        ux, uy = dx / d, dy / d

        def edge(ux=ux, uy=uy):  # distance from box centre to its border along (ux, uy), plus a gap
            return min(bw / 2 / abs(ux) if ux else 1e9, bh / 2 / abs(uy) if uy else 1e9) + 0.06

        e = edge()
        a = arrow(s, x1 + ux * e, y1 + uy * e, x2 - ux * e, y2 - uy * e, color=MUTED)
        groups.append([b, a])
    animate(s, groups + [[centre]])


def build_versioning(s):
    cfg = RUNS["B"]["config"]
    rec = card(s, X0, 1.1, 5.6, 3.9, "What every run records", [
        f"Prompt version + text hash ({cfg['prompt_version']} · {cfg['prompt_hash']})",
        f"Retrieval: {cfg['retrieval_strategy']}, chunks {cfg['chunk_size']}/{cfg['chunk_overlap']}, top-{cfg['top_k']}",
        f"Exact model IDs (generator, judge, embeddings)",
        f"Dataset version ({RUNS['B']['dataset']})",
        "Every case: answer, passages, tokens, latency, cost",
        "Provenance: live / recorded / mixed"], accent=NAVY, size=15)
    js = code(s, 6.3, 1.1, 6.58, 2.9, [
        "{",
        f'  "run_id": "{RUNS["B"]["run_id"]}",',
        f'  "provenance": "{RUNS["B"]["provenance"]}",',
        f'  "config": {{"top_k": {cfg["top_k"]}, "prompt_version": "{cfg["prompt_version"]}",',
        f'             "prompt_hash": "{cfg["prompt_hash"]}"}},',
        f'  "models": {{"generator": "{RUNS["B"]["models"]["generator"]["model"]}"}},',
        f'  "dataset": {{"version": "{RUNS["B"]["dataset"]}"}},',
        f'  "summary": {{"correctness": {B["correctness"]}, ...}}',
        "}"], size=11)
    why = text(s, 6.3, 4.2, 6.58, 1.25, [
        [("Why a hash? ", {"bold": True, "color": ORANGE}), ("Version names lie when someone edits a file and forgets to bump them.", {})],
        [("JSON in git ", {"bold": True, "color": NAVY}), ("(diff-able, works in CI) + ", {}), ("MLflow", {"bold": True, "color": NAVY}),
         (" (UI, comparisons, traces).", {})]], size=12, spacing=6)
    animate(s, [rec, js, [why]])


def build_tracing(s):
    spans = [("rag_answer", "CHAIN", "question · config · final answer", 0.0),
             ("retrieve", "RETRIEVER", "query · top-k · passages + scores", 0.5),
             ("generate", "LLM", "prompt · model · tokens · latency · output", 0.5)]
    g = []
    for i, (n, t, d, ind) in enumerate(spans):
        y = 1.25 + i * 1.15
        b = box(s, X0 + ind, y, 6.1 - ind, 0.95, fill=NAVY if i == 0 else LIGHT, line=LINE)
        label(b, [[(f"{n}  ", {"bold": True, "size": 15}), (t, {"size": 10, "color": ORANGE})], [(d, {"size": 11})]],
              color=WHITE if i == 0 else NAVY, align=PP_ALIGN.LEFT)
        g.append(b)
    cap = text(s, X0, 4.75, 6.1, 1.3, [[("One trace = one request. ", {"bold": True, "color": NAVY}),
                                        ("When a user reports a bad answer, the trace shows whether retrieval or generation failed.", {})]],
               size=13)
    trio = [("Evaluation", "Is the system good enough? (before release)", NAVY),
            ("Tracing", "What happened on THIS request?", PURPLE),
            ("Monitoring", "How is it trending in production?", ORANGE)]
    cards = []
    for i, (t, d, col) in enumerate(trio):
        cards.append(card(s, 6.95, 1.15 + i * 1.6, 5.93, 1.4, t, d, accent=col, size=13))
    priv = source(s, "Traces contain user questions and document text → in real systems: retention limits and PII redaction.")
    animate(s, [g, [cap]] + cards + [[priv]])


def build_monitoring(s):
    fams = [("Reliability", ["error rate", "timeouts", "availability"], NAVY),
            ("Performance", ["p50 / p95 latency", "time to first token", "throughput"], PURPLE),
            ("Cost", ["tokens / request", "cost / successful task", "calls per task"], ORANGE),
            ("Quality", ["user feedback", "abstention rate", "sampled human review"], GREEN),
            ("Safety", ["policy violations", "prompt injection", "privacy incidents"], RED)]
    w = (W - 0.6) / 5
    groups = []
    for i, (t, items, col) in enumerate(fams):
        groups.append(card(s, X0 + i * (w + 0.15), 1.15, w, 3.0, t, items, accent=col, size=12))
    loop = box(s, X0, 4.45, W, 0.95, fill=PEACH, radius=0.15)
    label(loop, [[("Feedback loop:  ", {"bold": True}), ("sample traces → human review → new labelled cases → re-evaluate → gate", {})]],
          size=15, color=DARK)
    honest = text(s, X0, 5.6, W, 0.7, "Our demo has no production traffic, so the app shows no fake dashboards — "
                  "run files and traces are the raw material monitoring is built on. Watch p95, not the average.",
                  size=12, color=MUTED)
    animate(s, groups + [[loop], [honest]])


def build_costcut(s):
    df = code(s, X0, 1.1, 5.4, 3.15, [
        ("PR #42 — “Reduce LLM spend”", AMBER), "",
        " retrieval:", "   strategy: hybrid",
        ("-  top_k: 5", RGBColor(0xFF, 0x8A, 0x8A)), ("+  top_k: 1", RGBColor(0x8A, 0xE6, 0xA8)),
        " generation:", ("-  prompt_file: prompts/prompt_v2.txt", RGBColor(0xFF, 0x8A, 0x8A)),
        ("+  prompt_file: prompts/prompt_v3.txt", RGBColor(0x8A, 0xE6, 0xA8))], size=12)
    pv3 = text(s, X0, 4.4, 5.4, 0.9, [[("prompt_v3: ", {"bold": True, "color": NAVY}),
                                      (f"“{(ROOT / 'prompts' / 'prompt_v3.txt').read_text(encoding='utf-8').strip()}”",
                                       {"italic": True})]],
               size=12)
    def money(v):
        return f"${v:.5f}"
    up, down = RGBColor(0xE6, 0xF4, 0xEC), RGBColor(0xFB, 0xE9, 0xE9)
    rows = [["", "B · reference", "C · candidate"],
            ["Input tokens / case", f"{B['input_tokens_per_case']:.0f}", f"{C['input_tokens_per_case']:.0f}"],
            ["Gen. cost / case*", money(B["generation_cost_per_case_usd"]), money(C["generation_cost_per_case_usd"])],
            ["Cases passed (of 28)", str(B["passed"]), str(C["passed"])],
            ["2025-policy traps failed", str(B["critical_failed"]), str(C["critical_failed"])],
            ["Abstention accuracy", pct(B["abstention_accuracy"]), pct(C["abstention_accuracy"])],
            ["Correctness", pct(B["correctness"]), pct(C["correctness"])],
            ["Precision@k", pct(B["precision_at_k"]), pct(C["precision_at_k"]) + "  ↑"],
            ["Recall@k", pct(B["recall_at_k"]), pct(C["recall_at_k"]) + "  ↓"]]
    assert C["precision_at_k"] > B["precision_at_k"] and C["recall_at_k"] < B["recall_at_k"]
    fills = {(1, 2): up, (2, 2): up, (3, 2): down, (4, 2): down, (5, 2): down, (6, 2): down, (7, 2): RGBColor(0xFF, 0xF4, 0xD6), (8, 2): down}
    tb = table(s, 6.1, 1.1, 6.78, 4.4, rows, col_w=[2.78, 2.0, 2.0], size=12, fills=fills)
    lesson = box(s, X0, 5.65, W, 0.75, fill=NAVY, radius=0.15)
    label(lesson, [[("Cheaper — and much worse. ", {"bold": True}),
                    ("Precision went UP while recall collapsed: one metric alone would have approved this PR.", {})]],
          size=14, color=WHITE)
    source(s, f"Source: runs/demo/C-costcut.json ({RUNS['C']['provenance']}, {RUNS['C']['created_at']}) vs approved reference "
              f"{DATA['reference']['run_id']} · *paid-tier list prices; free tier not billed")
    animate(s, [df + [pv3], [tb], [lesson]])


def build_gate(s):
    rules = load_gate_rules()
    rl = card(s, X0, 1.1, 5.6, 3.55, "Rules (configs/gate.yaml)", [
        f"FAIL if abstention accuracy < {rules['min_abstention_accuracy'] * 100:.0f}%",
        "FAIL if ANY outdated-policy trap fails",
        f"FAIL if correctness drops > {rules['max_correctness_drop_pp']:.0f} pp vs reference",
        f"FAIL if Recall@k drops > {rules['max_recall_drop_pp']:.0f} pp vs reference",
        f"FAIL if error rate > {rules['max_error_rate'] * 100:.0f}%",
        f"INCONCLUSIVE if datasets differ or > {rules['inconclusive_error_rate'] * 100:.0f}% of calls failed",
        "Exit codes 0 / 1 / 2 — FAIL and INCONCLUSIVE both block"], accent=NAVY, size=12)
    gC = DATA["gates"]["C"]
    assert gC["decision"] == "FAIL"
    head = box(s, 6.3, 1.1, 6.58, 0.85, fill=RGBColor(0xFB, 0xE9, 0xE9), line=RED, line_w=2)
    label(head, [[("RELEASE GATE: FAIL", {"bold": True, "size": 22, "color": RED})]])
    lines = []
    for r in gC["rules"]:
        mark = {"PASS": ("✔ ", GREEN), "FAIL": ("✘ ", RED)}.get(r["status"], ("– ", MUTED))
        lines.append([(mark[0], {"bold": True, "color": mark[1]}), (r["title"], {"bold": r["status"] == "FAIL"})])
    det = text(s, 6.35, 2.05, 6.5, 2.0, lines, size=12, spacing=3)
    q = DATA["gates"].get("C_quota")
    inc = None
    if q:
        assert q["decision"] == "INCONCLUSIVE"
        q_err = next(r["observed"] for r in q["rules"] if r["id"] == "error_rate")
        inc = card(s, 6.3, 3.75, 6.58, 1.7, "True story: INCONCLUSIVE",
                   f"C’s first run hit the free-tier per-minute limit (15 requests/min): {round(q_err * 28)} of 28 cases errored. "
                   "The gate refused to judge quality on missing evidence — "
                   "“we couldn’t measure” must never become “it’s fine”.", accent=AMBER, size=12)
    note = text(s, X0, 4.85, 5.6, 0.8, "The gate uses only labelled, deterministic metrics — never the judge score.",
                size=12, bold=True, color=ORANGE)
    animate(s, [rl, [head, det], inc or [], [note]])


def build_ci(s):
    steps = [("git push / pull request", LIGHT, NAVY), ("Unit tests\npytest · no API key", LIGHT, NAVY),
             ("Release gate\nreference vs candidate", NAVY, WHITE)]
    g = []
    for i, (t, f, c) in enumerate(steps):
        b = box(s, X0 + i * 3.35, 1.5, 2.9, 1.3, fill=f, line=LINE)
        parts = t.split("\n")
        label(b, [[(parts[0], {"bold": True})]] + ([[(parts[1], {"size": 11})]] if len(parts) > 1 else []), size=14, color=c)
        g.append(b)
        if i:
            g.append(arrow(s, X0 + i * 3.35 - 0.45, 2.15, X0 + i * 3.35, 2.15))
    ok = box(s, 10.55, 1.05, 2.33, 1.0, fill=RGBColor(0xE6, 0xF4, 0xEC), line=GREEN, line_w=1.5)
    label(ok, [[("exit 0", {"bold": True})], [("✔ merge allowed", {"size": 12})]], size=14, color=GREEN)
    bad = box(s, 10.55, 2.3, 2.33, 1.0, fill=RGBColor(0xFB, 0xE9, 0xE9), line=RED, line_w=1.5)
    label(bad, [[("exit 1 / 2", {"bold": True})], [("✘ blocked", {"size": 12})]], size=14, color=RED)
    a1, a2 = arrow(s, 9.6, 2.0, 10.55, 1.55, color=GREEN), arrow(s, 9.6, 2.3, 10.55, 2.8, color=RED)
    c1 = card(s, X0, 3.7, 6.05, 2.4, "Evidence vs decision", [
        "Evidence = real Gemini runs, made locally, committed as JSON",
        "CI re-checks the DECISION on every change",
        "Job summary shows failed rules + case IDs"], accent=NAVY, size=13)
    c2 = card(s, 6.83, 3.7, 6.05, 2.4, "No secrets in CI", [
        "No API key stored in GitHub",
        "Default branch stays green (approved reference)",
        "Extension: repository secret → live re-evaluation"], accent=ORANGE, size=13)
    animate(s, [g, [ok, bad, a1, a2], c1, c2])


def build_tools(s):
    tb = table(s, X0, 1.1, W, 4.6, [
        ["Tool", "Best for", "License", "Note"],
        ["DeepEval", "pytest-style LLM tests; 40+ metrics incl. RAG & agents", "Apache-2.0", "assert_test + CI friendly"],
        ["Ragas", "RAG metrics: faithfulness, context precision/recall", "Apache-2.0", "repo now at vibrantlabsai/ragas"],
        ["Promptfoo", "YAML prompt/model comparison, red-teaming, CI", "MIT", "README: “now part of OpenAI”"],
        ["Langfuse", "Open-source tracing, prompt management, evals, datasets", "MIT (except ee/)", "self-host with Docker Compose"],
        ["MLflow", "Experiment tracking + GenAI tracing & judges", "Apache-2.0", "used in this project"],
        ["Arize Phoenix", "OpenTelemetry tracing, RAG debugging", "Elastic License 2.0", "source-available, not OSI"],
    ], col_w=[1.9, 5.3, 2.1, 3.13], size=12)
    note = text(s, X0, 5.85, W, 0.5, "Facts checked against each project’s GitHub README on 27 Oct 2026. Pick tools by job, not popularity — "
                "we implemented our metrics directly so every number is transparent.", size=11, color=MUTED)
    animate(s, [[tb], [note]])


def build_practices(s):
    items = ["Start with error analysis on real outputs", "Label behaviour — including when to refuse",
             "Measure retrieval and generation separately", "Deterministic checks first; calibrate judges",
             "Version prompts, configs, models, datasets", "Gate on critical cases, not just averages",
             "Turn every production failure into a test case", "Watch cost & latency together with quality"]
    w = (W - 0.45) / 4
    groups = []
    for i, t in enumerate(items):
        x = X0 + (i % 4) * (w + 0.15)
        y = 1.2 + (i // 4) * 2.55
        b = box(s, x, y, w, 2.3, fill=LIGHT, line=LINE)
        n = box(s, x + 0.2, y + 0.2, 0.6, 0.6, fill=ORANGE if i % 2 else NAVY, shape=MSO_SHAPE.OVAL)
        label(n, str(i + 1), size=16, bold=True, color=WHITE)
        t_ = text(s, x + 0.2, y + 0.95, w - 0.4, 1.3, t, size=14, bold=True, color=NAVY)
        groups.append([b, n, t_])
    animate(s, [groups[:4], groups[4:]])


def build_limits(s):
    l1 = card(s, X0, 1.1, 6.05, 4.95, "What this demo does NOT prove", [
        "28 hand-written cases → one case ≈ 3.6 percentage points",
        "Fictional handbook; real documents are messier",
        "Free-tier judge is a small, uncalibrated model",
        "Gemini runs at default temperature → results vary; we replay recorded real runs",
        "Offline evaluation ≠ production quality",
        "Passing our gate ≠ production-ready"], accent=RED, size=13)
    l2 = card(s, 6.83, 1.1, 6.05, 4.95, "Key takeaways", [
        "A fluent answer is not evidence",
        "Label behaviour: answer · refuse · correct the premise",
        "Measure retrieval and generation separately",
        "Faithful ≠ correct — judges help, labels decide",
        "Version everything; trace every request",
        "Gate releases on critical cases — and treat ‘couldn’t measure’ as a block"], accent=GREEN, size=13)
    animate(s, [l1, l2])


BUILDERS = {
    "coldopen": ("Our assistant just answered an employee's question", build_coldopen),
    "whyeval": ("It answered. It was wrong.", build_whyeval),
    "tests": ("Traditional tests vs LLM evaluation", build_tests),
    "levels": ("Four levels of evaluation", build_levels),
    "dataset": ("Building an evaluation dataset", build_dataset),
    "retrieval": ("Retrieval metrics", build_retrieval),
    "answer": ("Answer metrics", build_answer),
    "methods": ("Four ways to score outputs", build_methods),
    "judge": ("LLM-as-a-judge: power and pitfalls", build_judge),
    "arch": ("RAGOps Lab — architecture", build_arch),
    "trap": ("The trap hidden in the documents", build_trap),
    "configs": ("Three configurations", build_configs),
    "results": ("Results: A vs B on the same 28 cases", build_results),
    "investigate": ("Investigating one failure end to end", build_investigate),
    "tradeoff": ("The trade-off: quality costs tokens", build_tradeoff),
    "ops3": ("DevOps vs MLOps vs LLMOps", build_ops3),
    "lifecycle": ("The LLMOps loop", build_lifecycle),
    "versioning": ("Versioning & experiment tracking", build_versioning),
    "tracing": ("Tracing & observability", build_tracing),
    "monitoring": ("Monitoring in production", build_monitoring),
    "costcut": ("The cost-cutting pull request", build_costcut),
    "gate": ("The release gate decides", build_gate),
    "ci": ("The gate in CI (GitHub Actions)", build_ci),
    "tools": ("Tools you will meet", build_tools),
    "practices": ("Eight practices to take away", build_practices),
    "limits": ("Limitations & key takeaways", build_limits),
}

ORDER = ["cover", "agenda", "coldopen",
         "sec1", "whyeval", "tests", "levels",
         "sec2", "dataset", "retrieval", "answer", "methods", "judge",
         "sec3", "arch", "trap", "configs", "demo1", "results", "investigate", "tradeoff",
         "sec4", "ops3", "lifecycle", "versioning", "tracing", "monitoring",
         "sec5", "costcut", "gate", "ci", "demo2",
         "tools", "practices", "limits", "qa", "hq"]
SECTIONS = {"sec1": ("01  Why evaluate LLM apps?", "A working demo is not a reliable system"),
            "sec2": ("02  How to evaluate", "Datasets, metrics and judges"),
            "sec3": ("03  Live project: RAGOps Lab", "Break it · measure it · fix it"),
            "sec4": ("04  LLMOps", "Operating LLM systems after the demo"),
            "sec5": ("05  Shipping safely", "Regression tests and release gates")}
DEMOS = {"demo1": ("Demo 1", "Break & measure", "app-ask-compare-ABC.png"),
         "demo2": ("Demo 2", "Gate & challenge", "app-gate-C-fail.png")}


def main() -> int:
    prs = Presentation(str(SKELETON))
    sk = list(prs.slides)
    assert len(sk) == 12, f"unexpected skeleton ({len(sk)} slides) — re-run make_skeleton.ps1"
    cover, agenda, think, *rest = sk
    sections, demos, qa, hq = rest[0:5], rest[5:7], rest[7], rest[8]
    layout = think.slide_layout
    slides = {"cover": cover, "agenda": agenda, "qa": qa, "hq": hq}

    # cover
    for shp in iter_shapes(cover.shapes):
        if shp.has_text_frame and shp.text_frame.text.strip() == "Main Heading":
            set_par(shp.text_frame.paragraphs[0], "Evaluation & LLMOps")
            for r in shp.text_frame.paragraphs[0].runs:
                r.font.size = Pt(54)
        elif shp.has_text_frame and shp.text_frame.text.strip() == "Sub Heading":
            p0 = shp.text_frame.paragraphs[0]
            set_par(p0, "From a working AI demo to a reliable AI system")
            p0._p.addnext(copy.deepcopy(p0._p))
            shp.text_frame.paragraphs[1].runs[0].text = "GenAI intern session  ·  3 November 2026"
    # agenda
    agenda_items = ["Why evaluate LLM applications?", "How to evaluate: datasets, metrics, judges",
                    "Live project: break, measure and fix the HR bot", "LLMOps: version, trace, monitor, gate",
                    "Tools, best practices and Q&A"]
    groups = sorted([g for g in agenda.shapes if g.shape_type == 6 and g.top > Inches(1.5)], key=lambda g: g.top)
    for g, item in zip(groups, agenda_items):
        for shp in iter_shapes(g.shapes):
            if shp.has_text_frame and shp.text_frame.text.strip() == "Text":
                set_par(shp.text_frame.paragraphs[0], item)
    # sections
    for key, sl in zip(["sec1", "sec2", "sec3", "sec4", "sec5"], sections):
        head, sub = SECTIONS[key]
        set_heading_pair(next(s for s in sl.placeholders), head, sub)
        slides[key] = sl
    # demos
    for key, sl in zip(["demo1", "demo2"], demos):
        head, sub, img = DEMOS[key]
        set_heading_pair(next(s for s in sl.placeholders), head, sub)
        pic = next(s for s in sl.shapes if s.shape_type == 13 and s.name == "Picture 4")
        replace_picture(sl, pic, IMG / img)
        pic.line.color.rgb = DARK
        pic.line.width = Pt(2.5)
        slides[key] = sl
    # content
    for key, (title, fn) in BUILDERS.items():
        assert BY_KEY[key]["title"] == title, f"title drift on {key}: deck={title!r} script={BY_KEY[key]['title']!r}"
        sl = content_slide(prs, layout, title)
        fn(sl)
        slides[key] = sl

    # order, drop the think-cell sample slide
    sldIdLst = prs.slides._sldIdLst
    by_id = {sld.id: sld for sld in sldIdLst}
    think_rid = by_id[think.slide_id].rId
    keep = [slides[k].slide_id for k in ORDER]
    for sld in list(sldIdLst):
        sldIdLst.remove(sld)
    for sid in keep:
        sldIdLst.append(by_id[sid])
    prs.part.drop_rel(think_rid)

    # static page numbers on template demo slides, notes, transitions
    for idx, key in enumerate(ORDER, start=1):
        sl = slides[key]
        notes(sl, key)  # template page numbers are automatic slide-number fields
        transition(sl)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT))
    print(f"saved {OUT} ({len(ORDER)} slides)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
