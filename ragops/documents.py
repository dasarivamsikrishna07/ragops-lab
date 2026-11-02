"""Document loading and chunking.

Sections carry STABLE IDs (e.g. "ORB-03"). Chunks are numbered per configuration and
change whenever chunk_size / chunk_overlap change — so evaluation labels always refer to
section IDs, never to chunk IDs.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

SECTION_HEADING = re.compile(r"^##\s*\[(?P<id>[A-Z0-9-]+)\]\s*(?P<title>.+?)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class Section:
    section_id: str
    title: str
    text: str


@dataclass(frozen=True)
class Chunk:
    chunk_id: str          # e.g. "ORB-03#1" — only stable for a given chunking config
    section_id: str        # stable ground-truth key
    section_title: str
    text: str
    start: int             # character offset inside the section body
    end: int


def parse_sections(text: str, default_id: str = "DOC") -> list[Section]:
    """Split a document on '## [ID] Title' headings.

    Documents without such headings (e.g. an uploaded PDF) become a single section,
    or one section per page when page markers are present.
    """
    matches = list(SECTION_HEADING.finditer(text))
    if not matches:
        body = text.strip()
        return [Section(default_id, default_id, body)] if body else []
    sections = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[m.end():end].strip()
        sections.append(Section(m.group("id"), m.group("title").strip(), body))
    ids = [s.section_id for s in sections]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise ValueError(f"Duplicate section IDs in document: {sorted(dupes)}")
    return sections


def load_document(path: Path | str) -> list[Section]:
    """Load .md/.txt (section headings honoured) or .pdf (one section per page)."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in {".md", ".txt"}:
        return parse_sections(path.read_text(encoding="utf-8"), default_id=path.stem.upper())
    if suffix == ".pdf":
        return load_pdf(path)
    raise ValueError(f"Unsupported document type: {suffix} (supported: .md, .txt, .pdf)")


def load_pdf(path: Path | str | bytes, name: str = "PDF") -> list[Section]:
    from io import BytesIO

    from pypdf import PdfReader

    reader = PdfReader(BytesIO(path) if isinstance(path, bytes) else str(path))
    full = "\n".join((page.extract_text() or "") for page in reader.pages)
    # If the PDF was produced from a sectioned manual, keep its stable IDs.
    if SECTION_HEADING.search(full):
        return parse_sections(full)
    sections = []
    for i, page in enumerate(reader.pages, start=1):
        body = (page.extract_text() or "").strip()
        if body:
            sections.append(Section(f"{name}-P{i}", f"{name} page {i}", body))
    return sections


def chunk_sections(sections: list[Section], chunk_size: int, chunk_overlap: int) -> list[Chunk]:
    """Character-window chunking that never crosses a section boundary.

    Windows are snapped back to the nearest whitespace so words are not cut in half.
    Not crossing sections keeps every chunk attributable to exactly one stable section ID.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if not 0 <= chunk_overlap < chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and < chunk_size")
    chunks: list[Chunk] = []
    for sec in sections:
        text = sec.text
        start, n = 0, 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            if end < len(text):
                ws = text.rfind(" ", start + chunk_size // 2, end)
                nl = text.rfind("\n", start + chunk_size // 2, end)
                cut = max(ws, nl)
                if cut > start:
                    end = cut
            piece = text[start:end].strip()
            if piece:
                n += 1
                chunks.append(Chunk(f"{sec.section_id}#{n}", sec.section_id, sec.title, piece, start, end))
            if end >= len(text):
                break
            next_start = end - chunk_overlap
            if chunk_overlap:
                # snap the overlap start forward to a word boundary
                sp = text.find(" ", next_start, end)
                next_start = sp + 1 if sp != -1 else next_start
            start = max(next_start, start + 1)
    return chunks
