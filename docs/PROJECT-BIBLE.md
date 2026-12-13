# MOD-SA Project Bible

This is the single reference for the MOD-SA project: what it is, how it is built, how it runs, and what is still open. It describes `dev` at commit `f2f7b52` (read on 2026-12-11).

Conventions in this file:

- A path in backticks is where the fact comes from. If a fact has no path, it follows from the section's cited files.
- **INFERRED** = deduced from code or config, not stated anywhere. **UNKNOWN** = cannot be determined from the repo. **TODO(owner)** = a decision or fact only the project owner can supply. Nothing marked this way has been guessed.
- **VERIFIED (date)** appears only where `docs/auth-design.md` marks a fact as verified on the real VM, or where this file's author ran the command (stated in section 13).
- No secrets, no real student data. Environment variables are listed by name only.

---

## 1. Purpose and users

MOD-SA is a retrieval-augmented chatbot that answers KMUTT Student Affairs questions from a fixed set of prepared university documents (`README.md`, `docs/auth-design.md` section 1).

- Users: students, prospective students, parents and university personnel (`backend/prompts/rag_prompt.py`, role paragraph). The app has no accounts; every visitor is anonymous (`docs/auth-design.md` section 2).
- Languages: Thai and English. The UI has Thai and English strings (`frontend/src/i18n/locales.ts`). The prompt tells the model to answer in the language of the question (`rag_prompt.py`, section 4). The knowledge base is Thai except a few English documents (`data/chunks/*`, `metadata.language`).
- Public URL named in the docs: `https://modsa.project.cpe.kmutt.ac.th/` (`README.md`, `DEPLOYMENT.md`).

What it must not do (`CLAUDE.md` "RAG behavior rules", `rag_prompt.py` section 1):

- Answer only from retrieved documents. Never invent policies, deadlines, fees, contacts or URLs.
- When nothing is retrieved, return the fixed Thai or English "no verified information" text with `sources: []` (`backend/services/rag_service.py`: `NO_VERIFIED_INFO_TH`, `NO_VERIFIED_INFO_EN`).
- Not an official decision-maker. It does not promise scholarships or approvals (`rag_prompt.py` role and section 1).
- Not accept secrets or national IDs in questions (`backend/schemas/chat.py`).

## 2. At a glance

Production is one Docker Compose stack on an on-prem Ubuntu host: an Nginx container serves the React build and proxies two API routes to a private FastAPI container that holds an embedded ChromaDB and calls an external OpenAI-compatible gateway (`README.md`, `DEPLOYMENT.md`, `docker-compose.yml`).

```mermaid
flowchart LR
    B[Browser] -->|HTTPS, TLS point UNKNOWN| N
    subgraph VM["On-prem host: Docker Compose, network modsa 172.28.0.0/16"]
        N["nginx :80<br/>static React build<br/>/api allowlist + rate limits"]
        F["FastAPI backend :8000<br/>not published"]
        C[("ChromaDB embedded<br/>bind mount ./data/chroma")]
        N -->|"/api/health, /api/chat/ask"| F
        F --- C
    end
    F -->|outbound HTTPS| G["KMUTT CPE AI Gateway<br/>LLM + embeddings, OpenAI-compatible"]
    T["ngrok (legacy, profile tunnel)"] -.->|nginx:80| N
    V["Vercel frontend (legacy)"] -.->|via ngrok| T
```

The dashed Vercel/ngrok path is a legacy fallback (`DEPLOYMENT.md` section 10). How traffic reaches Nginx and where TLS ends is **TODO(owner)** (`README.md`, `DEPLOYMENT.md` section 9, `nginx/nginx.conf`).

| Service | Source | Container port | Published | Notes |
|---|---|---|---|---|
| `backend` | `backend/Dockerfile` | 8000 | No | Runs as UID/GID 10001, `mem_limit: 4g`, `cpus: 2.0`, health check on `/health`, start period 600 s (`docker-compose.yml`). One uvicorn worker (`backend/Dockerfile`). |
| `nginx` | `nginx/Dockerfile` | 80 | Only through an override | `docker-compose.local.yml` publishes `127.0.0.1:8080:80`. `docker-compose.prod.yml` publishes `80:80`. Base file publishes nothing. `mem_limit: 128m`, `cpus: 0.5`. |
| `ngrok` | `ngrok/ngrok:latest` | n/a | n/a | Legacy. Only with `--profile tunnel`. Needs `NGROK_AUTHTOKEN`, `NGROK_DOMAIN`. |

Image bases: `python:3.12.8-slim-bookworm`, `node:22-alpine` (build stage), `nginx:1.27.3-alpine`. The Nginx image is built locally and tagged `modsa-nginx:1.27.3-web` (`docker-compose.yml`).

## 3. Repository map

The repo is `Mc4minta/modsa-deployment` (`docs/auth-design.md` section 2). Active code is `backend/`, `frontend/`, `nginx/` and `data/chunks/`.

| Path | Purpose | Status |
|---|---|---|
| `backend/` | FastAPI + LangChain + ChromaDB service | Active |
| `frontend/` | React 19 + TypeScript + Vite 8 client | Active |
| `nginx/` | `nginx.conf` and `Dockerfile` (builds the frontend into the Nginx image) | Active |
| `data/chunks/` | Prepared chunk JSON, 71 files, 1,233 chunks; baked into the backend image | Active (the knowledge base) |
| `data/raw/`, `data/processed/` | Source Markdown (71 files each) and cleaned Markdown | Active, build inputs |
| `data/pipeline/` | Python scripts: `triage.py`, `normalize.py`, `clean.py`, `chunk.py` | Active, run by hand (section 7) |
| `data/evaluation/` | Question sets for evaluation (`final/` is the one to use) | Active, reference |
| `data/sources.json` | Hand-edited metadata sidecar read by `chunk.py` | Active |
| `data/chunks_081026.zip`, `data/data_081026.zip` | Dated archives | Reference, tracked in Git |
| `scripts/` | `backup.sh`, `restore.sh`, `reindex.sh` (active); `test_rag.py`, `create_modsa_structure.py` (stale, section 11) | Mixed |
| `docs/` | Guides, reports, design docs (index in section 15) | Mixed |
| `.agents/skills/modsa-backend/SKILL.md` | Agent skill for backend work | Stale in parts (section 11) |
| `.claude/skills/update-project-bible/SKILL.md` | Skill that refreshes `docs/PROJECT-BIBLE.md` | Active |
| `render.yml` | Render.com fallback blueprint | Fallback, not used in production |
| `run.bat` | Windows launcher for local backend + frontend dev servers | Active, local only |
| `backend_old/` | Previous monolithic backend | Reference only. Not in the tree on `dev` (`CLAUDE.md`). Do not recreate. |
| `graph/` | GraphRAG pipeline | Exists only on branch `graph-rag`, not on `dev` (section 9) |

## 4. Backend

The backend is a thin FastAPI app with strict layering; startup ingestion builds the Chroma index and chat requests do retrieve-then-generate (`CLAUDE.md`, `backend/main.py`).

### 4.1 Layering rules

Dependency direction: `api/` -> `services/` -> `core/` | `pipeline/` -> external systems (`CLAUDE.md`).

