# Knoxy Frontend (React + Vite)

## Run
1. Start the backend (FastAPI on http://127.0.0.1:8000):  `uvicorn app.main:app --reload`
   (Postgres, MongoDB, Redis, Qdrant and the workers should be running for full functionality.)
2. In this folder:
   npm install
   npm run dev
3. Open http://localhost:5173

No CORS setup is needed: Vite proxies `/api` to the backend (see vite.config.js).

## Demo flow
1. Register two accounts, log in with the first
2. Organizations -> create one
3. Members -> add the second user as viewer, show role change / remove
4. Documents -> upload a PDF/DOCX/TXT, watch status go pending -> processing -> ready (Refresh)
   Open Details -> rename, tags, versions. Try filters, sorting, offset vs cursor pagination
5. Search -> keyword search with highlighted snippets
6. AI Assistant -> ask a question, show answer, citations and sources
7. System Health -> shows Postgres / MongoDB / Redis / Qdrant status
