"""Configurable archetype classification. Edit archetypes.json (or pass your own) to tune it."""
from __future__ import annotations

import json
from pathlib import Path

from ..analysis.rubric import SIGNALS, Observation, allowed_for_prompt_only

CONFIG = Path(__file__).with_name("archetypes.json")

LABELS = {"planned_share": "sessions that began with a plan", "unplanned_share": "sessions started without a plan",
          "short_prompt_share": "sessions with short prompts", "parallel_share": "sessions overlapping another",
          "multi_agent": "more than one coding agent used (1 = yes)", "clarification_rate": "prompts asking how or why",
          "low_intervention_share": "sessions with no correction or interrupt", "commands_per_prompt": "agent actions per prompt"}


def features(metrics: dict, rows: list[dict], observations: list[Observation]) -> dict:
    n = max(len(rows), 1)
    full = [r for r in rows if not r.get("prompt_only")]
    acted = max(len(full), 1)
    out = {
        "planned_share": metrics["planned_share"], "unplanned_share": round(1 - metrics["planned_share"], 3),
        "short_prompt_share": round(sum(r["avg_prompt_words"] < 25 for r in rows) / n, 3),
        "parallel_share": round(metrics["parallel_sessions"] / n, 3),
        "multi_agent": int(len(metrics["agents"]) > 1),
        "clarification_rate": round(metrics["clarification_requests"] / max(metrics["prompts"], 1), 3),
        "low_intervention_share": round(sum(not (r["corrections"] or r["interrupts"] or r["redirections"]) for r in full) / acted, 3),
        "commands_per_prompt": round(metrics["tool_calls"] / max(sum(r["prompts"] for r in full), 1), 2),
    }
    for signal in SIGNALS:
        base = n if allowed_for_prompt_only(signal) else acted
        out[f"signal:{signal}"] = round(len({o.session_key for o in observations if o.signal == signal}) / base, 3)
    return out


def classify(values: dict, sessions: int, config: Path = CONFIG) -> dict:
    cfg = json.loads(config.read_text())
    if sessions < cfg["min_sessions"]:
        return {"status": "insufficient_evidence", "needed_sessions": cfg["min_sessions"], "primary": None, "secondary": None, "all": []}
    ranked = []
    for a in cfg["archetypes"]:
        total = sum(w for _, _, w in a["features"])
        fit = sum(min(1.0, values.get(f, 0) / target) * w for f, target, w in a["features"]) / total
        evidence = [{"feature": f, "label": LABELS.get(f) or f"sessions showing '{SIGNALS[f[7:]][2].lower()}'",
                     "value": values.get(f, 0), "target": target} for f, target, _ in a["features"]]
        ranked.append({"id": a["id"], "name": a["name"], "description": a["description"], "fit": round(fit, 2), "evidence": evidence})
    ranked.sort(key=lambda r: (-r["fit"], r["id"]))
    primary = ranked[0] if ranked and ranked[0]["fit"] >= cfg["primary_threshold"] else None
    secondary = ranked[1] if primary and len(ranked) > 1 and ranked[1]["fit"] >= cfg["secondary_threshold"] else None
    return {"status": "classified" if primary else "no_clear_archetype", "primary": primary, "secondary": secondary, "all": ranked}