| Layer | Path | Does | Must not |
|---|---|---|---|
| API | `backend/api/` | Routes, validation, HTTP errors | LLM, Chroma, prompts, loaders |
| Services | `backend/services/` | `rag_service.py` (ask), `ingestion_service.py` (ingest) | FastAPI request/response types |
| Core | `backend/core/` | Clients: `llm.py`, `embeddings.py`, `vectorstore.py` | Routes, ingest orchestration |
| Pipeline | `backend/pipeline/` | `loaders.py`, `chunking.py`, `manifest.py` | Call LLM or FastAPI |
| Prompts | `backend/prompts/` | `rag_prompt.py` | Retrieval logic |
| Schemas | `backend/schemas/` | Pydantic models | Side effects |

Do not add `utils/`, `database/`, `models/` unless clearly needed (`CLAUDE.md`).

### 4.2 Routes (backend side, no `/api` prefix)

| Method | Path | File | What it does |
|---|---|---|---|
| GET | `/health` | `api/health.py` | Returns `{"status":"ok","ingestion":<last ingest result or null>}`. Returns 200 even if startup ingestion failed. |
| POST | `/chat/ask` | `api/chat.py` | Validates `AskRequest`, calls `answer_question`, returns `AskResponse`. Any exception becomes HTTP 500 `{"detail":"Internal server error"}`; details go to the log only. Logs outcome, elapsed time, answer length and source count. |
| POST | `/admin/reindex` | `api/admin.py` | Requires header `X-Admin-Key` equal to `ADMIN_API_KEY` (constant-time compare). 500 if `ADMIN_API_KEY` is unset, 401 if wrong or missing. Runs `ingest_sources(force=True)` and stores the result in app state. |

FastAPI also serves `/docs`, `/redoc`, `/openapi.json` inside the container (default FastAPI behavior, `backend/main.py` sets none of them off). Nginx blocks them (section 5).

### 4.3 Schemas (`backend/schemas/chat.py`)

- `AskRequest`: `question` (string, trimmed, 1 to 1500 characters). Extra fields are rejected (`extra="forbid"`). Blank after trimming is rejected. Questions that contain secrets are rejected with a validation error: password/token/API-key patterns, `sk-`/`ghp_`/`AIza`/`AKIA` keys, JWTs, private-key blocks, the Thai terms for national ID and password, `คีย์ API`, and any 13-digit number (national ID shape).
- `AskResponse`: `answer` (string), `sources` (list of objects).
- A source object holds `source` and optionally `title`, `department`, `url`, `page` (1-indexed) (`services/rag_service.py` `source_summary`).
- The frontend repeats the same checks in `frontend/src/utils/guards.ts`. INFERRED: the comment in the improve-chatbot version says to keep both in sync.

### 4.4 Configuration (names only; `backend/config.py`, loaded from `.env` by `pydantic-settings`)

| Group | Variables |
|---|---|
| LLM | `LLM_BASE_URL`, `LLM_API_KEY` (alias `OPENAI_API_KEY`), `LLM_MODEL`, `LLM_TIMEOUT` (default 30), `LLM_MAX_RETRIES` (default 2), `LLM_ENABLE_THINKING` (unset by default), `LLM_MAX_TOKENS` (unset by default) |
| Embeddings | `EMBEDDING_PROVIDER` (`ollama` default, `huggingface`, `openai`), `EMBEDDING_BASE_URL`, `EMBEDDING_API_KEY`, `EMBEDDING_MODEL`, `EMBEDDING_TIMEOUT` (default 30), `EMBEDDING_MAX_RETRIES` (default 2) |
| Storage and ingest | `CHROMA_DIR` (default `chroma_db`), `CHROMA_COLLECTION` (default `modsa_kmutt`), `RAG_SOURCE_PATHS` (comma-separated; code default `chunks`), `CHUNK_SIZE` (1000), `CHUNK_OVERLAP` (150), `RETRIEVAL_K` (4) |
| Reserved | `RETRIEVAL_MIN_RELEVANCE` (default 0.35). Defined in config but **not read by any code on `dev`** (section 11). |
| Server | `APP_HOST`, `APP_PORT`, `CORS_ORIGINS`, `ADMIN_API_KEY` |
| Data pipeline only | `TYPHOON_OCR_API_KEY` (`.env.example`; used by `data/pipeline`) |
| Legacy tunnel | `NGROK_AUTHTOKEN`, `NGROK_DOMAIN` (`.env.vm.example`, `docker-compose.yml`) |

Notes:

- The Ollama embedding provider normalizes the base URL to scheme, host and port (`Settings.resolved_embedding_base_url`). CLAUDE.md says embeddings switch to Ollama when the host is `localhost:11434`; the code instead switches on `EMBEDDING_PROVIDER` (conflict, section 11).
- `EMBEDDING_PROVIDER=huggingface` without `EMBEDDING_API_KEY` raises an error. Only the `openai` provider uses `EMBEDDING_TIMEOUT` and `EMBEDDING_MAX_RETRIES` (`.env.vm.example` comment, `core/embeddings.py`).
- Compose overrides three values for the container: `CHROMA_DIR=/app/chroma_db`, `RAG_SOURCE_PATHS=/app/data/chunks`, `APP_HOST=0.0.0.0` (`docker-compose.yml`).
- Env files: `.env.example` (local dev, backend), `.env.vm.example` (VM; copy to `.env`, `chmod 600`), `backend/.env.example` (backend-only copy, still describes Render/Hugging Face).

### 4.5 RAG flow on `dev`

Indexing (`services/ingestion_service.py`, `pipeline/*`), at startup and on `/admin/reindex`:

1. `main.py` lifespan calls `ingest_sources(settings)`. A failure is logged and recorded as `{"status":"error",...}`; the app still starts.
2. `discover_source_files` walks `RAG_SOURCE_PATHS` for `.pdf`, `.txt`, `.md`, `.json` (sorted).
3. `build_manifest` hashes each file (SHA-256, size, mtime) and compares with `source_manifest.json` in `CHROMA_DIR`. If equal and the collection is not empty, return `{"status":"skipped","reason":"source files unchanged","files":N}`. If equal but the collection is empty, rebuild.
4. `reset_collection` deletes the Chroma collection and drops the cached store.
5. `load_documents`: JSON files use `load_json_documents` (schema `{doc_id, metadata, chunks[]}`); each chunk becomes a Document flagged `_prechunked`. Chunk `page` is stored 0-indexed (pipeline pages are 1-indexed). PDF and text files are loaded with LangChain loaders.
6. `split_documents`: pre-chunked documents are kept as they are. Others are split with `RecursiveCharacterTextSplitter` (`CHUNK_SIZE`, `CHUNK_OVERLAP`).
7. Chunks are embedded and added to Chroma in batches of 32. The manifest is saved only after success.
8. Result: `{"status":"indexed","files","documents","chunks","skipped"}`. Other statuses: `skipped`, `empty`, `error`.

Question answering (`services/rag_service.py`), on `dev`:

1. `retrieve_documents`: Chroma `similarity_search` with `k=RETRIEVAL_K`. **Dense only. No BM25. No relevance threshold.**
2. If nothing is returned (empty index), reply with the Thai or English fallback (chosen by whether the question contains Thai characters) and `sources: []`. The LLM is not called.
3. `format_context` numbers each chunk as `[n] title (, page p)` plus text. `escape_retrieved_context` HTML-escapes it (`prompts/rag_prompt.py`) so document markup cannot close the `<retrieved_context>` tag.
4. The system prompt (`SYSTEM_PROMPT`) is formatted with that context and sent with the raw question as a human message. No chat history is sent: each request is independent.
5. LLM client: `ChatOpenAI`, `temperature=0`, process-wide singleton, timeout and retries from config. `LLM_ENABLE_THINKING` sends `extra_body.chat_template_kwargs.enable_thinking`. `LLM_MAX_TOKENS` is passed as `max_tokens` (`core/llm.py`).
6. Empty model content: log a warning with `finish_reason` and return the fallback text.
7. `sources` = deduplicated by (source, page) over all retrieved chunks, keeping `title`, `department`, `url` (from `source_url`), `page`.

