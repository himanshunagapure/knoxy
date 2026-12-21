
from uuid import UUID

from pydantic import BaseModel, Field


class AssistantAskRequest(BaseModel):
    question: str = Field(
        min_length=2,
        max_length=2000,
        description="Question to ask the organization knowledge assistant.",
    )


class AssistantSource(BaseModel):
    citation_id: str
    document_id: UUID
    title: str
    version: int
    chunk_index: int
    reranker_score: float
    retrieval_sources: list[str]


class AssistantAskResponse(BaseModel):
    question: str
    answer: str
    sources: list[AssistantSource]

    citations_used: list[int] = Field(default_factory=list)

    retrieved_count: int
    relevant_count: int

    citation_valid: bool
    invalid_citations: list[str] = Field(default_factory=list)
    citation_coverage: float
