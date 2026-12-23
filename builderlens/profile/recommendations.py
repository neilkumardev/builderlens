"""Recommendations grounded in the developer's own recurring behaviour and baselines."""
from __future__ import annotations

# signal -> (why it matters, concrete change, success criterion template)
ADVICE = {
    "unverified_change": ("Unchecked edits surface later, when the context that produced them is gone.",
                          "End each request that changes code with the exact command that proves it works, and ask the agent to run it.",
                          "Bring sessions with unverified changes from {pct}% to under {target}% over your next 20 sessions."),
    "leaves_failure": ("A session that stops on a failing check hands the next one an unknown state.",
                       "Before closing a session, either make the check pass or have the agent write down the failure and next hypothesis.",
                       "Sessions ending on a failing check drop from {pct}% to under {target}%."),
    "vague_prompt": ("Without a referent the agent guesses, which costs another round.",
                     "When something is broken, paste what you did, what you expected and what happened before asking for a fix.",
                     "Sessions containing vague requests fall from {pct}% to under {target}%."),
    "correction_loop": ("Repeated 'no, still wrong' turns rarely add information the agent can use.",
                        "After the second failed attempt, stop and restate the problem with a failing example, or ask the agent to list hypotheses first.",
                        "No more than {target}% of sessions reach a third consecutive correction (now {pct}%)."),
    "underspecified_start": ("A thin opening request moves the specification into the correction phase.",
                             "Open with goal, constraints and done-condition, three lines are enough.",
                             "Corrections after a short opening fall from {pct}% of sessions to under {target}%."),
    "file_churn": ("Many edits to one file without a check suggest trial and error.",
                   "Ask for a test or reproduction before the next edit once a file has been changed three times.",
                   "Sessions with heavy churn drop from {pct}% to under {target}%."),
    "scope_creep": ("Stacking unrelated work makes review and rollback harder.",
                    "Keep a 'next' list and start a fresh session for each new item.",
                    "Sessions with stacked additions fall from {pct}% to under {target}%."),
}
# Practices worth adding when a positive signal is rare.
MISSING = {
    "plan_before_code": ("Agreeing the approach first catches wrong turns before they are expensive.",
                         "For work touching more than one file, ask for a short plan and approve it before edits."),
    "runs_tests": ("Tests are the cheapest feedback the agent can use without you.",
                   "Ask the agent to add or run a test with each behaviour change."),
    "reproduces_first": ("A reproduced failure tells you when the bug is actually fixed.",
                         "Introduce a failing test before attempting a fix, then track whether debugging iterations decrease."),
}


# habit -> (signal, why, concrete change, related evidence signal)
HABIT_ADVICE = {
    "verify": ("unverified_change", *ADVICE["unverified_change"][:2], "unverified_change"),
    "tests": ("runs_tests", *MISSING["runs_tests"], "unverified_change"),
    "recover": ("leaves_failure", *ADVICE["leaves_failure"][:2], "leaves_failure"),
    "plan": ("plan_before_code", *MISSING["plan_before_code"], "unplanned_broad_change"),
    "commit": ("commit", "Uncommitted work is easy to lose and hard to review or roll back.",
               "Ask for a commit once the checks pass, before starting the next thing.", None),
}
GOOD_ENOUGH = 0.8


def from_habits(measured: list[dict], observations) -> list[dict]:
    out = []
    for h in measured:
        if h["rate"] is None or h["rate"] >= GOOD_ENOUGH:
            continue
        signal, why, action, related = HABIT_ADVICE[h["id"]]
        pct = round(h["rate"] * 100)
        out.append({"signal": signal, "dimension": h["dimension"],
                    "observed": f"{h['label']} {h['done']} of {h['chances']} times ({pct}%).",
                    "evidence": [o.model_dump() for o in observations if o.signal == related][:3], "why": why, "action": action,
                    "success_criterion": f"Reach at least {min(pct + 25, 90)}% over your next 20 chances.", "priority": 1 - h["rate"]})
    return sorted(out, key=lambda r: (-r["priority"], r["signal"]))


def recommend(patterns: list[dict], metrics: dict, observations, measured: list[dict]) -> list[dict]:
    if all(o.method == "rules" for o in observations):  # advise only on what was counted, not on wording
        return from_habits(measured, observations)
    n = metrics["sessions"] - metrics.get("prompt_only_sessions", 0)
    out = []
    for p in patterns:
        if p["signal"] not in ADVICE or p["share"] < 0.1:
            continue
        why, action, criterion = ADVICE[p["signal"]]
        pct = round(p["share"] * 100)
        out.append({"signal": p["signal"], "dimension": p["dimension"],
                    "observed": f"{p['label']} in {p['sessions']} of {p['out_of']} sessions ({pct}%).",
                    "evidence": p["examples"], "why": why, "action": action,
                    "success_criterion": criterion.format(pct=pct, target=max(5, pct // 2)), "priority": p["share"]})
    edited = [o for o in observations if o.signal in ("verifies_after_edit", "unverified_change")]
    debugging = metrics["failed_commands"] >= 3
    for signal, (why, action) in MISSING.items():
        have = {o.session_key for o in observations if o.signal == signal}
        share = len(have) / max(n, 1)
        relevant = n >= 5 and share < 0.2 and (bool(edited) if signal != "reproduces_first" else debugging)
        if not relevant:
            continue
        pct = round(share * 100)
        out.append({"signal": signal, "dimension": {"plan_before_code": "planning"}.get(signal, "engineering"),
                    "observed": f"Seen in only {len(have)} of {n} sessions ({pct}%).",
                    "evidence": [o.model_dump() for o in edited[:3]], "why": why, "action": action,
                    "success_criterion": f"Appears in at least {pct + 25}% of your next 20 sessions.", "priority": 0.2 - share})
    return sorted(out, key=lambda r: (-r["priority"], r["signal"]))[:6]
