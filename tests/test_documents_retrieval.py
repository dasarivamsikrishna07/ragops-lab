import pytest

from ragops.config import MANUAL_PATH
from ragops.documents import chunk_sections, load_document, load_pdf, parse_sections
from ragops.retrieval import BM25Retriever, HybridRetriever, TfidfRetriever, build_retriever, tokenize

from .conftest import FakeEmbedder

DOC = """# Title
## [S-1] Alpha
Alpha section talks about oxygen tanks and valves.
## [S-2] Beta
Beta section covers docking ports, the hold point and approach speed.
"""


def test_parse_sections_uses_stable_ids():
    secs = parse_sections(DOC)
    assert [s.section_id for s in secs] == ["S-1", "S-2"]
    assert secs[1].title == "Beta"
    assert "docking" in secs[1].text


def test_duplicate_section_ids_rejected():
    with pytest.raises(ValueError, match="Duplicate"):
        parse_sections("## [S-1] A\nx\n## [S-1] B\ny")


def test_unsectioned_text_becomes_one_section():
    secs = parse_sections("just some text", default_id="NOTES")
    assert len(secs) == 1 and secs[0].section_id == "NOTES"


def test_manual_loads_with_sixteen_sections():
    secs = load_document(MANUAL_PATH)
    ids = [s.section_id for s in secs]
    assert len(ids) == 16 and ids[0] == "ORB-01" and ids[-1] == "APX-5"
    # The ORBIT-6 appendix bodies must not name ORBIT-6 — only their titles do (that is the trap).
    for s in secs:
        if s.section_id.startswith("APX") and s.section_id != "APX-0":
            assert "ORBIT-6" in s.title and "ORBIT-6" not in s.text


def test_load_txt_file(tmp_path):
    p = tmp_path / "notes.txt"
    p.write_text(DOC, encoding="utf-8")
    assert [s.section_id for s in load_document(p)] == ["S-1", "S-2"]


def test_unsupported_extension(tmp_path):
    p = tmp_path / "x.docx"
    p.write_bytes(b"x")
    with pytest.raises(ValueError, match="Unsupported"):
        load_document(p)


def _minimal_pdf(text: str) -> bytes:
    """Hand-built single-page PDF with one text line (no extra dependencies)."""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for i, o in enumerate(objs, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % off for off in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objs) + 1, xref)
    return out


def test_load_pdf_one_section_per_page(tmp_path):
    p = tmp_path / "doc.pdf"
    p.write_bytes(_minimal_pdf("Docking hold point is 200 m"))
    secs = load_document(p)
    assert len(secs) == 1 and "200 m" in secs[0].text and secs[0].section_id == "PDF-P1"
    assert load_pdf(p.read_bytes(), name="UP")[0].section_id == "UP-P1"


@pytest.mark.parametrize("size,overlap", [(800, 0), (400, 80), (120, 30)])
def test_chunks_never_cross_sections_and_cover_text(size, overlap):
    secs = load_document(MANUAL_PATH)
    chunks = chunk_sections(secs, size, overlap)
    by_sec = {s.section_id: s for s in secs}
    for c in chunks:
        assert len(c.text) <= size
        assert c.text in by_sec[c.section_id].text  # chunk text is inside its own section
    # every section produced at least one chunk, ids unique
    assert {c.section_id for c in chunks} == set(by_sec)
    assert len({c.chunk_id for c in chunks}) == len(chunks)


def test_overlap_repeats_text_between_neighbouring_chunks():
    secs = parse_sections("## [S-1] A\n" + " ".join(f"word{i}" for i in range(200)))
    chunks = chunk_sections(secs, 200, 60)
    assert len(chunks) > 2
    a, b = chunks[0].text, chunks[1].text
    assert a.split()[-1] in b  # tail of chunk 1 appears in chunk 2


def test_chunk_parameter_validation():
    secs = parse_sections(DOC)
    with pytest.raises(ValueError):
        chunk_sections(secs, 100, 100)
    with pytest.raises(ValueError):
        chunk_sections(secs, 0, 0)


def test_tokenize_keeps_codes_and_decimals():
    toks = tokenize("Error E-212 at 21.3 kPa on panel LS-4")
    assert "e-212" in toks and "21.3" in toks and "ls-4" in toks


def _manual_chunks(size=400, overlap=80):
    return chunk_sections(load_document(MANUAL_PATH), size, overlap)


def test_tfidf_and_bm25_find_relevant_section():
    chunks = _manual_chunks()
    for retriever in (TfidfRetriever(chunks), BM25Retriever(chunks)):
        hits = retriever.retrieve("What percentage of wastewater does the Water Recovery System recycle?", 3)
        assert hits[0].chunk.section_id == "ORB-01"
        assert [h.rank for h in hits] == [1, 2, 3]


def test_lexical_retrieval_is_lured_by_orbit6_distractor():
    """Documents WHY the distractor traps exist: lexical scores favour the legacy appendix."""
    hits = TfidfRetriever(_manual_chunks(800, 0)).retrieve("What is ORBIT-7's emergency battery reserve threshold?", 3)
    assert hits[0].chunk.section_id == "APX-1"
    assert "ORB-03" in [h.chunk.section_id for h in hits]


def test_hybrid_retriever_fuses_ranks():
    chunks = _manual_chunks()
    hyb = HybridRetriever(chunks, FakeEmbedder())
    hits = hyb.retrieve("ammonia detected masks Hub", 5)
    assert len(hits) == 5
    assert {"bm25_rank", "embedding_rank"} <= set(hits[0].components)
    assert hits[0].score >= hits[-1].score
    assert "ORB-07" in [h.chunk.section_id for h in hits]


def test_build_retriever_requires_embedder_for_hybrid():
    with pytest.raises(ValueError):
        build_retriever("hybrid", _manual_chunks(), None)
    with pytest.raises(ValueError):
        build_retriever("nope", _manual_chunks(), None)
