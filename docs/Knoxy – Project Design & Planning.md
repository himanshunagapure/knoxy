# Knoxy – Project Design & Planning

Nov 26, 2026 · @Zeref

## Project Overview

Knoxy is a multi-tenant knowledge management API that lets organizations upload, process, search, and manage documents. Users upload files (PDF, DOCX, TXT); the system extracts text in the background, indexes it, and makes it searchable with permission-aware results scoped to each organization.

The project is intentionally designed as a **learning showcase**: every architectural decision, database choice, API pattern, and test strategy maps directly to a topic in the syllabus. The goal is a single coherent, production-shaped codebase you can walk a mentor through — not a collection of disconnected demos.

**Core goals**

- Multi-tenant: one deployment, many organizations, strict data isolation
- Document lifecycle: upload → background processing → indexed, searchable content
- Secure: JWT auth, role-based access control (admin / editor / viewer), org-level scoping
- Observable: structured logs, request tracing, health checks
- Teachable: a topic-to-feature mapping table in the README links every syllabus item to a file and a demo

## Functional Requirements

| # | Requirement | Key syllabus topics covered |
| --- | --- | --- |
| FR-01 | User registration, login (email/password + Google OAuth2) | REST API, Auth/OIDC, JWT |
| FR-02 | Create and manage organizations; invite members with roles (admin, editor, viewer) | RBAC, multi-tenancy, SQL schema |
| FR-03 | Upload documents (PDF, DOCX, TXT, up to 20 MB); store metadata in Postgres, raw file in object storage | REST API, file handling, transactions |
| FR-04 | Background extraction: parse text from uploaded file, chunk it, store chunks in MongoDB | Background jobs, queues, event-driven |
| FR-05 | Full-text search across documents scoped to the user's organization | Indexing, query optimization, N+1 fix |
| FR-06 | List, filter, sort, and paginate documents (keyset and offset) | Pagination, sorting, SQL aggregations |
| FR-07 | Document versioning: each upload of the same document creates a new version | Schema design, normalization |
| FR-08 | Audit log: every create / update / delete action recorded | Transactions, ACID demo |
| FR-09 | Rate limiting per user per endpoint | Redis, API design |
| FR-10 | Idempotent uploads: re-uploading the same file returns the existing document | Idempotency keys |
| FR-11 | Health, readiness, and metrics endpoints | Observability |
| FR-12 | API versioned under `/api/v1`; breaking changes go to `/api/v2` | API versioning |

## Non-Functional Requirements

| Category | Requirement |
| --- | --- |
| **Performance** | List and search endpoints respond in < 200 ms at p95 for up to 1 M document rows (demonstrated with `EXPLAIN ANALYZE` before/after indexing) |
| **Concurrency** | Optimistic locking on document edits; no lost updates under concurrent writes (demonstrated with a concurrency test) |
| **Scalability** | Background workers are stateless and horizontally scalable; at least 2 workers run in Docker Compose |
| **Reliability** | Failed background jobs retry with exponential backoff; a dead-letter queue captures jobs that exhaust retries |
| **Security** | Secrets in env vars only; Postgres roles with least privilege; JWT expiry 15 min access / 7 day refresh; org-level row isolation |
| **Availability** | `/health` and `/ready` endpoints; circuit breaker on external calls |
| **Observability** | Structured JSON logs with request ID; OpenTelemetry traces; Prometheus-compatible `/metrics` |
| **Testability** | ≥ 80% line coverage; full test suite runs in CI on every pull request in < 3 min |
| **Maintainability** | Modular monolith: `api / service / repository / db` layers; each module independently testable |
| **Data integrity** | All multi-step writes in explicit transactions; foreign-key and check constraints enforced at the DB level |

## System Architecture

Knoxy is a **modular monolith** with four strict layers. No layer may call below its neighbour. All database access is confined to the Repository layer.

&#91;embedded content: Knoxy layered architecture · 4 layers · 3 data stores · background workers\]

