import logging
import os

from rq import SimpleWorker, Worker

from app.core.queue import graph_queue, rq_redis_connection
from app.repositories.graph.graph_repository import ensure_constraints

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")


def main():
    ensure_constraints()  # also fails fast if AuraDB is unreachable
    worker_class = SimpleWorker if os.name == "nt" else Worker
    worker_class([graph_queue], connection=rq_redis_connection).work(with_scheduler=True)


if __name__ == "__main__":
    main()
