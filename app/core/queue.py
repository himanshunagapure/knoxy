from redis import Redis
from rq import Queue

from app.core.config import settings


DOCUMENT_INGESTION_QUEUE_NAME = "document_ingestion"
WORKER_SMOKE_QUEUE_NAME = "knoxy_worker_smoke"
EMBEDDING_QUEUE_NAME = "document_embedding"

# RQ requires byte responses. Do not use the application's
# decode_responses=True Redis client here.
rq_redis_connection = Redis.from_url(
    settings.redis_url,
    decode_responses=False,
    socket_connect_timeout=5,
    health_check_interval=30,
)

# document extraction and chunking
document_ingestion_queue = Queue(
    name=DOCUMENT_INGESTION_QUEUE_NAME,
    connection=rq_redis_connection,
    default_timeout=300,
)

# worker smoke tests
worker_smoke_queue = Queue(
    name=WORKER_SMOKE_QUEUE_NAME,
    connection=rq_redis_connection,
    default_timeout=60,
)

# BGE-M3 embedding jobs
embedding_queue = Queue(
    name=EMBEDDING_QUEUE_NAME,
    connection=rq_redis_connection,
    default_timeout=3600,
)

# knowledge graph jobs
graph_queue = Queue(
    name="document_graph",
    connection=rq_redis_connection,
    default_timeout=3600,
)