The API layer handles HTTP concerns only (routing, validation, auth tokens). The Service layer owns business logic and transactions. The Repository layer is the only place SQL or MongoDB queries appear. This makes each layer independently testable with mocks.

**Key design choices**

- Modular monolith over microservices: simpler to build and test; can be split later (see ADR-05)
- Three data stores: Postgres for relational, transactional data; MongoDB for unstructured text chunks; Redis for caching and rate limiting
- Stateless background workers: pulled off a Redis queue (RQ); scale horizontally without coordination

## Data Models

### PostgreSQL — Relational schema

```sql
-- Tenancy root
CREATE TABLE organizations (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  slug        TEXT UNIQUE NOT NULL,
  name        TEXT NOT NULL,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Users (global; org membership is a join table)
CREATE TABLE users (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email           TEXT UNIQUE NOT NULL,
  hashed_password TEXT,                    -- NULL for OAuth-only users
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Many-to-many with role (RBAC)
CREATE TABLE memberships (
  user_id  UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  org_id   UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  role     TEXT NOT NULL CHECK (role IN ('admin','editor','viewer')),
  PRIMARY KEY (user_id, org_id)
);

-- Document metadata (not content — content lives in MongoDB)
CREATE TABLE documents (
  id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  org_id       UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  title        TEXT NOT NULL,
  file_type    TEXT NOT NULL CHECK (file_type IN ('pdf','docx','txt')),
  status       TEXT NOT NULL DEFAULT 'pending'
                 CHECK (status IN ('pending','processing','ready','failed')),
  idempotency_key TEXT UNIQUE,             -- FR-10: dedup uploads
  created_by   UUID NOT NULL REFERENCES users(id),
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  version      INT NOT NULL DEFAULT 1      -- optimistic locking
);

-- Versioning (FR-07)
CREATE TABLE document_versions (
  id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  document_id  UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  version      INT NOT NULL,
  storage_path TEXT NOT NULL,              -- S3 / local path
  size_bytes   BIGINT NOT NULL CHECK (size_bytes > 0),
  created_by   UUID NOT NULL REFERENCES users(id),
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (document_id, version)
);

-- Tags (many-to-many)
CREATE TABLE tags (
  id    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  org_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  name  TEXT NOT NULL,
  UNIQUE (org_id, name)
);
CREATE TABLE document_tags (
  document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  tag_id      UUID NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
  PRIMARY KEY (document_id, tag_id)
);

-- Audit log (FR-08)
CREATE TABLE audit_log (
  id          BIGSERIAL PRIMARY KEY,
  org_id      UUID NOT NULL REFERENCES organizations(id),
  user_id     UUID REFERENCES users(id),
  action      TEXT NOT NULL,
  resource    TEXT NOT NULL,
  resource_id TEXT,
  detail      JSONB,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Indexes (Topic 4 — indexing)
CREATE INDEX idx_documents_org_id    ON documents(org_id);
CREATE INDEX idx_documents_status    ON documents(org_id, status);
CREATE INDEX idx_documents_created   ON documents(org_id, created_at DESC); -- keyset pagination
CREATE INDEX idx_audit_log_org_time  ON audit_log(org_id, created_at DESC);
CREATE INDEX idx_memberships_user    ON memberships(user_id);
```

### MongoDB — Document collections

| Collection | Shape | Rationale |
| --- | --- | --- |
| `chunks` | `{ _id, document_id (UUID ref), org_id, version, chunk_index, text, char_count, created_at }` | Text is unbounded → referencing, not embedding |
| `processing_results` | `{ _id, document_id, status, page_count, word_count, errors[], processed_at }` | Processing metadata embedded (small, always read together) |

**Embedding vs referencing decision:** Chunks are stored as separate documents referencing `document_id` because a single PDF can produce thousands of chunks. Embedding them would exceed MongoDB's 16 MB document limit and make partial reads expensive. Processing metadata is embedded in one result document because it is always small and always read together with the result.

