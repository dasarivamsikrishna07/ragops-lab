"""Inline SVG diagrams for the study guide, in IT Resonance colours. Pure Python, works offline.

    from diagrams import FIGS, bar_chart
    svg_html = FIGS["rag_architecture"]()        # a <figure> with an inline <svg>

Building blocks: Fig (boxes, rounded boxes, arrows, elbow arrows, labels, circles), bar_chart (grouped bars),
hbar_chart (horizontal bars). Text that would not fit in its box is shrunk automatically, so labels never spill.
Every diagram is a function in FIGS; data-driven charts (run results, benchmark) are built by build_docs.py
from the run files with bar_chart / hbar_chart, so no number is hard-coded here except the verified STAIR
paper results (arXiv:2609.03874) and clearly labelled illustrative values.
"""
from __future__ import annotations

import html
import math
import re
from typing import Iterable

NAVY, ORANGE, PURPLE, TEXT, MUTED = "#2A2A86", "#F46F21", "#7030A0", "#262633", "#6b6b80"
GREEN, RED, AMBER = "#2E8B57", "#C0392B", "#C98A00"

KINDS = {
    "navy": ("#2A2A86", "#2A2A86", "#FFFFFF"),
    "orange": ("#F46F21", "#F46F21", "#FFFFFF"),
    "purple": ("#7030A0", "#7030A0", "#FFFFFF"),
    "lnavy": ("#ECECF8", "#2A2A86", TEXT),
    "lorange": ("#FFF1E7", "#F46F21", TEXT),
    "lpurple": ("#F5EDFB", "#7030A0", TEXT),
    "grey": ("#F4F4F8", "#B8B8CC", TEXT),
    "white": ("#FFFFFF", "#B8B8CC", TEXT),
    "good": ("#E8F5EE", "#2E8B57", "#1D5C3A"),
    "bad": ("#FDECEA", "#C0392B", "#8E2A20"),
    "old": ("#FFF6E0", "#C98A00", "#6b4a00"),
}

_fig_counter = [0]


def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def text_width(s: str, fs: float, bold: bool = False) -> float:
    """Rough width of a text line in user units (Segoe UI / Open Sans)."""
    w = 0.0
    for ch in s:
        if ch in "il.,:;'|!()[]/ ":
            w += 0.30
        elif ch in "mwMW@%":
            w += 0.85
        elif ch.isupper() or ch.isdigit():
            w += 0.62
        else:
            w += 0.53
    return w * fs * (1.06 if bold else 1.0)


class Fig:
    def __init__(self, w: int = 1000, h: int = 400):
        _fig_counter[0] += 1
        self.id = f"f{_fig_counter[0]}"
        self.w, self.h = w, h
        self.parts: list[str] = []
        self.markers: set[str] = set()

    # ------------------------------------------------------------- primitives
    def _marker(self, color: str) -> str:
        mid = f"{self.id}a{color.strip('#')}"
        self.markers.add(color)
        return mid

    def text(self, x, y, s, fs=15, color=TEXT, anchor="middle", bold=False, italic=False, max_w=None, lh=1.25,
             mono=False):
        lines = str(s).split("\n")
        if max_w:
            widest = max(text_width(ln, fs, bold) for ln in lines)
            if widest > max_w:
                fs = fs * max_w / widest
        n = len(lines)
        y0 = y - (n - 1) * fs * lh / 2 + fs * 0.35
        fam = "Consolas, monospace" if mono else "Segoe UI, Open Sans, Arial, sans-serif"
        attrs = (f'font-family="{fam}" font-size="{fs:.1f}" fill="{color}" text-anchor="{anchor}"'
                 + (' font-weight="700"' if bold else "") + (' font-style="italic"' if italic else ""))
        spans = "".join(f'<tspan x="{x:.1f}" y="{y0 + i * fs * lh:.1f}">{esc(ln)}</tspan>' for i, ln in enumerate(lines))
        self.parts.append(f"<text {attrs}>{spans}</text>")

    def rect(self, x, y, w, h, fill="#fff", stroke="#B8B8CC", r=8, sw=1.6, dash=False, opacity=1.0):
        d = ' stroke-dasharray="6 4"' if dash else ""
        self.parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" fill="{fill}" '
                          f'stroke="{stroke}" stroke-width="{sw}"{d} opacity="{opacity}"/>')

    def box(self, x, y, w, h, label="", kind="lnavy", fs=16, bold=False, title=None, r=9, dash=False, sw=1.8,
            title_fs=None, align="middle"):
        fill, stroke, tc = KINDS[kind]
        self.rect(x, y, w, h, fill, stroke, r, sw, dash)
        pad = 10
        if title:
            tfs = title_fs or fs + 1
            if label:
                n = len(str(label).split("\n"))
                total = tfs * 1.3 + n * fs * 1.25
                ty = y + h / 2 - total / 2 + tfs * 0.6
                self.text(x + w / 2, ty, title, tfs, tc, bold=True, max_w=w - 2 * pad)
                self.text(x + w / 2 if align == "middle" else x + pad, ty + tfs * 0.7 + n * fs * 1.25 / 2 + 2, label,
                          fs, tc, anchor=align if align == "middle" else "start", max_w=w - 2 * pad)
            else:
                self.text(x + w / 2, y + h / 2, title, tfs, tc, bold=True, max_w=w - 2 * pad)
        elif label:
            if align == "middle":
                self.text(x + w / 2, y + h / 2, label, fs, tc, bold=bold, max_w=w - 2 * pad)
            else:
                self.text(x + pad, y + h / 2, label, fs, tc, anchor="start", bold=bold, max_w=w - 2 * pad)
        return {"x": x, "y": y, "w": w, "h": h, "cx": x + w / 2, "cy": y + h / 2, "l": x, "r": x + w, "t": y, "b": y + h}

    def circle(self, cx, cy, r, fill="#fff", stroke=NAVY, sw=1.8, label=None, fs=15, tc=TEXT, bold=False):
        self.parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
        if label is not None:
            self.text(cx, cy, label, fs, tc, bold=bold, max_w=2 * r - 8)

    def line(self, x1, y1, x2, y2, color="#B8B8CC", sw=1.5, dash=False):
        d = ' stroke-dasharray="5 4"' if dash else ""
        self.parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{sw}"{d}/>')

    def arrow(self, pts, color=NAVY, sw=2.2, label=None, fs=13, dash=False, label_at=0.5, label_dy=-8,
              label_color=None, head=True, label_bg=True):
        """pts: [(x,y), (x,y), ...] polyline with an arrowhead at the end."""
        d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
        m = f' marker-end="url(#{self._marker(color)})"' if head else ""
        da = ' stroke-dasharray="7 5"' if dash else ""
        self.parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"{da}{m}/>')
        if label:
            # place label on the longest segment
            segs = list(zip(pts[:-1], pts[1:]))
            (x1, y1), (x2, y2) = max(segs, key=lambda s: math.dist(s[0], s[1]))
            lx, ly = x1 + (x2 - x1) * label_at, y1 + (y2 - y1) * label_at + label_dy
            if label_bg:
                lines = str(label).split("\n")
                tw = max(text_width(ln, fs) for ln in lines) + 8
                th = fs * 1.25 * len(lines) + 2
                self.parts.append(f'<rect x="{lx - tw / 2:.1f}" y="{ly - th / 2:.1f}" width="{tw:.1f}" height="{th:.1f}" '
                                  f'fill="#ffffff" opacity="0.92" rx="3"/>')
            self.text(lx, ly, label, fs, label_color or color)

    def harrow(self, a, b, **kw):
        """Straight arrow from the right edge of box a to the left edge of box b."""
        self.arrow([(a["r"], a["cy"]), (b["l"] - 2, b["cy"])], **kw)

    def varrow(self, a, b, **kw):
        self.arrow([(a["cx"], a["b"]), (b["cx"], b["t"] - 2)], **kw)

    def raw(self, s: str):
        self.parts.append(s)

    # ------------------------------------------------------------- output
    def svg(self) -> str:
        defs = "".join(
            f'<marker id="{self.id}a{c.strip("#")}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
            f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>' for c in self.markers)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="100%" '
                f'preserveAspectRatio="xMidYMid meet" role="img"><defs>{defs}</defs>{"".join(self.parts)}</svg>')

    def figure(self, caption: str = "", size: str = "") -> str:
        cap = f"<figcaption>{esc(caption)}</figcaption>" if caption else ""
        cls = f"fig {size}".strip()
        return f'<figure class="{cls}">{self.svg()}{cap}</figure>'


