"""Loopback-only UI preview. Uses a separate ASGI app with synthetic SSO and chat."""
import secrets
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlencode

import httpx2 as httpx
import uvicorn
from cachetools import TTLCache
from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from joserfc import jwt
from joserfc.jwk import RSAKey
from starlette.middleware.trustedhost import TrustedHostMiddleware

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from api.auth import callback, require_user, router
from config import Settings
from services.auth_service import AuthService, ISSUER, get_auth

ORIGIN = "http://127.0.0.1:5174"
DIST = ROOT / "frontend" / "dist"


def build_preview() -> FastAPI:
    preview = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    preview.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])
    auth = AuthService(Settings(
        _env_file=None, AUTH_ENABLED=True, OIDC_CLIENT_ID="preview",
        OIDC_CLIENT_SECRET=secrets.token_urlsafe(), OIDC_REDIRECT_URI=ORIGIN + "/",
        SESSION_MAX_AGE_SECONDS=900,
    ))
    key = RSAKey.generate_key(parameters={"kid": "preview"})
    codes = TTLCache(maxsize=100, ttl=60)

    def provider(request: httpx.Request) -> httpx.Response:
        if str(request.url) == ISSUER + "/discovery/keys":
            return httpx.Response(200, json={"keys": [key.as_dict(private=False)]})
        form = parse_qs(request.content.decode())
        nonce = codes.pop(form["code"][0], None)
        if not nonce or form["redirect_uri"] != [ORIGIN + "/"]:
            return httpx.Response(400, json={"error": "invalid_grant"})
        now = int(time.time())
        identity = jwt.encode({"alg": "RS256", "kid": "preview"}, {
            "sub": "preview", "aud": "preview", "iss": ISSUER,
            "iat": now, "exp": now + 60, "nonce": nonce,
        }, key)
        return httpx.Response(200, json={
            "access_token": "preview", "id_token": identity, "token_type": "Bearer",
        })

    auth.provider.authorize_url = ORIGIN + "/simulate"
    auth.provider.client_kwargs["transport"] = httpx.MockTransport(provider)
    preview.dependency_overrides[get_auth] = lambda: auth
    preview.include_router(router, prefix="/api")

    @preview.get("/simulate")
    async def simulate(state: str, nonce: str):
        code = secrets.token_urlsafe()
        codes[code] = nonce
        return RedirectResponse("/?" + urlencode({"state": state, "code": code}), status_code=303)

    @preview.post("/api/chat/ask", dependencies=[Depends(require_user)])
    async def ask():
        return {"answer": "เข้าสู่ระบบจำลองสำเร็จ • Local preview only. ไม่มีการส่งคำถามไปยัง AI", "sources": []}

    @preview.get("/api/health")
    async def health():
        return {"status": "ok"}

    if not (DIST / "index.html").is_file():
        raise SystemExit("Build the frontend first with npm run build in frontend/.")
    markup = (DIST / "index.html").read_text(encoding="utf8").replace(
        "<body>", """<body><div style="position:fixed;bottom:0;right:0;z-index:1000;background:#172c40;
        color:white;padding:2px 10px;font:12px/1.5 sans-serif;border-radius:8px 0 0">
        Local preview · จำลอง SSO และแชท</div>"""
    )

    @preview.get("/")
    async def root(request: Request):
        if any(k in request.query_params for k in ("code", "state", "error")):
            return await callback(request, auth)
        return HTMLResponse(markup)

    @preview.get("/login")
    @preview.get("/chat")
    @preview.get("/privacy")
    @preview.get("/about")
    @preview.get("/faq")
    async def spa():
        return HTMLResponse(markup)

    preview.mount("/", StaticFiles(directory=DIST))
    return preview


if __name__ == "__main__":
    uvicorn.run(build_preview(), host="127.0.0.1", port=5174, access_log=False)
