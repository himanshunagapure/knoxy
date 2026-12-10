import os
from dotenv import load_dotenv
from pathlib import Path
load_dotenv()


def _str_to_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


class Settings:
    def __init__(self) -> None:
        self.app_name: str = os.getenv("APP_NAME", "Knoxy")
        self.app_env: str = os.getenv("APP_ENV", "development")
        self.debug: bool = _str_to_bool(os.getenv("DEBUG"), default=False)

        self.database_url: str = os.getenv("DATABASE_URL", "")
        self.mongodb_url: str = os.getenv("MONGODB_URL", "mongodb://localhost:27017/")
        self.mongodb_database: str = os.getenv("MONGODB_DATABASE", "knoxy")
        self.redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

        # JWT configuration
        self.jwt_secret_key: str = os.getenv("JWT_SECRET_KEY", "")
        self.jwt_algorithm: str = "HS256"
        self.jwt_issuer: str = os.getenv("JWT_ISSUER", "knoxy-api")
        self.jwt_audience: str = os.getenv("JWT_AUDIENCE", "knoxy-client")
        self.access_token_expire_minutes: int = int(
            os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15")
        )
        self.refresh_token_expire_days: int = int(
            os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7")
        )

        # File storage configuration
        self.storage_dir: Path = Path(
            os.getenv("STORAGE_DIR", "storage/documents")
        ).resolve()
        #20 MB limit
        self.max_upload_size: int = 20 * 1024 * 1024

        # Qdrant Configuration
        self.qdrant_url: str = os.getenv("QDRANT_URL","http://127.0.0.1:6333")
        self.qdrant_collection_name: str = os.getenv("QDRANT_COLLECTION_NAME","knoxy_chunks")
        self.qdrant_timeout_seconds: int = int(os.getenv("QDRANT_TIMEOUT_SECS",10))

settings = Settings()