'''
This version:
1. Authorizes the user before retrieval.
2. Checks organization IDs on every retrieved candidate.
3. Filters candidates using the configured reranker threshold.
4. Builds context using the new context builder.
5. Sends only context-included chunks to Gemini.
6. Validates citations against the actual source IDs.
7. Logs operation metadata without logging document contents.
8. Returns a safe answer if nothing passes the relevance threshold.
'''
import logging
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

from app.services.ai.context_service import build_llm_context

from app.services.ai.citation_service import (
    validate_answer_citations,
)

from app.services.ai.llm_service import (
    generate_grounded_answer,
    LLMConfigurationError,
    LLMGenerationError,
)

logger = logging.getLogger(__name__)


class AssistantError(RuntimeError):
    pass


NO_ANSWER = (
    "I could not find sufficiently relevant information in the "
    "documents available to your organization."
)

import re


def extract_citations_used(
    answer: str,
    source_count: int,
) -> list[int]:
    """
    Extract valid citation numbers from an answer.

    Examples:
        [S1]       -> [1]
        [S1, S2]   -> [1, 2]

    Invalid source numbers and zero are ignored.
    """

    if not answer or source_count <= 0:
        return []

    citations = set()

    pattern = r"\[([^\]]+)\]"

    for match in re.finditer(pattern, answer):
        content = match.group(1)

        for number in re.findall(r"S(\d+)", content):
            citation_number = int(number)

            if 1 <= citation_number <= source_count:
                citations.add(citation_number)

    return sorted(citations)

