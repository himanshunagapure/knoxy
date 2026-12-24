"""Queue graph jobs for documents that were uploaded before the graph existed."""
from sqlalchemy import select

from app.core.postgres import SessionLocal
from app.models import Document
from app.services.graph_job_service import enqueue_document_graph


def main():
    with SessionLocal() as db:
        documents = db.scalars(select(Document).where(Document.status == "ready")).all()
    queued = sum(
        enqueue_document_graph(d.org_id, d.id, d.version) for d in documents
    )
    print(f"Queued {queued} of {len(documents)} documents.")


if __name__ == "__main__":
    main()