### Redis — Key patterns

| Key pattern | TTL | Purpose |
| --- | --- | --- |
| `search:{org_id}:{hash(query)}` | 60 s | Cache hot search results |
| `rl:{user_id}:{endpoint}:{minute}` | 90 s | Rate limit counter (INCR + EXPIRE) |
| `session:{jti}` | 7 d | Refresh token allowlist |
| `lock:doc:{document_id}` | 30 s | Distributed lock during processing |

## API Design

All routes are versioned under `/api/v1`. Auth is Bearer JWT. Every response follows a consistent envelope: `{ data, meta, error }`.

| Method | Path | Auth | Description | Key topics |
| --- | --- | --- | --- | --- |
| POST | `/api/v1/auth/register` | — | Email/password signup | Pydantic validation |
| POST | `/api/v1/auth/login` | — | Returns access + refresh JWT | JWT, bcrypt |
| GET | `/api/v1/auth/google` | — | OAuth2 redirect | OIDC |
| POST | `/api/v1/auth/refresh` | Refresh token | Rotate access token | Idempotency |
| POST | `/api/v1/orgs` | Admin | Create org | RBAC |
| POST | `/api/v1/orgs/{org_id}/members` | Admin | Invite member with role | Multi-tenancy |
| POST | `/api/v1/orgs/{org_id}/documents` | Editor+ | Upload document (multipart) | Idempotency key, transaction |
| GET | `/api/v1/orgs/{org_id}/documents` | Viewer+ | List docs — filter, sort, paginate | Keyset pagination, N+1 fix |
| GET | `/api/v1/orgs/{org_id}/documents/{id}` | Viewer+ | Get one document + latest version | Join |
| PUT | `/api/v1/orgs/{org_id}/documents/{id}` | Editor+ | Update title/tags (optimistic lock) | Concurrency, version column |
| DELETE | `/api/v1/orgs/{org_id}/documents/{id}` | Admin | Soft-delete document | Audit log |
| GET | `/api/v1/orgs/{org_id}/search` | Viewer+ | Full-text search with pagination | Redis cache, GIN index |
| GET | `/api/v1/orgs/{org_id}/audit` | Admin | Audit log — paginated | Aggregation |
| GET | `/api/v1/health` | — | Liveness check | Observability |
| GET | `/api/v1/ready` | — | Readiness (checks DB, Redis) | Observability |

**Rate limiting:** 60 requests/min per user on search; 10 uploads/min per user. Enforced by Redis INCR with EXPIRE (middleware layer).

**Idempotency:** Upload endpoint accepts `Idempotency-Key` header. If a key was seen in the last 24 h, the original response is returned from Redis cache — no duplicate document created.

**Versioning strategy:** Breaking changes go to `/api/v2`. Non-breaking additions are added to `/api/v1`. Both versions run simultaneously; deprecation notice in response headers.

## Background Jobs & Event-Driven Flow

Document ingestion is the core async workflow. The API never blocks on file parsing — it enqueues a job and returns immediately.

**Upload → Index flow (step by step)**

1. `POST /documents` receives the file
2. Service layer opens a Postgres **transaction**: inserts `documents` row (status=`pending`) + `document_versions` row + `audit_log` row. Commits.
3. Service enqueues an `ingest_document` job onto the **Redis queue (RQ)**
4. API returns `202 Accepted` with the document ID
5. **Worker** picks up the job:
   - Downloads the file from storage
   - Extracts text (PyMuPDF for PDF, python-docx for DOCX)
   - Splits text into chunks (\~500 tokens each with 50-token overlap)
   - Writes chunks to **MongoDB** (`chunks` collection)
   - Updates Postgres `documents.status` → `ready`
   - Adds a GIN-indexed tsvector to Postgres for full-text search
   - Publishes a `DocumentReady` event (another RQ job) → sends a notification