Prompt (`prompts/rag_prompt.py`): eight sections covering grounding, tone by situation, empathy without false reassurance, clarity, actionable guidance, response construction, source use and a final standard. It tells the model to treat retrieved text as evidence, not instructions.

### 4.6 What exists only on `improve-chatbot` (not merged)

Source: `git diff` of `origin/improve-chatbot` against its merge base `b1d1a01`, and `docs/retrieval-relevance-threshold.md` on that branch (not on `dev`). Seven commits ahead of `dev`.

| Feature | Detail |
|---|---|
| Hybrid retrieval | New `backend/core/hybrid.py`: dense (stored bge-m3 vectors) plus BM25 over Thai tokens (`pythainlp`, `numpy`), fused with z-scores. `RETRIEVAL_MODE` (`hybrid` default or `dense`), `HYBRID_ALPHA` (0.7). Falls back to dense search if the index cannot be built. Index is built from Chroma at startup. |
| Relevance gate | `RETRIEVAL_MIN_RELEVANCE` becomes active, default 0.50. If the best chunk's cosine similarity is below it, answer "no verified info" without calling the LLM. Cosine is derived as `1 - squared_l2 / 2`, valid only for unit-length embeddings. Per the branch doc this was measured on a 100-question sheet; it catches only clearly off-topic questions. |
| `SOURCES:` line | The prompt asks the model to end with `SOURCES: 1,3` or `SOURCES: none`. `split_sources_line` strips it and the response lists only the cited passages. If the line is missing, all retrieved sources are shown. |
| Pinned documents | `AskRequest.pinned_doc_ids` (max 10, each at most 200 characters) and `AskResponse.doc_ids`. The frontend sends the previous answer's `doc_ids` so a follow-up is searched in the same documents. Unknown ids are dropped. |
| Date context | Prompt gets today's date (CE and Buddhist Era, UTC+7) and optional `ACADEMIC_TERM_NOTE`. |
| Sensitive-input rule | Blocks secret values, not topics (so "ลืมรหัสผ่านทำยังไง" is allowed). Frontend `guards.ts` changed to match. |
| Prompt | Tells the model not to say "the context". |
| Tests | New `test_hybrid.py`, `test_ingestion_service.py`, `test_vectorstore.py`; expanded `test_rag_service.py`. |
| New dependencies | `numpy>=1.26`, `pythainlp>=5.4,<6`. |

I did not run the `improve-chatbot` code or tests. **UNKNOWN:** whether it is deployed anywhere, and whether a merge into `dev` is planned (it is 21 commits behind `dev`, which changed frontend files; `git merge-tree --write-tree origin/dev origin/improve-chatbot` on 2026-12-11 reported no textual conflicts, which does not prove the merged app works).

## 5. API contract

Only three request shapes reach the backend from the public internet: `GET /api/health`, `POST /api/chat/ask`, and the `OPTIONS` preflight for both (`nginx/nginx.conf`). Everything else under `/api/` returns a JSON 404.

### 5.1 Public routes

| Public path | Methods | Proxied to | Source |
|---|---|---|---|
| `/api/health` | GET, OPTIONS | `http://backend:8000/health` | `nginx.conf` `location = /api/health` |
| `/api/chat/ask` | POST, OPTIONS | `http://backend:8000/chat/ask` | `nginx.conf` `location = /api/chat/ask` |
| `/nginx-health` | any | none (returns `200 ok`) | `nginx.conf`; used by the compose health check |
| `/`, `/assets/*`, any other non-`/api` path | GET | static files; unknown paths fall back to `/index.html` | `nginx.conf` |

Other methods on the two API routes return 404 (not 405). This includes `HEAD`. **INFERRED** from the `if ($request_method !~ ...) return 404` rules.

### 5.2 Blocked

`/api/docs`, `/api/redoc`, `/api/openapi.json`, `/api/admin/*` and any unknown `/api/*` path return `404 {"detail":"Not found"}` (`location ^~ /api/`). Because the allowlist maps `/api/X` to the backend `/X`, the backend `/docs` and `/admin/reindex` are unreachable from outside. `/admin/reindex` is called only from inside the container by `scripts/reindex.sh`.

### 5.3 The `/api` prefix

The backend does not know about `/api`. Nginx maps `/api/chat/ask` to `/chat/ask` and `/api/health` to `/health` with `proxy_pass` (`docs/auth-design.md` section 2.1, `nginx.conf`). The frontend builds URLs as `${API_URL}/chat/ask` and `${API_URL}/health`. `API_URL` is `VITE_API_URL`, else `http://localhost:8000` in dev, else `/api` (`frontend/src/services/api.ts`). The Docker build sets `VITE_API_URL=/api`.

### 5.4 Shapes

Request `POST /api/chat/ask`, `Content-Type: application/json`:

```json
{"question": "string, 1-1500 chars"}
```

Success 200:

```json
{"answer": "string", "sources": [{"source": "string", "title": "string?", "department": "string?", "url": "string?", "page": 1}]}
```

`GET /api/health` 200:

```json
{"status": "ok", "ingestion": {"status": "indexed|skipped|empty|error", "...": "see 4.5"}}
```

HTTP 200 does not prove the index is healthy: check `ingestion.status` is not `error` (`DEPLOYMENT.md` section 5).

### 5.5 Error codes

| Code | Body | Cause | Source |
|---|---|---|---|
| 404 | `{"detail":"Not found"}` | Blocked or unknown `/api/*`, or wrong method on an allowed route | `nginx.conf` |
| 413 | `{"detail":"Request body too large"}` | Body over 16 KiB (`client_max_body_size 16k`) | `nginx.conf` |
| 422 | FastAPI validation body | Empty/too long/sensitive question, unknown field | `schemas/chat.py` |
| 429 | `{"detail":"Too many requests"}` | Nginx rate limit | `nginx.conf` |
| 500 | `{"detail":"Internal server error"}` | Any exception in the chat service (including LLM timeout) | `api/chat.py`, `tests/test_chat_api.py` |
| 502 / 503 / 504 | `{"detail":"Bad gateway"}` etc. | Backend down, unavailable or slow | `nginx.conf` |

All Nginx-generated errors carry `Access-Control-Allow-Origin: *` (`nginx.conf`). `DEPLOYMENT.md` sections 7 and 12 quote an older 500 body `{"detail":"Request timed out."}`; the current code does not return that (section 11).

### 5.6 Limits

| Limit | Value | Source |
|---|---|---|
| Chat per IP | 30 requests/minute, burst 10, nodelay | `nginx.conf` `chat_per_ip` |
| Chat global | 60 requests/minute, burst 20, nodelay | `nginx.conf` `chat_global` |
| Health per IP | 60 requests/minute, burst 20 | `nginx.conf` `health_per_ip` |
| `OPTIONS` | Not rate limited (empty key) | `nginx.conf` maps |
| Body | 16 KiB | `nginx.conf` |
| Nginx proxy timeouts | 10 s connect, 150 s send/read | `nginx.conf` |
| Frontend request timeout | 45 s (health check 10 s) | `frontend/src/services/api.ts` |
| Question length | 1500 characters | `schemas/chat.py`, `frontend/src/utils/guards.ts` |

