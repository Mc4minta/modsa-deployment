from langchain_openai import ChatOpenAI

from config import Settings


_llm: ChatOpenAI | None = None
_rewrite_llm: ChatOpenAI | None = None

REWRITE_MAX_TOKENS = 300


def _chat_model(
    settings: Settings,
    timeout: float,
    max_retries: int,
    max_tokens: int | None,
) -> ChatOpenAI:
    kwargs = dict(
        model=settings.llm_model,
        api_key=settings.resolved_llm_api_key,
        base_url=settings.llm_base_url,
        temperature=0,
        timeout=timeout,
        max_retries=max_retries,
    )
    if settings.llm_enable_thinking is not None:
        kwargs["extra_body"] = {
            "chat_template_kwargs": {
                "enable_thinking": settings.llm_enable_thinking,
            },
        }
    if max_tokens is not None:
        kwargs["model_kwargs"] = {"max_tokens": max_tokens}

    return ChatOpenAI(**kwargs)


def build_llm(settings: Settings) -> ChatOpenAI:
    """Process-wide singleton — avoids rebuilding the HTTP client on
    every chat request."""

    global _llm

    if _llm is None:
        _llm = _chat_model(
            settings,
            settings.llm_timeout,
            settings.llm_max_retries,
            settings.llm_max_tokens,
        )

    return _llm


def build_rewrite_llm(settings: Settings) -> ChatOpenAI:
    """Client for the short question-rewrite call: it must fail fast, because
    the question can still be searched as typed."""

    global _rewrite_llm

    if _rewrite_llm is None:
        _rewrite_llm = _chat_model(settings, settings.rewrite_timeout, 0, REWRITE_MAX_TOKENS)

    return _rewrite_llm


def build_jev(settings: Settings) -> ChatOpenAI:
    """Use the generation gateway with an independent Qwen output budget."""
    return build_llm(settings).bind(
        model="qwen3.8-27b",
        max_tokens=settings.jev_max_tokens,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
    )
