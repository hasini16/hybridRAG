"""Application configuration loaded strictly from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly typed configuration for GroundTruth RAG."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "GroundTruth RAG"
    environment: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = False
    log_level: str = "INFO"
    cors_allowed_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://localhost:3000"]
    )

    # Security / Auth
    jwt_secret_key: str = Field(
        default="change-me-in-production-use-64-hex-chars",
        min_length=16,
    )
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 120

    # Database & Redis
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/groundtruth"
    redis_url: str = "redis://localhost:6379/0"
    db_pool_size: int = 10
    db_max_overflow: int = 20

    # Cache
    cache_enabled: bool = True
    cache_ttl_seconds: int = 3600

    # Upload limits
    max_upload_size_mb: int = 20

    # Embeddings
    embedding_provider: Literal["local", "gemini", "openai", "mock"] = "local"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dim: int = 384
    gemini_embedding_model: str = "text-embedding-004"

    # Reranker
    reranker_enabled: bool = True
    reranker_provider: Literal["cross_encoder", "none"] = "cross_encoder"
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # Retrieval tuning
    dense_top_k: int = 20
    sparse_top_k: int = 20
    rrf_k: int = 60
    rerank_top_k: int = 20
    final_top_n: int = 5
    min_retrieval_score: float = 0.15

    # Chunking
    parent_chunk_chars: int = 2400
    child_chunk_chars: int = 500
    child_chunk_overlap: int = 80

    # LLM (defaults to Google AI Studio / Gemini API)
    llm_provider: Literal["gemini", "openai", "mock"] = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    llm_temperature: float = 0.0
    llm_max_tokens: int = 1024
    llm_timeout_seconds: float = 45.0

    # Paths
    eval_results_path: str = "../evals/results/latest.json"

    @field_validator("cors_allowed_origins", mode="before")
    @classmethod
    def parse_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            raw = value.strip()
            if raw.startswith("["):
                import json

                return [str(item).strip() for item in json.loads(raw)]
            return [origin.strip() for origin in raw.split(",") if origin.strip()]
        return value

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_async_db_url(cls, value: str) -> str:
        """Ensure Render/Heroku postgres:// URLs use postgresql+asyncpg://."""
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql+asyncpg://", 1)
        if value.startswith("postgresql://") and "+asyncpg" not in value:
            return value.replace("postgresql://", "postgresql+asyncpg://", 1)
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton Settings instance."""
    return Settings()
