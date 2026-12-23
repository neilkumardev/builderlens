# Architecture

```
transcripts (read-only)
  -> adapters/          one parser per agent -> Session/Event (schema.py)
  -> redaction.py       secrets, emails, home paths, env-file commands
  -> metrics.py         measured statistics
  -> analysis/          heuristic.py (offline) or model_analyzer.py (opt-in) -> Observation
  -> profile/           scoring, patterns, archetypes, recommendations -> report JSON
  -> CLI push -> server/ (FastAPI, SQLAlchemy, Postgres) -> web/ (Next.js)
```

Analysis runs on the developer's machine. The server never receives raw transcripts.

## Habit rates
`practices.py` turns each session into yes/no facts, only where the habit applied; `outcomes.py`
reads instruction files and git logs on the developer's machine and returns a flag per habit and a
one-word outcome per session. `profile/habits.py` aggregates them, on the CLI and the server alike.

## Scoring
Rules alone produce no 0-100 score; the formula below applies to model observations.
Analyzers only emit observations against a fixed rubric (`analysis/rubric.py`), each citing event
numbers. Scores are arithmetic over them: at most one observation per signal per session,
`100 * (positive + 1.5) / (positive + negative + 3)` weighted by strength. A dimension needs five
observations from three sessions, else it has no score. Confidence reflects number of sessions,
coverage and repository diversity, discounted for rules-only evidence.

## Prompt injection
Transcript text is sent JSON-encoded as untrusted data. A model cannot set a score: unknown signals
and citations of events outside the request are dropped, strength is clamped, the final narrative
sees only validated aggregates, and nothing from a transcript is ever executed. A persuaded model
could still report a wrong but valid signal; the evidence links are there so you can check.

## Pipeline behaviour
Sessions are split into ~12k-token chunks and run in parallel. Each validated reply is cached by a
hash of provider, model, prompt version, rubric version and content, which gives deduplication and
resume-after-interruption. SDK retries handle transient errors. `--max-usd` reserves an estimate
before each request. Repository and cross-project synthesis is deterministic aggregation; only the
short narrative is model-written.

## Reproducibility
Reports record analysis version, rubric version, analyzer and a digest of the redacted input.
Rule analysis is deterministic. Model output is not; the cache preserves the exact replies used.

## Server
Snapshots are immutable. The aggregate profile dedupes sessions across snapshots (latest wins), is
recomputed with the same scoring code, and is derived data. The server recomputes every aggregate
from uploaded session rows and observations, and redacts again. Session rows themselves are the
client's own claim, so shared reports are self-reported. Profile recomputation uses RQ when
`REDIS_URL` is set. Retention is applied at upload and when settings are saved, not on a timer.

Tables: users, consent_records, analysis_runs, report_snapshots, repositories, coding_agents,
sessions, session_metrics, session_analyses, normalized_events, evidence_references,
builder_profiles, dimension_scores, behavioral_patterns, archetypes, recommendations.
