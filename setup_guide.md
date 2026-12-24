# Knoxy – Local Development Setup

## 1. Project Overview

Knoxy is a multi-tenant Enterprise Knowledge Management API built using:

- **Python** – Application programming language
- **FastAPI** – REST API framework
- **PostgreSQL** – Relational database for users, organizations, memberships, documents, and metadata
- **MongoDB** – Storage for extracted document chunks and processing results
- **Redis** – Caching, rate limiting, and background job infrastructure
- **SQLAlchemy** – PostgreSQL ORM
- **Alembic** – Database migrations
- **PyMongo** – MongoDB integration
- **Uvicorn** – ASGI application server
- **Pytest** – Automated testing

This guide explains how to configure and run Knoxy locally on Windows.

## 2. Prerequisites

Install the following:

1. Python
2. PostgreSQL
3. MongoDB Server
4. MongoDB Compass (optional GUI client)
5. Redis (running through WSL Ubuntu)
6. Git
7. Visual Studio Code (recommended)

Make sure all three database services are running before starting the application.

### Default local service addresses

| Service | Address | Port |
|---|---|---:|
| PostgreSQL | localhost | 5432 |
| MongoDB | localhost | 27017 |
| Redis | localhost | 6379 |
| FastAPI | 127.0.0.1 | 8000 |

## 3. Pre-Run
deactivate
source .venv313/Scripts/activate

uvicorn app.main:app --reload
python -m scripts.dispatch_outbox
python -m scripts.run_worker
python -m scripts.run_embedding_worker
python -m scripts.run_graph_worker

Powershell:
### Terminal 1 – FastAPI backend
uvicorn app.main:app --reload


Handles frontend API requests: login, registration, organizations, documents, search, assistant, etc.

http://127.0.0.1:8000

### Terminal 2 – Outbox dispatcher
python -m scripts.dispatch_outbox


Continuously checks PostgreSQL for pending document-upload events and publishes them to the ingestion queue in Redis. The default polling interval is 5 seconds.

### Terminal 3 – Document ingestion worker
python -m scripts.run_worker


Processes uploaded documents, extracts text from PDF/DOCX/TXT files, creates chunks and saves them in MongoDB. It also schedules embedding jobs.

### Terminal 4 – Embedding worker
python -m scripts.run_embedding_worker


Loads BGE-M3, generates embeddings from document chunks and stores vectors in Qdrant.


## 4. Create and activate the virtual environment

Create a Python virtual environment:

```powershell
python -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install application dependencies:

```powershell
pip install -r requirements.txt
```

Install test dependencies if they are not already included:

```powershell
pip install pytest httpx
```

## 5. Configure environment variables

Create a `.env` file in the project root.

Use `.env.example` as the template.

Example configuration:

```env
APP_NAME=Knoxy
APP_ENV=development
DEBUG=true

DATABASE_URL=postgresql+psycopg://knoxy_user:YOUR_PASSWORD@localhost:5432/knoxy_db

MONGODB_URL=mongodb://localhost:27017/
MONGODB_DATABASE=knoxy

