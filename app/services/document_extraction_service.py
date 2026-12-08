# This service will:
# 1. Resolve the document's stored relative path.
# 2. Ensure the resolved path remains inside Knoxy's storage directory.
# 3. Check that the file exists and its extension matches its declared type.
# 4. Extract text using the correct library.
# 5. Return the extracted text or raise a clear error.


from pathlib import Path
import logging
import zipfile

import pymupdf

from docx import Document as load_docx
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.core.config import settings


logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------

class DocumentExtractionError(Exception):
    """Base exception for document extraction failures."""


class UnsupportedDocumentTypeError(DocumentExtractionError):
    """Raised when the document type is not supported."""


class DocumentNotFoundError(DocumentExtractionError):
    """Raised when the stored document does not exist."""


class DocumentPathError(DocumentExtractionError):
    """Raised when a document path is invalid or unsafe."""


class EmptyDocumentError(DocumentExtractionError):
    """Raised when no extractable text is found."""


# ---------------------------------------------------------
# Supported file types
# ---------------------------------------------------------

SUPPORTED_EXTENSIONS = {
    "pdf": ".pdf",
    "docx": ".docx",
    "txt": ".txt",
}


# ---------------------------------------------------------
# Resolve and validate storage path
# ---------------------------------------------------------

def resolve_document_path(
    storage_path: str,
    storage_root: Path | None = None,
) -> Path:
    """
    Resolve a stored relative path safely.

    Prevents path traversal and access outside storage_root.
    """

    if not storage_path or not storage_path.strip():
        raise DocumentPathError("Document storage path is empty.")

    relative_path = Path(storage_path)

    # Stored paths must be relative.
    if relative_path.is_absolute():
        raise DocumentPathError(
            "Absolute document paths are not allowed."
        )

    # Reject traversal attempts.
    if ".." in relative_path.parts:
        raise DocumentPathError(
            "Document path contains an invalid traversal segment."
        )

    root = Path(
        storage_root if storage_root is not None else settings.storage_dir
    ).resolve()

    resolved_path = (root / relative_path).resolve()

    # Ensure the final path is still inside the storage directory.
    if not resolved_path.is_relative_to(root):
        raise DocumentPathError(
            "Document path points outside the storage directory."
        )

    if not resolved_path.exists() or not resolved_path.is_file():
        raise DocumentNotFoundError(
            "Stored document file was not found."
        )

    return resolved_path


# ---------------------------------------------------------
# Validate file type and extension
# ---------------------------------------------------------

def validate_document_type(
    file_path: Path,
    file_type: str,
) -> str:
    """
    Validate the declared file type against the actual extension.
    """

    normalized_type = file_type.lower().strip()

    expected_extension = SUPPORTED_EXTENSIONS.get(normalized_type)

    if expected_extension is None:
        raise UnsupportedDocumentTypeError(
            f"Unsupported document type: {file_type}"
        )

    actual_extension = file_path.suffix.lower()

    if actual_extension != expected_extension:
        raise DocumentExtractionError(
            "The document extension does not match its declared file type."
        )

    return normalized_type


# ---------------------------------------------------------
# TXT extraction
# ---------------------------------------------------------

def extract_txt(file_path: Path) -> str:
    """
    Extract text from a UTF-8 text file.
    """

    try:
        return file_path.read_text(encoding="utf-8-sig")

    except UnicodeDecodeError as exc:
        raise DocumentExtractionError(
            "TXT file must contain valid UTF-8 text."
        ) from exc

    except OSError as exc:
        raise DocumentExtractionError(
            "Unable to read TXT document."
        ) from exc


# ---------------------------------------------------------
# PDF extraction
# ---------------------------------------------------------

def extract_pdf(file_path: Path) -> str:
    """
    Extract text from every page of a PDF.
    """

    try:
        extracted_pages = []

        with pymupdf.open(file_path) as pdf_document:

            if pdf_document.is_encrypted:
                raise DocumentExtractionError(
                    "Encrypted PDF documents are not supported."
                )

            for page_number, page in enumerate(pdf_document, start=1):

                page_text = page.get_text(
                    "text",
                    sort=True,
                )

                if page_text.strip():
                    extracted_pages.append(
                        f"\n[Page {page_number}]\n{page_text}"
                    )

        return "\n".join(extracted_pages).strip()

    except DocumentExtractionError:
        raise

    except Exception as exc:
        logger.exception(
            "PDF extraction failed for %s",
            file_path.name,
        )

        raise DocumentExtractionError(
            "Unable to extract text from PDF document."
        ) from exc


# ---------------------------------------------------------
# DOCX extraction
# ---------------------------------------------------------

def extract_docx(file_path: Path) -> str:
    """
    Extract paragraphs and table content from a DOCX document.

    The body elements are traversed in document order so that
    paragraphs and tables are not unnecessarily separated.
    """

    try:
        document = load_docx(file_path)
        extracted_content = []

        for element in document.element.body.iterchildren():

            # Paragraph
            if element.tag == qn("w:p"):
                paragraph = Paragraph(
                    element,
                    document,
                )

                paragraph_text = paragraph.text.strip()

                if paragraph_text:
                    extracted_content.append(paragraph_text)

            # Table
            elif element.tag == qn("w:tbl"):
                table = Table(
                    element,
                    document,
                )

                for row in table.rows:
                    cell_values = [
                        cell.text.strip()
                        for cell in row.cells
                    ]

                    row_text = " | ".join(
                        value for value in cell_values if value
                    )

                    if row_text:
                        extracted_content.append(row_text)

        return "\n".join(extracted_content).strip()

    except Exception as exc:
        logger.exception(
            "DOCX extraction failed for %s",
            file_path.name,
        )

        raise DocumentExtractionError(
            "Unable to extract text from DOCX document."
        ) from exc


# ---------------------------------------------------------
# Main extraction function
# ---------------------------------------------------------

def extract_document_text(
    storage_path: str,
    file_type: str,
    storage_root: Path | None = None,
) -> str:
    """
    Main entry point for document text extraction.

    Args:
        storage_path: Relative path stored in PostgreSQL.
        file_type: pdf, docx or txt.
        storage_root: Optional storage root, mainly useful for tests.

    Returns:
        Extracted plain text.
    """

    file_path = resolve_document_path(
        storage_path=storage_path,
        storage_root=storage_root,
    )

    normalized_type = validate_document_type(
        file_path=file_path,
        file_type=file_type,
    )

    if normalized_type == "pdf":
        extracted_text = extract_pdf(file_path)

    elif normalized_type == "docx":
        extracted_text = extract_docx(file_path)

    elif normalized_type == "txt":
        extracted_text = extract_txt(file_path)

    else:
        # Defensive check; supported types are validated above.
        raise UnsupportedDocumentTypeError(
            f"Unsupported document type: {normalized_type}"
        )

    extracted_text = extracted_text.strip()

    if not extracted_text:
        raise EmptyDocumentError(
            "No extractable text was found in the document. "
            "The document may be empty or scanned."
        )

    logger.info(
        "Document text extraction completed: file=%s, type=%s, characters=%d",
        file_path.name,
        normalized_type,
        len(extracted_text),
    )

    return extracted_text