# ====================================================================== charts
def bar_chart(categories: list[str], series: list[tuple[str, list[float | None], str]], *, ymax: float = 100,
              unit: str = "%", w: int = 1000, h: int = 380, fmt: str = "{:.1f}", caption: str = "",
              ylabel: str = "", size: str = "", value_fs: float = 13) -> str:
    """Grouped vertical bar chart. series = [(name, values per category, colour)]. None values are skipped."""
    f = Fig(w, h)
    left, right, top, bottom = 70, 20, 50 if len(series) > 1 else 24, 58
    pw, ph = w - left - right, h - top - bottom
    # grid
    for i in range(5):
        v = ymax * i / 4
        y = top + ph - ph * i / 4
        f.line(left, y, left + pw, y, "#E3E3EE", 1)
        f.text(left - 10, y, (fmt.format(v) if ymax < 10 else f"{v:.0f}") + unit, 12, MUTED, anchor="end")
    if ylabel:
        f.raw(f'<text x="18" y="{top + ph / 2:.0f}" font-size="13" fill="{MUTED}" text-anchor="middle" '
              f'font-family="Segoe UI, Arial" transform="rotate(-90 18 {top + ph / 2:.0f})">{esc(ylabel)}</text>')
    gw = pw / len(categories)
    ns = len(series)
    bw = min(70, gw * 0.78 / ns)
    for ci, cat in enumerate(categories):
        gx = left + gw * ci + (gw - bw * ns) / 2
        for si, (name, vals, col) in enumerate(series):
            v = vals[ci]
            x = gx + si * bw
            if v is None:
                f.text(x + bw / 2, top + ph - 10, "n/a", 11, MUTED)
                continue
            bh = ph * max(0.0, min(v, ymax)) / ymax
            f.parts.append(f'<rect x="{x + 2:.1f}" y="{top + ph - bh:.1f}" width="{bw - 4:.1f}" height="{bh:.1f}" fill="{col}" rx="2"/>')
            f.text(x + bw / 2, top + ph - bh - 9, fmt.format(v), value_fs, TEXT, max_w=bw + 6)
        f.text(left + gw * ci + gw / 2, top + ph + 22, cat, 14, TEXT, bold=True, max_w=gw - 6)
    f.line(left, top + ph, left + pw, top + ph, "#8888A0", 1.4)
    if ns > 1:
        x = left
        for name, _, col in series:
            f.parts.append(f'<rect x="{x}" y="14" width="14" height="14" fill="{col}" rx="2"/>')
            f.text(x + 20, 21, name, 13, TEXT, anchor="start")
            x += 34 + text_width(name, 13)
    return f.figure(caption, size)


def hbar_chart(labels: list[str], values: list[float | None], colors: list[str] | str = NAVY, *, xmax: float = 100,
               unit: str = "", w: int = 1000, row_h: int = 34, fmt: str = "{:.1f}", caption: str = "",
               label_w: int = 330, size: str = "") -> str:
    h = 30 + row_h * len(labels) + 10
    f = Fig(w, h)
    left = label_w
    pw = w - left - 90
    cols = colors if isinstance(colors, list) else [colors] * len(labels)
    for i, (lab, v) in enumerate(zip(labels, values)):
        y = 20 + i * row_h
        f.text(left - 12, y + row_h / 2 - 2, lab, 14, TEXT, anchor="end", max_w=label_w - 20)
        f.parts.append(f'<rect x="{left}" y="{y + 4:.1f}" width="{pw:.1f}" height="{row_h - 12}" fill="#F1F1F7" rx="3"/>')
        if v is None:
            f.text(left + 30, y + row_h / 2 - 2, "n/a", 13, MUTED)
            continue
        bw = pw * max(0.0, min(v, xmax)) / xmax
        f.parts.append(f'<rect x="{left}" y="{y + 4:.1f}" width="{bw:.1f}" height="{row_h - 12}" fill="{cols[i]}" rx="3"/>')
        f.text(left + bw + 8, y + row_h / 2 - 2, fmt.format(v) + unit, 14, TEXT, anchor="start", bold=True)
    return f.figure(caption, size)


# ====================================================================== chapter 1 — LLM basics
def fig_prompt_anatomy() -> str:
    f = Fig(1000, 400)
    f.text(500, 22, "What the model actually receives on every request (config B)", 17, NAVY, bold=True)
    sys_ = f.box(30, 50, 430, 92, "prompts/prompt_v2.txt — role + 7 grounding rules\n(e.g. never apply superseded 2025 policies)",
                 "lnavy", 14, title="1 · System prompt")
    ctx = f.box(30, 154, 430, 92, "top-5 excerpts, each shown as\n[HR-02 | Annual Leave and Sick Leave] text…", "lorange", 14,
                title="2 · Context (retrieved excerpts)")
    q = f.box(30, 258, 430, 62, "\"How many days of annual leave do I get per year?\"", "lpurple", 14, title="3 · User question")
    out = f.box(30, 332, 430, 56, "answer as JSON {answerable, answer, citations}", "grey", 14, title="4 · Output contract")
    f.rect(18, 42, 454, 354, "none", NAVY, 12, 1.4, dash=True)
    f.text(245, 410 - 2, "", 12)
    llm = f.box(560, 160, 170, 100, "gemini-3.5-\nflash-lite", "navy", 17, title="LLM")
    f.arrow([(472, 210), (556, 210)], NAVY, label="one prompt\n(all 4 parts)", fs=13, label_dy=-26)
    res = f.box(790, 120, 190, 180, '{\n "answerable": true,\n "answer": "24 days…",\n "citations": ["HR-02"]\n}', "white", 14,
                align="start")
    f.text(885, 108, "Structured JSON answer", 14, NAVY, bold=True)
    f.harrow(llm, res, color=NAVY)
    f.text(645, 290, "Everything must fit inside\nthe context window", 13, MUTED, italic=True)
    return f.figure("Figure 1.1 — Anatomy of one request. The system prompt, the retrieved context and the question are "
                    "all just text (tokens) sent together; the output contract asks for JSON so code can read the answer.")


def fig_tokens() -> str:
    f = Fig(1000, 210)
    f.text(500, 22, "Text → tokens (ILLUSTRATIVE split — every model has its own tokenizer)", 16, NAVY, bold=True)
    toks = ["How", " do", " I", " en", "cash", " my", " unused", " leave", " at", " the", " end", " of", " the", " year", "?"]
    x = 20
    cols = ["lnavy", "lorange", "lpurple"]
    for i, t in enumerate(toks):
        wdt = max(44, text_width(t.strip() or "·", 16) + 22)
        f.box(x, 50, wdt, 46, t.strip(), cols[i % 3], 16)
        x += wdt + 6
    f.text(500, 125, f"{len(toks)} tokens (illustrative). Rule of thumb for English: 1 token ≈ ¾ of a word ≈ 4 characters.", 14, TEXT)
    f.text(500, 160, "Why it matters: price, speed and the context-window limit are all counted in tokens.", 14, TEXT)
    f.text(500, 190, "Real measurement from our runs: config A sent 425 input tokens per case, B 820, C 197.", 14, PURPLE, bold=True)
    return f.figure("Figure 1.2 — Tokens are the units an LLM reads and writes. The split shown is illustrative; "
                    "the per-case token counts are real (run files A/B/C, summary.input_tokens_per_case).")


def fig_temperature() -> str:
    f = Fig(1000, 300)
    f.text(500, 22, "Next-token choice for \"Annual leave is ___\" (ILLUSTRATIVE probabilities)", 16, NAVY, bold=True)
    words = ["24", "18", "twenty", "paid", "unlimited"]
    low = [0.86, 0.09, 0.03, 0.015, 0.005]
    high = [0.46, 0.21, 0.13, 0.12, 0.08]
    for col, (title, ps, c) in enumerate((("Low temperature (e.g. 0.2): sharp, repeatable", low, NAVY),
                                         ("High temperature (e.g. 1.0+): flatter, more varied", high, ORANGE))):
        ox = 40 + col * 490
        f.text(ox + 210, 58, title, 15, c, bold=True)
        for i, (wd, p) in enumerate(zip(words, ps)):
            y = 80 + i * 40
            f.text(ox + 70, y + 14, wd, 15, TEXT, anchor="end")
            f.rect(ox + 80, y, 330, 28, "#F1F1F7", "none", 3, 0)
            f.rect(ox + 80, y, 330 * p, 28, c, "none", 3, 0)
            f.text(ox + 88 + 330 * p, y + 14, f"{p:.0%}", 13, TEXT, anchor="start")
    return f.figure("Figure 1.3 — Temperature reshapes the probability of the next token. Low = the top choice almost always "
                    "wins; high = other choices are picked more often. Gemini 3 is run at the provider default (1.0) in this project.")


def fig_context_window() -> str:
    f = Fig(1000, 170)
    f.text(500, 22, "The context window is a fixed token budget for input + output", 16, NAVY, bold=True)
    x = 40
    parts = [("system prompt", 150, "lnavy"), ("retrieved excerpts (top-k)", 360, "lorange"), ("question", 110, "lpurple"),
             ("answer (output)", 150, "grey"), ("unused room", 150, "white")]
    for lab, wd, k in parts:
        f.box(x, 50, wd, 56, lab, k, 14, dash=(k == "white"))
        x += wd
    f.arrow([(40, 128), (960, 128)], MUTED, sw=1.4)
    f.arrow([(960, 128), (40, 128)], MUTED, sw=1.4)
    f.text(500, 150, "Longer context = more tokens = more cost and latency. Bigger top-k fills more of the budget.", 14, TEXT)
    return f.figure("Figure 1.4 — Widths are illustrative. If the evidence is not inside the window, the model cannot use it.")


