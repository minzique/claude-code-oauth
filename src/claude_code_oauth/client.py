"""Claude API client with OAuth support."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from .auth import OAuthTokens, TokenStore, get_default_store
from .constants import (
    ANTHROPIC_API_URL,
    ANTHROPIC_BETA,
    ANTHROPIC_VERSION,
    CLAUDE_CODE_SYSTEM_PREFIX,
    DEFAULT_MODEL,
)
from .oauth import refresh_access_token_async, refresh_access_token_sync


@dataclass
class Message:
    """A message in the conversation."""

    role: str
    content: str

    def to_dict(self) -> dict[str, str]:
        """Convert to API format."""
        return {"role": self.role, "content": self.content}


@dataclass
class ClaudeResponse:
    """Response from Claude API."""

    content: str
    model: str
    usage: dict[str, int] | None = None
    stop_reason: str | None = None
    duration_ms: int = 0

    # Raw response data for advanced use cases
    raw: dict[str, Any] = field(default_factory=dict)


class ClaudeClient:
    """Claude API client with OAuth authentication.

    Supports both sync and async operations. Automatically handles token refresh.

    Example:
        # Async usage
        async with ClaudeClient() as client:
            response = await client.message("Hello!")
            print(response.content)

        # Sync usage
        with ClaudeClient() as client:
            response = client.message_sync("Hello!")
            print(response.content)
    """

    def __init__(
        self,
        token_store: TokenStore | None = None,
        model: str = DEFAULT_MODEL,
        timeout: float = 120.0,
    ):
        """Initialize Claude client.

        Args:
            token_store: Token store instance. Uses default if not provided.
            model: Default model to use for requests.
            timeout: Request timeout in seconds.
        """
        self._store = token_store or get_default_store()
        self._model = model
        self._timeout = timeout
        self._async_client: httpx.AsyncClient | None = None
        self._sync_client: httpx.Client | None = None

    @property
    def model(self) -> str:
        """Get current default model."""
        return self._model

    @model.setter
    def model(self, value: str) -> None:
        """Set default model."""
        self._model = value

    @property
    def is_authenticated(self) -> bool:
        """Check if client has valid credentials."""
        return self._store.get_status() in ("authenticated", "expired")

    def _get_tokens(self) -> OAuthTokens:
        """Get current tokens or raise error."""
        tokens = self._store.tokens
        if tokens is None:
            raise RuntimeError(
                "Not authenticated. Run 'claude-auth login' or call login() first."
            )
        return tokens

    def _build_headers(self) -> dict[str, str]:
        """Build request headers with auth."""
        tokens = self._get_tokens()
        return {
            "Authorization": f"Bearer {tokens.access_token}",
            "anthropic-version": ANTHROPIC_VERSION,
            "anthropic-beta": ANTHROPIC_BETA,
            "content-type": "application/json",
        }

    def _build_system_prompt(
        self, user_system: str | list[dict[str, str]] | None
    ) -> list[dict[str, str]]:
        """Build system prompt with required OAuth prefix.

        The Claude Code system prefix MUST be first in the system array
        for OAuth tokens to be accepted by Anthropic's API.
        """
        system_blocks: list[dict[str, str]] = []

        # OAuth requires Claude Code prefix as first system block
        system_blocks.append({"type": "text", "text": CLAUDE_CODE_SYSTEM_PREFIX})

        if user_system:
            if isinstance(user_system, str):
                system_blocks.append({"type": "text", "text": user_system})
            else:
                system_blocks.extend(user_system)

        return system_blocks

    def _build_payload(
        self,
        messages: list[Message] | list[dict[str, str]],
        model: str | None = None,
        system: str | list[dict[str, str]] | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Build API request payload."""
        # Convert Message objects to dicts
        msg_dicts = [
            m.to_dict() if isinstance(m, Message) else m
            for m in messages
        ]

        # Extract system from messages if present
        api_messages = []
        extracted_system = system
        for msg in msg_dicts:
            if msg.get("role") == "system":
                extracted_system = msg.get("content")
            else:
                api_messages.append(msg)

        payload: dict[str, Any] = {
            "model": model or self._model,
            "messages": api_messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "system": self._build_system_prompt(extracted_system),
        }
        payload.update(kwargs)
        return payload

    def _parse_response(self, data: dict[str, Any], duration_ms: int) -> ClaudeResponse:
        """Parse API response into ClaudeResponse."""
        content = ""
        for block in data.get("content", []):
            if block.get("type") == "text":
                content += block.get("text", "")

        return ClaudeResponse(
            content=content,
            model=data.get("model", self._model),
            usage=data.get("usage"),
            stop_reason=data.get("stop_reason"),
            duration_ms=duration_ms,
            raw=data,
        )

    def _handle_error(self, response: httpx.Response) -> None:
        """Handle API error response."""
        try:
            error_data = response.json()
            error_msg = error_data.get("error", {}).get("message", response.text)
        except Exception:
            error_msg = response.text
        raise RuntimeError(f"Claude API error ({response.status_code}): {error_msg}")

    # -------------------------------------------------------------------------
    # Async methods
    # -------------------------------------------------------------------------

    async def _ensure_valid_token_async(self) -> None:
        """Refresh token if expired (async)."""
        tokens = self._get_tokens()
        if tokens.is_expired():
            token_data = await refresh_access_token_async(tokens.refresh_token)
            self._store.set_tokens(
                access_token=str(token_data["access_token"]),
                refresh_token=str(token_data.get("refresh_token", tokens.refresh_token)),
                expires_in=int(token_data["expires_in"]),
            )

    async def _get_async_client(self) -> httpx.AsyncClient:
        """Get or create async HTTP client."""
        if self._async_client is None:
            self._async_client = httpx.AsyncClient(timeout=self._timeout)
        return self._async_client

    async def message(
        self,
        content: str | list[Message] | list[dict[str, str]],
        *,
        model: str | None = None,
        system: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        **kwargs: Any,
    ) -> ClaudeResponse:
        """Send a message to Claude (async).

        Args:
            content: Message content string or list of messages.
            model: Model to use (overrides default).
            system: System prompt to prepend (after OAuth prefix).
            max_tokens: Maximum tokens in response.
            temperature: Sampling temperature.
            **kwargs: Additional API parameters.

        Returns:
            ClaudeResponse with content and metadata.

        Raises:
            RuntimeError: If not authenticated or API error.
        """
        await self._ensure_valid_token_async()

        # Handle simple string input
        if isinstance(content, str):
            messages: list[dict[str, str]] = [{"role": "user", "content": content}]
        else:
            messages = [
                m.to_dict() if isinstance(m, Message) else m
                for m in content
            ]

        payload = self._build_payload(
            messages=messages,
            model=model,
            system=system,
            max_tokens=max_tokens,
            temperature=temperature,
            **kwargs,
        )

        start = time.monotonic()
        client = await self._get_async_client()
        response = await client.post(
            ANTHROPIC_API_URL,
            json=payload,
            headers=self._build_headers(),
        )

        if not response.is_success:
            self._handle_error(response)

        duration_ms = int((time.monotonic() - start) * 1000)
        return self._parse_response(response.json(), duration_ms)

    async def __aenter__(self) -> ClaudeClient:
        """Async context manager entry."""
        return self

    async def __aexit__(self, *args: Any) -> None:
        """Async context manager exit."""
        if self._async_client:
            await self._async_client.aclose()
            self._async_client = None

    # -------------------------------------------------------------------------
    # Sync methods
    # -------------------------------------------------------------------------

    def _ensure_valid_token_sync(self) -> None:
        """Refresh token if expired (sync)."""
        tokens = self._get_tokens()
        if tokens.is_expired():
            token_data = refresh_access_token_sync(tokens.refresh_token)
            self._store.set_tokens(
                access_token=str(token_data["access_token"]),
                refresh_token=str(token_data.get("refresh_token", tokens.refresh_token)),
                expires_in=int(token_data["expires_in"]),
            )

    def _get_sync_client(self) -> httpx.Client:
        """Get or create sync HTTP client."""
        if self._sync_client is None:
            self._sync_client = httpx.Client(timeout=self._timeout)
        return self._sync_client

    def message_sync(
        self,
        content: str | list[Message] | list[dict[str, str]],
        *,
        model: str | None = None,
        system: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        **kwargs: Any,
    ) -> ClaudeResponse:
        """Send a message to Claude (sync).

        Args:
            content: Message content string or list of messages.
            model: Model to use (overrides default).
            system: System prompt to prepend (after OAuth prefix).
            max_tokens: Maximum tokens in response.
            temperature: Sampling temperature.
            **kwargs: Additional API parameters.

        Returns:
            ClaudeResponse with content and metadata.

        Raises:
            RuntimeError: If not authenticated or API error.
        """
        self._ensure_valid_token_sync()

        # Handle simple string input
        if isinstance(content, str):
            messages: list[dict[str, str]] = [{"role": "user", "content": content}]
        else:
            messages = [
                m.to_dict() if isinstance(m, Message) else m
                for m in content
            ]

        payload = self._build_payload(
            messages=messages,
            model=model,
            system=system,
            max_tokens=max_tokens,
            temperature=temperature,
            **kwargs,
        )

        start = time.monotonic()
        client = self._get_sync_client()
        response = client.post(
            ANTHROPIC_API_URL,
            json=payload,
            headers=self._build_headers(),
        )

        if not response.is_success:
            self._handle_error(response)

        duration_ms = int((time.monotonic() - start) * 1000)
        return self._parse_response(response.json(), duration_ms)

    def __enter__(self) -> ClaudeClient:
        """Sync context manager entry."""
        return self

    def __exit__(self, *args: Any) -> None:
        """Sync context manager exit."""
        if self._sync_client:
            self._sync_client.close()
            self._sync_client = None

    def close(self) -> None:
        """Close all HTTP clients."""
        if self._sync_client:
            self._sync_client.close()
            self._sync_client = None

    async def aclose(self) -> None:
        """Close async HTTP client."""
        if self._async_client:
            await self._async_client.aclose()
            self._async_client = None
