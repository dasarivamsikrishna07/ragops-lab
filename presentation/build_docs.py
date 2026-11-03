"""Build the session documentation as IT Resonance–styled PDFs (docs/pdf/).

    .venv\\Scripts\\python presentation\\build_docs.py

Sources (single source of truth, all in the repo):
  presentation/deck_script.py  -> slide-by-slide script in the handbook
  docs/*.md                    -> runbook, backups, CI demo, concepts, metrics, limitations, Q&A, cheat sheet
  runs/demo/*.json             -> every number in the summary tables
Rendering: python-markdown -> HTML -> Chromium (playwright-chromium from slides/node_modules) -> PDF.
"""
from __future__ import annotations

import base64
import html
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "presentation"))
from deck_script import SCRIPT  # noqa: E402

DOCS = ROOT / "docs"
OUT = Path(os.environ.get("DOCS_OUT", DOCS / "pdf"))  # override when a PDF is open (locked) in a viewer
HTML_DIR = OUT / "html"
IMG = DOCS / "img"
NODE_SCRIPT = ROOT / "slides" / "tools" / "html2pdf.mjs"
ITR_ORDER = ["cover", "agenda", "coldopen", "sec1", "whyeval", "tests", "levels", "sec2", "dataset", "retrieval",
             "answer", "methods", "judge", "sec3", "arch", "trap", "configs", "demo1", "results", "investigate",
             "tradeoff", "sec4", "ops3", "lifecycle", "versioning", "tracing", "monitoring", "sec5", "costcut",
             "gate", "ci", "demo2", "tools", "practices", "limits", "qa", "hq"]

CSS = """
@page { size: A4; }
* { box-sizing: border-box; }
body { font-family: 'Open Sans', 'Segoe UI', Arial, sans-serif; color: #262633; font-size: 10.5pt; line-height: 1.5; margin: 0; }
.cover { height: 240mm; break-inside: avoid; display: flex; flex-direction: column; justify-content: center; page-break-after: always;
  border-left: 10px solid #2A2A86; padding-left: 14mm; position: relative; }
.cover:after { content: ''; position: absolute; left: -10px; bottom: 0; width: 10px; height: 35%; background: #F46F21; }
.cover img { width: 46mm; margin-bottom: 18mm; }
.cover h1 { font-size: 30pt; color: #2A2A86; margin: 0 0 4mm; line-height: 1.1;
  page-break-before: avoid; break-before: avoid; border-bottom: none; padding-bottom: 0; }
.cover .sub { font-size: 14pt; color: #F46F21; font-weight: 600; margin-bottom: 10mm; }
.cover .meta { color: #6b6b80; font-size: 10pt; }
.cover .disc { margin-top: 14mm; background: #fff4e5; border: 1px solid #FBAE40; color: #8a5a00; padding: 3mm 4mm;
  border-radius: 4px; font-size: 9pt; max-width: 150mm; }
h1 { color: #2A2A86; font-size: 19pt; border-bottom: 3px solid #F46F21; padding-bottom: 2mm; margin-top: 0; page-break-before: always; }
h1.first { page-break-before: avoid; }
h2 { color: #2A2A86; font-size: 13.5pt; margin-top: 7mm; break-after: avoid; page-break-after: avoid; }
h3 { break-after: avoid; page-break-after: avoid; }
pre { break-inside: avoid; page-break-inside: avoid; }
h3 { color: #7030A0; font-size: 11.5pt; margin-top: 5mm; }
a { color: #2A2A86; }
code { font-family: Consolas, monospace; background: #f1f1f8; padding: 0 3px; border-radius: 3px; font-size: 9.5pt; }
pre { background: #1E214E; color: #e8e8f4; padding: 3mm 4mm; border-radius: 4px; overflow-wrap: anywhere; white-space: pre-wrap; font-size: 8.8pt; }
pre code { background: none; color: inherit; padding: 0; }
table { border-collapse: collapse; width: 100%; margin: 3mm 0; font-size: 9pt; page-break-inside: auto; }
th { background: #2A2A86; color: white; text-align: left; padding: 1.6mm 2mm; }
td { border-bottom: 1px solid #e0e0ea; padding: 1.4mm 2mm; vertical-align: top; }
tr:nth-child(even) td { background: #f6f6fb; }
table.compact td { padding: 0.7mm 2mm; font-size: 8.6pt; }
blockquote { margin: 3mm 0; padding: 2mm 4mm; background: #fff4e5; border-left: 4px solid #FBAE40; color: #6b4a00; }
img.shot { width: 100%; border: 1px solid #d9d9e8; border-radius: 4px; margin: 2mm 0; }
.slide { border: 1px solid #e0e0ea; border-left: 5px solid #2A2A86; border-radius: 4px; padding: 3mm 4mm; margin: 3mm 0;
  page-break-inside: avoid; }
.slide.section { border-left-color: #F46F21; background: #fff8f2; }
.slide.demo { border-left-color: #7030A0; background: #f8f3fc; }
.slide .hd { display: flex; justify-content: space-between; font-weight: 700; color: #2A2A86; }
.slide .hd .t { color: #F46F21; font-weight: 600; font-size: 9pt; }
.slide .lbl { font-weight: 700; color: #7030A0; font-size: 8.5pt; text-transform: uppercase; letter-spacing: .04em; }
.slide p { margin: 1mm 0 2mm; }
.toc li { margin: 1mm 0; }
.kpi { display: flex; gap: 3mm; margin: 3mm 0; }
.kpi div { flex: 1; border: 1px solid #e0e0ea; border-radius: 4px; padding: 2mm; text-align: center; background: #f6f6fb; }
.kpi b { display: block; font-size: 15pt; color: #2A2A86; }
"""


