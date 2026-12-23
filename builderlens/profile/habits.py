"""Roll per-session habit facts up into rates, months and outcomes."""
from __future__ import annotations

from collections import Counter

from ..practices import PRACTICES

MIN_CHANCES = 5     # below this a percentage says more than the data does
MIN_COMPARE = 10    # judged sessions needed on each side before comparing outcomes
JUDGED = ("held", "reworked", "reverted")


def _rework(rows: list[dict]) -> dict:
    judged = [r for r in rows if r.get("outcome") in JUDGED]
    return {"judged": len(judged), "reworked": sum(r["outcome"] != "held" for r in judged)}


def summarize(rows: list[dict]) -> list[dict]:
    out = []
    for pid, (dimension, label, chance, done_when) in PRACTICES.items():
        had = [r for r in rows if pid in (r.get("practices") or {})]
        if not had:
            continue
        done = [r for r in had if r["practices"][pid]["done"]]
        missed = [r for r in had if not r["practices"][pid]["done"]]
        months: dict[str, list[int]] = {}
        for r in had:
            if r["started_at"]:
                month = months.setdefault(r["started_at"][:7], [0, 0])
                month[0] += r["practices"][pid]["done"]
                month[1] += 1
        with_it, without = _rework(done), _rework(missed)
        out.append({
            "id": pid, "dimension": dimension, "label": label, "chance": chance, "done_when": done_when,
            "chances": len(had), "done": len(done),
            "rate": round(len(done) / len(had), 3) if len(had) >= MIN_CHANCES else None,
            "by": dict(Counter(r["practices"][pid]["by"] for r in done if r["practices"][pid]["by"])),
            "by_month": [{"month": m, "done": d, "chances": c} for m, (d, c) in sorted(months.items())],
            "missed": [r["key"] for r in sorted(missed, key=lambda r: r["started_at"] or "", reverse=True)[:8]],
            "rework": {"done": with_it, "missed": without} if min(with_it["judged"], without["judged"]) >= MIN_COMPARE else None,
        })
    return out


def outcomes(rows: list[dict]) -> dict:
    counts = Counter(r.get("outcome") for r in rows if r.get("outcome"))
    return {**{k: counts[k] for k in (*JUDGED, "too_recent")}, "judged": sum(counts[k] for k in JUDGED)}
