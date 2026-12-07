# This file handles the actual physical storage of uploaded files.
# Responsibilities:
# - Accept uploaded files.
# - Check their size while reading.
# - Validate file content.
# - Generate safe filenames.
# - Store files under organization-specific directories.
# - Delete files if a later database operation fails.

import shutil
import uuid
import zipfile

from pathlib import Path
from typing import BinaryIO

from fastapi import UploadFile

from app.core.config import settings


MAX_UPLOAD_SIZE = settings.max_upload_size

ALLOWED_EXTENSIONS = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".txt": "txt",
}


class FileValidationError(Exception):
    pass


def validate_file_content(
    file_path: Path,
    file_type: str,
) -> None:
    """
    Validate file content rather than trusting
    only the extension supplied by the client.
    """

    with file_path.open("rb") as file:
        header = file.read(8)

    if file_type == "pdf":
        if not header.startswith(b"%PDF-"):
            raise FileValidationError(
                "Invalid PDF file content."
            )

    elif file_type == "docx":
        if not header.startswith(b"PK"):
            raise FileValidationError(
                "Invalid DOCX file content."
            )

        try:
            with zipfile.ZipFile(file_path) as archive:
                if "[Content_Types].xml" not in archive.namelist():
                    raise FileValidationError(
                        "Invalid DOCX document."
                    )

                if "word/document.xml" not in archive.namelist():
                    raise FileValidationError(
                        "Invalid DOCX document."
                    )

        except zipfile.BadZipFile as exc:
            raise FileValidationError(
                "Invalid DOCX file."
            ) from exc

    elif file_type == "txt":
        try:
            with file_path.open("r", encoding="utf-8") as file:
                for line in file:
                    pass
        except UnicodeDecodeError as exc:
            raise FileValidationError(
                "TXT files must contain valid UTF-8 text."
            ) from exc


async def save_uploaded_file(
    upload_file: UploadFile,
    org_id: uuid.UUID,
    document_id: uuid.UUID,
) -> tuple[str, int]:

    original_filename = upload_file.filename or ""

    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise FileValidationError(
            "Only PDF, DOCX and TXT files are allowed."
        )

    file_type = ALLOWED_EXTENSIONS[extension]

    # Never use the original filename as a storage path.
    safe_filename = f"{uuid.uuid4().hex}{extension}"

    directory = (
        settings.storage_dir
        / str(org_id)
        / str(document_id)
    )

    directory.mkdir(parents=True, exist_ok=True)

    destination = directory / safe_filename
    temporary_path = directory / f"{safe_filename}.tmp"

    total_size = 0

    try:
        with temporary_path.open("wb") as destination_file:

            while True:
                chunk = await upload_file.read(1024 * 1024)

                if not chunk:
                    break

                total_size += len(chunk)

                if total_size > MAX_UPLOAD_SIZE:
                    raise FileValidationError(
                        "File size cannot exceed 20 MB."
                    )

                destination_file.write(chunk)

        if total_size == 0:
            raise FileValidationError(
                "Uploaded file cannot be empty."
            )

        validate_file_content(
            temporary_path,
            file_type,
        )

        temporary_path.replace(destination)

        # Store a relative path in PostgreSQL.
        storage_path = str(
            destination.relative_to(settings.storage_dir)
        )

        return storage_path, total_size

    except Exception:
        temporary_path.unlink(missing_ok=True)
        destination.unlink(missing_ok=True)
        raise

    finally:
        await upload_file.close()


def delete_stored_file(storage_path: str) -> None:
    """
    Delete a stored file safely.
    """

    root = settings.storage_dir.resolve()
    target = (root / storage_path).resolve()

    if not target.is_relative_to(root):
        raise ValueError("Invalid storage path.")

    target.unlink(missing_ok=True)

    # Remove empty parent directories where possible.
    parent = target.parent

    while parent != root:
        try:
            parent.rmdir()
        except OSError:
            break

        parent = parent.parent
