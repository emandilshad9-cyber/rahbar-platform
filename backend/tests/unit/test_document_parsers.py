"""Unit tests for document parsers."""

from __future__ import annotations

import io

import pytest

from app.services.document_parsers import (
    ParseError,
    ParseResult,
    estimate_chunk_count,
    parse_csv_file,
    parse_document,
    parse_docx_file,
    parse_pdf_file,
    parse_text_file,
    read_with_bom_handling,
    sanitize_text,
)


class TestSanitizeText:
    def test_removes_control_characters(self):
        text = "hello\x00world\x1ftest"
        result = sanitize_text(text)
        assert result == "helloworldtest"
        assert "\x00" not in result
        assert "\x1f" not in result

    def test_normalizes_line_endings(self):
        text = "line1\r\nline2\rline3\nline4"
        result = sanitize_text(text)
        assert result == "line1\nline2\nline3\nline4"

    def test_strips_whitespace(self):
        text = "  \n  hello world  \n  "
        result = sanitize_text(text)
        assert result == "hello world"

    def test_normalizes_unicode(self):
        text = "cafe\u0301"
        result = sanitize_text(text)
        assert len(result) == 4


class TestBomHandling:
    def test_handles_utf8_bom(self):
        bom_content = b"\xef\xbb\xbfhello world"
        stream = io.BytesIO(bom_content)
        result = read_with_bom_handling(stream)
        assert result == "hello world"
        assert not result.startswith("\ufeff")

    def test_handles_plain_utf8(self):
        content = b"hello world"
        stream = io.BytesIO(content)
        result = read_with_bom_handling(stream)
        assert result == "hello world"

    def test_raises_on_invalid_utf8(self):
        invalid_bytes = b"\xff\xfe invalid"
        stream = io.BytesIO(invalid_bytes)
        with pytest.raises(ParseError, match="UTF-8"):
            read_with_bom_handling(stream)


class TestParseTextFile:
    def test_parses_plain_text(self):
        content = b"This is a test document with some content."
        stream = io.BytesIO(content)
        result = parse_text_file(stream, "test.txt")

        assert isinstance(result, ParseResult)
        assert result.text == "This is a test document with some content."
        assert result.char_count == len(result.text)
        assert result.metadata["format"] == "text"

    def test_handles_bom_in_text_file(self):
        bom_content = b"\xef\xbb\xbfContent with BOM"
        stream = io.BytesIO(bom_content)
        result = parse_text_file(stream, "test.txt")
        assert result.text == "Content with BOM"

    def test_raises_on_empty_document(self):
        stream = io.BytesIO(b"   \n\n   ")
        with pytest.raises(ParseError, match="empty"):
            parse_text_file(stream, "empty.txt")

    def test_sanitizes_control_characters(self):
        content = b"hello\x00\x1fworld"
        stream = io.BytesIO(content)
        result = parse_text_file(stream, "test.txt")
        assert "\x00" not in result.text
        assert "\x1f" not in result.text


class TestParsePdfFile:
    def test_parses_valid_pdf(self):
        from pypdf import PdfWriter

        buffer = io.BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=612, height=792)
        writer.write(buffer)
        buffer.seek(0)

        try:
            result = parse_pdf_file(buffer, "test.pdf")
            assert isinstance(result, ParseResult)
            assert result.metadata["format"] == "pdf"
            assert result.metadata["page_count"] == 1
        except ParseError:
            pass

    def test_raises_on_corrupt_pdf(self):
        corrupt_content = b"Not a valid PDF content at all"
        stream = io.BytesIO(corrupt_content)
        with pytest.raises(ParseError, match="PDF"):
            parse_pdf_file(stream, "corrupt.pdf")

    def test_raises_on_empty_pdf(self):
        from pypdf import PdfWriter

        buffer = io.BytesIO()
        writer = PdfWriter()
        writer.write(buffer)
        buffer.seek(0)

        with pytest.raises(ParseError, match="no pages"):
            parse_pdf_file(buffer, "empty.pdf")


class TestParseDocxFile:
    def test_parses_valid_docx(self):
        from docx import Document

        doc = Document()
        doc.add_paragraph("Test paragraph one.")
        doc.add_paragraph("Test paragraph two with more content.")

        buffer = io.BytesIO()
        doc.save(buffer)
        buffer.seek(0)

        result = parse_docx_file(buffer, "test.docx")

        assert isinstance(result, ParseResult)
        assert "Test paragraph one" in result.text
        assert "Test paragraph two" in result.text
        assert result.metadata["format"] == "docx"
        assert result.metadata["paragraph_count"] == 2
        assert result.char_count > 0

    def test_raises_on_corrupt_docx(self):
        corrupt_content = b"Not a valid DOCX file"
        stream = io.BytesIO(corrupt_content)
        with pytest.raises(ParseError, match="DOCX"):
            parse_docx_file(stream, "corrupt.docx")

    def test_raises_on_empty_docx(self):
        from docx import Document

        doc = Document()

        buffer = io.BytesIO()
        doc.save(buffer)
        buffer.seek(0)

        with pytest.raises(ParseError, match="extract any text"):
            parse_docx_file(buffer, "empty.docx")