# ====================================================================== chapter 2 — RAG
def fig_rag_architecture() -> str:
    f = Fig(1000, 640)
    f.text(500, 22, "RAG end to end in RAGOps Lab (config B shown)", 18, NAVY, bold=True)
    # offline lane
    f.rect(12, 42, 976, 200, "#FAFAFD", "#C9C9DD", 12, 1.2)
    f.text(30, 62, "OFFLINE — build the index once (ingest)", 14, NAVY, anchor="start", bold=True)
    a = f.box(28, 84, 150, 120, "nimbus_hr_\nhandbook.md\n(2026 + 2025\nappendix)", "white", 13, title="Handbook")
    b = f.box(210, 84, 150, 120, "16 sections with\nstable IDs\nHR-01…HR-10,\nAPX-0…APX-5", "lnavy", 13, title="Sections")
    c = f.box(392, 84, 160, 120, "400 chars,\n80 overlap\n→ 23 chunks\n(A: 800/0 → 16)", "lorange", 13, title="Chunking")
    d = f.box(584, 84, 180, 120, "gemini-embedding-001\n768 numbers per\nchunk (a vector)\n+ BM25 word index", "lpurple", 13,
              title="Embed + index")
    e = f.box(796, 84, 176, 120, "chunk text\n+ section ID + title\n+ vector", "grey", 13, title="Index (store)")
    for p, q in ((a, b), (b, c), (c, d), (d, e)):
        f.harrow(p, q)
    # online lane
    f.rect(12, 262, 976, 360, "#FFFDFB", "#F3C6A8", 12, 1.2)
    f.text(30, 282, "ONLINE — every question (query time)", 14, ORANGE, anchor="start", bold=True)
    q = f.box(28, 304, 170, 86, "\"How do I encash my\nunused leave…?\"", "lpurple", 13, title="Question")
    qe = f.box(230, 304, 170, 86, "same embedding model\n+ BM25 tokens", "lpurple", 13, title="Embed query")
    r = f.box(432, 304, 200, 86, "cosine similarity + BM25\n→ fused with RRF\n→ top-k = 5 chunks", "lorange", 13, title="Retrieve")
    p = f.box(664, 304, 150, 86, "system prompt v2\n+ titled excerpts\n+ question", "lnavy", 13, title="Prompt")
    g = f.box(846, 304, 126, 86, "gemini-3.5-\nflash-lite", "navy", 14, title="LLM")
    for x1, x2 in ((q, qe), (qe, r), (r, p), (p, g)):
        f.harrow(x1, x2)
    f.arrow([(e["cx"], e["b"]), (e["cx"], 248), (r["cx"], 248), (r["cx"], r["t"] - 2)], PURPLE, dash=True,
            label="search the index", fs=13, label_dy=-9)
    j = f.box(690, 450, 282, 110, '{"answerable": false,\n "answer": "Paying out unused leave\n   in cash was discontinued…",\n "citations": [ … ]}',
              "white", 13, align="start")
    f.text(831, 438, "JSON answer with citations", 13, NAVY, bold=True)
    f.arrow([(g["cx"], g["b"]), (g["cx"], 424)], NAVY)
    u = f.box(410, 460, 240, 90, "answer + cited section IDs\nshown in the Ask HR tab", "good", 13, title="Employee")
    f.arrow([(j["l"], j["cy"]), (u["r"] + 2, u["cy"])], NAVY)
    t = f.box(28, 440, 330, 140, "• scored against labels (Chapters 5–7)\n• trace → runs/traces/requests.jsonl\n• tokens, latency, cost recorded\n"
              "• run file → release gate (Ch. 11)", "grey", 13, title="LLMOps around it", align="start")
    f.arrow([(u["l"], u["cy"]), (t["r"] + 2, u["cy"])], MUTED, dash=True)
    f.text(560, 600, "Retrieval decides WHAT the model can see; the prompt decides HOW it may use it.", 14, PURPLE, bold=True)
    return f.figure("Figure 2.1 — The full RAG pipeline. Top: indexing, done once. Bottom: what happens for every question. "
                    "Chunk counts computed from the handbook with ragops.documents.chunk_sections.", "big")


def fig_chunking() -> str:
    f = Fig(1000, 300)
    f.text(500, 22, "Chunking one long section (character windows; chunks never cross section boundaries)", 16, NAVY, bold=True)
    f.text(20, 66, "Section text", 14, TEXT, anchor="start", bold=True)
    f.rect(160, 50, 820, 32, "#ECECF8", NAVY, 4, 1.4)
    f.text(570, 66, "e.g. 1 200 characters (ILLUSTRATIVE length)", 13, NAVY)
    # 800/0
    f.text(20, 128, "A: 800 / 0", 14, NAVY, anchor="start", bold=True)
    s = 820 / 1200
    f.box(160, 110, 800 * s, 34, "chunk 1 (800)", "lnavy", 13)
    f.box(160 + 800 * s, 110, 400 * s, 34, "chunk 2 (400)", "lnavy", 13)
    # 400/80
    f.text(20, 200, "B: 400 / 80", 14, ORANGE, anchor="start", bold=True)
    starts = [0, 320, 640, 960]
    for i, st in enumerate(starts):
        end = min(st + 400, 1200)
        y = 168 + (i % 2) * 38
        f.box(160 + st * s, y, (end - st) * s, 32, f"chunk {i + 1}", "lorange", 13)
    for st in starts[1:]:
        f.rect(160 + st * s, 166, 80 * s, 76, "#7030A0", "none", 2, 0, opacity=0.18)
    f.text(570, 270, "Purple bands = 80-character overlap: a sentence cut at a boundary still appears whole in one chunk.", 14, PURPLE)
    return f.figure("Figure 2.2 — Size/overlap trade-off. Bigger chunks keep context together but add noise and tokens; smaller "
                    "chunks are more precise. Real counts on our handbook: 800/0 → 16 chunks (every section fits in one), 400/80 → 23 chunks.")


def fig_vectors() -> str:
    f = Fig(1000, 340)
    f.text(500, 22, "Embeddings: meaning as direction (2-D sketch of a 768-D idea — ILLUSTRATIVE)", 16, NAVY, bold=True)
    ox, oy = 120, 300
    f.arrow([(ox, oy), (ox + 400, oy)], "#9999B0", sw=1.4)
    f.arrow([(ox, oy), (ox, oy - 260)], "#9999B0", sw=1.4)
    pts = [("Q: \"cash for unused leave?\"", 350, 205, PURPLE), ("APX-5 leave encashment", 380, 160, AMBER),
           ("HR-10 pay-out discontinued", 330, 230, NAVY), ("HR-06 laptops", 150, 60, MUTED)]
    for lab, x, y, c in pts:
        f.arrow([(ox, oy), (ox + (x - ox) * 0.98, oy - (oy - y) * 0.98)], c, sw=2.4)
        f.text(x + 8, y - 8, lab, 13, c, anchor="start", bold=True)
    # formula box
    f.box(580, 70, 390, 200, "cos(θ) = (A · B) / (|A| × |B|)\n\n1.0 = same direction (same meaning)\n0 = unrelated\n\n"
          "Real example (run B, case X01):\nAPX-1 chunk 0.7194, HR-02 chunk 0.7148", "white", 14, title="Cosine similarity")
    return f.figure("Figure 2.3 — A query and a chunk become vectors; cosine similarity measures the angle between them. "
                    "Note how close the superseded APX-1 and the current HR-02 are (real cosines from run B): meaning alone cannot tell old from new.")


# ====================================================================== chapter 3 — search
def fig_lexical_semantic() -> str:
    f = Fig(1000, 290)
    f.text(500, 22, "Lexical vs semantic matching", 17, NAVY, bold=True)
    l = f.box(20, 50, 470, 220, "Matches the SAME WORDS.\n\n\"encash\" in the query → finds APX-5\n(\"encash unused leave…\")\n\n"
              "✓ exact codes, IDs, numbers (LE-9, HR-07)\n✗ misses synonyms: \"pay out\" ≠ \"encash\"", "lnavy", 14,
              title="Lexical: TF-IDF, BM25")
    r = f.box(510, 50, 470, 220, "Matches the MEANING.\n\n\"get money for leave I didn't take\"\n→ near \"encashment\" and \"paying out leave\"\n\n"
              "✓ synonyms, paraphrases\n✗ weak on exact codes; old ≈ new text", "lpurple", 14, title="Semantic: embeddings")
    return f.figure("Figure 3.1 — The two families fail in different places, which is why hybrid search combines them.")


