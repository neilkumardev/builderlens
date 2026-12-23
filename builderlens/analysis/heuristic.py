"""Local-only analyzer: transparent rules over events. No network access."""
from __future__ import annotations

import re
from collections import Counter

from ..metrics import CONSTRAINT_RE, CORRECTION_RE, LIST_RE, PLAN_RE, REDIRECT_RE, own_words, specificity
from ..schema import Event, Session
from .rubric import Observation, allowed_for_prompt_only

SECURITY_RE = re.compile(r"(?i)\b(security|authenticat|authori[sz]|secrets?\b|sanitiz|injection|encrypt|privacy|permission|vulnerab|rate limit|xss|csrf)")
USER_RE = re.compile(r"(?i)\b(users?\b|customers?|ux\b|user experience|onboarding|accessib|usability|confusing for)")
SCOPE_RE = re.compile(r"(?i)\b(mvp|for now|out of scope|later|not yet|skip|keep it (?:simple|small|minimal)|priorit|first version|only (?:the|do))\b")
FEEDBACK_RE = re.compile(r"(?i)\b(i (?:tried|tested|clicked|noticed|see|saw)|when i|feedback|users? (?:said|report|complain)|screenshot|it (?:shows|looks))\b")
CREEP_RE = re.compile(r"(?i)^\s*(also\b|oh and\b|and also\b|one more thing|while you'?re at it)")
STEPS_RE = re.compile(r"(?i)\b(step \d|phase \d|first,? .{0,200}\bthen\b)")


def _excerpt(e: Event) -> str:
    return " ".join((own_words(e.text) or e.text).split())[:200]


