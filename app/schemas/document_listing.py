from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.document import DocumentResponse


DocumentStatus = Literal[
    "pending",
    "processing",
    "ready",
    "failed",
]

DocumentFileType = Literal[
    "pdf",
    "docx",
    "txt",
]


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
    total: int
    limit: int
    offset: int
    has_next: bool


class DocumentCursorListResponse(BaseModel):
    items: list[DocumentResponse]
    next_cursor: str | None
    has_more: bool