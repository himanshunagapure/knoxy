import argparse
import logging
import time

from app.services.outbox_dispatcher import dispatch_batch
from app.core.redis import close_redis


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(
        description="Knoxy transactional outbox dispatcher"
    )

    parser.add_argument(
        "--once",
        action="store_true",
        help="Dispatch one batch and exit",
    )

    parser.add_argument(
        "--interval",
        type=int,
        default=5,
        help="Polling interval in seconds",
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=10,
        help="Maximum events to claim per batch",
    )

    args = parser.parse_args()

    logger.info("Starting Knoxy outbox dispatcher")

    try:
        if args.once:
            count = dispatch_batch(args.batch_size)

            logger.info(
                "Dispatcher finished. Published %s events.",
                count,
            )

            return

        while True:
            try:
                count = dispatch_batch(args.batch_size)

                if count:
                    logger.info(
                        "Published %s outbox events",
                        count,
                    )

            except Exception:
                logger.exception(
                    "Unexpected dispatcher error"
                )

            time.sleep(args.interval)

    except KeyboardInterrupt:
        logger.info("Dispatcher stopped by user")

    finally:
        close_redis()


if __name__ == "__main__":
    main()