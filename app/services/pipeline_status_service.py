"""How far each document has got through the AI pipeline."""
import logging
from uuid import UUID

from app.core.config import settings
from app.core.mongodb import get_mongo_collection
from app.schemas.document import DocumentListItem

logger = logging.getLogger(__name__)


def _jobs(collection: str, org_id: UUID, document_ids: list[str]) -> dict:
    rows = get_mongo_collection(collection).find({
        "org_id": str(org_id),
        "document_id": {"$in": document_ids},
    })
    return {(row["document_id"], row["version"]): row for row in rows}


def embedding_status(row: dict | None) -> str:
    if row is None:
        return "not_started"
    return "queued" if row["status"] == "pending" else row["status"]


def graph_status(row: dict | None) -> str:
    if not settings.graph_enabled:
        return "disabled"
    return row["status"] if row else "not_started"


def ai_assistant_status(document_status: str, embedding: str, graph: str) -> str:
    """The assistant answers from embeddings; the graph is an extra."""
    if document_status != "ready" or embedding != "completed":
        return "not_ready"
    if graph in ("completed", "disabled"):
        return "ready"
    return "ready_without_graph"


def add_pipeline_status(org_id: UUID, documents) -> list[dict]:
    items = [DocumentListItem.model_validate(d).model_dump() for d in documents]
    if not items:
        return items

    ids = [str(item["id"]) for item in items]
    try:
        embeddings = _jobs("embedding_jobs", org_id, ids)
        graphs = _jobs("graph_jobs", org_id, ids) if settings.graph_enabled else {}
    except Exception:
        # Status is extra information; never break the document list.
        logger.exception("Could not load pipeline status.")
        return items  # defaults to "unknown"

    for item in items:
        key = (str(item["id"]), item["version"])
        graph_row = graphs.get(key)
        embedding = embedding_status(embeddings.get(key))
        graph = graph_status(graph_row)
        item["embedding_status"] = embedding
        item["graph_status"] = graph
        item["graph_chunks_done"] = (graph_row or {}).get("chunks_done", 0)
        item["graph_chunks_total"] = (graph_row or {}).get("chunks_total", 0)
        item["ai_assistant"] = ai_assistant_status(item["status"], embedding, graph)
    return items
