"""OpenAI Codex (CLI, IDE and desktop). Newer versions keep history in ~/.codex/state_*.sqlite and
thread_history_*.sqlite; older ones in ~/.codex/sessions/**/rollout-*.jsonl."""
from __future__ import annotations

import json
import re
import shlex
import sqlite3
from pathlib import Path
from urllib.parse import quote

from ..schema import Event, Session
from .base import Adapter, clean_prompt, command_tags, parse_ts, read_jsonl

PATCH_RE = re.compile(r"\*\*\* (?:Add|Update|Delete) File: ([^\n\\\"]+)")
CMD_RE = re.compile(r"""tools\.exec_command\(\s*\{[^}]*?\bcmd\s*:\s*(["'`])((?:\\.|(?!\1).)*)\1""", re.S)
CWD_RE = re.compile(r"<cwd>([^<\n]+)</cwd>|Current working directory: ([^\n]+)")
INJECTED_PREFIXES = ("<environment_context", "# AGENTS.md", "<user_instructions", "<guardian_", "# Files")
REQUEST_MARKERS = ("## My request for Codex:", "## My request:")  # desktop and IDE wrap attached context around the request
REPLY_RE = re.compile(r"\s*<send_user_message_question_reply>(.*)</send_user_message_question_reply>\s*", re.S)
# Chats without a project each get a throwaway folder; count them as one place.
CHAT_FOLDER_RE = re.compile(r"(/Documents/Codex|/\.codex/\.chatgpt-projects)/.*")


def _text(content) -> str:
    if isinstance(content, str):
        return content
    out = []
    for block in content or []:
        text = block.get("text", "") if isinstance(block, dict) else ""
        marker = next((m for m in REQUEST_MARKERS if m in text), None)
        if marker and not text.startswith("# Diff comments"):  # review comments are the developer's own words
            out.append(text.split(marker, 1)[1].strip())
        elif reply := REPLY_RE.fullmatch(text):  # keep the developer's answers, not the agent's questions
            try:
                out.append("\n".join(str(a.get("answer", "")) for a in json.loads(reply.group(1))))
            except (ValueError, TypeError, AttributeError):
                pass
        elif not text.lstrip().startswith(INJECTED_PREFIXES):
            out.append(text)
    return "\n".join(out)


def _latest(root: Path, prefix: str) -> Path | None:
    """Highest schema version of e.g. state_5.sqlite."""
    found = [(int(m.group(1)), p) for p in root.glob(f"{prefix}_*.sqlite") if (m := re.fullmatch(rf"{prefix}_(\d+)\.sqlite", p.name))]
    return max(found)[1] if found else None


def _open(path: Path):
    return sqlite3.connect(f"file:{quote(str(path))}?mode=ro", uri=True)  # read-only


def _unwrap(command: str) -> str:
    """'/bin/bash -lc "pytest -q"' -> 'pytest -q'."""
    if not command.startswith("/"):
        return command
    try:
        return _shell(shlex.split(command))
    except ValueError:
        return command


def _shell(command) -> str:
    if isinstance(command, list):
        return str(command[-1]) if len(command) >= 3 and command[1] in ("-lc", "-c") else " ".join(map(str, command))
    return str(command or "")


