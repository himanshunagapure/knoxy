"""Third retriever: chunks that state relationships near the question's entities."""
import logging
from uuid import UUID

from app.core.config import settings
from app.repositories.graph import graph_repository
from app.repositories.mongo.chunk_repository import get_chunks_by_mongo_ids
from app.services.ai.graph_text import normalize

logger = logging.getLogger(__name__)


def retrieve_graph_chunks(query: str, org_id: UUID) -> list[dict]:
    if not settings.graph_enabled:
        return []

    try:
        keys = graph_repository.find_entity_keys(str(org_id), normalize(query))
        if not keys:
            return []

        # chunk id -> facts stated in that chunk
        facts: dict[str, list[dict]] = {}
        nearest: dict[str, int] = {}
        for row in graph_repository.expand(str(org_id), keys):
            chunk_id = row["chunk_id"]
            fact = {k: row[k] for k in ("source", "relation", "target")}
            if fact not in facts.setdefault(chunk_id, []):
                facts[chunk_id].append(fact)
            nearest[chunk_id] = min(row["hops"], nearest.get(chunk_id, row["hops"]))

        ranked = sorted(facts, key=lambda c: (nearest[c], -len(facts[c])))
        ranked = ranked[:settings.graph_chunk_limit]
        if not ranked:
            return []

        stored = {
            str(c["_id"]): c
            for c in get_chunks_by_mongo_ids(org_id=org_id, mongo_chunk_ids=ranked)
        }
        return [
            {
                "org_id": str(org_id),
                "document_id": stored[i]["document_id"],
                "version": stored[i]["version"],
                "chunk_index": stored[i]["chunk_index"],
                "mongo_chunk_id": i,
                "text": stored[i]["text"],
                "retrieval_source": "graph",
                "graph_facts": facts[i][:8],
            }
            for i in ranked if i in stored
        ]

    except Exception:
        # Neo4j being down or paused must not break the assistant.
        logger.exception("Graph retrieval failed; continuing without it.")
        return []
