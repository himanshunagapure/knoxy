'''
This worker will:
1. Validate the job payload.
2. Confirm the document version exists in PostgreSQL.
3. Read its chunks from MongoDB.
4. Generate BGE-M3 embeddings.
5. Store vectors in Qdrant.
6. Update embedding status.
7. Clean up partial vector writes if indexing fails.

Important: We generate the embeddings before deleting the old vectors. If model inference fails, the previous vector index remains available. If Qdrant insertion fails partway through, we remove the partial replacement and let RQ retry
'''


import logging
from uuid import UUID

from app.core.config import settings
from app.core.postgres import SessionLocal

from app.repositories.document_processing_repository import (
    get_document_processing_context,
)

from app.repositories.mongo.chunk_repository import (
    get_document_chunks,
)

from app.repositories.mongo.embedding_job_repository import (
    update_embedding_job,
)

from app.repositories.vector.qdrant_repository import (
    upsert_chunk_vectors,
    delete_document_version_vectors,
    count_document_vectors,
)

from app.services.ai.embedding_service import embed_texts

logger = logging.getLogger(__name__)


class EmbeddingPayloadError(ValueError):
    pass


def _parse_payload(payload: dict) -> tuple[UUID, UUID, int]:
    if not isinstance(payload, dict):
        raise EmbeddingPayloadError(
            "Embedding payload must be an object."
        )

    try:
        org_id = UUID(str(payload["org_id"]))
        document_id = UUID(str(payload["document_id"]))
        version = int(payload["version"])

    except (KeyError, TypeError, ValueError) as exc:
        raise EmbeddingPayloadError(
            "Payload must contain valid org_id, document_id and version."
        ) from exc

    if version < 1:
        raise EmbeddingPayloadError(
            "Document version must be >= 1."
        )

    return org_id, document_id, version


def process_document_embeddings(payload: dict) -> dict:
    """
    Generate and store embeddings for one document version.

    MongoDB remains the source of truth for chunk text.
    Qdrant stores vectors and chunk metadata.
    """

    org_id, document_id, version = _parse_payload(payload)

    update_embedding_job(
        org_id=org_id,
        document_id=document_id,
        version=version,
        status="processing",
        details={
            "model_name": settings.embedding_model_name,
            "error": None,
        },
    )

    try:
        # 1. Verify document/version against PostgreSQL.
        with SessionLocal() as db:
            context = get_document_processing_context(
                db=db,
                org_id=org_id,
                document_id=document_id,
                version=version,
            )

        if context is None:
            raise LookupError(
                "Document version does not exist in this organization."
            )

        if context["document_status"] != "ready":
            raise ValueError(
                "Document must be ready before embedding."
            )

        # 2. Retrieve original chunks from MongoDB.
        chunks = get_document_chunks(
            org_id=org_id,
            document_id=document_id,
            version=version,
        )

        if not chunks:
            raise ValueError(
                "No MongoDB chunks found for this document version."
            )

        chunks = sorted(
            chunks,
            key=lambda chunk: chunk["chunk_index"],
        )

        texts = [
            chunk["text"]
            for chunk in chunks
        ]

        # 3. Generate embeddings in batches.
        vectors = []

        batch_size = settings.embedding_batch_size

        for start in range(0, len(texts), batch_size):
            batch_texts = texts[start:start + batch_size]

            batch_vectors = embed_texts(batch_texts)

            vectors.extend(batch_vectors)

        if len(vectors) != len(chunks):
            raise RuntimeError(
                "Generated embedding count does not match chunk count."
            )

        # 4. Replace previous vectors only after all new
        # embeddings have been generated successfully.
        delete_document_version_vectors(
            org_id=org_id,
            document_id=document_id,
            version=version,
        )

        try:
            # 5. Insert vectors in Qdrant batches.
            for start in range(0, len(chunks), batch_size):
                batch_chunks = chunks[start:start + batch_size]
                batch_vectors = vectors[start:start + batch_size]

                vector_records = []

                for chunk, vector in zip(
                    batch_chunks,
                    batch_vectors,
                ):
                    vector_records.append({
                        "chunk_index": chunk["chunk_index"],
                        "vector": vector,
                        "mongo_chunk_id": str(chunk["_id"]),
                    })

                upsert_chunk_vectors(
                    org_id=org_id,
                    document_id=document_id,
                    version=version,
                    chunks=vector_records,
                )

        except Exception:
            # Remove partial writes so semantic search does
            # not return an incomplete document version.
            delete_document_version_vectors(
                org_id=org_id,
                document_id=document_id,
                version=version,
            )
            raise

        # 6. Verify indexed vector count.
        indexed_count = count_document_vectors(
            org_id=org_id,
            document_id=document_id,
            version=version,
        )

        if indexed_count != len(chunks):
            delete_document_version_vectors(
                org_id=org_id,
                document_id=document_id,
                version=version,
            )

            raise RuntimeError(
                f"Expected {len(chunks)} vectors, "
                f"found {indexed_count}."
            )

        # 7. Mark embedding job completed.
        update_embedding_job(
            org_id=org_id,
            document_id=document_id,
            version=version,
            status="completed",
            details={
                "model_name": settings.embedding_model_name,
                "indexed_chunks": indexed_count,
                "error": None,
            },
        )

        logger.info(
            "Embedding completed: org=%s document=%s "
            "version=%s chunks=%s",
            org_id,
            document_id,
            version,
            indexed_count,
        )

        return {
            "status": "completed",
            "org_id": str(org_id),
            "document_id": str(document_id),
            "version": version,
            "indexed_chunks": indexed_count,
            "model_name": settings.embedding_model_name,
        }

    except Exception:
        logger.exception(
            "Embedding failed: org=%s document=%s version=%s",
            org_id,
            document_id,
            version,
        )
        raise


def on_embedding_failure(
    job,
    connection,
    exception_type,
    exception_value,
    traceback,
):
    """
    Called by RQ after embedding retries are exhausted.
    """

    try:
        payload = job.args[0] if job.args else {}

        org_id, document_id, version = _parse_payload(payload)

        update_embedding_job(
            org_id=org_id,
            document_id=document_id,
            version=version,
            status="failed",
            details={
                "error": str(exception_value)[:4000],
            },
        )

        logger.error(
            "Embedding job permanently failed: document=%s version=%s",
            document_id,
            version,
        )

    except Exception:
        logger.exception(
            "Could not record embedding job failure."
        )
        raise
