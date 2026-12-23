"""Deterministic metrics computed directly from normalized events. Nothing here is model-inferred."""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from pathlib import PurePosixPath

from .schema import Event, Session

IDLE_CAP_SECONDS = 300  # gaps longer than this do not count as active time
BURST_GAP_SECONDS = 900

CORRECTION_RE = re.compile(r"(?i)^\s*(no\b|nope\b|wrong\b|not (?:that|quite|what)|that(?:'s| is) (?:not|wrong|incorrect)|you (?:broke|missed|didn't|forgot)|undo\b|revert\b|still (?:not|broken|failing|doesn't|the same)|(?:it|this|that) (?:still )?(?:doesn'?t|does not|isn'?t) work)")
REDIRECT_RE = re.compile(r"(?i)\b(instead|actually,|rather than|let'?s not|don'?t (?:do|add|change|touch|use)|stop\b|change of plan|scrap that)\b")
CLARIFY_RE = re.compile(r"(?i)^\s*(why\b|how (?:does|do|is|did)\b|what (?:does|is|did|happens)\b|explain\b|can you (?:explain|clarify))")
PLAN_RE = re.compile(r"(?i)\b(plan(?: first| before)|make a plan|design (?:first|doc|the)|architecture|before (?:you )?(?:implement|cod|writ)|propose (?:a|an|the)|step[- ]by[- ]step|phase \d|implementation sequence|trade-?offs?)\b")
CONSTRAINT_RE = re.compile(r"(?i)\b(must(?: not)?|should(?: not)?|never|always|only|without|constraint|requirement|acceptance|done when|success criteri|edge case|backwards? compat|make sure|ensure)\b")
PATHISH_RE = re.compile(r"(?:[\w\-.]+/[\w\-./]+|\b[\w\-]+\.(?:py|ts|tsx|js|jsx|go|rs|swift|java|rb|md|json|ya?ml|sql|css|html|toml)\b|`[^`\n]+`|\b[a-z]+_[a-z_]+\b|\b[a-z]+[A-Z]\w+\b)")
LIST_RE = re.compile(r"(?m)^\s*(?:[-*]|\d+[.)])\s+\S")
STOPWORDS = set("the a an and or of to in on for with is are be it this that i we you me my can please could would should do make sure now then also just have has not use add".split())
LANGUAGES = {".py": "Python", ".ts": "TypeScript", ".tsx": "TypeScript", ".js": "JavaScript", ".jsx": "JavaScript", ".go": "Go", ".rs": "Rust",
             ".swift": "Swift", ".java": "Java", ".kt": "Kotlin", ".rb": "Ruby", ".c": "C", ".cpp": "C++", ".cs": "C#", ".sql": "SQL", ".css": "CSS", ".html": "HTML"}

# Material the developer attached rather than wrote.
PASTED_RE = re.compile(r"<pasted_content\b[^>]*>.*?(?:</pasted_content\b[^>]*>|\Z)|```.*?(?:```|\Z)|^[ \t]*>[^\n]*$", re.S | re.M)
LONG_PROMPT, LONG_PROMPT_KEPT = 2000, 600


def own_words(text: str) -> str:
    """The part of a prompt to read for intent. Very long prompts are mostly pasted, so only
    their opening counts."""
    text = PASTED_RE.sub(" ", text)
    return (text[:LONG_PROMPT_KEPT] if len(text) > LONG_PROMPT else text).strip()


def specificity(prompt: str) -> int:
    """0-4: names concrete artefacts, states constraints, has structure, has enough context."""
    return sum((bool(PATHISH_RE.search(prompt)), bool(CONSTRAINT_RE.search(prompt)),
                bool(LIST_RE.search(prompt)), len(prompt.split()) >= 25))


def is_failed_check(e: Event) -> bool:
    return e.kind == "command" and e.success is False and bool({"test", "build", "lint"} & set(e.tags))


def active_seconds(session: Session) -> float:
    ts = [e.ts for e in session.events if e.ts]
    return sum(min((b - a).total_seconds(), IDLE_CAP_SECONDS) for a, b in zip(ts, ts[1:]) if b >= a)


def bursts(session: Session) -> list[list[str]]:
    """Continuous stretches of work, so a session resumed days later is not one long span."""
    out: list[list] = []
    for ts in sorted(e.ts for e in session.events if e.ts):
        if out and (ts - out[-1][1]).total_seconds() <= BURST_GAP_SECONDS:
            out[-1][1] = ts
        else:
            out.append([ts, ts])
    return [[a.isoformat(), b.isoformat()] for a, b in out]


