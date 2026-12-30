"""Parent-child chunking with character offset tracking for clickable citations."""

from dataclasses import dataclass

from app.core.cost import estimate_tokens
from app.ingestion.parser import ParsedSection


@dataclass(frozen=True)
class ChildChunkDraft:
    """Small overlapping retrieval chunk referencing its parent index and offsets."""

    parent_index: int
    content: str
    page_number: int | None
    char_start: int
    char_end: int


@dataclass(frozen=True)
class ParentChunkDraft:
    """Large context window chunk preserved for LLM generation."""

    chunk_index: int
    section_title: str | None
    page_number: int | None
    content: str
    token_count: int
    children: list[ChildChunkDraft]


def _split_with_offsets(text: str, max_chars: int, overlap: int) -> list[tuple[str, int, int]]:
    """Split text into chunks respecting whitespace boundaries while tracking exact offsets."""
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")
    if overlap >= max_chars:
        raise ValueError("overlap must be smaller than max_chars")

    length = len(text)
    if length == 0:
        return []

    spans: list[tuple[str, int, int]] = []
    start = 0
    while start < length:
        end = min(start + max_chars, length)
        if end < length:
            boundary = text.rfind(" ", start, end)
            if boundary > start + max_chars // 2:
                end = boundary
        piece = text[start:end].strip()
        if piece:
            leading_ws = len(text[start:end]) - len(text[start:end].lstrip())
            piece_start = start + leading_ws
            piece_end = piece_start + len(piece)
            spans.append((piece, piece_start, piece_end))
        if end >= length:
            break
        start = max(end - overlap, start + 1)
    return spans


def chunk_sections(
    sections: list[ParsedSection],
    parent_chars: int = 2400,
    child_chars: int = 500,
    child_overlap: int = 80,
) -> list[ParentChunkDraft]:
    """Build hierarchical parent chunks and overlapping child chunks with exact char offsets."""
    parents: list[ParentChunkDraft] = []
    parent_idx = 0

    for section in sections:
        parent_spans = _split_with_offsets(section.text, max_chars=parent_chars, overlap=120)
        for p_text, _p_start, _p_end in parent_spans:
            child_spans = _split_with_offsets(p_text, max_chars=child_chars, overlap=child_overlap)
            children = [
                ChildChunkDraft(
                    parent_index=parent_idx,
                    content=c_text,
                    page_number=section.page_number,
                    char_start=c_start,
                    char_end=c_end,
                )
                for c_text, c_start, c_end in child_spans
            ]
            if not children:
                continue
            parents.append(
                ParentChunkDraft(
                    chunk_index=parent_idx,
                    section_title=section.section_title,
                    page_number=section.page_number,
                    content=p_text,
                    token_count=estimate_tokens(p_text),
                    children=children,
                )
            )
            parent_idx += 1

    return parents