STUDY_CSS = """
body { font-size: 10.3pt; }
h2 { margin-top: 5mm; }
h3 { margin-top: 4mm; margin-bottom: 1.5mm; }
h1 { page-break-before: auto; break-before: auto; margin-top: 11mm; break-after: avoid; page-break-after: avoid; }
h1.first { margin-top: 0; }
h1.brk { page-break-before: always; break-before: page; margin-top: 0; }
.one { break-before: avoid; page-break-before: avoid; }
p { margin: 1.6mm 0; }
.one { background: #ECECF8; border-left: 5px solid #2A2A86; border-radius: 4px; padding: 2.5mm 4mm; margin: 2mm 0 3mm;
  font-size: 11pt; break-inside: avoid; }
.one p { margin: 0; }
figure.fig { margin: 3mm 0 4mm; break-inside: avoid; page-break-inside: avoid; text-align: center; }
figure.fig svg { display: block; width: 100%; height: auto; }
figure.fig.narrow svg { width: 82%; margin: 0 auto; }
figcaption { font-size: 8.4pt; color: #55556a; text-align: left; margin-top: 1.5mm; line-height: 1.35; }
.pending { border: 2px dashed #C98A00; background: #FFF6E0; color: #6b4a00; padding: 3mm 4mm; border-radius: 4px; margin: 3mm 0;
  break-inside: avoid; }
.pending b { color: #8a5a00; }
.datanote { font-size: 8.4pt; color: #55556a; margin-top: -1mm; }
.interp { background: #F5EDFB; border-left: 5px solid #7030A0; padding: 2.5mm 4mm; border-radius: 4px; margin: 3mm 0; break-inside: avoid; }
.interp p { margin: 1mm 0; }
.cheat { break-before: page; page-break-before: always; font-size: 9.2pt; line-height: 1.38; }
.cheat h2 { margin-top: 0; }
.cheat table { font-size: 8.4pt; }
.cheat p { margin: 1.3mm 0; }
table { break-inside: auto; }
tr { break-inside: avoid; page-break-inside: avoid; }
td.num, th.num { text-align: right; }
td.best { font-weight: 700; color: #2A2A86; background: #FFF1E7 !important; }
.contents ul { columns: 2; column-gap: 8mm; padding-left: 0; list-style: none; margin: 1mm 0; }
th code { background: rgba(255,255,255,.18); color: #fff; }
h1.nobreak { page-break-before: avoid; break-before: avoid; margin-top: 8mm; }
.contents li { margin: 0.8mm 0; break-inside: avoid; }
td code { font-size: 8.3pt; }
"""


def logo_data_uri() -> str:
    return "data:image/png;base64," + base64.b64encode((IMG / "itr_logo.png").read_bytes()).decode()


def img_uri(name: str) -> str:
    return "data:image/png;base64," + base64.b64encode((IMG / name).read_bytes()).decode()


def md(text: str, first_h1: bool = False) -> str:
    text = re.sub(r"```mermaid.*?```", f'<img class="shot" src="{img_uri("architecture.png")}">', text, flags=re.S)
    out = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    if first_h1:
        out = out.replace("<h1>", '<h1 class="first">', 1)
    return out


def read(name: str) -> str:
    return (DOCS / name).read_text(encoding="utf-8")


def cover(title: str, sub: str, meta: str) -> str:
    return (f'<div class="cover"><img src="{logo_data_uri()}"><h1>{html.escape(title)}</h1>'
            f'<div class="sub">{html.escape(sub)}</div><div class="meta">{meta}</div>'
            '<div class="disc">FICTIONAL TRAINING EXAMPLE — Nimbus Technologies and its HR policies are fictional. '
            'This is not real HR, legal or payroll guidance.</div></div>')


