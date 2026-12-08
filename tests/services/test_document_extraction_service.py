
import pytest
import pymupdf
from docx import Document as create_docx

from app.services.document_extraction_service import (
    extract_document_text,
    DocumentExtractionError,
    DocumentNotFoundError,
    DocumentPathError,
    EmptyDocumentError,
    UnsupportedDocumentTypeError,
)


# ---------------------------------------------------------
# TXT tests
# ---------------------------------------------------------

def test_extract_txt_success(tmp_path):
    file_path = tmp_path / "sample.txt"

    file_path.write_text(
        "Knoxy document extraction test.",
        encoding="utf-8",
    )

    result = extract_document_text(
        storage_path="sample.txt",
        file_type="txt",
        storage_root=tmp_path,
    )

    assert result == "Knoxy document extraction test."


def test_extract_txt_utf8_bom(tmp_path):
    file_path = tmp_path / "sample.txt"

    file_path.write_text(
        "\ufeffKnoxy UTF-8 BOM test.",
        encoding="utf-8",
    )

    result = extract_document_text(
        storage_path="sample.txt",
        file_type="txt",
        storage_root=tmp_path,
    )

    assert result == "Knoxy UTF-8 BOM test."


def test_extract_empty_txt_fails(tmp_path):
    (tmp_path / "empty.txt").write_text(
        "",
        encoding="utf-8",
    )

    with pytest.raises(EmptyDocumentError):
        extract_document_text(
            "empty.txt",
            "txt",
            storage_root=tmp_path,
        )


def test_extract_invalid_utf8_txt_fails(tmp_path):
    (tmp_path / "invalid.txt").write_bytes(
        b"\xff\xfe\xfa"
    )

    with pytest.raises(DocumentExtractionError):
        extract_document_text(
            "invalid.txt",
            "txt",
            storage_root=tmp_path,
        )


# ---------------------------------------------------------
# PDF tests
# ---------------------------------------------------------

def test_extract_pdf_success(tmp_path):
    file_path = tmp_path / "sample.pdf"

    pdf = pymupdf.open()
    page = pdf.new_page()

    page.insert_text(
        (72, 72),
        "Knoxy PDF extraction test.",
    )

    pdf.save(file_path)
    pdf.close()

    result = extract_document_text(
        storage_path="sample.pdf",
        file_type="pdf",
        storage_root=tmp_path,
    )

    assert "Knoxy PDF extraction test." in result
    assert "[Page 1]" in result


def test_extract_empty_pdf_fails(tmp_path):
    file_path = tmp_path / "empty.pdf"

    pdf = pymupdf.open()
    pdf.new_page()
    pdf.save(file_path)
    pdf.close()

    with pytest.raises(EmptyDocumentError):
        extract_document_text(
            "empty.pdf",
            "pdf",
            storage_root=tmp_path,
        )


def test_extract_invalid_pdf_fails(tmp_path):
    (tmp_path / "invalid.pdf").write_text(
        "This is not a valid PDF.",
        encoding="utf-8",
    )

    with pytest.raises(DocumentExtractionError):
        extract_document_text(
            "invalid.pdf",
            "pdf",
            storage_root=tmp_path,
        )


# ---------------------------------------------------------
# DOCX tests
# ---------------------------------------------------------

def test_extract_docx_success(tmp_path):
    file_path = tmp_path / "sample.docx"

    document = create_docx()

    document.add_heading(
        "Knoxy Document",
        level=1,
    )

    document.add_paragraph(
        "This is a DOCX extraction test."
    )

    table = document.add_table(
        rows=1,
        cols=2,
    )

    table.rows[0].cells[0].text = "Name"
    table.rows[0].cells[1].text = "Knoxy"

    document.save(file_path)

    result = extract_document_text(
        storage_path="sample.docx",
        file_type="docx",
        storage_root=tmp_path,
    )

    assert "Knoxy Document" in result
    assert "This is a DOCX extraction test." in result
    assert "Name | Knoxy" in result


def test_extract_invalid_docx_fails(tmp_path):
    (tmp_path / "invalid.docx").write_text(
        "This is not a valid DOCX file.",
        encoding="utf-8",
    )

    with pytest.raises(DocumentExtractionError):
        extract_document_text(
            "invalid.docx",
            "docx",
            storage_root=tmp_path,
        )


# ---------------------------------------------------------
# Path and validation tests
# ---------------------------------------------------------

def test_missing_document_fails(tmp_path):
    with pytest.raises(DocumentNotFoundError):
        extract_document_text(
            "missing.txt",
            "txt",
            storage_root=tmp_path,
        )


def test_path_traversal_is_rejected(tmp_path):
    with pytest.raises(DocumentPathError):
        extract_document_text(
            "../outside.txt",
            "txt",
            storage_root=tmp_path,
        )


def test_absolute_path_is_rejected(tmp_path):
    outside_file = tmp_path.parent / "outside.txt"

    outside_file.write_text(
        "Outside storage",
        encoding="utf-8",
    )

    with pytest.raises(DocumentPathError):
        extract_document_text(
            str(outside_file),
            "txt",
            storage_root=tmp_path,
        )


def test_unsupported_file_type_fails(tmp_path):
    (tmp_path / "sample.csv").write_text(
        "a,b",
        encoding="utf-8",
    )

    with pytest.raises(UnsupportedDocumentTypeError):
        extract_document_text(
            "sample.csv",
            "csv",
            storage_root=tmp_path,
        )


def test_file_extension_mismatch_fails(tmp_path):
    (tmp_path / "sample.txt").write_text(
        "Some text",
        encoding="utf-8",
    )

    with pytest.raises(DocumentExtractionError):
        extract_document_text(
            "sample.txt",
            "pdf",
            storage_root=tmp_path,
        )