def session_metrics(s: Session) -> dict:
    prompts = s.prompts()
    cmds = [e for e in s.events if e.kind == "command"]
    edits = [e for e in s.events if e.kind == "file_edit"]
    tests = [e for e in cmds if "test" in e.tags]
    models = Counter(e.model for e in s.events if e.model and e.kind != "prompt")
    sequence = [e.model for e in s.events if e.model and not e.sidechain]
    cycles, failed = 0, False
    recovered = failures = 0
    for e in s.events:
        if "test" in e.tags and e.success is False:
            failed = True
        elif "test" in e.tags and e.success and failed:
            cycles, failed = cycles + 1, False
    for i, e in enumerate(cmds):
        if e.success is False:
            failures += 1
            recovered += any(n.success and (set(n.tags) & set(e.tags) or n.text.split()[:2] == e.text.split()[:2]) for n in cmds[i + 1:])
    first_edit = next((e.seq for e in s.events if e.kind == "file_edit"), None)
    planned = any(e.kind == "plan" and (first_edit is None or e.seq < first_edit) for e in s.events) or bool(prompts and PLAN_RE.search(own_words(prompts[0].text)))
    langs = Counter(LANGUAGES[PurePosixPath(e.path).suffix.lower()] for e in edits if e.path and PurePosixPath(e.path).suffix.lower() in LANGUAGES)
    return {
        "key": s.key, "agent": s.agent, "repo": s.repo, "prompt_only": s.prompt_only,
        "started_at": s.started_at.isoformat() if s.started_at else None,
        "ended_at": s.ended_at.isoformat() if s.ended_at else None,
        "bursts": bursts(s),
        "active_minutes": round(active_seconds(s) / 60, 1),
        "prompts": len(prompts),
        "avg_prompt_words": round(sum(len(p.text.split()) for p in prompts) / len(prompts), 1) if prompts else 0,
        "avg_specificity": round(sum(specificity(p.text) for p in prompts) / len(prompts), 2) if prompts else 0,
        "responses": sum(e.kind == "response" for e in s.events),
        "tool_calls": sum(e.kind not in ("prompt", "response", "interrupt") for e in s.events),
        "commands": len(cmds), "failed_commands": failures, "recovered_commands": recovered,
        "file_edits": len(edits), "files_touched": len({e.path for e in edits if e.path}),
        "test_runs": len(tests), "failed_test_runs": sum(t.success is False for t in tests), "debug_cycles": cycles,
        "commits": sum("commit" in c.tags and c.success is True for c in cmds),
        "pull_requests": sum("pr" in c.tags and c.success is True for c in cmds),
        "corrections": sum(bool(CORRECTION_RE.search(own_words(p.text))) for p in prompts[1:]),
        "redirections": sum(bool(REDIRECT_RE.search(own_words(p.text)[:300])) for p in prompts[1:]),
        "clarification_requests": sum(bool(CLARIFY_RE.search(own_words(p.text))) for p in prompts),
        "interrupts": sum(e.kind == "interrupt" for e in s.events),
        "agent_questions": sum(e.kind == "question" for e in s.events),
        "delegations": sum(e.kind == "delegation" for e in s.events),
        "planned": planned, "models": dict(models),
        "model_switches": sum(a != b for a, b in zip(sequence, sequence[1:])),
        "languages": dict(langs), "input_tokens": s.input_tokens, "output_tokens": s.output_tokens,
    }


def recurring_phrases(sessions: list[Session], top: int = 12) -> list[dict]:
    seen: dict[str, set] = defaultdict(set)
    for s in sessions:
        for p in s.prompts():
            words = re.findall(r"[a-z']{2,}", own_words(p.text).lower())
            for gram in zip(words, words[1:], words[2:]):
                if sum(w not in STOPWORDS for w in gram) >= 2:
                    seen[" ".join(gram)].add(s.key)
    ranked = sorted(((len(v), k) for k, v in seen.items() if len(v) >= 3), key=lambda x: (-x[0], x[1]))
    return [{"phrase": k, "sessions": n} for n, k in ranked[:top]]


def parallel_sessions(rows: list[dict]) -> int:
    """Sessions actively worked on while another session was also active."""
    spans = sorted((a, b, r["key"]) for r in rows for a, b in r["bursts"])
    out, latest_end, latest_key = set(), "", None
    for start, end, key in spans:
        if start < latest_end and key != latest_key:
            out |= {key, latest_key}
        if end > latest_end:
            latest_end, latest_key = end, key
    return len(out)


def aggregate(rows: list[dict]) -> dict:
    """Roll session metrics up to any grouping (all, one repository, one agent)."""
    total = {k: sum(r[k] for r in rows) for k in (
        "prompts", "responses", "tool_calls", "commands", "failed_commands", "recovered_commands", "file_edits", "test_runs",
        "failed_test_runs", "debug_cycles", "commits", "pull_requests", "corrections", "redirections", "clarification_requests",
        "interrupts", "agent_questions", "delegations", "model_switches", "input_tokens", "output_tokens")}
    models: Counter = Counter()
    langs: Counter = Counter()
    days: Counter = Counter()
    hours: Counter = Counter()
    for r in rows:
        models.update(r["models"])
        langs.update(r["languages"])
        if r["started_at"]:
            days[r["started_at"][:10]] += 1
            hours[int(r["started_at"][11:13])] += 1
    n = len(rows)
    full = [r for r in rows if not r.get("prompt_only")]  # sessions that record what the agent did
    total.update(
        sessions=n, repositories=len({r["repo"] for r in rows}), agents=dict(Counter(r["agent"] for r in rows)),
        active_days=len(days), active_hours=round(sum(r["active_minutes"] for r in rows) / 60, 1),
        avg_prompt_words=round(sum(r["avg_prompt_words"] * r["prompts"] for r in rows) / max(total["prompts"], 1), 1),
        avg_specificity=round(sum(r["avg_specificity"] * r["prompts"] for r in rows) / max(total["prompts"], 1), 2),
        prompt_only_sessions=n - len(full),
        planned_share=round(sum(r["planned"] for r in full) / len(full), 3) if full else 0,
        parallel_sessions=parallel_sessions(rows),
        models=dict(models.most_common()), languages=dict(langs.most_common()),
        activity=[{"date": d, "sessions": c} for d, c in sorted(days.items())],
        start_hours_utc=[hours.get(h, 0) for h in range(24)])
    return total
