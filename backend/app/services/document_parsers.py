"""Document parsing utilities for various file formats."""

from __future__ import annotations

import csv
import io
import logging
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

logger = logging.getLogger(__name__)

CONTROL_CHAR_PATTERN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class ParseError(Exception):
    """Error during document parsing."""

    pass


@dataclass
class ParseResult:
    """Result of parsing a document."""

    text: str
    char_count: int
    chunk_count: int | None = None
    row_count: int | None = None
    columns: list[str] | None = None
    sample_rows: list[dict] | None = None
    metadata: dict = field(default_factory=dict)


def sanitize_text(text: str) -> str:
    """Remove control characters and normalize unicode."""
    text = unicodedata.normalize("NFC", text)
    text = CONTROL_CHAR_PATTERN.sub("", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.strip()


def read_with_bom_handling(stream: BinaryIO) -> str:
    """Read text with BOM handling using utf-8-sig."""
    raw_bytes = stream.read()
    try:
        return raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise ParseError(f"Failed to decode file as UTF-8: {e}") from e


def parse_text_file(stream: BinaryIO, filename: str) -> ParseResult:
    """Parse a plain text or markdown file."""
    text = read_with_bom_handling(stream)
    text = sanitize_text(text)

    if not text:
        raise ParseError("Document is empty after parsing")

    return ParseResult(
        text=text,
        char_count=len(text),
        metadata={"format": "text", "filename": filename},
    )


def parse_pdf_file(stream: BinaryIO, filename: str) -> ParseResult:
    """Parse a PDF file using pypdf."""
    try:
        from pypdf import PdfReader
    except ImportError as e:
        raise ParseError("pypdf library is not installed") from e

    try:
        reader = PdfReader(stream)
    except Exception as e:
        raise ParseError(f"Failed to read PDF: {e}") from e

    if len(reader.pages) == 0:
        raise ParseError("PDF has no pages")

    text_parts = []
    for page_num, page in enumerate(reader.pages):
        try:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
        except Exception as e:
            logger.warning(
                "Failed to extract text from PDF page",
                extra={"page": page_num, "error": str(e), "filename": filename},
            )

    if not text_parts:
        raise ParseError("Could not extract any text from PDF")

    text = sanitize_text("\n\n".join(text_parts))

    if not text:
        raise ParseError("Document is empty after parsing")

    return ParseResult(
        text=text,
        char_count=len(text),
        metadata={"format": "pdf", "page_count": len(reader.pages), "filename": filename},
    )


def parse_docx_file(stream: BinaryIO, filename: str) -> ParseResult:
    """Parse a DOCX file using python-docx."""
    try:
        from docx import Document
    except ImportError as e:
        raise ParseError("python-docx library is not installed") from e

    try:
        doc = Document(stream)
    except Exception as e:
        raise ParseError(f"Failed to read DOCX: {e}") from e

    text_parts = []
    for para in doc.paragraphs:
        if para.text.strip():
            text_parts.append(para.text)

    if not text_parts:
        raise ParseError("Could not extract any text from DOCX")

    text = sanitize_text("\n\n".join(text_parts))

    if not text:
        raise ParseError("Document is empty after parsing")

    return ParseResult(
        text=text,
        char_count=len(text),
        metadata={"format": "docx", "paragraph_count": len(text_parts), "filename": filename},
    )


def parse_csv_file(
    stream: BinaryIO,
    filename: str,
    max_sample_rows: int = 5,
) -> ParseResult:
    """Parse a CSV file and extract metadata."""
    text = read_with_bom_handling(stream)
    text = sanitize_text(text)

    if not text:
        raise ParseError("CSV file is empty")

    try:
        reader = csv.DictReader(io.StringIO(text))
        columns = reader.fieldnames

        if not columns:
            raise ParseError("CSV has no headers")

        rows = list(reader)
        if not rows:
            raise ParseError("CSV has no data rows")

        sample_rows = rows[:max_sample_rows]

    except csv.Error as e:
        raise ParseError(f"Malformed CSV: {e}") from e

    return ParseResult(
        text=text,
        char_count=len(text),
        row_count=len(rows),
        columns=list(columns),
        sample_rows=sample_rows,
        metadata={"format": "csv", "column_count": len(columns), "filename": filename},
    )


def parse_document(
    stream: BinaryIO,
    filename: str,
    content_type: str,
) -> ParseResult:
    """Parse a document based on its file extension and content type."""
    ext = Path(filename).suffix.lower()

    if ext in (".txt", ".md"):
        return parse_text_file(stream, filename)
    elif ext == ".pdf":
        return parse_pdf_file(stream, filename)
    elif ext == ".docx":
        return parse_docx_file(stream, filename)
    elif ext == ".csv":
        return parse_csv_file(stream, filename)
    else:
        raise ParseError(f"Unsupported file extension: {ext}")


def estimate_chunk_count(text: str, max_words: int = 600, overlap: int = 100) -> int:
    """Estimate the number of chunks a text would produce."""
    words = text.split()
    word_count = len(words)

    if word_count <= max_words:
        return 1

    step = max_words - overlap
    if step <= 0:
        return 1

    chunks = 1 + ((word_count - max_words) + step - 1) // step
    return max(1, chunks)
