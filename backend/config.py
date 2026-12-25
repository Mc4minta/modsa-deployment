from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from dotenv import load_dotenv
from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


load_dotenv()

DEFAULT_OPENAI_COMPAT_KEY = "sk-local-placeholder"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_base_url: str = Field(default="https://api.openai.com/v1", alias="LLM_BASE_URL")
    llm_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("LLM_API_KEY", "OPENAI_API_KEY"),
    )
    llm_model: str = Field(default="gpt-4o-mini", alias="LLM_MODEL")
    llm_timeout: float = Field(default=30.0, alias="LLM_TIMEOUT")
    llm_max_retries: int = Field(default=2, alias="LLM_MAX_RETRIES")
    llm_enable_thinking: bool | None = Field(
        default=None,
        alias="LLM_ENABLE_THINKING",
    )
    llm_max_tokens: int | None = Field(
        default=None,
        gt=0,
        alias="LLM_MAX_TOKENS",
    )
    jev_enabled: bool = Field(default=False, alias="JEV_ENABLED")
    jev_max_tokens: int = Field(default=1024, ge=128, le=8192, alias="JEV_MAX_TOKENS")
    chat_api_key: str | None = Field(default=None, alias="CHAT_API_KEY")

    auth_enabled: bool = Field(default=False, alias="AUTH_ENABLED")
    oidc_client_id: str = Field(default="", alias="OIDC_CLIENT_ID")
    oidc_client_secret: SecretStr = Field(default=SecretStr(""), alias="OIDC_CLIENT_SECRET")
    oidc_redirect_uri: str = Field(
        default="https://modsa.project.cpe.kmutt.ac.th/",
        alias="OIDC_REDIRECT_URI",
    )
    session_max_age_seconds: int = Field(default=28800, ge=60, le=28800, alias="SESSION_MAX_AGE_SECONDS")

    @field_validator("oidc_redirect_uri")
    @classmethod
    def validate_redirect(cls, value: str) -> str:
        uri = urlparse(value)
        local = uri.hostname in {"localhost", "127.0.0.1"}
        if (
            not uri.hostname or uri.username or uri.password or "\\" in value
            or uri.scheme not in ({"http", "https"} if local else {"https"})
            or uri.path not in {"/api/auth/callback", "/"}
            or uri.params or uri.query or uri.fragment
        ):
            raise ValueError("Use an HTTPS callback URL (HTTP only for loopback development).")
        return value

    @property
    def auth_origin(self) -> str:
        uri = urlparse(self.oidc_redirect_uri)
        return f"{uri.scheme}://{uri.netloc}"

    @property
    def auth_configured(self) -> bool:
        return bool(self.oidc_client_id.strip() and self.oidc_client_secret.get_secret_value().strip())

    embedding_provider: Literal["ollama", "huggingface", "openai"] = Field(
        default="ollama",
        alias="EMBEDDING_PROVIDER",
    )
    embedding_base_url: str = Field(
        default="https://api.openai.com/v1",
        alias="EMBEDDING_BASE_URL",
    )
    embedding_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("EMBEDDING_API_KEY", "OPENAI_API_KEY"),
    )
    embedding_model: str = Field(
        default="text-embedding-3-small",
        alias="EMBEDDING_MODEL",
    )
    embedding_timeout: float = Field(default=30.0, alias="EMBEDDING_TIMEOUT")
    embedding_max_retries: int = Field(default=2, alias="EMBEDDING_MAX_RETRIES")

    chroma_dir: Path = Field(default=Path("chroma_db"), alias="CHROMA_DIR")
    chroma_collection: str = Field(default="modsa_kmutt", alias="CHROMA_COLLECTION")
    rag_source_paths: str = Field(default="chunks", alias="RAG_SOURCE_PATHS")
    chunk_size: int = Field(default=1000, alias="CHUNK_SIZE")
    chunk_overlap: int = Field(default=150, alias="CHUNK_OVERLAP")
    retrieval_k: int = Field(default=4, alias="RETRIEVAL_K")
    # "hybrid" = dense + BM25 (core/hybrid.py), falls back to dense if it cannot be
    # built; "dense" = Chroma similarity search only.
    retrieval_mode: Literal["dense", "hybrid"] = Field(default="hybrid", alias="RETRIEVAL_MODE")
    # Weight of the dense score in the fused score; 1 = dense only, 0 = BM25 only.
    hybrid_alpha: float = Field(default=0.7, ge=0, le=1, alias="HYBRID_ALPHA")
    # Minimum cosine similarity of the best retrieved chunk; below it the bot
    # answers "no verified information" without calling the LLM. Measured on the
    # 100-question sheet: valid questions score 0.52-0.80, off-topic 0.42-0.70,
    # so keep it low (0.50) to avoid refusing real questions. 0 disables it.
    retrieval_min_relevance: float = Field(
        default=0.50,
        ge=0,
        le=1,
        alias="RETRIEVAL_MIN_RELEVANCE",
    )

    # Use the earlier turns sent with a follow-up: one extra LLM call rewrites the
    # question so it can be searched and answered on its own. false = ignore them.
    chat_history_enabled: bool = Field(default=True, alias="CHAT_HISTORY_ENABLED")
    # Seconds the rewrite call may take (no retries); on timeout the question is used as typed.
    rewrite_timeout: float = Field(default=5.0, gt=0, alias="REWRITE_TIMEOUT")

    # Optional free text added to the prompt next to today's date, e.g.
    # "Current term: 1/2569 (Aug-Dec 2026). Next term: 2/2569." Update it each term.
    academic_term_note: str = Field(default="", alias="ACADEMIC_TERM_NOTE")

    app_host: str = Field(default="127.0.0.1", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        alias="CORS_ORIGINS",
    )
    admin_api_key: str | None = Field(default=None, alias="ADMIN_API_KEY")

    @property
    def source_paths(self) -> list[Path]:
        return [
            Path(item.strip())
            for item in self.rag_source_paths.split(",")
            if item.strip()
        ]

    @property
    def resolved_cors_origins(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def resolved_llm_api_key(self) -> str:
        return self.llm_api_key or DEFAULT_OPENAI_COMPAT_KEY

    @property
    def resolved_embedding_api_key(self) -> str:
        if self.embedding_provider == "huggingface" and not self.embedding_api_key:
            raise ValueError(
                "EMBEDDING_PROVIDER=huggingface requires EMBEDDING_API_KEY "
                "(a Hugging Face access token) — refusing to fall back to a placeholder key."
            )
        return (
            self.embedding_api_key
            or self.llm_api_key
            or DEFAULT_OPENAI_COMPAT_KEY
        )

    @property
    def resolved_embedding_base_url(self) -> str:
        if self.embedding_provider == "ollama":
            parsed = urlparse(self.embedding_base_url)
            return f"{parsed.scheme}://{parsed.hostname}:{parsed.port}"
        return self.embedding_base_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
