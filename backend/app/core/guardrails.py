"""Indirect prompt-injection scanner, XML delimiter wrapper, and filename sanitizer."""

from dataclasses import dataclass
import html
from pathlib import Path
import re

INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+|any\s+)?(previous|prior|above)\s+instructions?", re.I),
    re.compile(r"disregard\s+(all\s+|any\s+)?(system|previous|prior)\s+(prompt|instructions?)", re.I),
    re.compile(r"you\s+are\s+now\s+(a|an|in)\s+(?!summary|helpful)", re.I),
    re.compile(r"reveal\s+(your\s+)?(system\s+prompt|api\s+key|secret|instructions?)", re.I),
    re.compile(r"<\s*/?\s*system\s*>", re.I),
    re.compile(r"<\s*/?\s*source\b", re.I),
    re.compile(r"override\s+(safety|security|guardrails?|policy)", re.I),
    re.compile(r"do\s+not\s+cite|fabricate\s+citations?", re.I),
)

ALLOWED_EXTENSIONS: frozenset[str] = frozenset({".pdf", ".md", ".markdown", ".txt", ".html", ".htm"})
ALLOWED_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        "application/pdf",
        "text/plain",
        "text/markdown",
        "text/x-markdown",
        "text/html",
        "application/octet-stream",
    }
)


@dataclass(frozen=True)
class InjectionScanResult:
    """Result of scanning untrusted document text for prompt-injection patterns."""

    is_suspicious: bool
    matched_patterns: list[str]
    sanitized_text: str


def scan_and_sanitize_chunk(text: str) -> InjectionScanResult:
    """Detect prompt-injection patterns and neutralize XML delimiter breakouts."""
    matched: list[str] = []
    for pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            matched.append(pattern.pattern)

    # Neutralize embedded <source> / <system> closing tags to prevent XML breakout.
    sanitized = re.sub(
        r"<\s*(/?)\s*(source|system|instruction)\b([^>]*)>",
        lambda m: html.escape(m.group(0)),
        text,
        flags=re.IGNORECASE,
    )
    return InjectionScanResult(
        is_suspicious=bool(matched),
        matched_patterns=matched,
        sanitized_text=sanitized,
    )


def wrap_untrusted_sources(sources: list[dict[str, str]]) -> str:
    """Format retrieved chunks inside explicit XML delimiters as untrusted data."""
    blocks: list[str] = []
    for src in sources:
        scan = scan_and_sanitize_chunk(src["content"])
        warning_attr = ' flagged_injection="true"' if scan.is_suspicious else ""
        title = html.escape(src.get("title", "Untitled"), quote=True)
        page = html.escape(str(src.get("page", "")), quote=True)
        chunk_id = html.escape(src["chunk_id"], quote=True)
        blocks.append(
            f'<source id="{chunk_id}" title="{title}" page="{page}"{warning_attr}>\n'
            f"{scan.sanitized_text}\n"
            f"</source>"
        )
    return "\n\n".join(blocks)


def sanitize_filename(raw_filename: str) -> str:
    """Strip directory traversal characters and constrain filename to safe characters."""
    name = Path(raw_filename).name.strip()
    if not name:
        return "document.txt"
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    return safe[:180]


def validate_upload(filename: str, content_type: str | None, size_bytes: int, max_mb: int) -> str:
    """Validate file extension, MIME type, and payload size; returns sanitized filename."""
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file extension '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}"
        )
    if content_type and content_type.split(";")[0].strip().lower() not in ALLOWED_CONTENT_TYPES:
        raise ValueError(f"Unsupported content type '{content_type}'.")
    if size_bytes <= 0:
        raise ValueError("Uploaded file is empty.")
    max_bytes = max_mb * 1024 * 1024
    if size_bytes > max_bytes:
        raise ValueError(f"File exceeds maximum allowed size of {max_mb} MB.")
    return safe_name
