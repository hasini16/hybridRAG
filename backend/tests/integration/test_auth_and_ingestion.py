"""Integration tests for tenant registration, login, upload, and SHA-256 deduplication."""

import uuid

from httpx import ASGITransport, AsyncClient
import pytest

from app.main import create_app


@pytest.mark.asyncio
async def test_register_upload_and_deduplicate() -> None:
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        email = f"int-{uuid.uuid4().hex[:8]}@example.com"
        reg = await client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "strongpassword123", "default_role": "admin"},
        )
        assert reg.status_code == 201
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        payload = b"# Architecture\n\nGroundTruth RAG enforces tenant ACLs inside SQL."
        first = await client.post(
            "/api/v1/documents/upload",
            headers=headers,
            files={"file": ("arch.md", payload, "text/markdown")},
            data={"allowed_roles": "user,admin"},
        )
        assert first.status_code == 201
        assert first.json()["deduplicated"] is False
        assert first.json()["child_chunk_count"] >= 1

        second = await client.post(
            "/api/v1/documents/upload",
            headers=headers,
            files={"file": ("arch.md", payload, "text/markdown")},
            data={"allowed_roles": "user,admin"},
        )
        assert second.status_code == 201
        assert second.json()["deduplicated"] is True
