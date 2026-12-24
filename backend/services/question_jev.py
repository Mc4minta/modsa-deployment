import json
import re
from typing import Annotated, Literal

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

from prompts.jev_prompt import EVIDENCE_PROMPT, ROUTE_PROMPT, SCOPE_CHECK_PROMPT
from schemas.chat import _contains_sensitive_input


SearchQuery = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=350)]


def query_key(value: str) -> str:
    return re.sub(r"[\W_]+", "", value.casefold())


def may_have_multiple_requests(question: str) -> bool:
    """Keep borderline compound requests out of the automatic rejection path."""
    return bool(re.search(
        r"[;\n]|[?？].+\S|\b(?:and|also|plus|or)\b|และ|แล้วก็|อีกเรื่อง|รวมถึง|นอกจากนี้|หรือ",
        question,
        flags=re.IGNORECASE,
    ))


def validate_query(query: str) -> None:
    if not query_key(query) or _contains_sensitive_input(query):
        raise ValueError("Invalid search query")


class RouteDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    route: Literal["single", "split", "out"]
    queries: list[SearchQuery]

    @model_validator(mode="after")
    def check_queries(self):
        if self.route == "split":
            if len(self.queries) != 2 or len({query_key(q) for q in self.queries}) != 2:
                raise ValueError("Split requires two distinct questions")
            for query in self.queries:
                validate_query(query)
        elif self.queries:
            raise ValueError("Only split accepts queries")
        return self


class ScopeDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    reject: bool


class EvidenceDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    query: SearchQuery | None

    @model_validator(mode="after")
    def check_query(self):
        if self.query is not None:
            validate_query(self.query)
        return self


def ask_jev(client, schema, prompt: str, payload: dict):
    response = client.invoke([
        SystemMessage(content=prompt),
        HumanMessage(content=json.dumps(payload, ensure_ascii=False)),
    ])
    raw = response.content
    if not isinstance(raw, str) or response.response_metadata.get("finish_reason") == "length":
        raise ValueError("JEV did not return complete text")
    raw = raw.strip()
    fence = re.fullmatch(r"\x60{3}(?:json)?\s*(.*?)\s*\x60{3}", raw, re.DOTALL | re.IGNORECASE)
    return schema.model_validate_json(fence[1] if fence else raw)


def classify(client, question: str) -> RouteDecision:
    return ask_jev(client, RouteDecision, ROUTE_PROMPT, {"question": question})


def confirm_off_topic(client, question: str) -> bool:
    return ask_jev(client, ScopeDecision, SCOPE_CHECK_PROMPT, {"question": question}).reject


def evidence_query(client, question: str, searches: list[str], evidence: str) -> str | None:
    return ask_jev(client, EvidenceDecision, EVIDENCE_PROMPT, {
        "question": question,
        "previous_queries": searches,
        "evidence": evidence,
    }).query
