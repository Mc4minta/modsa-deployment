import re
import unicodedata
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator


MAX_QUESTION_LENGTH = 1500
MAX_PINNED_DOC_IDS = 10
MAX_DOC_ID_LENGTH = 200
# Earlier turns of the chat, sent with a follow-up. Keep these three in sync with
# frontend/src/services/api.ts; the sizes also keep the body under nginx's 32k.
MAX_HISTORY_TURNS = 3
MAX_HISTORY_QUESTION_LENGTH = 500
MAX_HISTORY_ANSWER_LENGTH = 600

DocIds = list[Annotated[str, Field(max_length=MAX_DOC_ID_LENGTH)]]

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
_PERSONAL_VALUE_PATTERNS = (
    # Bare mention is enough for an API key (unusual for this assistant either way);
    # a password only counts once an actual (ASCII) value follows it, so
    # "รหัสผ่านคืออะไร" (Thai "what is...") stays a normal question.
    r"คีย์\s*API",
    r"รหัสผ่าน(?:\s*ของ(?:ฉัน|ผม|หนู|เรา))?\s*(?:คือ|[:=])\s*[!-~]+",
    r"(?<!\w)[\w.+-]+@[\w-]+(?:\.[\w-]+)+",
    # 13-digit national ID anywhere in the text, with optional spaces/dots/dashes between digits
    r"(?<!\d)\d(?:[\s.-]*\d){12}(?![\s.-]*\d)",
    r"(?<!\d)(?:\+66[\s.-]*|0)[689](?:[\s.-]*\d){8}(?!\d)",
    # Student ID: only flagged with an explicit value marker, so a question that
    # just includes the number in passing ("ลงทะเบียนไม่ได้") stays allowed.
    r"(?:รหัสนักศึกษา|เลขประจำตัวนักศึกษา|student\s*(?:id|number))\s*(?:ของ(?:ฉัน|ผม|หนู|ดิฉัน))?\s*(?:คือ|is\b|[:=])\s*\d(?:[\s-]*\d){5,}",
    r"(?:ชื่อของฉันคือ|ชื่อจริงของฉันคือ|ผมชื่อ|หนูชื่อ|ดิฉันชื่อ|my name is\b)\s*[^\W\d_]",
)


def _contains_sensitive_input(question: str) -> bool:
    normalized = unicodedata.normalize("NFKC", question)
    normalized = "".join(char for char in normalized if unicodedata.category(char) != "Cf")
    normalized = "".join(str(unicodedata.decimal(char)) if char.isdecimal() else char for char in normalized)
    return any(
        re.search(pattern, normalized, flags=re.IGNORECASE)
        for pattern in (*_SECRET_PATTERNS, *_PERSONAL_VALUE_PATTERNS)
    )


class HistoryTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str
    answer: str
    # doc_ids that answer used.
    doc_ids: DocIds = Field(default_factory=list, max_length=MAX_PINNED_DOC_IDS)


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=MAX_QUESTION_LENGTH)
    # doc_ids the previous answer used, sent back so a follow-up such as
    # "แล้วสมัครยังไง" is searched in the same documents. Unknown ids are
    # ignored by the service, so a forged value cannot reach the prompt.
    pinned_doc_ids: DocIds = Field(default_factory=list, max_length=MAX_PINNED_DOC_IDS)
    # Previous question/answer pairs, oldest first. Used only to rewrite a
    # follow-up; the answer prompt never sees them.
    history: list[HistoryTurn] = Field(default_factory=list, max_length=MAX_HISTORY_TURNS)

    @field_validator("history")
    @classmethod
    def clean_history(cls, turns: list[HistoryTurn]) -> list[HistoryTurn]:
        # History is sent to the LLM too (rewrite call). A turn with sensitive data is dropped
        # rather than rejected, so one old message cannot break the whole chat.
        return [
            HistoryTurn(
                question=turn.question[:MAX_HISTORY_QUESTION_LENGTH],
                answer=turn.answer[:MAX_HISTORY_ANSWER_LENGTH],
                doc_ids=turn.doc_ids,
            )
            for turn in turns
            if not (
                _contains_sensitive_input(turn.question)
                or _contains_sensitive_input(turn.answer)
            )
        ]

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
