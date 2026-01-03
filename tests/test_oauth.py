import base64
import hashlib
import json

from claude_code_oauth.constants import (
    AUTHORIZE_URL_CONSOLE,
    AUTHORIZE_URL_MAX,
    CLIENT_ID,
)
from claude_code_oauth.oauth import (
    build_authorize_url,
    exchange_code_sync,
    generate_pkce,
    refresh_access_token_sync,
)


class TestGeneratePkce:
    def test_returns_verifier_and_challenge(self):
        verifier, challenge = generate_pkce()
        
        assert isinstance(verifier, str)
        assert isinstance(challenge, str)
        assert len(verifier) > 20
        assert len(challenge) > 20

    def test_challenge_is_sha256_of_verifier(self):
        verifier, challenge = generate_pkce()
        
        expected = (
            base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
            .rstrip(b"=")
            .decode()
        )
        assert challenge == expected

    def test_generates_unique_values(self):
        results = [generate_pkce() for _ in range(10)]
        verifiers = [v for v, _ in results]
        
        assert len(set(verifiers)) == 10


class TestBuildAuthorizeUrl:
    def test_uses_claude_max_url_by_default(self):
        url = build_authorize_url("challenge", "verifier")
        
        assert url.startswith(AUTHORIZE_URL_MAX)

    def test_uses_console_url_when_not_claude_max(self):
        url = build_authorize_url("challenge", "verifier", use_claude_max=False)
        
        assert url.startswith(AUTHORIZE_URL_CONSOLE)

    def test_includes_required_params(self):
        url = build_authorize_url("test_challenge", "test_verifier")
        
        assert f"client_id={CLIENT_ID}" in url
        assert "response_type=code" in url
        assert "redirect_uri=" in url
        assert "code_challenge=test_challenge" in url
        assert "code_challenge_method=S256" in url
        assert "state=test_verifier" in url


class TestExchangeCode:
    def test_handles_code_with_state_fragment(self, httpx_mock):
        httpx_mock.add_response(
            json={
                "access_token": "test_access",
                "refresh_token": "test_refresh",
                "expires_in": 3600,
            }
        )
        
        result = exchange_code_sync("auth_code#state_value", "verifier")
        
        assert result["access_token"] == "test_access"
        request = httpx_mock.get_request()
        body = json.loads(request.content)
        assert body["code"] == "auth_code"
        assert body["state"] == "state_value"

    def test_uses_verifier_as_state_when_no_fragment(self, httpx_mock):
        httpx_mock.add_response(
            json={
                "access_token": "test_access",
                "refresh_token": "test_refresh",
                "expires_in": 3600,
            }
        )
        
        exchange_code_sync("auth_code", "my_verifier")
        
        request = httpx_mock.get_request()
        body = json.loads(request.content)
        assert body["state"] == "my_verifier"


class TestRefreshAccessToken:
    def test_sends_refresh_request(self, httpx_mock):
        httpx_mock.add_response(
            json={
                "access_token": "new_access",
                "expires_in": 3600,
            }
        )
        
        result = refresh_access_token_sync("old_refresh_token")
        
        assert result["access_token"] == "new_access"
        request = httpx_mock.get_request()
        assert b"grant_type=refresh_token" in request.content
        assert b"refresh_token=old_refresh_token" in request.content
