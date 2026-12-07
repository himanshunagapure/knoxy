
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