6. If any step fails: RQ retries with **exponential backoff** (3 retries: 30 s, 5 min, 30 min). After exhaustion, job moves to the **dead-letter queue** and `documents.status` → `failed`

**Retry and reliability**

| Concern | Implementation |
| --- | --- |
| Retry on failure | RQ `job.retry(3, interval=[30, 300, 1800])` |
| Dead-letter queue | Separate `failed_jobs` RQ queue; inspectable via admin endpoint |
| Idempotent worker | Worker checks `document.status` before processing; skips if already `ready` |
| Distributed lock | Redis `SET NX EX 30` on `lock:doc:{id}` prevents two workers racing on the same document |
| Timeout | Each job has a 5-min timeout; raises `JobTimeoutException` → retry |

**Why RQ over Celery?** Simpler setup for learning (pure Python, no broker config beyond Redis). Covers the same concepts: queues, workers, retries, dead-letter. Celery is noted in ADR-04 as the production alternative.

## Folder Structure

```
Knoxy/
├── alembic/                    # DB migrations (Topic 4)
│   └── versions/
├── app/
│   ├── api/                    # FastAPI routers — HTTP only
│   │   ├── v1/
│   │   │   ├── auth.py
│   │   │   ├── documents.py
│   │   │   ├── orgs.py
│   │   │   ├── search.py
│   │   │   └── health.py
│   │   └── dependencies.py     # Auth guards, pagination params
│   ├── services/               # Business logic, transactions, RBAC
│   │   ├── auth_service.py
│   │   ├── document_service.py
│   │   ├── search_service.py
│   │   └── audit_service.py
│   ├── repositories/           # All DB access
│   │   ├── pg/                 # Postgres repos (SQLAlchemy)
│   │   │   ├── user_repo.py
│   │   │   ├── document_repo.py
│   │   │   └── audit_repo.py
│   │   └── mongo/              # MongoDB repos (Motor async)
│   │       └── chunk_repo.py
│   ├── models/                 # SQLAlchemy ORM models
│   ├── schemas/                # Pydantic request/response schemas
│   ├── workers/                # RQ job functions
│   │   ├── ingest.py           # Text extraction + chunk storage
│   │   └── notify.py           # DocumentReady handler
│   ├── core/
│   │   ├── config.py           # Settings from env vars
│   │   ├── security.py         # JWT encode/decode, bcrypt
│   │   ├── redis.py            # Redis client + rate limiter
│   │   ├── observability.py    # Structured logging, tracing
│   │   └── exceptions.py       # Custom exception hierarchy
│   └── main.py                 # FastAPI app factory
├── tests/
│   ├── unit/                   # Pure unit tests (mocked deps)
│   ├── integration/            # DB integration tests (test DB)
│   ├── api/                    # FastAPI TestClient tests
│   ├── performance/            # Locust or k6 scripts
│   └── conftest.py             # Fixtures: test DB, Redis, auth tokens
├── scripts/
│   ├── seed.py                 # 1 M+ row seed for perf demos
│   └── backup.sh               # pg_dump + restore demo
├── docker-compose.yml          # Postgres, MongoDB, Redis, 2× workers
├── Dockerfile
├── pyproject.toml              # ruff, pytest, coverage config
├── .env.example
├── AI_USAGE.md                 # Topic 12: AI tool log
├── DEBUGGING.md                # Topic 8: 3 real bugs, root-cause walk-through
└── README.md                   # Topic-to-feature mapping table
```

The strict `api → service → repository` import rule is enforced by a custom ruff rule: no import from `app.repositories` inside `app.api`, and no import from `app.services` inside `app.repositories`.

## Architecture Decision Records (ADRs)

