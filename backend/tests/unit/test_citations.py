"""Unit tests for deterministic citation and quote verifier."""

from app.core.citations import verify_citations


def test_verify_citations_keeps_grounded_and_drops_hallucinated() -> None:
    retrieved = {
        "c1": {
            "document_id": "d1",
            "title": "Runbook",
            "page_number": 3,
            "parent_content": "Set maintenance_work_mem to 512MB before building HNSW index.",
        }
    }
    raw = [
        {"chunk_id": "c1", "quoted_span": "maintenance_work_mem to 512MB"},
        {"chunk_id": "missing_id", "quoted_span": "fabricated chunk"},
        {"chunk_id": "c1", "quoted_span": "Set maintenance_work_mem to 999GB"},
    ]
    result = verify_citations(raw, retrieved)
    assert len(result.verified_citations) == 1
    assert result.dropped_count == 2
    assert result.grounded is True