def analyze_session(s: Session) -> list[Observation]:
    out: list[Observation] = []

    def add(signal: str, events: list[Event], note: str, strength: int = 2):
        out.append(Observation(signal=signal, session_key=s.key, repo=s.repo, refs=[e.seq for e in events][:6], strength=strength,
                               note=note, excerpt=_excerpt(events[0]) if events else "",
                               ts=s.started_at.isoformat() if s.started_at else None))

    prompts = s.prompts()
    if not prompts:
        return out
    first = prompts[0]
    edits = [e for e in s.events if e.kind == "file_edit"]
    checks = [e for e in s.events if e.kind == "command" and {"test", "build", "lint"} & set(e.tags)]
    said = {p.seq: own_words(p.text) for p in prompts}  # what was typed, without pasted material
    corrections = [p for p in prompts[1:] if CORRECTION_RE.search(said[p.seq])]

    # Planning
    plans = [e for e in s.events if e.kind == "plan" and (not edits or e.seq < edits[0].seq)]
    if edits and (plans or PLAN_RE.search(said[first.seq])):
        add("plan_before_code", [plans[0] if plans else first], "A planning step preceded the first edit.")
    if specificity(first.text) >= 3:
        add("scoped_spec", [first], "Opening request states context and constraints.", 3 if specificity(first.text) == 4 else 2)
    if not plans and not PLAN_RE.search(said[first.seq]) and specificity(first.text) < 3:
        touched = {e.path for e in edits if e.path and not e.sidechain}
        if len(touched) >= 5:
            add("unplanned_broad_change", [first, edits[0]], f"{len(touched)} files were changed with no plan or scoped specification.")
    stepped = [p for p in prompts if len(LIST_RE.findall(p.text)) >= 3 or STEPS_RE.search(p.text)]
    if stepped:
        add("decomposes_work", stepped[:3], "Work is laid out as explicit steps.")
    if len(first.text.split()) < 8 and len(corrections) >= 2:
        add("underspecified_start", [first, *corrections], f"Opening request of {len(first.text.split())} words was followed by {len(corrections)} corrections.")

    # Steering
    concrete = [p for p in prompts if specificity(p.text) >= 2]
    if len(concrete) >= max(1, len(prompts) // 2):
        add("specific_prompt", concrete[:3], f"{len(concrete)} of {len(prompts)} requests were concrete.")
    vague = [p for p in prompts if len(p.text.split()) <= 4 and specificity(p.text) == 0 and re.search(r"(?i)\b(fix|broken|wrong|again|not working|doesn'?t work|it)\b", said[p.seq])]
    if vague:
        add("vague_prompt", vague[:3], f"{len(vague)} request(s) gave no concrete referent.", min(3, len(vague)))
    redirects = [p for p in prompts[1:] if REDIRECT_RE.search(said[p.seq][:300]) and specificity(said[p.seq]) >= 1]
    if redirects:
        add("course_correction", redirects[:3], "Redirected the agent with a concrete alternative.")
    run = 0
    for p in prompts[1:]:
        run = run + 1 if CORRECTION_RE.search(said[p.seq]) and specificity(said[p.seq]) <= 1 else 0
        if run == 3:
            add("correction_loop", corrections[:4], "Three consecutive corrections added little new information.", 3)
            break
    delegations = [e for e in s.events if e.kind == "delegation"]
    if delegations:
        add("delegates_work", delegations[:3], f"{len(delegations)} delegated task(s).")

    # Execution and engineering
    tests = [e for e in s.events if "test" in e.tags]
    if tests:
        add("runs_tests", tests[:3], f"{len(tests)} test run(s).", 3 if len(tests) >= 3 else 2)
    done = [e for e in s.events if e.success and {"commit", "pr", "test"} & set(e.tags)]
    if done and (not edits or done[-1].seq > edits[-1].seq):
        add("reaches_checkpoint", [done[-1]], "Ended on a successful commit, PR or test run.")
    fails = [e for e in s.events if e.kind == "command" and e.success is False and {"test", "build", "lint"} & set(e.tags)]
    recovered = [f for f in fails if any(c.success and set(c.tags) & set(f.tags) and c.seq > f.seq for c in checks)]
    if recovered:
        add("recovers_from_errors", recovered[:3], f"{len(recovered)} failing check(s) later passed.")
    if checks and checks[-1].success is False:
        add("leaves_failure", [checks[-1]], "The final check in the session failed.")
    if edits:
        after = [c for c in checks if c.seq > edits[-1].seq]
        if after:
            add("verifies_after_edit", [after[0]], "A check ran after the last edit.", 3 if "test" in after[0].tags else 2)
        elif any(e.path and not str(e.path).endswith((".md", ".txt")) for e in edits):
            add("unverified_change", [edits[-1]], f"{len(edits)} edit(s) with no check afterwards.")
        if fails and fails[0].seq < edits[-1].seq and "test" in fails[0].tags and recovered:
            add("reproduces_first", [fails[0]], "A failing test was observed before the fix.")
    streak: Counter = Counter()
    for e in s.events:
        if e.kind == "file_edit" and e.path:
            streak[e.path] += 1
            if streak[e.path] == 10:
                add("file_churn", [e], "One file was edited 10+ times without a passing check between.")
                break
        elif e.success and {"test", "build"} & set(e.tags):
            streak.clear()

    # Product instinct and security (language cues only; treated as lower confidence)
    for signal, rx, note in (("security_awareness", SECURITY_RE, "Raised a security concern."),
                             ("user_focus", USER_RE, "Framed a request around users."),
                             ("scope_control", SCOPE_RE, "Limited or prioritised scope."),
                             ("integrates_feedback", FEEDBACK_RE, "Fed an observation back into the work.")):
        hits = [p for p in prompts if rx.search(said[p.seq][:1500])]
        if hits and (signal != "scope_control" or CONSTRAINT_RE.search(hits[0].text) or len(hits[0].text) < 600):
            add(signal, hits[:3], note, 1)
    creep = [p for p in prompts[1:] if CREEP_RE.search(said[p.seq])]
    if len(creep) >= 2:
        add("scope_creep", creep[:3], f"{len(creep)} additions were stacked onto ongoing work.")
    return [o for o in out if allowed_for_prompt_only(o.signal)] if s.prompt_only else out
