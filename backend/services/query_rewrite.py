"""Turn a follow-up such as "แล้วสมัครยังไง" into a question that can be searched alone."""

import json
import logging
import re
import time
from dataclasses import dataclass

from langchain_core.messages import HumanMessage, SystemMessage

from core.llm import build_rewrite_llm
from prompts.rewrite_prompt import REWRITE_PROMPT, format_conversation
from schemas.chat import MAX_QUESTION_LENGTH


logger = logging.getLogger(__name__)

# Stacked or repeated Thai marks, which real Thai never has. The model sometimes
# produces them when copying names, and such a query searches badly.
_BROKEN_THAI = re.compile(
    "[\u0e48-\u0e4c]{2}"
    "|[\u0e48-\u0e4c][\u0e31\u0e34-\u0e3a\u0e47]"
    "|([\u0e31\u0e34-\u0e3a\u0e47])\\1"
)


@dataclass(frozen=True)
class Rewrite:
    query: str
    # 1-based number of the history turn the question continues; 0 = new topic.
    turn: int


def parse_rewrite(raw: str, turn_count: int) -> Rewrite | None:
    """The model's JSON reply, or None when it cannot be trusted."""

    found = re.search(r"\{.*\}", raw, flags=re.DOTALL)

    if not found:
        return None

    try:
        data = json.loads(found.group(0))
    except ValueError:
        return None

    query = data.get("query")
    turn = data.get("turn")

    if not isinstance(query, str) or type(turn) is not int:
        return None

    query = query.strip()

    if not query or len(query) > MAX_QUESTION_LENGTH or not 0 <= turn <= turn_count:
        return None

    if _BROKEN_THAI.search(query):
        return None

    return Rewrite(query, turn)


def rewrite_question(settings, question, history) -> Rewrite | None:
    """None on any failure: the caller then searches the question as typed."""

    started_at = time.perf_counter()
    result, error = None, None

    try:
        response = build_rewrite_llm(settings).invoke(
            [
                SystemMessage(content=REWRITE_PROMPT),
                HumanMessage(
                    content=f"{format_conversation(history)}\n\nLatest message: {question}"
                ),
            ]
        )
        result = parse_rewrite(response.content or "", len(history))
    except Exception as exc:
        error = type(exc).__name__

    # No question or history text in the log.
    logger.info(
        "rewrite used=%s turn=%s history=%d elapsed=%.3fs error=%s",
        result is not None,
        result.turn if result else None,
        len(history),
        time.perf_counter() - started_at,
        error,
    )

    return result
