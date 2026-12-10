
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.postgres import engine
from app.core.mongodb import ping_mongodb
from app.core.redis import ping_redis
from app.core.qdrant import check_qdrant_connection

router = APIRouter()


@router.get("/health")
def health_check():
    return {
        "status": "healthy",
        "message": "Knoxy API is running"
    }


@router.get("/ready")
def readiness_check():

    dependencies = {}

    # Check PostgreSQL
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        dependencies["postgresql"] = "connected"

    except Exception:
        dependencies["postgresql"] = "unavailable"

    # Check MongoDB
    try:
        ping_mongodb()
        dependencies["mongodb"] = "connected"

    except Exception:
        dependencies["mongodb"] = "unavailable"

    # Check Redis
    try:
        ping_redis()
        dependencies["redis"] = "connected"

    except Exception:
        dependencies["redis"] = "unavailable"

    # Determine application readiness
    all_connected = all(
        status == "connected"
        for status in dependencies.values()
    )

    if all_connected:
        return {
            "status": "ready",
            "dependencies": dependencies
        }

    return JSONResponse(
        status_code=503,
        content={
            "status": "not_ready",
            "dependencies": dependencies
        }
    )

@router.get("/qdrant")
def qdrant_health_check():
    """
    Check Qdrant independently.

    Qdrant is an optional dependency for the existing
    document-management and keyword-search capabilities.
    """

    if check_qdrant_connection():
        return {
            "service": "qdrant",
            "status": "connected",
        }

    return JSONResponse(
        status_code=503,
        content={
            "service": "qdrant",
            "status": "unavailable",
        },
    )