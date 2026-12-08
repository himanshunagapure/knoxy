import logging


logger = logging.getLogger(__name__)


def process_document(payload: dict) -> None:
    """
    Document ingestion job entry point.

    Text extraction and MongoDB chunk storage will be implemented
    in M4.4-M4.6.

    This guard prevents an unfinished job from being reported
    as successfully processed.
    """

    logger.warning(
        "Document ingestion received, but processing is not "
        "implemented yet. Payload document_id=%s",
        payload.get("document_id") if isinstance(payload, dict) else None,
    )

    raise NotImplementedError(
        "Document ingestion is not implemented yet. "
        "Complete M4.4-M4.6 before processing ingestion jobs."
    )