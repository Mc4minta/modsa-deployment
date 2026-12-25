"""Single-worker login state. Only random handles survive ID token validation."""
from __future__ import annotations

import logging
import secrets
import time
from dataclasses import dataclass
from functools import lru_cache

from authlib.integrations.starlette_client import OAuth
from cachetools import TTLCache

from config import Settings, get_settings

logger = logging.getLogger(__name__)
ISSUER = "https://auth.kmutt.ac.th/adfs"
LOGIN_TTL = 600


@dataclass(frozen=True)
class Session:
    history_scope: str
    expires_at: int


class AuthService:
    """All cache operations run on FastAPI's event loop, never in a worker thread."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.pending = TTLCache(maxsize=4096, ttl=LOGIN_TTL)
        self.sessions = TTLCache(maxsize=20000, ttl=settings.session_max_age_seconds)
        self.provider = OAuth().register(
            "kmutt",
            client_id=settings.oidc_client_id,
            client_secret=settings.oidc_client_secret.get_secret_value(),
            authorize_url=f"{ISSUER}/oauth2/authorize/",
            access_token_url=f"{ISSUER}/oauth2/token/",
            issuer=ISSUER,
            jwks_uri=f"{ISSUER}/discovery/keys",
            id_token_signing_alg_values_supported=["RS256"],
            client_kwargs={
                "scope": "openid",
                "code_challenge_method": "S256",
                "token_endpoint_auth_method": "client_secret_post",
                "timeout": 10,
                "follow_redirects": False,
            },
        )

    async def begin(self, previous: str) -> tuple[str, str]:
        data = await self.provider.create_authorization_url(self.settings.oidc_redirect_uri)
        handle = secrets.token_urlsafe(32)
        self.pending.pop(previous, None)
        self.pending[handle] = data
        return data["url"], handle

    async def complete(self, handle: str, state: str, code: str, previous: str) -> str | None:
        # Consume once, before the first await. The cookie and state are independent.
        flow = self.pending.pop(handle, None)
        if not flow or not code or not secrets.compare_digest(flow["state"].encode(), state.encode()):
            return None
        try:
            token = await self.provider.fetch_access_token(
                redirect_uri=self.settings.oidc_redirect_uri,
                grant_type="authorization_code",
                code=code,
                code_verifier=flow["code_verifier"],
            )
            claims = await self.provider.parse_id_token(token, nonce=flow["nonce"], leeway=15)
            if not claims or not isinstance(claims.get("sub"), str) or not claims["sub"].strip():
                return None
        except Exception as exc:
            # Provider errors may include codes, tokens or personal information.
            logger.warning("KMUTT authentication failed (%s)", type(exc).__name__)
            return None

        self.sessions.pop(previous, None)
        session_id = secrets.token_urlsafe(32)
        self.sessions[session_id] = Session(
            history_scope=secrets.token_urlsafe(16),
            expires_at=int(time.time()) + self.settings.session_max_age_seconds,
        )
        return session_id


@lru_cache
def get_auth() -> AuthService:
    return AuthService(get_settings())
