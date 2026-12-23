"""Find and load local sessions, with repository, agent and date filtering."""
from __future__ import annotations

import os
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .adapters import ADAPTERS, PLANNED
from .schema import Session


def home_root(override: Path | None = None) -> Path:
    return Path(override or os.environ.get("BUILDERLENS_HOME_ROOT") or Path.home())


def _in_repo(session: Session, repos: list[Path]) -> bool:
    s = Path(session.repo)
    return any(s == r or r in s.parents for r in repos)


def load_sessions(home: Path | None = None, agents: list[str] | None = None, repos: list[Path] | None = None,
                  days: int | None = None, errors: list[str] | None = None) -> tuple[list[Session], Counter]:
    """Returns (sessions, stats). A session is kept once per key: duplicates keep the longest copy."""
    home = home_root(home)
    stats: Counter = Counter()
    repos = [Path(r).expanduser().resolve() for r in repos or []]
    cutoff = datetime.now(timezone.utc) - timedelta(days=days) if days else None
    found: dict[str, Session] = {}
    for name, adapter in ADAPTERS.items():
        if agents and name not in agents:
            continue
        for path in adapter.discover(home):
            try:
                parsed = adapter.parse(path)
            except Exception as exc:  # one broken file must not stop a scan
                stats["failed_files"] += 1
                if errors is not None:
                    errors.append(f"{path}: {type(exc).__name__}")
                continue
            for s in parsed:
                stats["malformed_lines"] += s.malformed_lines
                if repos and not _in_repo(s, repos):
                    continue
                if cutoff and (not s.ended_at or s.ended_at < cutoff):
                    continue
                if not s.prompts():
                    stats["without_prompts"] += 1
                    continue
                if s.key in found:
                    stats["duplicates"] += 1
                    if len(found[s.key].events) >= len(s.events):
                        continue
                found[s.key] = s
    return sorted(found.values(), key=lambda s: (s.started_at or datetime.min.replace(tzinfo=timezone.utc), s.key)), stats


def unsupported_agents(home: Path | None = None) -> list[str]:
    root = home_root(home)
    return [name for name, rel in PLANNED.items() if (root / rel).exists()]
