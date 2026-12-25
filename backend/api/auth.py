import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse

from services.auth_service import LOGIN_TTL, AuthService, get_auth

router = APIRouter(prefix="/auth")
HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


def _name(auth: AuthService, purpose: str) -> str:
    prefix = "__Host-" if auth.settings.auth_origin.startswith("https://") else ""
    return f"{prefix}modsa-{purpose}"


def _cookie(request: Request, auth: AuthService, purpose: str) -> str:
    return request.cookies.get(_name(auth, purpose), "")


def _set(response: Response, auth: AuthService, purpose: str, value: str, ttl: int) -> None:
    response.set_cookie(
        _name(auth, purpose), value, max_age=ttl, path="/",
        secure=auth.settings.auth_origin.startswith("https://"), httponly=True, samesite="lax",
    )


def _matches_callback_host(request: Request, auth: AuthService) -> bool:
    # The reverse proxy preserves Host but terminates TLS upstream.
    expected = auth.settings.auth_origin.split("://", 1)[1]
    return request.headers.get("host", "").lower() == expected.lower()


def check_origin(request: Request, auth: AuthService) -> None:
    if request.headers.get("origin") != auth.settings.auth_origin:
        raise HTTPException(status_code=403, detail="Invalid origin")


async def require_user(request: Request, auth: AuthService = Depends(get_auth)) -> None:
    if not auth.settings.auth_enabled:
        return
    if _cookie(request, auth, "session") not in auth.sessions:
        raise HTTPException(status_code=401, detail="Not authenticated", headers=HEADERS)
    check_origin(request, auth)
    if request.headers.get("content-type", "").partition(";")[0].lower() != "application/json":
        raise HTTPException(status_code=415, detail="Expected JSON")


@router.get("/me")
async def me(request: Request, response: Response, auth: AuthService = Depends(get_auth)):
    response.headers.update(HEADERS)
    session = auth.sessions.get(_cookie(request, auth, "session"))
    return {
        "required": auth.settings.auth_enabled,
        "configured": auth.settings.auth_configured,
        "originMatches": _matches_callback_host(request, auth),
        "authenticated": session is not None,
        "historyScope": session.history_scope if session else None,
        "expiresIn": max(0, session.expires_at - int(time.time())) if session else None,
    }


@router.get("/login")
async def login(request: Request, auth: AuthService = Depends(get_auth)):
    if not auth.settings.auth_enabled or not auth.settings.auth_configured:
        return RedirectResponse("/login?error=unavailable", status_code=303, headers=HEADERS)
    if not _matches_callback_host(request, auth):
        return RedirectResponse("/login?error=origin", status_code=303, headers=HEADERS)
    url, handle = await auth.begin(_cookie(request, auth, "flow"))
    response = RedirectResponse(url, status_code=303, headers=HEADERS)
    _set(response, auth, "flow", handle, LOGIN_TTL)
    return response


@router.get("/callback")
async def callback(request: Request, auth: AuthService = Depends(get_auth)):
    params = request.query_params
    session_id = None
    handle = _cookie(request, auth, "flow")
    if (
        auth.settings.auth_enabled and auth.settings.auth_configured
        and _matches_callback_host(request, auth)
        and "error" not in params
        and len(params.getlist("state")) == len(params.getlist("code")) == 1
    ):
        session_id = await auth.complete(
            handle, params["state"], params["code"], _cookie(request, auth, "session")
        )
    else:
        auth.pending.pop(handle, None)
    target = "/chat" if session_id else "/login?error=failed"
    response = RedirectResponse(target, status_code=303, headers=HEADERS)
    _set(response, auth, "flow", "", 0)
    if session_id:
        _set(response, auth, "session", session_id, auth.settings.session_max_age_seconds)
    return response


@router.post("/logout")
async def logout(request: Request, auth: AuthService = Depends(get_auth)):
    check_origin(request, auth)
    auth.sessions.pop(_cookie(request, auth, "session"), None)
    auth.pending.pop(_cookie(request, auth, "flow"), None)
    response = Response(status_code=204, headers=HEADERS)
    for purpose in ("session", "flow"):
        _set(response, auth, purpose, "", 0)
    return response