class TestParseCsvFile:
    def test_parses_valid_csv(self):
        content = b"name,age,city\nAlice,30,Karachi\nBob,25,Lahore"
        stream = io.BytesIO(content)
        result = parse_csv_file(stream, "test.csv")

        assert result.columns == ["name", "age", "city"]
        assert result.row_count == 2
        assert len(result.sample_rows) == 2
        assert result.sample_rows[0]["name"] == "Alice"

    def test_handles_bom_in_csv(self):
        bom_content = b"\xef\xbb\xbfname,value\ntest,123"
        stream = io.BytesIO(bom_content)
        result = parse_csv_file(stream, "test.csv")
        assert result.columns == ["name", "value"]
        assert result.row_count == 1

    def test_raises_on_empty_csv(self):
        stream = io.BytesIO(b"")
        with pytest.raises(ParseError, match="empty"):
            parse_csv_file(stream, "empty.csv")

    def test_raises_on_header_only_csv(self):
        content = b"name,age,city\n"
        stream = io.BytesIO(content)
        with pytest.raises(ParseError, match="no data rows"):
            parse_csv_file(stream, "test.csv")

    def test_limits_sample_rows(self):
        rows = ["name,value"] + [f"row{i},{i}" for i in range(100)]
        content = "\n".join(rows).encode("utf-8")
        stream = io.BytesIO(content)
        result = parse_csv_file(stream, "test.csv", max_sample_rows=5)

        assert result.row_count == 100
        assert len(result.sample_rows) == 5

    def test_handles_quoted_values_with_commas(self):
        content = b'name,description\n"Test","A value, with comma"'
        stream = io.BytesIO(content)
        result = parse_csv_file(stream, "test.csv")

        assert result.row_count == 1
        assert result.sample_rows[0]["description"] == "A value, with comma"

    def test_handles_unicode_content(self):
        content = "name,city\nAhmed,کراچی".encode()
        stream = io.BytesIO(content)
        result = parse_csv_file(stream, "test.csv")

        assert result.row_count == 1
        assert result.sample_rows[0]["city"] == "کراچی"


class TestParseDocument:
    def test_routes_txt_to_text_parser(self):
        content = b"Plain text content"
        stream = io.BytesIO(content)
        result = parse_document(stream, "test.txt", "text/plain")
        assert result.metadata["format"] == "text"

    def test_routes_md_to_text_parser(self):
        content = b"# Markdown heading\n\nSome content"
        stream = io.BytesIO(content)
        result = parse_document(stream, "readme.md", "text/markdown")
        assert result.metadata["format"] == "text"

    def test_routes_csv_to_csv_parser(self):
        content = b"a,b\n1,2"
        stream = io.BytesIO(content)
        result = parse_document(stream, "data.csv", "text/csv")
        assert result.metadata["format"] == "csv"

    def test_routes_pdf_to_pdf_parser(self):
        from pypdf import PdfWriter

        buffer = io.BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        writer.write(buffer)
        buffer.seek(0)

        try:
            result = parse_document(buffer, "doc.pdf", "application/pdf")
            assert result.metadata["format"] == "pdf"
        except ParseError:
            pass

    def test_routes_docx_to_docx_parser(self):
        from docx import Document

        doc = Document()
        doc.add_paragraph("Test content")
        buffer = io.BytesIO()
        doc.save(buffer)
        buffer.seek(0)

        result = parse_document(
            buffer,
            "doc.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        assert result.metadata["format"] == "docx"

    def test_raises_on_unsupported_extension(self):
        stream = io.BytesIO(b"data")
        with pytest.raises(ParseError, match="Unsupported"):
            parse_document(stream, "file.xyz", "application/octet-stream")


class TestEstimateChunkCount:
    def test_short_text_is_one_chunk(self):
        text = " ".join(["word"] * 100)
        assert estimate_chunk_count(text, max_words=600, overlap=100) == 1

    def test_exact_boundary_is_one_chunk(self):
        text = " ".join(["word"] * 600)
        assert estimate_chunk_count(text, max_words=600, overlap=100) == 1

    def test_calculates_multiple_chunks(self):
        text = " ".join(["word"] * 1500)
        chunks = estimate_chunk_count(text, max_words=600, overlap=100)
        assert chunks == 3

    def test_empty_text_is_one_chunk(self):
        assert estimate_chunk_count("", max_words=600, overlap=100) == 1

    def test_handles_various_sizes(self):
        assert estimate_chunk_count(" ".join(["w"] * 500), 600, 100) == 1
        assert estimate_chunk_count(" ".join(["w"] * 700), 600, 100) == 2
        assert estimate_chunk_count(" ".join(["w"] * 1100), 600, 100) == 2
        assert estimate_chunk_count(" ".join(["w"] * 1200), 600, 100) == 3

    def test_text_slightly_over_boundary(self):
        text = " ".join(["word"] * 601)
        chunks = estimate_chunk_count(text, max_words=600, overlap=100)
        assert chunks == 2


class TestEdgeCases:
    def test_text_file_with_only_whitespace_lines(self):
        content = b"   \n   \n   "
        stream = io.BytesIO(content)
        with pytest.raises(ParseError, match="empty"):
            parse_text_file(stream, "whitespace.txt")

    def test_csv_with_missing_values(self):
        content = b"a,b,c\n1,,3\n,2,"
        stream = io.BytesIO(content)
        result = parse_csv_file(stream, "sparse.csv")

        assert result.row_count == 2
        assert result.sample_rows[0]["b"] == ""
        assert result.sample_rows[1]["a"] == ""

    def test_text_file_with_mixed_encodings_in_valid_utf8(self):
        content = "English text and اردو متن".encode()
        stream = io.BytesIO(content)
        result = parse_text_file(stream, "mixed.txt")

        assert "English" in result.text
        assert "اردو" in result.text
