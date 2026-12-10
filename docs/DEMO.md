# Knoxy — Live Demo Guide (Postman Walkthrough)

> A step-by-step script for demonstrating Knoxy from **registration → login → organization → upload → background processing → search → roles → security → failures → delete**.
>
> For every step you get: **what to say**, **exactly what to send in Postman**, **what response to expect**, **which files in the code are involved and what each one does**, and **what to show behind the curtain** (database / Redis / MongoDB).

All JSON responses in this guide are **examples**. IDs, timestamps, tokens and rank numbers will be different on your machine.

---

## Table of Contents

- [Part A — Before the demo](#part-a--before-the-demo)
  - [A1. The story we will tell](#a1-the-story-we-will-tell)
  - [A2. Start the services](#a2-start-the-services)
  - [A3. Set up Postman](#a3-set-up-postman)
  - [A4. Prepare the sample files](#a4-prepare-the-sample-files)
  - [A5. Open the "behind the curtain" tools](#a5-open-the-behind-the-curtain-tools)
  - [A6. Time plan](#a6-time-plan)
- [Part B — The demo, step by step](#part-b--the-demo-step-by-step)
  - [Step 0 — Health and readiness](#step-0--health-and-readiness)
  - [Step 1 — Register a user](#step-1--register-a-user)
  - [Step 2 — Log in](#step-2--log-in)
  - [Step 3 — "Who am I?" (how tokens protect the API)](#step-3--who-am-i-how-tokens-protect-the-api)
  - [Step 4 — Create an organization](#step-4--create-an-organization)
  - [Step 5 — Add a team member](#step-5--add-a-team-member)
  - [Step 6 — Upload a document](#step-6--upload-a-document)
  - [Step 7 — Background processing (the magic part)](#step-7--background-processing-the-magic-part)
  - [Step 8 — Repeat the upload (idempotency)](#step-8--repeat-the-upload-idempotency)
  - [Step 9 — Bad uploads are rejected](#step-9--bad-uploads-are-rejected)
  - [Step 10 — Get and list documents](#step-10--get-and-list-documents)
  - [Step 11 — Search](#step-11--search)
  - [Step 12 — Roles and permissions](#step-12--roles-and-permissions)
  - [Step 13 — Tenant isolation (company A vs company B)](#step-13--tenant-isolation-company-a-vs-company-b)
  - [Step 14 — Rename, tags and versions](#step-14--rename-tags-and-versions)
  - [Step 15 — Refresh tokens, theft detection and logout](#step-15--refresh-tokens-theft-detection-and-logout)
  - [Step 16 — Reliability demos](#step-16--reliability-demos)
  - [Step 17 — Delete and audit log](#step-17--delete-and-audit-log)
  - [Step 18 — Wrap-up](#step-18--wrap-up)
- [Part C — Reference](#part-c--reference)
  - [C1. Endpoint cheat sheet](#c1-endpoint-cheat-sheet)
  - [C2. What the status codes mean](#c2-what-the-status-codes-mean)
  - [C3. Troubleshooting during the demo](#c3-troubleshooting-during-the-demo)
  - [C4. Questions people usually ask (with answers)](#c4-questions-people-usually-ask-with-answers)
  - [C5. Resetting between demos](#c5-resetting-between-demos)

---

# Part A — Before the demo

## A1. The story we will tell

We follow a small company called **Acme**.

| Person | Role in the story | Used for |
|---|---|---|
| **Alice** | Starts Acme and becomes its **admin** | Almost everything |
| **Carol** | A colleague added as **viewer**, later promoted to **editor** | Showing roles |
| **Dave** | Works at a *different* company, **Globex** | Showing that companies can't see each other's data |

**One-sentence pitch to open with:**
> "Knoxy is a secure document library for companies. You upload a file, Knoxy reads it in the background, and everyone in your company can search it — but nobody outside your company can ever see it."

## A2. Start the services

You need **three databases** and **three Knoxy programs** running.

**Databases (must already be running):** PostgreSQL, MongoDB, Redis.

**Check first** (from the project root, with your virtual environment active):

```bash
python -m scripts.test_connections
```
You should see `PostgreSQL: CONNECTED`, `MongoDB: CONNECTED`, `Redis: CONNECTED`.

**One-time setup** (if not already done):

```bash
alembic upgrade head              # creates the PostgreSQL tables
python -m scripts.init_mongodb    # creates MongoDB indexes
```

**Start Knoxy — three terminals, all from the project root:**

| Terminal | Command | What it is |
|---|---|---|
| 1 — API | `uvicorn app.main:app --reload` | Answers Postman requests |
| 2 — Dispatcher | `python -m scripts.dispatch_outbox` | Moves "please process this" notes onto the job queue |
| 3 — Worker | `python -m scripts.run_worker` | Does the slow work (reading files) |

> **Tip:** Put the three terminal windows side by side so the audience can see logs appear while you click in Postman. It makes the background processing very visible.

> **Tip for demo day:** In your `.env`, set `ACCESS_TOKEN_EXPIRE_MINUTES=120` so your login doesn't expire mid-demo. (Normal value is 15; you will explain that in Step 15.) Restart the API after changing it.

Open `http://127.0.0.1:8000/docs` once in a browser — that's the automatic API documentation FastAPI generates. You can mention it, but we'll use Postman.

## A3. Set up Postman

### Environment variables

Create a Postman **Environment** called `Knoxy Local` with these variables:

| Variable | Initial value | Filled by |
|---|---|---|
| `base_url` | `http://127.0.0.1:8000/api/v1` | You |
| `alice_access` | *(empty)* | Login test script |
| `alice_refresh` | *(empty)* | Login test script |
| `carol_access` | *(empty)* | Login test script |
| `dave_access` | *(empty)* | Login test script |
| `org_id` | *(empty)* | Create-org test script |
| `globex_org_id` | *(empty)* | Create-org test script |
| `doc_id` | *(empty)* | Upload test script |
| `carol_id` | *(empty)* | Register test script |
| `tag_id` | *(empty)* | Create-tag test script |

### Collection layout

Create one Collection `Knoxy` with folders:

```
Knoxy
├── 00 Health
├── 01 Auth
├── 02 Organizations & Members
├── 03 Documents
├── 04 Search
└── 05 Tags & Versions
```

### Auto-save scripts (paste into the request's **Tests** tab)

**For login requests** (change the variable names for Carol / Dave):
```javascript
const j = pm.response.json();
pm.environment.set("alice_access", j.access_token);
pm.environment.set("alice_refresh", j.refresh_token);
```

**Register Carol** (to remember her user id):
```javascript
pm.environment.set("carol_id", pm.response.json().id);
```

**Create organization** (Alice → `org_id`; for Dave use `globex_org_id`):
```javascript
pm.environment.set("org_id", pm.response.json().id);
```

**Upload document:**
```javascript
pm.environment.set("doc_id", pm.response.json().id);
```

**Create tag:**
```javascript
pm.environment.set("tag_id", pm.response.json().id);
```

### How to send the login token

For every protected request: **Authorization tab → Type: Bearer Token → Token: `{{alice_access}}`** (or `{{carol_access}}`, `{{dave_access}}` depending on who is acting).

> Say out loud who is acting in each request: "This is Alice calling" / "Now Carol".

## A4. Prepare the sample files

Create these small files on your computer.

**`leave_policy.txt`**
```text
Acme Leave Policy

Employees receive 24 days of paid vacation every year. Vacation requests
must be approved by the manager at least two weeks in advance.
Sick leave is separate from vacation days and requires no advance notice.
```

**`remote_work_guide.txt`**
```text
Remote Work Guide

Employees may work remotely up to three days per week. Remote work requires
a stable internet connection and approval from the manager.
Vacation days cannot be combined with remote work days.
```

**`falcon_plan.txt`** *(this one belongs to Dave's company)*
```text
Project Falcon launch plan. This document is confidential to Globex.
```

**`broken.pdf`** *(for the failure demo — a text file pretending to be a PDF)*
```text
%PDF-1.4 this is not really a pdf
```

**`notes.exe`** *(any tiny file; rename it to `.exe` — for the rejection demo)*

**`long_handbook.txt`** *(to show a document being split into many chunks)* — generate it with:
```bash
python -c "open('long_handbook.txt','w').write(('Knoxy handbook paragraph about onboarding, security and company culture. '*40+'\n\n')*10)"
```
Optionally also have one real **PDF** and one **DOCX** with some text, to show different file types.

## A5. Open the "behind the curtain" tools

Keep these open in extra windows; you will peek at them repeatedly.

| Tool | Command | Why |
|---|---|---|
| **PostgreSQL** | `psql -U <user> -d knoxy` (or pgAdmin) | See users, documents, outbox, audit |
| **MongoDB** | `mongosh` then `use knoxy` (or Compass) | See chunks, processing results, dead letters |
| **Redis** | `redis-cli` | See sessions, idempotency keys, search cache |

## A6. Time plan

| Part | Steps | Time |
|---|---|---|
| Accounts and organizations | 0–5 | ~12 min |
| Upload + background processing | 6–9 | ~15 min |
| Browse + search | 10–11 | ~8 min |
| Roles + isolation | 12–13 | ~10 min |
| Extras (tags, versions, tokens) | 14–15 | ~8 min |
| Reliability + delete + wrap-up | 16–18 | ~10 min |
| **Total** | | **~60 min** (cut Steps 14 and 16 for a 40-minute version) |

---

# Part B — The demo, step by step

> **Format of every step:** 🎯 Goal → 🗣️ Say it simply → 📮 Postman request → ✅ Expected response → ⚙️ What happens inside (files and modules) → 🔍 Behind the curtain → ⚠️ Try the failure case.

---

## Step 0 — Health and readiness

🎯 **Goal:** Prove the system is alive and that all three databases are reachable.

🗣️ **Say it simply:**
> "Before anything, two quick checks. 'Health' asks: is the app running? 'Ready' asks: can the app actually reach its three databases? Load balancers use these to decide whether to send traffic."

📮 **Request 1**
```
GET {{base_url}}/health
```
✅ **Response — 200 OK**
```json
{
  "status": "healthy",
  "message": "Knoxy API is running"
}
```

📮 **Request 2**
```
GET {{base_url}}/ready
```
✅ **Response — 200 OK**
```json
{
  "status": "ready",
  "dependencies": {
    "postgresql": "connected",
    "mongodb": "connected",
    "redis": "connected"
  }
}
```

⚙️ **Inside**

| File | What it does |
|---|---|
| `app/main.py` | Builds the app and registers all routes under `/api/v1`. This is the "front door map". |
| `app/api/v1/health.py` | `/health` just answers instantly. `/ready` tries `SELECT 1` on PostgreSQL, a `ping` on MongoDB and a `ping` on Redis, then reports each one. |
| `app/core/postgres.py`, `mongodb.py`, `redis.py` | Hold the actual connections that `/ready` tests. |

⚠️ **Optional wow moment:** Stop Redis for a moment and call `/ready` again → you get **HTTP 503** and `"redis": "unavailable"`. Start Redis again.

---

## Step 1 — Register a user

🎯 **Goal:** Create Alice's account.

🗣️ **Say it simply:**
> "Registration creates an account. Notice we never store her password — only a scrambled version that can't be turned back."

📮 **Request**
```
POST {{base_url}}/auth/register
Content-Type: application/json
```
```json
{
  "email": "alice@acme.com",
  "password": "AlicePass123!"
}
```
✅ **Response — 201 Created**
```json
{
  "id": "5f0c2c1e-8d0e-4c6e-9a53-1c9f1d2a7b11",
  "email": "alice@acme.com",
  "created_at": "2026-12-09T10:15:30.123456+00:00"
}
```
> Point out: **no password in the response.**

⚙️ **Inside — in the order the code runs**

| # | File → function | What it does, how |
|---|---|---|
| 1 | `app/api/v1/auth.py` → `register()` | Receives the HTTP request. Passes the data on. Turns "email already registered" into HTTP 409. |
| 2 | `app/schemas/auth.py` → `RegisterRequest` | **Checks the input shape before any logic runs:** the email must look like an email; password must be 8–128 characters. Bad input never reaches deeper code. |
| 3 | `app/services/auth_service.py` → `register_user()` | The business logic: trims and lower-cases the email, checks whether it already exists, hashes the password, saves the user, **commits**. If two people register the same email at the same instant, the database's unique rule catches it and we still return a clean 409. |
| 4 | `app/core/security.py` → `hash_password()` | Uses **Argon2id**, a modern password-scrambling method. It adds a random "salt" automatically, so two identical passwords produce different hashes. |
| 5 | `app/repositories/user_repository.py` → `get_user_by_email()`, `create_user()` | The only code that talks to the `users` table. It doesn't commit — the service does. |
| 6 | `app/models/user.py` | Defines what the `users` table looks like (id, unique email, hashed_password, created_at). |
| 7 | `app/core/postgres.py` → `get_db()` | Gives this request its own database session and closes it afterwards. |

🔍 **Behind the curtain (PostgreSQL)**
```sql
SELECT id, email, left(hashed_password, 40) AS password_hash FROM users;
```
You'll see something like `$argon2id$v=19$m=65536,t=3,p=4$...` — **not** `AlicePass123!`.

⚠️ **Failure cases to show (30 seconds)**

| Try | Result |
|---|---|
| Send the **same email again** | **409** `{"detail": "Email is already registered."}` |
| Password `"123"` | **422** — validation error saying the password is too short |
| Email `"not-an-email"` | **422** — validation error |

> Say: "422 means 'your request was malformed' and it came from the schema file, before any business logic ran."

**Now also register Carol and Dave** (same request, different emails: `carol@acme.com`, `dave@globex.com`). For Carol add this to the **Tests** tab: `pm.environment.set("carol_id", pm.response.json().id);`

---

## Step 2 — Log in

🎯 **Goal:** Get "wristbands" (tokens) for Alice. Then log in Carol and Dave too.

🗣️ **Say it simply:**
> "Login swaps your email and password for two tokens. The *access token* is a 15-minute pass you show on every request. The *refresh token* lasts 7 days and can only be used to get a new pass. Short-lived passes mean that if one leaks, it's useful only briefly."

📮 **Request**
```
POST {{base_url}}/auth/login
Content-Type: application/json
```
```json
{
  "email": "alice@acme.com",
  "password": "AlicePass123!"
}
```
✅ **Response — 200 OK**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 900,
  "user": {
    "id": "5f0c2c1e-8d0e-4c6e-9a53-1c9f1d2a7b11",
    "email": "alice@acme.com",
    "created_at": "2026-12-09T10:15:30.123456+00:00"
  }
}
```
> `expires_in: 900` = 900 seconds = 15 minutes. (If you changed the demo-day setting it will be larger.)

Put the **Tests** script (from A3) in this request so tokens save automatically. Then **log in Carol and Dave** (duplicate the request, change the email, password and variable names).

⚙️ **Inside**

| # | File → function | What it does, how |
|---|---|---|
| 1 | `app/api/v1/auth.py` → `login()` | Receives the request; maps errors to 401 (bad credentials) or 503 (Redis down). |
| 2 | `app/services/auth_service.py` → `login_user()` | Finds the user, verifies the password, creates a new **token family id** (one login chain), creates both tokens, registers the refresh token in Redis. |
| 3 | `app/core/security.py` → `verify_password()` | Compares the typed password against the stored Argon2 hash. |
| 4 | `app/core/tokens.py` → `create_access_token()`, `create_refresh_token()` | Builds a **JWT**: a signed text containing who you are (`sub`), type (access/refresh), a unique id (`jti`), issued/expiry times, issuer and audience. It's signed with the secret key, so nobody can forge or edit it. Refuses to work if the secret is shorter than 32 characters. |
| 5 | `app/core/refresh_sessions.py` → `register_refresh_session()` | Runs a tiny Redis script that saves `session:<jti>` with status **active** and adds it to the family's set. This is how Knoxy remembers which refresh tokens are valid. |
| 6 | `app/core/config.py` | Supplies the token lifetimes (15 minutes / 7 days) and secret from the environment. |

🔍 **Behind the curtain (Redis)**
```bash
redis-cli --scan --pattern "session*"
```
You'll see `session:<some-uuid>` and `session-family:<some-uuid>`. Then:
```bash
redis-cli HGETALL session:<paste-the-uuid>
```
Shows `user_id`, `family_id`, `status: active`.

Optionally paste the access token into **jwt.io** to show it's just readable, signed data (no password inside).

⚠️ **Failure cases**

| Try | Result |
|---|---|
| Wrong password | **401** `{"detail": "Invalid email or password."}` |
| Email that doesn't exist | **401** — **exact same message**. Say: "Same message on purpose, so attackers can't discover which emails have accounts." |

---

## Step 3 — "Who am I?" (how tokens protect the API)

🎯 **Goal:** Show how the API recognises the user from the token.

🗣️ **Say it simply:**
> "Every protected endpoint first looks at your wristband. No wristband or a fake one — no entry."

📮 **Request**
```
GET {{base_url}}/auth/me
Authorization: Bearer {{alice_access}}
```
✅ **Response — 200 OK**
```json
{
  "id": "5f0c2c1e-8d0e-4c6e-9a53-1c9f1d2a7b11",
  "email": "alice@acme.com",
  "created_at": "2026-12-09T10:15:30.123456+00:00"
}
```

⚙️ **Inside**

| File → function | What it does |
|---|---|
| `app/api/dependencies.py` → `get_current_user()` | **The security guard used by every protected route.** Steps: (1) is there a Bearer token? (2) is the signature valid, not expired, right issuer/audience, and is it an **access** type token? (3) read the user id from it; (4) load that user from PostgreSQL; (5) hand the user to the endpoint. |
| `app/core/tokens.py` → `decode_token()` | Verifies the JWT cryptographically and rejects refresh tokens used as access tokens. |
| `app/repositories/user_repository.py` → `get_user_by_id()` | Loads the user. |

⚠️ **Failure cases**

| Try | Result |
|---|---|
| Remove the Authorization header | **401** `{"detail": "Authentication required."}` |
| Change a few characters in the token | **401** `{"detail": "Invalid or expired access token."}` |
| Paste the **refresh** token as the Bearer token | **401** — wrong token type |

---

## Step 4 — Create an organization

🎯 **Goal:** Alice creates "Acme Technologies" and automatically becomes its admin.

🗣️ **Say it simply:**
> "An organization is a private workspace. Whoever creates it becomes its first admin. Everything in Knoxy lives inside an organization."

📮 **Request**
```
POST {{base_url}}/orgs
Authorization: Bearer {{alice_access}}
Content-Type: application/json
```
```json
{
  "name": "Acme Technologies"
}
```
✅ **Response — 201 Created**
```json
{
  "id": "a1b2c3d4-1111-2222-3333-444455556666",
  "name": "Acme Technologies",
  "slug": "acme-technologies",
  "created_at": "2026-12-09T10:20:00.000000+00:00"
}
```
Tests tab: `pm.environment.set("org_id", pm.response.json().id);`

**Also create Dave's company now** — login as Dave (`{{dave_access}}`), same request with `"name": "Globex"`, and save the id as `globex_org_id`.

⚙️ **Inside**

| # | File → function | What it does, how |
|---|---|---|
| 1 | `app/api/v1/organizations.py` → `create_organization_endpoint()` | Requires a logged-in user (uses `get_current_user`). |
| 2 | `app/schemas/organization.py` → `OrganizationCreate` | Name must be 2–120 characters, spaces trimmed. |
| 3 | `app/services/organization_service.py` → `create_organization_for_user()` | Makes a URL-friendly **slug** (`Acme Technologies` → `acme-technologies`; adds a random suffix if taken). Then creates the organization **and** the admin membership for the creator **in one transaction** — both succeed or neither does. |
| 4 | `app/repositories/organization_repository.py`, `membership_repository.py` | Do the actual inserts into `organizations` and `memberships`. |
| 5 | `app/models/organization.py`, `membership.py` | Table definitions. The membership table has a database rule: role must be `admin`, `editor` or `viewer`. |

🔍 **Behind the curtain (PostgreSQL)**
```sql
SELECT o.name, u.email, m.role
FROM memberships m
JOIN organizations o ON o.id = m.org_id
JOIN users u ON u.id = m.user_id;
```
Shows `Acme Technologies | alice@acme.com | admin`.

> Say: "The role is decided by the server, not by the client. You can't claim to be admin."

---

## Step 5 — Add a team member

🎯 **Goal:** Alice adds Carol as a **viewer**; list the members.

🗣️ **Say it simply:**
> "Only an admin can add people. Carol must already have an account. We'll start her as a viewer — the lowest role."

📮 **Request — add member**
```
POST {{base_url}}/orgs/{{org_id}}/members
Authorization: Bearer {{alice_access}}
Content-Type: application/json
```
```json
{
  "email": "carol@acme.com",
  "role": "viewer"
}
```
✅ **Response — 201 Created**
```json
{
  "user_id": "9d8c7b6a-aaaa-bbbb-cccc-ddddeeeeffff",
  "email": "carol@acme.com",
  "role": "viewer"
}
```

📮 **Request — list members**
```
GET {{base_url}}/orgs/{{org_id}}/members
Authorization: Bearer {{alice_access}}
```
✅ **Response — 200 OK**
```json
[
  { "user_id": "5f0c2c1e-...", "email": "alice@acme.com", "role": "admin" },
  { "user_id": "9d8c7b6a-...", "email": "carol@acme.com", "role": "viewer" }
]
```

⚙️ **Inside**

| File → function | What it does |
|---|---|
| `app/api/v1/memberships.py` | Routes at `/orgs/{org_id}/members`. Translates errors into HTTP codes (404 not found, 403 not allowed, 409 conflict). |
| `app/schemas/membership.py` | Roles are restricted to `admin / editor / viewer` — sending `"owner"` gives 422. |
| `app/services/membership_service.py` → `add_organization_member()` | Checks the organization exists → checks the caller is an **admin** → finds the user by email → blocks duplicates → creates membership → commits. |
| `app/repositories/membership_repository.py` | Reads/writes the `memberships` table. |

⚠️ **Failure cases**

| Try | Result |
|---|---|
| Add `nobody@x.com` | **404** `No registered user exists with this email.` |
| Add Carol again | **409** `This user is already a member of the organization.` |
| Carol (viewer) tries to add someone | **403** `Only organization admins can manage memberships.` |
| Role `"owner"` | **422** validation error |

---

## Step 6 — Upload a document

🎯 **Goal:** Alice uploads `leave_policy.txt`. The response returns **immediately** with status `pending`.

🗣️ **Say it simply:**
> "Reading a big PDF takes time, so Knoxy doesn't make you wait. It saves the file, writes a to-do note saying 'please process this', and replies right away. A separate worker does the slow part afterwards."

📮 **Request**
```
POST {{base_url}}/orgs/{{org_id}}/documents
Authorization: Bearer {{alice_access}}
Idempotency-Key: upload-leave-policy-001
Body → form-data:
   file   (type: File)  → leave_policy.txt
   title  (type: Text)  → Leave Policy
```
> The **`Idempotency-Key`** header is required. Use a fixed value (not `{{$guid}}`, which changes every click) because we'll reuse it in Step 8.

✅ **Response — 201 Created**
```json
{
  "id": "d0c1d2e3-1234-5678-9abc-def012345678",
  "org_id": "a1b2c3d4-1111-2222-3333-444455556666",
  "title": "Leave Policy",
  "file_type": "txt",
  "status": "pending",
  "created_by": "5f0c2c1e-8d0e-4c6e-9a53-1c9f1d2a7b11",
  "created_at": "2026-12-09T10:30:00.000000+00:00",
  "version": 1
}
```
Tests tab: `pm.environment.set("doc_id", pm.response.json().id);`

> Point out `status: "pending"` — it hasn't been read yet.

⚙️ **Inside — the most important flow in Knoxy**

| # | File → function | What it does, how |
|---|---|---|
| 1 | `app/api/v1/documents.py` → `upload_document_endpoint()` | Accepts the file + title + `Idempotency-Key`. Returns 201 for a new upload or 200 for a repeat. Maps errors: bad file → 400, duplicate in flight → 409, Redis problem → 503. |
| 2 | `app/services/document_service.py` → `upload_document_idempotently()` | The "wrapper" that makes uploads safe to repeat (details in Step 8). |
| 3 | `app/services/authorization_service.py` → `authorize_organization_action()` | **The gatekeeper.** Is the caller a member of this org? Does their role include `documents:upload`? (Viewer → no. Editor/Admin → yes.) |
| 4 | `app/core/idempotency.py` | Reserves the idempotency key in Redis so the same upload can't run twice at once. |
| 5 | `app/services/document_service.py` → `upload_document()` | Runs the main steps (below). |
| 6 | `app/repositories/document_repository.py` → `create_document()` | Inserts the `documents` row with status `pending`. |
| 7 | `app/core/storage.py` → `save_uploaded_file()` | **Safe file saving:** only `.pdf/.docx/.txt`; reads in 1 MB pieces and stops if it passes 20 MB; rejects empty files; **checks the actual content** (a PDF must start with `%PDF-`, a DOCX must be a valid zip with Word parts, a TXT must be valid UTF-8); saves under a **random file name** in `storage/documents/<org>/<document>/` (never the user's file name); writes to a `.tmp` file then renames, so half-written files are never visible. |
| 8 | `app/repositories/document_version_repository.py` | Works out version number 1 and inserts the `document_versions` row (file path + size). |
| 9 | `app/repositories/outbox_repository.py` → `create_outbox_event()` | Inserts the **outbox note** `document.uploaded` with the document details. |
| 10 | `app/repositories/audit_repository.py` → `create_audit_log()` | Inserts an audit record "document.uploaded by Alice". |
| 11 | `app/services/document_service.py` (commit) | **One commit saves document + version + outbox note + audit record together.** If anything fails, everything is rolled back and the saved file is deleted. |
| 12 | `app/core/idempotency.py` → `complete_idempotency_key()` | Stores the final answer in Redis for 24 hours. |

> **Key idea to say out loud — the "outbox pattern":**
> "The note saying 'please process this' is saved in the same database transaction as the document. So we can never end up with a saved document that nobody processes, or a job for a document that doesn't exist. Even if the job queue is down at this moment, the note waits safely in the database."

🔍 **Behind the curtain**

*Right now — before the background work finishes — quickly show:*
```sql
SELECT id, title, status, version FROM documents ORDER BY created_at DESC LIMIT 3;
SELECT id, event_type, status, attempts FROM outbox_events ORDER BY created_at DESC LIMIT 3;
SELECT action, resource, detail FROM audit_log ORDER BY created_at DESC LIMIT 3;
```
Also show the file on disk: `storage/documents/<org_id>/<document_id>/<random>.txt`.

---

## Step 7 — Background processing (the magic part)

🎯 **Goal:** Watch the document go from `pending` to `ready`, and show what the worker produced.

🗣️ **Say it simply:**
> "Now two helper programs take over. The *dispatcher* finds the to-do note and puts it on a waiting line (a queue in Redis). The *worker* takes the job off the line, reads the file, cuts it into small pieces, and makes it searchable. Watch the terminals."

📮 **Request — poll the status** (click Send a few times, every couple of seconds)
```
GET {{base_url}}/orgs/{{org_id}}/documents/{{doc_id}}
Authorization: Bearer {{alice_access}}
```
✅ **Response — first `pending`, then `processing`, then:**
```json
{
  "id": "d0c1d2e3-1234-5678-9abc-def012345678",
  "org_id": "a1b2c3d4-1111-2222-3333-444455556666",
  "title": "Leave Policy",
  "file_type": "txt",
  "status": "ready",
  "created_by": "5f0c2c1e-8d0e-4c6e-9a53-1c9f1d2a7b11",
  "created_at": "2026-12-09T10:30:00.000000+00:00",
  "version": 1
}
```

⚙️ **Inside — two stages**

### Stage 1: the dispatcher (Terminal 2)

| File → function | What it does, how |
|---|---|
| `scripts/dispatch_outbox.py` | A small loop that, every 5 seconds, asks "any pending notes?" |
| `app/services/outbox_dispatcher.py` → `dispatch_batch()` | **Claims** a few pending notes → puts each on the queue → marks each as `published`. If putting on the queue fails, it schedules a retry (waits 5, 10, 20, 40 seconds…) and after 5 failures marks the note `failed`. |
| `app/repositories/outbox_repository.py` → `claim_pending_events()` | Uses PostgreSQL's `FOR UPDATE SKIP LOCKED`, which means *two dispatchers can run at the same time and never grab the same note*. It also "locks" a note for 60 seconds so a crash can't lose it. |
| `app/core/queue.py` | Defines the `document_ingestion` queue in Redis. |
| (inside `enqueue_event`) | The job gets a predictable name `outbox-<id>` so the same note can't be queued twice. It's configured to **retry 3 times (waiting 10 s, 30 s, 60 s)**, and to call a failure handler if all retries fail. |

### Stage 2: the worker (Terminal 3)

| # | File → function | What it does, how |
|---|---|---|
| 1 | `scripts/run_worker.py` | Starts a worker. First checks all three databases are reachable, then listens to the queue. |
| 2 | `app/workers/ingest.py` → `process_document()` | **The main job.** Runs steps 3–11 below. |
| 3 | `app/core/worker_lock.py` | Takes a Redis **lock** for this exact document+version. If another worker already has it, this one skips. Prevents two workers doing the same file. |
| 4 | (inside ingest) | Checks "already completed?" — if yes, does nothing (safe to run twice). |
| 5 | `app/repositories/document_processing_repository.py` | Asks PostgreSQL for the **trusted** file path and type (never trusting the job message), then sets status to `processing`. |
| 6 | `app/services/document_extraction_service.py` | Finds the file safely (blocks `..` path tricks), checks the extension matches the type, then extracts text: **PDF** page by page (PyMuPDF), **DOCX** paragraphs and tables in order (python-docx), **TXT** as UTF-8. Rejects encrypted PDFs and empty/scanned files with a clear error. |
| 7 | `app/services/chunking_service.py` | Cuts the text into pieces of about **500 tokens with 50 tokens of overlap** (so sentences cut at a boundary still appear whole in the next piece). Counts tokens like AI models do. |
| 8 | `app/repositories/mongo/chunk_repository.py` | Saves the pieces to **MongoDB** (bulk "upsert", so running twice never duplicates; removes leftover old pieces). |
| 9 | `app/repositories/document_search_repository.py` | Saves the full text into PostgreSQL's `document_search` table. PostgreSQL **automatically builds the searchable index** (title counts more than body). |
| 10 | `app/services/search_service.py` → `invalidate_org_search_cache()` | Clears the organization's cached search results so new content is found immediately. |
| 11 | `app/repositories/mongo/processing_result_repository.py` | Saves a summary (characters, tokens, chunk count, completed time) to MongoDB, **then** sets the document status to `ready`. |
| 12 | `app/core/worker_lock.py` | Releases the lock — only if this worker still owns it. |

🔍 **Behind the curtain — do this one right after status becomes `ready`**

**PostgreSQL — the note was published:**
```sql
SELECT id, event_type, status, attempts, published_at FROM outbox_events ORDER BY created_at DESC LIMIT 3;
```
`status` is now `published`.

**PostgreSQL — the search index:**
```sql
SELECT document_id, version, title, left(content, 50) AS content_start,
       left(search_vector::text, 120) AS search_vector
FROM document_search;
```
Point at `search_vector` — words reduced to roots like `'vacat':...` — "this is what makes search fast and smart".

**MongoDB — the chunks:**
```javascript
use knoxy
db.chunks.find({}, { text: 1, chunk_index: 1, token_count: 1, start_index: 1 }).limit(3)
db.processing_results.find().pretty()
```
Example `processing_results` document:
```json
{
  "org_id": "a1b2c3d4-...",
  "document_id": "d0c1d2e3-...",
  "status": "completed",
  "version": 1,
  "file_type": "txt",
  "character_count": 262,
  "token_count": 54,
  "chunk_count": 1,
  "error": null
}
```
> A short file = **1 chunk**. To show real chunking, upload `long_handbook.txt` (Step 10) and run `db.chunks.countDocuments({})` — you'll see many chunks.

> **Say:** "Why two databases for the text? PostgreSQL holds the searchable text for keyword search today. MongoDB holds small pieces ready for future features like AI question-answering, where you need exact passages."

---

## Step 8 — Repeat the upload (idempotency)

🎯 **Goal:** Show that a repeated request does not create a duplicate.

🗣️ **Say it simply:**
> "Imagine your internet drops right after clicking Upload. You click again. Without protection you'd have two copies. The 'Idempotency-Key' is like a receipt number: same receipt number, same result — no duplicate."

📮 **Request — send exactly the same upload again**
```
POST {{base_url}}/orgs/{{org_id}}/documents
Authorization: Bearer {{alice_access}}
Idempotency-Key: upload-leave-policy-001      ← same key as Step 6
Body → form-data: file = leave_policy.txt, title = Leave Policy
```
✅ **Response — 200 OK** *(not 201!)*
```json
{
  "id": "d0c1d2e3-1234-5678-9abc-def012345678",
  "org_id": "a1b2c3d4-1111-2222-3333-444455556666",
  "title": "Leave Policy",
  "file_type": "txt",
  "status": "ready",
  "created_by": "5f0c2c1e-8d0e-4c6e-9a53-1c9f1d2a7b11",
  "created_at": "2026-12-09T10:30:00.000000+00:00",
  "version": 1
}
```
> Point out: **same `id`** as the original, and the code is **200** instead of **201**. Nothing new was created.

⚙️ **Inside**

| File → function | How it prevents duplicates |
|---|---|
| `app/services/document_service.py` → `upload_document_idempotently()` | (1) **Check permission first** — a cached answer is never shown to someone not allowed. (2) Look in PostgreSQL for a document with this key in this organization → found → return it. (3) Otherwise reserve the key in Redis. (4) Check PostgreSQL once more (covers a tiny timing gap). (5) Do the real upload. (6) Store the final answer in Redis for 24 hours. |
| `app/repositories/document_repository.py` → `get_document_by_idempotency_key()` | Finds an existing document by key. |
| `app/core/idempotency.py` | Redis reservation with an **owner token**: only the request that reserved the key may finish or release it (done by tiny Lua scripts, so check-and-change can't be interrupted). Two states: `processing` and `completed`. If a second request arrives while the first is still running → **409**. If the first request fails, the reservation is released so you can retry. |

🔍 **Behind the curtain (Redis)**
```bash
redis-cli --scan --pattern "knoxy:idempotency:*"
redis-cli TTL <that-key>
```
TTL ≈ 86400 seconds (24 hours). The key contains a hash of the idempotency key, not the raw text.

⚠️ **Extra failure case:** Remove the `Idempotency-Key` header and send → **422** (header is required).

---

## Step 9 — Bad uploads are rejected

🎯 **Goal:** Show the file safety checks.

🗣️ **Say it simply:**
> "Anyone can rename a virus to `report.pdf`. So Knoxy doesn't trust file names — it opens the file and checks what's really inside."

📮 **Try these (each with a new `Idempotency-Key`, e.g. `bad-1`, `bad-2`)**

| Upload | Result |
|---|---|
| `notes.exe` | **400** `{"detail": "Only PDF, DOCX and TXT files are allowed."}` |
| A normal text file renamed `fake.pdf` (content doesn't start with `%PDF-`) | **400** `{"detail": "Invalid PDF file content."}` |
| A text file renamed `fake.docx` | **400** `{"detail": "Invalid DOCX file."}` |
| An empty `.txt` | **400** `{"detail": "Uploaded file cannot be empty."}` |
| A file over 20 MB | **400** `{"detail": "File size cannot exceed 20 MB."}` |

⚙️ **Inside:** `app/core/storage.py` → `save_uploaded_file()` and `validate_file_content()`, called from `document_service.upload_document()`. The API file `documents.py` turns `FileValidationError` into HTTP 400.

🔍 **Behind the curtain:** After a rejection, check that nothing was left behind:
```sql
SELECT count(*) FROM documents;   -- unchanged
```
and the storage folder has no new leftover files. *"Failure rolled back the database row **and** deleted the partial file."*

---

## Step 10 — Get and list documents

🎯 **Goal:** Browse documents with filters, sorting and two kinds of paging.

First upload **two more documents** so the list is interesting (use new idempotency keys):
- `remote_work_guide.txt`, title `Remote Work Guide`, key `upload-remote-002`
- `long_handbook.txt`, title `Company Handbook`, key `upload-handbook-003`

Wait for all to become `ready`.

### 10a. Simple list (page-number style)

📮
```
GET {{base_url}}/orgs/{{org_id}}/documents?limit=2&offset=0&sort_by=title&sort_order=asc
Authorization: Bearer {{alice_access}}
```
✅ **200 OK**
```json
{
  "items": [
    { "id": "...", "title": "Company Handbook", "file_type": "txt", "status": "ready", "version": 1, "...": "..." },
    { "id": "...", "title": "Leave Policy", "file_type": "txt", "status": "ready", "version": 1, "...": "..." }
  ],
  "total": 3,
  "limit": 2,
  "offset": 0,
  "has_next": true
}
```
Variations to try:

| URL query | Meaning |
|---|---|
| `?status=ready` | Only processed documents |
| `?file_type=txt` | Only text files |
| `?sort_by=created_at&sort_order=desc` | Newest first (default) |
| `?limit=500` | **422** — limit max is 100 |
| `?sort_by=password` | **422** — only allowed sort columns are accepted |

### 10b. Cursor list ("what comes after this?")

📮
```
GET {{base_url}}/orgs/{{org_id}}/documents/cursor?limit=1
Authorization: Bearer {{alice_access}}
```
✅ **200 OK**
```json
{
  "items": [ { "id": "...", "title": "Company Handbook", "...": "..." } ],
  "next_cursor": "eyJjcmVhdGVkX2F0IjoiMjAyNi0xMi0wOVQx...",
  "has_more": true
}
```
Copy `next_cursor` and call:
```
GET {{base_url}}/orgs/{{org_id}}/documents/cursor?limit=1&cursor=<paste>
```
→ next document. Keep going until `has_more` is `false` and `next_cursor` is `null`.

🗣️ **Say it simply:**
> "Page numbers get slow and unreliable on huge lists — if new documents arrive while you browse, you can see duplicates or miss items. A cursor is a bookmark: 'give me what comes after *this* document'. It stays fast and consistent even with millions of rows."

### 10c. Get one document
```
GET {{base_url}}/orgs/{{org_id}}/documents/{{doc_id}}
```

⚙️ **Inside**

| File → function | What it does |
|---|---|
| `app/api/v1/documents.py` | Defines the routes. (The `/documents/cursor` route is placed **before** `/documents/{id}` so the word "cursor" isn't mistaken for an id.) |
| `app/services/document_listing_service.py` | Checks `documents:read` permission; for cursor mode **encodes/decodes the bookmark** (a small Base64 packet holding the last item's time + id); asks for **one extra row** to know whether another page exists. |
| `app/repositories/document_listing_repository.py` | Builds the filtered/sorted query. **Always filters by `org_id`.** Only approved sort columns are allowed. A tie-breaker on `id` keeps order stable. Cursor query: "older than the bookmark, or same time and smaller id". |
| `app/models/documents.py` | Defines **indexes** on `(org_id, created_at DESC)` and `(org_id, status)` so these queries stay fast. |
| `app/schemas/document_listing.py` | Shape of the two list responses. |

⚠️ **Failure cases**

| Try | Result |
|---|---|
| `?cursor=garbage` | **400** `Invalid or malformed pagination cursor.` |
| Unknown document id | **404** `Document not found.` |

---

## Step 11 — Search

🎯 **Goal:** Find documents by their *content*, with ranking and highlighted snippets.

🗣️ **Say it simply:**
> "This isn't just matching exact text. Knoxy understands word roots — search 'vacations' and it finds 'vacation'. Matches in the title count more than matches in the body. And you get a highlighted preview."

📮 **Request**
```
GET {{base_url}}/orgs/{{org_id}}/search?q=vacation
Authorization: Bearer {{alice_access}}
```
✅ **Response — 200 OK**
```json
{
  "query": "vacation",
  "items": [
    {
      "document_id": "d0c1d2e3-...",
      "title": "Leave Policy",
      "file_type": "txt",
      "version": 1,
      "created_at": "2026-12-09T10:30:00.000000+00:00",
      "rank": 0.2,
      "snippet": "Employees receive 24 days of paid <mark>vacation</mark> every year. <mark>Vacation</mark> requests must be approved by the manager at least two weeks in advance"
    },
    {
      "document_id": "e4f5a6b7-...",
      "title": "Remote Work Guide",
      "file_type": "txt",
      "version": 1,
      "created_at": "2026-12-09T10:35:00.000000+00:00",
      "rank": 0.1,
      "snippet": "<mark>Vacation</mark> days cannot be combined with remote work days."
    }
  ],
  "total": 2,
  "limit": 20,
  "offset": 0,
  "has_next": false
}
```
> The **`rank`** numbers will differ. The idea: higher = more relevant. The `<mark>` tags show where the match is.

**Try more searches:**

| Query | What it demonstrates |
|---|---|
| `q=vacations` | Plural still finds "vacation" (word-root matching) |
| `q=remote work` | Both words must appear |
| `q=policy` | Matches the **title** "Leave Policy" — title matches rank higher |
| `q=falcon` | **0 results** — that document belongs to another company (Step 13) |
| `q=a` | **422** — query must be at least 2 characters |

### Show the cache

1. Send `q=vacation` again. Note the response time in Postman (bottom right).
2. In Redis:
   ```bash
   redis-cli --scan --pattern "search:*"
   redis-cli TTL <that-key>
   ```
   TTL counts down from **60** seconds.

🗣️ "The first time, Knoxy asks PostgreSQL. The answer is remembered for 60 seconds, so the same question from a colleague is answered from memory. When a document is renamed or newly processed, that organization's remembered answers are cleared so nobody sees stale results."

⚙️ **Inside**

| # | File → function | What it does, how |
|---|---|---|
| 1 | `app/api/v1/search.py` | Validates `q` (2–200 chars), `limit` (1–100), `offset`. |
| 2 | `app/services/search_service.py` → `search_organization_documents()` | **Permission check first** (so cached data can't leak), builds a cache key (organization + cleaned query + page settings), checks Redis, otherwise queries PostgreSQL, stores the answer for 60 s. If Redis is down, search still works — it logs a warning and continues. |
| 3 | `app/repositories/document_search_repository.py` → `search_documents()` | The real search: `plainto_tsquery` turns the typed words into a search query; `@@` matches against the pre-built `search_vector`; `ts_rank_cd` scores relevance; `ts_headline` creates the highlighted snippet. **Filters: same organization, status `ready`, and only the document's current version.** |
| 4 | `app/models/document_search.py` + migration `b8c4e21f9a10_add_document_search_index.py` | Defines the `document_search` table with the auto-generated `search_vector` (title weight **A**, body weight **B**) and a **GIN index** — the special index that makes text search fast. |
| 5 | `app/schemas/search.py` | Shape of the response. |

⚠️ **Failure case:** Dave searches Acme's organization → **403** (Step 13).

---

## Step 12 — Roles and permissions

🎯 **Goal:** Show that Viewer, Editor and Admin can do different things.

🗣️ **Say it simply:**
> "Being in a company doesn't mean you can do everything. Viewers read, editors change, admins control."

### 12a. Carol is a viewer — she can read and search…
```
GET {{base_url}}/orgs/{{org_id}}/documents
Authorization: Bearer {{carol_access}}
```
→ **200 OK** with the list.
```
GET {{base_url}}/orgs/{{org_id}}/search?q=vacation
Authorization: Bearer {{carol_access}}
```
→ **200 OK** with results.

### 12b. …but she can't upload, rename or delete

**Upload** (`Idempotency-Key: carol-try-1`, any file) with `{{carol_access}}`:
→ **403** `{"detail": "You do not have permission to perform this action."}`

**Rename:**
```
PATCH {{base_url}}/orgs/{{org_id}}/documents/{{doc_id}}
Authorization: Bearer {{carol_access}}
```
```json
{ "title": "Hacked Title" }
```
→ **403** same message.

**Delete:** `DELETE {{base_url}}/orgs/{{org_id}}/documents/{{doc_id}}` with Carol's token → **403**.

### 12c. Alice promotes Carol to editor
```
PATCH {{base_url}}/orgs/{{org_id}}/members/{{carol_id}}
Authorization: Bearer {{alice_access}}
Content-Type: application/json
```
```json
{ "role": "editor" }
```
✅ **200 OK**
```json
{
  "user_id": "9d8c7b6a-...",
  "email": "carol@acme.com",
  "role": "editor"
}
```
Now Carol **can** upload and rename (→ 201 / 200), but **still can't delete** (→ 403, only admins can).

### 12d. The "last admin" safety rule
Alice tries to demote **herself** (her own user id from Step 1; save it as `alice_id` or copy it):
```
PATCH {{base_url}}/orgs/{{org_id}}/members/<alice_user_id>
```
```json
{ "role": "viewer" }
```
→ **409** `{"detail": "Cannot demote the last administrator."}`

Same for `DELETE .../members/<alice_user_id>` → **409** `Cannot remove the last administrator.`

🗣️ "An organization can never be left without an admin."

### 12e. (Optional) Remove a member
```
DELETE {{base_url}}/orgs/{{org_id}}/members/{{carol_id}}
Authorization: Bearer {{alice_access}}
```
→ **204 No Content** (empty body). Don't do this if you still need Carol later; re-add her if you do.

### Permission table to show on a slide

| Action | Viewer | Editor | Admin |
|---|:---:|:---:|:---:|
| Read / list / search | ✅ | ✅ | ✅ |
| Upload / rename / tags / versions | ❌ | ✅ | ✅ |
| Delete documents | ❌ | ❌ | ✅ |
| Add / change / remove members | ❌ | ❌ | ✅ |

⚙️ **Inside**

| File → function | What it does |
|---|---|
| `app/services/authorization_service.py` | A single **table of roles → allowed actions** (`ROLE_PERMISSIONS`) and one function, `authorize_organization_action()`, that every feature calls. Step 1: is the user a member? (no → 403 "You are not a member…"). Step 2: does the role include this permission? (no → 403 "You do not have permission…"). A typo in a permission name raises an error instead of silently allowing access. |
| `app/repositories/membership_repository.py` → `get_membership()` | Looks up "this user in this organization" and returns the role. |
| `app/services/membership_service.py` | Member management rules, including the **last-admin protection** (`count_organization_admins`). |
| `app/schemas/membership.py` | Allows only the three valid roles. |

---

## Step 13 — Tenant isolation (company A vs company B)

🎯 **Goal:** Prove one company cannot see another's data — the most important promise of a multi-tenant system.

🗣️ **Say it simply:**
> "Imagine one building, many companies, each with its own locked office. Dave works at Globex. Let's see if he can peek into Acme's office — or if Alice can peek into Globex's."

**Setup:** As Dave, upload `falcon_plan.txt` into **Globex**:
```
POST {{base_url}}/orgs/{{globex_org_id}}/documents
Authorization: Bearer {{dave_access}}
Idempotency-Key: dave-falcon-001
Body: file = falcon_plan.txt, title = Falcon Plan
```
→ **201**. Wait until it's `ready`.

**Attempts:**

| # | Who | Request | Result |
|---|---|---|---|
| 1 | Dave | `GET {{base_url}}/orgs/{{org_id}}/documents` (Acme's org) | **403** `You are not a member of this organization.` |
| 2 | Dave | `GET {{base_url}}/orgs/{{org_id}}/search?q=vacation` | **403** same message |
| 3 | Alice | `GET {{base_url}}/orgs/{{globex_org_id}}/documents` | **403** same message |
| 4 | Alice | `GET {{base_url}}/orgs/{{org_id}}/search?q=falcon` (her own org) | **200** with `"items": []`, `"total": 0` |
| 5 | Dave | `GET {{base_url}}/orgs/{{globex_org_id}}/documents/{{doc_id}}` (his own org id **+ Alice's document id**) | **404** `Document not found.` |
| 6 | Dave | `GET {{base_url}}/orgs/{{globex_org_id}}/search?q=falcon` | **200** with his own document |

> Highlight **#5**: even inside his *own* organization, Dave can't reach Alice's document by guessing its id — because every query also filters by the organization.

⚙️ **Inside — "defence in depth": several independent locks**

| Lock | Where |
|---|---|
| **Lock 1 — membership check** | `authorization_service.authorize_organization_action()` — non-members are stopped before any data is touched. |
| **Lock 2 — every query filters by organization** | Every repository function includes `org_id` in its `WHERE`, e.g. `document_repository.get_document()` (`document_id` **and** `org_id`), `document_search_repository.search_documents()`. |
| **Lock 3 — MongoDB is scoped too** | `app/repositories/mongo/*` always include `org_id` in the filter; the unique indexes include `org_id`. |
| **Lock 4 — cache keys include the organization** | `search_service._get_cache_key()` → `search:<org_id>:<hash>`, and the permission check runs before the cache is read. |
| **Lock 5 — file paths include the organization** | `storage/documents/<org_id>/<document_id>/...` |
| **Automated tests** | `tests/repositories/test_document_tenant_isolation.py`, `tests/core/test_mongodb_tenant_isolation.py`, `tests/repositories/test_mongo_*` prove it stays true. |

---

## Step 14 — Rename, tags and versions

🎯 **Goal:** Show document management features. *(Skip if short on time.)*

### 14a. Rename
```
PATCH {{base_url}}/orgs/{{org_id}}/documents/{{doc_id}}
Authorization: Bearer {{alice_access}}
Content-Type: application/json
```
```json
{ "title": "Leave Policy 2027" }
```
→ **200 OK** with the updated document.

Then search `q=2027` — the new title is searchable straight away.

**Inside:** `app/services/document_service.py` → `update_document()` does, **in one transaction**: change the title → `document_search_repository.update_document_search_title()` (keeps the search index in sync) → write an audit record → commit → clear that organization's search cache.

### 14b. Tags
**Create a tag**
```
POST {{base_url}}/orgs/{{org_id}}/tags
Authorization: Bearer {{alice_access}}
```
```json
{ "name": "HR" }
```
→ **201**
```json
{ "id": "7a7a7a7a-...", "org_id": "a1b2c3d4-...", "name": "HR" }
```
Tests: `pm.environment.set("tag_id", pm.response.json().id);`

**Attach it to a document**
```
POST {{base_url}}/orgs/{{org_id}}/documents/{{doc_id}}/tags
```
```json
{ "tag_id": "{{tag_id}}" }
```
→ **204 No Content** (empty body = success).

**See the document's tags:** `GET {{base_url}}/orgs/{{org_id}}/documents/{{doc_id}}/tags` → `[{"id":"...","org_id":"...","name":"HR"}]`

**All tags in the org:** `GET {{base_url}}/orgs/{{org_id}}/tags`

**Remove it:** `DELETE {{base_url}}/orgs/{{org_id}}/documents/{{doc_id}}/tags/{{tag_id}}` → **204**.

**Files:** `app/api/v1/document_metadata.py` (routes) → `app/services/document_metadata_service.py` (checks permission, checks the document **and** tag both belong to this organization) → `app/repositories/tag_repository.py` → `app/models/tag.py`, `document_tag.py` (a tag name is unique within one organization; the link table has a combined key, so you can't attach the same tag twice).

### 14c. Versions
```
GET {{base_url}}/orgs/{{org_id}}/documents/{{doc_id}}/versions
Authorization: Bearer {{alice_access}}
```
✅ **200 OK**
```json
[
  {
    "id": "c1c1c1c1-...",
    "document_id": "d0c1d2e3-...",
    "version": 1,
    "storage_path": "a1b2c3d4-.../d0c1d2e3-.../3f2a9c...e1.txt",
    "size_bytes": 262,
    "created_by": "5f0c2c1e-...",
    "created_at": "2026-12-09T10:30:00.000000+00:00"
  }
]
```
🗣️ "Every upload is saved as version 1. The system keeps a history of versions, each with its own file."

**Inside:** `document_metadata.py` → `document_metadata_service.list_versions()` → `document_version_repository.list_document_versions()`. When a new version is added, `get_document_for_update()` **locks the document row** (`SELECT … FOR UPDATE`) so two people adding a version at the same instant get version 2 and 3, never both 2.

> ⚠️ **Honest note — don't demo "create version" live.** `POST …/versions` currently accepts a file *path* typed by the client instead of an uploaded file, and doesn't trigger processing. If you call it, the document's version becomes 2 but there is no search entry for version 2, so **the document disappears from search**. It's on the improvement list (see the README). If someone asks, say: "Version listing and the locking logic are done; wiring a real upload into new versions is the next task."

---

## Step 15 — Refresh tokens, theft detection and logout

🎯 **Goal:** Show how a login stays alive safely and how stolen tokens are caught.

🗣️ **Say it simply:**
> "The 15-minute pass keeps expiring. Instead of asking for the password again, the app quietly swaps the 7-day refresh token for a new pair. Each refresh token works **only once**. If an old one is used again, someone has a copy — so Knoxy cancels the whole login chain."

**Setup:** Log in as Alice again, then copy the `refresh_token` into a variable we'll call **R1**.

### 15a. Normal refresh
```
POST {{base_url}}/auth/refresh
Content-Type: application/json
```
```json
{ "refresh_token": "<R1>" }
```
✅ **200 OK**
```json
{
  "access_token": "eyJ...(new)",
  "refresh_token": "eyJ...(new, call it R2)",
  "token_type": "bearer",
  "expires_in": 900
}
```

### 15b. Replay the OLD token (simulated theft)
Send the **same request again with R1**:
→ **401** `{"detail": "Invalid refresh token. Please log in again."}`

### 15c. The whole chain is now dead
Try the **new** token R2:
→ **401** same message. *Everything in that login chain was revoked.*

🔍 **Behind the curtain (Redis)**
```bash
redis-cli --scan --pattern "session:*"
redis-cli HGETALL session:<jti-of-R1>     # status: used → then revoked
redis-cli HGETALL session:<jti-of-R2>     # status: revoked
```
(You can read each token's `jti` by pasting the token into jwt.io.)

### 15d. Logout
Log in again → copy a fresh refresh token →
```
POST {{base_url}}/auth/logout
Content-Type: application/json
```
```json
{ "refresh_token": "<fresh refresh token>" }
```
→ **200 OK** `{"message": "Logged out successfully."}`
Using that refresh token again afterwards → **401**.

⚙️ **Inside**

| File → function | What it does |
|---|---|
| `app/api/v1/auth.py` → `refresh()`, `logout()` | HTTP layer; unified 401 message on any refresh problem; 503 if Redis is down. |
| `app/services/auth_service.py` → `refresh_user_session()`, `logout_user()` | Decodes the refresh token, creates a new one **in the same family**, asks Redis to rotate. |
| `app/core/refresh_sessions.py` | Three small Redis scripts, each running as one uninterruptible step: **register** (login), **rotate** (mark old `used`, create new `active`; if the old one was *already* `used` → mark **every** token in the family `revoked`), **revoke family** (logout). |
| `app/core/tokens.py` | Refresh tokens carry a `family_id`; `decode_token(..., "refresh")` rejects access tokens. |

🗣️ "Why can't Knoxy tell who is the thief? It can't — both the real user and the thief hold a valid-looking old token. So the safest answer is to cancel everything. The real user just logs in again; the thief is locked out."

> To show **access token expiry live** (optional): set `ACCESS_TOKEN_EXPIRE_MINUTES=1` in `.env`, restart the API, log in, wait 60 seconds, call `/auth/me` → **401** `Invalid or expired access token.` Then refresh to get a new one. Remember to set it back.

---

## Step 16 — Reliability demos

🎯 **Goal:** Show that Knoxy keeps working when parts of it break. These are the "wow" demos; pick one or both.

### 16a. "The queue/dispatcher is down — nothing is lost" (≈3 min)

🗣️ "Let's pretend our job system is broken. Does the upload get lost?"

1. **Stop the dispatcher** (Terminal 2 → `Ctrl+C`).
2. Upload `remote_work_guide.txt` again with a **new key** (`upload-remote-outage-001`) → **201**, `status: "pending"`.
3. Wait 15 seconds, then `GET` the document → **still `pending`** (nobody is moving the note).
4. Show the waiting note:
   ```sql
   SELECT id, event_type, status, attempts FROM outbox_events ORDER BY created_at DESC LIMIT 1;
   ```
   → `status = pending`.
5. **Start the dispatcher again** (`python -m scripts.dispatch_outbox`).
6. Within seconds the worker logs show processing, and the document becomes `ready`.

> Say: "The upload was safe the whole time because the to-do note was saved together with the document."

*Files to mention:* `app/repositories/outbox_repository.py`, `app/services/outbox_dispatcher.py`, `scripts/dispatch_outbox.py`.

### 16b. "A job that always fails → retries → dead letter" (≈2–3 min, start it early)

🗣️ "What if a file can't be processed? Knoxy tries again a few times, then records the failure for a human instead of losing it."

1. Upload `broken.pdf` (the fake PDF that starts with `%PDF-`; it passes the upload checks because the start of the file looks right) with key `upload-broken-001`.
2. Poll the document. It goes `pending → processing` and **stays `processing`** while retries happen. Watch the worker terminal: failure, wait, failure, wait…
3. Retries happen after **10 s, 30 s, and 60 s** — so after roughly **100 seconds** the status becomes **`failed`**.
4. Show the evidence in MongoDB:
   ```javascript
   db.processing_results.find({ status: "failed" }).pretty()
   db.dead_letters.find().pretty()
   ```
   Example dead letter:
   ```json
   {
     "event_id": "…",
     "org_id": "a1b2c3d4-...",
     "document_id": "…",
     "version": 1,
     "status": "dead_letter",
     "error": "Unable to extract text from PDF document.",
     "payload": { "…": "original job details" },
     "failed_at": "…"
   }
   ```
5. Search still works for other documents — one bad file doesn't affect the system.

*Files to mention:* `app/services/outbox_dispatcher.py` (retry settings), `app/workers/ingest.py` → `on_ingestion_failure()` (marks `failed`, saves result + dead letter), `app/repositories/mongo/dead_letter_repository.py`, `scripts/run_worker.py` (starts the scheduler that makes the waiting retries work).

> If the status doesn't move to `failed` after ~2 minutes, check the worker terminal for errors (see Troubleshooting).

### 16c. (Optional) "Two workers, same job"
Mention only: `app/core/worker_lock.py` gives each document+version a Redis lock, so if two workers receive the same job, the second one logs "duplicate job skipped". Covered by `tests/workers/test_worker_lock.py` and `test_ingest_pipeline.py`.

---

## Step 17 — Delete and audit log

🎯 **Goal:** Only admins can delete; every important action is recorded.

📮 **Carol (editor) tries:**
```
DELETE {{base_url}}/orgs/{{org_id}}/documents/{{doc_id}}
Authorization: Bearer {{carol_access}}
```
→ **403** `You do not have permission to perform this action.`

📮 **Alice (admin) deletes:**
```
DELETE {{base_url}}/orgs/{{org_id}}/documents/{{doc_id}}
Authorization: Bearer {{alice_access}}
```
→ **204 No Content** (empty body).

📮 **Check it's gone:**
```
GET {{base_url}}/orgs/{{org_id}}/documents/{{doc_id}}
```
→ **404** `{"detail": "Document not found."}`

> **Search cache heads-up:** an identical search made in the last 60 seconds may still show the deleted document, because the cache isn't cleared on delete (it's on the improvement list). To avoid confusion, search with a *different* query (e.g. `q=leave`) or wait a minute. If someone spots it, be upfront: "Cache entries expire after 60 seconds; clearing on delete is a planned fix."

⚙️ **Inside**

| File → function | What it does |
|---|---|
| `app/services/document_service.py` → `delete_document()` | Checks `documents:delete` (admin only) → writes the audit record **first** (title, type, version) → deletes the document → commits, all in one transaction. |
| `app/repositories/document_repository.py` → `delete_document()` | Removes the row. |
| Database rules in `app/models/` | `ON DELETE CASCADE` automatically removes that document's versions, tag links and search entry. |
| `app/repositories/audit_repository.py` | Writes audit rows. |

🔍 **Behind the curtain — the audit trail**
```sql
SELECT created_at, action, resource_id, detail
FROM audit_log
ORDER BY created_at DESC
LIMIT 10;
```
You'll see `document.uploaded`, `document.updated` (with old and new title) and `document.deleted` — **the delete record is still there even though the document is gone.**

🗣️ "Who deleted that file? The audit log knows."

> Be honest if asked: the audit data is recorded; an API endpoint to *read* it isn't built yet (it's on the roadmap). Also, deleting currently removes database rows but doesn't yet clean the stored file and MongoDB pieces — a known improvement.

---

## Step 18 — Wrap-up

🗣️ **Closing script (about a minute):**
> "To recap what we saw: people register and log in with short-lived, rotating tokens. They work inside organizations with roles. Uploading is instant and safe to repeat; the heavy lifting happens in the background and survives crashes. Search is smart, ranked and cached. And at every layer, one company can't see another's data."

**Draw/show the architecture one more time:**

```
Postman ─▶ FastAPI ─▶ Services ─▶ Repositories ─▶ PostgreSQL / MongoDB / Redis
                │
                └─ upload saves document + "to-do note" (outbox) in ONE transaction
                         │
          Dispatcher ───┘──▶ Redis queue ──▶ Worker ──▶ read file ─▶ chunks (MongoDB)
                                                              └──▶ search index (PostgreSQL)
```

**What's next on the roadmap:** rate limiting, audit-log read endpoint, Docker Compose, logging/metrics, more tests, cleanup on delete, real file upload for new versions, Google login.

---

# Part C — Reference

## C1. Endpoint cheat sheet

Base URL: `http://127.0.0.1:8000/api/v1`

| # | Method | Path | Auth | Role | Success | Used in |
|---|---|---|---|---|---|---|
| 1 | GET | `/health` | — | — | 200 | Step 0 |
| 2 | GET | `/ready` | — | — | 200 / 503 | Step 0 |
| 3 | POST | `/auth/register` | — | — | 201 | Step 1 |
| 4 | POST | `/auth/login` | — | — | 200 | Step 2 |
| 5 | GET | `/auth/me` | Bearer | any | 200 | Step 3 |
| 6 | POST | `/auth/refresh` | refresh token in body | — | 200 | Step 15 |
| 7 | POST | `/auth/logout` | refresh token in body | — | 200 | Step 15 |
| 8 | POST | `/orgs` | Bearer | any user | 201 | Step 4 |
| 9 | POST | `/orgs/{org}/members` | Bearer | admin | 201 | Step 5 |
| 10 | GET | `/orgs/{org}/members` | Bearer | any member | 200 | Step 5 |
| 11 | PATCH | `/orgs/{org}/members/{user}` | Bearer | admin | 200 | Step 12 |
| 12 | DELETE | `/orgs/{org}/members/{user}` | Bearer | admin | 204 | Step 12 |
| 13 | POST | `/orgs/{org}/documents` | Bearer + `Idempotency-Key` | editor+ | 201 / 200 | Steps 6, 8 |
| 14 | GET | `/orgs/{org}/documents` | Bearer | viewer+ | 200 | Step 10 |
| 15 | GET | `/orgs/{org}/documents/cursor` | Bearer | viewer+ | 200 | Step 10 |
| 16 | GET | `/orgs/{org}/documents/{id}` | Bearer | viewer+ | 200 | Step 7, 10 |
| 17 | PATCH | `/orgs/{org}/documents/{id}` | Bearer | editor+ | 200 | Step 14 |
| 18 | DELETE | `/orgs/{org}/documents/{id}` | Bearer | admin | 204 | Step 17 |
| 19 | GET | `/orgs/{org}/search?q=` | Bearer | viewer+ | 200 | Step 11 |
| 20 | POST | `/orgs/{org}/tags` | Bearer | editor+ | 201 | Step 14 |
| 21 | GET | `/orgs/{org}/tags` | Bearer | viewer+ | 200 | Step 14 |
| 22 | POST | `/orgs/{org}/documents/{id}/tags` | Bearer | editor+ | 204 | Step 14 |
| 23 | GET | `/orgs/{org}/documents/{id}/tags` | Bearer | viewer+ | 200 | Step 14 |
| 24 | DELETE | `/orgs/{org}/documents/{id}/tags/{tag}` | Bearer | editor+ | 204 | Step 14 |
| 25 | GET | `/orgs/{org}/documents/{id}/versions` | Bearer | viewer+ | 200 | Step 14 |
| 26 | POST | `/orgs/{org}/documents/{id}/versions` | Bearer | editor+ | 201 | *(not demoed — see Step 14 note)* |

## C2. What the status codes mean

| Code | Plain meaning | Seen in Knoxy when… |
|---|---|---|
| **200** OK | Worked | Normal reads; repeated upload |
| **201** Created | New thing created | Register, org, upload, tag |
| **204** No Content | Worked, nothing to return | Delete, attach/detach tag |
| **400** Bad Request | Request understood but invalid | Wrong file type, bad cursor |
| **401** Unauthorized | "I don't know who you are" | Missing/expired/invalid token, wrong password |
| **403** Forbidden | "I know who you are, but you can't do this" | Not a member, wrong role |
| **404** Not Found | Doesn't exist (in your organization) | Unknown document/user/tag |
| **409** Conflict | Clashes with existing data | Duplicate email, duplicate member, last admin, upload already in progress |
| **422** Unprocessable | Input failed validation | Short password, bad email, missing header, limit too large |
| **503** Service Unavailable | A dependency is down | Redis/DB down in `/ready` or login |

**Easy way to remember 401 vs 403:** 401 = "who are you?"; 403 = "you can't do that."

## C3. Troubleshooting during the demo

| Symptom | Likely cause | Fix |
|---|---|---|
| Every request returns **401** after a while | Access token expired (15 min default) | Log in again (or use refresh); use a longer `ACCESS_TOKEN_EXPIRE_MINUTES` on demo day |
| Document stays **`pending`** forever | Dispatcher isn't running | Start `python -m scripts.dispatch_outbox`; check `outbox_events` status |
| Document stays **`processing`** | Worker not running, crashed, or is still retrying | Check Terminal 3 logs; restart `python -m scripts.run_worker` |
| Document ends **`failed`** | File couldn't be read (empty/scanned PDF, encrypted PDF, invalid file) | Look at `db.processing_results.find({status:"failed"})` for the error |
| Retries never happen after a failure | Worker scheduler not active | Make sure you started the worker with `scripts/run_worker.py` (not `run_worker_old.py`); check worker log for scheduler errors |
| `/ready` returns **503** | One database isn't running | Read which one says `unavailable`; start it |
| Upload returns **422** | Missing `Idempotency-Key` header, or `file` field isn't type *File* in Postman form-data | Add the header; set the key type to File |
| Upload returns **409** "already processing" | Same key sent while the first request is still running, or a crashed request left a reservation | Use a new key (reservation expires after 24 h) |
| Search returns nothing | Document not `ready` yet; or you're searching the wrong organization; or query under 2 characters | Check status first |
| Login returns **503** | Redis isn't reachable (it stores login sessions) | Start Redis |
| App crashes at start with a "JWT_SECRET_KEY" message | Secret missing or shorter than 32 characters | Set a long `JWT_SECRET_KEY` in `.env` |
| Search shows a deleted/renamed old title | 60-second cache | Wait a minute or change the query |
| **Alembic / "table does not exist"** | Migrations not applied | `alembic upgrade head` |
| Mongo errors about indexes | Indexes not created | `python -m scripts.init_mongodb` |

## C4. Questions people usually ask (with answers)

**Why not process the file during the upload request?**
Large PDFs can take many seconds. Users would wait, requests could time out, and a crash would lose the work. Background jobs keep uploads fast and let us retry safely.

**Why this "outbox" step — why not put the job on the queue directly?**
Two systems (PostgreSQL and Redis) can't be saved in one transaction. If we saved the document and then the queue was down, the document would never be processed. Saving a note *inside* PostgreSQL's transaction guarantees nothing is lost; the dispatcher forwards it later.

**Why three databases?**
Each is best at one thing: PostgreSQL for correct, connected data (users, roles, documents); MongoDB for flexible, large text pieces; Redis for fast, temporary things (cache, locks, sessions, queue).

**How do you stop one company from seeing another's data?**
Several locks: membership check, an organization filter on every database query, organization-scoped MongoDB data and cache keys, organization-based file folders, plus automated tests (Step 13).

**What if a worker crashes halfway?**
The job is retried. Locks expire. Re-running is safe because the steps are designed to be repeatable (upserts, "already completed" check).

**Why Argon2 and not a simple hash?**
Argon2id is built to be slow and memory-hungry for attackers, and adds a unique salt per password.

**Why two tokens?**
Short-lived access tokens limit damage if stolen; refresh tokens let users stay logged in without re-typing passwords, and each can be used only once so theft is detectable.

**Is search "AI"?**
No. It's PostgreSQL's built-in full-text search (word roots, ranking, highlights). The MongoDB chunks are prepared for future AI/semantic features.

**Can it scale?**
The API and workers hold no state of their own, so you can run more copies. Indexes keep queries fast. Running more workers speeds up processing — the Redis lock prevents duplicate work.

**What's not done yet?**
Rate limiting, Google login, audit-log read endpoint, metrics/logging, Docker Compose, cleanup of files/chunks on delete, real file upload for new versions. (See README §15–16.)

**Which scanned PDFs work?**
Scanned PDFs without a text layer have nothing to extract and end up `failed` with an "empty or scanned" message. OCR isn't included.

## C5. Resetting between demos

The easy way: **use new email addresses and a new organization name** each time (for example `alice2@acme.com`) — nothing needs cleaning.

If you want a truly clean slate (⚠️ **development database only — this deletes data**):

```sql
-- PostgreSQL (order matters because of foreign keys)
TRUNCATE document_tags, tags, document_search, document_versions,
         outbox_events, audit_log, documents, memberships,
         organizations, users CASCADE;
```
```javascript
// MongoDB
use knoxy
db.chunks.deleteMany({})
db.processing_results.deleteMany({})
db.dead_letters.deleteMany({})
```
```bash
# Redis (dev only — clears everything in the selected database)
redis-cli FLUSHDB
```
Optionally delete the contents of the `storage/documents/` folder.

---

*Presenter's last tip: practise Steps 6–7 (upload → background processing) twice before presenting — it's the part with the most moving pieces, and it is the part that impresses people most.*
