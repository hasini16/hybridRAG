"""Shared pytest fixtures for unit and integration tests."""

import os

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("EMBEDDING_PROVIDER", "mock")
os.environ.setdefault("LLM_PROVIDER", "mock")
os.environ.setdefault("RERANKER_ENABLED", "false")
os.environ.setdefault("RERANKER_PROVIDER", "none")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-with-plenty-of-entropy-123456")
