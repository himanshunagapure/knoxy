
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


FileType = Literal["pdf", "docx", "txt"]


# class DocumentCreate(BaseModel):
#     title: str = Field(min_length=1, max_length=255)
#     file_type: FileType
#     idempotency_key: str | None = Field(
#         default=None,
#         max_length=255,
#     )


class DocumentUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=255)


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    org_id: UUID
    title: str
    file_type: str
    status: str
    created_by: UUID
    created_at: datetime
    version: int


class DocumentListItem(DocumentResponse):
    """A document plus how far the AI pipeline has got."""

    # not_started | queued | processing | completed | failed | disabled | unknown
    embedding_status: str = "unknown"
    graph_status: str = "unknown"
    graph_chunks_done: int = 0
    graph_chunks_total: int = 0
    # ready | ready_without_graph | not_ready | unknown
    ai_assistant: str = "unknown"

