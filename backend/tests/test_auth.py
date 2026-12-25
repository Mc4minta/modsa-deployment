"""Exercise the actual Authlib code exchange and signature checks without contacting KMUTT."""
import base64
import hashlib
import time
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import httpx2 as httpx
from cachetools import TTLCache
from fastapi.testclient import TestClient
from joserfc import jwt
from joserfc.jwk import RSAKey

from config import Settings
from main import app
from services.auth_service import ISSUER, AuthService, get_auth


class LoginTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = RSAKey.generate_key(parameters={"kid": "test"})
        cls.other = RSAKey.generate_key(parameters={"kid": "test"})

    def setUp(self):
        settings = Settings(
            AUTH_ENABLED=True, OIDC_CLIENT_ID="test-client", OIDC_CLIENT_SECRET="dummy-secret",
            OIDC_REDIRECT_URI="https://site.example/", CHAT_API_KEY="legacy",
        )
        self.auth = AuthService(settings)
        self.auth.provider.client_kwargs["transport"] = httpx.MockTransport(self.provider)
        app.dependency_overrides[get_auth] = lambda: self.auth
        self.addCleanup(app.dependency_overrides.pop, get_auth)
        config = patch("api.chat.get_settings", return_value=settings)
        config.start()
        self.addCleanup(config.stop)
        self.client = TestClient(app, base_url=settings.auth_origin, follow_redirects=False)
        self.origin = {"Origin": settings.auth_origin}
        self.overrides = {}
        self.posts = []
        self.signer = self.key

    def provider(self, request):
        if request.method == "GET" and str(request.url) == ISSUER + "/discovery/keys":
            return httpx.Response(200, json={"keys": [self.key.as_dict(private=False)]})
        self.posts.append((str(request.url), parse_qs(request.content.decode())))
        now = int(time.time())
        claims = dict(iss=ISSUER, sub="synthetic", aud="test-client", iat=now, exp=now + 600,
                      nonce=self.params["nonce"][0])
        claims.update(self.overrides)
        signed = jwt.encode({"alg": "RS256", "kid": "test"}, claims, self.signer)
        return httpx.Response(200, json={
            "access_token": "dummy-access", "token_type": "Bearer", "id_token": signed,
        })

    def begin(self):
        response = self.client.get("/auth/login")
        self.assertEqual(response.status_code, 303)
        location = response.headers["location"]
        self.assertTrue(location.startswith(ISSUER + "/oauth2/authorize/?"))
        self.assertNotIn("dummy-secret", location)
        self.params = parse_qs(urlsplit(location).query)
        self.assertEqual(self.params["scope"], ["openid"])
        self.assertEqual(self.params["response_type"], ["code"])
        self.assertEqual(self.params["code_challenge_method"], ["S256"])
        self.assertEqual(self.params["redirect_uri"], [self.auth.settings.oidc_redirect_uri])
        return {"state": self.params["state"][0], "code": "dummy-code"}

    def ask(self, **headers):
        return self.client.post("/chat/ask", json={"question": "ทุนการศึกษา"}, headers=headers)

    def test_session_flow(self):
        callback = self.begin()
        response = self.client.get("/auth/callback", params=callback)
        self.assertEqual(response.headers["location"], "/chat")
        url, form = self.posts[0]
        self.assertEqual(url, ISSUER + "/oauth2/token/")
        self.assertEqual(form["client_secret"], ["dummy-secret"])
        self.assertEqual(form["code"], ["dummy-code"])
        self.assertEqual(form["redirect_uri"], self.params["redirect_uri"])
        digest = hashlib.sha256(form["code_verifier"][0].encode()).digest()
        challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
        self.assertEqual(challenge, self.params["code_challenge"][0])
        cookie = response.headers["set-cookie"]
        for flag in ("HttpOnly", "Secure", "SameSite=lax", "__Host-modsa-session"):
            self.assertIn(flag, cookie)
        me = self.client.get("/auth/me")
        self.assertTrue(me.json()["authenticated"])
        self.assertEqual(me.headers["cache-control"], "no-store")
        for value in ("dummy-access", "dummy-secret", "synthetic", "dummy-code"):
            self.assertNotIn(value, cookie + me.text)
        previous = self.client.cookies["__Host-modsa-session"]
        self.assertNotIn(previous, me.text)
        with patch("api.chat.answer_question", return_value={"answer": "ok", "sources": []}) as rag:
            self.assertEqual(self.ask(Origin="https://wrong.example").status_code, 403)
            self.assertEqual(self.ask(**self.origin).status_code, 200)
            rag.assert_called_once_with(self.auth.settings, "ทุนการศึกษา", [], history=[])
        self.assertEqual(self.client.post("/chat/ask", json={"question": ""}, headers=self.origin).status_code, 422)
        self.assertEqual(self.client.post("/auth/logout").status_code, 403)
        self.assertEqual(self.client.post("/auth/logout", headers=self.origin).status_code, 204)
        self.client.cookies.set("__Host-modsa-session", previous)
        self.assertEqual(self.ask(**self.origin).status_code, 401)

    def test_missing_credentials_do_not_open_chat(self):
        self.auth.settings.oidc_client_id = ""
        self.assertFalse(self.client.get("/auth/me").json()["configured"])
        self.assertEqual(self.client.get("/auth/login").headers["location"], "/login?error=unavailable")
        with patch("api.chat.answer_question") as rag:
            self.assertEqual(self.ask(**{"X-Chat-Key": "legacy"}).status_code, 401)
            rag.assert_not_called()
        self.assertEqual(self.client.get("/health").status_code, 200)

    def test_state_cookie_binding_and_one_time_use(self):
        params = self.begin()
        stranger = TestClient(app, follow_redirects=False, base_url=self.auth.settings.auth_origin)
        stranger.get("/auth/callback", params=params)
        self.client.get("/auth/callback", params={**params, "state": "wrong"})
        self.client.get("/auth/callback", params=params)
        self.assertFalse(self.posts)
        self.assertFalse(self.auth.sessions)

    def test_expired_session_and_flow_do_not_authorize(self):
        clock = [0]
        self.auth.pending = TTLCache(maxsize=4, ttl=600, timer=lambda: clock[0])
        self.auth.sessions = TTLCache(maxsize=4, ttl=28800, timer=lambda: clock[0])
        params = self.begin()
        clock[0] += 601
        self.client.get("/auth/callback", params=params)
        self.assertFalse(self.posts)
        self.client.get("/auth/callback", params=self.begin())
        self.assertTrue(self.client.get("/auth/me").json()["authenticated"])
        clock[0] += 28801
        self.assertFalse(self.client.get("/auth/me").json()["authenticated"])
        self.assertEqual(self.ask(**self.origin).status_code, 401)

    def test_provider_error_or_missing_identity_fails_closed(self):
        params = self.begin()
        response = self.client.get("/auth/callback", params={**params, "error": "access_denied"})
        self.assertEqual(response.headers["location"], "/login?error=failed")
        self.assertFalse(self.posts)
        self.auth.provider.client_kwargs["transport"] = httpx.MockTransport(
            lambda request: httpx.Response(200, json={"access_token": "access-only"})
        )
        response = self.client.get("/auth/callback", params=self.begin())
        self.assertEqual(response.headers["location"], "/login?error=failed")
        self.assertFalse(self.auth.sessions)

    def test_reject_invalid_claims_or_signer(self):
        for claims in [{"aud": "wrong"}, {"iss": "wrong"}, {"exp": 0}, {"nonce": "wrong"}, {"sub": ""}, {}]:
            with self.subTest(claims=claims):
                self.overrides = claims
                self.signer = self.key if claims else self.other
                response = self.client.get("/auth/callback", params=self.begin())
                self.assertEqual(response.headers["location"], "/login?error=failed")
                self.assertFalse(self.auth.sessions)
        self.assertEqual(len(self.posts), 6)

    def test_wrong_host_does_not_start_a_login_on_the_registered_site(self):
        local = TestClient(app, base_url="http://127.0.0.1:5173", follow_redirects=False)
        self.assertFalse(local.get("/auth/me").json()["originMatches"])
        response = local.get("/auth/login")
        self.assertEqual(response.headers["location"], "/login?error=origin")
        self.assertFalse(self.auth.pending)

    def test_reject_http_public_redirect(self):
        with self.assertRaises(ValueError):
            Settings(OIDC_REDIRECT_URI="http://modsa.project.cpe.kmutt.ac.th/")