| ADR | Decision | Rationale | Trade-off |
| --- | --- | --- | --- |
| ADR-01 | **PostgreSQL for relational data** | ACID transactions, FK constraints, strong tooling (Alembic, SQLAlchemy). Best demonstrates normalization, indexes, `EXPLAIN ANALYZE`, and isolation levels. | Heavier than SQLite; needs Docker Compose |
| ADR-02 | **MongoDB for text chunks** | Chunks are unstructured, schema-less, and may exceed relational row limits. Motor (async) integrates cleanly with FastAPI. Demonstrates document DB concepts and embedding vs referencing decision. | Two databases to operate; no joins across stores |
| ADR-03 | **Redis for cache, rate limiting, and queue** | One tool covers three concerns: search result caching (TTL), rate limit counters (INCR/EXPIRE), and RQ job queue. Keeps the stack small. | Single point of failure if Redis goes down — mitigated by AOF persistence |
| ADR-04 | **RQ over Celery** | Zero-config beyond Redis; pure Python; easier to read and debug for a learning project. Same concepts: queues, workers, retries, dead-letter. | Celery has better monitoring (Flower), multi-broker support, and chord/chain primitives for production use |
| ADR-05 | **Modular monolith over microservices** | Simpler to build, test, and run locally (one Docker Compose). The layered + modular structure keeps coupling low. Services can be extracted later along module boundaries. | Does not demonstrate distributed systems problems (network partition, service mesh, independent deploys) — noted in README as a known gap |
| ADR-06 | **Alembic for migrations** | Industry standard for SQLAlchemy projects. Demonstrates schema evolution, adding columns safely, and rollback. | Auto-generation must be reviewed; it misses some changes (e.g., constraints only on existing data) |

## Build Order & Milestones

Build in dependency order so each milestone is a working, testable vertical slice.

| Milestone | What you build | Syllabus topics unlocked |
| --- | --- | --- |
| **M1 — Foundation** | Docker Compose (Postgres, Mongo, Redis); Alembic; initial schema (orgs, users, memberships, documents); seed script | DB modeling, normalization, migrations, constraints |
| **M2 — Auth** | Register, login, JWT access/refresh, Google OAuth2, RBAC middleware, org membership | REST API, Auth, OIDC, JWT, SOLID (single-responsibility per service) |
| **M3 — Document CRUD** | Upload endpoint (multipart), Postgres transaction (document + version + audit in one tx), idempotency key, list/get with pagination and sorting | ACID, transactions, pagination, N+1 fix, keyset vs offset |
| **M4 — Background Ingestion** | RQ worker: extract text, chunk, store in MongoDB, update Postgres status, retry with backoff, dead-letter queue | Queues, event-driven, reliability, Mongo CRUD |
| **M5 — Search & Indexing** | GIN index on tsvector, full-text search endpoint, Redis cache with invalidation, `EXPLAIN ANALYZE` before/after demo | Indexing, query plans, caching, query optimization |
| **M6 — Observability & Hardening** | Structured JSON logs, request IDs, OpenTelemetry traces, `/health` + `/ready`, rate limiting, circuit breaker on file storage | Observability, resilience, API patterns |
| **M7 — Tests & CI** | Unit tests (mocked), integration tests (test DB), API tests, coverage ≥ 80%, GitHub Actions CI, contract tests (schemathesis), concurrency test, Locust perf test | Testing core + intermediate + advanced |
| **M8 — Capstone Review** | Seed 1 M rows; find N+1, missing index, race condition, blocking upload; fix each; document before/after metrics in `DEBUGGING.md` | Capstone deliverable: performance, concurrency, DB issues |
M9	Vector database integration Qdrant
M10	Embedding generation and semantic search
M11	RAG pipeline and LLM integration
M12	AI evaluation, source citations and hardening

One important point: We won't disturb the existing Capability A implementation just to introduce AI. Capability B will be built as a separate module that consumes the document-processing output.

This gives us a much stronger project: not just a document management API, but a complete knowledge management platform with an intelligent assistant.

**Recommended weekly pace (8-week project)**

- Weeks 1–2: M1 + M2
- Week 3: M3
- Week 4: M4
- Week 5: M5
- Week 6: M6
- Week 7: M7
- Week 8: M8 + README topic-to-feature table + mentor prep
