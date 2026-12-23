"""Gemini CLI: ~/.gemini/tmp/<sha256 of project path>/chats/session-*.json."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ..schema import Event, Session
from .base import Adapter, clean_prompt, command_tags, parse_ts

EDIT_TOOLS = {"write_file", "replace"}


def _project(digest: str, paths: list[str]) -> str:
    """The folder name is only a hash; recover the path from the files the agent touched."""
    for path in paths:
        for folder in (Path(path), *Path(path).parents):
            if hashlib.sha256(str(folder).encode()).hexdigest() == digest:
                return str(folder)
    return f"gemini-project-{digest[:8]}" if digest else "unknown"


class GeminiAdapter(Adapter):
    name = "gemini-cli"

    def discover(self, home: Path) -> list[Path]:
        root = home / ".gemini" / "tmp"
        return sorted(root.glob("*/chats/*.json")) if root.is_dir() else []

    def parse(self, path: Path) -> list[Session]:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        session = Session(agent=self.name, session_id=data.get("sessionId") or path.stem, source_path=str(path))
        paths: list[str] = []
        for msg in data.get("messages") or []:
            kind, ts, model = msg.get("type"), parse_ts(msg.get("timestamp")), msg.get("model")
            content = msg.get("content")
            text = content if isinstance(content, str) else "\n".join(p.get("text", "") for p in content or [] if isinstance(p, dict))
            if kind == "user":
                text = clean_prompt(text)
                if text:
                    session.events.append(Event(kind="prompt", ts=ts, text=text))
                continue
            if kind != "gemini":
                continue
            tokens = msg.get("tokens") or {}
            session.input_tokens += tokens.get("input") or 0
            session.output_tokens += tokens.get("output") or 0
            if text.strip():
                session.events.append(Event(kind="response", ts=ts, text=text[:2000], model=model))
            for call in msg.get("toolCalls") or []:
                name, args = str(call.get("name", "")), call.get("args") or {}
                file = args.get("file_path") or args.get("absolute_path")
                paths += [p for p in (file, args.get("directory"), args.get("dir_path")) if isinstance(p, str) and p.startswith("/")]
                base = dict(ts=ts, tool=name, model=model, success={"success": True, "error": False}.get(call.get("status")))
                if name == "run_shell_command":
                    cmd = str(args.get("command", ""))
                    session.events.append(Event(kind="command", text=cmd[:600], tags=command_tags(cmd), **base))
                elif name in EDIT_TOOLS:
                    session.events.append(Event(kind="file_edit", path=file, **base))
                elif name == "write_todos":
                    session.events.append(Event(kind="plan", **base))
                else:
                    session.events.append(Event(kind="tool_call", path=file, **base))
        session.repo = _project(data.get("projectHash", ""), paths)
        return [session.finalize()] if session.events else []
