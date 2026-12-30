"""End-to-end document ingestion pipeline: hash dedup, parse, chunk, sanitize, embed."""

from dataclasses import dataclass
import hashlib

from app.config import Settings
from app.core.guardrails import scan_and_sanitize_chunk
from app.ingestion.chunker import ParentChunkDraft, chunk_sections
from app.ingestion.parser import parse_document
from app.providers.embeddings import BaseEmbedder


@dataclass(frozen=True)
class PreparedIngestion:
    """Computed hash, parent/child drafts, and child embedding vectors ready for DB insert."""

    content_hash: str
    parents: list[ParentChunkDraft]
    child_embeddings: list[list[float]]
    flagged_injection_chunks: int


def compute_sha256(content: bytes) -> str:
    """Return hex SHA-256 digest of raw file bytes."""
    return hashlib.sha256(content).hexdigest()


async def prepare_document_ingestion(
    content: bytes,
    filename: str,
    embedder: BaseEmbedder,
    settings: Settings,
) -> PreparedIngestion:
    """Parse, chunk, scan for prompt injection, and embed all child chunks."""
    content_hash = compute_sha256(content)
    sections = parse_document(content, filename)
    if not sections:
        raise ValueError("No extractable text found in document.")

    parents = chunk_sections(
        sections,
        parent_chars=settings.parent_chunk_chars,
        child_chars=settings.child_chunk_chars,
        child_overlap=settings.child_chunk_overlap,
    )
    if not parents:
        raise ValueError("Document produced zero indexable chunks.")

    child_texts: list[str] = []
    flagged = 0
    for parent in parents:
        for child in parent.children:
            scan = scan_and_sanitize_chunk(child.content)
            if scan.is_suspicious:
                flagged += 1
            child_texts.append(child.content)

    embeddings = await embedder.embed_documents(child_texts)
    return PreparedIngestion(
        content_hash=content_hash,
        parents=parents,
        child_embeddings=embeddings,
        flagged_injection_chunks=flagged,
    )
