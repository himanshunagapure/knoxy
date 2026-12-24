
import os
from functools import lru_cache

import certifi
from neo4j import GraphDatabase

from app.core.config import settings


# Use Certifi's trusted CA certificates for Neo4j Aura SSL verification.
os.environ.setdefault("SSL_CERT_FILE", certifi.where())


@lru_cache(maxsize=1)
def get_driver():
    """One driver per process."""
    return GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password),
        connection_timeout=10,
    )


def run_query(query: str, **params) -> list[dict]:
    records, _, _ = get_driver().execute_query(
        query,
        parameters_=params,
        database_=settings.neo4j_database or None,
    )
    return [record.data() for record in records]
