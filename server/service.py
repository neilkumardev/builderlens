"""Report ingestion, aggregation, history, retention and benchmarking."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session as DB

from builderlens.analysis.rubric import Observation
from builderlens.profile.report import build_from_parts
from builderlens.redaction import redact_text

from . import models as m, settings
from .crypto import seal, unseal
from .payload import ReportIn


def _get_or_add(db: DB, model, **keys):
    row = db.scalar(select(model).filter_by(**keys))
    if row is None:
        row = model(**keys)
        db.add(row)
        db.flush()
    return row


def ingest(db: DB, user: m.User, data: ReportIn) -> tuple[m.ReportSnapshot, bool]:
    run = db.scalar(select(m.AnalysisRun).filter_by(user_id=user.id, client_report_id=data.report_id))
    if run:
        return db.scalar(select(m.ReportSnapshot).filter_by(run_id=run.id)), False
    # Redact again server-side: a modified or outdated client must not store secrets.
    rows = [{**s.model_dump(mode="json"), "repo": redact_text(s.repo)} for s in data.sessions]
    repo_of = {r["key"]: r["repo"] for r in rows}
    observations = [o.model_copy(update={"note": redact_text(o.note), "excerpt": redact_text(o.excerpt), "repo": repo_of[o.session_key]})
                    for o in data.checked_observations()]
    phrases = [{"phrase": redact_text(p.phrase), "sessions": p.sessions} for p in data.metrics.recurring_phrases] if data.excerpts_included else []
    report = {
        "report_id": data.report_id, "created_at": data.created_at, "analysis_version": data.analysis_version,
        "rubric_version": data.rubric_version, "input_digest": data.input_digest, "method": data.method.model_dump(),
        "excerpts_included": data.excerpts_included, "demo": data.demo,
        **build_from_parts(rows, observations, phrases),
    }
    if data.narrative:
        report["narrative"] = data.narrative.model_dump()
    created = datetime.fromisoformat(data.created_at)
    run = m.AnalysisRun(user_id=user.id, client_report_id=data.report_id, analysis_version=data.analysis_version,
                        rubric_version=data.rubric_version, analyzer=data.method.analyzer, input_digest=data.input_digest,
                        demo=data.demo, created_at=created)
    db.add(run)
    db.flush()
    snap = m.ReportSnapshot(user_id=user.id, run_id=run.id, payload_encrypted=seal(report))
    db.add(snap)
    db.flush()

    repos = {p: _get_or_add(db, m.Repository, user_id=user.id, path=p) for p in set(repo_of.values())}
    agents = {a: _get_or_add(db, m.CodingAgent, name=a) for a in {r["agent"] for r in rows}}
    by_session: dict[str, list[Observation]] = {}
    for o in observations:
        by_session.setdefault(o.session_key, []).append(o)
    for r in rows:
        session = m.CodingSession(user_id=user.id, run_id=run.id, repository_id=repos[r["repo"]].id,
                                  agent_id=agents[r["agent"]].id, key=r["key"], started_at=r["started_at"])
        db.add(session)
        db.flush()
        obs = by_session.get(r["key"], [])
        db.add(m.SessionMetrics(session_id=session.id, data=r))
        db.add(m.SessionAnalysis(session_id=session.id, method=data.method.analyzer, signals=sorted(o.signal for o in obs)))
        excerpts = {}
        for o in obs:
            db.add(m.EvidenceReference(session_id=session.id, signal=o.signal, event_seqs=o.refs, strength=o.strength, note=o.note))
            if o.excerpt and o.refs:
                excerpts.setdefault(o.refs[0], o.excerpt)
        for seq, text in excerpts.items():
            db.add(m.NormalizedEvent(session_id=session.id, seq=seq, excerpt_encrypted=seal(text)))
    for dim, d in report["dimensions"].items():
        db.add(m.DimensionScore(report_id=snap.id, dimension=dim, score=d["score"], confidence=d["confidence"]))
    for p in report["patterns"]:
        db.add(m.BehavioralPattern(report_id=snap.id, signal=p["signal"], sessions=p["sessions"]))
    for rank in ("primary", "secondary"):
        a = report["archetypes"][rank]
        if a:
            db.add(m.Archetype(report_id=snap.id, archetype=a["id"], rank=rank, fit=a["fit"]))
    for rec in report["recommendations"]:
        db.add(m.Recommendation(report_id=snap.id, signal=rec["signal"], observed=rec["observed"], action=rec["action"],
                                success_criterion=rec["success_criterion"]))
    if data.excerpts_included:
        db.add(m.ConsentRecord(user_id=user.id, kind="upload_excerpts", granted=True, subject_id=snap.id))
    db.commit()
    return snap, True


def snapshots(db: DB, user_id: str) -> list[m.ReportSnapshot]:
    return list(db.scalars(select(m.ReportSnapshot).join(m.AnalysisRun, m.ReportSnapshot.run_id == m.AnalysisRun.id)
                           .where(m.ReportSnapshot.user_id == user_id).order_by(m.AnalysisRun.created_at, m.ReportSnapshot.id)))


def aggregate_report(db: DB, user_id: str) -> dict | None:
    """Sessions seen in several snapshots count once, using their latest analysis.
    Demonstration snapshots never mix with real ones."""
    reports = [unseal(s.payload_encrypted) for s in snapshots(db, user_id)]
    if any(not r["demo"] for r in reports):
        reports = [r for r in reports if not r["demo"]]
    if not reports:
        return None
    rows, observations, phrases = {}, {}, []
    for r in reports:
        by_key: dict[str, list] = {}
        for o in r["observations"]:
            by_key.setdefault(o["session_key"], []).append(Observation(**o))
        for row in r["sessions"]:
            rows[row["key"]] = row
            observations[row["key"]] = by_key.get(row["key"], [])
        phrases = r["metrics"].get("recurring_phrases") or phrases
    latest = reports[-1]
    out = {k: latest[k] for k in ("analysis_version", "rubric_version", "method", "demo", "created_at")}
    out["snapshot_count"] = len(reports)
    out["excerpts_included"] = any(r["excerpts_included"] for r in reports)
    out["mixed_methods"] = len({r["method"]["analyzer"] for r in reports}) > 1
    if latest.get("narrative"):
        out["narrative"] = latest["narrative"]
    out.update(build_from_parts(list(rows.values()), [o for v in observations.values() for o in v], phrases))
    return out


def recompute_profile(db: DB, user_id: str):
    report = aggregate_report(db, user_id)
    existing = db.get(m.BuilderProfile, user_id)
    if report is None:
        if existing:
            db.delete(existing)
    elif existing:
        existing.payload_encrypted, existing.updated_at = seal(report), m.now()
    else:
        db.add(m.BuilderProfile(user_id=user_id, payload_encrypted=seal(report)))
    db.commit()


def profile(db: DB, user_id: str) -> dict | None:
    row = db.get(m.BuilderProfile, user_id)
    if row is None:
        recompute_profile(db, user_id)
        row = db.get(m.BuilderProfile, user_id)
    return unseal(row.payload_encrypted) if row else None


def history(db: DB, user_id: str) -> list[dict]:
    out = []
    for s in snapshots(db, user_id):
        r = unseal(s.payload_encrypted)
        models = r["metrics"]["models"]
        total = sum(models.values()) or 1
        out.append({"id": s.id, "created_at": r["created_at"], "analyzer": r["method"]["analyzer"], "demo": r["demo"],
                    "sessions": r["metrics"]["sessions"], "shared": s.share_id, "planned_share": r["metrics"]["planned_share"],
                    "test_runs_per_session": round(r["metrics"]["test_runs"] / max(r["metrics"]["sessions"], 1), 2),
                    "scores": {k: d["score"] for k, d in r["dimensions"].items()},
                    "habits": {h["id"]: h["rate"] for h in r.get("habits", [])},
                    "patterns": [p["signal"] for p in r["patterns"]],
                    "model_shares": {k: round(v / total, 3) for k, v in list(models.items())[:5]}})
    return out


def delete_report(db: DB, user_id: str, snapshot_id: str) -> bool:
    snap = db.get(m.ReportSnapshot, snapshot_id)
    if not snap or snap.user_id != user_id:
        return False
    db.execute(delete(m.AnalysisRun).where(m.AnalysisRun.id == snap.run_id))  # cascades
    db.execute(delete(m.Repository).where(m.Repository.user_id == user_id, ~select(m.CodingSession.id)
                                          .where(m.CodingSession.repository_id == m.Repository.id).exists()))
    db.commit()
    recompute_profile(db, user_id)
    return True


def apply_retention(db: DB, user: m.User):
    if not user.retention_days:
        return
    cutoff = datetime.now(timezone.utc) - timedelta(days=user.retention_days)
    old = db.scalars(select(m.ReportSnapshot.id).where(m.ReportSnapshot.user_id == user.id, m.ReportSnapshot.created_at < cutoff)).all()
    for snapshot_id in old:
        delete_report(db, user.id, snapshot_id)


def shared_view(report: dict) -> dict:
    """What a share link exposes: no repository names, sessions, excerpts, notes or phrases."""
    m_ = report["metrics"]
    return {
        "demo": report["demo"], "created_at": report["created_at"], "analyzer": report["method"]["analyzer"],
        "metrics": {k: m_[k] for k in ("sessions", "repositories", "active_days", "agents", "models")},
        "dimensions": {k: {x: d[x] for x in ("label", "score", "status", "confidence", "strengths")} for k, d in report["dimensions"].items()},
        "habits": [{x: h[x] for x in ("id", "label", "chances", "done", "rate")} for h in report.get("habits", [])],
        "archetypes": {"status": report["archetypes"]["status"], **{
            rank: ({x: a[x] for x in ("name", "description", "fit")} if (a := report["archetypes"][rank]) else None)
            for rank in ("primary", "secondary")}},
    }


def benchmarks(db: DB, user: m.User, agent: str | None, language: str | None, experience: str | None) -> dict:
    """Medians over opted-in developers. Withheld entirely below the minimum cohort size."""
    need = settings.BENCHMARK_MIN_USERS
    if not user.benchmark_opt_in:
        return {"available": False, "reason": "You have not opted in.", "minimum_cohort": need}
    query = select(m.BuilderProfile).join(m.User, m.User.id == m.BuilderProfile.user_id).where(m.User.benchmark_opt_in.is_(True))
    if experience:
        query = query.where(m.User.experience_level == experience)
    cohort = []
    for p in db.scalars(query):
        r = unseal(p.payload_encrypted)
        if r["demo"] or (agent and agent not in r["metrics"]["agents"]) or (language and language not in r["metrics"]["languages"]):
            continue
        cohort.append(r)
    if len(cohort) < need:
        return {"available": False, "reason": "Not enough opted-in developers in this cohort yet.", "minimum_cohort": need}
    medians = {}
    for dim in cohort[0]["dimensions"]:
        values = sorted(r["dimensions"][dim]["score"] for r in cohort if r["dimensions"][dim]["score"] is not None)
        if len(values) >= need:
            mid = len(values) // 2
            medians[dim] = values[mid] if len(values) % 2 else (values[mid - 1] + values[mid]) / 2
    return {"available": True, "cohort_size": len(cohort) - len(cohort) % 10, "medians": medians}
