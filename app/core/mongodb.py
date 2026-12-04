
from pymongo import MongoClient, ASCENDING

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
        [("document_id", ASCENDING)],
        unique=True,
        name="uq_processing_results_document_id",
    )

    print("MongoDB indexes created successfully!")


def close_mongodb():
    """Close the MongoDB client."""
    mongo_client.close()
