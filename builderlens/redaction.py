"""Secret and identifier redaction, applied before anything is analysed, cached or sent."""
from __future__ import annotations

import re
from collections import Counter

from .schema import Session

_RULES: list[tuple[str, re.Pattern, str]] = [
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.S), "[PRIVATE_KEY]"),
    ("anthropic_key", re.compile(r"sk-ant-[A-Za-z0-9_\-]{10,}"), "[API_KEY]"),
    ("openai_key", re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_\-]{20,}"), "[API_KEY]"),
    ("github_token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"), "[TOKEN]"),
    ("aws_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), "[AWS_KEY]"),
    ("google_key", re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"), "[API_KEY]"),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}"), "[TOKEN]"),
    ("stripe_key", re.compile(r"\b[sr]k_(?:live|test)_[A-Za-z0-9]{16,}"), "[API_KEY]"),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{5,}"), "[JWT]"),
    ("url_credentials", re.compile(r"\b([a-z][a-z0-9+.\-]*://[^/\s:@'\"]+):[^/\s@'\"]+@"), r"\1:[PASSWORD]@"),
    ("auth_header", re.compile(r"\b(Bearer|Basic)\s+[A-Za-z0-9._~+/\-]{16,}=*"), r"\1 [TOKEN]"),
    ("assignment", re.compile(r"""(?i)\b([A-Z0-9_\-]*(?:api[_\-]?key|secret|token|passw(?:or)?d|private[_\-]?key|access[_\-]?key)[A-Z0-9_\-]*)(["']?\s*[:=]\s*["']?)(?!\[)([^\s"'`,;){}$<]{6,})"""), r"\1\2[SECRET]"),
    ("email", re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"), "[EMAIL]"),
    ("home_path", re.compile(r"(?:/Users/|/home/|[A-Z]:\\Users\\)[^/\\\s:'\"]+"), "~"),
]
ENV_FILE_RE = re.compile(r"(?:^|[/\s])\.env(?!\.(?:example|sample|template)\b)(?:\.[\w\-]+)?\b")


def redact_text(text: str, counts: Counter | None = None) -> str:
    for name, rx, repl in _RULES:
        text, n = rx.subn(repl, text)
        if n and counts is not None:
            counts[name] += n
    return text


def redact_session(session: Session) -> tuple[Session, Counter]:
    """Return a redacted copy; the original object and the source file are untouched."""
    counts: Counter = Counter()
    out = session.model_copy(deep=True)
    out.repo = redact_text(out.repo, counts)
    out.branch = redact_text(out.branch, counts) if out.branch else None
    out.source_path = redact_text(out.source_path)
    for e in out.events:
        if e.kind == "command" and ENV_FILE_RE.search(e.text):
            e.text = "[command touching an env file withheld]"
            counts["env_file"] += 1
        e.text = redact_text(e.text, counts)
        if e.path:
            path = redact_text(e.path)
            if session.repo != "unknown" and e.path.startswith(session.repo + "/"):
                path = e.path[len(session.repo) + 1:]
            e.path = path
    return out, counts
