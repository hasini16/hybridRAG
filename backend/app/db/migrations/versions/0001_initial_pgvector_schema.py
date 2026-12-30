"""Initial pgvector schema with tenants, documents, parent/child chunks, and query_logs.

Revision ID: 0001_initial_pgvector_schema
Revises:
Create Date: 2026-12-30 00:00:00
"""

from collections.abc import Sequence
import os

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_pgvector_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    embedding_dim = int(os.getenv("EMBEDDING_DIM", "384"))

    op.execute("CREATE EXTENSION IF NOT EXISTS vector;")

    op.create_table(
        "tenants",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("default_role", sa.String(64), nullable=False, server_default="user"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_tenants_email", "tenants", ["email"], unique=True)

    op.create_table(
        "documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("source_filename", sa.Text(), nullable=False),
        sa.Column("content_type", sa.String(128), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column(
            "allowed_roles",
            postgresql.ARRAY(sa.Text()),
            nullable=False,
            server_default=sa.text("ARRAY['user','admin']::text[]"),
        ),
        sa.Column("status", sa.String(32), nullable=False, server_default="INDEXING"),
        sa.Column("chunk_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("tenant_id", "content_hash", name="uq_documents_tenant_hash"),
    )
    op.create_index("ix_documents_tenant_id", "documents", ["tenant_id"])
    op.create_index(
        "ix_documents_allowed_roles", "documents", ["allowed_roles"], postgresql_using="gin"
    )

    op.create_table(
        "parent_chunks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("section_title", sa.Text(), nullable=True),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
    )
    op.create_index("ix_parent_chunks_document_id", "parent_chunks", ["document_id"])
    op.create_index("ix_parent_chunks_tenant_id", "parent_chunks", ["tenant_id"])

    op.create_table(
        "child_chunks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "parent_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("parent_chunks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("allowed_roles", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("char_start", sa.Integer(), nullable=False),
        sa.Column("char_end", sa.Integer(), nullable=False),
        sa.Column("embedding", Vector(embedding_dim), nullable=False),
        sa.Column(
            "search_vector",
            postgresql.TSVECTOR(),
            sa.Computed("to_tsvector('english', content)", persisted=True),
            nullable=False,
        ),
    )
    op.create_index("ix_child_chunks_parent_id", "child_chunks", ["parent_id"])
    op.create_index("ix_child_chunks_document_id", "child_chunks", ["document_id"])
    op.create_index("ix_child_chunks_tenant_id", "child_chunks", ["tenant_id"])
    op.create_index(
        "ix_child_chunks_embedding_hnsw",
        "child_chunks",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_with={"m": 16, "ef_construction": 64},
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )
    op.create_index(
        "ix_child_chunks_search_vector_gin",
        "child_chunks",
        ["search_vector"],
        postgresql_using="gin",
    )
    op.create_index(
        "ix_child_chunks_allowed_roles_gin",
        "child_chunks",
        ["allowed_roles"],
        postgresql_using="gin",
    )

    op.create_table(
        "query_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("query_text", sa.Text(), nullable=False),
        sa.Column("retrieval_mode", sa.String(32), nullable=False),
        sa.Column("cache_hit", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("refused", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("citation_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("dropped_citation_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("embed_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("dense_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("sparse_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("fusion_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("rerank_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("llm_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("total_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("estimated_cost_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_query_logs_tenant_id", "query_logs", ["tenant_id"])


def downgrade() -> None:
    op.drop_table("query_logs")
    op.drop_table("child_chunks")
    op.drop_table("parent_chunks")
    op.drop_table("documents")
    op.drop_table("tenants")