Client IP for limits comes from `X-Forwarded-For`, trusted only from `172.28.0.0/16` (`set_real_ip_from`). Whether that range is correct for real traffic is **TODO(owner)** (`nginx.conf` comment, `DEPLOYMENT.md` section 9).

### 5.7 CORS

The backend allows origins from `CORS_ORIGINS`, methods GET and POST, headers `Content-Type`, `X-Admin-Key`, `ngrok-skip-browser-warning`, no credentials, preflight cache 7200 s (`backend/main.py`, `tests/test_cors.py`). Same-origin use through Nginx needs no CORS.

## 6. Frontend

The frontend is a Vite single-page app in TypeScript that keeps chat state in a reducer-based hook and persists completed chats to `localStorage` (`frontend/src/hooks/useChatController.ts`, `frontend/src/utils/storage.ts`).

Stack (`frontend/package.json`): React 19, TypeScript 7, Vite 8, `react-router-dom` 7, `react-markdown` with `remark-gfm` and `rehype-sanitize`, `@fontsource/ibm-plex-sans-thai`. Tests: Vitest 4 with Testing Library and jsdom. Lint: Oxlint.

Folder map (`frontend/src/`):

| Path | Role |
|---|---|
| `main.tsx` | Providers: ErrorBoundary > ThemeProvider > LanguageProvider > BrowserRouter > SessionProvider (fake, memory only) > `AppRoutes` |
| `AppRoutes.tsx` | Routes `/` (chat), `/about`, `/faq`, `/privacy`; any other path redirects to `/`. The routes `/login`, `/settings`, `/admin` and `/admin/documents` exist only in builds with `VITE_PORTAL_MOCK=true` (see below) |
| `App.tsx`, `App.css`, `index.css` | Chat shell; design tokens are CSS variables in `index.css` (light, and dark under `[data-theme="dark"]`) |
| `components/` | `ChatPanel`, `InputArea` (includes browser speech input), `MessageBubble`, `Sidebar`, `SourcesPanel`, `SourcesSidePanel`, `StarterQuestions`, `LanguageSwitcher`, `ThemeToggle`, `Wordmark`, `ErrorBoundary`; for the UI-only screens `AccountMenu`, `MockBanner`, `RequireRole` |
| `pages/` | `AboutPage`, `FaqPage`, `PrivacyPage`, `StaticPage`; UI-only: `LoginPage`, `SettingsPage`, `AdminShell`, `AdminPage`, `AdminDocumentsPage` |
| `mock/` | UI-only fake backend: `flag.ts` (build flag), `session.tsx` (fake sign-in held in memory, no token, no storage), `portalApi.ts` (fake stats, documents and feedback behind a `PortalApi` interface) |
| `hooks/useChatController.ts` | Reducer and request lifecycle |
| `services/api.ts` | `askQuestion`, `checkHealth`, `ApiError` codes, response normalization |
| `utils/guards.ts` | Client-side question validation (same rules as the backend) |
| `utils/storage.ts` | Bounded, versioned `localStorage` persistence |
| `i18n/` | `LanguageContext.tsx`, `locales.ts` (Thai and English strings, including page copy) |
| `theme/ThemeContext.tsx` | Light/dark theme |
| `test/`, `*.test.tsx` | Tests |

State flow:

1. The user submits text. `guards.validateQuestion` checks empty, too long (1500) and sensitive input before any request.
2. The reducer (`START_REQUEST`, `REQUEST_SUCCEEDED`, `REQUEST_FAILED`, `CANCEL_REQUEST`, `NEW_CHAT`, `SELECT_CHAT`, `DELETE_CHAT`, `CLEAR_ALL`, `STORAGE_ERROR`) tracks chats and messages. Requests carry IDs, are cancellable and reject late results (`docs/validation/frontend-hardening-report.md`).
3. `askQuestion` posts to `${API_URL}/chat/ask` with a 45 s timeout. Errors map to `UNKNOWN`, `VALIDATION` (400, 422), `AUTH` (401, 403), `RATE_LIMIT` (429), `HTTP`, `SERVER` (5xx), `TIMEOUT`, `ABORT`, `NETWORK`, `MALFORMED`. Answers over 100,000 characters and more than 100 sources are rejected or truncated.
4. Sources are normalized and URLs must be `http:` or `https:`.
5. Storage key `modsa-chats`, version 1. Limits: 50 chats, 100 messages per chat, 20,000 characters per message, 500,000 characters total. Only completed messages are saved; drafts stay in memory. Corruption and quota errors are recovered.
6. Language is stored under `modsa-lang`, theme under `modsa-theme` (falls back to `prefers-color-scheme`); the theme is applied as `data-theme` on `<html>`.

Build and environment:

- `VITE_API_URL` is the API base (`frontend/.env.example`: `http://localhost:8000`). Production build uses `/api` (`nginx/Dockerfile` build arg). `VITE_PORTAL_MOCK="true"` turns on the UI-only screens; it is declared in `frontend/src/vite-env.d.ts` and described in `frontend/README.md`, but not listed in `frontend/.env.example`.
- UI-only screens: login, settings and admin run on fake in-memory data and make no network calls and no real authentication. `AppRoutes.tsx` loads them lazily behind a literal `import.meta.env.VITE_PORTAL_MOCK === "true"` check, so a build without the flag contains no page chunks and no fake data (checked 2026-12-11: `dist/assets` had no `*Page*` files). The backend `/portal` routes do not exist (section 5). Replacing `mock/portalApi.ts` and `mock/session.tsx` with real calls needs an approved auth design (`docs/auth-design.md`, `CLAUDE.md`).
- Commands: `npm run dev`, `npm run lint`, `npm run typecheck`, `npm run test:run`, `npm run build`, `npm run check` (all four in order).
- `node scripts/mock-browser-api.mjs` starts a mock API on port 8000 for visual checks; put `500`, `no-source` or `delay` in a question to trigger states (`frontend/README.md`).
- Open owner items in the UI: official logo, Student Affairs contact, privacy retention wording (`TODO(owner)` in `App.css`, `Wordmark.tsx`, `locales.ts`, `AboutPage.tsx`, `PrivacyPage.tsx`, `mock/portalApi.ts`, `mock/session.tsx`).

## 7. Data

All knowledge comes from `data/chunks/` (71 JSON files, 1,233 chunks); the backend never reads `raw/` or `processed/` (`docker-compose.yml` sets `RAG_SOURCE_PATHS=/app/data/chunks`, `backend/Dockerfile` copies only `data/chunks`). Counts below were measured by this file's author on 2026-12-11.

| Category folder (`data/chunks/`) | Files | Chunks |
|---|---:|---:|
| `academic_calendar` | 1 | 42 |
| `academic_rules` | 3 | 42 |
| `fees` | 4 | 126 |
| `others` | 5 | 32 |
| `registration` | 6 | 195 |
| `scholarship` | 52 | 796 |
| Total | 71 | 1,233 |

- Chunk file schema: `{doc_id, metadata{title, category, department, source_url, contact, source_name, language, last_updated, verified}, chunks[{chunk_id, content, page}]}`. In the files read, every document has `verified: false` (INFERRED meaning: not yet reviewed by Student Affairs; the repo does not define the field).
- `data/raw/` and `data/processed/` also hold 71 Markdown files each. `data/pipeline/README.md` says these folders are gitignored; they are tracked in Git (section 11).
- Pipeline (`data/pipeline/README.md`): `python -m data.pipeline.triage` (plan), `normalize` (raw to Markdown; PDFs use Typhoon OCR and need `TYPHOON_OCR_API_KEY`), `chunk` (Markdown to chunk JSON, reads `data/sources.json`). Run from the repo root. Failed OCR pages are skipped silently, so check `grep -rl "OCR FAILED" data/processed/`.
- Evaluation (`data/evaluation/README.md`): per-annotator raw sets, `merged_raw/` (257 questions before dedup), `final/` (six files, use these), plus `eval.json` and `eval_311026.json`. **UNKNOWN:** whether those two top-level files are used by any script.

