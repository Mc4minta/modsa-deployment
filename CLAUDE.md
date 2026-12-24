# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project overview

MOD-SA: KMUTT Student Affairs RAG chatbot.

- `backend/` — **active** backend. FastAPI + LangChain + ChromaDB, OpenAI-compatible LLM/embeddings (Ollama supported locally).
- `backend_old/` — legacy backend; no longer in the tree (reference only, do not recreate). Prepared chunks live in `data/chunks/` (compose sets `RAG_SOURCE_PATHS=/app/data/chunks`).
- `frontend/` — React + TypeScript + Vite client (`npm run check` = lint, typecheck, tests, build).
- `nginx/` — `nginx.conf` (static frontend, `/api` allowlist, rate limits) and `Dockerfile` (builds the frontend into the Nginx image).
- `datasets/` — raw/processed/eval data backing the knowledge base.
- `.agents/skills/modsa-backend/SKILL.md` and `docs/backend-structure.md` — deeper architecture/rules reference for backend work; read these before non-trivial backend changes. Deployment runbook: root `DEPLOYMENT.md`.

## Commands

No CI, no linter config, no automated test suite exists — verification is manual (curl smoke checks + `scripts/test_rag.py`).

```bash
cd backend
python -m venv .venv && pip install -r requirements.txt
cp .env.example .env
uvicorn main:app --reload --host 127.0.0.1 --port 8000

# smoke checks
curl http://127.0.0.1:8000/health
curl -X POST http://127.0.0.1:8000/chat/ask -H "Content-Type: application/json" -d '{"question":"..."}'
curl -X POST http://127.0.0.1:8000/admin/reindex   # add -H "X-Admin-Key: ..." if ADMIN_API_KEY set

python -c "import main"   # import sanity check after changes, run from backend/

# docker (repo root)
docker compose up --build
```

## Architecture

Strict layered dependency direction (`backend/`):

```
api/ → services/ → core/ | pipeline/ → external systems
```

| Layer | Path | Does | Must not |
|-------|------|------|----------|
| API | `api/` | Routes, validation, HTTP errors | LLM init, Chroma, prompts, loaders |
| Services | `services/` | Workflows: `rag_service.py` (ask), `ingestion_service.py` (ingest) | FastAPI Request/Response types (except unavoidable) |
| Core | `core/` | Reusable clients: `llm.py`, `embeddings.py`, `vectorstore.py`, `hybrid.py` (dense + BM25 index built from Chroma at startup) | Routes, ingest orchestration |
| Pipeline | `pipeline/` | Data prep: `loaders.py`, `chunking.py`, `manifest.py` | Calling LLM or FastAPI |
| Prompts | `prompts/` | `rag_prompt.py` templates | Retrieval logic |
| Schemas | `schemas/` | Pydantic request/response models | Side effects |

Do not add `utils/`, `database/`, or `models/` unless clearly needed. Do not put business logic in `api/`.

**Indexing data flow:** source files (chunk JSON / PDF / text) → `pipeline/loaders` → `pipeline/chunking` (skipped if already `_prechunked`) → batched embeddings → Chroma (`CHROMA_DIR`/`CHROMA_COLLECTION`).

**Q&A data flow:** `POST /chat/ask` → `services/rag_service` → (with history: `services/query_rewrite` rewrites the follow-up and picks the pins) → `core/vectorstore` retrieve → `prompts/rag_prompt` + `core/llm` → `{answer, sources}`.

**API endpoints:**

| Method | Path | Body/headers | Response |
|---|---|---|---|
| GET | `/health` | — | `{status, ingestion}` |
| POST | `/chat/ask` | `{"question": "...", "pinned_doc_ids": [], "history": []}` (both optional; pins: doc_ids the previous answer used; history: up to 3 `{question, answer, doc_ids}`) | `{answer, sources, doc_ids}` |
| POST | `/admin/reindex` | optional `X-Admin-Key` | ingest result dict |

Startup lifespan in `main.py` runs `ingest_sources` (skips rebuild if source manifest fingerprint unchanged, unless `force=True`).

## Config

Centralized in `backend/config.py` via `pydantic-settings`, read from `.env`. Key vars: `LLM_BASE_URL`/`LLM_API_KEY`/`LLM_MODEL`, `EMBEDDING_BASE_URL`/`EMBEDDING_API_KEY`/`EMBEDDING_MODEL`, `CHROMA_DIR`, `CHROMA_COLLECTION`, `RAG_SOURCE_PATHS` (comma-separated), `CHUNK_SIZE`, `CHUNK_OVERLAP`, `RETRIEVAL_K`, `RETRIEVAL_MODE` (`hybrid`/`dense`), `HYBRID_ALPHA`, `CORS_ORIGINS`, `ADMIN_API_KEY` (optional). Embeddings auto-switch to Ollama mode when the embedding host is `localhost`/`127.0.0.1` port `11434`.

## RAG behavior rules

- Answers must use retrieved context only — never invent unsupported facts.
- When retrieval is empty, return the Thai/English no-verified-info fallback with `sources: []`.
- Preserve source metadata (`source`, `title`, `department`, `url`, `page`) through retrieval and response.
- Prepared chunk JSON is pre-chunked (`_prechunked`) — do not re-split it in `pipeline/chunking`.
- Embed/add to Chroma in batches — a large single batch can break local Ollama.
- Reindex via `POST /admin/reindex`; never hand-edit Chroma's on-disk files.

## Modification guidelines

- Reuse `rag_service` / `ingestion_service` rather than adding parallel workflows.
- Keep `api/` thin — no business logic there.
- Don't replace LangChain unless necessary; don't introduce Redis or extra services before they are needed. KMUTT OAuth2 login is planned; do not implement it without an approved design.
- Preserve `backend_old` behavior unless a change is intentional (it's the behavioral reference, even though it's not actively maintained).

## Testing checklist (after backend changes)

- `python -c "import main"` succeeds from `backend/`
- `GET /health` returns `status: ok`
- Startup or `POST /admin/reindex` indexes sources
- `POST /chat/ask` returns answer + sources for a known topic
- Empty question → 422
- Empty index → no-verified-info fallback, `sources: []`

Full project reference (architecture, API contract, data, deployment, open work): [docs/PROJECT-BIBLE.md](docs/PROJECT-BIBLE.md).