def fig_bm25_saturation() -> str:
    f = Fig(1000, 330)
    f.text(500, 20, "BM25 term-frequency saturation:  tf·(k1+1) / (tf + k1)   (b = 0, i.e. average-length chunk)", 15, NAVY, bold=True)
    left, top, pw, ph = 90, 50, 560, 230
    ymax = 3.2
    for i in range(5):
        y = top + ph - ph * i / 4
        f.line(left, y, left + pw, y, "#E3E3EE", 1)
        f.text(left - 8, y, f"{ymax * i / 4:.1f}", 12, MUTED, anchor="end")
    for i in range(0, 11, 2):
        x = left + pw * i / 10
        f.text(x, top + ph + 18, str(i), 12, MUTED)
    f.text(left + pw / 2, top + ph + 40, "how many times the word appears in the chunk (tf)", 13, TEXT)
    curves = [("plain TF (no saturation)", None, "#B8B8CC"), ("k1 = 2.0", 2.0, PURPLE), ("k1 = 1.5 (rank-bm25 default)", 1.5, NAVY),
              ("k1 = 0.5", 0.5, ORANGE)]
    for name, k1, col in curves:
        pts = []
        for j in range(0, 101):
            tf = j / 10
            v = tf / 3.3 if k1 is None else tf * (k1 + 1) / (tf + k1)
            pts.append((left + pw * tf / 10, top + ph - ph * min(v, ymax) / ymax))
        d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
        f.raw(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="2.6"/>')
    ly = 70
    for name, k1, col in curves:
        f.raw(f'<rect x="690" y="{ly - 7}" width="26" height="5" fill="{col}"/>')
        f.text(724, ly - 4, name, 13, TEXT, anchor="start")
        ly += 28
    f.text(830, 210, "The 2nd mention adds a lot,\nthe 10th adds little.\nk1 controls how fast\nthe curve flattens.", 14, TEXT)
    return f.figure("Figure 3.2 — Curves are computed from the BM25 formula (shape is exact; the plain-TF line is scaled for comparison). "
                    "Saturation stops a chunk that repeats \"leave\" nine times from automatically winning.")


def fig_rrf() -> str:
    f = Fig(1000, 380)
    f.text(500, 22, "Reciprocal Rank Fusion on a real ranking (run B, case X04 \"Within how many days must I submit an expense claim?\")",
           14, NAVY, bold=True)
    rows = [("APX-4#1", 1, 1), ("HR-05#1", 3, 2), ("HR-09#1", 2, 4), ("HR-10#2", 4, 3), ("HR-06#1", 6, 5)]
    hx = [30, 230, 380, 530, 790]
    heads = ["chunk", "BM25 rank", "embedding rank", "RRF = 1/(60+r₁) + 1/(60+r₂)", "fused rank"]
    for x, hd in zip(hx, heads):
        f.text(x, 62, hd, 14, NAVY, anchor="start", bold=True)
    f.line(20, 74, 980, 74, NAVY, 1.4)
    fused = []
    for nm, b, e in rows:
        fused.append((nm, b, e, 1 / (60 + b) + 1 / (60 + e)))
    order = sorted(fused, key=lambda t: -t[3])
    for i, (nm, b, e, s) in enumerate(fused):
        y = 100 + i * 44
        k = "old" if nm.startswith("APX") else ("good" if nm.startswith("HR-05") else "white")
        f.box(24, y - 16, 150, 32, nm + (" (2025)" if nm.startswith("APX") else ""), k, 13)
        f.text(270, y, str(b), 15, TEXT)
        f.text(440, y, str(e), 15, TEXT)
        f.text(530, y, f"1/{60 + b} + 1/{60 + e} = {s:.5f}", 14, TEXT, anchor="start", mono=True)
        f.text(830, y, str(order.index((nm, b, e, s)) + 1), 16, ORANGE, bold=True)
    f.text(500, 335, "HR-05 (the correct 2026 section) is only 3rd in BM25 but 2nd in embeddings → fused rank 2.", 14, PURPLE, bold=True)
    f.text(500, 360, "RRF uses only ranks, so BM25 scores (≈5) and cosines (≈0.7) never need to be put on the same scale.", 13, TEXT)
    return f.figure("Figure 3.3 — Ranks and fused scores are the real values stored in runs/demo/B-improved.json "
                    "(field retrieved[].components; fused scores rounded there to 5 decimals).")


# ====================================================================== chapter 4 — the trap
def fig_trap() -> str:
    f = Fig(1000, 470)
    f.text(500, 22, "Cold open F01: \"How do I encash my unused leave at the end of the year?\"", 16, NAVY, bold=True)
    f.text(250, 56, "Config A — context shows IDs only", 15, RED, bold=True)
    f.text(750, 56, "Config B — context shows IDs + titles", 15, GREEN, bold=True)
    f.box(20, 72, 460, 150, "[APX-5] To encash unused leave at the end of the\nyear: open PeopleHub, fill in leave encashment\nform LE-9 … submit it by 15 December …\n"
          "[APX-1] Every employee gets 18 days …\n[HR-02] Every full-time employee receives 24 days …", "white", 13, align="start")
    f.box(520, 72, 460, 150, "[APX-5 | Appendix A5 — 2025 Policy (Superseded):\n  Leave Encashment] To encash unused leave …\n"
          "[HR-02 | Annual Leave and Sick Leave] …\n[APX-1 | … 2025 Policy (Superseded) …] …\n[HR-10 | Policy Changes in 2026 …] Paying out … discontinued", "white", 13, align="start")
    f.box(20, 240, 460, 70, "prompt v1: \"be helpful and give a complete,\nconfident answer\" — no rule about old policies", "bad", 13)
    f.box(520, 240, 460, 70, "prompt v2 rule 2: never apply sections titled\n\"2025 Policy (Superseded)\"; rule 5: correct false premises", "good", 13)
    f.box(20, 330, 460, 120, "\"…open PeopleHub, fill in leave encashment\nform LE-9, select up to 15 days … submit it by\n15 December…\"\n→ FAIL (retrieval + generation)",
          "bad", 13, title="A answers (real)")
    f.box(520, 330, 460, 120, "\"Paying out unused leave in cash was discontinued\non 1 January 2026. Unused leave is now either\ncarried forward (up to 10 days) or lapses…\"\n→ PASS",
          "good", 13, title="B answers (real)")
    f.arrow([(250, 224), (250, 238)], RED)
    f.arrow([(750, 224), (750, 238)], GREEN)
    f.arrow([(250, 312), (250, 328)], RED)
    f.arrow([(750, 312), (750, 328)], GREEN)
    return f.figure("Figure 4.1 — Same question, same handbook. Excerpts abridged; answers quoted from runs/demo/A-baseline.json "
                    "and B-improved.json. In both runs the 2025 APX-5 chunk is ranked FIRST — B wins because it can see the title and has rules for it, "
                    "and because top-5 also brings HR-10 into view.", "big")


# ====================================================================== chapter 5 — evaluation basics
def fig_eval_loop() -> str:
    f = Fig(1000, 230)
    f.text(500, 22, "An evaluation run: same labelled cases → system under test → scores → decision", 16, NAVY, bold=True)
    a = f.box(20, 60, 170, 120, "28 labelled cases\nhr_eval.jsonl\nds-636fa31ceb", "lpurple", 14, title="Dataset")
    b = f.box(225, 60, 170, 120, "config A, B, C…\n(retrieval + prompt\n+ models)", "lnavy", 14, title="System")
    c = f.box(430, 60, 170, 120, "question,\nretrieved IDs,\nJSON answer", "white", 14, title="Outputs")
    d = f.box(635, 60, 160, 120, "rules (metrics.py)\n+ judge (info only)", "lorange", 14, title="Scoring")
    e = f.box(830, 60, 150, 120, "run JSON →\nrelease gate", "navy", 14, title="Decision")
    for p, q in ((a, b), (b, c), (c, d), (d, e)):
        f.harrow(p, q)
    f.text(500, 210, "Change ONE thing → re-run the SAME cases → compare per case, not just the average.", 14, PURPLE, bold=True)
    return f.figure("Figure 5.1 — Evaluation replaces \"it looked fine when I tried it\" with a repeatable measurement.")


def fig_case_types(counts: dict[str, int]) -> str:
    labels = {"direct": "Direct (one section)", "multi_section": "Multi-section", "unanswerable": "Unanswerable",
              "false_premise": "False premise", "distractor": "Outdated-policy trap (distractor)"}
    keys = list(labels)
    return hbar_chart([labels[k] for k in keys], [counts.get(k, 0) for k in keys],
                      [NAVY, PURPLE, MUTED, ORANGE, RED], xmax=max(counts.values()) + 1, fmt="{:.0f}", unit=" cases",
                      caption="Figure 5.2 — The 28 cases by type (counted from data/evaluation/hr_eval.jsonl at build time).",
                      label_w=360)


def fig_levels_methods() -> str:
    f = Fig(1000, 330)
    f.text(250, 22, "4 levels you can evaluate", 16, NAVY, bold=True)
    levels = [("Agent", "multi-step tool use, plans (not in this project)", "grey"),
              ("RAG", "retrieval quality + grounded answers (our focus)", "lorange"),
              ("Application", "whole HR assistant: JSON, abstain, cite", "lnavy"),
              ("Model", "the raw LLM on general benchmarks", "white")]
    for i, (t, s, k) in enumerate(levels):
        inset = (3 - i) * 22
        f.box(20 + inset, 44 + i * 68, 460 - 2 * inset, 58, s, k, 13, title=t)
    f.text(750, 22, "4 ways to score", 16, NAVY, bold=True)
    methods = [("Rules / code", "exact facts, IDs, JSON valid", "navy"), ("Similarity", "embedding / overlap vs reference", "lnavy"),
               ("LLM judge", "rubric scored by another model", "lpurple"), ("Human review", "expert reads the answer", "lorange")]
    for i, (t, s, k) in enumerate(methods):
        f.box(540, 44 + i * 68, 440, 58, s, k, 13, title=t)
    f.arrow([(990, 50), (990, 300)], MUTED, sw=1.6)
    f.text(760, 320, "top: cheaper, repeatable  →  bottom: more nuanced, costlier, less consistent", 12, MUTED)
    return f.figure("Figure 5.3 — Levels (what you evaluate) and methods (how you score). RAGOps Lab gates on rules; "
                    "the LLM judge is reported for information only.")


def fig_case_card() -> str:
    f = Fig(1000, 330)
    f.text(500, 22, "Anatomy of one labelled case (X01, from hr_eval.jsonl)", 16, NAVY, bold=True)
    f.box(20, 44, 960, 46, "question: \"How many days of annual leave do I get per year?\"      case_type: distractor", "lpurple", 15, align="start")
    rows = [("expected_answerable", "true", "should it answer at all?"),
            ("required_facts", "[[\"24 days\", …variants]]", "every group must appear in the answer"),
            ("forbidden_facts", "[[\"18 days\", …]]", "superseded 2025 values → legacy contamination"),
            ("relevant_sections", "[\"HR-02\"]", "where the evidence lives (for Recall@k, MRR…)"),
            ("misleading_sections", "[\"APX-1\"]", "the trap section worded like the question"),
            ("gate_critical", "true", "must pass, or the release gate FAILs")]
    for i, (k, v, why) in enumerate(rows):
        y = 104 + i * 36
        f.text(30, y + 12, k, 14, NAVY, anchor="start", bold=True, mono=True)
        f.text(290, y + 12, v, 14, TEXT, anchor="start", mono=True)
        f.text(600, y + 12, why, 14, MUTED, anchor="start", italic=True)
        f.line(20, y + 30, 980, y + 30, "#E6E6F0", 1)
    return f.figure("Figure 5.4 — Labels turn \"is this answer good?\" into checks a program can run. "
                    "(Variants abridged; correction_facts is used by false-premise cases.)")


# ====================================================================== chapter 6 — retrieval metrics
def fig_ranking_metrics() -> str:
    f = Fig(1000, 330)
    f.text(500, 22, "One real ranking, every retrieval metric (config A, case X01, relevant = {HR-02})", 15, NAVY, bold=True)
    items = [("1", "APX-1", False), ("2", "HR-02", True), ("3", "APX-5", False)]
    for i, (r, s, rel) in enumerate(items):
        y = 56 + i * 70
        f.circle(46, y + 26, 20, NAVY, NAVY, label=r, tc="#fff", bold=True)
        f.box(80, y, 230, 52, s + ("  ✓ relevant" if rel else "  ✗ not relevant"), "good" if rel else "old", 15, bold=rel)
        f.text(330, y + 26, f"discount 1/log₂({int(r) + 1}) = {1 / math.log2(int(r) + 1):.3f}", 13, MUTED, anchor="start")
    calc = ("Precision@3 = 1 relevant / 3 = 0.333\n"
            "Recall@3 = HR-02 found → 1.0\n"
            "Recall@1 = top-1 is APX-1 → 0\n"
            "MRR (this case) = 1 / 2 = 0.5\n"
            "DCG@3 = 0 + 1/log₂3 + 0 = 0.631\n"
            "IDCG@3 = 1 (best order: HR-02 first)\n"
            "nDCG@3 = 0.631 / 1 = 0.631")
    f.box(560, 56, 420, 210, calc, "white", 15, title="Hand calculation", align="start")
    return f.figure("Figure 6.1 — Ranking taken from runs/demo/A-baseline.json; Precision, Recall and MRR match the values "
                    "stored there (0.3333 / 1.0 / 0.5). Recall@1 and nDCG are calculated here by hand.")


def fig_rank_aware() -> str:
    f = Fig(1000, 260)
    f.text(500, 22, "Same items, different order (ILLUSTRATIVE): rank-unaware metrics cannot tell them apart", 15, NAVY, bold=True)
    for col, (title, order) in enumerate((("Ranking X", [True, False, False]), ("Ranking Y", [False, False, True]))):
        ox = 40 + col * 480
        f.text(ox + 200, 56, title, 16, NAVY, bold=True)
        for i, rel in enumerate(order):
            f.box(ox, 70 + i * 46, 160, 38, f"rank {i + 1}: " + ("relevant" if rel else "other"), "good" if rel else "grey", 14)
        p = 1 / 3
        rank = order.index(True) + 1
        nd = 1 / math.log2(rank + 1)
        f.box(ox + 180, 70, 230, 130, f"P@3 = {p:.2f}\nR@3 = 1.0\nMRR = {1 / rank:.2f}\nnDCG@3 = {nd:.2f}", "white", 15, align="start")
    f.text(500, 235, "Precision@k and Recall@k: identical. MRR and nDCG reward putting the evidence at the top.", 14, PURPLE, bold=True)
    return f.figure("Figure 6.2 — Rank-aware (MRR, nDCG, Recall@1) vs rank-unaware (Precision@k, Recall@k) metrics.")


# ====================================================================== chapter 7 — answer metrics
def fig_pass_rule() -> str:
    f = Fig(1000, 380)
    f.text(500, 22, "How one case is scored (ragops/metrics.py)", 16, NAVY, bold=True)
    s = f.box(390, 42, 220, 50, "JSON answer for one case", "navy", 15)
    e = f.box(40, 130, 220, 56, "request failed?\n(quota, timeout, bad JSON)", "grey", 13)
    t = f.box(390, 130, 220, 56, "What type of case?", "lnavy", 15, bold=True)
    f.arrow([(s["cx"], s["b"]), (s["cx"], t["t"] - 2)])
    f.arrow([(s["l"], s["cy"]), (e["cx"], s["cy"]), (e["cx"], e["t"] - 2)], MUTED, label="error", fs=12)
    f.box(40, 220, 220, 70, "FAIL — counts in\nerror rate (operational)", "bad", 13)
    f.arrow([(e["cx"], e["b"]), (e["cx"], 218)], RED)
    b1 = f.box(300, 240, 200, 120, "answerable = true\nAND every required\nfact present\n(correctness)", "lnavy", 13, title="Answerable")
    b2 = f.box(520, 240, 200, 120, "answerable = false\n(abstention\naccuracy)", "lpurple", 13, title="Unanswerable")
    b3 = f.box(740, 240, 240, 120, "answer corrects the premise\n(matches correction_facts),\nor declines without repeating\nthe misleading content",
               "lorange", 12, title="False premise")
    for b in (b1, b2, b3):
        f.arrow([(t["cx"], t["b"]), (t["cx"], 215), (b["cx"], 215), (b["cx"], b["t"] - 2)])
    f.text(500, 372, "Diagnostics on top (do not change pass/fail): legacy contamination, citation validity, judge scores.", 13, MUTED)
    return f.figure("Figure 7.1 — The per-case pass rule. Distractor (trap) cases are answerable cases, so they use the "
                    "correctness rule; they are also gate-critical.")


def fig_faithful_correct() -> str:
    f = Fig(1000, 360)
    f.text(500, 22, "Faithfulness and correctness are different questions", 16, NAVY, bold=True)
    f.text(330, 58, "correct (matches labels)", 14, GREEN, bold=True)
    f.text(720, 58, "wrong (for 2026)", 14, RED, bold=True)
    f.raw(f'<text x="40" y="150" font-size="14" fill="{NAVY}" font-weight="700" text-anchor="middle" font-family="Segoe UI" '
          f'transform="rotate(-90 40 150)">faithful to context</text>')
    f.raw(f'<text x="40" y="285" font-size="14" fill="{NAVY}" font-weight="700" text-anchor="middle" font-family="Segoe UI" '
          f'transform="rotate(-90 40 285)">not faithful</text>')
    f.box(140, 76, 380, 140, "B, X01: \"24 days … 2 days per month\"\nfrom HR-02 → the goal", "good", 14, title="✓ Faithful + correct")
    f.box(540, 76, 420, 140, "C, X01: \"Every employee gets 18 days\"\nonly APX-1 retrieved → judge says SUPPORTED,\nlabels say WRONG", "bad", 14,
          title="⚠ Faithful but wrong")
    f.box(140, 226, 380, 120, "right by luck / outside knowledge\n(the facts are not in the excerpts)", "grey", 14, title="Unfaithful but correct")
    f.box(540, 226, 420, 120, "classic hallucination:\ninvented facts", "bad", 14, title="Unfaithful + wrong")
    return f.figure("Figure 7.2 — \"Faithful\" means \"supported by what was retrieved\". If retrieval brought last year's policy, a perfectly "
                    "faithful answer is still wrong. Quotes are real answers from run files B and C.")


# ====================================================================== chapter 8 — experiment
def fig_configs() -> str:
    f = Fig(1000, 330)
    f.text(500, 22, "Three configurations, one dataset (D = B + STAIR-inspired ToC route)", 15, NAVY, bold=True)
    hdr = ["", "Retrieval", "Chunks", "top-k", "Prompt", "Context"]
    xs = [20, 150, 400, 530, 620, 850]
    ws = [120, 240, 120, 80, 220, 130]
    for x, w_, h_ in zip(xs, ws, hdr):
        if h_:
            f.text(x + w_ / 2, 58, h_, 14, NAVY, bold=True)
    rows = [("A · Baseline", "navy", ["TF-IDF", "800 / 0", "3", "v1 \"helpful &\nconfident\"", "IDs only"]),
            ("B · Improved", "orange", ["hybrid: BM25 +\nembeddings (RRF)", "400 / 80", "5", "v2 grounded,\nabstains, cites", "IDs + titles"]),
            ("C · Cost-cut", "purple", ["hybrid (as B)", "400 / 80", "1", "v3 one line", "IDs + titles"]),
            ("D · Hybrid+ToC", "lnavy", ["RRF of BM25 +\nembeddings + ToC route", "400 / 80", "5", "v2 (as B)", "IDs + titles"])]
    for i, (name, k, cells) in enumerate(rows):
        y = 74 + i * 62
        f.box(xs[0], y, ws[0], 54, name, k, 14, bold=True)
        for j, c in enumerate(cells):
            changed = (i == 2 and j in (2, 3)) or (i == 3 and j == 0)
            f.box(xs[j + 1], y, ws[j + 1], 54, c, "lorange" if changed else "white", 13)
    f.text(500, 322, "Orange cells = what C (and D) change relative to B. All configs use the same models and JSON output contract.", 13, MUTED)
    return f.figure("Figure 8.1 — Read from configs/baseline.yaml, improved.yaml, regression.yaml (and the D run file when present).")


def fig_investigate() -> str:
    f = Fig(1000, 470)
    f.text(500, 22, "Investigating a failed case: which layer broke?", 16, NAVY, bold=True)
    s = f.box(380, 42, 240, 50, "A case FAILED", "bad", 16, bold=True)
    q0 = f.box(380, 116, 240, 60, "errored? (quota,\ntimeout, bad JSON)", "grey", 14)
    op = f.box(40, 116, 260, 60, "OPERATIONAL — fix quota/\nretries; re-run (INCONCLUSIVE)", "lnavy", 13)
    q1 = f.box(380, 200, 240, 66, "Recall@k = 0?\n(evidence never retrieved)", "lorange", 14)
    rl = f.box(40, 200, 260, 66, "RETRIEVAL layer — chunking,\nstrategy, top-k, titles", "lorange", 13)
    q2 = f.box(380, 292, 240, 66, "evidence retrieved, but the\nanswer is wrong / old / unsafe", "lpurple", 13)
    gl = f.box(700, 292, 260, 66, "GENERATION layer — prompt\nrules, context format, model", "lpurple", 13)
    q3 = f.box(380, 384, 240, 66, "answer looks right when you\nread it?", "white", 14)
    ev = f.box(700, 384, 260, 66, "EVALUATOR problem — add a\nvariant / fix the label (C's F05)", "old", 13)
    f.varrow(s, q0)
    f.arrow([(q0["l"], q0["cy"]), (op["r"] + 2, op["cy"])], label="yes", fs=13)
    f.arrow([(q0["cx"], q0["b"]), (q1["cx"], q1["t"] - 2)], label="no", fs=13, label_dy=0)
    f.arrow([(q1["l"], q1["cy"]), (rl["r"] + 2, rl["cy"])], label="yes", fs=13)
    f.arrow([(q1["cx"], q1["b"]), (q2["cx"], q2["t"] - 2)], label="no", fs=13, label_dy=0)
    f.arrow([(q2["r"], q2["cy"]), (gl["l"] - 2, gl["cy"])], label="yes", fs=13)
    f.arrow([(q2["cx"], q2["b"]), (q3["cx"], q3["t"] - 2)], label="no", fs=13, label_dy=0)
    f.arrow([(q3["r"], q3["cy"]), (ev["l"] - 2, ev["cy"])], label="yes", fs=13)
    f.text(160, 330, "Real examples:\nA M04, M06 → retrieval\n(HR-01 never retrieved)\nC X04 → retrieval\n(only APX-4 retrieved)\nA F01 → retrieval + generation",
           13, TEXT, )
    return f.figure("Figure 8.2 — The run file records failure_layer for every failed case. Always read the failure before "
                    "changing anything: one of C's eight failures is the scorer's mistake, not the model's.")


# ====================================================================== chapter 9 — STAIR
def fig_stair_analogy() -> str:
    f = Fig(1000, 300)
    f.text(500, 22, "How do YOU find an answer in a 400-page textbook?", 17, NAVY, bold=True)
    a = f.box(20, 56, 300, 200, "Cut the book into equal\npieces, shuffle them, and\nsearch the pieces for\nmatching words or meaning.\n\n"
              "Loses \"which chapter is\nthis piece from?\"", "lnavy", 14, title="Fixed-length chunking")
    b = f.box(350, 56, 300, 200, "Open the Table of Contents,\npick the chapter, then the\nsection that should hold\nthe answer.\n\n"
              "Uses the book's own\nstructure.", "lorange", 14, title="What a human does")
    c = f.box(680, 56, 300, 200, "Train a model to read\nthe ToC + the question\nand WRITE the title of the\nright leaf section.\n\n"
              "= generative retrieval", "lpurple", 14, title="STAIR (IBM)")
    f.harrow(a, b, color=MUTED)
    f.harrow(b, c, color=MUTED)
    f.text(500, 285, "A Table of Contents (ToC) already encodes the document's hierarchy — fixed-length chunks throw it away.", 14, PURPLE, bold=True)
    return f.figure("Figure 9.1 — The idea behind STAIR (STructure Aware Information Retriever), arXiv:2609.03874.")


def fig_stair_pipeline() -> str:
    f = Fig(1000, 480)
    f.text(500, 22, "STAIR: training and inference (as described in the paper)", 17, NAVY, bold=True)
    f.rect(12, 40, 976, 250, "#FAFAFD", "#C9C9DD", 12, 1.2)
    f.text(28, 60, "TRAINING", 14, NAVY, anchor="start", bold=True)
    a = f.box(28, 76, 160, 110, "parsed with\nPyMuPDF", "white", 13, title="Textbook PDFs")
    b = f.box(214, 76, 170, 110, "ToC extracted and\nmapped to the text\nof each section", "lnavy", 13, title="ToC → sections")
    c = f.box(410, 76, 180, 110, "Mixtral-8x7B writes\nsynthetic questions\nfor each paragraph", "lorange", 13, title="Synthetic questions")
    d = f.box(616, 76, 352, 110, "Mistral-Instruct-v0.2 + LoRA (r = 16, α = 32)\ninput: fixed prompt + question + COMPLETE ToC\n"
              "target: title of the correct LEAF section", "purple", 13, title="Fine-tune")
    for p, q in ((a, b), (b, c), (c, d)):
        f.harrow(p, q)
    f.text(500, 220, "LoRA (Low-Rank Adaptation) trains small add-on matrices instead of all model weights — cheap fine-tuning.", 13, TEXT)
    f.text(500, 252, "The model learns: \"for questions like THIS, the answer lives under THAT leaf of the ToC\".", 13, PURPLE, bold=True)
    f.rect(12, 304, 976, 160, "#FFFDFB", "#F3C6A8", 12, 1.2)
    f.text(28, 324, "INFERENCE", 14, ORANGE, anchor="start", bold=True)
    q = f.box(28, 340, 200, 100, "user question\n+ the book's ToC", "lpurple", 13, title="Input")
    m = f.box(270, 340, 220, 100, "fine-tuned model\ngenerates a leaf title", "purple", 13, title="Generate")
    cd = f.box(532, 340, 220, 100, "output restricted to\nVALID ToC leaf titles\n→ almost no invalid IDs", "lorange", 13, title="Constrained decoding")
    o = f.box(794, 340, 176, 100, "the predicted leaf\nsection(s)", "good", 13, title="Retrieved section")
    for p, q2 in ((q, m), (m, cd), (cd, o)):
        f.harrow(p, q2)
    return f.figure("Figure 9.2 — The model generates a document identifier (a leaf title) instead of searching a vector index. "
                    "Facts from Kumar et al., arXiv:2609.03874 (CC BY 4.0).", "big")


def fig_toc_tree(toc: dict, route: list[str] | None = None, route_label: str = "", titles: dict | None = None, caption: str = "") -> str:
    """toc = parsed data/handbook/toc.yaml; route = ordered leaf IDs to highlight (rank 1 first)."""
    leaves = [(ch, lf) for ch in toc["chapters"] for lf in ch["leaves"]]
    row = 27
    h = 70 + row * len(leaves) + 20
    f = Fig(1000, h)
    f.text(500, 22, route_label or "Our 2-level ToC (data/handbook/toc.yaml)", 15, NAVY, bold=True)
    route = route or []
    root = f.box(10, h / 2 - 34, 150, 68, "Handbook\n2026", "navy", 15, bold=True)
    y = 50
    ch_x, leaf_x = 230, 560
    for ch in toc["chapters"]:
        n = len(ch["leaves"])
        cy = y + row * n / 2
        sup = ch.get("superseded")
        on_route = any(lf["id"] in route[:1] for lf in ch["leaves"])
        cb = f.box(ch_x, cy - 11, 270, 22, f'{ch["id"]} · {ch["title"]}', "old" if sup else ("orange" if on_route else "lnavy"), 13,
                   bold=on_route)
        f.arrow([(root["r"], root["cy"]), (ch_x - 30, root["cy"]), (ch_x - 30, cy), (ch_x - 2, cy)],
                ORANGE if on_route else "#B8B8CC", sw=2.6 if on_route else 1.2, head=False)
        for i, lf in enumerate(ch["leaves"]):
            ly = y + row * i + row / 2
            rk = route.index(lf["id"]) + 1 if lf["id"] in route else None
            kind = "orange" if rk == 1 else ("lorange" if rk else ("old" if sup else "white"))
            title = (titles or {}).get(lf["id"], lf.get("title", ""))
            nq = len(lf.get("synthetic_questions", []))
            f.box(leaf_x, ly - 11, 330, 23, f'{lf["id"]}  ' + re.sub(r"^Appendix A\d — 2025 Policy \(Superseded\): ", "2025 (superseded): ", re.sub(r"^Appendix — ", "", title)), kind, 12, bold=bool(rk))
            f.text(leaf_x + 342, ly + 1, (f"route #{rk}" if rk else f"{nq} synth. q."), 12, ORANGE if rk else MUTED, anchor="start",
                   bold=bool(rk))
            f.arrow([(cb["r"], cy), (leaf_x - 20, cy), (leaf_x - 20, ly), (leaf_x - 2, ly)],
                    ORANGE if rk == 1 else "#C9C9DD", sw=2.6 if rk == 1 else 1.1, head=False)
        y += row * n
    return f.figure(caption or ("Figure 9.3 — The ToC tree the router walks: chapter → leaf (a leaf is a real handbook section ID). "
                    "Amber = the chapter marked superseded: true." + (" Orange = the router's top-ranked leaves for this question." if route else "")),
                    "big")


def fig_hybrid_toc() -> str:
    f = Fig(1000, 430)
    f.text(500, 22, "Our STAIR-inspired hybrid (strategy hybrid_toc → config D)", 17, NAVY, bold=True)
    q = f.box(20, 170, 150, 80, "employee\nquestion", "lpurple", 14, title="Question")
    r1 = f.box(230, 52, 250, 90, "exact words over 400/80 chunks", "lnavy", 13, title="① BM25")
    r2 = f.box(230, 166, 250, 90, "gemini-embedding-001, cosine", "lpurple", 13, title="② Embeddings")
    r3 = f.box(230, 280, 250, 120, "match question to chapter path\n+ leaf title + synthetic questions\nonly real section IDs (0 invalid)\n"
               "superseded chapter ranked last", "lorange", 12, title="③ ToC router (zero-shot)")
    for r in (r1, r2, r3):
        f.arrow([(q["r"], q["cy"]), (205, q["cy"]), (205, r["cy"]), (r["l"] - 2, r["cy"])])
    fu = f.box(540, 150, 160, 120, "Σ 1/(60 + rank)\nover the THREE\nranked lists", "orange", 13, title="RRF")
    for r in (r1, r2, r3):
        f.arrow([(r["r"], r["cy"]), (515, r["cy"]), (515, fu["cy"]), (fu["l"] - 2, fu["cy"])], ORANGE)
    p = f.box(740, 150, 110, 120, "top-5\n+ prompt v2\n(titled)", "lnavy", 13, title="Prompt")
    g = f.box(880, 150, 100, 120, "Gemini\n3.5 flash-\nlite", "navy", 13, title="LLM")
    f.harrow(fu, p)
    f.harrow(p, g)
    f.text(760, 330, "Identical to B except the retrieval step.\nIf D ≠ B, the ToC route caused it.", 14, PURPLE, bold=True)
    return f.figure("Figure 9.4 — Strategy \"toc\" = the router alone; \"hybrid_toc\" = RRF over BM25, embeddings and the ToC route. "
                    "This is STAIR-INSPIRED: no fine-tuning, no generated text — not the STAIR model.")


STAIR_RESULTS = {  # verified, arXiv:2609.03874, average over the 6 domains
    "STAIR": (82.6, 90.8, 87.5), "DSI": (76.9, 85.3, 81.9), "DPR (NV-Embed-v2)": (68.7, 85.4, 78.6),
    "BM25": (59.5, 77.6, 70.1), "Claude Haiku 4.5 zero-shot": (45.6, 64.1, 56.4), "Mistral zero-shot": (13.8, 16.4, 15.4)}


def fig_stair_results() -> str:
    cats = list(STAIR_RESULTS)
    return bar_chart(["STAIR", "DSI", "DPR", "BM25", "Haiku 4.5\nzero-shot", "Mistral\nzero-shot"],
                     [("R@1", [STAIR_RESULTS[c][0] for c in cats], NAVY), ("R@3", [STAIR_RESULTS[c][1] for c in cats], ORANGE),
                      ("nDCG@3", [STAIR_RESULTS[c][2] for c in cats], PURPLE)], h=400,
                     caption="Figure 9.5 — SearchTome results reported in the STAIR paper (average over 6 domains, %). "
                             "Note: zero-shot LLMs given the ToC score BELOW BM25; fine-tuning is what makes STAIR work.")


# ====================================================================== chapter 10 — LLMOps
def fig_llmops_loop() -> str:
    f = Fig(1000, 470)
    f.text(90, 30, "The LLMOps loop", 18, NAVY, bold=True)
    cx, cy, R = 500, 262, 165
    steps = [("Version", "prompt hash, config,\nmodel IDs, dataset", "navy"), ("Evaluate", "28 labelled cases", "orange"),
             ("Track", "run JSON + MLflow", "purple"), ("Gate", "PASS / FAIL /\nINCONCLUSIVE", "navy"),
             ("Deploy", "release the\ncandidate", "orange"), ("Trace & monitor", "one trace per request;\ntrends over time", "purple"),
             ("New test cases", "production failures\n→ dataset", "lorange")]
    n = len(steps)
    pos = []
    for i in range(n):
        a = -math.pi / 2 + 2 * math.pi * i / n
        pos.append((cx + R * 1.55 * math.cos(a), cy + R * math.sin(a) * 1.05))
    f.raw(f'<ellipse cx="{cx}" cy="{cy}" rx="{R * 1.55}" ry="{R * 1.05}" fill="none" stroke="#D5D5E6" stroke-width="10"/>')
    for i, ((x, y), (t, s, k)) in enumerate(zip(pos, steps)):
        f.box(x - 95, y - 38, 190, 76, s, k, 12, title=t, title_fs=15)
    for i in range(n):
        a = -math.pi / 2 + 2 * math.pi * (i + 0.5) / n
        x, y = cx + R * 1.55 * math.cos(a), cy + R * 1.05 * math.sin(a)
        ang = math.degrees(a) + 90
        f.raw(f'<path d="M -9 -7 L 9 0 L -9 7 z" fill="{ORANGE}" transform="translate({x:.1f} {y:.1f}) rotate({ang:.1f})"/>')
    f.text(cx, cy - 10, "every change goes\naround the loop", 15, NAVY, bold=True)
    f.text(cx, cy + 34, "(prompt, model, chunking, top-k…)", 13, MUTED)
    return f.figure("Figure 10.1 — LLMOps = the operating loop around an LLM application. Production failures become new "
                    "labelled cases, which bumps the dataset version.", "big")


def fig_fingerprint(fp: dict) -> str:
    f = Fig(1000, 250)
    f.text(500, 22, "The versioning fingerprint recorded in every run file (values from the approved B run)", 15, NAVY, bold=True)
    items = [("Prompt", f'{fp["prompt_version"]} · hash {fp["prompt_hash"]}', "lnavy"),
             ("Config", f'{fp["config"]} · {fp["strategy"]} · {fp["chunks"]} · k={fp["k"]}', "lorange"),
             ("Models", f'{fp["gen"]}\njudge {fp["judge"]}\n{fp["emb"]}', "lpurple"),
             ("Dataset", f'{fp["dataset"]}\n({fp["cases"]} cases)', "grey")]
    for i, (t, s, k) in enumerate(items):
        f.box(20 + i * 245, 50, 225, 120, s, k, 13, title=t)
    f.text(500, 205, "Same fingerprint → results are comparable.  Different dataset version → the gate refuses to compare.", 14, PURPLE, bold=True)
    f.text(500, 232, "A hash is a short fingerprint of a file's exact text: change one character, the hash changes.", 13, TEXT)
    return f.figure("Figure 10.2 — Fields: config.prompt_hash, config.*, models.*, dataset.version in runs/demo/B-improved.json.")


def fig_trace() -> str:
    f = Fig(1000, 330)
    f.text(500, 22, "Anatomy of one trace (one request = one trace; spans nested inside)", 16, NAVY, bold=True)
    f.box(20, 50, 960, 50, "rag_answer (CHAIN) — question, config, prompt_version, prompt_hash, total_latency_ms, trace_id", "navy", 14)
    f.box(60, 112, 380, 80, "query, strategy, top_k →\nretrieved chunks (IDs, titles, scores, text)\nretrieval_latency_ms", "lorange", 13,
          title="retrieve (RETRIEVER)")
    f.box(470, 112, 470, 80, "system + user message, model →\nraw text, input/output tokens, latency, source (live/cache)", "lpurple", 13,
          title="generate (LLM)")
    f.box(60, 204, 880, 46, "parsed output: answerable · answer · citations · parse_ok · error {stage, kind}", "grey", 13)
    f.rect(40, 104, 920, 156, "none", NAVY, 10, 1.2, dash=True)
    f.text(500, 285, "Stored in runs/traces/requests.jsonl (one JSON line per request) and, when enabled, in MLflow tracing.", 14, TEXT)
    f.text(500, 312, "Use it to answer: \"What did the bot see and say for THIS employee's question?\"", 14, PURPLE, bold=True)
    return f.figure("Figure 10.3 — Field names from ragops/pipeline.py and ragops/traces.py. Traces contain user questions: "
                    "with real HR data they need access control, retention limits and PII redaction.")


def fig_monitoring() -> str:
    f = Fig(1000, 210)
    f.text(500, 22, "Five things to monitor in production", 16, NAVY, bold=True)
    pills = [("Reliability", "error rate, timeouts,\n429 quota errors", "navy"), ("Performance", "latency p50 / p95", "lnavy"),
             ("Cost", "tokens × price,\nper request & per day", "orange"), ("Quality", "abstention rate, thumbs-\ndown, sampled review", "lpurple"),
             ("Safety", "PII in traces, outdated\nor harmful answers", "purple")]
    for i, (t, s, k) in enumerate(pills):
        f.box(15 + i * 197, 50, 182, 130, s, k, 13, title=t)
    return f.figure("Figure 10.4 — Evaluation decides before release; monitoring watches trends after release.")


# ====================================================================== chapter 11 — gate & CI
def fig_gate_tree() -> str:
    f = Fig(1000, 480)
    f.text(500, 22, "Release gate decision (ragops/gate.py + configs/gate.yaml)", 16, NAVY, bold=True)
    s = f.box(360, 42, 280, 50, "candidate run vs approved reference", "navy", 14)
    v = f.box(330, 116, 340, 74, "Is the evidence valid?\nsame dataset version · error rate ≤ 25%\n· required metrics present", "lnavy", 13)
    inc = f.box(730, 116, 250, 74, "INCONCLUSIVE · exit 2\n(e.g. C's quota run:\n21/28 errored = 75%)", "old", 13)
    r = f.box(250, 214, 500, 130, "abstention accuracy ≥ 90%\nevery gate-critical (trap) case passes\ncorrectness drop ≤ 5 pp vs reference\n"
              "Recall@k drop ≤ 5 pp vs reference\nerror rate ≤ 5%", "white", 14, title="Evaluate every rule")
    fail = f.box(40, 380, 300, 74, "any rule FAILED\n→ FAIL · exit 1", "bad", 15, bold=True)
    pas = f.box(660, 380, 300, 74, "all rules passed\n→ PASS · exit 0", "good", 15, bold=True)
    f.varrow(s, v)
    f.arrow([(v["r"], v["cy"]), (inc["l"] - 2, inc["cy"])], AMBER, label="no", fs=13)
    f.arrow([(v["cx"], v["b"]), (r["cx"], r["t"] - 2)], label="yes", fs=13, label_dy=0)
    f.arrow([(r["l"] + 80, r["b"]), (fail["cx"], fail["t"] - 2)], RED)
    f.arrow([(r["r"] - 80, r["b"]), (pas["cx"], pas["t"] - 2)], GREEN)
    f.text(500, 420, "Hard failures are always reported,\neven if other rules could not be judged.\nThe judge score is never used.", 13, MUTED)
    return f.figure("Figure 11.1 — Thresholds are the real values in configs/gate.yaml. Both FAIL and INCONCLUSIVE are non-zero exit "
                    "codes, so CI goes red: \"we could not measure\" never silently becomes \"it's fine\".", "big")


def fig_ci_flow() -> str:
    f = Fig(1000, 300)
    f.text(500, 22, "GitHub Actions: .github/workflows/release-gate.yml", 16, NAVY, bold=True)
    a = f.box(20, 60, 170, 100, "teammate pushes\nbranch / opens PR #1\n\"Reduce LLM spend\"", "lpurple", 13, title="Trigger")
    b = f.box(225, 60, 200, 100, "pytest — dataset\nintegrity, metrics,\ngate logic", "lnavy", 13, title="Job 1: unit tests")
    c = f.box(460, 60, 230, 100, "python -m ragops.gate\n--reference runs/reference.json\n--candidate release/candidate.json", "lorange", 12,
              title="Job 2: release gate")
    d = f.box(725, 50, 255, 52, "exit 0 → green ✓ (main: B)", "good", 14)
    e = f.box(725, 118, 255, 52, "exit 1 / 2 → red ✗ (PR #1: C)", "bad", 14)
    f.harrow(a, b)
    f.arrow([(b["r"], b["cy"]), (c["l"] - 2, c["cy"])], label="needs", fs=12)
    f.arrow([(c["r"], c["cy"]), (d["l"] - 2, d["cy"])], GREEN)
    f.arrow([(c["r"], c["cy"]), (e["l"] - 2, e["cy"])], RED)
    f.box(20, 196, 960, 84, "No Gemini API key in GitHub. CI re-checks COMMITTED run files that were produced by real Gemini runs locally:\n"
          "the local run produced the EVIDENCE, CI verifies the DECISION. Free, fast, no secret to leak. gate-decision.json is uploaded as an artifact.",
          "grey", 13)
    return f.figure("Figure 11.2 — On PR #1 the unit tests pass (the code is fine) but the release gate fails (the behaviour got worse).")


def fig_tools() -> str:
    f = Fig(1000, 360)
    f.text(500, 22, "Where common tools fit on the loop (what RAGOps Lab uses instead in orange)", 15, NAVY, bold=True)
    cols = [("Evaluate", ["Ragas (RAG metrics)", "DeepEval (pytest-style)", "OpenAI Evals"], "ragops/metrics.py\n+ judge.py"),
            ("Track", ["MLflow", "Weights & Biases"], "run JSON +\nMLflow (local)"),
            ("Trace", ["LangSmith", "Langfuse", "Arize Phoenix"], "requests.jsonl\n+ MLflow traces"),
            ("Gate / CI", ["(your own rules)", "GitHub Actions"], "ragops/gate.py\n+ Actions")]
    for i, (t, tools, ours) in enumerate(cols):
        x = 20 + i * 245
        f.box(x, 46, 225, 44, t, "navy", 16, bold=True)
        for j, tl in enumerate(tools):
            f.box(x, 100 + j * 50, 225, 42, tl, "lnavy", 14)
        f.box(x, 270, 225, 70, ours, "orange", 14, bold=True)
    return f.figure("Figure 12.1 — Many tools cover several boxes (e.g. Langfuse and LangSmith also run evaluations; MLflow also traces).")


def fig_session_map() -> str:
    f = Fig(1000, 310)
    f.text(500, 22, "The session in one picture: a wrong answer → measure → fix → gate → CI", 17, NAVY, bold=True)
    steps = [("1 · Cold open", "Bot A explains\nthe 2025 LE-9\nencashment form", "bad"),
             ("2 · Measure", "28 labelled\ncases, scored\nthe same way", "lpurple"),
             ("3 · Find why", "retrieval or\ngeneration?\nread failures", "lnavy"),
             ("4 · Fix = B", "hybrid search\n+ titles + rules\n→ 28 / 28", "good"),
             ("5 · Gate", "cheap C looks\nOK on average;\ngate says FAIL", "lorange"),
             ("6 · CI", "every PR re-runs\nthe gate;\nPR #1 turns red", "lnavy")]
    boxes = []
    for i, (t, lab, kind) in enumerate(steps):
        boxes.append(f.box(12 + i * 165, 50, 145, 130, lab, kind, 14, title=t, title_fs=15))
    for a, b in zip(boxes, boxes[1:]):
        f.harrow(a, b)
    r = f.box(260, 225, 480, 72, "D = B + a Table-of-Contents router (IBM STAIR idea)\nbetter ranking; gate FAIL because of one scorer mistake (M03)",
              "lpurple", 14, title="Research corner · STAIR", title_fs=15, dash=True)
    f.arrow([(boxes[3]["cx"], boxes[3]["b"]), (boxes[3]["cx"], r["t"] - 2)], color=PURPLE, dash=True)
    return f.figure("The 90-minute story. Everything after the cold open turns \"it looks fine\" into a measured, repeatable decision.")


FIGS = {
    "session_map": fig_session_map,
    "prompt_anatomy": fig_prompt_anatomy, "tokens": fig_tokens, "temperature": fig_temperature, "context_window": fig_context_window,
    "rag_architecture": fig_rag_architecture, "chunking": fig_chunking, "vectors": fig_vectors,
    "lexical_semantic": fig_lexical_semantic, "bm25_saturation": fig_bm25_saturation, "rrf": fig_rrf,
    "trap": fig_trap, "eval_loop": fig_eval_loop, "levels_methods": fig_levels_methods, "case_card": fig_case_card,
    "ranking_metrics": fig_ranking_metrics, "rank_aware": fig_rank_aware, "pass_rule": fig_pass_rule,
    "faithful_correct": fig_faithful_correct, "configs": fig_configs, "investigate": fig_investigate,
    "stair_analogy": fig_stair_analogy, "stair_pipeline": fig_stair_pipeline, "hybrid_toc": fig_hybrid_toc,
    "stair_results": fig_stair_results, "llmops_loop": fig_llmops_loop, "trace": fig_trace, "monitoring": fig_monitoring,
    "gate_tree": fig_gate_tree, "ci_flow": fig_ci_flow, "tools": fig_tools,
}


if __name__ == "__main__":  # quick preview: python presentation/diagrams.py > preview.html
    body = "".join(fn() for fn in FIGS.values())
    print(f"<html><body style='width:182mm;font-family:Segoe UI'>{body}</body></html>")
