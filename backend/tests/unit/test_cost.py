"""Unit tests for token estimation and Gemini cost calculation."""

from app.core.cost import estimate_cost_usd, estimate_tokens


def test_estimate_tokens_and_cost() -> None:
    assert estimate_tokens("") == 0
    assert estimate_tokens("abcd" * 25) == 25
    cost = estimate_cost_usd("gemini-2.5-flash", prompt_tokens=1_000_000, completion_tokens=1_000_000)
    assert cost == 0.75