Index build and refresh:

1. Container start runs ingestion (section 4.5). On a first boot it embeds all chunks through the gateway in batches of 32; the health start period is 600 s.
2. A restart with unchanged sources is skipped by comparing the manifest (`CHROMA_DIR/source_manifest.json`).
3. To refresh after changing chunk files: rebuild the backend image so the new `data/chunks` is baked in, then restart (the manifest differs, so it re-indexes) or run `bash scripts/reindex.sh`. **INFERRED** from the Dockerfile `COPY` and manifest logic; the runbook does not spell this step out.
4. Reindex deletes the collection first. Retrieval is empty, then partial, until it finishes; a failure leaves a partial index (`scripts/reindex.sh` header, `DEPLOYMENT.md` section 11). It re-embeds with the current `EMBEDDING_*` values, so use the tolerant first-boot timeouts first.
5. Never edit Chroma files by hand (`CLAUDE.md`). The index can always be rebuilt from `data/chunks` (`DEPLOYMENT.md` section 11).

Backup and restore (`scripts/`, bash, run on the VM; they re-run themselves with `sudo`):

| Script | Behavior |
|---|---|
| `bash scripts/backup.sh` | Stops the backend, writes `backups/chroma-<UTC timestamp>.tar.gz` of `data/chroma`, verifies the archive, restarts the backend if it was running, keeps the newest `KEEP` archives (default 7). `BACKUP_DIR` can override the folder. |
| `sudo bash scripts/restore.sh <archive>` | Checks the archive has top-level `chroma/`, stops the backend, moves the current `data/chroma` to `data/chroma.bak.<timestamp>`, extracts, sets owner 10001:10001 and mode 750, restarts the backend if it was running. |
| `bash scripts/reindex.sh` | Calls `/admin/reindex` inside the backend container using its own `ADMIN_API_KEY`; 900 s curl limit. |

Backups hold no `.env`; keep `.env` backed up separately (`DEPLOYMENT.md` section 11). Off-VM copy policy is **TODO(owner)**.

## 8. Deployment and operations

The production runbook is `DEPLOYMENT.md`; this section only summarizes it. Do not run compose commands on the live VM outside a planned window (`docs/auth-design.md` section 7).

Environments:

| Environment | How | Source |
|---|---|---|
| Local dev | `uvicorn` on 127.0.0.1:8000 + `npm run dev` on 5173; `run.bat` starts both on Windows | `README.md`, `run.bat` |
| Local stack test | `docker compose -f docker-compose.yml -f docker-compose.local.yml up -d --build backend nginx`, site on `http://127.0.0.1:8080` | `DEPLOYMENT.md` section 5 |
| Production VM | `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build` (publishes port 80) | `DEPLOYMENT.md` section 9b |
| Legacy fallback | ngrok + Vercel (`--profile tunnel`), Render (`render.yml`) | `DEPLOYMENT.md` section 10, `docs/MIGRATION-TODO.md` |

Hostname of the VM, user accounts and who administers it are **UNKNOWN** (not in the repo).

Runbook steps (`DEPLOYMENT.md`):

1. Prerequisites: written KMUTT approval, Ubuntu 24.04 host, Docker Engine with Compose v2, Git, OpenSSL (sections 1 to 2).
2. `git clone -b main`, `cp .env.vm.example .env`, `chmod 600 .env`, fill gateway values, generate `ADMIN_API_KEY` with `openssl rand -hex 32`.
3. `mkdir -p data/chroma && sudo chown 10001:10001 data/chroma && sudo chmod 750 data/chroma`.
4. Validate config, then start. First boot waits for the backend health check (up to about 10 minutes).
5. Health gate: `/nginx-health` is 200; `/api/health` is 200 with `ingestion.status` not `error` and `files` 71; a real question returns an answer with sources.
6. After the gate, switch embedding timeouts from first-boot values (60 s, 3 retries) to steady state (8 s, 0 retries) and run `docker compose up -d`.
7. Update: `git pull`, then `docker compose up -d --build nginx` (frontend or Nginx) or `docker compose up -d --build`. After recreating the backend, `docker compose restart nginx` (Nginx resolves `backend` only at start). Env changes need `docker compose up -d`; `restart` does not re-read `.env`.
8. Rollback: `git checkout <previous-commit>`, then `docker compose up -d --build nginx`.

Health checks: backend container `curl -f http://localhost:8000/health` every 30 s; Nginx container `wget` on `/nginx-health` (`docker-compose.yml`).

Logs: `docker compose logs -f backend`, `docker compose logs nginx --tail 50`. Containers use the `json-file` driver with 10 MB x 5 files. Nginx access log format `modsa` includes `request_time`, `upstream_time`, `upstream_status` for latency diagnosis (`nginx.conf`). Look for `Indexed chunks ...`, `Startup ingestion: {...}`, `Startup ingestion failed`, and `Chat request outcome=...` in the backend log.

Known limits:

- **Timeout budget.** Worst case per chat = `EMBEDDING_TIMEOUT x (EMBEDDING_MAX_RETRIES + 1) + LLM_TIMEOUT x (LLM_MAX_RETRIES + 1)`. It must stay under the frontend's 45 s. Runbook examples: first boot 270 s (acceptable only while indexing), steady state 38 s (`DEPLOYMENT.md` section 8, `.env.vm.example`).
- **Thinking mode.** The gateway model named in the runbook is a reasoning model that can exceed 30 s on real prompts. The runbook's measured single runs (one short Thai prompt): about 8.5 s with thinking on, about 5 s off. Use `LLM_ENABLE_THINKING=false` (`DEPLOYMENT.md` section 7). A real chat took about 37 s on the VM (`docs/auth-design.md` section 2.4, VERIFIED 2026-11-22).
- **Retries.** Code defaults are 2 for LLM and embeddings; `.env.vm.example` sets LLM retries to 0.
- **Cost / quota.** Each question costs one embedding call and one LLM call. Reindex re-embeds all 1,233 chunks and uses gateway quota. No per-user quota exists; Nginx limits are the only throttle. Dollar cost is **UNKNOWN** (the gateway is a KMUTT service).
- **Memory.** Backend limit 4 GB; OOM kills show as restarting containers (`DEPLOYMENT.md` section 12).
- **Dependencies** in `backend/requirements.txt` are not pinned.
- **Single worker.** One uvicorn worker, startup ingestion is synchronous (`backend/Dockerfile`).

## 9. Branches and workflow

