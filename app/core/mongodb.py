
from pymongo import MongoClient, ASCENDING
from uuid import UUID
from app.core.config import settings


# Create MongoDB client
mongo_client = MongoClient(
    settings.mongodb_url,
    serverSelectionTimeoutMS=5000,
)

# Select the Knoxy database
mongo_db = mongo_client[settings.mongodb_database]


def ping_mongodb():
    """Check whether MongoDB is reachable."""
    return mongo_client.admin.command("ping")


def create_mongodb_indexes():
    """Create the required collections and indexes."""

    # Indexes for extracted document chunks
    mongo_db["chunks"].create_index(
        [
            ("org_id", ASCENDING),
            ("document_id", ASCENDING),
            ("version", ASCENDING),
            ("chunk_index", ASCENDING),
        ],
        unique=True,
        name="uq_chunks_org_document_version_index",
    )

    # Index for document processing results
    mongo_db["processing_results"].create_index(
        [("org_id", ASCENDING),("document_id", ASCENDING)],
        unique=True,
        name="uq_processing_results_document_id",
    )

    print("MongoDB indexes created successfully!")

def get_document_chunks(
    org_id: UUID,
    document_id: UUID,
    version: int | None = None,
):
    """Retrieve chunks belonging to one organization and document."""

    query = {
        "org_id": str(org_id),
        "document_id": str(document_id),
    }

    if version is not None:
        query["version"] = version

    return list(
        mongo_db["chunks"].find(query).sort("chunk_index", ASCENDING)
    )


def insert_document_chunks(
    org_id: UUID,
    document_id: UUID,
    version: int,
    chunks: list[dict],
):
    """Insert chunks with organization and document identifiers."""

    documents = []

    for index, chunk in enumerate(chunks):
        documents.append({
            **chunk,
            "org_id": str(org_id),
            "document_id": str(document_id),
            "version": version,
            "chunk_index": index,
        })

    if not documents:
        return None

    return mongo_db["chunks"].insert_many(documents)


def delete_document_chunks(
    org_id: UUID,
    document_id: UUID,
):
    """Delete chunks only for the specified organization/document."""

    return mongo_db["chunks"].delete_many({
        "org_id": str(org_id),
        "document_id": str(document_id),
    })


def save_processing_result(
    org_id: UUID,
    document_id: UUID,
    result: dict,
):
    """Save processing output under the correct organization."""

    return mongo_db["processing_results"].update_one(
        {
            "org_id": str(org_id),
            "document_id": str(document_id),
        },
        {
            "$set": {
                **result,
                "org_id": str(org_id),
                "document_id": str(document_id),
            }
        },
        upsert=True,
    )


def get_processing_result(
    org_id: UUID,
    document_id: UUID,
):
    """Retrieve processing output for one organization/document."""

    return mongo_db["processing_results"].find_one({
        "org_id": str(org_id),
        "document_id": str(document_id),
    })

def close_mongodb():
    """Close the MongoDB client."""
    mongo_client.close()
