from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.admin import router as admin_router
from api.auth import router as auth_router
from api.chat import router as chat_router
from api.health import router as health_router
from config import get_settings
from core.hybrid import warm_hybrid_index
from services.ingestion_service import ingest_sources


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)


class RedactAuthQuery(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        # Uvicorn access log args: client, method, path with query, version, status.
        if isinstance(record.args, tuple) and len(record.args) == 5:
            client, method, path, version, status = record.args
            record.args = (client, method, str(path).partition("?")[0], version, status)
        return True


logging.getLogger("uvicorn.access").addFilter(RedactAuthQuery())


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    try:
        app.state.ingestion = ingest_sources(settings)
        logger.info("Startup ingestion: %s", app.state.ingestion)
    except Exception:
        logger.exception("Startup ingestion failed")
        app.state.ingestion = {
            "status": "error",
            "reason": "startup ingestion failed",
        }
    try:
        warm_hybrid_index(settings)
    except Exception:
        logger.exception("Hybrid index warm-up failed")
    yield


app = FastAPI(
    title="MOD-SA RAG API",
    description="KMUTT Student Affairs RAG chatbot",
    version="0.1.0",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError):
    if request.url.path.rstrip("/") == "/chat/ask":
        # Validation errors include the submitted value and may contain PII.
        return JSONResponse(
            status_code=422,
            content={"detail": "Send a non-empty question without personal information or secrets."},
        )
    return await request_validation_exception_handler(request, exc)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.resolved_cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Admin-Key", "ngrok-skip-browser-warning"],
    max_age=7200,
)

app.include_router(chat_router)
app.include_router(auth_router)
app.include_router(health_router)
app.include_router(admin_router)
