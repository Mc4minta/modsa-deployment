# MOD-SA Project Bible

This is the single reference for the MOD-SA project: what it is, how it is built, how it runs, and what is still open. It describes `dev` at commit `7d90966` (read on 2026-12-17).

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
| POST | `/chat/ask` | `api/chat.py` | Optionally gated by header `X-Chat-Key` equal to `CHAT_API_KEY` (constant-time compare, `require_chat_access`); only enforced if `CHAT_API_KEY` is set (unset by default, so no gate). Validates `AskRequest`, calls `answer_question(settings, question, pinned_doc_ids, history=history)`, returns `AskResponse`. Any exception becomes HTTP 500 `{"detail":"Internal server error"}`; details go to the log only. A `RequestValidationError` on this route (empty/too-long/sensitive question, bad field) returns a fixed 422 body instead of FastAPI's default, so the submitted question is never echoed back (`main.py` `handle_validation_error`). Logs outcome, elapsed time, answer length and source count. |
| POST | `/admin/reindex` | `api/admin.py` | Requires header `X-Admin-Key` equal to `ADMIN_API_KEY` (constant-time compare). 500 if `ADMIN_API_KEY` is unset, 401 if wrong or missing. Runs `ingest_sources(force=True)` and stores the result in app state. |

FastAPI also serves `/docs`, `/redoc`, `/openapi.json` inside the container (default FastAPI behavior, `backend/main.py` sets none of them off). Nginx blocks them (section 5).

### 4.3 Schemas (`backend/schemas/chat.py`)

- `AskRequest`: `question` (string, trimmed, 1 to 1500 characters, required). `pinned_doc_ids` (optional, up to 10 strings, each at most 200 characters): doc_ids the previous answer used, so a follow-up is searched in the same documents; unknown ids are dropped server-side (`known_pinned_doc_ids`). `history` (optional, up to 3 `HistoryTurn` — `question`, `answer`, `doc_ids`): earlier turns, used only to rewrite a follow-up into a standalone query; the answer prompt itself never sees them. Extra fields are rejected (`extra="forbid"`). Blank question after trimming is rejected.
- Sensitive-input rejection (`_contains_sensitive_input`, applied to `question` and to every `history` turn, which are dropped rather than rejecting the whole request): the text is Unicode-normalized first (NFKC, invisible format characters stripped, full-width digits folded to ASCII), then checked against: password/token/API-key patterns, `sk-`/`ghp_`/`AIza`/`AKIA` keys, JWTs, private-key blocks; a bare mention of `คีย์ API` (flagged even with no value); a Thai password **value** (`รหัสผ่าน...คือ/:= <ascii value>` — a bare "รหัสผ่านคืออะไร" is allowed); an email address; a 13-digit run (national ID shape, any of space/dot/dash as separators); a Thai mobile number (`0`/`+66` + `6`/`8`/`9` + 8 digits); a student-ID **value** (`รหัสนักศึกษา...คือ/:= <digits>` — a bare mention without a value marker is allowed); and a handful of "my name is .../ผมชื่อ..." phrasings.
- `AskResponse`: `answer` (string), `sources` (list of objects), `doc_ids` (list of strings — the doc_ids the answer actually used, `[]` when the model did not say; the client pins these for the next turn).
- A source object holds `source` and optionally `title`, `department`, `url`, `page` (1-indexed) (`services/rag_service.py` `source_summary`).
- The frontend repeats a narrower version of the same checks in `frontend/src/utils/guards.ts` — it still has only the bare-API-key, Thai-password-value and 13-digit-ID patterns, not the email/phone/student-ID/name patterns added above, even though its comment says to keep the two in sync (section 11.3).

### 4.4 Configuration (names only; `backend/config.py`, loaded from `.env` by `pydantic-settings`)

