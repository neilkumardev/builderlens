"""Cursor: the global state.vscdb SQLite store (composerData:* and bubbleId:* rows)."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from urllib.parse import quote, unquote

from ..schema import Event, Session
from .base import Adapter, command_tags, parse_ts

LOCATIONS = ("Library/Application Support/Cursor/User/globalStorage/state.vscdb",
             ".config/Cursor/User/globalStorage/state.vscdb",
             "AppData/Roaming/Cursor/User/globalStorage/state.vscdb")


def _json(value) -> dict:
    try:
        out = json.loads(value)
    except (ValueError, TypeError):
        return {}
    return out if isinstance(out, dict) else {}


class CursorAdapter(Adapter):
    name = "cursor"

    def discover(self, home: Path) -> list[Path]:
        return [home / rel for rel in LOCATIONS if (home / rel).is_file()]

    def parse(self, path: Path) -> list[Session]:
        con = sqlite3.connect(f"file:{quote(str(path))}?mode=ro", uri=True)  # read-only
        try:
            sessions = []
            rows = con.execute("SELECT key, value FROM cursorDiskKV WHERE key >= 'composerData:' AND key < 'composerData;'").fetchall()
            for key, value in rows:
                data = _json(value)
                composer = data.get("composerId") or key.split(":", 1)[1]
                bubbles = {k.rsplit(":", 1)[1]: _json(v) for k, v in con.execute(
                    "SELECT key, value FROM cursorDiskKV WHERE key >= ? AND key < ?", (f"bubbleId:{composer}:", f"bubbleId:{composer};"))}
                session = self._session(path, composer, data, bubbles)
                if session.events:
                    sessions.append(session.finalize())
            return sessions
        except sqlite3.DatabaseError:
            return []
        finally:
            con.close()

    def _session(self, path, composer, data, bubbles) -> Session:
        session = Session(agent=self.name, session_id=composer, source_path=str(path))
        default_model = (data.get("modelConfig") or {}).get("modelName")
        headers = data.get("fullConversationHeadersOnly") or data.get("conversation") or []
        order = [h.get("bubbleId") for h in headers if isinstance(h, dict)] or list(bubbles)
        started = parse_ts(data.get("createdAt"))
        for bid in order:
            b = bubbles.get(bid)
            if not b:
                continue
            ts = parse_ts(b.get("createdAt")) or started
            model = (b.get("modelInfo") or {}).get("modelName") or default_model
            model = None if model in ("default", "") else model
            if session.repo == "unknown":
                # workspaceProjectDir is Cursor's own bookkeeping folder, so prefer the real workspace.
                uris = b.get("workspaceUris") or []
                repo = (uris[0] if uris else None) or b.get("workspaceProjectDir")
                if repo:
                    session.repo = unquote(str(repo).removeprefix("file://"))
            tokens = b.get("tokenCount") or {}
            session.input_tokens += tokens.get("inputTokens") or 0
            session.output_tokens += tokens.get("outputTokens") or 0
            text = (b.get("text") or "").strip()
            if b.get("type") == 1 and text:
                session.events.append(Event(kind="prompt", ts=ts, text=text))
            elif text:
                session.events.append(Event(kind="response", ts=ts, text=text[:2000], model=model))
            if b.get("toolFormerData"):
                session.events.append(self._tool(b["toolFormerData"], ts, model))
        return session

    def _tool(self, tool, ts, model) -> Event:
        name = str(tool.get("name") or "tool")
        args = _json(tool.get("params")) or _json(tool.get("rawArgs"))
        status = tool.get("status")
        success = True if status == "completed" else False if status == "error" else None
        base = dict(ts=ts, tool=name, model=model, success=success)
        low = name.lower()
        if "terminal" in low or low == "run_command":
            cmd = str(args.get("command", ""))
            code = (_json(tool.get("result")).get("exitCodeV2"))
            if code is not None:
                base["success"] = code == 0
            return Event(kind="command", text=cmd[:600], tags=command_tags(cmd), **base)
        if any(w in low for w in ("edit", "write", "apply_patch", "search_replace", "delete_file")):
            file = args.get("relativeWorkspacePath") or args.get("targetFile") or args.get("target_file") or args.get("file_path")
            return Event(kind="file_edit", path=file, **base)
        if "todo" in low or "plan" in low:
            return Event(kind="plan", **base)
        if low.startswith("task"):
            return Event(kind="delegation", **base)
        return Event(kind="tool_call", **base)
