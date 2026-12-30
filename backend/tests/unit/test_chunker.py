"""Unit tests for parent-child chunker offset integrity."""

from app.ingestion.chunker import chunk_sections
from app.ingestion.parser import ParsedSection


def test_chunk_offsets_match_parent_text() -> None:
    body = " ".join([f"token{i}" for i in range(400)])
    sections = [ParsedSection(text=body, page_number=2, section_title="Intro")]
    parents = chunk_sections(sections, parent_chars=1000, child_chars=200, child_overlap=40)

    assert len(parents) >= 2
    for parent in parents:
        assert parent.page_number == 2
        assert parent.section_title == "Intro"
        assert len(parent.children) >= 1
        for child in parent.children:
            assert parent.content[child.char_start : child.char_end] == child.content
