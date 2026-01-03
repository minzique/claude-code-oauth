import json
import time

import pytest

from claude_code_oauth.auth import OAuthTokens, TokenStore
from claude_code_oauth.client import ClaudeClient, Message
from claude_code_oauth.constants import ANTHROPIC_API_URL, CLAUDE_CODE_SYSTEM_PREFIX


@pytest.fixture
def token_store(tmp_path):
    store = TokenStore(tmp_path / "tokens.json")
    store.set_tokens("test_access", "test_refresh", 3600)
    return store


@pytest.fixture
def expired_token_store(tmp_path):
    store = TokenStore(tmp_path / "tokens.json")
    store._tokens = OAuthTokens(
        access_token="old_access",
        refresh_token="test_refresh",
        expires_at=int(time.time()) - 100,
    )
    store.save()
    return store


class TestMessage:
    def test_to_dict(self):
        msg = Message(role="user", content="Hello")
        
        assert msg.to_dict() == {"role": "user", "content": "Hello"}


class TestClaudeClient:
    def test_is_authenticated_true_with_valid_tokens(self, token_store):
        client = ClaudeClient(token_store=token_store)
        
        assert client.is_authenticated is True

    def test_is_authenticated_false_without_tokens(self, tmp_path):
        store = TokenStore(tmp_path / "empty.json")
        client = ClaudeClient(token_store=store)
        
        assert client.is_authenticated is False

    def test_raises_when_not_authenticated(self, tmp_path):
        store = TokenStore(tmp_path / "empty.json")
        client = ClaudeClient(token_store=store)
        
        with pytest.raises(RuntimeError, match="Not authenticated"):
            client.message_sync("Hello")

    def test_message_sync_sends_request(self, token_store, httpx_mock):
        httpx_mock.add_response(
            json={
                "content": [{"type": "text", "text": "Hello back!"}],
                "model": "claude-sonnet-4-20250514",
                "usage": {"input_tokens": 10, "output_tokens": 5},
                "stop_reason": "end_turn",
            }
        )
        client = ClaudeClient(token_store=token_store)
        
        response = client.message_sync("Hello")
        
        assert response.content == "Hello back!"
        assert response.model == "claude-sonnet-4-20250514"
        
        request = httpx_mock.get_request()
        assert request.url == ANTHROPIC_API_URL
        assert request.headers["Authorization"] == "Bearer test_access"

    def test_includes_system_prefix(self, token_store, httpx_mock):
        httpx_mock.add_response(
            json={
                "content": [{"type": "text", "text": "Response"}],
                "model": "claude-sonnet-4-20250514",
            }
        )
        client = ClaudeClient(token_store=token_store)
        
        client.message_sync("Hello")
        
        request = httpx_mock.get_request()
        body = json.loads(request.content)
        system = body["system"]
        assert system[0]["type"] == "text"
        assert system[0]["text"] == CLAUDE_CODE_SYSTEM_PREFIX

    def test_appends_user_system_after_prefix(self, token_store, httpx_mock):
        httpx_mock.add_response(
            json={
                "content": [{"type": "text", "text": "Response"}],
                "model": "claude-sonnet-4-20250514",
            }
        )
        client = ClaudeClient(token_store=token_store)
        
        client.message_sync("Hello", system="Be helpful")
        
        request = httpx_mock.get_request()
        body = json.loads(request.content)
        system = body["system"]
        assert len(system) == 2
        assert system[0]["text"] == CLAUDE_CODE_SYSTEM_PREFIX
        assert system[1]["text"] == "Be helpful"

    def test_handles_list_of_messages(self, token_store, httpx_mock):
        httpx_mock.add_response(
            json={
                "content": [{"type": "text", "text": "Response"}],
                "model": "claude-sonnet-4-20250514",
            }
        )
        client = ClaudeClient(token_store=token_store)
        
        messages = [
            {"role": "user", "content": "First"},
            {"role": "assistant", "content": "Reply"},
            {"role": "user", "content": "Second"},
        ]
        client.message_sync(messages)
        
        request = httpx_mock.get_request()
        body = json.loads(request.content)
        assert len(body["messages"]) == 3

    def test_handles_message_objects(self, token_store, httpx_mock):
        httpx_mock.add_response(
            json={
                "content": [{"type": "text", "text": "Response"}],
                "model": "claude-sonnet-4-20250514",
            }
        )
        client = ClaudeClient(token_store=token_store)
        
        messages = [
            Message(role="user", content="Hello"),
        ]
        client.message_sync(messages)
        
        request = httpx_mock.get_request()
        body = json.loads(request.content)
        assert body["messages"][0]["content"] == "Hello"

    def test_refreshes_expired_token(self, expired_token_store, httpx_mock):
        httpx_mock.add_response(
            url="https://console.anthropic.com/v1/oauth/token",
            json={
                "access_token": "new_access",
                "expires_in": 3600,
            }
        )
        httpx_mock.add_response(
            url=ANTHROPIC_API_URL,
            json={
                "content": [{"type": "text", "text": "Response"}],
                "model": "claude-sonnet-4-20250514",
            }
        )
        client = ClaudeClient(token_store=expired_token_store)
        
        response = client.message_sync("Hello")
        
        assert response.content == "Response"
        requests = httpx_mock.get_requests()
        assert len(requests) == 2

    def test_context_manager_closes_client(self, token_store, httpx_mock):
        httpx_mock.add_response(
            json={
                "content": [{"type": "text", "text": "Response"}],
                "model": "claude-sonnet-4-20250514",
            }
        )
        
        with ClaudeClient(token_store=token_store) as client:
            client.message_sync("Hello")
            assert client._sync_client is not None
        
        assert client._sync_client is None


class TestClaudeClientAsync:
    @pytest.mark.asyncio
    async def test_message_async(self, token_store, httpx_mock):
        httpx_mock.add_response(
            json={
                "content": [{"type": "text", "text": "Async response"}],
                "model": "claude-sonnet-4-20250514",
            }
        )
        
        async with ClaudeClient(token_store=token_store) as client:
            response = await client.message("Hello async")
        
        assert response.content == "Async response"

    @pytest.mark.asyncio
    async def test_async_context_manager(self, token_store, httpx_mock):
        httpx_mock.add_response(
            json={
                "content": [{"type": "text", "text": "Response"}],
                "model": "claude-sonnet-4-20250514",
            }
        )
        
        async with ClaudeClient(token_store=token_store) as client:
            await client.message("Hello")
            assert client._async_client is not None
        
        assert client._async_client is None
