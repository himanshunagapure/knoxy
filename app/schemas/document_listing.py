from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.document import DocumentListItem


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
    items: list[DocumentListItem]
    total: int
    limit: int
    offset: int
    has_next: bool


class DocumentCursorListResponse(BaseModel):
    items: list[DocumentListItem]
    next_cursor: str | None
    has_more: bool