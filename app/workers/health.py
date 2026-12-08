# This module checks whether the worker can access all three data services.
import logging

from sqlalchemy import text

from app.core.postgres import SessionLocal
from app.core.mongodb import ping_mongodb
from app.core.queue import rq_redis_connection


logger = logging.getLogger(__name__)


def check_worker_dependencies() -> dict:
    """
    Verify that PostgreSQL, MongoDB and Redis are reachable.
    Raises an exception if any dependency is unavailable.
    """

    # PostgreSQL
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))

    logger.info("Worker PostgreSQL connection successful")

    # MongoDB
    ping_mongodb()

    logger.info("Worker MongoDB connection successful")

    # Redis / RQ
    rq_redis_connection.ping()

    logger.info("Worker Redis connection successful")

    return {
        "postgres": "connected",
        "mongodb": "connected",
        "redis": "connected",
    }