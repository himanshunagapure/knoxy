import logging
from datetime import datetime, timezone


logger = logging.getLogger(__name__)


def worker_smoke_test(message: str = "Knoxy worker is running") -> dict:
    """
    Lightweight task used only to verify RQ worker execution.
    """

    result = {
        "status": "success",
        "message": message,
        "executed_at": datetime.now(timezone.utc).isoformat(),
    }

    logger.info(
        "Worker smoke test executed: %s",
        message,
    )

    return result