REDIS_URL=redis://localhost:6379/0
```

Replace the PostgreSQL password with your local database user's password.

If MongoDB authentication is enabled, configure `MONGODB_URL` with the appropriate credentials and authentication database.

**Security requirements:**

- Never commit `.env` to Git.
- Never put real passwords or tokens in `.env.example`.
- Do not log database credentials or other secrets.

## 6. Start the database services

Start PostgreSQL using its installed Windows service.

Start MongoDB Server using its installed service.

Start Redis in your WSL Ubuntu terminal:

```bash
redis-server
```

If Redis is already configured as a background service, make sure it is running instead of starting another instance.

Verify the connections using the project's scripts:

```powershell
python -m scripts.check_redis
```

```powershell
python -m scripts.init_mongodb
```

PostgreSQL connectivity can be verified through the existing application connection test or the readiness endpoint after starting FastAPI.

## 7. Initialize PostgreSQL

Make sure the PostgreSQL database and application user already exist.

Apply all Alembic migrations:

```powershell
alembic upgrade head
```

Check the current migration:

```powershell
alembic current
```

Check whether the SQLAlchemy models and database schema are synchronized:

```powershell
alembic check
```

The database should be at the latest migration revision.

## 8. Initialize MongoDB

Run:

```powershell
python -m scripts.init_mongodb
```

This script:

- Connects to MongoDB.
- Verifies connectivity using the ping command.
- Creates the required indexes for the `chunks` and `processing_results` collections.

The configured database name is `knoxy`.

## 9. Seed development data

Run:

```powershell
python -m scripts.seed
```

The seed script creates or reuses:

- Demo organization: `knoxy-demo`
- Demo user: `admin@knoxy.local`
- Organization membership with the `admin` role
- Sample TXT document
- First document version

Database: knoxy_db
User: knoxy_user

The sample file is created at:

```text
local_storage/seed/knoxy_sample.txt
```

The seed script is designed to be idempotent. Running it multiple times should not create duplicate seed records.

The demo user is not login-ready because the seed account does not contain a password hash.

## 10. Start the FastAPI application

Make sure the virtual environment is activated.

Run:

```powershell
uvicorn app.main:app --reload
```

The application should be available at:

```text
http://127.0.0.1:8000
```

### Available endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Welcome endpoint |
| GET | `/api/v1/health` | Application health check |
| GET | `/api/v1/ready` | Dependency readiness check |
| GET | `/docs` | Swagger API documentation |
| GET | `/openapi.json` | OpenAPI specification |

The readiness endpoint checks PostgreSQL, MongoDB, and Redis.

It returns HTTP 200 when all required dependencies are reachable and HTTP 503 when one or more dependencies are unavailable.

## 11. Run automated tests

Run all tests:

```powershell
pytest -v
```

Run only API tests:

```powershell
pytest tests/api -v
```

Run a specific test file:

```powershell
pytest tests/api/test_health.py -v
```

Run tests with coverage if `pytest-cov` is installed:

```powershell
pip install pytest-cov
pytest --cov=app --cov-report=term-missing
```

Tests should cover successful behavior, failure scenarios, validation, database constraints, and integration behavior.

## 12. Database and seed verification

### PostgreSQL

Useful commands:

```powershell
alembic current
alembic history
alembic check
```

Use pgAdmin or another PostgreSQL client to inspect:

- organizations
- users
- memberships
- documents
- document_versions
- tags
- document_tags
- audit_log

### MongoDB

Open MongoDB Compass and connect to:

```text
mongodb://localhost:27017/
```

Select the `knoxy` database and inspect:

- chunks
- processing_results

The collections may not contain processing records yet because document ingestion has not been implemented.

### Redis

Open WSL Ubuntu and run:

```bash
redis-cli ping
```

Expected response:

```text
PONG
```

## 13. Reset development data

**Warning: These operations are destructive. Use them only in your local development environment. Back up any data you need before resetting.**

Stop the FastAPI application first.

### 13.1 Reset PostgreSQL schema

If the migration downgrade operations are implemented and verified, run:

```powershell
alembic downgrade base
alembic upgrade head
```

This removes the migrated application schema and recreates it from the migrations.

### 13.2 Reset MongoDB collections

Open MongoDB Compass or `mongosh`, select the `knoxy` database, and run:

```javascript
db.chunks.deleteMany({});
db.processing_results.deleteMany({});
```

This removes collection records while retaining the collections and their indexes.

### 13.3 Reset Redis

Only if Redis database 0 is dedicated to this Knoxy development project, run:

```bash
redis-cli -n 0 FLUSHDB
```

This removes all keys from Redis database 0. Do not run it if other applications share that database.

### 13.4 Recreate development data

Return to PowerShell, activate the virtual environment, and run:

```powershell
python -m scripts.seed
```

Start the application again:

```powershell
uvicorn app.main:app --reload
```

## 14. Project structure

```text
Knoxy/
│
├── alembic/
│   ├── versions/
│   └── env.py
│
├── app/
│   ├── api/
│   │   └── v1/
│   │       └── health.py
│   │
│   ├── core/
│   │   ├── config.py
│   │   ├── mongodb.py
│   │   ├── postgres.py
│   │   └── redis.py
│   │
│   ├── models/
│   ├── repositories/
│   ├── schemas/
│   ├── services/
│   ├── storage/
│   ├── workers/
│   │
│   └── main.py
│
├── scripts/
│   ├── seed.py
│   ├── init_mongodb.py
│   └── check_redis.py
│
├── tests/
│   ├── api/
│   ├── concurrency/
│   ├── contract/
│   ├── integration/
│   ├── performance/
│   └── unit/
│
├── docs/
│   └── ADR/
│
├── local_storage/
│   └── seed/
│       └── knoxy_sample.txt
│
├── .env
├── .env.example
├── .gitignore
├── alembic.ini
├── requirements.txt
└── setup.md
```

## 15. Development workflow

For regular development:

1. Start PostgreSQL, MongoDB, and Redis.
2. Activate `.venv`.
3. Verify environment variables.
4. Apply migrations when the schema changes.
5. Run the seed script when development data is needed.
6. Start FastAPI using Uvicorn.
7. Run automated tests after making code changes.

## 16. Current implementation status

| Component | Status |
|---|---|
| Project structure and configuration | Completed |
| PostgreSQL connection | Completed |
| SQLAlchemy models | Completed |
| Alembic migrations | Completed |
| MongoDB connection and indexes | Completed |
| Redis connection and ping | Completed |
| Development seed script | Completed |
| FastAPI application factory | Completed |
| Health endpoint | Completed |
| Readiness endpoint | Completed |
| API health/readiness tests | Completed |
| Local setup documentation | Completed |

**Note:** This setup guide documents the current foundation milestone. Authentication, document upload APIs, background ingestion, and search are separate implementation stages.
