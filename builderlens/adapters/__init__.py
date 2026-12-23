from .claude_code import ClaudeCodeAdapter
from .codex import CodexAdapter
from .cursor import CursorAdapter
from .gemini import GeminiAdapter

ADAPTERS = {a.name: a for a in (ClaudeCodeAdapter(), CodexAdapter(), CursorAdapter(), GeminiAdapter())}
# Recognised but not implemented yet; the CLI reports them instead of guessing at their formats.
PLANNED = {"opencode": ".local/share/opencode", "github-copilot": ".copilot"}
