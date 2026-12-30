"""Deterministic citation verification against retrieved context chunks."""

from dataclasses import dataclass
import re

from app.schemas.query import CitationItem

_TOKEN_RE = re.compile(r"[a-z0-9]+", re.IGNORECASE)
_NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)?%?\b")


def _normalize(text: str) -> str:
    return " ".join(text.lower().split())


def _token_overlap_ratio(quote: str, source_text: str) -> float:
    quote_tokens = _TOKEN_RE.findall(quote.lower())
    if not quote_tokens:
        return 0.0
    source_set = set(_TOKEN_RE.findall(source_text.lower()))
    hits = sum(1 for tok in quote_tokens if tok in source_set)
    return hits / len(quote_tokens)


def _numbers_grounded(quote: str, source_text: str) -> bool:
    quote_nums = set(_NUMBER_RE.findall(quote.replace(",", "")))
    if not quote_nums:
        return True
    source_nums = set(_NUMBER_RE.findall(source_text.replace(",", "")))
    return quote_nums.issubset(source_nums)


@dataclass(frozen=True)
class VerificationResult:
    """Output of deterministic citation post-processing."""

    verified_citations: list[CitationItem]
    dropped_count: int
    grounded: bool


def verify_citations(
    raw_citations: list[dict[str, object]],
    retrieved_chunks: dict[str, dict[str, object]],
    min_token_overlap: float = 0.65,
) -> VerificationResult:
    """Verify every cited chunk_id exists in retrieved set and its quote overlaps source text."""
    verified: list[CitationItem] = []
    dropped = 0
    seen_pairs: set[tuple[str, str]] = set()

    for item in raw_citations:
        chunk_id = str(item.get("chunk_id", "")).strip()
        quoted_span = str(item.get("quoted_span", "")).strip()
        source = retrieved_chunks.get(chunk_id)
        if source is None:
            dropped += 1
            continue

        source_content = str(source.get("parent_content") or source.get("content") or "")
        if not quoted_span:
            dropped += 1
            continue

        norm_quote = _normalize(quoted_span)
        norm_source = _normalize(source_content)
        exact_match = norm_quote in norm_source
        overlap = 1.0 if exact_match else _token_overlap_ratio(quoted_span, source_content)
        numbers_ok = _numbers_grounded(quoted_span, source_content)

        if (not exact_match and overlap < min_token_overlap) or not numbers_ok:
            dropped += 1
            continue

        dedup_key = (chunk_id, norm_quote[:64])
        if dedup_key in seen_pairs:
            continue
        seen_pairs.add(dedup_key)

        verified.append(
            CitationItem(
                chunk_id=chunk_id,
                document_id=str(source.get("document_id", "")),
                title=str(source.get("title", "Untitled")),
                page=source.get("page_number") if isinstance(source.get("page_number"), int) else None,
                quoted_span=quoted_span,
                verified=True,
                overlap_score=round(overlap, 3),
            )
        )

    return VerificationResult(
        verified_citations=verified,
        dropped_count=dropped,
        grounded=len(verified) > 0,
    )
