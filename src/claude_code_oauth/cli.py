"""CLI for Claude OAuth authentication."""

from __future__ import annotations

import sys
import webbrowser

import click

from .auth import TokenStore
from .oauth import (
    build_authorize_url,
    exchange_code_sync,
    generate_pkce,
)


@click.group()
@click.version_option()
def main() -> None:
    """Claude Code OAuth - Authenticate with your Claude Max/Pro subscription."""


@main.command()
@click.option(
    "--pro",
    is_flag=True,
    help="Use Claude Pro (console.anthropic.com) instead of Claude Max (claude.ai)",
)
@click.option(
    "--no-browser",
    is_flag=True,
    help="Don't open browser automatically, just print the URL",
)
@click.option(
    "--path",
    type=click.Path(),
    default=None,
    help="Custom token storage path",
)
def login(pro: bool, no_browser: bool, path: str | None) -> None:
    """Authenticate with Claude using OAuth.

    Opens a browser for you to log in with your Claude Max/Pro account.
    After authorization, paste the code shown on the callback page.
    """
    store = TokenStore(path) if path else TokenStore()

    # Check if already authenticated
    status = store.get_status()
    if status == "authenticated":
        click.echo("Already authenticated. Use 'claude-auth logout' to clear credentials.")
        click.echo(f"Token stored at: {store.path}")
        return

    # Generate PKCE challenge
    verifier, challenge = generate_pkce()
    auth_url = build_authorize_url(challenge, verifier, use_claude_max=not pro)

    click.echo()
    click.echo("=" * 60)
    click.echo("Claude OAuth Login")
    click.echo("=" * 60)
    click.echo()

    if no_browser:
        click.echo("Open this URL in your browser:")
    else:
        click.echo("Opening browser for authentication...")
        webbrowser.open(auth_url)
        click.echo()
        click.echo("If the browser didn't open, visit this URL:")

    click.echo()
    click.echo(auth_url)
    click.echo()
    click.echo("=" * 60)
    click.echo()
    click.echo("After authorizing, you'll be redirected to a page showing a code.")
    click.echo("Copy the entire code (including any # and text after it).")
    click.echo()

    code = click.prompt("Paste the authorization code here")

    try:
        token_data = exchange_code_sync(code.strip(), verifier)

        store.set_tokens(
            access_token=str(token_data["access_token"]),
            refresh_token=str(token_data["refresh_token"]),
            expires_in=int(token_data["expires_in"]),
        )

        click.echo()
        click.secho("Successfully authenticated!", fg="green", bold=True)
        click.echo(f"Tokens stored at: {store.path}")
        click.echo()
        click.echo("You can now use the ClaudeClient in your Python code:")
        click.echo()
        click.echo("  from claude_code_oauth import ClaudeClient")
        click.echo()
        click.echo("  async with ClaudeClient() as client:")
        click.echo('      response = await client.message("Hello!")')
        click.echo("      print(response.content)")
        click.echo()

    except Exception as e:
        click.secho(f"Authentication failed: {e}", fg="red", err=True)
        sys.exit(1)


@main.command()
@click.option(
    "--path",
    type=click.Path(),
    default=None,
    help="Custom token storage path",
)
def status(path: str | None) -> None:
    """Check authentication status."""
    store = TokenStore(path) if path else TokenStore()
    auth_status = store.get_status()

    click.echo()
    click.echo(f"Token path: {store.path}")
    click.echo()

    if auth_status == "authenticated":
        tokens = store.tokens
        click.secho("Status: Authenticated", fg="green", bold=True)
        if tokens:
            import time
            remaining = tokens.expires_at - int(time.time())
            if remaining > 3600:
                click.echo(f"Token expires in: {remaining // 3600} hours")
            elif remaining > 60:
                click.echo(f"Token expires in: {remaining // 60} minutes")
            else:
                click.echo(f"Token expires in: {remaining} seconds")

    elif auth_status == "expired":
        click.secho("Status: Token expired (will refresh automatically)", fg="yellow", bold=True)

    else:
        click.secho("Status: Not authenticated", fg="red", bold=True)
        click.echo()
        click.echo("Run 'claude-auth login' to authenticate.")

    click.echo()


@main.command()
@click.option(
    "--path",
    type=click.Path(),
    default=None,
    help="Custom token storage path",
)
@click.option(
    "--yes",
    "-y",
    is_flag=True,
    help="Skip confirmation prompt",
)
def logout(path: str | None, yes: bool) -> None:
    """Clear stored authentication credentials."""
    store = TokenStore(path) if path else TokenStore()

    if store.get_status() == "not_authenticated":
        click.echo("Not currently authenticated.")
        return

    if not yes:
        click.confirm("Are you sure you want to clear your credentials?", abort=True)

    store.clear()
    click.secho("Credentials cleared.", fg="green")


@main.command()
def info() -> None:
    """Show package information."""
    from claude_code_oauth import __version__
    from claude_code_oauth.constants import DEFAULT_MODEL, DEFAULT_TOKEN_PATH

    click.echo()
    click.echo("claude-code-oauth")
    click.echo(f"  Version: {__version__}")
    click.echo(f"  Default token path: {DEFAULT_TOKEN_PATH}")
    click.echo(f"  Default model: {DEFAULT_MODEL}")
    click.echo()
    click.echo("Documentation: https://github.com/minzique/claude-code-oauth")
    click.echo()


if __name__ == "__main__":
    main()
