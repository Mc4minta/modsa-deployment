import re
import unicodedata

from pydantic import BaseModel, ConfigDict, Field, field_validator


MAX_QUESTION_LENGTH = 1500

_SECRET_PATTERNS = (
    r"\b(?:password|passwd|pwd)\s*[:=]\s*\S+",
    r"\b(?:api[ _-]?key|access[ _-]?token|client[ _-]?secret|secret|token)\s*[:=]\s*\S+",
    r"\b(?:sk-[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9_]{20,}|AIza[0-9A-Za-z_-]{20,}|AKIA[0-9A-Z]{16})\b",
    r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b",
    r"-----BEGIN [A-Z ]+ PRIVATE KEY-----",
    r"\bprivate[ _-]?key\s*[:=]\s*\S+",
)

_PERSONAL_VALUE_PATTERNS = (
    r"(?<!\w)[\w.+-]+@[\w-]+(?:\.[\w-]+)+",
    r"(?<!\d)\d(?:[\s.-]*\d){12}(?![\s.-]*\d)",
    r"(?<!\d)(?:\+66[\s.-]*|0)[689](?:[\s.-]*\d){8}(?!\d)",
    r"(?:รหัสนักศึกษา|เลขประจำตัวนักศึกษา|student\s*(?:id|number))\s*(?:ของ(?:ฉัน|ผม|หนู|ดิฉัน))?\s*(?:คือ|is\b|[:=])?\s*\d(?:[\s-]*\d){5,}",
    r"(?:ชื่อของฉันคือ|ชื่อจริงของฉันคือ|ผมชื่อ|หนูชื่อ|ดิฉันชื่อ|my name is\b)\s*[^\W\d_]",
    r"(?:รหัสผ่าน|คีย์\s*API)\s*(?:คือ|[:=])\s*\S+",
)


def _contains_sensitive_input(question: str) -> bool:
    normalized = unicodedata.normalize("NFKC", question)
    normalized = "".join(char for char in normalized if unicodedata.category(char) != "Cf")
    normalized = "".join(str(unicodedata.decimal(char)) if char.isdecimal() else char for char in normalized)
    return any(
        re.search(pattern, normalized, flags=re.IGNORECASE)
        for pattern in (*_SECRET_PATTERNS, *_PERSONAL_VALUE_PATTERNS)
    )


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=MAX_QUESTION_LENGTH)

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
