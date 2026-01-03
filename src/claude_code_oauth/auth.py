"""Token storage and management for Claude OAuth credentials."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .constants import DEFAULT_TOKEN_PATH, TOKEN_REFRESH_BUFFER

AuthStatus = Literal["authenticated", "expired", "not_authenticated"]


@dataclass
class OAuthTokens:
    """OAuth tokens with expiry tracking."""

    access_token: str
    refresh_token: str
    expires_at: int
    token_type: str = "Bearer"

    def is_expired(self, buffer_seconds: int = TOKEN_REFRESH_BUFFER) -> bool:
        """Check if token is expired or will expire soon.

        Args:
            buffer_seconds: Seconds before expiry to consider token expired.

        Returns:
            True if token is expired or will expire within buffer.
        """
        return time.time() >= (self.expires_at - buffer_seconds)

    def to_dict(self) -> dict[str, str | int]:
        """Serialize tokens to dictionary."""
        return {
            "access_token": self.access_token,
            "refresh_token": self.refresh_token,
            "expires_at": self.expires_at,
            "token_type": self.token_type,
        }

    @classmethod
    def from_dict(cls, data: dict[str, str | int]) -> OAuthTokens:
        """Deserialize tokens from dictionary."""
        return cls(
            access_token=str(data["access_token"]),
            refresh_token=str(data["refresh_token"]),
            expires_at=int(data["expires_at"]),
            token_type=str(data.get("token_type", "Bearer")),
        )


class TokenStore:
    """Manage OAuth token storage with configurable path."""

    def __init__(self, path: str | Path | None = None):
        """Initialize token store.

        Args:
            path: Path to token storage file. Defaults to ~/.claude-code-oauth/tokens.json
        """
        if path is None:
            path = DEFAULT_TOKEN_PATH
        self._path = Path(path).expanduser()
        self._tokens: OAuthTokens | None = None
        self._load()

    @property
    def path(self) -> Path:
        """Get the token storage path."""
        return self._path

    @property
    def tokens(self) -> OAuthTokens | None:
        """Get current tokens if available."""
        return self._tokens

    def _load(self) -> None:
        """Load tokens from storage file."""
        if not self._path.exists():
            self._tokens = None
            return

        try:
            data = json.loads(self._path.read_text())
            self._tokens = OAuthTokens.from_dict(data)
        except (json.JSONDecodeError, OSError, KeyError):
            self._tokens = None

    def save(self) -> None:
        """Save tokens to storage file with secure permissions."""
        if self._tokens is None:
            if self._path.exists():
                self._path.unlink()
            return

        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(self._tokens.to_dict(), indent=2))
        self._path.chmod(0o600)

    def set_tokens(
        self,
        access_token: str,
        refresh_token: str,
        expires_in: int,
    ) -> OAuthTokens:
        """Set and save new tokens.

        Args:
            access_token: OAuth access token.
            refresh_token: OAuth refresh token.
            expires_in: Token lifetime in seconds.

        Returns:
            The created OAuthTokens object.
        """
        self._tokens = OAuthTokens(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_at=int(time.time()) + expires_in,
        )
        self.save()
        return self._tokens

    def update_access_token(self, access_token: str, expires_in: int) -> None:
        """Update access token after refresh.

        Args:
            access_token: New access token.
            expires_in: Token lifetime in seconds.
        """
        if self._tokens is None:
            raise ValueError("No tokens to update")

        self._tokens = OAuthTokens(
            access_token=access_token,
            refresh_token=self._tokens.refresh_token,
            expires_at=int(time.time()) + expires_in,
            token_type=self._tokens.token_type,
        )
        self.save()

    def clear(self) -> None:
        """Clear stored tokens."""
        self._tokens = None
        self.save()

    def get_status(self) -> AuthStatus:
        """Get current authentication status.

        Returns:
            'authenticated': Valid tokens available
            'expired': Tokens exist but are expired (refresh needed)
            'not_authenticated': No tokens stored
        """
        if self._tokens is None:
            return "not_authenticated"
        if self._tokens.is_expired(buffer_seconds=0):
            # Check if refresh token exists for potential refresh
            if self._tokens.refresh_token:
                return "expired"
            return "not_authenticated"
        return "authenticated"

    def get_auth_header(self) -> tuple[str, str] | None:
        """Get authorization header for API requests.

        Returns:
            Tuple of (header_name, header_value) or None if not authenticated.
        """
        if self._tokens is None:
            return None
        return ("Authorization", f"Bearer {self._tokens.access_token}")


# Default global token store instance
_default_store: TokenStore | None = None


def get_default_store() -> TokenStore:
    """Get or create the default global token store."""
    global _default_store
    if _default_store is None:
        _default_store = TokenStore()
    return _default_store


def get_auth_status(path: str | Path | None = None) -> AuthStatus:
    """Get authentication status.

    Args:
        path: Optional custom token storage path.

    Returns:
        'authenticated', 'expired', or 'not_authenticated'
    """
    if path is None:
        return get_default_store().get_status()
    return TokenStore(path).get_status()
