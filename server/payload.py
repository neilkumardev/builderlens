"""Validation of uploaded reports: bounded sizes and only the fields we store."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from builderlens.analysis.rubric import SIGNALS, Observation

Count = Field(ge=0)


class Habit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    done: bool
    by: Literal["asked", "rules", "unprompted"] | None = None


class SessionRow(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(max_length=200)
    agent: str = Field(max_length=40)
    repo: str = Field(max_length=1000)
    prompt_only: bool = False
    started_at: str | None = Field(max_length=40)
    ended_at: str | None = Field(max_length=40)
    bursts: list[tuple[str, str]] = Field(max_length=2000)
    active_minutes: float = Count
    prompts: int = Count
    avg_prompt_words: float = Count
    avg_specificity: float = Field(ge=0, le=4)
    responses: int = Count
    tool_calls: int = Count
    commands: int = Count
    failed_commands: int = Count
    recovered_commands: int = Count
    file_edits: int = Count
    files_touched: int = Count
    test_runs: int = Count
    failed_test_runs: int = Count
    debug_cycles: int = Count
    commits: int = Count
    pull_requests: int = Count
    corrections: int = Count
    redirections: int = Count
    clarification_requests: int = Count
    interrupts: int = Count
    agent_questions: int = Count
    delegations: int = Count
    planned: bool
    models: dict[str, int]
    model_switches: int = Count
    languages: dict[str, int]
    input_tokens: int = Count
    output_tokens: int = Count
    practices: dict[Literal["plan", "verify", "tests", "recover", "commit"], Habit] = Field(default_factory=dict)
    outcome: Literal["held", "reworked", "reverted", "too_recent"] | None = None


class Phrase(BaseModel):
    phrase: str = Field(max_length=200)
    sessions: int = Count


class MetricsIn(BaseModel):
    recurring_phrases: list[Phrase] = Field(default_factory=list, max_length=50)


class Method(BaseModel):
    model_config = ConfigDict(extra="allow")
    analyzer: str = Field(max_length=80)


class Narrative(BaseModel):
    summary: str = Field(max_length=4000)
    strengths: list[str] = Field(max_length=20)
    focus_areas: list[str] = Field(max_length=20)


class ReportIn(BaseModel):
    """Aggregates in the upload are ignored: the server recomputes them from these parts."""
    report_id: str = Field(min_length=36, max_length=36)
    created_at: str = Field(max_length=40)
    analysis_version: str = Field(max_length=20)
    rubric_version: str = Field(max_length=20)
    input_digest: str = Field(min_length=64, max_length=64)
    method: Method
    excerpts_included: bool
    demo: bool = False
    narrative: Narrative | None = None
    metrics: MetricsIn
    sessions: list[SessionRow] = Field(min_length=1, max_length=20_000)
    observations: list[Observation] = Field(max_length=100_000)

    def checked_observations(self) -> list[Observation]:
        keys = {s.key for s in self.sessions}
        if len(keys) != len(self.sessions):
            raise ValueError("session keys must be unique")
        out: dict[tuple[str, str], Any] = {}
        for o in self.observations:
            if o.signal not in SIGNALS or o.session_key not in keys:
                raise ValueError("observation refers to an unknown signal or session")
            update = {"strength": max(1, min(3, o.strength)), "note": o.note[:400],
                      "excerpt": o.excerpt[:200] if self.excerpts_included else "", "refs": o.refs[:6]}
            out.setdefault((o.session_key, o.signal), o.model_copy(update=update))
        return list(out.values())
