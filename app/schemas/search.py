from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class SearchResult(BaseModel):
    document_id: UUID
    title: str
    file_type: str
    version: int
    created_at: datetime
    rank: float
    snippet: str


class SearchResponse(BaseModel):
    query: str
    items: list[SearchResult]
    total: int
    limit: int
    offset: int
    has_next: bool