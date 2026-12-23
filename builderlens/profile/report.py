"""Assemble a self-describing, reproducible report from redacted sessions."""
from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone

from .. import ANALYSIS_VERSION
from ..analysis.rubric import RUBRIC_VERSION, Observation
from ..metrics import aggregate, recurring_phrases, session_metrics
from ..practices import session_practices
from ..schema import Session
from . import archetypes, habits, recommendations, scoring


def build_from_parts(rows: list[dict], observations: list[Observation], phrases: list[dict]) -> dict:
    """Pure function of session metric rows and observations: used by the CLI and by the
    server when it aggregates several historical reports."""
    rows = sorted(rows, key=lambda r: (r["started_at"] or "", r["key"]))
    observations = sorted(observations, key=lambda o: (o.session_key, o.signal))
    metrics = aggregate(rows)
    metrics["recurring_phrases"] = phrases
    full = len(rows) - metrics["prompt_only_sessions"]
    dims = scoring.score_dimensions(observations, len(rows), full)
    pats = scoring.patterns(observations, len(rows), full)
    repos = []
    for repo in sorted({r["repo"] for r in rows}):
        sub = [r for r in rows if r["repo"] == repo]
        sub_obs = [o for o in observations if o.repo == repo]
        repo_dims = scoring.score_dimensions(sub_obs, len(sub), sum(not r.get("prompt_only") for r in sub))
        repos.append({"repo": repo, "metrics": aggregate(sub), "habits": habits.summarize(sub),
                      "dimensions": {k: {x: v[x] for x in ("label", "score", "status", "confidence")} for k, v in repo_dims.items()}})
    repos.sort(key=lambda r: -r["metrics"]["sessions"])
    measured = habits.summarize(rows)
    return {
        "metrics": metrics, "habits": measured, "outcomes": habits.outcomes(rows), "dimensions": dims, "patterns": pats,
        "archetypes": archetypes.classify(archetypes.features(metrics, rows, observations), len(rows)),
        "recommendations": recommendations.recommend(pats, metrics, observations, measured),
        "repositories": repos, "sessions": rows,
        "observations": [o.model_dump() for o in observations],
    }


def build_report(sessions: list[Session], observations: list[Observation], method: dict, include_excerpts: bool = False,
                 demo: bool = False, context: dict[str, dict] | None = None) -> dict:
    """`sessions` must already be redacted. `context` comes from outcomes.context()."""
    if not include_excerpts:
        observations = [o.model_copy(update={"excerpt": ""}) for o in observations]
    context = context or {}
    rows = []
    for s in sessions:
        c = context.get(s.key, {})
        rows.append({**session_metrics(s), "practices": session_practices(s, c.get("standing"), c.get("git")),
                     "outcome": c.get("outcome")})
    phrases = recurring_phrases(sessions) if include_excerpts else []
    digest = hashlib.sha256("".join(sorted(s.key + s.digest() for s in sessions)).encode()).hexdigest()
    report = {
        "report_id": str(uuid.uuid4()), "created_at": datetime.now(timezone.utc).isoformat(),
        "analysis_version": ANALYSIS_VERSION, "rubric_version": RUBRIC_VERSION, "input_digest": digest,
        "method": method, "excerpts_included": include_excerpts, "demo": demo,
        **build_from_parts(rows, observations, phrases),
    }
    return report
