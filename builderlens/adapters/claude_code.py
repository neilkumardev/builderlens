"""Claude Code: ~/.claude/projects/<slug>/<session>.jsonl (+ <session>/subagents/*.jsonl), and
~/.claude/history.jsonl for sessions whose transcript is no longer on disk."""
from __future__ import annotations

import re

from pathlib import Path

from ..schema import Event, Session
from .base import Adapter, clean_prompt, command_tags, parse_ts, read_jsonl

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
PLAN_TOOLS = {"EnterPlanMode", "ExitPlanMode", "TodoWrite", "TaskCreate", "mcp__ccd_turn__update_plan"}


class ClaudeCodeAdapter(Adapter):
    name = "claude-code"

    def discover(self, home: Path) -> list[Path]:
        root = home / ".claude" / "projects"
        found = sorted(root.glob("*/*.jsonl")) if root.is_dir() else []
        history = home / ".claude" / "history.jsonl"
        return found + ([history] if history.is_file() else [])

    def parse(self, path: Path) -> list[Session]:
        if path.name == "history.jsonl" and path.parent.name == ".claude":
            return self._history(path)
        session = Session(agent=self.name, session_id=path.stem, source_path=str(path))
        pending: dict[str, Event] = {}
        seen_usage: set[str] = set()
        self._consume(path, session, pending, seen_usage, sidechain=False)
        for sub in sorted((path.with_suffix("") / "subagents").glob("*.jsonl")):
            self._consume(sub, session, pending, seen_usage, sidechain=True)
        session.events.sort(key=lambda e: e.ts.timestamp() if e.ts else 0)
        return [session.finalize()] if session.events else []

    def _history(self, path: Path) -> list[Session]:
        have = {p.stem for p in (path.parent / "projects").glob("*/*.jsonl")}
        sessions: dict[str, Session] = {}
        reader = Session(agent=self.name, session_id="history", source_path=str(path))
        for rec in read_jsonl(path, reader):
            sid, raw = rec.get("sessionId"), str(rec.get("display", ""))
            if not sid or sid in have or raw.startswith("/"):  # slash commands are not requests
                continue
            for key, paste in (rec.get("pastedContents") or {}).items():
                body = str(paste.get("content") or "") if isinstance(paste, dict) else ""
                if body:
                    raw = re.sub(rf"\[Pasted text #{re.escape(str(key))}[^\]]*\]", lambda _: body, raw)
            text = clean_prompt(raw)
            if not text:
                continue
            session = sessions.setdefault(sid, Session(agent=self.name, session_id=sid, source_path=str(path),
                                                       repo=rec.get("project") or "unknown", prompt_only=True))
            session.events.append(Event(kind="prompt", ts=parse_ts(rec.get("timestamp")), text=text))
        out = list(sessions.values())
        if out:
            out[0].malformed_lines = reader.malformed_lines
        return [s.finalize() for s in out]

    def _consume(self, path, session, pending, seen_usage, sidechain):
        for rec in read_jsonl(path, session):
            kind = rec.get("type")
            msg = rec.get("message")
            if kind not in ("user", "assistant") or not isinstance(msg, dict):
                continue
            if rec.get("cwd") and session.repo == "unknown":
                session.repo = rec["cwd"]
            session.branch = session.branch or rec.get("gitBranch")
            ts = parse_ts(rec.get("timestamp"))
            side = sidechain or bool(rec.get("isSidechain"))
            content = msg.get("content")
            blocks = content if isinstance(content, list) else [{"type": "text", "text": content or ""}]
            blocks = [b for b in blocks if isinstance(b, dict)]
            if kind == "user":
                self._user(rec, blocks, ts, side, session, pending)
            else:
                self._assistant(msg, blocks, ts, side, session, pending, seen_usage)

    def _user(self, rec, blocks, ts, side, session, pending):
        for b in blocks:
            if b.get("type") == "tool_result":
                event = pending.pop(b.get("tool_use_id"), None)
                if event is not None:
                    event.success = not bool(b.get("is_error"))
        origin = rec.get("origin") if isinstance(rec.get("origin"), dict) else {}
        if side or rec.get("isMeta") or rec.get("isCompactSummary") or rec.get("promptSource") == "system" \
                or origin.get("kind") not in (None, "human"):
            return
        raw = "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text")
        if raw.lstrip().startswith("[Request interrupted"):
            session.events.append(Event(kind="interrupt", ts=ts))
            return
        text = clean_prompt(raw)
        if text:
            session.events.append(Event(kind="prompt", ts=ts, text=text))

    def _assistant(self, msg, blocks, ts, side, session, pending, seen_usage):
        model = msg.get("model") if msg.get("model") != "<synthetic>" else None
        usage, mid = msg.get("usage") or {}, msg.get("id")
        if mid and mid not in seen_usage:
            seen_usage.add(mid)
            session.input_tokens += sum(usage.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
            session.output_tokens += usage.get("output_tokens") or 0
        for b in blocks:
            if b.get("type") == "text" and b.get("text", "").strip():
                session.events.append(Event(kind="response", ts=ts, text=b["text"][:2000], model=model, sidechain=side))
            elif b.get("type") == "tool_use":
                event = self._tool(b.get("name", ""), b.get("input") or {}, ts, model, side)
                session.events.append(event)
                pending[b.get("id")] = event

    def _tool(self, name, args, ts, model, side) -> Event:
        base = dict(ts=ts, tool=name, model=model, sidechain=side)
        if name in EDIT_TOOLS:
            return Event(kind="file_edit", path=args.get("file_path") or args.get("notebook_path"), **base)
        if name == "Bash":
            cmd = str(args.get("command", ""))
            return Event(kind="command", text=cmd[:600], tags=command_tags(cmd), **base)
        if name in PLAN_TOOLS:
            return Event(kind="plan", **base)
        if name in ("Agent", "Task"):
            return Event(kind="delegation", text=str(args.get("description", ""))[:200], **base)
        if name == "AskUserQuestion":
            return Event(kind="question", **base)
        # File contents and tool outputs are deliberately not retained.
        return Event(kind="tool_call", path=args.get("file_path"), **base)
