"""OAuth constants and configuration for Claude Code authentication."""

# OAuth Client Configuration
CLIENT_ID = "9d1c250a-e61b-44d9-88ed-5944d1962f5e"
REDIRECT_URI = "https://console.anthropic.com/oauth/code/callback"
SCOPES = "org:create_api_key user:profile user:inference"

# OAuth Endpoints
TOKEN_URL = "https://console.anthropic.com/v1/oauth/token"
AUTHORIZE_URL_MAX = "https://claude.ai/oauth/authorize"
AUTHORIZE_URL_CONSOLE = "https://console.anthropic.com/oauth/authorize"

# Anthropic API Configuration
ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"
ANTHROPIC_BETA = (
    "oauth-2025-04-20,"
    "claude-code-20250219,"
    "interleaved-thinking-2025-05-14,"
    "fine-grained-tool-streaming-2025-05-14"
)

# Required system prompt prefix for OAuth tokens
# Anthropic validates that OAuth requests include this exact text as the first system block
CLAUDE_CODE_SYSTEM_PREFIX = "You are Claude Code, Anthropic's official CLI for Claude."

# Default model
DEFAULT_MODEL = "claude-sonnet-4-20250514"

# Token refresh buffer (seconds before expiry to trigger refresh)
TOKEN_REFRESH_BUFFER = 60

# Default token storage path
DEFAULT_TOKEN_PATH = "~/.claude-code-oauth/tokens.json"
