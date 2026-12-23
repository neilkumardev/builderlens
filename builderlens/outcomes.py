"""What happened afterwards, read from each project's git history (read-only). Only a one-word
outcome per session leaves this module: no commit messages, hashes or file names."""
from __future__ import annotations

import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .metrics import bursts
from .practices import ASKS, is_code_edit
from .schema import Session

WINDOW = timedelta(days=7)
COMMIT_GRACE = timedelta(hours=2)
FIX_RE = re.compile(r"(?i)^(?:fix|hotfix|bugfix|revert)\b|\b(?:fix(?:es|ed)?|bug|broken|regression)\b")
# Repository config must not be able to run programs while we read the log.
SAFE = ["-c", "core.fsmonitor=false", "-c", "log.showSignature=false"]
INSTRUCTIONS = ("CLAUDE.md", "AGENTS.md", ".claude/CLAUDE.md")
# Blocks that tools write into instruction files are not the developer's rules.
GENERATED_RE = re.compile(r"<!--\s*BEGIN:.*?<!--\s*END:[^>]*-->", re.S)


def _git(cwd: Path, *args: str) -> str | None:
    try:
        res = subprocess.run(["git", *SAFE, "-C", str(cwd), *args], capture_output=True, text=True, errors="replace", timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return res.stdout if res.returncode == 0 else None


def _project(repo: str) -> Path | None:
    """The session's folder; a removed Claude worktree falls back to the repository it came from."""
    path = Path(repo.split("/.claude/worktrees/")[0] if not Path(repo).is_dir() else repo)
    return path if repo != "unknown" and path.is_absolute() and path.is_dir() else None


def _log(root: Path, since: datetime) -> list[dict]:
    raw = _git(root, "log", "--all", "--no-merges", "--name-only", "--no-renames", "--no-ext-diff", "--no-textconv",
               f"--since={since.isoformat()}", "--format=%x1e%H%x1f%at%x1f%s%x1f%b%x1f")
    commits = []
    for block in (raw or "").split("\x1e")[1:]:
        sha, at, subject, body, files = block.split("\x1f", 4)
        commits.append({"sha": sha, "at": datetime.fromtimestamp(int(at), tz=timezone.utc), "subject": subject,
                        "body": body, "files": {f for f in files.splitlines() if f}})
    return commits


def judge(session: Session, root: Path, commits: list[dict], now: datetime) -> str | None:
    """'held', 'reworked', 'reverted', 'too_recent', or None when no commit matches the session."""
    edited = set()
    for e in session.events:
        if not is_code_edit(e, session.repo):
            continue
        path = Path(e.path) if Path(e.path).is_absolute() else Path(session.repo) / e.path
        base = Path(session.repo) if path.is_relative_to(session.repo) else root
        if path.is_relative_to(base):
            edited.add(str(path.relative_to(base)))
    windows = [(datetime.fromisoformat(a), datetime.fromisoformat(b) + COMMIT_GRACE) for a, b in bursts(session)]
    mine = [c for c in commits if c["files"] & edited and any(a <= c["at"] <= b for a, b in windows)]
    if not mine:
        return None
    shas = {c["sha"] for c in mine}
    touched = set().union(*(c["files"] for c in mine)) & edited
    last = max(c["at"] for c in mine)
    later = [c for c in commits if c["sha"] not in shas and last < c["at"] <= last + WINDOW]
    if any(f"This reverts commit {sha}" in c["body"] for c in later for sha in shas):
        return "reverted"
    if any(c["files"] & touched and FIX_RE.search(c["subject"]) for c in later):
        return "reworked"
    return "held" if now - last >= WINDOW else "too_recent"


def _standing(folders: list[Path]) -> set[str]:
    """Habits the instruction files ask for, as they read today."""
    text = ""
    for f in folders:
        try:
            text += f.read_text(errors="replace")[:100_000] + "\n"
        except OSError:
            continue
    text = GENERATED_RE.sub(" ", text)
    return {name for name, rx in ASKS.items() if rx.search(text)}


def context(sessions: list[Session], home: Path, use_git: bool = True, now: datetime | None = None) -> dict[str, dict]:
    """Per-session facts that need the disk. Pass sessions before redaction: paths must be real."""
    now = now or datetime.now(timezone.utc)
    personal = [home / ".claude" / "CLAUDE.md", home / ".codex" / "AGENTS.md"]
    roots: dict[str, Path | None] = {}
    standing: dict[str, set[str]] = {}
    logs: dict[Path, list[dict]] = {}
    oldest = min((s.started_at for s in sessions if s.started_at), default=now) - timedelta(days=1)
    out = {}
    for s in sessions:
        if s.repo not in roots:
            folder = _project(s.repo)
            top = _git(folder, "rev-parse", "--show-toplevel") if folder and use_git else None
            roots[s.repo] = Path(top.strip()) if top else None
            standing[s.repo] = _standing(personal + ([folder / name for name in INSTRUCTIONS] if folder else []))
        root = roots[s.repo]
        git = None if not use_git or _project(s.repo) is None else root is not None
        outcome = None
        if root and not s.prompt_only:
            if root not in logs:
                logs[root] = _log(root, oldest)
            outcome = judge(s, root, logs[root], now)
        out[s.key] = {"standing": standing[s.repo], "git": git, "outcome": outcome}
    return out
