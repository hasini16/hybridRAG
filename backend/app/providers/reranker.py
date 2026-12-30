"""Pluggable cross-encoder reranker with non-blocking execution and no-op fallback."""

from abc import ABC, abstractmethod
import asyncio
from typing import Any

from app.config import Settings


class BaseReranker(ABC):
    """Abstract interface for candidate passage reranking."""

    @abstractmethod
    async def rerank(
        self,
        query: str,
        candidates: list[dict[str, Any]],
        top_n: int,
    ) -> list[dict[str, Any]]:
        """Score and return the top_n candidates ordered by descending relevance."""


class CrossEncoderReranker(BaseReranker):
    """Local sentence-transformers CrossEncoder reranker running in a worker thread."""

    def __init__(self, model_name: str) -> None:
        self._model_name = model_name
        self._model: Any = None

    def _load_model(self) -> Any:
        if self._model is None:
            from sentence_transformers import CrossEncoder

            self._model = CrossEncoder(self._model_name)
        return self._model

    def _score_sync(self, query: str, candidates: list[dict[str, Any]]) -> list[float]:
        model = self._load_model()
        pairs = [(query, str(c.get("content", ""))) for c in candidates]
        scores = model.predict(pairs)
        return [float(s) for s in scores]

    async def rerank(
        self,
        query: str,
        candidates: list[dict[str, Any]],
        top_n: int,
    ) -> list[dict[str, Any]]:
        if not candidates:
            return []
        raw_scores = await asyncio.to_thread(self._score_sync, query, candidates)
        rescored: list[dict[str, Any]] = []
        for cand, score in zip(candidates, raw_scores, strict=True):
            updated = dict(cand)
            updated["rerank_score"] = score
            updated["score"] = score
            rescored.append(updated)
        rescored.sort(key=lambda item: float(item["score"]), reverse=True)
        return rescored[:top_n]


class LexicalOverlapReranker(BaseReranker):
    """Lightweight CPU-only fallback reranker combining fusion score and token overlap."""

    async def rerank(
        self,
        query: str,
        candidates: list[dict[str, Any]],
        top_n: int,
    ) -> list[dict[str, Any]]:
        q_tokens = set(query.lower().split())
        if not q_tokens:
            return candidates[:top_n]
        rescored: list[dict[str, Any]] = []
        for cand in candidates:
            c_tokens = set(str(cand.get("content", "")).lower().split())
            overlap = len(q_tokens & c_tokens) / len(q_tokens)
            base_score = float(cand.get("score", 0.0))
            updated = dict(cand)
            updated["rerank_score"] = round(base_score + overlap * 0.5, 6)
            updated["score"] = updated["rerank_score"]
            rescored.append(updated)
        rescored.sort(key=lambda item: float(item["score"]), reverse=True)
        return rescored[:top_n]


def build_reranker(settings: Settings) -> BaseReranker:
    """Factory creating the configured reranker."""
    if settings.reranker_enabled and settings.reranker_provider == "cross_encoder":
        return CrossEncoderReranker(settings.reranker_model)
    return LexicalOverlapReranker()