| Group | Variables |
|---|---|
| LLM | `LLM_BASE_URL`, `LLM_API_KEY` (alias `OPENAI_API_KEY`), `LLM_MODEL`, `LLM_TIMEOUT` (default 30), `LLM_MAX_RETRIES` (default 2), `LLM_ENABLE_THINKING` (unset by default), `LLM_MAX_TOKENS` (unset by default) |
| Embeddings | `EMBEDDING_PROVIDER` (`ollama` default, `huggingface`, `openai`), `EMBEDDING_BASE_URL`, `EMBEDDING_API_KEY`, `EMBEDDING_MODEL`, `EMBEDDING_TIMEOUT` (default 30), `EMBEDDING_MAX_RETRIES` (default 2) |
| Storage and ingest | `CHROMA_DIR` (default `chroma_db`), `CHROMA_COLLECTION` (default `modsa_kmutt`), `RAG_SOURCE_PATHS` (comma-separated; code default `chunks`), `CHUNK_SIZE` (1000), `CHUNK_OVERLAP` (150), `RETRIEVAL_K` (4) |
| Retrieval | `RETRIEVAL_MODE` (`hybrid` default = dense + BM25 via `core/hybrid.py`, falls back to dense if the index cannot be built; or `dense`), `HYBRID_ALPHA` (0.7, weight of the dense score in the fused score), `RETRIEVAL_MIN_RELEVANCE` (default 0.50; now **active** — below it, "no verified info" without calling the LLM; 0 disables it). No longer reserved/inert (closes section 11.3's former row 1). |
| Chat history | `CHAT_HISTORY_ENABLED` (default true; one extra LLM call rewrites a follow-up to stand alone), `REWRITE_TIMEOUT` (default 5s; on timeout the question is used as typed), `ACADEMIC_TERM_NOTE` (optional free text added next to today's date in the prompt) |
| JEV routing (optional) | `JEV_ENABLED` (default false — off), `JEV_MAX_TOKENS` (default 1024, 128-8192) — gate and output budget for the Qwen pre-retrieval router (section 4.6). **Not documented in any `.env.example`** (section 11). |
| Server | `APP_HOST`, `APP_PORT`, `CORS_ORIGINS`, `ADMIN_API_KEY`, `CHAT_API_KEY` (optional; gates `/chat/ask` behind header `X-Chat-Key` when set — not documented in any `.env.example`, section 11) |
| Data pipeline only | `TYPHOON_OCR_API_KEY` (`.env.example`; used by `data/pipeline`) |
| Legacy tunnel | `NGROK_AUTHTOKEN`, `NGROK_DOMAIN` (`.env.vm.example`, `docker-compose.yml`) |

Notes:

- The Ollama embedding provider normalizes the base URL to scheme, host and port (`Settings.resolved_embedding_base_url`). CLAUDE.md says embeddings switch to Ollama when the host is `localhost:11434`; the code instead switches on `EMBEDDING_PROVIDER` (conflict, section 11).
- `EMBEDDING_PROVIDER=huggingface` without `EMBEDDING_API_KEY` raises an error. Only the `openai` provider uses `EMBEDDING_TIMEOUT` and `EMBEDDING_MAX_RETRIES` (`.env.vm.example` comment, `core/embeddings.py`).
- Compose overrides three values for the container: `CHROMA_DIR=/app/chroma_db`, `RAG_SOURCE_PATHS=/app/data/chunks`, `APP_HOST=0.0.0.0` (`docker-compose.yml`).
- Env files: `.env.example` (local dev, backend), `.env.vm.example` (VM; copy to `.env`, `chmod 600`), `backend/.env.example` (backend-only copy, still describes Render/Hugging Face). None of the three list `JEV_ENABLED`, `JEV_MAX_TOKENS` or `CHAT_API_KEY`; `CLAUDE.md`'s config summary also omits them (section 11).

### 4.5 RAG flow on `dev`

Indexing (`services/ingestion_service.py`, `pipeline/*`), at startup and on `/admin/reindex`: unchanged from before (steps 1-8 below).

1. `main.py` lifespan calls `ingest_sources(settings)`. A failure is logged and recorded as `{"status":"error",...}`; the app still starts. It then calls `warm_hybrid_index(settings)` (new, `core/hybrid.py`) to build the BM25 index from the just-loaded Chroma collection; a warm-up failure is logged and does not stop startup.
2. `discover_source_files` walks `RAG_SOURCE_PATHS` for `.pdf`, `.txt`, `.md`, `.json` (sorted).
3. `build_manifest` hashes each file (SHA-256, size, mtime) and compares with `source_manifest.json` in `CHROMA_DIR`. If equal and the collection is not empty, return `{"status":"skipped","reason":"source files unchanged","files":N}`. If equal but the collection is empty, rebuild.
4. `reset_collection` deletes the Chroma collection and drops the cached store (now also drops the cached hybrid index and known-doc-id cache, `core/vectorstore.py`).
5. `load_documents`: JSON files use `load_json_documents` (schema `{doc_id, metadata, chunks[]}`); each chunk becomes a Document flagged `_prechunked`. Chunk `page` is stored 0-indexed (pipeline pages are 1-indexed). PDF and text files are loaded with LangChain loaders.
6. `split_documents`: pre-chunked documents are kept as they are. Others are split with `RecursiveCharacterTextSplitter` (`CHUNK_SIZE`, `CHUNK_OVERLAP`).
7. Chunks are embedded and added to Chroma in batches of 32. The manifest is saved only after success.
8. Result: `{"status":"indexed","files","documents","chunks","skipped"}`. Other statuses: `skipped`, `empty`, `error`.

Question answering (`services/rag_service.answer_question`), on `dev` — this absorbed everything that used to be "only on `improve-chatbot`" (former section 4.6) plus the new JEV routing (section 4.6 below):

1. A greeting-only question ("hi"/"hello"/"hey"/"สวัสดี"...) short-circuits to a fixed greeting reply with no retrieval and no LLM call.
2. If `history` was sent and `CHAT_HISTORY_ENABLED` is true, `plan_retrieval` calls `services/query_rewrite.rewrite_question` (one short LLM call, `REWRITE_TIMEOUT`, no retries) to turn a follow-up into a standalone search query, and to pick which turn's `doc_ids` to pin. A rewrite that is not longer than the original question, or that fails/times out, is discarded and the original question and the client's own pins are used instead. The answer LLM itself is never shown the history; it gets the original question, plus (if rewritten) the expanded query as "the same question written out in full".
3. `known_pinned_doc_ids` drops any pinned id not present in the collection (defends against a forged value).
4. Retrieval: if `JEV_ENABLED` is true, `retrieve_with_jev` runs (section 4.6); otherwise `retrieve_documents` runs directly.
5. `retrieve_documents`: hybrid (dense + BM25, `core/hybrid.py`) when the index built at startup is available, else Chroma dense `similarity_search_with_score` only. With pinned ids, half the slots are searched only inside those documents, the rest outside. Gating is `RETRIEVAL_MIN_RELEVANCE` against the single best chunk's cosine similarity (`1 - squared_l2/2`, valid only for unit-length embeddings); below it, retrieval returns `[]` even if the index was not empty.
6. `retrieve_with_jev` returning `None` (confirmed out-of-scope) answers with a fixed "I can help with KMUTT student affairs" reply and no LLM call for the answer itself (the router call itself did call the LLM). An empty list from either retrieval path answers with the Thai/English "no verified info" fallback (chosen by whether the question contains Thai characters), `sources: []`, `doc_ids: []`, and the answer LLM is not called.
7. `format_context` numbers each chunk as `[n] title (, page p)` plus text. `escape_retrieved_context` HTML-escapes it (`prompts/rag_prompt.py`) so document markup cannot close the `<retrieved_context>` tag. The system prompt also gets today's date (CE and Buddhist Era, UTC+7) and the optional `ACADEMIC_TERM_NOTE`.
8. LLM client: `ChatOpenAI`, `temperature=0`, process-wide singleton, timeout and retries from config. `LLM_ENABLE_THINKING` sends `extra_body.chat_template_kwargs.enable_thinking`. `LLM_MAX_TOKENS` is now passed via `model_kwargs={"max_tokens": ...}` rather than as a top-level kwarg (`core/llm.py` `_chat_model`). A second singleton, `build_rewrite_llm`, serves the history-rewrite call with its own timeout/budget.
9. The raw model content is passed through `clean_answer_preamble` (strips stock phrasing such as "Based on the retrieved information...") and then `split_sources_line`, which removes a trailing `SOURCES: 1,3` / `SOURCES: none` line and returns which 1-based passage numbers the model says it cited. Missing/unusable line: every retrieved source is shown as before and nothing is pinned for the next turn. Empty model content after cleaning: log a warning with `finish_reason` and return the fallback text.
10. `sources`/`doc_ids` are built only from the cited passages when citation parsing succeeded (`source_summary`, deduplicated by (source, page), keeping `title`, `department`, `url` from `source_url`, `page`); otherwise from every retrieved chunk with `doc_ids: []`.

Prompt (`prompts/rag_prompt.py`): the original eight sections (grounding, tone by situation, empathy without false reassurance, clarity, actionable guidance, response construction, source use, final standard) plus new guidance: answer in the question's main language regardless of evidence language; never mention "the retrieved information/context" or how the answer was produced; for an unknown fact say "I can't confirm that detail" / "ตอนนี้ยังยืนยันรายละเอียดนี้ไม่ได้"; for a clearly unrelated question, briefly restate scope.

### 4.6 JEV routing (optional, `services/question_jev.py`, `prompts/jev_prompt.py`, `core/llm.build_jev`)

Off by default (`JEV_ENABLED=false`). Merged via PR #12 ("feat: add optional JEV routing to chat") on top of PR #11's history/hybrid/citation pipeline above; the two were combined by hand during the merge since PR #12 was branched before PR #11 landed (section 9).

A separate `ChatOpenAI` client bound to model `"qwen3.8-27b"` with its own `JEV_MAX_TOKENS` budget and thinking disabled (`build_jev`) does, before the normal retrieval step:

1. **Classify** (`classify`): one LLM call returns `route` = `single` (default/ambiguous), `split` (exactly two independent in-scope questions, each returned as its own search string), or `out` (clearly unrelated to KMUTT student affairs).
2. **`out`**: unless the question could plausibly hold multiple requests (`may_have_multiple_requests` — a cheap regex check for "and"/"และ"/semicolons/etc.), a second **confirm** call (`confirm_off_topic`) double-checks the rejection before returning `None` (no retrieval, fixed scope reply). If not confirmed, falls through to a normal single-query retrieval.
3. **`split`**: both search strings are retrieved separately (through the same pinned/hybrid `retrieve_documents`) and interleaved by `merge_documents` (round-robin, deduplicated by source/page/content) so neither subquestion crowds out the other.
4. **Evidence follow-up** (`evidence_query`): after the initial retrieval, one more LLM call reviews up to 24,000 characters of the formatted context against the question(s) and may return one additional targeted search query (not a repeat of a prior one), which is retrieved and merged in too.
5. Every sub-search carries `pinned_doc_ids` through, so split/follow-up searches get the same pin-based filtering as a plain retrieval (**INFERRED design choice made during the merge** — PR #12 as submitted had no concept of pinned docs, since it predated PR #11).
6. Any exception at any stage (logged as `JEV fallback stage=... exception=...`, class name only — never the question or passage text) falls back to the plain single-query `retrieve_documents` result, or to a fresh call if no result was captured yet.

Response-shaping additions that ship with this PR but run **regardless of `JEV_ENABLED`**: `clean_answer_preamble` (step 4.5.9), the greeting short-circuit (step 4.5.1), the optional `X-Chat-Key` gate on `/chat/ask` (section 4.2), and the custom validation-error handler in `main.py` that no longer echoes the submitted question on a 422.

Validation note from the PR body (`gh pr view 12`): "the implementation was previously exercised through FastAPI with CPE Gateway using synthetic data. Tests were not rerun for this PR" — there is still no automated test coverage for `question_jev.py`, `retrieve_with_jev`, or the `X-Chat-Key` gate (section 11).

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
{
  "question": "string, 1-1500 chars",
  "pinned_doc_ids": ["optional, up to 10, each <=200 chars"],
  "history": [{"question": "...", "answer": "...", "doc_ids": ["..."]}]
}
```

`pinned_doc_ids` and `history` are both optional (up to 3 history turns). Success 200:

```json
{"answer": "string", "sources": [{"source": "string", "title": "string?", "department": "string?", "url": "string?", "page": 1}], "doc_ids": ["string"]}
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
| 401 | `{"detail":"Chat access requires authorization."}` | Missing/wrong `X-Chat-Key`, only if `CHAT_API_KEY` is set (unset by default) | `api/chat.py` `require_chat_access` |
| 413 | `{"detail":"Request body too large"}` | Body over 32 KiB (`client_max_body_size 32k`, raised from 16 KiB to fit up to 3 history turns of Thai text) | `nginx.conf` |
| 422 | `{"detail":"Send a non-empty question without personal information or secrets."}` (fixed body; `schemas/chat.py`'s real validation error message is never echoed back) | Empty/too long/sensitive question, unknown field, on `/chat/ask` specifically | `main.py` `handle_validation_error`, `schemas/chat.py` |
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
| Body | 32 KiB (raised from 16 KiB to fit history turns) | `nginx.conf` |
| Nginx proxy timeouts | 10 s connect, 150 s send/read | `nginx.conf` |
| Frontend request timeout | 45 s (health check 10 s) | `frontend/src/services/api.ts` |
| Question length | 1500 characters | `schemas/chat.py`, `frontend/src/utils/guards.ts` |

Client IP for limits comes from `X-Forwarded-For`, trusted only from `172.28.0.0/16` (`set_real_ip_from`). Whether that range is correct for real traffic is **TODO(owner)** (`nginx.conf` comment, `DEPLOYMENT.md` section 9).

### 5.7 CORS

The backend allows origins from `CORS_ORIGINS`, methods GET and POST, headers `Content-Type`, `X-Admin-Key`, `ngrok-skip-browser-warning`, no credentials, preflight cache 7200 s (`backend/main.py`, `tests/test_cors.py`). Same-origin use through Nginx needs no CORS. `X-Chat-Key` (the new optional `CHAT_API_KEY` gate, section 4.2) is **not** in `allow_headers`: a cross-origin browser caller could not set it without a CORS change. **INFERRED** not a problem today (`CHAT_API_KEY` is unset by default and described in the PR as "server-to-server" access), but a gap if it is ever turned on for a browser client (section 11).

## 6. Frontend

The frontend is a Vite single-page app in TypeScript that keeps chat state in a reducer-based hook and persists completed chats to `localStorage` (`frontend/src/hooks/useChatController.ts`, `frontend/src/utils/storage.ts`).

Stack (`frontend/package.json`): React 19, TypeScript 7, Vite 8, `react-router-dom` 7, `react-markdown` with `remark-gfm` and `rehype-sanitize`, `@fontsource/ibm-plex-sans-thai`. Tests: Vitest 4 with Testing Library and jsdom. Lint: Oxlint.

Folder map (`frontend/src/`):

| Path | Role |
|---|---|
| `main.tsx` | Providers: ErrorBoundary > ThemeProvider > LanguageProvider > BrowserRouter > `AppRoutes` |
| `AppRoutes.tsx` | Routes `/` (chat), `/about`, `/faq`, `/privacy`; any other path redirects to `/`. |
| `App.tsx`, `App.css`, `index.css` | Chat shell; design tokens are CSS variables in `index.css` (light, and dark under `[data-theme="dark"]`) |
| `components/` | `ChatPanel`, `InputArea` (includes browser speech input), `MessageBubble`, `Sidebar`, `SourcesPanel`, `SourcesSidePanel`, `StarterQuestions`, `LanguageSwitcher`, `ThemeToggle`, `Wordmark`, `ErrorBoundary` |
| `pages/` | `AboutPage`, `FaqPage`, `PrivacyPage`, `StaticPage` |
| `hooks/useChatController.ts` | Reducer and request lifecycle; also builds the `history` (up to `MAX_HISTORY_TURNS`) and `pinned_doc_ids` sent with the next question |
| `services/api.ts` | `askQuestion` (now takes optional `pinnedDocIds`/`history`, and returns `docIds` alongside `answer`/`sources`), `checkHealth`, `ApiError` codes, response normalization |
| `utils/guards.ts` | Client-side question validation; a narrower copy of the backend's sensitive-input rules (section 11.3) |
| `utils/storage.ts` | Bounded, versioned `localStorage` persistence |
| `i18n/` | `LanguageContext.tsx`, `locales.ts` (Thai and English strings, including page copy) |
| `theme/ThemeContext.tsx` | Light/dark theme |
| `types.ts` | `Message` (now carries optional `docIds`), `HistoryTurn`, `AskQuestionResponse` (now carries `docIds`) |
| `test/`, `*.test.tsx` | Tests |

**Removed since the last bible (commit `278c1cd`, 2026-12-14, "strip dev down to chat-only, drop mock portal screens"):** the entire UI-only mock portal — `pages/LoginPage.tsx`, `SettingsPage.tsx`, `AdminShell.tsx`, `AdminPage.tsx`, `AdminDocumentsPage.tsx`; `components/AccountMenu.tsx`, `MockBanner.tsx`, `RequireRole.tsx`; the whole `mock/` folder (`flag.ts`, `session.tsx`, `portalApi.ts`); the `VITE_PORTAL_MOCK` build flag and its `ImportMetaEnv` declaration; the `/login`, `/settings`, `/admin`, `/admin/documents` routes. **This corrects the previous bible, which (as of its last refresh) still described these as existing behind a build flag** — they are gone from `dev` entirely, not just gated. The design for these screens still exists as a plan in `docs/ui-bible.md`, but there is no code for it on `dev` (section 11.1).

State flow:

1. The user submits text. `guards.validateQuestion` checks empty, too long (1500) and sensitive input before any request.
2. The reducer (`START_REQUEST`, `REQUEST_SUCCEEDED`, `REQUEST_FAILED`, `CANCEL_REQUEST`, `NEW_CHAT`, `SELECT_CHAT`, `DELETE_CHAT`, `CLEAR_ALL`, `STORAGE_ERROR`) tracks chats and messages. Requests carry IDs, are cancellable and reject late results (`docs/validation/frontend-hardening-report.md`).
3. `askQuestion` posts to `${API_URL}/chat/ask` with a 45 s timeout, sending `pinnedDocIds` (from the previous answer's `docIds`) and up to `MAX_HISTORY_TURNS` (3) prior turns when available. Errors map to `UNKNOWN`, `VALIDATION` (400, 422), `AUTH` (401, 403), `RATE_LIMIT` (429), `HTTP`, `SERVER` (5xx), `TIMEOUT`, `ABORT`, `NETWORK`, `MALFORMED`. Answers over 100,000 characters and more than 100 sources are rejected or truncated.
4. Sources are normalized and URLs must be `http:` or `https:`. `docIds` from the response are normalized the same way as pinned ids (length/count capped) and stored on the message for the next turn's pin.
5. Storage key `modsa-chats`, version 1. Limits: 50 chats, 100 messages per chat, 20,000 characters per message, 500,000 characters total. Only completed messages are saved; drafts stay in memory. Corruption and quota errors are recovered.
6. Language is stored under `modsa-lang`, theme under `modsa-theme` (falls back to `prefers-color-scheme`); the theme is applied as `data-theme` on `<html>`.

Build and environment:

- `VITE_API_URL` is the API base (`frontend/.env.example`: `http://localhost:8000`). Production build uses `/api` (`nginx/Dockerfile` build arg). This is now the only env var `vite-env.d.ts` declares.
- Commands: `npm run dev`, `npm run lint`, `npm run typecheck`, `npm run test:run`, `npm run build`, `npm run check` (all four in order).
- `node scripts/mock-browser-api.mjs` starts a mock API on port 8000 for visual checks; put `500`, `no-source` or `delay` in a question to trigger states (`frontend/README.md`).
- Open owner items in the UI: official logo, Student Affairs contact, privacy retention wording (`TODO(owner)` in `App.css`, `Wordmark.tsx`, `locales.ts`, `AboutPage.tsx`, `PrivacyPage.tsx`).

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
- **History rewrite and JEV routing add LLM calls.** A follow-up with history adds one rewrite call (`REWRITE_TIMEOUT`, default 5 s, 0 retries). If `JEV_ENABLED=true`, a request can add 2-4 more LLM calls (classify, optional scope-confirm, optional evidence follow-up) before the answer call; the PR that added it names "incorrect out-of-scope classification or extra latency for simple questions" as its main risk (`services/question_jev.py`, PR #12 body). None of this is in the timeout-budget formula above; `JEV_ENABLED` defaults to false, so it does not affect today's production budget.

## 9. Branches and workflow

`main` is production and work happens on `dev` (`docs/auth-design.md` sections 2 and 7). That feature branches start from `dev` and return to it by PR is INFERRED from the merge history (`git log --merges`, PRs #1, #3, #4 and "Dev (#7..#10)").

State on 2026-12-17 (`git rev-list --count`, remote branches after `git fetch`):

| Branch | Relation | What it holds |
|---|---|---|
| `main` | 5 commits behind `dev`, 0 ahead (`f01cfbf`) | On 2026-12-14 `dev` was promoted to `main` by a normal PR merge ("Merge dev into main: ship chat-only UI", `f01cfbf`), which brought in the chat-only UI strip (`278c1cd`, see section 6) and resolved the earlier 2026-12-11 mistaken-push/revert episode (previously the main entry in this table; the revert commit `6fca7e2` is still in history but no longer the end of the story). `main` does not yet have the JEV routing / history / hybrid-retrieval work merged on 2026-12-17 (`ae39d57` through `7d90966`, 5 commits). |
| `dev` | 5 ahead of `main` | Adds, since the promotion: optional JEV (Qwen) pre-retrieval routing (PR #12, `ae39d57`/`03f2d2d`/`5414f15`/`7d90966`) combined with follow-up/history rewriting, hybrid retrieval, relevance gate, citation parsing and pinned documents (PR #11, `8423c3b`) — sections 4.5-4.6. PR #12 was branched before PR #11 landed, so merging it required hand-resolving conflicts in `core/llm.py`, `schemas/chat.py` and `services/rag_service.py` (merge commits `5414f15`, fix `03f2d2d`); both the merge and the fix were done by an agent session, reviewed against the existing test suite before merging. |
| `improve-chatbot` | 8 ahead, 31 behind `dev` (merge base `b1d1a01`) | **Now stale.** Its hybrid retrieval, relevance gate, `SOURCES:` line, pinned documents, date context and sensitive-input rule were independently reimplemented and merged into `dev` as part of PR #11 (section 4.5). `git diff origin/dev..origin/improve-chatbot` is now pure deletions in every backend file it touches (the branch's own frontend is also well behind `dev`'s current UI) — there is nothing left on it that `dev` does not already have in some form. Commits are by Thanayot Monthichachat, dated 2026-12-10. Recommend the owner close or delete this branch (section 11). |
| `graph-rag` | 11 ahead, 36 behind `dev` (merge base `12d5b9e`) | GraphRAG pipeline in `graph/`, `backend/services/graph_service.py`, new data and evaluation files. Commits by PichamonM and Thanayot Monthichachat. Not reviewed in detail by this file's author; not re-checked this pass (section 11.1, unchanged). |
| `codex/jev-routing` | Merged into `dev` via PR #12 (2026-12-17) | The source branch for PR #12 above. Safe to delete once the owner confirms `dev` has what they want (GitHub does not auto-delete after a REST-API merge). |
| `modsa-vm` | Mentioned in docs | Used for the Nov 2026 ngrok/Vercel work (`docs/FIXES_ROUND*_REPORT.md`). Not in the remote branch list on the day of reading. |
| `archive/*` tags | Tags | `archive/dev`, `archive/modsa-vm`, `archive/v3`, `archive/v4` and others. Never delete them (`docs/auth-design.md` section 7). |

Ownership: Git history shows authorship, not assignment. Most commits on `dev` are by PichamonM; Thanayot Monthichachat authored most of `improve-chatbot`; PR #12 ("feat: add optional JEV routing to chat") is by ItsTongKung, PR #11 by Thanayot Monthichachat. Who owns which area, who approves merges to `main`, and who operates the VM is **TODO(owner)**.

Workflow:

1. Branch from `dev`. Open a PR into `dev`; promote `dev` to `main` by PR. Do not force-push; do not touch `archive/*` tags.
2. Commit style: Conventional Commits, `type: imperative summary` or `type(scope): summary` (`AGENTS.md`; history: `feat(ui): ...`, `fix(chat): ...`, `docs: ...`).
3. PR text explains intent and risk, lists validation, documents config changes, and includes screenshots or API samples where relevant (`AGENTS.md`).
4. Test gates: no CI exists (no `.github/`). Gates are manual: backend unittest and the checklist in `CLAUDE.md`; frontend `npm run check` (section 13).
5. Production is `main`: the VM clones `main` (`DEPLOYMENT.md` section 4). `main` is 5 commits behind `dev` as of this refresh, so the JEV/history/hybrid work is not live until the next `dev` -> `main` promotion.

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
| 2026-12-10 | Relevance threshold 0.50: safe, not precise; off-topic only. Originally decided on `improve-chatbot`; now active on `dev` as of PR #11 (2026-12-17) | `docs/retrieval-relevance-threshold.md` |
| 2026-12-11 | Frontend: self-hosted IBM Plex Sans Thai, CSS-variable design tokens, react-router pages | `frontend/README.md`, commits `e6b1d1a`, `b984926` |
| 2026-12-11 | Drop yellow from the UI; use orange and slate for active, source and badge accents (the token `--highlight` stays defined, unused) | commit `70312a2`, `frontend/src/index.css` |
| 2026-12-11 | Push only to `dev`; never to `main` without an explicit owner request for `main`. A mistaken push to `main` was undone with revert commit `6fca7e2` | owner instruction, git history |
| 2026-12-11 | Login, settings and admin screens are UI-only and built only with `VITE_PORTAL_MOCK=true`; no backend change and no real auth until a design is approved | commits `027aa90`, `f2f7b52`, `frontend/README.md` (superseded, see next row) |
| 2026-12-14 | Remove the UI-only mock login/settings/admin screens from `dev` entirely (not just gate them); promote `dev` to `main` so `main` ships the chat-only UI | commits `278c1cd`, `f01cfbf` |
| 2026-12-17 | Merge hybrid (dense + BM25) retrieval, relevance gate (0.50, now active), `SOURCES:` citation parsing, pinned documents, history-aware follow-up rewriting and date context into `dev` (PR #11), superseding the equivalent work on `improve-chatbot` | commit `8423c3b` |
| 2026-12-17 | Merge optional JEV (Qwen) pre-retrieval routing into `dev` (PR #12), off by default via `JEV_ENABLED`; also adds an optional `CHAT_API_KEY` gate on `/chat/ask`, a stock-phrasing cleanup pass on every answer, and a fixed (non-echoing) 422 body for that route | commits `ae39d57`, `8423c3b` (base), `5414f15`, `03f2d2d`, `7d90966` |
| 2026-12-17 | Raise Nginx `client_max_body_size` from 16 KiB to 32 KiB to fit a question plus up to 3 history turns | `nginx/nginx.conf` |

Read the full reasoning in `docs/auth-design.md` (on `dev`) and `docs/retrieval-relevance-threshold.md` (now also on `dev`, originally written against `improve-chatbot`). They are not copied here.

## 11. Open work and risks

Status values: OPEN, BLOCKED, DESIGN ONLY, UNMERGED, STALE DOC.

### 11.1 Planned work

| Item | Status | Source |
|---|---|---|
| KMUTT OAuth2 login | DESIGN ONLY. Blocked on KMUTT provider details, TLS/proxy facts and privacy decisions. Do not implement without owner approval. | `docs/auth-design.md` sections 4 to 6 |
| Conversation memory | MERGED (PR #11, 2026-12-17): per-request history (up to 3 turns) rewrites a follow-up into a standalone query and carries forward doc-id pins; the answer prompt itself never sees the history text. This is a sliding window per request, not a stored/server-side session memory. Status of a full server-side memory feature: still **UNKNOWN**. | `rag_service.plan_retrieval`, `services/query_rewrite.py` (section 4.5) |
| Streaming answers | No streaming exists (single JSON response). No design or branch found. **UNKNOWN** whether planned. | `api/chat.py`, `frontend/src/services/api.ts` |
| UI rebrand | Done on `dev` for chat, About, FAQ and Privacy. Official logo and Student Affairs contact are missing. | `TODO(owner)` in `frontend/src`, `frontend/README.md` |
| Login, saved-chat history, settings, admin, feedback buttons | **Status changed.** The UI-only mock (login, settings, admin) was removed from `dev` entirely on 2026-12-14 (section 6), not merely gated — there is no code for it anywhere on `dev` now. Backend `/portal`, real sign-in, `/c/:id` saved chats and feedback buttons still do NOT exist. The UI design (palette, pages, routes, build order) remains a plan in `docs/ui-bible.md`, now with no matching code to point to. | `AppRoutes.tsx`, `docs/ui-bible.md`, `docs/auth-design.md` |
| Hybrid retrieval, relevance gate, SOURCES line, pinned documents, history rewrite | **MERGED** into `dev` via PR #11 (2026-12-17), see section 4.5. | section 4.5 |
| JEV (Qwen) pre-retrieval routing | **MERGED** into `dev` via PR #12 (2026-12-17), off by default (`JEV_ENABLED=false`). The PR's own validation note says it was tested against synthetic data pre-merge and tests were not rerun for the PR itself; there is still no automated test for `question_jev.py` or `retrieve_with_jev`. Evaluate before turning it on in production. | section 4.6 |
| `improve-chatbot` branch | Now **STALE** — every backend change on it is superseded by `dev` (section 9). Recommend the owner close or delete it. | section 9 |
| GraphRAG | UNMERGED (on `graph-rag`) | section 9 |
| Document `JEV_ENABLED`, `JEV_MAX_TOKENS`, `CHAT_API_KEY` | OPEN — present in `backend/config.py` but in none of `.env.example`, `.env.vm.example`, `backend/.env.example`, or `CLAUDE.md`'s config summary. | section 4.4 |
| Sync `frontend/src/utils/guards.ts` with the backend's expanded sensitive-input patterns | OPEN — see section 11.3 new row | `schemas/chat.py`, `utils/guards.ts` |
| Test coverage for `CHAT_API_KEY` / `require_chat_access` and for JEV routing | OPEN — no test file exercises either | `backend/tests/` |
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
| `CHAT_API_KEY` gate's header (`X-Chat-Key`) is not in the CORS `allow_headers` list | OPEN; harmless while `CHAT_API_KEY` is unset (default) and the feature is described as server-to-server | `main.py`, `api/chat.py` |
| JEV routing (`JEV_ENABLED=true`) adds 2-4 LLM calls per request before the answer call, on top of the existing history-rewrite call; none of this is reflected in the documented timeout-budget formula | OPEN if the flag is ever turned on; today it defaults to off | section 4.6, section 8 |

### 11.3 Conflicts and stale documentation found

Each row says what disagrees and which side the code supports.

| # | Conflict | Code supports |
|---|---|---|
| 1 | **CLOSED (2026-12-17).** Previously: env examples disagreed with `improve-chatbot`'s doc on `RETRIEVAL_MIN_RELEVANCE`, and `dev` read no such setting. Now `dev` reads it (PR #11), default 0.50, and all three env examples and `.env.vm.example` agree on 0.50. | No longer a conflict. |
| 2 | `CLAUDE.md` and `AGENTS.md` say no automated tests exist. `backend/tests/` has 10 test files (92 tests) and `frontend` has 10 Vitest files (82 tests). | Tests exist (section 13). |
| 3 | `CLAUDE.md` says embeddings switch to Ollama when the host is `localhost:11434`. | `EMBEDDING_PROVIDER` decides (`core/embeddings.py`). |
| 4 | `docs/auth-design.md` section 2.3 says the frontend has "no router library". | `react-router-dom` is used on `dev` (`AppRoutes.tsx`). |
| 5 | `DEPLOYMENT.md` sections 7 and 12 show a 500 body `{"detail":"Request timed out."}`. | Current code returns `{"detail":"Internal server error"}`. |
| 6 | `README.md` says production is `git pull` then `docker compose up -d --build nginx` and does not mention the prod override. `DEPLOYMENT.md` 9b and `MIGRATION-TODO.md` say always use `docker-compose.prod.yml`. | Only the prod override publishes port 80 (`docker-compose.prod.yml`). |
| 7 | `docs/backend-structure.md`, `docs/development-guide.md` and `.agents/skills/modsa-backend/SKILL.md` refer to `backend_new/` and `backend_old/chunks`. | The tree has `backend/` and `data/chunks/`. |
| 8 | `backend/README.md` and `backend/.env.example` describe Render, Vercel, Hugging Face and `../datasets/chunks`. `README.md` says to use `../data/chunks`. | `data/chunks` (`docker-compose.yml`). `backend/.env.example` already uses `../data/chunks`; `.env.example` at the root still says `../datasets/chunks`. |
| 9 | `data/pipeline/README.md` says `data/raw`, `data/processed` and `chunks/` are gitignored. | They are tracked (71 files each); the root `.gitignore` has those lines commented out. |
| 10 | `scripts/test_rag.py` imports `app.config`, `app.rag`, `app.ingest`. `scripts/create_modsa_structure.py` creates `backend/app/...` folders. | No `app/` package exists; both scripts are stale. |
| 11 | `AGENTS.md` mentions `PascalCase.jsx` components and `*.test.jsx`. | Frontend uses `.tsx` and `*.test.tsx`/`*.test.ts`. |
| 12 | `docs/MIGRATION-TODO.md` says "Merge to main" is not done and cites commit `7e6792c`. | `main` now includes everything through the chat-only UI promotion (`f01cfbf`, 2026-12-14), well past PR #10; `7e6792c` could not be re-verified this pass (not reachable via a normal branch fetch, same as previously reported). Whether the migration finished: UNKNOWN. |
| 13 | `docs/architecture.md` is an empty file on `dev`. (The `graph-rag` branch has an 11-line version.) | Empty on `dev`. |
| 14 | `docs/auth-design.md` section 7 says no automated backend test suite exists. | `backend/tests/` has 10 test files, 92 tests (same as row 2). |
| 15 | `frontend/src/utils/guards.ts`'s own comment says "Keep in sync with `backend/schemas/chat.py`", and the two matched when PR #11 landed. PR #12's merge (2026-12-17) then widened the backend's `_PERSONAL_VALUE_PATTERNS` with email, phone, student-ID-with-value and name patterns, but nobody touched `guards.ts`. | The backend is stricter: a question containing only an email, phone number, or a student ID with an explicit value now passes the frontend guard and gets a 422 from the backend instead of being caught client-side. Not a security gap (the backend still rejects it), but a UX one (a confusing round trip) and a broken "keep in sync" invariant. |
| 16 | This bible's own previous edition (last verified `f2f7b52`, 2026-12-11) said in section 11.1 that the UI-only login/settings/admin mock "exists behind a build flag" — true at the time, but commit `278c1cd` (2026-12-14) removed it from `dev` entirely before this refresh caught up. | Current `dev` has no such code (section 6). Mentioned here as an example of why section 9/6 need re-reading, not just re-dating, on every refresh. |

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

Results below were produced by this file's author on Linux on 2026-12-17 against `origin/dev` at `7d90966`, without any `.env` or secrets. No Docker run and no live gateway call was made.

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
| `cd frontend && npm ci && npm run check` (working tree, fresh `.venv`-equivalent `node_modules`) | Passed outright this time (no `EPERM` lock): lint clean (5 `only-export-components` warnings, not errors), typecheck clean, 10 test files / 82 tests passed, build produced `dist/` (JS 470.52 kB, gzip 144.18 kB; no portal/mock page chunks — that code no longer exists at all, section 6). |
| Backend, in a clean venv (`python -m venv`, `pip install -r requirements.txt`) | `python -c "import main"` succeeded. `python -m unittest discover -s tests -p "test_*.py"` at `7d90966`: 10 test files, **92 tests, OK**, 1.086 s of test time (about 4.65 s wall including the LangChain import). |

A merge-verification run earlier the same session (before this refresh, while resolving PR #12's conflicts) also exercised the same backend suite against the merged code and caught two real regressions in the merged sensitive-input patterns before they reached `dev` — see the decisions log and section 11.3 row 15 for what is still outstanding.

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
| พ.ศ. / BE | Buddhist Era year (CE + 543); the prompt prints both (`build_date_context`) | `services/rag_service.py` |
| CPE AI Gateway | KMUTT-hosted OpenAI-compatible LLM and embedding service | `README.md`, `DEPLOYMENT.md` |
| bge-m3 | Embedding model named in `.env.example` and the threshold doc | `.env.example` |
| Thinking mode | Hidden reasoning in some models; set by `LLM_ENABLE_THINKING` | `core/llm.py` |
| First boot / steady state | Two embedding timeout profiles in the runbook | `.env.vm.example` |

## 15. Document index

Last verified: 2026-12-17 against `origin/dev` commit `7d909666cd094cce8ecc4a044fb253ba2665b26f`.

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
| `docs/retrieval-relevance-threshold.md` | Thai explanation of the 0.50 relevance threshold. Now also on `dev` (merged via PR #11, 2026-12-17); originally written against `improve-chatbot`. |
| `docs/ui-bible.md` | UI design bible: brand colors, typography, pages and routes, planned `/portal` endpoints, build order. Its Vercel mentions are out of date (production is Nginx) |
| `docs/PROJECT-BIBLE.md` | This file |
| `.claude/skills/update-project-bible/SKILL.md` | Skill that refreshes this file from the repo |
