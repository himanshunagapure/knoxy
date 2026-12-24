
from pymongo import MongoClient, ASCENDING
from pymongo.database import Database

from app.core.config import settings


# ---------------------------------------------------------
# MongoDB connection
# ---------------------------------------------------------

mongo_client = MongoClient(
    settings.mongodb_url,
    serverSelectionTimeoutMS=5000,
)

mongo_db: Database = mongo_client[settings.mongodb_database]


# ---------------------------------------------------------
# MongoDB health check
# ---------------------------------------------------------

def ping_mongodb() -> dict:
    """Check whether MongoDB is reachable."""

    return mongo_client.admin.command("ping")


# ---------------------------------------------------------
# Collection access
# ---------------------------------------------------------

def get_mongo_collection(collection_name: str):
    """
    Return a MongoDB collection.

    Database operations themselves belong in repositories.
    """

    allowed_collections = {
        "chunks",
        "processing_results",
        "dead_letters",
        "embedding_jobs",
        "graph_jobs",
    }

    if collection_name not in allowed_collections:
        raise ValueError(
            f"Unsupported MongoDB collection: {collection_name}"
        )

    return mongo_db[collection_name]


# ---------------------------------------------------------
# MongoDB indexes
# ---------------------------------------------------------

def _ensure_unique_index(
    collection_name: str,
    keys: list[tuple[str, int]],
    index_name: str,
) -> None:
    """
    Create a unique index if an equivalent unique index
    does not already exist.

    Reuses an existing index even if it has a different name.
    """

    collection = mongo_db[collection_name]
    expected_keys = list(keys)

    existing_indexes = list(collection.list_indexes())

    for index in existing_indexes:
        existing_keys = list(index["key"].items())

        if existing_keys == expected_keys:

            if index.get("unique") is not True:
                raise RuntimeError(
                    f"Existing index '{index['name']}' on "
                    f"{collection_name} has the expected keys "
                    "but is not unique. Review it before proceeding."
                )

            print(
                f"Existing unique index reused: "
                f"{collection_name}.{index['name']}"
            )
            return

    collection.create_index(
        keys,
        unique=True,
        name=index_name,
    )

    print(
        f"Created unique index: "
        f"{collection_name}.{index_name}"
    )


def create_mongodb_indexes() -> None:
    """Create required MongoDB indexes."""

    # Chunks collection
    _ensure_unique_index(
        collection_name="chunks",
        keys=[
            ("org_id", ASCENDING),
            ("document_id", ASCENDING),
            ("version", ASCENDING),
            ("chunk_index", ASCENDING),
        ],
        index_name="uq_chunks_org_document_version_index",
    )

    # Processing results collection
    _ensure_unique_index(
        collection_name="processing_results",
        keys=[
            ("org_id", ASCENDING),
            ("document_id", ASCENDING),
        ],
        index_name="uq_processing_results_org_document",
    )
    _ensure_unique_index(
        "dead_letters",
        [("event_id", ASCENDING)],
        "uq_dead_letters_event_id",
    )

    # Embedding job tracking
    # This guarantees one embedding-job status record per organization, document and version.
    _ensure_unique_index(
        collection_name="embedding_jobs",
        keys=[
            ("org_id", ASCENDING),
            ("document_id", ASCENDING),
            ("version", ASCENDING),
        ],
        index_name="uq_embedding_jobs_org_document_version",
    )
    print("MongoDB indexes initialized successfully!")

# ---------------------------------------------------------
# Close connection
# ---------------------------------------------------------

def close_mongodb() -> None:
    """Close the MongoDB client."""

    mongo_client.close()