def page(title: str, body: str, css: str = CSS) -> str:
    return (f'<!doctype html><html><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
            f'<style>{css}</style></head><body>{body}</body></html>')


def runs_table() -> str:
    names = {"A": "A-baseline", "B": "B-improved", "C": "C-costcut"}
    s = {k: json.loads((ROOT / "runs" / "demo" / f"{v}.json").read_text(encoding="utf-8")) for k, v in names.items()}

    def pct(v):
        return f"{v * 100:.1f}%"
    rows = [("Provenance", *[s[k]["provenance"] for k in "ABC"]),
            ("Cases passed (of 28)", *[str(s[k]["summary"]["passed"]) for k in "ABC"]),
            ("Outdated-policy traps failed (of 4)", *[str(s[k]["summary"]["critical_failed"]) for k in "ABC"]),
            ("Correctness", *[pct(s[k]["summary"]["correctness"]) for k in "ABC"]),
            ("Abstention accuracy", *[pct(s[k]["summary"]["abstention_accuracy"]) for k in "ABC"]),
            ("Recall@k", *[pct(s[k]["summary"]["recall_at_k"]) for k in "ABC"]),
            ("Precision@k", *[pct(s[k]["summary"]["precision_at_k"]) for k in "ABC"]),
            ("Input tokens / case", *[f"{s[k]['summary']['input_tokens_per_case']:.0f}" for k in "ABC"]),
            ("Run ID", *[s[k]["run_id"] for k in "ABC"])]
    head = "<tr><th></th><th>A · Baseline</th><th>B · Improved (reference)</th><th>C · Cost-cut</th></tr>"
    body = "".join("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table>{head}{body}</table>"


def handbook() -> str:
    by_key = {x["key"]: x for x in SCRIPT}
    timeline = "".join(
        f"<tr><td>{i}</td><td>{by_key[k]['time'][0]:02d}–{by_key[k]['time'][1]:02d}</td><td>{html.escape(by_key[k]['title'])}</td></tr>"
        for i, k in enumerate(ITR_ORDER, 1) if k not in ("hq",))
    slides = []
    for i, k in enumerate(ITR_ORDER, 1):
        s = by_key[k]
        cls = "section" if k.startswith("sec") else ("demo" if k.startswith("demo") else "")
        parts = [f'<div class="slide {cls}"><div class="hd"><span>Slide {i} · {html.escape(s["title"])}</span>'
                 f'<span class="t">{s["time"][0]:02d}:00–{s["time"][1]:02d}:00</span></div>',
                 f'<div class="lbl">Say</div><p>{html.escape(s["say"])}</p>']
        for lab, key in (("Example", "example"), ("Show / do", "show"), ("Transition", "next")):
            if s[key]:
                parts.append(f'<div class="lbl">{lab}</div><p>{html.escape(s[key])}</p>')
        parts.append("</div>")
        slides.append("".join(parts))
    intro = f"""
<h1 class="first">How to use this handbook</h1>
<p>This handbook is the complete presenter guide for the 90-minute <b>Evaluation &amp; LLMOps</b> intern session.
The main deck is <code>presentation/RAGOps_Lab_ITR.pptx</code> (IT Resonance template, 37 slides). Its speaker notes contain the
same script as section 2 of this handbook. A Slidev deck in <code>slides/</code> is the backup.</p>
<h2>The story</h2>
<ol><li><b>Failure</b> — the baseline HR assistant recites last year's (2025) leave-encashment procedure; encashment was discontinued in 2026.</li>
<li><b>Investigation</b> — 28 labelled cases separate retrieval failures from generation failures.</li>
<li><b>Improvement</b> — hybrid retrieval + grounded prompt (config B), measured on the same dataset.</li>
<li><b>Regression</b> — a cost-cutting change (config C) is blocked by the release gate, in GitHub Actions.</li>
<li><b>Challenge</b> — interns try to fool the HR assistant live.</li></ol>
<h2>The evidence (real Gemini runs)</h2>{runs_table()}
<p>All responses are real API calls to <code>gemini-3.5-flash-lite</code> (judge <code>gemini-3.1-flash-lite</code>) on the free tier.
“mixed” = a few responses were replayed from identical requests recorded live earlier the same night (the cold-open probes, and the 7 answers from C's first run before it hit the quota); all other calls were live.</p>
<img class="shot" src="{img_uri('app-ask-compare-ABC.png')}">
<p><i>The same question through A, B and C (recorded real responses): A and C recite the superseded 2025 encashment procedure, B says it was discontinued.</i></p>
<h1>1 · Session timeline (ITR deck)</h1><table class="compact"><tr><th>Slide</th><th>Minutes</th><th>Title</th></tr>{timeline}</table>
<h1>2 · Slide-by-slide script</h1>{''.join(slides)}
"""
    rest = (md(read("RUNBOOK.md").replace("# Presenter runbook", "# 3 · Presenter runbook", 1))
            + md(read("DEMO_BACKUPS.md").replace("# Demo backups", "# 4 · Demo backups", 1))
            + md(read("CI_DEMO.md").replace("# CI demo", "# 5 · CI demo", 1)))
    shots = (f'<h1>6 · App screenshots (recorded real responses)</h1>'
             f'<h3>Cold open — config A</h3><img class="shot" src="{img_uri("app-ask-A-coldopen.png")}">'
             f'<h3>Evaluate tab — saved run A</h3><img class="shot" src="{img_uri("app-evaluate-A.png")}">'
             f'<h3>Experiments tab</h3><img class="shot" src="{img_uri("app-experiments.png")}">'
             f'<h3>Release gate — C vs reference</h3><img class="shot" src="{img_uri("app-gate-C-fail.png")}">')
    return (cover("Presenter Handbook", "Evaluation & LLMOps — RAGOps Lab", "GenAI intern session · 3 November 2026 · 90 minutes")
            + intro + rest + shots)


def study_guide() -> str:
    from study_guide_data import render_study_guide  # noqa: E402  (presentation/study_guide_data.py)

    return (cover("Study Guide", "Evaluation & LLMOps — every concept from zero, with diagrams",
                  "For the presenter · RAGOps Lab (Nimbus HR) · 3 November 2026")
            + render_study_guide())


def quick_guide() -> str:
    from study_guide_data import render_quick_guide  # noqa: E402

    return (cover("Quick Guide", "Evaluation & LLMOps — just what you need for today, in pictures",
                  "For the presenter · RAGOps Lab (Nimbus HR) · 3 November 2026 · the short version")
            + render_quick_guide())


DOCS_TO_BUILD = {
    "00_Quick_Guide": ("Quick Guide", quick_guide),
    "00_Study_Guide": ("Study Guide", study_guide),
    "01_Presenter_Handbook": ("Presenter Handbook", handbook),
    "02_Concepts_and_Metrics_Guide": ("Concepts & Metrics Guide", lambda: cover(
        "Concepts & Metrics Guide", "Evaluation & LLMOps explained with an HR assistant", "For interns · 3 November 2026")
        + md(read("CONCEPT_GUIDE.md"), first_h1=True)
        + f'<h1>The LLMOps loop</h1><img class="shot" src="{img_uri("llmops_loop.png")}">'
        + md(read("METRICS_GUIDE.md")) + md(read("LIMITATIONS.md"))),
    "03_QA_Bank": ("Q&A Bank", lambda: cover("Q&A Bank", "25 likely questions — with honest answers", "Evaluation & LLMOps · 3 November 2026")
                   + md(read("QA_BANK.md"), first_h1=True)),
    "04_Cheat_Sheet": ("Cheat Sheet", lambda: md(read("CHEAT_SHEET.md"), first_h1=True)),
    "05_Project_Guide": ("Project Guide", lambda: cover("RAGOps Lab — Project Guide", "Setup, commands, architecture",
                                                        "Repository README · 3 November 2026")
                         + md((ROOT / "README.md").read_text(encoding="utf-8"), first_h1=True)),
}


def main(argv: list[str] | None = None) -> int:
    """Build all documents, or only the ones named on the command line (e.g. `build_docs.py 00_Study_Guide`)."""
    only = set(argv or [])
    unknown = only - set(DOCS_TO_BUILD)
    if unknown:
        print(f"Unknown document(s): {sorted(unknown)}. Choose from {list(DOCS_TO_BUILD)}")
        return 2
    HTML_DIR.mkdir(parents=True, exist_ok=True)
    for name, (title, fn) in DOCS_TO_BUILD.items():
        if only and name not in only:
            continue
        h = HTML_DIR / f"{name}.html"
        css = CSS + (STUDY_CSS if name in ("00_Study_Guide", "00_Quick_Guide") else "")
        h.write_text(page(title, fn(), css), encoding="utf-8")
        pdf = OUT / f"{name}.pdf"
        subprocess.run(["node", str(NODE_SCRIPT), str(h), str(pdf), f"Evaluation & LLMOps — {title}"],
                       check=True, cwd=str(ROOT / "slides"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
