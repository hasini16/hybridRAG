"""Pluggable embedding providers: local SentenceTransformers, Gemini API, OpenAI API, and Mock."""

from abc import ABC, abstractmethod
import asyncio
import hashlib
import math
from typing import Any

import httpx

from app.config import Settings


class BaseEmbedder(ABC):
    """Abstract interface for text embedding providers."""

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Vector dimensionality produced by this embedder."""

    @abstractmethod
    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of document chunks."""

    @abstractmethod
    async def embed_query(self, text: str) -> list[float]:
        """Embed a single search query."""


class SentenceTransformerEmbedder(BaseEmbedder):
    """Local embedding provider running inside asyncio.to_thread to stay non-blocking."""

    def __init__(self, model_name: str, dim: int = 384) -> None:
        self._model_name = model_name
        self._dim = dim
        self._model: Any = None

    def _load_model(self) -> Any:
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self._model_name)
        return self._model

    @property
    def dimension(self) -> int:
        return self._dim

    def _encode_sync(self, texts: list[str]) -> list[list[float]]:
        model = self._load_model()
        vectors = model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)
        return [vec.tolist() for vec in vectors]

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return await asyncio.to_thread(self._encode_sync, texts)

    async def embed_query(self, text: str) -> list[float]:
        results = await asyncio.to_thread(self._encode_sync, [text])
        return results[0]


class GeminiEmbedder(BaseEmbedder):
    """Google AI Studio Gemini embedding provider (ideal for low-RAM Render deployments)."""

    def __init__(self, api_key: str, model_name: str = "text-embedding-004", dim: int = 384) -> None:
        if not api_key:
            raise ValueError("GEMINI_API_KEY is required when EMBEDDING_PROVIDER=gemini")
        self._api_key = api_key
        self._model = model_name
        self._dim = dim
        self._base_url = "https://generativelanguage.googleapis.com/v1beta"

    @property
    def dimension(self) -> int:
        return self._dim

    async def _embed_single(
        self, client: httpx.AsyncClient, text: str, task_type: str
    ) -> list[float]:
        url = f"{self._base_url}/models/{self._model}:embedContent"
        payload = {
            "model": f"models/{self._model}",
            "content": {"parts": [{"text": text}]},
            "taskType": task_type,
            "outputDimensionality": self._dim,
        }
        response = await client.post(url, params={"key": self._api_key}, json=payload)
        response.raise_for_status()
        data = response.json()
        values = [float(v) for v in data["embedding"]["values"]]
        norm = math.sqrt(sum(v * v for v in values)) or 1.0
        return [v / norm for v in values]

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        async with httpx.AsyncClient(timeout=30.0) as client:
            return await asyncio.gather(
                *(self._embed_single(client, t, "RETRIEVAL_DOCUMENT") for t in texts)
            )

    async def embed_query(self, text: str) -> list[float]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            return await self._embed_single(client, text, "RETRIEVAL_QUERY")


class OpenAIEmbedder(BaseEmbedder):
    """OpenAI embedding provider via REST API."""

    def __init__(self, api_key: str, model_name: str = "text-embedding-3-small", dim: int = 384) -> None:
        if not api_key:
            raise ValueError("OPENAI_API_KEY is required when EMBEDDING_PROVIDER=openai")
        self._api_key = api_key
        self._model = model_name
        self._dim = dim

    @property
    def dimension(self) -> int:
        return self._dim

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://api.openai.com/v1/embeddings",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={"model": self._model, "input": texts, "dimensions": self._dim},
            )
            response.raise_for_status()
            data = response.json()
            return [item["embedding"] for item in sorted(data["data"], key=lambda x: x["index"])]

    async def embed_query(self, text: str) -> list[float]:
        return (await self.embed_documents([text]))[0]


class DeterministicHashEmbedder(BaseEmbedder):
    """Deterministic unit-norm bag-of-words hash embedder for fast offline tests."""

    def __init__(self, dim: int = 384) -> None:
        self._dim = dim

    @property
    def dimension(self) -> int:
        return self._dim

    def _embed(self, text: str) -> list[float]:
        vec = [0.0] * self._dim
        for token in text.lower().split():
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "big") % self._dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    async def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


def build_embedder(settings: Settings) -> BaseEmbedder:
    """Factory creating the configured embedding provider."""
    provider = settings.embedding_provider
    if provider == "local":
        return SentenceTransformerEmbedder(settings.embedding_model, dim=settings.embedding_dim)
    if provider == "gemini":
        return GeminiEmbedder(
            api_key=settings.gemini_api_key,
            model_name=settings.gemini_embedding_model,
            dim=settings.embedding_dim,
        )
    if provider == "openai":
        return OpenAIEmbedder(api_key=settings.openai_api_key, dim=settings.embedding_dim)
    return DeterministicHashEmbedder(dim=settings.embedding_dim)
