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
        # Refresh-token cookie
        self.refresh_cookie_name: str = "knoxy_refresh"
        # Keep True in production (HTTPS). Set COOKIE_SECURE=false only if your
        # browser refuses Secure cookies on http://localhost (e.g. Safari).
        self.cookie_secure: bool = _str_to_bool(
            os.getenv("COOKIE_SECURE"), default=True
        )
        # Browser origins allowed to call the cookie-based auth endpoints.
        # Outside development there is no default, so ALLOWED_ORIGINS is required.
        dev_origins = (
            "http://localhost:5173,http://127.0.0.1:5173,"
            "http://localhost:8000,http://127.0.0.1:8000"
        )
        self.allowed_origins: set[str] = {
            origin.strip().rstrip("/")
            for origin in os.getenv(
                "ALLOWED_ORIGINS",
                dev_origins if self.app_env == "development" else "",
            ).split(",")
            if origin.strip()
        }

        # File storage configuration
        self.storage_dir: Path = Path(
            os.getenv("STORAGE_DIR", "storage/documents")
        ).resolve()
        #20 MB limit
        self.max_upload_size: int = 20 * 1024 * 1024

        # ---------------------------------------------------------
        # Qdrant Configuration
        # ---------------------------------------------------------

        self.qdrant_url: str = os.getenv("QDRANT_URL","http://127.0.0.1:6333")
        self.qdrant_collection_name: str = os.getenv("QDRANT_COLLECTION_NAME","knoxy_chunks")
        self.qdrant_timeout_seconds: int = int(os.getenv("QDRANT_TIMEOUT_SECS",10))
        # Why 1024?
        # Because our selected embedding model, BGE-M3, generates 1024-dimensional dense embeddings.
        self.qdrant_vector_size: int = int(
            os.getenv("QDRANT_VECTOR_SIZE", "1024")
        )

        # ---------------------------------------------------------
        # AI embedding configuration
        # ---------------------------------------------------------
        """ 
        Why this model?
        Multilingual support: Can represent text across multiple languages.
        1024-dimensional dense vectors: Provides rich semantic representations for retrieval.
        Open-weight model: Can be self-hosted rather than depending on a paid embedding API.
        """
        self.embedding_model_name: str = os.getenv(
            "EMBEDDING_MODEL_NAME",
            "BAAI/bge-m3",
        )

        self.embedding_device: str = os.getenv(
            "EMBEDDING_DEVICE",
            "cpu",
        )

        self.embedding_batch_size: int = int(
            os.getenv("EMBEDDING_BATCH_SIZE", "4")
        )

        self.embedding_max_length: int = int(
            os.getenv("EMBEDDING_MAX_LENGTH", "1024")
        )

        self.embedding_vector_size: int = int(
            os.getenv("EMBEDDING_VECTOR_SIZE", "1024")
        )

        # ---------------------------------------------------------
        # RAG configuration
        # ---------------------------------------------------------

        self.rag_candidate_limit: int = int(
            os.getenv("RAG_CANDIDATE_LIMIT", "30")
        )

        self.rag_result_limit: int = int(
            os.getenv("RAG_RESULT_LIMIT", "8")
        )

        self.rag_rrf_k: int = int(
            os.getenv("RAG_RRF_K", "60")
        )

        self.rag_max_context_chars: int = int(
            os.getenv("RAG_MAX_CONTEXT_CHARS", "24000")
        )

        self.rag_keyword_document_limit: int = int(
            os.getenv("RAG_KEYWORD_DOCUMENT_LIMIT", "10")
        )

        self.rag_chunks_per_document: int = int(
            os.getenv("RAG_CHUNKS_PER_DOCUMENT", "5")
        )

        # ---------------------------------------------------------
        # Reranker configuration
        # ---------------------------------------------------------

        # English-only cross-encoder. Used only when both the query and
        # retrieved passages are confidently identified as English.
        self.reranker_english_model_name: str = os.getenv(
            "RERANKER_ENGLISH_MODEL_NAME",
            "cross-encoder/ettin-reranker-68m-v1",
        )

        # Cross-lingual reranker. Queries and passages may be in different
        # languages. Hindi and Marathi are included in the default allowlist.
        self.reranker_multilingual_model_name: str = os.getenv(
            "RERANKER_MULTILINGUAL_MODEL_NAME",
            "Horizon-Labs/multilingual-reranker-small",
        )

        # Keep the existing BGE reranker available as a fallback for
        # unsupported or uncertain languages. RERANKER_MODEL_NAME is kept
        # as a legacy alias so existing .env files continue to work.
        """ 
        Multilingual: Works with multilingual enterprise documents.
        Cross-encoder architecture: Evaluates the query and passage together.
        BGE-M3 foundation: Fits naturally alongside our embedding model.
        """
        self.reranker_fallback_model_name: str = os.getenv(
            "RERANKER_FALLBACK_MODEL_NAME",
            os.getenv("RERANKER_MODEL_NAME", "BAAI/bge-reranker-v2-m3"),
        )
        self.reranker_model_name: str = self.reranker_fallback_model_name

        self.reranker_device: str = os.getenv(
            "RERANKER_DEVICE",
            "cpu",
        )

        self.reranker_batch_size: int = int(
            os.getenv("RERANKER_BATCH_SIZE", "4")
        )

        self.reranker_english_max_length: int = int(
            os.getenv("RERANKER_ENGLISH_MAX_LENGTH", "512")
        )
        # The multilingual model was trained with 384 tokens per pair.
        self.reranker_multilingual_max_length: int = int(
            os.getenv("RERANKER_MULTILINGUAL_MAX_LENGTH", "384")
        )
        self.reranker_fallback_max_length: int = int(
            os.getenv("RERANKER_FALLBACK_MAX_LENGTH", "512")
        )

        # Conservative default allowlist: languages with published evaluation
        # rows in the model card, plus Marathi as requested for Knoxy. Extend
        # this setting only for languages you intend to serve with this model.
        # Any detected language outside this set uses the BGE fallback.
        default_multilingual_languages = (
            "ar,bn,bg,cs,da,de,es,fa,fi,fr,hi,id,it,ja,ko,mr,nl,no,pt,ro,"
            "ru,sr,sv,sw,te,th,yo,zh"
        )
        self.reranker_multilingual_languages: set[str] = {
            language.strip().lower()
            for language in os.getenv(
                "RERANKER_MULTILINGUAL_LANGUAGES",
                default_multilingual_languages,
            ).split(",")
            if language.strip()
        }

        self.reranker_language_min_probability: float = float(
            os.getenv("RERANKER_LANGUAGE_MIN_PROBABILITY", "0.80")
        )
        self.reranker_language_min_chars: int = int(
            os.getenv("RERANKER_LANGUAGE_MIN_CHARS", "12")
        )

        # Keep the existing permissive default. Scores are raw cross-encoder
        # logits for all three models; calibrate this threshold on Knoxy's
        # labelled RAG evaluation set before tightening it.
        self.rag_min_reranker_score: float = float(
            os.getenv("RAG_MIN_RERANKER_SCORE", "-8.0")
        )
        # ---------------------------------------------------------
        # Gemini configuration
        # ---------------------------------------------------------

        self.gemini_api_key: str = os.getenv(
            "GEMINI_API_KEY",
            "",
        )

        self.gemini_model: str = os.getenv(
            "GEMINI_MODEL",
            "gemini-3.5-flash-lite",
        )

        self.gemini_timeout_seconds: int = int(
            os.getenv("GEMINI_TIMEOUT_SECONDS", "60")
        )

        self.gemini_max_output_tokens: int = int(
            os.getenv("GEMINI_MAX_OUTPUT_TOKENS", "2048")
        )

        # Gemini retry configuration.
        self.gemini_max_retries: int = int(
            os.getenv("GEMINI_MAX_RETRIES", "3")
        )

        self.gemini_retry_base_seconds: float = float(
            os.getenv("GEMINI_RETRY_BASE_SECONDS", "1.0")
        )

        # Citation validation.
        self.rag_require_citations: bool = _str_to_bool(
            os.getenv("RAG_REQUIRE_CITATIONS"),
            default=True,
        )

        # Knowledge graph (Neo4j AuraDB). Off when NEO4J_URI is empty.
        self.neo4j_uri: str = os.getenv("NEO4J_URI", "")
        self.neo4j_user: str = os.getenv("NEO4J_USERNAME", "neo4j")
        self.neo4j_password: str = os.getenv("NEO4J_PASSWORD", "")
        self.neo4j_database: str = os.getenv("NEO4J_DATABASE", "")
        self.graph_enabled: bool = bool(self.neo4j_uri)
        self.graph_batch_size: int = int(os.getenv("GRAPH_BATCH_SIZE", "8"))
        self.graph_chunk_limit: int = int(os.getenv("GRAPH_CHUNK_LIMIT", "10"))
        self.graph_reserved_slots: int = int(os.getenv("GRAPH_RESERVED_SLOTS", "2"))
        self.graph_max_output_tokens: int = int(
            os.getenv("GRAPH_MAX_OUTPUT_TOKENS", "16384")
        )

        # Logging.
        self.ai_log_question: bool = _str_to_bool(
            os.getenv("AI_LOG_QUESTION"),
            default=False,
        )
settings = Settings()