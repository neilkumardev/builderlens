"""Adapter interface and the helpers shared by all parsers. Sources are only ever read."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from ..schema import Session

TEST_RE = re.compile(r"(?:^|[;&|]\s*|\s)(pytest|py\.test|unittest|jest|vitest|mocha|playwright test|cypress run|go test|cargo test|rspec|phpunit|xcodebuild .*\btest\b|swift test|(?:npm|pnpm|yarn|bun)(?: run)? test[\w:-]*|make (?:test|check)|mvn test|gradle(?:w)? test)\b")
LINT_RE = re.compile(r"\b(eslint|ruff|mypy|pyright|tsc|flake8|clippy|golangci-lint|prettier --check|(?:npm|pnpm|yarn|bun) run (?:lint|typecheck))\b")
BUILD_RE = re.compile(r"\b((?:npm|pnpm|yarn|bun) run build|next build|cargo build|go build|swift build|xcodebuild|docker (?:compose )?build|tsc -b)\b")
COMMIT_RE = re.compile(r"\bgit\b[^;&|]*\bcommit\b")
PR_RE = re.compile(r"\bgh pr create\b")


def command_tags(command: str) -> list[str]:
    head = command.split("<<")[0]  # ignore heredoc bodies
    pairs = (("test", TEST_RE), ("lint", LINT_RE), ("build", BUILD_RE), ("commit", COMMIT_RE), ("pr", PR_RE))
    return [tag for tag, rx in pairs if rx.search(head)]


def parse_ts(value) -> datetime | None:
    if value is None:
        return None
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value / 1000 if value > 1e11 else value, tz=timezone.utc)
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None


def read_jsonl(path: Path, session: Session) -> Iterator[dict]:
    """Yield objects line by line, counting (not failing on) malformed lines."""
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                session.malformed_lines += 1
                continue
            if isinstance(obj, dict):
                yield obj
            else:
                session.malformed_lines += 1


INJECTED_RE = re.compile(r"<(system-reminder|ide_opened_file|ide_selection|environment_context|user_instructions|local-command-stdout|local-command-caveat|command-message|command-name|command-args|task-notification|ci-monitor-event)\b[^>]*>.*?</\1>", re.S)


def clean_prompt(text: str) -> str:
    """Strip harness-injected blocks so only what the developer typed remains."""
    return INJECTED_RE.sub("", text).strip()


class Adapter:
    name = ""

    def discover(self, home: Path) -> list[Path]:
        raise NotImplementedError

    def parse(self, path: Path) -> list[Session]:
        raise NotImplementedError
