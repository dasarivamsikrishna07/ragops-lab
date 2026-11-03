"""Render every page of every deliverable PDF and flag problems.

    .venv\\Scripts\\python scripts\\check_pdfs.py [outDir]

For each PDF: page count, pages whose text contains error markers (e.g. Slidev's
"An error occurred on this slide"), near-blank pages, and a PNG of every page in outDir
for visual review. Exit code 1 if any problem is found.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pypdfium2 as pdfium

ROOT = Path(__file__).resolve().parent.parent
DOC_DIR = Path(os.environ.get("DOCS_OUT", ROOT / "docs" / "pdf"))
# Deliverables that must exist (the study guide's "results pending" box also trips the 'pending' marker below,
# so a guide built before runs/retrieval/benchmark.json or the D run existed is reported as a problem).
EXPECTED = ["00_Quick_Guide.pdf", "00_Study_Guide.pdf", "01_Presenter_Handbook.pdf", "02_Concepts_and_Metrics_Guide.pdf", "03_QA_Bank.pdf",
            "04_Cheat_Sheet.pdf", "05_Project_Guide.pdf"]
PDFS = sorted(DOC_DIR.glob("*.pdf")) + [ROOT / "slides" / "RAGOps_Lab.pdf"]
# CHECK_ONLY=00_Study_Guide.pdf (comma-separated) restricts the check to some files, e.g. when DOCS_OUT is a temp build dir
ONLY = {x.strip() for x in os.environ.get("CHECK_ONLY", "").split(",") if x.strip()}
ERROR_MARKERS = ["An error occurred", "Check the terminal", "Error:", "Traceback", "undefined", "NaN", "pending"]


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "presentation" / "build" / "pdf_pages"
    out.mkdir(parents=True, exist_ok=True)
    problems = []
    pdfs = [p for p in PDFS if not ONLY or p.name in ONLY]
    for name in EXPECTED:
        if (not ONLY or name in ONLY) and not (DOC_DIR / name).exists():
            problems.append(f"{name}: missing in {DOC_DIR}")
    for pdf_path in pdfs:
        if not pdf_path.exists():
            problems.append(f"{pdf_path.name}: missing")
            continue
        pdf = pdfium.PdfDocument(str(pdf_path))
        n = len(pdf)
        for i in range(n):
            page = pdf[i]
            text = page.get_textpage().get_text_range()
            for m in ERROR_MARKERS:
                if m in text:
                    problems.append(f"{pdf_path.name} p{i + 1}: contains '{m}'")
            img = page.render(scale=1.3).to_pil()
            # near-blank check: fraction of pixels that differ from the corner colour
            small = img.convert("L").resize((80, 60))
            px = list(small.getdata())
            bg = px[0]
            ink = sum(1 for p in px if abs(p - bg) > 25) / len(px)
            if ink < 0.01:
                problems.append(f"{pdf_path.name} p{i + 1}: looks blank ({ink:.3%} ink)")
            img.save(out / f"{pdf_path.stem}_p{i + 1:02d}.png")
        print(f"{pdf_path.name:38} {n:3} pages")
    if problems:
        print("PROBLEMS:")
        for p in problems:
            print("  -", p)
        return 1
    print("No problems found.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
