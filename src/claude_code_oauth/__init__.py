"""Claude Code OAuth - Use your Claude Max/Pro subscription via OAuth.

This package implements the same authentication flow used by Claude Code,
allowing you to make API calls without a separate API key.

Example:
    >>> from claude_code_oauth import ClaudeClient, login, get_auth_status
    >>>
    >>> # Check auth status
    >>> status = get_auth_status()  # 'authenticated' | 'expired' | 'not_authenticated'
    >>>
    >>> # Use client (async)
    >>> async with ClaudeClient() as client:
    ...     response = await client.message("What is 2+2?")
    ...     print(response.content)
    >>>
    >>> # Use client (sync)
    >>> with ClaudeClient() as client:
    ...     response = client.message_sync("What is 2+2?")
    ...     print(response.content)
"""

from __future__ import annotations

__version__ = "0.1.0"

from .auth import (
    AuthStatus,
    OAuthTokens,
    TokenStore,
    get_auth_status,
    get_default_store,
)
from .client import ClaudeClient, ClaudeResponse, Message
from .constants import (
    ANTHROPIC_API_URL,
    ANTHROPIC_BETA,
    ANTHROPIC_VERSION,
    CLAUDE_CODE_SYSTEM_PREFIX,
    DEFAULT_MODEL,
    DEFAULT_TOKEN_PATH,
)
from .oauth import (
    build_authorize_url,
    exchange_code,
    exchange_code_async,
    exchange_code_sync,
    generate_pkce,
    refresh_access_token,
    refresh_access_token_async,
    refresh_access_token_sync,
)

__all__ = [
    # Version
    "__version__",
    # Client
    "ClaudeClient",
    "ClaudeResponse",
    "Message",
    # Auth
    "AuthStatus",
    "OAuthTokens",
    "TokenStore",
    "get_auth_status",
    "get_default_store",
    # OAuth
    "generate_pkce",
    "build_authorize_url",
    "exchange_code",
    "exchange_code_async",
    "exchange_code_sync",
    "refresh_access_token",
    "refresh_access_token_async",
    "refresh_access_token_sync",
    # Constants
    "ANTHROPIC_API_URL",
    "ANTHROPIC_BETA",
    "ANTHROPIC_VERSION",
    "CLAUDE_CODE_SYSTEM_PREFIX",
    "DEFAULT_MODEL",
    "DEFAULT_TOKEN_PATH",
]


async def login(use_claude_max: bool = True, token_path: str | None = None) -> None:
    """Interactive OAuth login flow.

    Opens browser for authentication and exchanges code for tokens.

    Args:
        use_claude_max: If True, use claude.ai (Claude Max).
                       If False, use console.anthropic.com (Claude Pro).
        token_path: Custom token storage path. Uses default if not specified.

    Raises:
        RuntimeError: If login fails.
    """
    import webbrowser

    from .auth import TokenStore

    store = TokenStore(token_path) if token_path else get_default_store()

    verifier, challenge = generate_pkce()
    auth_url = build_authorize_url(challenge, verifier, use_claude_max=use_claude_max)

    print("\nOpening browser for authentication...")
    print(f"\nIf browser doesn't open, visit: {auth_url}\n")
    webbrowser.open(auth_url)

    code = input("Paste the authorization code here: ").strip()

    token_data = await exchange_code_async(code, verifier)
    store.set_tokens(
        access_token=str(token_data["access_token"]),
        refresh_token=str(token_data["refresh_token"]),
        expires_in=int(token_data["expires_in"]),
    )

    print("\nSuccessfully authenticated!")
    print(f"Tokens stored at: {store.path}\n")


def login_sync(use_claude_max: bool = True, token_path: str | None = None) -> None:
    """Interactive OAuth login flow (sync version).

    Opens browser for authentication and exchanges code for tokens.

    Args:
        use_claude_max: If True, use claude.ai (Claude Max).
                       If False, use console.anthropic.com (Claude Pro).
        token_path: Custom token storage path. Uses default if not specified.

    Raises:
        RuntimeError: If login fails.
    """
    import webbrowser

    from .auth import TokenStore

    store = TokenStore(token_path) if token_path else get_default_store()

    verifier, challenge = generate_pkce()
    auth_url = build_authorize_url(challenge, verifier, use_claude_max=use_claude_max)

    print("\nOpening browser for authentication...")
    print(f"\nIf browser doesn't open, visit: {auth_url}\n")
    webbrowser.open(auth_url)

    code = input("Paste the authorization code here: ").strip()

    token_data = exchange_code_sync(code, verifier)
    store.set_tokens(
        access_token=str(token_data["access_token"]),
        refresh_token=str(token_data["refresh_token"]),
        expires_in=int(token_data["expires_in"]),
    )

    print("\nSuccessfully authenticated!")
    print(f"Tokens stored at: {store.path}\n")
