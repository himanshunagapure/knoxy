
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DocumentVersionCreate(BaseModel):
    storage_path: str = Field(min_length=1, max_length=1000)
    size_bytes: int = Field(gt=0)


class DocumentVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    version: int
    storage_path: str
    size_bytes: int
    created_by: UUID
    created_at: datetime
