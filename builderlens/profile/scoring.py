"""Deterministic scoring over observations."""
from __future__ import annotations

from collections import defaultdict

from ..analysis.rubric import DIMENSIONS, KEYWORD_SIGNALS, SIGNALS, Observation, allowed_for_prompt_only
from ..practices import PRACTICES

MIN_SESSIONS = 3
# Rules alone never make a 0-100 score. Where habits can be counted per chance, those rates replace it.
RATE_DIMENSIONS = {d for d, *_ in PRACTICES.values()}
MIN_OBSERVATIONS = 5
PRIOR = 3.0  # pseudo-weight pulling thin evidence towards 50


def score_dimensions(observations: list[Observation], total_sessions: int, action_sessions: int | None = None) -> dict:
    out = {}
    for dim, label in DIMENSIONS.items():
        obs = [o for o in observations if SIGNALS[o.signal][0] == dim]
        pos = sum(o.strength for o in obs if SIGNALS[o.signal][1] > 0)
        neg = sum(o.strength for o in obs if SIGNALS[o.signal][1] < 0)
        sessions = {o.session_key for o in obs}
        enough = len(sessions) >= MIN_SESSIONS and len(obs) >= MIN_OBSERVATIONS
        unscorable = bool(obs) and all(o.method == "rules" for o in obs)
        enough = enough and not unscorable
        confidence = 0.0
        if obs:
            volume = min(1.0, len(sessions) / 20)
            visible = action_sessions if action_sessions is not None and dim in ("planning", "execution", "engineering") else total_sessions
            coverage = min(1.0, len(sessions) / max(visible, 1))
            diversity = min(1.0, len({o.repo for o in obs}) / 3)
            confidence = 0.55 * volume + 0.25 * min(1.0, coverage) + 0.20 * diversity
            if all(o.method == "rules" for o in obs):
                confidence *= 0.7  # keyword and event rules cannot read intent
        by_signal = defaultdict(list)
        for o in obs:
            by_signal[o.signal].append(o)

        def behaviours(polarity):
            rows = [{"signal": s, "label": SIGNALS[s][2], "sessions": len(v)} for s, v in by_signal.items() if SIGNALS[s][1] == polarity]
            return sorted(rows, key=lambda r: (-r["sessions"], r["signal"]))[:4]

        evidence = sorted(obs, key=lambda o: (-o.strength, o.ts or "", o.session_key, o.signal))
        out[dim] = {
            "label": label,
            "score": round(100 * (pos + PRIOR / 2) / (pos + neg + PRIOR)) if enough else None,
            "status": "scored" if enough else ("rates_only" if dim in RATE_DIMENSIONS else "needs_model_analysis") if unscorable else "insufficient_evidence",
            "confidence": round(confidence, 2), "observations": len(obs), "sessions_with_evidence": len(sessions),
            "strengths": behaviours(1), "improvements": behaviours(-1),
            "evidence": [o.model_dump() for o in _balanced(evidence, 12)],
        }
    return out


def _balanced(obs: list[Observation], n: int) -> list[Observation]:
    """Show both supporting and counter evidence."""
    pos = [o for o in obs if SIGNALS[o.signal][1] > 0]
    neg = [o for o in obs if SIGNALS[o.signal][1] < 0]
    take_neg = neg[: max(n // 2, n - len(pos))]
    return pos[: n - len(take_neg)] + take_neg


def patterns(observations: list[Observation], total_sessions: int, action_sessions: int | None = None) -> list[dict]:
    groups = defaultdict(list)
    for o in observations:
        groups[o.signal].append(o)
    rows = []
    for signal, obs in groups.items():
        sessions = {o.session_key for o in obs}
        if len(sessions) < 3:
            continue
        dim, polarity, label, definition = SIGNALS[signal]
        months = defaultdict(set)
        for o in obs:
            if o.ts:
                months[o.ts[:7]].add(o.session_key)
        base = action_sessions if action_sessions is not None and not allowed_for_prompt_only(signal) else total_sessions
        rows.append({"signal": signal, "dimension": dim, "polarity": polarity, "label": label, "definition": definition,
                     "guess": signal in KEYWORD_SIGNALS and all(o.method == "rules" for o in obs),
                     "sessions": len(sessions), "share": round(len(sessions) / max(base, 1), 3), "out_of": base,
                     "repositories": len({o.repo for o in obs}), "first_seen": min((o.ts for o in obs if o.ts), default=None),
                     "by_month": [{"month": m, "sessions": len(v)} for m, v in sorted(months.items())],
                     "examples": [o.model_dump() for o in obs[:4]]})
    return sorted(rows, key=lambda r: (-r["sessions"], r["signal"]))
