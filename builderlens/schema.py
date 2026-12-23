"""Normalized event schema shared by every agent adapter."""
from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

EventKind = Literal["prompt", "response", "tool_call", "file_edit", "command", "plan", "delegation", "question", "interrupt"]


class Event(BaseModel):
    seq: int = 0
    ts: datetime | None = None
    kind: EventKind
    text: str = ""              # prompt / response / command line / error summary
    tool: str | None = None
    path: str | None = None
    success: bool | None = None  # None = outcome unknown, never assumed
    model: str | None = None
    sidechain: bool = False      # produced by a sub-agent
    tags: list[str] = Field(default_factory=list)  # test, commit, pr, lint, build


class Session(BaseModel):
    agent: str
    session_id: str
    repo: str = "unknown"
    source_path: str
    branch: str | None = None
    events: list[Event] = Field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    malformed_lines: int = 0
    prompt_only: bool = False   # only the developer's prompts survive: no record of agent actions

    @property
    def key(self) -> str:
        return f"{self.agent}:{self.session_id}"

    @property
    def started_at(self) -> datetime | None:
        return next((e.ts for e in self.events if e.ts), None)

    @property
    def ended_at(self) -> datetime | None:
        return next((e.ts for e in reversed(self.events) if e.ts), None)

    def prompts(self) -> list[Event]:
        return [e for e in self.events if e.kind == "prompt"]

    def digest(self) -> str:
        h = hashlib.sha256()
        for e in self.events:
            h.update(f"{e.kind}|{e.ts}|{e.text}|{e.path}|{e.success}\n".encode())
        return h.hexdigest()

    def finalize(self) -> "Session":
        for i, e in enumerate(self.events):
            e.seq = i
        return self