def ask_organization_assistant(
    db: Session,
    org_id: UUID,
    current_user: User,
    question: str,
    request_id: str | None = None,
    use_graph: bool = True,
) -> dict[str, Any]:

    normalized_question = " ".join(question.split())

    if not normalized_question:
        raise ValueError("Question must not be empty.")

    if len(normalized_question) > 2000:
        raise ValueError("Question cannot exceed 2000 characters.")

    # 1. Authorization must happen before organization data retrieval.
    authorize_organization_action(
        db=db,
        org_id=org_id,
        current_user=current_user,
        permission="documents:search",
    )

    try:
        # 2. Hybrid retrieval: Qdrant + PostgreSQL FTS.
        candidates = retrieve_hybrid_chunks(
            db=db,
            org_id=org_id,
            query=normalized_question,
            use_graph=use_graph,
        )

        if not candidates:
            return _empty_response(normalized_question, 0)

        # 3. Defense-in-depth tenant isolation.
        organization_id = str(org_id)

        tenant_candidates = []

        for candidate in candidates:
            candidate_org = str(candidate.get("org_id", ""))

            if candidate_org != organization_id:
                logger.error(
                    "Cross-organization retrieval result rejected."
                )
                continue

            tenant_candidates.append(candidate)

        if not tenant_candidates:
            return _empty_response(
                normalized_question,
                len(candidates),
            )

        # 4. Rerank candidates.
        reranked_chunks = rerank_chunks(
            query=normalized_question,
            chunks=tenant_candidates,
        )

        # 5. Remove candidates below the configured relevance threshold.
        relevant_chunks = [
            chunk
            for chunk in reranked_chunks
            if chunk["reranker_score"] >= settings.rag_min_reranker_score
        ]

        selected_chunks = _select_chunks(reranked_chunks, relevant_chunks)

        if not selected_chunks:
            logger.info(
                "Assistant found no sufficiently relevant chunks.",
                extra={
                    "org_id": str(org_id),
                    "request_id": request_id,
                    "candidate_count": len(candidates),
                    "relevant_count": 0,
                },
            )

            return _empty_response(
                normalized_question,
                len(candidates),
            )

        # 6. Build the exact context sent to Gemini.
        context, included_chunks = build_llm_context(
            selected_chunks
        )

        if not included_chunks or not context.strip():
            return _empty_response(
                normalized_question,
                len(candidates),
            )

        # 7. Generate grounded answer.
        answer = generate_grounded_answer(
            question=normalized_question,
            context_chunks=included_chunks,
        )

        # 8. Build source metadata from exactly the included chunks.
        sources = []

        for chunk in included_chunks:
            sources.append({
                "citation_id": chunk["citation_id"],
                "document_id": chunk["document_id"],
                "title": chunk["title"],
                "version": chunk["version"],
                "chunk_index": chunk["chunk_index"],
                "reranker_score": chunk["reranker_score"],
                "retrieval_sources": chunk["retrieval_sources"],
            })

        # Relationships that were actually sent to the model.
        graph_facts = [
            {**fact, "citation_id": chunk["citation_id"]}
            for chunk in included_chunks
            for fact in chunk.get("graph_facts", [])
        ]

        valid_source_ids = {
            source["citation_id"]
            for source in sources
        }

        # 9. Validate generated citations.
        citation_result = validate_answer_citations(
            answer=answer,
            valid_source_ids=valid_source_ids,
        )

        # if (
        #     settings.rag_require_citations
        #     and citation_result["claim_sentence_count"] > 0
        #     and citation_result["citation_coverage"] == 0
        # ):
        #     logger.warning(
        #         "Assistant answer has no detected citations. org_id=%s",
        #         org_id,
        #     )

        # Require at least one valid citation when the answer
        # contains claim-like sentences.
        if (
            settings.rag_require_citations
            and citation_result["claim_sentence_count"] > 0
            and not citation_result["citations_used"]
        ):
            logger.warning(
                "Assistant answer rejected because it contained ",
                extra={
                    "org_id": str(org_id),
                    "request_id": request_id,
                    "candidate_count": len(candidates),
                    "relevant_count": len(relevant_chunks),
                    "source_count": len(sources),
                    "citation_valid": citation_result["citation_valid"],
                    "citation_coverage": citation_result["citation_coverage"],
                },
            )

            return {
                "question": normalized_question,
                "answer": (
                    "I found potentially relevant documents, but "
                    "could not generate an answer with valid source "
                    "references. Please try rephrasing your question."
                ),
                "sources": sources,
                "graph_facts": graph_facts,
                "citations_used": [],
                "retrieved_count": len(candidates),
                "relevant_count": len(relevant_chunks),
                "citation_valid": citation_result["citation_valid"],
                "invalid_citations": citation_result["invalid_citations"],
                "citation_coverage": citation_result["citation_coverage"],
            }

        if citation_result["invalid_citations"]:
            logger.warning(
                "Assistant generated invalid citation references. ",
                extra={
                    "org_id": str(org_id),
                    "request_id": request_id,
                    "candidate_count": len(candidates),
                    "relevant_count": len(relevant_chunks),
                    "source_count": len(sources),
                    "citation_valid": citation_result["citation_valid"],
                    "citation_coverage": citation_result["citation_coverage"],
                },
            )

        # 10. Log useful operational metadata.
        logger.info(
            "Assistant request completed.",
            extra={
                "org_id": str(org_id),
                "request_id": request_id,
                "candidate_count": len(candidates),
                "relevant_count": len(relevant_chunks),
                "source_count": len(sources),
                "citation_valid": citation_result["citation_valid"],
                "citation_coverage": citation_result["citation_coverage"],
            },
        )

        return {
            "question": normalized_question,
            "answer": citation_result["answer"],
            "sources": sources,
            "graph_facts": graph_facts,
            "citations_used": citation_result["citations_used"],
            "retrieved_count": len(candidates),
            "relevant_count": len(relevant_chunks),
            "citation_valid": citation_result["citation_valid"],
            "invalid_citations": citation_result["invalid_citations"],
            "citation_coverage": citation_result["citation_coverage"],
        }

    except (
        OrganizationAccessDenied,
        OrganizationPermissionDenied,
        LLMConfigurationError,
        LLMGenerationError,
        RerankerError,
        ValueError,
    ):
        raise

    except Exception as exc:
        logger.exception(
            "Assistant request failed.",
            extra={
                "org_id": str(org_id),
                "request_id": request_id,
            },
        )

        raise AssistantError(
            "The knowledge assistant could not process this question."
        ) from exc


def _select_chunks(reranked: list[dict], relevant: list[dict]) -> list[dict]:
    """
    Top relevant chunks, keeping a few slots for graph hits. A linking chunk
    can score low on its own, so reserved hits skip the score threshold.
    """
    limit = settings.rag_result_limit
    reserved = [
        c for c in reranked if "graph" in c.get("retrieval_sources", [])
    ][:min(settings.graph_reserved_slots, limit)]
    others = [c for c in relevant if c not in reserved]
    return others[:limit - len(reserved)] + reserved


def _empty_response(
    question: str,
    retrieved_count: int,
) -> dict[str, Any]:
    """Return a safe response when no relevant context is available."""

    return {
        "question": question,
        "answer": NO_ANSWER,
        "sources": [],
        "graph_facts": [],
        "citations_used": [],
        "retrieved_count": retrieved_count,
        "relevant_count": 0,
        "citation_valid": True,
        "invalid_citations": [],
        "citation_coverage": 0.0,
    }
