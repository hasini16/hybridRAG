"""Token counting heuristics and per-model API cost estimation."""

import math

# Prices in USD per 1,000,000 tokens (configurable reference rates).
MODEL_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "gemini-2.5-flash": (0.15, 0.60),
    "gemini-2.0-flash": (0.10, 0.40),
    "gemini-1.5-flash": (0.075, 0.30),
    "gemini-1.5-pro": (1.25, 5.00),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "mock": (0.0, 0.0),
}


def estimate_tokens(text: str) -> int:
    """Fast character-based token estimate (~4 chars/token for English)."""
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def estimate_cost_usd(
    model_name: str,
    prompt_tokens: int,
    completion_tokens: int,
) -> float:
    """Calculate estimated USD cost for a single LLM call."""
    input_rate, output_rate = MODEL_PRICING_PER_1M.get(model_name, (0.15, 0.60))
    cost = (prompt_tokens * input_rate + completion_tokens * output_rate) / 1_000_000.0
    return round(cost, 8)
