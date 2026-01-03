import json
import time

from claude_code_oauth.auth import OAuthTokens, TokenStore, get_auth_status


class TestOAuthTokens:
    def test_is_expired_returns_false_for_valid_token(self):
        tokens = OAuthTokens(
            access_token="access",
            refresh_token="refresh",
            expires_at=int(time.time()) + 3600,
        )
        
        assert tokens.is_expired() is False

    def test_is_expired_returns_true_for_expired_token(self):
        tokens = OAuthTokens(
            access_token="access",
            refresh_token="refresh",
            expires_at=int(time.time()) - 100,
        )
        
        assert tokens.is_expired() is True

    def test_is_expired_respects_buffer(self):
        tokens = OAuthTokens(
            access_token="access",
            refresh_token="refresh",
            expires_at=int(time.time()) + 30,
        )
        
        assert tokens.is_expired(buffer_seconds=60) is True
        assert tokens.is_expired(buffer_seconds=10) is False

    def test_to_dict_serializes_all_fields(self):
        tokens = OAuthTokens(
            access_token="access",
            refresh_token="refresh",
            expires_at=12345,
            token_type="Bearer",
        )
        
        result = tokens.to_dict()
        
        assert result == {
            "access_token": "access",
            "refresh_token": "refresh",
            "expires_at": 12345,
            "token_type": "Bearer",
        }

    def test_from_dict_deserializes_all_fields(self):
        data = {
            "access_token": "access",
            "refresh_token": "refresh",
            "expires_at": 12345,
            "token_type": "Bearer",
        }
        
        tokens = OAuthTokens.from_dict(data)
        
        assert tokens.access_token == "access"
        assert tokens.refresh_token == "refresh"
        assert tokens.expires_at == 12345
        assert tokens.token_type == "Bearer"


class TestTokenStore:
    def test_creates_parent_directory_on_save(self, tmp_path):
        token_path = tmp_path / "subdir" / "tokens.json"
        store = TokenStore(token_path)
        
        store.set_tokens("access", "refresh", 3600)
        
        assert token_path.exists()
        assert token_path.parent.exists()

    def test_saves_with_secure_permissions(self, tmp_path):
        token_path = tmp_path / "tokens.json"
        store = TokenStore(token_path)
        
        store.set_tokens("access", "refresh", 3600)
        
        mode = token_path.stat().st_mode & 0o777
        assert mode == 0o600

    def test_loads_existing_tokens(self, tmp_path):
        token_path = tmp_path / "tokens.json"
        token_path.write_text(json.dumps({
            "access_token": "saved_access",
            "refresh_token": "saved_refresh",
            "expires_at": int(time.time()) + 3600,
            "token_type": "Bearer",
        }))
        
        store = TokenStore(token_path)
        
        assert store.tokens is not None
        assert store.tokens.access_token == "saved_access"

    def test_returns_none_for_missing_file(self, tmp_path):
        token_path = tmp_path / "nonexistent.json"
        store = TokenStore(token_path)
        
        assert store.tokens is None

    def test_clear_removes_tokens(self, tmp_path):
        token_path = tmp_path / "tokens.json"
        store = TokenStore(token_path)
        store.set_tokens("access", "refresh", 3600)
        
        store.clear()
        
        assert store.tokens is None
        assert not token_path.exists()

    def test_get_status_authenticated(self, tmp_path):
        token_path = tmp_path / "tokens.json"
        store = TokenStore(token_path)
        store.set_tokens("access", "refresh", 3600)
        
        assert store.get_status() == "authenticated"

    def test_get_status_expired(self, tmp_path):
        token_path = tmp_path / "tokens.json"
        store = TokenStore(token_path)
        store._tokens = OAuthTokens(
            access_token="access",
            refresh_token="refresh",
            expires_at=int(time.time()) - 100,
        )
        
        assert store.get_status() == "expired"

    def test_get_status_not_authenticated(self, tmp_path):
        token_path = tmp_path / "tokens.json"
        store = TokenStore(token_path)
        
        assert store.get_status() == "not_authenticated"

    def test_get_auth_header_returns_bearer(self, tmp_path):
        token_path = tmp_path / "tokens.json"
        store = TokenStore(token_path)
        store.set_tokens("my_token", "refresh", 3600)
        
        header = store.get_auth_header()
        
        assert header == ("Authorization", "Bearer my_token")

    def test_get_auth_header_returns_none_when_no_tokens(self, tmp_path):
        token_path = tmp_path / "tokens.json"
        store = TokenStore(token_path)
        
        assert store.get_auth_header() is None


class TestGetAuthStatus:
    def test_with_custom_path(self, tmp_path):
        token_path = tmp_path / "tokens.json"
        
        status = get_auth_status(token_path)
        
        assert status == "not_authenticated"
