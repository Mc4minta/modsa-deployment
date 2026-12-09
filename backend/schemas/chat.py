import re
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator


MAX_QUESTION_LENGTH = 1500
MAX_PINNED_DOC_IDS = 10
MAX_DOC_ID_LENGTH = 200

_SECRET_PATTERNS = (
    r"\b(?:password|passwd|pwd)\s*[:=]\s*\S+",
    r"\b(?:api[ _-]?key|access[ _-]?token|client[ _-]?secret|secret|token)\s*[:=]\s*\S+",
    r"\b(?:sk-[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9_]{20,}|AIza[0-9A-Za-z_-]{20,}|AKIA[0-9A-Z]{16})\b",
    r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b",
    r"-----BEGIN [A-Z ]+ PRIVATE KEY-----",
    r"\bprivate[ _-]?key\s*[:=]\s*\S+",
)

# Block actual values, not topics: "ลืมรหัสผ่านทำยังไง" is a normal question,
# "รหัสผ่านคือ abc123" is not. Keep in sync with frontend/src/utils/guards.ts.
_THAI_SECRET_PATTERNS = (
    r"คีย์\s*API",
    r"รหัสผ่าน(?:\s*ของ(?:ฉัน|ผม|หนู|เรา))?\s*(?:คือ|[:=])\s*[!-~]+",
    # 13-digit national ID anywhere in the text, with optional spaces or dashes between digits
    r"(?<!\d)\d(?:[\s-]?\d){12}(?!\d)",
)


def _contains_sensitive_input(question: str) -> bool:
    return any(
        re.search(pattern, question, flags=re.IGNORECASE)
        for pattern in (*_SECRET_PATTERNS, *_THAI_SECRET_PATTERNS)
    )


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=MAX_QUESTION_LENGTH)
    # doc_ids the previous answer used, sent back so a follow-up such as
    # "แล้วสมัครยังไง" is searched in the same documents. Unknown ids are
    # ignored by the service, so a forged value cannot reach the prompt.
    pinned_doc_ids: list[Annotated[str, Field(max_length=MAX_DOC_ID_LENGTH)]] = Field(
        default_factory=list,
        max_length=MAX_PINNED_DOC_IDS,
    )

    @field_validator("question", mode="before")
    @classmethod
    def normalize_question(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip()
            if not value:
                raise ValueError("question must not be empty")
        return value

    @field_validator("question")
    @classmethod
    def reject_sensitive_input(cls, value: str) -> str:
        if _contains_sensitive_input(value):
            raise ValueError("question contains sensitive information; remove it and try again")
        return value


class AskResponse(BaseModel):
    answer: str
    sources: list[dict[str, object]]
    # doc_ids the answer actually used; empty when the model did not say.
    doc_ids: list[str] = Field(default_factory=list)
