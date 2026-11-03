"""Build docs/pdf/06_Demo_Guide.pdf from docs/DEMO_GUIDE.md and the app screenshots in docs/img/demo/.

    .venv\\Scripts\\python presentation\\build_demo_guide.py        (set DOCS_OUT to build elsewhere)

[[SHOT:file|caption]] placeholders become embedded screenshots with captions.
"""
from __future__ import annotations

import base64
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_docs import CSS, DOCS, HTML_DIR, IMG, NODE_SCRIPT, OUT, ROOT, STUDY_CSS, cover, md, page  # noqa: E402

DEMO_CSS = """
figure.shotfig { margin: 2.5mm 0 4mm; break-inside: avoid; page-break-inside: avoid; }
figure.shotfig img { width: 100%; border: 1px solid #c9c9dc; border-radius: 5px; display: block; }
figure.shotfig figcaption { font-size: 8.6pt; color: #44445a; margin-top: 1.5mm; line-height: 1.35; }
h2 { break-before: page; page-break-before: always; margin-top: 0; }
h2:first-of-type { break-before: auto; page-break-before: auto; }
td { vertical-align: top; }
p strong:first-child { color: #2A2A86; }
"""


def shot(m: re.Match) -> str:
    name, caption = m.group(1), m.group(2)
    data = base64.b64encode((IMG / "demo" / f"{name}.png").read_bytes()).decode()
    return (f'\n<figure class="shotfig"><img src="data:image/png;base64,{data}">'
            f'<figcaption>{caption}</figcaption></figure>\n')


def main() -> int:
    text = (DOCS / "DEMO_GUIDE.md").read_text(encoding="utf-8")
    text = re.sub(r"\[\[SHOT:([^|\]]+)\|([^\]]+)\]\]", shot, text)
    body = cover("Live Demo Guide", "RAGOps Lab — what to click, what to say, what they will see",
                 "For the presenter · 3 November 2026 · app at http://127.0.0.1:8001 (Cached mode)") + md(text, first_h1=True)
    HTML_DIR.mkdir(parents=True, exist_ok=True)
    h = HTML_DIR / "06_Demo_Guide.html"
    h.write_text(page("Live Demo Guide", body, CSS + STUDY_CSS + DEMO_CSS), encoding="utf-8")
    pdf = OUT / "06_Demo_Guide.pdf"
    subprocess.run(["node", str(NODE_SCRIPT), str(h), str(pdf), "Evaluation & LLMOps — Live Demo Guide"],
                   check=True, cwd=str(ROOT / "slides"))
    print(pdf)
    return 0


if __name__ == "__main__":
    sys.exit(main())
