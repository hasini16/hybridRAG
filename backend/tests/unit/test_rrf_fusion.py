"""Unit tests for Reciprocal Rank Fusion math and deduplication."""

from app.retrieval.fusion import reciprocal_rank_fusion


def test_rrf_boosts_items_in_both_lists() -> None:
    dense = [{"chunk_id": "a", "content": "alpha"}, {"chunk_id": "b", "content": "beta"}]
    sparse = [{"chunk_id": "b", "content": "beta"}, {"chunk_id": "c", "content": "gamma"}]
    fused = reciprocal_rank_fusion([dense, sparse], k=60, top_n=5)

    assert fused[0]["chunk_id"] == "b"
    expected_b = round(1 / 62 + 1 / 61, 6)
    assert fused[0]["rrf_score"] == expected_b
    assert len({item["chunk_id"] for item in fused}) == 3


def test_rrf_deduplicates_within_single_list() -> None:
    dup_list = [{"chunk_id": "x", "content": "1"}, {"chunk_id": "x", "content": "1"}]
    fused = reciprocal_rank_fusion([dup_list], k=60, top_n=5)
    assert len(fused) == 1
    assert fused[0]["rrf_score"] == round(1 / 61, 6)
