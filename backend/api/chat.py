import logging
import secrets
import time

from fastapi import APIRouter, Depends, Header, HTTPException

from api.auth import require_user
from schemas.chat import AskRequest, AskResponse
from config import get_settings
from services.rag_service import answer_question


router = APIRouter(prefix="/chat")
logger = logging.getLogger(__name__)


def require_chat_access(x_chat_key: str | None = Header(default=None)) -> None:
    settings = get_settings()
    if settings.auth_enabled:
        return  # require_user is mandatory in SSO mode, even with an X-Chat-Key.
    expected = settings.chat_api_key
    if expected and not secrets.compare_digest((x_chat_key or "").encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Chat access requires authorization.")


@router.post("/ask", response_model=AskResponse, dependencies=[Depends(require_user), Depends(require_chat_access)])
def ask(request: AskRequest):
    started_at = time.perf_counter()
    try:
        result = answer_question(
            get_settings(),
            request.question,
            request.pinned_doc_ids,
            history=request.history,
        )
    except Exception as exc:
        logger.info(
            "Chat request outcome=error elapsed=%.3fs exception=%s",
            time.perf_counter() - started_at,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=500,
            detail="Internal server error",
        ) from exc
    logger.info(
        "Chat request outcome=ok elapsed=%.3fs answer_length=%d source_count=%d",
        time.perf_counter() - started_at,
        len(result["answer"]),
        len(result["sources"]),
    )
    return result