class CodexAdapter(Adapter):
    name = "codex"

    def discover(self, home: Path) -> list[Path]:
        root = home / ".codex" / "sessions"
        found = sorted(root.rglob("*.jsonl")) if root.is_dir() else []
        state = _latest(home / ".codex", "state")
        return found + ([state] if state and _latest(home / ".codex", "thread_history") else [])

    def parse(self, path: Path) -> list[Session]:
        if path.suffix == ".sqlite":
            return self._database(path)
        session = Session(agent=self.name, session_id=path.stem, source_path=str(path))
        records = list(read_jsonl(path, session))
        # Newer rollouts carry authoritative `item_completed` records; use them where present
        # so the same message or command is not counted twice.
        item_types = {(r.get("payload") or {}).get("item", {}).get("type") for r in records
                      if (r.get("payload") or {}).get("type") == "item_completed"}
        model = None
        pending: dict[str, list[Event]] = {}
        for rec in records:
            p = rec.get("payload") if isinstance(rec.get("payload"), dict) else rec
            kind, ptype, ts = rec.get("type"), p.get("type"), parse_ts(rec.get("timestamp"))
            if kind == "session_meta" or (kind is None and "instructions" in rec):
                if isinstance(p.get("source"), dict) and "subagent" in p["source"]:
                    return []  # automated reviewers and spawned agents are not the developer's sessions
                session.session_id = p.get("session_id") or p.get("id") or session.session_id
                session.repo = p.get("cwd") or session.repo
                git = p.get("git") or {}
                session.branch = git.get("branch")
            elif kind == "turn_context":
                model = p.get("model") or model
                if session.repo == "unknown":
                    session.repo = p.get("cwd") or "unknown"
            elif ptype == "token_count":
                total = (p.get("info") or {}).get("total_token_usage") or {}
                session.input_tokens = max(session.input_tokens, total.get("input_tokens") or 0)
                session.output_tokens = max(session.output_tokens, total.get("output_tokens") or 0)
            elif ptype == "turn_aborted":
                session.events.append(Event(kind="interrupt", ts=ts))
            elif ptype == "item_completed":
                self._item(p.get("item") or {}, ts, model, session)
            elif ptype == "message":
                role = p.get("role")
                if role == "user" and session.repo == "unknown":  # older rollouts only say it here
                    m = CWD_RE.search("\n".join(b.get("text", "") for b in p.get("content") or [] if isinstance(b, dict)))
                    session.repo = (m.group(1) or m.group(2)).strip() if m else "unknown"
                if role == "user" and "UserMessage" not in item_types:
                    text = clean_prompt(_text(p.get("content")))
                    if text:
                        session.events.append(Event(kind="prompt", ts=ts, text=text))
                elif role == "assistant" and "AgentMessage" not in item_types:
                    text = _text(p.get("content"))
                    if text:
                        session.events.append(Event(kind="response", ts=ts, text=text[:2000], model=model))
            elif ptype in ("function_call", "custom_tool_call"):
                events = self._call(p, ts, model, item_types)
                session.events.extend(events)
                pending[p.get("call_id")] = events
            elif ptype in ("function_call_output", "custom_tool_call_output"):
                events = pending.pop(p.get("call_id"), [])
                out = p.get("output")
                if isinstance(out, list):
                    out = "\n".join(b.get("text", "") for b in out if isinstance(b, dict))
                out = out if isinstance(out, str) else json.dumps(out)
                m = re.search(r"(?:exit[_ ]code\"?\s*[:=]?\s*|exited with code )(\d+)", out, re.I)
                for e in events:
                    if m:
                        e.success = m.group(1) == "0"
        session.repo = CHAT_FOLDER_RE.sub(r"\1", session.repo)
        return [session.finalize()] if session.events else []

    def _database(self, path: Path) -> list[Session]:
        state, history = _open(path), _open(_latest(path.parent, "thread_history"))
        try:
            interrupted = {r[0] for r in history.execute("SELECT turn_id FROM thread_turns WHERE status = 'interrupted'")}
            sessions = []
            for tid, source, kind, cwd, branch, model in state.execute(
                    "SELECT id, source, thread_source, cwd, git_branch, model FROM threads"):
                if str(source).startswith('{"subagent"') or kind in ("subagent", "guardian_review"):
                    continue
                session = Session(agent=self.name, session_id=tid, source_path=str(path),
                                  repo=CHAT_FOLDER_RE.sub(r"\1", cwd or "unknown"), branch=branch)
                turn = None
                rows = history.execute("SELECT turn_id, item_json, created_at_ms FROM thread_items WHERE thread_id = ? "
                                       "ORDER BY rollout_ordinal", (tid,))
                for turn_id, raw, ms in rows:
                    if turn in interrupted and turn_id != turn:
                        session.events.append(Event(kind="interrupt"))
                    turn = turn_id
                    try:
                        self._stored_item(json.loads(raw), parse_ts(ms), model, session)
                    except (ValueError, TypeError, AttributeError):
                        session.malformed_lines += 1
                if turn in interrupted:
                    session.events.append(Event(kind="interrupt"))
                if session.events:
                    sessions.append(session.finalize())
            return sessions
        finally:
            state.close()
            history.close()

    def _stored_item(self, item, ts, model, session):
        t = item.get("type")
        add = session.events.append
        if t == "userMessage":
            text = clean_prompt(_text(item.get("content")))
            if text:
                add(Event(kind="prompt", ts=ts, text=text))
        elif t == "agentMessage" and item.get("text"):
            add(Event(kind="response", ts=ts, text=str(item["text"])[:2000], model=model))
        elif t == "commandExecution":
            cmd = _unwrap(str(item.get("command") or ""))
            code = item.get("exitCode")
            add(Event(kind="command", ts=ts, tool="exec", model=model, text=cmd[:600], tags=command_tags(cmd),
                      success=None if code is None else code == 0))
        elif t == "fileChange":
            for change in item.get("changes") or []:
                add(Event(kind="file_edit", ts=ts, tool="apply_patch", path=change.get("path"), model=model,
                          success=item.get("status") == "completed"))
        elif t == "plan":
            add(Event(kind="plan", ts=ts, tool="plan", model=model))
        elif t == "subAgentActivity" and item.get("kind") == "started":
            add(Event(kind="delegation", ts=ts, tool="spawn_agent", model=model, text=str(item.get("agentPath", ""))[:200]))
        elif t in ("mcpToolCall", "webSearch", "imageGeneration"):
            name = f"{item.get('server')}.{item.get('tool')}" if t == "mcpToolCall" else t
            add(Event(kind="tool_call", ts=ts, tool=name, model=model))

    def _item(self, item, ts, model, session):
        t = item.get("type")
        if t == "UserMessage":
            text = clean_prompt(_text(item.get("content")))
            if text:
                session.events.append(Event(kind="prompt", ts=ts, text=text))
        elif t == "AgentMessage":
            text = _text(item.get("content"))
            if text:
                session.events.append(Event(kind="response", ts=ts, text=text[:2000], model=model))
        elif t == "CommandExecution":
            cmd = _shell(item.get("command"))
            code = item.get("exit_code")
            session.events.append(Event(kind="command", ts=ts, tool="exec", model=model, text=cmd[:600], tags=command_tags(cmd),
                                        success=None if code is None else code == 0))
        elif t == "FileChange":
            changes = item.get("changes") or {}
            paths = changes.keys() if isinstance(changes, dict) else [c.get("path") for c in changes]
            for path in paths:
                session.events.append(Event(kind="file_edit", ts=ts, tool="apply_patch", path=path, model=model, success=item.get("status") != "failed"))

    def _call(self, p, ts, model, item_types) -> list[Event]:
        name = p.get("name", "")
        raw = p.get("input") if p.get("input") is not None else p.get("arguments", "")
        raw = raw if isinstance(raw, str) else json.dumps(raw)
        try:
            args = json.loads(raw)
        except ValueError:
            args = {}
        args = args if isinstance(args, dict) else {}
        if name == "update_plan" or "tools.update_plan(" in raw:
            return [Event(kind="plan", ts=ts, tool="update_plan", model=model)]
        events: list[Event] = []
        if "FileChange" not in item_types:
            events += [Event(kind="file_edit", ts=ts, tool="apply_patch", path=path.strip(), model=model) for path in PATCH_RE.findall(raw)]
        if "CommandExecution" not in item_types:
            cmds = [m[1] for m in CMD_RE.findall(raw)]
            if name in ("shell", "exec_command", "local_shell", "shell_command"):
                cmds = [_shell(args.get("cmd") or args.get("command"))]
            events += [Event(kind="command", ts=ts, tool=name, model=model, text=c[:600], tags=command_tags(c)) for c in cmds if c and "apply_patch" not in c[:20]]
        if not events and name not in ("exec", "shell", "exec_command", "apply_patch", "shell_command"):
            events = [Event(kind="tool_call", ts=ts, tool=name, model=model)]
        return events
