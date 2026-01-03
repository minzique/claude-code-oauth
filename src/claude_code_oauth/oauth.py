"""OAuth PKCE flow implementation for Claude authentication."""

from __future__ import annotations

import base64
import hashlib
import secrets
from urllib.parse import urlencode

import httpx

from .constants import (
    AUTHORIZE_URL_CONSOLE,
    AUTHORIZE_URL_MAX,
    CLIENT_ID,
    REDIRECT_URI,
    SCOPES,
    TOKEN_URL,
)


def generate_pkce() -> tuple[str, str]:
    """Generate PKCE verifier and challenge.

    Returns:
        Tuple of (verifier, challenge) for OAuth PKCE flow.
    """
    verifier = secrets.token_urlsafe(32)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .rstrip(b"=")
        .decode()
    )
    return verifier, challenge


def build_authorize_url(challenge: str, verifier: str, use_claude_max: bool = True) -> str:
    """Build the OAuth authorization URL.

    Args:
        challenge: PKCE code challenge.
        verifier: PKCE code verifier (used as state).
        use_claude_max: If True, use claude.ai for Claude Max users.
                       If False, use console.anthropic.com for Claude Pro.

    Returns:
        Full authorization URL for user to open in browser.
    """
    base = AUTHORIZE_URL_MAX if use_claude_max else AUTHORIZE_URL_CONSOLE
    params = {
        "code": "true",
        "client_id": CLIENT_ID,
        "response_type": "code",
        "redirect_uri": REDIRECT_URI,
        "scope": SCOPES,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "state": verifier,
    }
    return f"{base}?{urlencode(params)}"


async def exchange_code_async(code: str, verifier: str) -> dict[str, str | int]:
    """Exchange authorization code for tokens (async).

    Args:
        code: Authorization code from redirect (may include state fragment).
        verifier: PKCE code verifier used in authorization request.

    Returns:
        Token response dict with access_token, refresh_token, expires_in.

    Raises:
        httpx.HTTPStatusError: If token exchange fails.
    """
    # Handle code with state fragment (code#state format)
    parts = code.split("#")
    auth_code = parts[0]
    state = parts[1] if len(parts) > 1 else verifier

    async with httpx.AsyncClient() as client:
        response = await client.post(
            TOKEN_URL,
            json={
                "grant_type": "authorization_code",
                "client_id": CLIENT_ID,
                "code": auth_code,
                "state": state,
                "redirect_uri": REDIRECT_URI,
                "code_verifier": verifier,
            },
            headers={"Content-Type": "application/json"},
        )
        response.raise_for_status()
        return response.json()  # type: ignore[no-any-return]


def exchange_code_sync(code: str, verifier: str) -> dict[str, str | int]:
    """Exchange authorization code for tokens (sync).

    Args:
        code: Authorization code from redirect (may include state fragment).
        verifier: PKCE code verifier used in authorization request.

    Returns:
        Token response dict with access_token, refresh_token, expires_in.

    Raises:
        httpx.HTTPStatusError: If token exchange fails.
    """
    parts = code.split("#")
    auth_code = parts[0]
    state = parts[1] if len(parts) > 1 else verifier

    with httpx.Client() as client:
        response = client.post(
            TOKEN_URL,
            json={
                "grant_type": "authorization_code",
                "client_id": CLIENT_ID,
                "code": auth_code,
                "state": state,
                "redirect_uri": REDIRECT_URI,
                "code_verifier": verifier,
            },
            headers={"Content-Type": "application/json"},
        )
        response.raise_for_status()
        return response.json()  # type: ignore[no-any-return]


async def refresh_access_token_async(refresh_token: str) -> dict[str, str | int]:
    """Refresh access token using refresh token (async).

    Args:
        refresh_token: Refresh token from previous token response.

    Returns:
        Token response dict with new access_token and expires_in.

    Raises:
        httpx.HTTPStatusError: If token refresh fails.
    """
    async with httpx.AsyncClient() as client:
        response = await client.post(
            TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "client_id": CLIENT_ID,
                "refresh_token": refresh_token,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        response.raise_for_status()
        return response.json()  # type: ignore[no-any-return]


def refresh_access_token_sync(refresh_token: str) -> dict[str, str | int]:
    """Refresh access token using refresh token (sync).

    Args:
        refresh_token: Refresh token from previous token response.

    Returns:
        Token response dict with new access_token and expires_in.

    Raises:
        httpx.HTTPStatusError: If token refresh fails.
    """
    with httpx.Client() as client:
        response = client.post(
            TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "client_id": CLIENT_ID,
                "refresh_token": refresh_token,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        response.raise_for_status()
        return response.json()  # type: ignore[no-any-return]


# Aliases for convenience
exchange_code = exchange_code_async
refresh_access_token = refresh_access_token_async
