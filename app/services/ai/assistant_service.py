
import logging
import re
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.user import User

from app.services.authorization_service import (
    authorize_organization_action,
    OrganizationAccessDenied,
    OrganizationPermissionDenied,
)

from app.services.ai.hybrid_retrieval_service import (
    retrieve_hybrid_chunks,
)

from app.services.ai.reranker_service import (
    rerank_chunks,
    RerankerError,
)

from app.services.ai.llm_service import (
    generate_grounded_answer,
    LLMConfigurationError,
    LLMGenerationError,
)

logger = logging.getLogger(__name__)


class AssistantError(RuntimeError):
    """Raised when the knowledge assistant encounters an unexpected error."""

    pass


def extract_citations_used(
    answer: str,
    source_count: int,
) -> list[int]:
    """
    Extract valid source numbers from Gemini's answer.

    Supported citation formats:
        [S1]
        [S1, S2]
        [S1, S2, S3]

    Invalid source references are ignored.
    """

    citations = set()

    # Find all citation groups inside square brackets.
    citation_groups = re.findall(r"\[([^\]]*)\]", answer)

    for group in citation_groups:

        # Extract source numbers such as S1, S2, S3.
        source_numbers = re.findall(
            r"\bS(\d+)\b",
            group,
        )

        for number in source_numbers:
            citation_number = int(number)

            # Only accept references to sources that actually exist.
            if 1 <= citation_number <= source_count:
                citations.add(citation_number)

    return sorted(citations)


def ask_organization_assistant(
    db: Session,
    org_id: UUID,
    current_user: User,
    question: str,
) -> dict[str, Any]:
    """
    Complete RAG pipeline for one organization.

    Flow:
        Authorization
        -> Hybrid retrieval
        -> RRF
        -> Reranking
        -> Context construction
        -> Gemini
        -> Citation extraction
        -> Source response
    """

    normalized_question = " ".join(question.split())

    if not normalized_question:
        raise ValueError("Question must not be empty.")

    if len(normalized_question) > 2000:
        raise ValueError("Question cannot exceed 2000 characters.")

    # 1. Authorize before accessing organization data.
    authorize_organization_action(
        db=db,
        org_id=org_id,
        current_user=current_user,
        permission="documents:search",
    )

    try:
        # 2. Retrieve semantic and keyword candidates.
        candidates = retrieve_hybrid_chunks(
            db=db,
            org_id=org_id,
            query=normalized_question,
        )

        # No relevant documents found.
        if not candidates:
            return {
                "question": normalized_question,
                "answer": (
                    "I could not find relevant information in the "
                    "documents available to your organization."
                ),
                "sources": [],
                "citations_used": [],
                "retrieved_count": 0,
            }

        # 3. Rerank retrieved candidates.
        reranked_chunks = rerank_chunks(
            query=normalized_question,
            chunks=candidates,
        )

        # Select the highest-ranked chunks.
        selected_chunks = reranked_chunks[
            :settings.rag_result_limit
        ]

        if not selected_chunks:
            return {
                "question": normalized_question,
                "answer": (
                    "I could not find relevant information in the "
                    "documents available to your organization."
                ),
                "sources": [],
                "citations_used": [],
                "retrieved_count": len(candidates),
            }

        # 4. Generate an answer using retrieved context.
        answer = generate_grounded_answer(
            question=normalized_question,
            context_chunks=selected_chunks,
        )

        # 5. Build source references.
        sources = []

        for index, chunk in enumerate(selected_chunks, start=1):
            sources.append({
                "citation_id": f"S{index}",
                "document_id": chunk["document_id"],
                "title": chunk["title"],
                "version": chunk["version"],
                "chunk_index": chunk["chunk_index"],
                "reranker_score": chunk["reranker_score"],
                "retrieval_sources": chunk["retrieval_sources"],
            })

        # 6. Extract citations actually mentioned in Gemini's answer.
        citations_used = extract_citations_used(
            answer=answer,
            source_count=len(sources),
        )

        return {
            "question": normalized_question,
            "answer": answer,
            "sources": sources,
            "citations_used": citations_used,
            "retrieved_count": len(candidates),
        }

    except (
        OrganizationAccessDenied,
        OrganizationPermissionDenied,
        LLMConfigurationError,
        LLMGenerationError,
        RerankerError,
        ValueError,
    ):
        # Preserve known exceptions so the API can handle them correctly.
        raise

    except Exception as exc:
        logger.exception(
            "Assistant request failed for organization %s",
            org_id,
        )

        raise AssistantError(
            "The knowledge assistant could not process this question."
        ) from exc
