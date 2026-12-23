from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def uid() -> str:
    return str(uuid.uuid4())


def now() -> datetime:
    return datetime.now(timezone.utc)


def pk():
    return mapped_column(String(36), primary_key=True, default=uid)


def fk(target: str, nullable: bool = False):
    return mapped_column(String(36), ForeignKey(target, ondelete="CASCADE"), nullable=nullable, index=True)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = pk()
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    api_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    benchmark_opt_in: Mapped[bool] = mapped_column(Boolean, default=False)
    experience_level: Mapped[str | None] = mapped_column(String(20))
    retention_days: Mapped[int | None] = mapped_column(Integer)
    token_version: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ConsentRecord(Base):
    __tablename__ = "consent_records"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users.id")
    kind: Mapped[str] = mapped_column(String(40))  # benchmark, share_report, upload_excerpts
    granted: Mapped[bool] = mapped_column(Boolean)
    subject_id: Mapped[str | None] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users.id")
    client_report_id: Mapped[str] = mapped_column(String(36))
    analysis_version: Mapped[str] = mapped_column(String(20))
    rubric_version: Mapped[str] = mapped_column(String(20))
    analyzer: Mapped[str] = mapped_column(String(80))
    input_digest: Mapped[str] = mapped_column(String(64))
    demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint("user_id", "client_report_id"),)


class ReportSnapshot(Base):
    """Immutable: rows are inserted or deleted, never updated (except sharing)."""
    __tablename__ = "report_snapshots"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users.id")
    run_id: Mapped[str] = fk("analysis_runs.id")
    payload_encrypted: Mapped[str] = mapped_column(Text)
    share_id: Mapped[str | None] = mapped_column(String(48), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Repository(Base):
    __tablename__ = "repositories"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users.id")
    path: Mapped[str] = mapped_column(String(1000))
    __table_args__ = (UniqueConstraint("user_id", "path"),)


class CodingAgent(Base):
    __tablename__ = "coding_agents"
    id: Mapped[str] = pk()
    name: Mapped[str] = mapped_column(String(40), unique=True)


class CodingSession(Base):
    __tablename__ = "sessions"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users.id")
    run_id: Mapped[str] = fk("analysis_runs.id")
    repository_id: Mapped[str] = fk("repositories.id")
    agent_id: Mapped[str] = mapped_column(String(36), ForeignKey("coding_agents.id"))
    key: Mapped[str] = mapped_column(String(200))
    started_at: Mapped[str | None] = mapped_column(String(40))
    __table_args__ = (UniqueConstraint("run_id", "key"), Index("ix_sessions_user_started", "user_id", "started_at"))


class SessionMetrics(Base):
    __tablename__ = "session_metrics"
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("sessions.id", ondelete="CASCADE"), primary_key=True)
    data: Mapped[dict] = mapped_column(JSON)


class SessionAnalysis(Base):
    __tablename__ = "session_analyses"
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("sessions.id", ondelete="CASCADE"), primary_key=True)
    method: Mapped[str] = mapped_column(String(80))
    signals: Mapped[list] = mapped_column(JSON)


class NormalizedEvent(Base):
    """Only events whose redacted excerpt the developer chose to upload."""
    __tablename__ = "normalized_events"
    id: Mapped[str] = pk()
    session_id: Mapped[str] = fk("sessions.id")
    seq: Mapped[int] = mapped_column(Integer)
    excerpt_encrypted: Mapped[str] = mapped_column(Text)
    __table_args__ = (UniqueConstraint("session_id", "seq"),)


class EvidenceReference(Base):
    __tablename__ = "evidence_references"
    id: Mapped[str] = pk()
    session_id: Mapped[str] = fk("sessions.id")
    signal: Mapped[str] = mapped_column(String(60), index=True)
    event_seqs: Mapped[list] = mapped_column(JSON)
    strength: Mapped[int] = mapped_column(Integer)
    note: Mapped[str] = mapped_column(String(400))


class BuilderProfile(Base):
    """Aggregate over all of a user's snapshots; recomputable at any time."""
    __tablename__ = "builder_profiles"
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    payload_encrypted: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class DimensionScore(Base):
    __tablename__ = "dimension_scores"
    id: Mapped[str] = pk()
    report_id: Mapped[str] = fk("report_snapshots.id")
    dimension: Mapped[str] = mapped_column(String(30))
    score: Mapped[int | None] = mapped_column(Integer)
    confidence: Mapped[float] = mapped_column(Float)


class BehavioralPattern(Base):
    __tablename__ = "behavioral_patterns"
    id: Mapped[str] = pk()
    report_id: Mapped[str] = fk("report_snapshots.id")
    signal: Mapped[str] = mapped_column(String(60))
    sessions: Mapped[int] = mapped_column(Integer)


class Archetype(Base):
    __tablename__ = "archetypes"
    id: Mapped[str] = pk()
    report_id: Mapped[str] = fk("report_snapshots.id")
    archetype: Mapped[str] = mapped_column(String(60))
    rank: Mapped[str] = mapped_column(String(12))
    fit: Mapped[float] = mapped_column(Float)


class Recommendation(Base):
    __tablename__ = "recommendations"
    id: Mapped[str] = pk()
    report_id: Mapped[str] = fk("report_snapshots.id")
    signal: Mapped[str] = mapped_column(String(60))
    observed: Mapped[str] = mapped_column(String(400))
    action: Mapped[str] = mapped_column(String(600))
    success_criterion: Mapped[str] = mapped_column(String(400))
