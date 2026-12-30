"""Document parsers for PDF, Markdown, plain text, and HTML preserving page boundaries."""

from dataclasses import dataclass
import io
from pathlib import Path
import re

from bs4 import BeautifulSoup
from pypdf import PdfReader


@dataclass(frozen=True)
class ParsedSection:
    """Extracted text segment with optional page number and section heading."""

    text: str
    page_number: int | None
    section_title: str | None


def parse_document(content: bytes, filename: str) -> list[ParsedSection]:
    """Parse uploaded document bytes into ordered sections based on file extension."""
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        return _parse_pdf(content)
    if ext in {".html", ".htm"}:
        return _parse_html(content.decode("utf-8", errors="replace"))
    if ext in {".md", ".markdown"}:
        return _parse_markdown(content.decode("utf-8", errors="replace"))
    return _parse_plain_text(content.decode("utf-8", errors="replace"))


def _parse_pdf(content: bytes) -> list[ParsedSection]:
    reader = PdfReader(io.BytesIO(content))
    sections: list[ParsedSection] = []
    for idx, page in enumerate(reader.pages, start=1):
        extracted = (page.extract_text() or "").strip()
        if extracted:
            sections.append(ParsedSection(text=extracted, page_number=idx, section_title=None))
    return sections


def _parse_html(raw_html: str) -> list[ParsedSection]:
    soup = BeautifulSoup(raw_html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = re.sub(r"\n{3,}", "\n\n", soup.get_text(separator="\n")).strip()
    title = soup.title.string.strip() if soup.title and soup.title.string else None
    if not text:
        return []
    return [ParsedSection(text=text, page_number=1, section_title=title)]


def _parse_markdown(raw_md: str) -> list[ParsedSection]:
    heading_re = re.compile(r"^(#{1,4})\s+(.+?)\s*$", re.MULTILINE)
    matches = list(heading_re.finditer(raw_md))
    if not matches:
        return _parse_plain_text(raw_md)

    sections: list[ParsedSection] = []
    if matches[0].start() > 0:
        preamble = raw_md[: matches[0].start()].strip()
        if preamble:
            sections.append(ParsedSection(text=preamble, page_number=1, section_title="Introduction"))

    for i, match in enumerate(matches):
        title = match.group(2).strip()
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(raw_md)
        body = raw_md[start:end].strip()
        if body:
            sections.append(
                ParsedSection(text=f"{title}\n\n{body}", page_number=1, section_title=title)
            )
    return sections


def _parse_plain_text(raw_text: str) -> list[ParsedSection]:
    cleaned = raw_text.strip()
    if not cleaned:
        return []
    return [ParsedSection(text=cleaned, page_number=1, section_title=None)]
