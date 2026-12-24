# This service uses your existing PostgreSQL full-text search and Qdrant semantic search. It expands keyword-matched documents into MongoDB chunks, then combines both chunk rankings.
# Important: Our current PostgreSQL search index is document-level, not chunk-level. This implementation uses PostgreSQL to rank documents, then uses MongoDB and lexical overlap to rank their chunks. It does not claim to have a PostgreSQL chunk-level index.
import re
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings

from app.models.documents import Document

from app.repositories.document_search_repository import (
    search_documents,
)

from app.repositories.mongo.chunk_repository import (
    get_document_chunks,
)

from app.services.ai.retrieval_service import (
    retrieve_semantic_chunks,
)

from app.services.ai.graph_retrieval_service import (
    retrieve_graph_chunks,
)

from app.services.ai.rrf_service import (
    reciprocal_rank_fusion,
)


def _chunk_key(item: dict[str, Any]) -> str:
    return (
        f"{item['document_id']}:"
        f"{item['version']}:"
        f"{item['chunk_index']}"
    )


def _query_terms(query: str) -> set[str]:
    return {
        term.casefold()
        for term in re.findall(r"\w+", query)
        if len(term) > 1
    }


def _lexical_chunk_score(
    query_terms: set[str],
    chunk_text: str,
) -> int:
    """
    A lightweight chunk-level ordering signal.

    PostgreSQL FTS determines matching documents.
    This function helps prioritize their individual chunks.
    """

    # list of words
    chunk_terms = _query_terms(chunk_text)

    # Length of unique terms present in both the query and the chunk.
    return len(query_terms.intersection(chunk_terms))


def retrieve_keyword_chunks(
    db: Session,
    org_id: UUID,
    query: str,
) -> list[dict[str, Any]]:
    """
    Retrieve chunks from documents matched by PostgreSQL FTS.

    The existing PostgreSQL search index contains document-level
    extracted text, not individual MongoDB chunks.

    Therefore:
      1. PostgreSQL ranks matching documents.
      2. MongoDB provides chunks from those documents.
      3. Lexical overlap helps rank chunks within each document.
    """

    documents, _ = search_documents(
        db=db,
        org_id=org_id,
        query_text=query,
        limit=settings.rag_keyword_document_limit,
        offset=0,
    )

    query_terms = _query_terms(query)

    ranked_chunks: list[dict[str, Any]] = []

    for document_rank, document in enumerate(documents, start=1):

        document_id = document["document_id"]
        version = document["version"]

        chunks = get_document_chunks(
            org_id=org_id,
            document_id=document_id,
            version=version,
        )

        scored_chunks = []

        for chunk in chunks:

            text = chunk.get("text", "")

            if not text.strip():
                continue

            lexical_score = _lexical_chunk_score(
                query_terms=query_terms,
                chunk_text=text,
            )

            scored_chunks.append({
                "org_id": str(org_id),
                "document_id": str(document_id),
                "version": version,
                "chunk_index": chunk["chunk_index"],
                "mongo_chunk_id": str(chunk["_id"]),
                "text": text,
                "token_count": chunk.get("token_count", 0),
                "start_index": chunk.get("start_index"),
                "document_rank": document_rank,
                "lexical_score": lexical_score,
                "retrieval_source": "keyword",
            })

        # Prefer chunks with more query-term overlap.
        # Preserve chunk order as the tie-breaker.
        scored_chunks.sort(
            key=lambda item: (
                -item["lexical_score"],
                item["chunk_index"],
            )
        )

        ranked_chunks.extend(
            scored_chunks[:settings.rag_chunks_per_document]
        )

    return ranked_chunks[:settings.rag_candidate_limit]


def retrieve_hybrid_chunks(
    db: Session,
    org_id: UUID,
    query: str,
    use_graph: bool = True,
) -> list[dict[str, Any]]:
    """
    Retrieve semantic, keyword and graph candidates, then combine using RRF.
    """

    semantic_chunks = retrieve_semantic_chunks(
        query=query,
        org_id=org_id,
        limit=settings.rag_candidate_limit,
    )

    for chunk in semantic_chunks:
        chunk["retrieval_source"] = "semantic"

    keyword_chunks = retrieve_keyword_chunks(
        db=db,
        org_id=org_id,
        query=query,
    )

    graph_chunks = (
        retrieve_graph_chunks(query=query, org_id=org_id) if use_graph else []
    )

    fused_chunks = reciprocal_rank_fusion(
        ranked_lists=[
            semantic_chunks,
            keyword_chunks,
            graph_chunks,
        ],
        k=settings.rag_rrf_k,
    )

    # RRF keeps the first copy of a chunk, so re-attach graph facts.
    graph_facts = {_chunk_key(c): c["graph_facts"] for c in graph_chunks}
    for item in fused_chunks:
        if _chunk_key(item) in graph_facts:
            item["graph_facts"] = graph_facts[_chunk_key(item)]

    if not fused_chunks:
        return []

    # Verify current document version and organization ownership.
    document_ids = {
        UUID(item["document_id"])
        for item in fused_chunks
    }

    documents = db.scalars(
        select(Document).where(
            Document.org_id == org_id,
            Document.id.in_(document_ids),
            Document.status == "ready",
        )
    ).all()

    current_versions = {
        str(document.id): document.version
        for document in documents
    }

    titles = {
        str(document.id): document.title
        for document in documents
    }

    valid_chunks = []

    for item in fused_chunks:

        document_id = item["document_id"]

        if document_id not in current_versions:
            continue

        if item["version"] != current_versions[document_id]:
            continue

        item["title"] = titles[document_id]

        valid_chunks.append(item)

    return valid_chunks[:settings.rag_candidate_limit]