`main` is production and work happens on `dev` (`docs/auth-design.md` sections 2 and 7). That feature branches start from `dev` and return to it by PR is INFERRED from the merge history (`git log --merges`, PRs #1, #3, #4 and "Dev (#7..#10)").

State on 2026-12-11 (`git rev-list --count`, remote branches after `git fetch`):

| Branch | Relation | What it holds |
|---|---|---|
| `main` | Contents equal PR "Dev (#10)" (`5ed6544`) | `dev` was pushed to `main` by mistake on 2026-12-11 and undone the same day. GitHub rules reject a force-push to `main`, so the undo is a revert commit (`6fca7e2`) whose tree equals `5ed6544`. `main` now contains every `dev` commit up to `02a36ce` plus that revert, so at the time of the revert `dev` had no commit that `main` lacked (later `dev` commits are new). A plain PR from `dev` would not bring back the reverted changes: the revert has to be reverted first, then new `dev` work follows normally. Merge commits are GitHub PR merges. |
| `dev` | Holds all the 2026-12-11 work | Auth design handout (`b1d1a01`, 2026-11-23) plus 21 frontend and docs commits dated 2026-12-11 (`e6b1d1a` onward): design tokens and font, About/FAQ/Privacy pages with react-router, chat polish, accessibility, orange/slate accents, UI-only login and admin screens, this bible and its update skill, the UI bible. The visible changes are not in `main`'s contents. |
| `improve-chatbot` | 7 ahead, 21 behind `dev` (merge base `b1d1a01`) | Hybrid retrieval, relevance gate, SOURCES line, pinned documents, date context (section 4.6). All seven commits are by Thanayot Monthichachat, dated 2026-12-10. |
| `graph-rag` | 11 ahead, 26 behind `dev` (merge base `12d5b9e`) | GraphRAG pipeline in `graph/`, `backend/services/graph_service.py`, new data and evaluation files. Commits by PichamonM and Thanayot Monthichachat. Not reviewed in detail by this file's author. |
| `modsa-vm` | Mentioned in docs | Used for the Nov 2026 ngrok/Vercel work (`docs/FIXES_ROUND*_REPORT.md`). Not in the remote branch list on the day of reading. |
| `archive/*` tags | Tags | `archive/dev`, `archive/modsa-vm`, `archive/v3`, `archive/v4` and others. Never delete them (`docs/auth-design.md` section 7). |

Ownership: Git history shows authorship, not assignment. Most commits on `dev` are by PichamonM; Thanayot Monthichachat authored most of `improve-chatbot`. Who owns which area, who approves merges to `main`, and who operates the VM is **TODO(owner)**.

Workflow:

1. Branch from `dev`. Open a PR into `dev`; promote `dev` to `main` by PR. Do not force-push; do not touch `archive/*` tags.
2. Commit style: Conventional Commits, `type: imperative summary` or `type(scope): summary` (`AGENTS.md`; history: `feat(ui): ...`, `fix(chat): ...`, `docs: ...`).
3. PR text explains intent and risk, lists validation, documents config changes, and includes screenshots or API samples where relevant (`AGENTS.md`).
4. Test gates: no CI exists (no `.github/`). Gates are manual: backend unittest and the checklist in `CLAUDE.md`; frontend `npm run check` (section 13).
5. Production is `main`: the VM clones `main` (`DEPLOYMENT.md` section 4).

**UNKNOWN:** which commit the live VM is on.

## 10. Decisions log

Only decisions recorded in the repo are listed. Dates are commit or document dates where given; otherwise the date is **UNKNOWN**.

| Date | Decision | Source |
|---|---|---|
| UNKNOWN | Backend layering `api -> services -> core/pipeline`; no `utils/`, `database/`, `models/` | `CLAUDE.md` |
| UNKNOWN | Keep LangChain; no Redis or extra services until needed | `CLAUDE.md` |
| UNKNOWN | Prepared chunks are pre-chunked and not re-split | `CLAUDE.md`, `pipeline/chunking.py` |
| 2026-11 | Move production from Vercel + ngrok to one on-prem Nginx site serving the frontend and an `/api` allowlist | `docs/MIGRATION-TODO.md`, `DEPLOYMENT.md` |
| 2026-11-22 | Nginx behavior on the VM verified: routes, JSON 404s, 413, real chat with 4 sources, ~37 s chat | `docs/auth-design.md` section 2.4 (VERIFIED 2026-11-22) |
| 2026-11 | Rate limits 30/min per IP, 60/min global, 16 KiB body, return 429 | `nginx/nginx.conf`, `docs/MIGRATION-TODO.md` |
| 2026-11 | Frontend request timeout 45 s; worst-case backend budget must fit under it | `DEPLOYMENT.md` section 8 |
| 2026-11 | Use thinking-disabled mode for the gateway reasoning model (`LLM_ENABLE_THINKING`) | `DEPLOYMENT.md` section 7, `.env.vm.example` |
| 2026-11-23 | Auth (design only): login protects chat only; backend-run OAuth2 with an HttpOnly cookie; any KMUTT account may enter; provider details not yet requested | `docs/auth-design.md` section 3 |
| 2026-12-10 | Relevance threshold 0.50 (on `improve-chatbot`): safe, not precise; off-topic only | `docs/retrieval-relevance-threshold.md` (on `improve-chatbot` only) |
| 2026-12-11 | Frontend: self-hosted IBM Plex Sans Thai, CSS-variable design tokens, react-router pages | `frontend/README.md`, commits `e6b1d1a`, `b984926` |
| 2026-12-11 | Drop yellow from the UI; use orange and slate for active, source and badge accents (the token `--highlight` stays defined, unused) | commit `70312a2`, `frontend/src/index.css` |
| 2026-12-11 | Push only to `dev`; never to `main` without an explicit owner request for `main`. A mistaken push to `main` was undone with revert commit `6fca7e2` | owner instruction, git history |
| 2026-12-11 | Login, settings and admin screens are UI-only and built only with `VITE_PORTAL_MOCK=true`; no backend change and no real auth until a design is approved | commits `027aa90`, `f2f7b52`, `frontend/README.md` |

Read the full reasoning in `docs/auth-design.md` (on `dev`) and `docs/retrieval-relevance-threshold.md` (on `improve-chatbot`). They are not copied here.

## 11. Open work and risks

Status values: OPEN, BLOCKED, DESIGN ONLY, UNMERGED, STALE DOC.

### 11.1 Planned work

| Item | Status | Source |
|---|---|---|
| KMUTT OAuth2 login | DESIGN ONLY. Blocked on KMUTT provider details, TLS/proxy facts and privacy decisions. Do not implement without owner approval. | `docs/auth-design.md` sections 4 to 6 |
| Conversation memory | The API takes one question per call with no history. The branch `improve-chatbot` adds only document pinning for follow-ups, not memory. Status of a full memory feature: **UNKNOWN**. | `rag_service.py` on dev; `improve-chatbot` (the threshold doc refers to "F1 จำบทสนทนา") |
| Streaming answers | No streaming exists (single JSON response). No design or branch found. **UNKNOWN** whether planned. | `api/chat.py`, `frontend/src/services/api.ts` |
| UI rebrand | Done on `dev` for chat, About, FAQ and Privacy. Official logo and Student Affairs contact are missing. | `TODO(owner)` in `frontend/src`, `frontend/README.md` |
| Login, saved-chat history, settings, admin, feedback buttons | UI-only mock for login, settings and admin exists behind a build flag. Backend `/portal`, real sign-in, `/c/:id` saved chats and feedback buttons do NOT exist. The UI design (palette, pages, routes, build order) is in `docs/ui-bible.md`. | `frontend/src/mock/`, `AppRoutes.tsx`, `docs/auth-design.md` |
| Hybrid retrieval, relevance gate, SOURCES line | UNMERGED (on `improve-chatbot`) | section 4.6 |
| GraphRAG | UNMERGED (on `graph-rag`) | section 9 |
| Pin dependency versions | OPEN | `DEPLOYMENT.md` section 14 |
| Tune 45 s frontend timeout and 429/timeout messages | OPEN | `DEPLOYMENT.md` section 14 |
| Retire Vercel and ngrok, delete stale docs and `render.yml` | OPEN, partly done | `docs/MIGRATION-TODO.md` sections 3 to 5 |

### 11.2 Blockers and risks

| Risk | Status | Source |
|---|---|---|
| Where TLS terminates and how traffic reaches Nginx | TODO(owner) | `README.md`, `DEPLOYMENT.md` section 9 |
| `set_real_ip_from 172.28.0.0/16` may be wrong for real traffic: all users could share one rate-limit bucket, or `X-Forwarded-For` could be spoofed | TODO(owner); highest open risk | `nginx.conf`, `docs/MIGRATION-TODO.md` section 2 |
| Chat latency about 37 s versus 45 s frontend limit | OPEN | `docs/auth-design.md` section 2.4 |
| Public service on a KMUTT VM needs written approval | UNKNOWN whether obtained | `DEPLOYMENT.md` section 1 |
| `ADMIN_API_KEY` unset makes reindex return 500 (safe by default) | Documented | `api/admin.py` |
| Reindex leaves an empty or partial index while running | Known | `scripts/reindex.sh` |
| Privacy: retention of questions and logs is undecided; backend logs contain question outcome metadata, not the text | TODO(owner) | `PrivacyPage.tsx` TODO, `api/chat.py` |
| All chunk files have `verified: false` | UNKNOWN meaning and review status | `data/chunks/*` |
| No CI | OPEN | repo has no `.github/` |
| Compose publishes no port for Nginx in the base file; starting without the prod override leaves the site unreachable | Known | `docker-compose.yml`, `docs/MIGRATION-TODO.md` section 1 |

### 11.3 Conflicts and stale documentation found

Each row says what disagrees and which side the code supports.

| # | Conflict | Code supports |
|---|---|---|
| 1 | `.env.vm.example` and `.env.example` set `RETRIEVAL_MIN_RELEVANCE` (0.35, or "reserved"); the doc on `improve-chatbot` says set 0.50. On `dev` no code reads the setting. | The setting is inert on `dev`. |
| 2 | `CLAUDE.md` and `AGENTS.md` say no automated tests exist. `backend/tests/` has 6 test files and `frontend` has 11 Vitest files. | Tests exist (section 13). |
| 3 | `CLAUDE.md` says embeddings switch to Ollama when the host is `localhost:11434`. | `EMBEDDING_PROVIDER` decides (`core/embeddings.py`). |
| 4 | `docs/auth-design.md` section 2.3 says the frontend has "no router library". | `react-router-dom` is used on `dev` (`AppRoutes.tsx`). |
| 5 | `DEPLOYMENT.md` sections 7 and 12 show a 500 body `{"detail":"Request timed out."}`. | Current code returns `{"detail":"Internal server error"}`. |
| 6 | `README.md` says production is `git pull` then `docker compose up -d --build nginx` and does not mention the prod override. `DEPLOYMENT.md` 9b and `MIGRATION-TODO.md` say always use `docker-compose.prod.yml`. | Only the prod override publishes port 80 (`docker-compose.prod.yml`). |
| 7 | `docs/backend-structure.md`, `docs/development-guide.md` and `.agents/skills/modsa-backend/SKILL.md` refer to `backend_new/` and `backend_old/chunks`. | The tree has `backend/` and `data/chunks/`. |
| 8 | `backend/README.md` and `backend/.env.example` describe Render, Vercel, Hugging Face and `../datasets/chunks`. `README.md` says to use `../data/chunks`. | `data/chunks` (`docker-compose.yml`). `backend/.env.example` already uses `../data/chunks`; `.env.example` at the root still says `../datasets/chunks`. |
| 9 | `data/pipeline/README.md` says `data/raw`, `data/processed` and `chunks/` are gitignored. | They are tracked (71 files each); the root `.gitignore` has those lines commented out. |
| 10 | `scripts/test_rag.py` imports `app.config`, `app.rag`, `app.ingest`. `scripts/create_modsa_structure.py` creates `backend/app/...` folders. | No `app/` package exists; both scripts are stale. |
| 11 | `AGENTS.md` mentions `PascalCase.jsx` components and `*.test.jsx`. | Frontend uses `.tsx` and `*.test.tsx`/`*.test.ts`. |
| 12 | `docs/MIGRATION-TODO.md` says "Merge to main" is not done and cites commit `7e6792c`. | `main` includes PR #10; `7e6792c` exists but is reachable from no remote branch. Whether the migration finished: UNKNOWN. |
| 13 | `docs/architecture.md` is an empty file on `dev`. (The `graph-rag` branch has an 11-line version.) | Empty on `dev`. |
| 14 | `docs/auth-design.md` section 7 says no automated backend test suite exists. | `backend/tests/` has 6 test files (same as row 2). |

## 12. Conventions and do-not rules

Follow these without asking; items marked "approval" need the owner first (`CLAUDE.md`, `AGENTS.md`, `docs/auth-design.md`).

Coding:

- Python: four spaces, type hints, `snake_case` functions and modules, `PascalCase` classes. Settings only in `backend/config.py`. LLM and vector-store clients stay out of routes.
- Frontend: TypeScript; no hard-coded colors (use tokens in `index.css`); page copy lives in `i18n/locales.ts` in Thai and English; `npm run check` must pass.
- Keep `api/` thin. Reuse `rag_service` and `ingestion_service`; do not add parallel workflows.
- Preserve source metadata (`source`, `title`, `department`, `url`, `page`) from retrieval through the response.
- Embed and add to Chroma in batches.
- Never hand-edit Chroma files; reindex through `/admin/reindex` or `scripts/reindex.sh`.
- Do not re-split pre-chunked JSON.

Do not, without owner approval:

- Implement KMUTT OAuth2 login or any auth (needs an approved design and KMUTT provider details).
- Widen the Nginx allowlist, expose `/admin/*`, `/docs` or `/openapi.json`, or change rate limits, body limit or `set_real_ip_from` blindly.
- Change the "answer only from retrieved context" rule or the no-verified-info fallback.
- Recreate `backend_old/`, or add `utils/`, `database/`, `models/`.
- Run `docker compose up/down/build/restart` on the live VM outside a planned window.
- Force-push, touch `main` directly, or delete `archive/*` tags.

Security:

- Never commit `.env`, keys, Chroma files or logs. `.env` mode 600 on the VM. Never paste `LLM_API_KEY`, `EMBEDDING_API_KEY` or `ADMIN_API_KEY` into chat, Git, tickets or screenshots.
- Keep `ADMIN_API_KEY` set; keep `/admin/reindex` unreachable from outside.
- Keep `CORS_ORIGINS` to exact origins with no trailing slash.
- Logs must not contain tokens, cookies or question text tied to a user.
- Do not put real student data into the repo, chunks or tests.

## 13. How to run and test

Results below were produced by this file's author on Windows 11 on 2026-12-11 against `origin/dev` at `f2f7b52`, without any `.env` or secrets. No Docker run and no live gateway call was made.

Backend (from `backend/`):

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                  # edit models and keys; set RAG_SOURCE_PATHS=../data/chunks
uvicorn main:app --reload --host 127.0.0.1 --port 8000

python -c "import main"                                   # import sanity check
python -m unittest discover -s tests -p "test_*.py"       # backend tests
```

Smoke checks (need a working gateway or Ollama):

```bash
curl http://127.0.0.1:8000/health
curl -X POST http://127.0.0.1:8000/chat/ask -H "Content-Type: application/json" -d '{"question":"มีทุนการศึกษาอะไรบ้าง"}'
curl -X POST http://127.0.0.1:8000/admin/reindex -H "X-Admin-Key: <ADMIN_API_KEY>"
```

Expected (from `CLAUDE.md` testing checklist): `/health` returns `status: ok`; startup or reindex indexes the sources; a known topic returns an answer with sources; an empty question returns 422; an empty index returns the no-verified-info text with `sources: []`. I did not run these.

Frontend (from `frontend/`):

```bash
npm ci
npm run dev          # http://localhost:5173, API defaults to http://localhost:8000
npm run check        # lint, typecheck, vitest, build
```

Docker (from the repo root, with `.env` prepared from `.env.vm.example`):

```bash
docker compose -f docker-compose.yml -f docker-compose.local.yml config > /dev/null && echo CONFIG_OK
docker compose -f docker-compose.yml -f docker-compose.local.yml up -d --build backend nginx
curl -i http://127.0.0.1:8080/nginx-health
curl -i http://127.0.0.1:8080/api/health
```

Results I observed:

| Check | Result |
|---|---|
| `cd frontend && npm run check` (run in a clean copy of the tracked frontend files after `npm ci`) | Passed: lint, typecheck, 11 test files, 66 tests passed, build produced `dist/` (JS 476 kB, gzip 145 kB; no portal page chunks without the flag). |
| `cd frontend && npm ci` in the working tree | Failed again with `EPERM` (a `node_modules` file locked by another process) and left that folder incomplete. I used a clean copy for the check above; the working-tree `node_modules` must be reinstalled once the lock is gone. |
| Backend `python -m unittest discover` | Passed on 2026-12-11 at `f2f7b52`: 13 tests, OK, 7.98 s of test time. `python -c "import main"` printed OK. The first import of the LangChain stack is very slow on this machine (several minutes), so allow time. |

## 14. Glossary

Only terms found in this repo.

| Term | Meaning | Where |
|---|---|---|
| MOD-SA | The project name; also a student-affairs proposal document `ข้อเสนอโครงการ MOD-SA` | `data/chunks/others` |
| KMUTT / มจธ. | King Mongkut's University of Technology Thonburi (มหาวิทยาลัยเทคโนโลยีพระจอมเกล้าธนบุรี) | prompt, chunks |
| RAG | Retrieval-augmented generation | `CLAUDE.md` |
| Chunk | One retrievable passage of a document, with page and section | `data/chunks` |
| `_prechunked` | Flag on a loaded Document meaning "do not re-split" | `pipeline/loaders.py` |
| Manifest / fingerprint | `source_manifest.json` with SHA-256 per source file; unchanged means skip reindex | `pipeline/manifest.py` |
| No-verified-info | The fallback answer when nothing relevant is retrieved | `rag_service.py` |
| ทุนการศึกษา | Scholarship | chunks, UI |
| ทุนเพชรพระจอมเกล้า (Petchra Pra Jom Klao) | KMUTT scholarship, undergraduate, master and PhD variants | `data/chunks/scholarship` |
| กยศ. | Student Loan Fund (file `กยศ68`, "student loan fund" documents) | `data/chunks/scholarship` |
| Active Recruitment | A named KMUTT scholarship | `data/chunks/scholarship` |
| ทุนรุกขพิทยพัฒน์ | A named master's scholarship (2566) | `data/chunks/scholarship` |
| ปฏิทินการศึกษา | Academic calendar (2569 = Buddhist Era 2026) | `data/chunks/academic_calendar` |
| ระเบียบ/ข้อบังคับ | Regulations and rules (exam rules 2560, graduate-study rules) | `data/chunks/academic_rules` |
| สำนักงานทะเบียนนักศึกษา | Student Registration Office | calendar metadata |
| ค่ายืนยันสิทธิ / ค่าใช้จ่ายตลอดหลักสูตร | Confirmation fee / total program cost | `data/chunks/fees` |
| New ACIS | The registration system; guides for withdrawal and receipts | `data/chunks/registration`, `fees` |
| ถอน / Drop / ลาพักการศึกษา | Withdraw, drop, take leave of study | `data/chunks/registration` |
| บัตรนักศึกษา | Student ID card (including Digital) | `data/chunks/others` |
| MOD Link, VSF | Volunteer activity recording and submission manuals | `data/chunks/scholarship` |
| พ.ศ. / BE | Buddhist Era year (CE + 543); the prompt on `improve-chatbot` prints both | `improve-chatbot` `rag_service.py` |
| CPE AI Gateway | KMUTT-hosted OpenAI-compatible LLM and embedding service | `README.md`, `DEPLOYMENT.md` |
| bge-m3 | Embedding model named in `.env.example` and the threshold doc | `.env.example` |
| Thinking mode | Hidden reasoning in some models; set by `LLM_ENABLE_THINKING` | `core/llm.py` |
| First boot / steady state | Two embedding timeout profiles in the runbook | `.env.vm.example` |

## 15. Document index

Last verified: 2026-12-11 against `origin/dev` commit `f2f7b52b9354caf0bc2a75b312d12c356bbaa434`.

| File | What it is |
|---|---|
| `README.md` | Overview, quick start, API table, operations cheat sheet |
| `DEPLOYMENT.md` | On-prem runbook: setup, health gate, timeouts, operations, troubleshooting |
| `CLAUDE.md` | Rules for Claude Code sessions: layering, RAG rules, testing checklist |
| `AGENTS.md` | Contributor guide: structure, style, commit rules |
| `docs/auth-design.md` | KMUTT OAuth2 login design handout (design only) with VERIFIED VM facts |
| `docs/MIGRATION-TODO.md` | Checklist to finish the Vercel/ngrok to on-prem move |
| `docs/DEPLOYMENT.md` | Old ngrok + Vercel runbook; superseded by root `DEPLOYMENT.md` |
| `docs/deployment-plan-free-tier.md` | Old Render + Vercel free-tier plan; stale |
| `docs/backend-structure.md` | Older backend layout notes; refers to `backend_new/` (stale paths) |
| `docs/development-guide.md` | Older local dev guide; refers to `backend_new/` (stale paths) |
| `docs/architecture.md` | Empty file on `dev` |
| `docs/NGROK_VERCEL_IMPLEMENTATION_REPORT.md` | Nov 2026 report on the ngrok/Vercel implementation (historical) |
| `docs/NGROK_VERCEL_STATUS.md` | Nov 2026 readiness audit (historical) |
| `docs/FIXES_ROUND2_REPORT.md`, `docs/FIXES_ROUND3_REPORT.md` | Nov 2026 fix reports on branch `modsa-vm` (historical) |
| `docs/frontend-hardening-multi-agent-plan.md` | Plan for the frontend hardening work (historical) |
| `docs/validation/frontend-hardening-report.md` | Validation report for that work (historical) |
| `backend/README.md` | Backend run and env reference; Render-oriented parts are stale |
| `frontend/README.md` | Frontend notes: routes, tokens, fonts, mock API |
| `data/pipeline/README.md` | How to turn raw documents into chunk JSON |
| `data/evaluation/README.md` | Evaluation dataset layout |
| `.agents/skills/modsa-backend/SKILL.md` | Agent skill for backend work; refers to `backend_new/` (stale paths) |
| `docs/retrieval-relevance-threshold.md` | Thai explanation of the 0.50 relevance threshold. **Only on branch `improve-chatbot`.** |
| `docs/ui-bible.md` | UI design bible: brand colors, typography, pages and routes, planned `/portal` endpoints, build order. Its Vercel mentions are out of date (production is Nginx) |
| `docs/PROJECT-BIBLE.md` | This file |
| `.claude/skills/update-project-bible/SKILL.md` | Skill that refreshes this file from the repo |
