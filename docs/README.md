# Knoxy — Technical Design & Project Guide

> **Knoxy is a "company knowledge library" backend.** Organizations upload documents (PDF, Word, text). Knoxy reads them in the background, stores their content, and lets the right people search them — without ever mixing one company's data with another's.

This document explains the whole project from scratch, in plain language. You can use it to explain Knoxy to a new teammate, an interviewer, or a reviewer. Read it top to bottom once; after that, use the table of contents to jump around.

---

## Table of Contents

1. [What is Knoxy?](#1-what-is-knoxy)
2. [What problem does it solve?](#2-what-problem-does-it-solve)
3. [Key ideas explained simply](#3-key-ideas-explained-simply-read-this-first)
4. [The big picture (architecture)](#4-the-big-picture-architecture)
5. [Why we chose each technology](#5-why-we-chose-each-technology)
6. [The data: what is stored where](#6-the-data-what-is-stored-where)
7. [The code layers and the "one-way rule"](#7-the-code-layers-and-the-one-way-rule)
8. [Life stories: how the main features work](#8-life-stories-how-the-main-features-work)
9. [Security design](#9-security-design)
10. [Reliability design (what happens when things break)](#10-reliability-design-what-happens-when-things-break)
11. [API reference](#11-api-reference)
12. [File-by-file guide](#12-file-by-file-guide)
13. [Running the project locally](#13-running-the-project-locally)
14. [Testing](#14-testing)
15. [Design plan vs. what is built today](#15-design-plan-vs-what-is-built-today)
16. [Known gaps and suggested next steps](#16-known-gaps-and-suggested-next-steps)
17. [Glossary](#17-glossary)

---

## 1. What is Knoxy?

Knoxy is a **backend service** (an API — no screens yet) for managing documents inside organizations.

A user can:

- Sign up and log in.
- Create an **organization** (like "Acme Corp") and invite colleagues with different **roles**.
- **Upload** documents (PDF, DOCX, TXT up to 20 MB).
- Let Knoxy **process** each document in the background (read the text, break it into pieces, make it searchable).
- **Search** all documents in their organization and see highlighted snippets.
- **List, rename, tag, version and delete** documents.

Think of it as a very small, very secure "Google for your company's documents".

**Tech in one line:** Python + FastAPI (web API), PostgreSQL (main database), MongoDB (text pieces), Redis (cache, locks, job queue), RQ (background workers).

---

## 2. What problem does it solve?

Companies keep knowledge in scattered files. Someone uploads a policy PDF, someone else can't find it, and nobody knows which version is current. A shared system needs to solve several hard problems at once:

| Problem | How Knoxy solves it |
|---|---|
| **Many companies, one system.** Company A must never see Company B's files. | *Multi-tenancy*: every piece of data carries an `org_id`, and every query filters by it. |
| **Different people should do different things.** Interns shouldn't delete files. | *Roles*: admin, editor, viewer — each with a fixed list of allowed actions. |
| **Reading a 200-page PDF is slow.** The user shouldn't wait on a loading screen. | *Background processing*: the upload returns quickly; a separate worker reads the file afterwards. |
| **Finding things.** Folder browsing doesn't scale. | *Full-text search* with ranking and highlighted snippets. |
| **Double-clicks and network retries.** A user clicking "Upload" twice shouldn't create two documents. | *Idempotency key*: same key = same result, no duplicates. |
| **Things crash.** Servers restart, networks drop mid-job. | *Outbox pattern, retries, locks, dead-letter storage* so no document is silently lost. |
| **Accountability.** Who deleted that file? | *Audit log* records key actions. |
| **Stolen login tokens.** | Short-lived access tokens + rotating refresh tokens with theft detection. |

---

## 3. Key ideas explained simply (read this first)

You will see these words throughout the project. Here is what each means in everyday language.

**Multi-tenant / tenant isolation** — One running copy of Knoxy serves many companies ("tenants"). Like an apartment building: shared building, but each flat has its own lock. In code, "the lock" is the `org_id` check on every query.

**Authentication vs. Authorization**
- *Authentication* = "Who are you?" (login, tokens)
- *Authorization* = "What are you allowed to do?" (roles and permissions)

**JWT (token)** — After logging in, you get a signed digital "wristband". You show it with each request instead of sending your password again. We issue two kinds:
- *Access token*: lives **15 minutes**. Used for normal requests.
- *Refresh token*: lives **7 days**. Used only to get a new access token.

**Role-Based Access Control (RBAC)** — Each person in an organization has one role:
- **Admin** — everything (including delete, manage members)
- **Editor** — read, search, upload, edit
- **Viewer** — read and search only

**Transaction** — A group of database changes that succeed or fail *together*. Like a bank transfer: money leaves one account *and* arrives in another, or nothing happens at all.

**Background job / worker / queue** — Some tasks are slow. Instead of making the user wait, the API puts a "to-do note" on a queue (a waiting line). A separate program, the *worker*, picks up notes and does the work.

**Idempotent** — "Doing it twice has the same effect as doing it once." Pressing the elevator button 5 times doesn't call 5 elevators.

**Outbox pattern** — A safety trick. When we save a document, we *also* save a "please process this" note in the **same** database transaction. A small separate program later reads the notes and puts them on the queue. This guarantees we never save a document but forget to process it (or the reverse). More in [Section 8](#82-uploading-a-document-the-most-important-flow).

**Chunking** — Splitting a long document into smaller overlapping pieces (~500 words-ish "tokens" each). Useful later for AI features and precise retrieval.

**Full-text search** — Search that understands words, not just exact text. "running" also matches "run". Results are ranked by relevance.

**Dead letter** — The "lost mail" box. If a job fails every retry, we keep a record of it so a human can look at it later.

**Cache** — A small, fast memory of recent answers. If two people search the same thing within 60 seconds, the second answer comes from memory instead of the database.

---

## 4. The big picture (architecture)

### 4.1 The pieces

```
                           ┌───────────────────────────┐
   Client (app/Postman) ─▶ │     FastAPI web server    │  ← answers HTTP requests
                           │  (api → service → repo)   │
                           └───┬───────────┬───────────┘
                               │           │
              saves records    │           │  caches, locks, idempotency, sessions
                               ▼           ▼
                       ┌─────────────┐  ┌─────────────┐
                       │ PostgreSQL  │  │    Redis    │◀───────────────┐
                       │ (main data) │  │             │                │
                       └──────┬──────┘  └──────┬──────┘                │
                              │                │ job queue (RQ)        │
        outbox notes          │                ▼                       │
                              │        ┌───────────────┐   locks      │
              ┌───────────────▼──┐     │  Worker(s)    │──────────────┘
              │ Outbox dispatcher│────▶│ read file,    │
              │ (small loop)     │     │ chunk, index  │
              └──────────────────┘     └───┬───────┬───┘
                                           │       │
                                           ▼       ▼
                                    ┌──────────┐ ┌────────────┐
                                    │ MongoDB  │ │ PostgreSQL │
                                    │ (chunks) │ │ (search    │
                                    │          │ │  table)    │
                                    └──────────┘ └────────────┘

                     Uploaded files themselves live on disk: storage/documents/<org>/<doc>/<file>
```

### 4.2 Four separate running programs

When Knoxy runs fully, there are **four things** running:

1. **The API server** (`app/main.py`) — answers user requests.
2. **The outbox dispatcher** (`scripts/dispatch_outbox.py`) — moves "please process" notes from PostgreSQL onto the Redis queue.
3. **One or more workers** (`scripts/run_worker.py`) — do the slow document processing.
4. **The data stores** — PostgreSQL, MongoDB, Redis.

The API server and workers share the same code base but run as different processes. That's why a slow PDF never blocks someone trying to log in.

### 4.3 Architecture style: "modular monolith"

Knoxy is **one codebase deployed as one application** (a "monolith"), but organized into clean, separate modules (auth, organizations, documents, search…). This is the opposite of "microservices" where each feature is its own deployed service.

**Why:** Simpler to build, test, run and debug. We can split it later along the module lines if it ever needs to grow.
**Trade-off:** We don't get to practice problems that only exist in distributed systems (network failures between services, etc.).

---

## 5. Why we chose each technology

| Choice | What it does here | Why we chose it | Trade-off we accepted |
|---|---|---|---|
| **Python + FastAPI** | Web API framework | Fast to write, automatic request validation, automatic API docs at `/docs`, modern and popular | Python is slower than compiled languages (fine for this workload) |
| **PostgreSQL** | Users, orgs, roles, documents, versions, tags, audit log, outbox, search index | Rock-solid transactions, strict rules (foreign keys, check constraints), built-in full-text search with GIN indexes. Perfect for data that must be *correct*. | Heavier to set up than SQLite |
| **MongoDB** | Text chunks, processing results, dead letters | Chunk text is unpredictable in size and count (a PDF can produce thousands). Flexible documents fit better than strict table rows. | Two databases to operate; can't join across them |
| **Redis** | Caching, idempotency keys, locks, login sessions, job queue | One tool, many jobs; very fast; has expiry (TTL) built in | If Redis dies, those features stop (login refresh, queue). Mitigation: Redis persistence and graceful fallbacks (search still works without cache) |
| **RQ (Redis Queue)** | Runs background jobs with retries | Very simple, pure Python, easy to understand and debug | Fewer features than Celery (weaker monitoring tools) |
| **SQLAlchemy 2** | Talks to PostgreSQL from Python | Industry standard; models = tables | Learning curve |
| **Alembic** | Database migrations (versioned schema changes) | Standard partner of SQLAlchemy; lets us evolve tables safely and roll back | Auto-generated migrations must be reviewed by hand |
| **Argon2id** | Password hashing | Current best-practice, memory-hard, resists GPU cracking. Automatic salt. | Slightly slower login (intentional) |
| **PyJWT** | Make/verify tokens | Lightweight and standard | — |
| **PyMuPDF / python-docx** | Read text from PDF / DOCX | Reliable, fast text extraction | Scanned PDFs (images of text) have no text to extract — they're rejected |
| **LangChain text splitter + tiktoken** | Smart chunking by *token* count | Splits at natural boundaries (paragraphs, sentences) and counts tokens the way AI models do — ready for future AI/semantic features | Extra dependency just for splitting |
| **Pydantic** | Validates incoming/outgoing data | Bad input is rejected before it touches business logic | — |
| **Pytest** | Testing | Standard, powerful, simple | — |

### Decisions worth explaining in detail

**Why three data stores instead of one?**
Each is the best tool for its job:
- *Must-be-correct, relational data* → PostgreSQL
- *Big, flexible text blobs* → MongoDB
- *Fast, temporary, expiring data* → Redis

**Why is the raw file on disk and not in the database?**
Large binary files bloat databases. We store only the *path* in PostgreSQL. (In production this would move to cloud object storage like S3 — the storage code is isolated in one file, `app/core/storage.py`, to make that swap easy.)

**Why keep the extracted text in PostgreSQL *and* chunks in MongoDB?**
They serve different purposes:
- PostgreSQL `document_search` table → powers **keyword search today** (using its built-in text search engine).
- MongoDB `chunks` → small, overlapping pieces stored for **future features** (e.g., "show me the exact paragraph", or AI question-answering).

**Why Argon2 instead of bcrypt?** (Your original plan said bcrypt.) Argon2id is the newer recommended algorithm and the `argon2-cffi` library is easy to use correctly.

---

## 6. The data: what is stored where

### 6.1 PostgreSQL tables

| Table | Purpose | Important details |
|---|---|---|
| `users` | Accounts | Unique `email`; `hashed_password` (never the real password). Password is nullable to allow future social login. |
| `organizations` | Companies/teams | Unique URL-friendly `slug` (e.g. `acme-technologies`). |
| `memberships` | Who belongs to which org, with what role | Primary key = (user, org). Role limited by a database rule to admin/editor/viewer. |
| `documents` | One row per document | `org_id`, `title`, `file_type` (pdf/docx/txt), `status` (pending → processing → ready/failed), `version` (current version number), `idempotency_key`. |
| `document_versions` | Every version of a document | `storage_path`, `size_bytes`; unique per (document, version number); size must be > 0. |
| `document_search` | Extracted text + search index | Has a **generated `search_vector`** column (title weighted higher "A", body weight "B") with a **GIN index** for speed. |
| `tags` | Labels, per organization | Tag names unique within an org. |
| `document_tags` | Links documents ↔ tags | Many-to-many join table. |
| `audit_log` | "Who did what, when" | Action, resource, JSON detail; indexed by org + time (newest first). |
| `outbox_events` | The "please process this" notes | Status (pending/published/failed), attempt count, next-try time, lock-until time, last error. |

**Safety rules enforced by the database itself** (not just by Python):
- Foreign keys (you can't have a document in a non-existent org)
- `ON DELETE CASCADE` (delete an org → its members/documents/etc. are cleaned up)
- Check constraints (only valid statuses, file types and roles)
- Unique constraints (no duplicate emails, slugs, version numbers, tag names)

**Document status lifecycle:**

```
 pending ──▶ processing ──▶ ready
                  │
                  └──▶ failed   (only after all retries are used up)
```

### 6.2 MongoDB collections

| Collection | What's inside | Notes |
|---|---|---|
| `chunks` | One record per text piece: `org_id`, `document_id`, `version`, `chunk_index`, `text`, `token_count`, `start_index` | Unique index on (org, document, version, chunk_index) so re-running never creates duplicates. **Referenced** (not embedded) because one PDF can have thousands of chunks and a single Mongo record has a 16 MB cap. |
| `processing_results` | One summary per document: status, version, character/token/chunk counts, completion time, error | Small, so one record per document. |
| `dead_letters` | Jobs that failed permanently: event id, error, original payload | Unique per `event_id`. For human inspection. |

Mongo code only allows these three collection names — a typo can't accidentally create a rogue collection.

### 6.3 Redis keys

| Key pattern | Lifetime | Purpose |
|---|---|---|
| `session:<token id>` / `session-family:<family id>` | 7 days | Refresh-token tracking (details in [Section 9.2](#92-login-tokens-the-two-token-system)) |
| `knoxy:idempotency:<org>:<hash>` | 24 hours | Remembers a finished upload so a repeat returns the same answer |
| `knoxy:ingestion-lock:<hash>` | 30 minutes | "A worker is processing this document right now" |
| `search:<org>:<hash>` | 60 seconds | Cached search results |
| RQ keys | — | The job queue itself |

### 6.4 Files on disk

```
storage/documents/<org_id>/<document_id>/<random-name>.<ext>
```
The user's original filename is **never** used as a path (security). The database stores the *relative* path.

---

## 7. The code layers and the "one-way rule"

The `app/` folder is built in layers. Each layer only talks to the layer directly below it.

```
┌─────────────────────────────────────────────────────────┐
│ API layer      app/api/        "Front desk"             │
│  Receives HTTP requests, checks input shape, turns      │
│  errors into proper HTTP status codes (401, 403, 404…). │
└──────────────────────────┬──────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────┐
│ Service layer  app/services/   "The brain"              │
│  Business rules: who is allowed? what steps, in what    │
│  order? Owns transactions (commit / rollback).          │
└──────────────────────────┬──────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────┐
│ Repository layer  app/repositories/   "The librarian"   │
│  The ONLY place that writes database queries.           │
│  Never commits — the service decides when to commit.    │
└──────────────────────────┬──────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────┐
│ Data layer  app/models/, app/core/postgres|mongodb|redis│
│  Table definitions and connections.                     │
└─────────────────────────────────────────────────────────┘
```

**Supporting folders:** `app/schemas/` (input/output shapes), `app/core/` (shared tools: config, security, storage, locks…), `app/workers/` (background jobs).

**Why this matters:**
- *Easy testing* — you can test a business rule without a real web server or database query.
- *One place to look* — if a query is wrong, it's in a repository. If a rule is wrong, it's in a service.
- *Safer transactions* — because only services commit, multi-step operations are all-or-nothing.

> Small imperfection to know about: a few API files (`dependencies.py`, `memberships.py`) import a repository function directly, which bends the strict rule. See [Section 16](#16-known-gaps-and-suggested-next-steps).

---

## 8. Life stories: how the main features work

### 8.1 Sign up, log in, stay logged in

**Register** (`POST /auth/register`)
1. Email is cleaned (trimmed, lower-cased).
2. If already registered → `409 Conflict`.
3. Password is turned into an **Argon2id hash**; only the hash is stored.

**Login** (`POST /auth/login`)
1. Look up user, verify password hash. Wrong email *or* password gives the *same* error message (so attackers can't discover which emails exist).
2. Create a **new "family id"** (think: one login session on one device).
3. Create an **access token** (15 min) and a **refresh token** (7 days, tagged with the family id).
4. Register the refresh token in Redis as "active".

**Using the API** — every protected endpoint runs `get_current_user`:
> read token → verify signature, issuer, audience, expiry, and that it's an *access* token → find user in PostgreSQL → continue (or return 401).

**Refresh** (`POST /auth/refresh`) — trade an old refresh token for a brand-new pair. The old one is marked "used". (Protection against theft is explained in Section 9.2.)

**Logout** (`POST /auth/logout`) — marks the entire token family as revoked.

### 8.2 Uploading a document (the most important flow)

This is the heart of Knoxy. Read it slowly.

```
 USER                API/SERVICE                 DATABASE / REDIS              WORKER SIDE
  │  POST file         │                              │
  │ + Idempotency-Key  │                              │
  ├───────────────────▶│ 1. Is user an editor+ ?      │
  │                    │ 2. Seen this key before? ───▶│ (Postgres, then Redis)
  │                    │    yes → return old result   │
  │                    │ 3. Reserve key in Redis      │
  │                    │ 4. START TRANSACTION         │
  │                    │    - insert document (pending)
  │                    │    - save file to disk (checks size/type/content)
  │                    │    - insert version 1        │
  │                    │    - insert OUTBOX event ◀── "please process this"
  │                    │    - insert audit log        │
  │                    │    COMMIT (all-or-nothing)   │
  │◀───────────────────│ 5. Reply immediately         │
  │  "created"         │    (processing happens later)│
                                                      │
        ───────────  later, separately  ──────────────┘
  Dispatcher: claims pending outbox events → puts job on Redis queue → marks event "published"
  Worker: takes job → processes (see 8.3)
```

**Key protections in this flow:**

1. **Idempotency (no double uploads).** The client sends an `Idempotency-Key` header. Knoxy checks PostgreSQL, then reserves the key in Redis with an *owner token*. If the same key arrives again:
   - already finished → return the original result (HTTP 200 instead of 201)
   - still running → `409 Conflict` ("already processing")
   - Only the original request can mark the key "completed" or release it (uses small Redis Lua scripts so check-and-change is atomic).
2. **File safety (`storage.py`).**
   - Only `.pdf`, `.docx`, `.txt`.
   - Read in 1 MB pieces; abort the moment it passes 20 MB (so a huge file can't flood memory).
   - Empty files rejected.
   - **Content is checked, not just the name:** PDFs must start with `%PDF-`; DOCX must be a valid zip containing the Word parts; TXT must be valid UTF-8.
   - Saved with a random name to a `.tmp` file, then renamed — so a half-written file never looks complete.
   - If anything fails later, the file is deleted (no orphans).
3. **The transactional outbox.** The "please process" note is saved in the **same transaction** as the document. Either both exist or neither does. This solves the classic problem: *"What if the database saved but the queue was down?"* — the note just waits in the outbox until the queue is back.

### 8.3 Background processing (what the worker does)

When the worker receives a job (`process_document` in `app/workers/ingest.py`):

1. **Validate the job data** (org, document, version).
2. **Take a lock** in Redis for this exact (org, document, version). If another worker already holds it → skip. (No two workers process the same file at once.)
3. **Check if already done.** If a "completed" result for this version exists → skip, just make sure status is `ready`. (Safe to run twice.)
4. **Ask PostgreSQL for the truth:** file path and type come from the database, *not* from the job message (the message could be stale or tampered with).
5. Set status → `processing`.
6. **Extract text** (PDF page by page, DOCX paragraphs and tables in order, TXT as UTF-8). Includes path-traversal protection and a check that the file extension matches the declared type. Encrypted PDFs and scanned/empty files are rejected with a clear message.
7. **Chunk** the text (~500 tokens, 50 overlap).
8. **Save chunks** to MongoDB (upsert — re-running never duplicates; leftover old chunks are removed).
9. **Save text for search** into the PostgreSQL `document_search` table (the database generates the search index automatically).
10. **Clear the org's search cache** so new content is findable right away.
11. **Save a completion record** to MongoDB, then set status → `ready`.
12. **Release the lock** (only if this worker still owns it).

**If something fails:** the job is retried automatically (see Section 10). Only after the last retry fails does `on_ingestion_failure` run: status → `failed`, failure recorded in `processing_results`, and a **dead letter** saved in MongoDB.

### 8.4 Searching

`GET /orgs/{org_id}/search?q=...`

1. Check the user is a member with search permission (**before** touching the cache, so cached data can't leak to outsiders).
2. Build a cache key from the org + normalized query + page settings. If found in Redis → return instantly.
3. Otherwise query PostgreSQL's full-text search:
   - Only documents in **this org**, with status **ready**, and only the **current version**.
   - Ranked by relevance (title matches count more than body matches).
   - Returns a highlighted **snippet** (`<mark>…</mark>` around matches).
4. Store the answer in Redis for 60 seconds.
5. If Redis is down, search still works (just slower) — it logs a warning and carries on.

The cache is cleared for the org whenever a document is renamed or finishes processing.

### 8.5 Listing documents (two pagination styles)

- **Offset pagination** (`GET /orgs/{id}/documents`) — "page 3 of results". Supports filters (status, file type) and sorting (date, title, status, type, version). Returns a total count. Only whitelisted sort columns are allowed (prevents injection).
- **Cursor ("keyset") pagination** (`GET /orgs/{id}/documents/cursor`) — "give me what comes after *this* item". Much faster on huge lists and doesn't skip/repeat items when new documents arrive mid-browsing. The "cursor" is a tidy encoded bookmark of the last item's time + id. It fetches one extra row to know if more pages exist.

### 8.6 Organizations and members

- **Create org:** makes the organization *and* makes the creator its first **admin** — in one transaction. A URL-friendly slug is generated (`Acme Technologies` → `acme-technologies`); collisions get a random suffix.
- **Add member:** admin-only; the person must already have an account; duplicates blocked.
- **Change role / remove member:** admin-only; **the last admin can never be demoted or removed** (an org can't be left ownerless).
- **List members:** any member can view.

### 8.7 Versions and tags

- **Versions:** each document can have multiple versions. When a new version is added, the document row is **locked** (`SELECT … FOR UPDATE`) so two people adding versions at the same moment get 2 and 3 instead of both getting 2.
- **Tags:** org-wide labels you can attach/detach on documents. Tags and documents must belong to the same org.

### 8.8 Update and delete

- **Rename** (editor+): updates the title, the search-index title, adds an audit record, clears the search cache — all in one transaction.
- **Delete** (admin only): writes the audit record first, then removes the document (database cascades remove versions, tags links, and search rows).

---

## 9. Security design

### 9.1 Layered protection summary

| Threat | Defence |
|---|---|
| Reading another company's data | `org_id` on every table/collection, every query filters by it, membership checked before every action. Tests prove isolation. |
| Doing things above your role | Central permission table in `authorization_service.py`. Unknown permission names raise an error (typos fail loudly). |
| Password theft from database | Argon2id hashes with automatic unique salts. |
| Guessing which emails exist | Same error for "wrong email" and "wrong password". |
| Forged tokens | Signed (HS256), with issuer + audience + type + expiry checks; secret must be ≥ 32 characters or the app refuses to issue tokens. |
| Stolen refresh token | Rotation + reuse detection (below). |
| Malicious uploads | Extension whitelist, content sniffing, size cap, random file names, path-traversal checks. |
| Duplicate/replayed uploads | Idempotency keys. |
| SQL injection | SQLAlchemy parameterized queries; sort columns whitelisted. |

### 9.2 Login tokens: the two-token system

- **Access token (15 min):** sent with every request. If stolen, it's useful only briefly.
- **Refresh token (7 days):** used only to get new tokens. Every time it's used, it's **replaced** by a new one and the old one is marked `used` ("rotation").
- Tokens from one login belong to a **family**.
- **Reuse detection:** if someone presents a refresh token that was *already used*, that means either the user or a thief has an old copy. Knoxy can't tell which, so it **revokes the whole family** — everyone with that login chain must log in again. This turns a stolen-token attack into an easily noticed logout.
- These steps run as small Redis scripts so "check status + change status" can't be interrupted halfway.

### 9.3 Secrets

All settings (database URLs, JWT secret) come from environment variables / a `.env` file, which is git-ignored. Nothing secret is in the code.

---

## 10. Reliability design (what happens when things break)

| Failure | What Knoxy does |
|---|---|
| User double-clicks upload | Idempotency key → one document. |
| Database commit fails after file was saved | File is deleted; transaction rolled back. |
| Redis queue is down when a document is uploaded | Outbox note stays in PostgreSQL; dispatcher retries with backoff (5 s, 10 s, 20 s, 40 s… up to 5 tries, then marked `failed`). |
| Dispatcher crashes mid-way | Events are "locked" for 60 s; the lock expires, another dispatcher picks them up. Job IDs are deterministic (`outbox-<id>`) so the same event can't be queued twice. |
| Two dispatchers run at once | `FOR UPDATE SKIP LOCKED` — each grabs different events. |
| Worker crashes mid-job | The lock expires (30 min); RQ retries. |
| Two workers get the same job | Redis lock — second one skips. |
| Same job delivered twice after success | "Already completed" check → no-op. |
| Processing error (bad file, temporary glitch) | RQ retries 3 more times, waiting 10 s, 30 s, 60 s. |
| All retries fail | Status = `failed`, `processing_results` records the error, **dead letter** saved in MongoDB. |
| Redis cache down during search | Falls back to PostgreSQL; search keeps working. |
| Dependencies down at worker start | `check_worker_dependencies` pings Postgres, MongoDB, Redis and refuses to start if any is down. |
| Is the API ready to take traffic? | `GET /api/v1/ready` checks all three databases and returns `503` if any fail. |

---

## 11. API reference

All routes start with `/api/v1`. Protected routes need the header `Authorization: Bearer <access_token>`. Interactive docs are available at `/docs` when the server runs.

### Health
| Method | Path | Who | What |
|---|---|---|---|
| GET | `/health` | Anyone | "Is the app alive?" |
| GET | `/ready` | Anyone | Checks PostgreSQL, MongoDB, Redis; 503 if any is down |

### Authentication
| Method | Path | What |
|---|---|---|
| POST | `/auth/register` | Create account (email + password 8–128 chars) |
| POST | `/auth/login` | Returns access + refresh tokens |
| POST | `/auth/refresh` | Swap a refresh token for a new pair |
| POST | `/auth/logout` | Revoke the login session |
| GET | `/auth/me` | Who am I? |

### Organizations & Members
| Method | Path | Who | What |
|---|---|---|---|
| POST | `/orgs` | Any logged-in user | Create org (you become admin) |
| POST | `/orgs/{org_id}/members` | Admin | Add member by email + role |
| GET | `/orgs/{org_id}/members` | Any member | List members |
| PATCH | `/orgs/{org_id}/members/{user_id}` | Admin | Change role |
| DELETE | `/orgs/{org_id}/members/{user_id}` | Admin | Remove member |

### Documents
| Method | Path | Min. role | What |
|---|---|---|---|
| POST | `/orgs/{org_id}/documents` | Editor | Upload (multipart `file`, optional `title`, **required** `Idempotency-Key` header). 201 = new, 200 = repeat |
| GET | `/orgs/{org_id}/documents` | Viewer | List: `limit`, `offset`, `status`, `file_type`, `sort_by`, `sort_order` |
| GET | `/orgs/{org_id}/documents/cursor` | Viewer | List using cursor pagination |
| GET | `/orgs/{org_id}/documents/{id}` | Viewer | One document |
| PATCH | `/orgs/{org_id}/documents/{id}` | Editor | Rename |
| DELETE | `/orgs/{org_id}/documents/{id}` | Admin | Delete |

### Versions & Tags
| Method | Path | Min. role | What |
|---|---|---|---|
| POST | `/orgs/{org_id}/documents/{id}/versions` | Editor | Add a version record |
| GET | `/orgs/{org_id}/documents/{id}/versions` | Viewer | List versions (newest first) |
| POST | `/orgs/{org_id}/tags` | Editor | Create a tag |
| GET | `/orgs/{org_id}/tags` | Viewer | List org tags |
| POST | `/orgs/{org_id}/documents/{id}/tags` | Editor | Attach tag (`tag_id`) |
| GET | `/orgs/{org_id}/documents/{id}/tags` | Viewer | Tags on a document |
| DELETE | `/orgs/{org_id}/documents/{id}/tags/{tag_id}` | Editor | Detach tag |

### Search
| Method | Path | Min. role | What |
|---|---|---|---|
| GET | `/orgs/{org_id}/search?q=…&limit=…&offset=…` | Viewer | Ranked results with highlighted snippets (`q` is 2–200 characters) |

### Permission table (who can do what)

| Permission | Viewer | Editor | Admin |
|---|:---:|:---:|:---:|
| documents:read | ✅ | ✅ | ✅ |
| documents:search | ✅ | ✅ | ✅ |
| documents:upload | ❌ | ✅ | ✅ |
| documents:edit (rename, tags) | ❌ | ✅ | ✅ |
| documents:delete | ❌ | ❌ | ✅ |
| members:manage | ❌ | ❌ | ✅ |
| audit:read, organization:manage | ❌ | ❌ | ✅ |

---

## 12. File-by-file guide

### 12.1 Top level

| File | What it does |
|---|---|
| `requirements.txt` | List of Python libraries (with pinned versions) the project needs. |
| `alembic.ini` | Settings for the migration tool. |
| `.gitignore` | Tells Git to ignore secrets (`.env`), caches, virtual env, and uploaded files. |
| `docs/Knoxy – Project Design & Planning.docx` | The original planning document (requirements, architecture plan, decisions). |
| `docs/ADR/` | Reserved folder for Architecture Decision Records (currently empty). |

### 12.2 `alembic/` — database version control

| File | What it does |
|---|---|
| `env.py` | Connects Alembic to the app's settings and models so it knows the database URL and table shapes. |
| `script.py.mako` | Template Alembic uses to generate new migration files. |
| `versions/c93df02a0346_create_initial_schema.py` | **Migration 1:** creates organizations, users, memberships, documents, document_versions, tags, document_tags, audit_log, with indexes and rules. |
| `versions/a7b92c41d6e0_create_outbox_events.py` | **Migration 2:** adds the `outbox_events` table. |
| `versions/b8c4e21f9a10_add_document_search_index.py` | **Migration 3:** adds `document_search` with the generated search column and GIN index. |

### 12.3 `app/main.py`
Builds the FastAPI application ("application factory"), plugs in every router under `/api/v1`, and has a welcome route at `/`. Running it directly starts the dev server on `127.0.0.1:8000`.

### 12.4 `app/core/` — shared building blocks

| File | What it does |
|---|---|
| `config.py` | Reads all settings from environment variables (DB URLs, JWT secret, token lifetimes, storage folder, 20 MB limit). |
| `postgres.py` | Creates the PostgreSQL connection engine and `get_db()` (gives each request its own database session, closes it afterward). |
| `mongodb.py` | MongoDB connection, ping check, **allow-list of collection names**, and index creation (with a safety check that reuses existing indexes). |
| `redis.py` | Redis client (text mode) + ping/close helpers. |
| `queue.py` | The two RQ queues: `document_ingestion` (real work) and `knoxy_worker_smoke` (test). Uses a separate Redis connection in byte mode, which RQ requires. |
| `security.py` | Hash and verify passwords with Argon2id. |
| `tokens.py` | Create and decode JWTs; enforces required fields, issuer, audience, token type; refuses weak secrets. |
| `refresh_sessions.py` | Redis Lua scripts for registering, rotating and revoking refresh-token families (with reuse detection). |
| `idempotency.py` | Redis logic for the upload Idempotency-Key: reserve → complete → release, owner-checked. |
| `storage.py` | Safe file saving: size limit, content validation, random names, temp-then-rename, safe deletion with path checks. |
| `worker_lock.py` | Per-document Redis lock for workers (owner token + safe release script, 30-min expiry). |

### 12.5 `app/models/` — table definitions (Python classes ↔ database tables)

| File | Table |
|---|---|
| `base.py` | Shared base class for all models. |
| `user.py` | `users` |
| `organization.py` | `organizations` |
| `membership.py` | `memberships` |
| `documents.py` | `documents` (with status/type rules and indexes) |
| `document_version.py` | `document_versions` |
| `document_search.py` | `document_search` (text + generated search vector + GIN index) |
| `tag.py`, `document_tag.py` | `tags`, `document_tags` |
| `audit_log.py` | `audit_log` |
| `outbox_event.py` | `outbox_events` |
| `__init__.py` | Imports all models in one place (so Alembic sees them all). |

### 12.6 `app/schemas/` — the shape of requests and responses

| File | Defines |
|---|---|
| `auth.py` | Register, login, token, refresh, logout, user response |
| `organization.py` | Create-org request (name 2–120 chars), org response |
| `membership.py` | Add member, change role, member response (roles limited to the 3 valid ones) |
| `document.py` | Rename request, document response |
| `document_listing.py` | Offset and cursor list responses; allowed status/type values |
| `document_version.py` | Version create/response |
| `tag.py` | Tag create/response, attach-tag request |
| `search.py` | Search result and response |
| `document_metadata_service.py` | ⚠️ **Misplaced file** — this is an exact copy of `services/document_metadata_service.py` and doesn't belong in `schemas/`. Safe to delete. |

### 12.7 `app/api/` — HTTP layer

| File | What it does |
|---|---|
| `dependencies.py` | `get_current_user` — the login check used by every protected route. |
| `v1/health.py` | `/health`, `/ready`. |
| `v1/auth.py` | Register, login, refresh, logout, me. |
| `v1/organizations.py` | Create org. |
| `v1/memberships.py` | Add/list/change/remove members. |
| `v1/documents.py` | Upload, list (offset + cursor), get, rename, delete. |
| `v1/document_metadata.py` | Versions and tags endpoints. |
| `v1/search.py` | Search endpoint. |

### 12.8 `app/services/` — business logic

| File | What it does |
|---|---|
| `auth_service.py` | Register, login, refresh, logout logic and their error types. |
| `authorization_service.py` | The role/permission table and `authorize_organization_action()` — the gatekeeper used by almost every feature. |
| `organization_service.py` | Org creation + slug generation + making creator admin (one transaction). |
| `membership_service.py` | Member management rules incl. "last admin" protection. |
| `document_service.py` | Upload (incl. idempotent wrapper), rename, delete, get. Writes document + version + outbox + audit in one transaction. |
| `document_listing_service.py` | Authorization + offset/cursor pagination, cursor encode/decode. |
| `document_metadata_service.py` | Versions and tags logic. |
| `document_extraction_service.py` | Safely finds the stored file and extracts text from PDF/DOCX/TXT. |
| `chunking_service.py` | Splits text into token-based overlapping chunks; counts tokens. |
| `search_service.py` | Search with Redis caching and cache invalidation. |
| `outbox_dispatcher.py` | Claims outbox events, enqueues RQ jobs, marks published or schedules retry. |

### 12.8b `app/repositories/` — database access

| File | What it does |
|---|---|
| `user_repository.py` | Find/create users. |
| `organization_repository.py` | Find/create organizations. |
| `membership_repository.py` | Memberships, member lists, admin count. |
| `document_repository.py` | Create/get/update/delete documents; find by idempotency key. |
| `document_listing_repository.py` | Filtered, sorted, paginated lists (offset and cursor). |
| `document_version_repository.py` | Version numbering, row locking, version list. |
| `document_processing_repository.py` | Worker-only: trusted file info lookup and status updates (always org-scoped). |
| `document_search_repository.py` | Insert/update search text, update titles, run ranked full-text search. |
| `tag_repository.py` | Tags and tag links. |
| `audit_repository.py` | Write and read audit entries. |
| `outbox_repository.py` | Create, claim (with skip-locked), publish, fail/retry outbox events. |
| `mongo/chunk_repository.py` | Save (bulk upsert), get, count, delete chunks. |
| `mongo/processing_result_repository.py` | Save/get/delete processing summaries. |
| `mongo/dead_letter_repository.py` | Save/get dead letters. |
| `postgres/` | Empty folder (leftover from the original plan). |

### 12.9 `app/workers/`

| File | What it does |
|---|---|
| `ingest.py` | **The main job** (`process_document`) and the final-failure handler (`on_ingestion_failure`). |
| `health.py` | Checks all three data services are reachable before a worker starts. |
| `tasks.py` | A tiny "smoke test" job to confirm workers run. |

### 12.10 `scripts/` — command-line helpers

| File | Use it to |
|---|---|
| `run_worker.py` | Start a background worker (uses a Windows-friendly worker on Windows; enables the scheduler needed for retry delays). |
| `run_worker_old.py` | ⚠️ Older version of the worker launcher (no scheduler → retry delays wouldn't work). Can be deleted. |
| `dispatch_outbox.py` | Run the outbox dispatcher (`--once` or a loop with `--interval` and `--batch-size`). |
| `init_mongodb.py` | Create MongoDB indexes. Run once per environment. |
| `backfill_document_search.py` | Re-index already-processed documents into the search table (useful after adding search). |
| `seed.py` | Create demo data (demo org, admin user, a welcome document). |
| `test_connections.py`, `check_redis.py`, `check_worker.py` | Quick "can I reach my services?" checks. |
| `enqueue_worker_smoke_test.py` | Put a test job on the queue to verify the worker. |

---

## 13. Running the project locally

> You need PostgreSQL, MongoDB and Redis running locally (the planned Docker Compose file is not in the project yet).

```bash
# 1. Create & activate a virtual environment, then install libraries
pip install -r requirements.txt

# 2. Create a .env file in the project root
#    DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/knoxy
#    MONGODB_URL=mongodb://localhost:27017/
#    MONGODB_DATABASE=knoxy
#    REDIS_URL=redis://localhost:6379/0
#    JWT_SECRET_KEY=<a random string of at least 32 characters>
#    (optional) STORAGE_DIR, ACCESS_TOKEN_EXPIRE_MINUTES, REFRESH_TOKEN_EXPIRE_DAYS, DEBUG

# 3. Create PostgreSQL tables
alembic upgrade head

# 4. Create MongoDB indexes
python -m scripts.init_mongodb

# 5. (Optional) demo data
python -m scripts.seed

# 6. Start the pieces — each in its own terminal:
uvicorn app.main:app --reload                 # the API  → http://127.0.0.1:8000/docs
python -m scripts.dispatch_outbox             # the outbox dispatcher
python -m scripts.run_worker                  # a background worker (run more for more speed)
```

**Try it:** register → login → create org → upload a PDF with an `Idempotency-Key` header → wait a few seconds → check the document status becomes `ready` → search for a word from inside it.

---

## 14. Testing

Run with `pytest`. There are ~65 tests covering:

| Area | What's verified |
|---|---|
| Health | `/health` and `/ready` (success and failure cases) |
| Authorization | Every role × permission combo; non-members blocked; unknown permissions rejected |
| Tenant isolation | Documents and Mongo data can't be read across organizations |
| Mongo repositories | Save, no duplicates, sort order, delete scoping, removing stale chunks |
| Extraction | PDF/DOCX/TXT success; empty, invalid, wrong-extension, missing, path-traversal and absolute-path failures |
| Chunking | Positions of chunks match the original text |
| Search | Returns results; **cache failure doesn't break search** |
| Worker | Full pipeline, duplicate job skipped, completed job is a no-op, bad payload rejected, lock behaviour |
| Integration | A real end-to-end ingestion with live services (only runs when `RUN_INGESTION_INTEGRATION=1`) |

Not yet covered: auth/refresh-token flows, upload/idempotency, outbox dispatcher, membership rules, listing/cursor pagination, versions/tags. Empty placeholder folders exist for `unit/`, `contract/`, `concurrency/`, `performance/`.

---

## 15. Design plan vs. what is built today

Your original planning document set a target. Here is an honest comparison, which is useful if anyone compares the README to the plan.

### ✅ Built (and sometimes improved)
- Register/login with JWT; **stronger refresh-token system** than planned (rotation + reuse detection + logout)
- Organizations, members, 3 roles, last-admin protection
- Upload with 20 MB limit, content validation, idempotency (Postgres + Redis)
- Background extraction → chunking → MongoDB → `ready`
- **Transactional outbox** (an upgrade over the original "enqueue directly" plan)
- Retries, dead-letter storage, worker locks, idempotent workers
- Full-text search with GIN index, ranking, snippets, caching
- Offset **and** cursor pagination with filters and sorting
- Versions and tags
- Audit log writes
- Health and readiness checks
- Alembic migrations, tenant-isolation tests

### 🔄 Built differently from the plan
| Plan said | Reality |
|---|---|
| bcrypt for passwords | **Argon2id** |
| MongoDB via Motor (async) | **PyMongo** (synchronous) |
| Update endpoint is `PUT` with optimistic locking | **`PATCH`**, no version-check locking yet (row locking is used only when adding versions) |
| Delete is a *soft* delete | **Hard delete** (row actually removed) |
| Retries at 30 s / 5 min / 30 min | **10 s / 30 s / 60 s** |
| Upload returns `202 Accepted` | Returns `201 Created` (or `200` for repeats) |
| Idempotency key optional header | **Required** header |
| Lock lasts 30 s | Lock lasts **30 min** (safer for large files) |
| Response envelope `{data, meta, error}` | Plain JSON responses |
| Separate `orgs.py`, `audit_service.py`, `notify.py` | Different file layout (`organizations.py`, `memberships.py`, `document_metadata.py`); no notify worker |

### ❌ Not built yet
- Google OAuth login
- Rate limiting (60 searches/min, 10 uploads/min)
- Audit-log **read** endpoint (`GET /orgs/{id}/audit`) — the data is written, the repo function exists, but no API exposes it
- `/metrics` (Prometheus), structured JSON logs, request IDs, OpenTelemetry tracing
- Circuit breaker on external calls
- Docker Compose / Dockerfile / `.env.example`, CI pipeline
- Performance work (1M-row seed, `EXPLAIN ANALYZE` before/after)
- `AI_USAGE.md`, `DEBUGGING.md`, ADR documents
- 80% coverage target, custom lint rule enforcing the layer rule
- Dead-letter admin endpoint, "DocumentReady" notification event

---

## 16. Known gaps and suggested next steps

These are things I noticed while reading the code. None stop the project from working, but a reviewer may ask about them.

**Correctness / data hygiene**
1. **Deleting a document leaves leftovers.** The database rows go, but the file on disk and MongoDB chunks/processing results are not deleted, and the search cache isn't cleared. *Fix:* clean up Mongo + file after commit, and call `invalidate_org_search_cache`.
2. **Adding a version (`POST …/versions`) takes a `storage_path` from the client** instead of an uploaded file, and doesn't trigger processing. A client could point at any path string. *Fix:* make it a real file upload that goes through the same safe storage + outbox flow as the first upload.
3. **The idempotency key is globally unique in PostgreSQL** (column-level `unique=True`) but looked up per organization. Two orgs using the same key would collide. *Fix:* make uniqueness `(org_id, idempotency_key)`.
4. **Race on duplicate tag attachment** and tag creation returns a raw database error if the name already exists — should map to a friendly `409`.
5. **Org creation: the app checks for the slug, then inserts.** Under a rare race, two creations could collide; the database constraint catches it and returns 409, which is acceptable.

**Structure / cleanliness**
6. Remove `schemas/document_metadata_service.py` (misplaced duplicate) and `scripts/run_worker_old.py`.
7. Empty folders/files: `repositories/postgres/`, `docs/ADR/`, `tests/services/document_service.py`, and several empty test folders.
8. A few API files import repositories directly (`dependencies.py`, `memberships.py`), against the "api → service → repository" rule. Move those calls into services.
9. `main.py` has unused imports and a block of commented-out practice code to clean up.
10. Dead code in `document_service.py`: the old `create_document` and `list_documents` functions are no longer used by any route.
11. `document_metadata.py` and `memberships.py` use broad `except Exception` handlers — a failing handler could return an empty response instead of an error. Prefer catching specific exceptions.
12. `requirements.txt` has a few unpinned libraries (`pymupdf-lite`, `python-docx`, `langchain-text-splitters`, `tiktoken`) — pin them for reproducible installs.

**Suggested roadmap (in a sensible order)**
1. Fix the items above (deletion cleanup, versions-via-upload, idempotency uniqueness).
2. Add Docker Compose + `.env.example` so anyone can start the project with one command.
3. Add rate limiting and the audit-log read endpoint.
4. Add structured logging, request IDs, and `/metrics`.
5. Add tests for auth, upload/idempotency, outbox, memberships and pagination; set up CI.
6. Performance demo (seed 1M documents, show `EXPLAIN ANALYZE` before/after indexes).
7. Later: S3 storage, Google login, semantic (AI) search using the stored chunks.

---

## 17. Glossary

| Term | Meaning |
|---|---|
| **API** | A set of web addresses programs use to talk to Knoxy |
| **Alembic migration** | A versioned script that changes the database structure |
| **Argon2id** | A modern password-scrambling method |
| **Audit log** | A history of important actions |
| **Cache / TTL** | Short-term memory of answers / how long it lasts |
| **Chunk** | A small overlapping piece of a document's text |
| **Cursor pagination** | Paging by "what comes after this item" |
| **Dead letter** | Record of a job that failed permanently |
| **Dispatcher** | Program that moves outbox notes onto the job queue |
| **FastAPI** | The Python web framework |
| **GIN index** | A database index that makes text search fast |
| **Idempotency key** | A unique label so repeated requests are recognised |
| **JWT** | A signed digital pass proving who you are |
| **Lua script (Redis)** | A tiny program Redis runs as one uninterruptible step |
| **Lock** | A "someone is working on this" marker |
| **Multi-tenant** | Many organizations sharing one system, kept apart |
| **Outbox pattern** | Saving a "to-do" note in the same transaction as the data |
| **RBAC** | Permissions determined by role |
| **RQ** | The Python job-queue library using Redis |
| **Refresh token** | Long-lived token used only to get new access tokens |
| **Repository** | Code that talks directly to a database |
| **Tenant** | One organization/company |
| **Token (text)** | A small unit of text (~¾ of a word) used to size chunks |
| **Transaction** | A group of changes that all succeed or all fail |
| **tsvector** | PostgreSQL's pre-processed searchable form of text |
| **Worker** | A background program that performs queued jobs |

---

*This README describes Knoxy's backend as of its current state in the repository. Update Section 15 and Section 16 as items are completed.*
