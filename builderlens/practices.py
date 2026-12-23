"""Habits measured per chance: for each session where a habit applied, did it happen, and who
prompted it. Facts come from recorded events; only the "who asked" part reads wording."""
from __future__ import annotations

import re

from .metrics import own_words
from .schema import Event, Session

# id: (dimension, label, what counts as a chance, what counts as done)
PRACTICES: dict[str, tuple[str, str, str, str]] = {
    "plan": ("planning", "Planned before a large change", "5 or more code files changed",
             "A plan was recorded before the first code edit."),
    "verify": ("engineering", "Checked the work after the last edit", "Code changed",
               "A test, build, lint or app preview ran after the last code edit."),
    "tests": ("engineering", "Ran tests when code changed", "Code changed", "Tests ran after the first code edit."),
    "recover": ("execution", "Got failing checks passing", "A test, build or lint failed",
                "The last failure was followed by a passing run of the same kind."),
    "commit": ("execution", "Committed the work", "Code changed in a git project",
               "A commit or pull request succeeded after the first code edit."),
}

_TESTS = r"(?:run|add|write|update)\b[^.\n]{0,40}\btests?\b|\bpytest\b|\bnpm test\b|\btest (?:it|this|that|everything)\b|\btest[- ]first\b|\btdd\b|\btests? (?:must |should )?pass"
ASKS = {
    "tests": re.compile(rf"(?i)({_TESTS})"),
    "verify": re.compile(rf"(?i)({_TESTS}|\bverify (?:that|it\b|your|the|changes|with|by|before)|make sure (?:it|this|that)[^.\n]{{0,20}}(?:works|runs|builds|passes)|check (?:it|that it) (?:works|builds|runs)|run the build|\blint\b|type[- ]?check|in the browser)"),
    "plan": re.compile(r"(?i)(\bplan\b[^.\n]{0,20}(?:first|before)|(?:make|write|give me) a plan|propose (?:a|an|the) (?:plan|approach|design)|before (?:you )?(?:implement|cod|writ|edit)|plan mode)"),
    "commit": re.compile(r"(?i)\b(commit|push (?:it|this|the)|open a pr|create a pr|pull request|ship it)\b"),
}
CHECK_TAGS = {"test", "build", "lint"}
APP_CHECK_RE = re.compile(r"(?i)(claude_browser|claude-in-chrome|simulator|playwright|preview_|screenshot|read_lints)")
NOT_CODE = (".md", ".mdx", ".txt", ".rst", ".log")
SCRATCH = ("/tmp/", "/private/", "/var/folders/", "/.claude/")
LARGE_CHANGE_FILES = 5


def is_code_edit(e: Event, repo: str = "") -> bool:
    """A change to project code. Notes, and scratch files outside the project, are not."""
    if e.kind != "file_edit" or not e.path or e.path.lower().endswith(NOT_CODE):
        return False
    path = e.path.replace("~/", "/home/")
    if repo and path.startswith(repo + "/"):
        path = path[len(repo):]
    return "/.claude/worktrees/" in path or not any(part in path for part in SCRATCH)


def session_practices(s: Session, standing: set[str] | None = None, git: bool | None = None) -> dict:
    """{practice: {done, by}} for the practices this session gave a chance for. `standing` holds
    practices the project's instruction files ask for; `git` is False for a folder without git."""
    if s.prompt_only:
        return {}
    standing = standing or set()
    edits = [e for e in s.events if is_code_edit(e, s.repo)]
    checks = [e for e in s.events if e.kind == "command" and CHECK_TAGS & set(e.tags)]
    out: dict[str, dict] = {}

    def record(practice: str, hit: Event | None):
        by = None
        if hit is not None and practice in ASKS:
            asked = any(p.seq < hit.seq and ASKS[practice].search(own_words(p.text)) for p in s.prompts())
            by = "asked" if asked else "rules" if practice in standing else "unprompted"
        out[practice] = {"done": hit is not None, "by": by}

    if edits:
        first, last = edits[0].seq, edits[-1].seq
        looks = [e for e in s.events if e.kind == "tool_call" and e.tool and APP_CHECK_RE.search(e.tool)]
        record("verify", next((e for e in [*checks, *looks] if e.seq > last), None))
        record("tests", next((e for e in checks if "test" in e.tags and e.seq > first), None))
        if git is not False:
            record("commit", next((e for e in s.events if e.seq > first and e.success and {"commit", "pr"} & set(e.tags)), None))
        if len({e.path for e in edits}) >= LARGE_CHANGE_FILES:
            record("plan", next((e for e in s.events if e.kind == "plan" and e.seq < first), None))
    failures = [e for e in checks if e.success is False]
    if failures:
        bad = failures[-1]
        record("recover", next((e for e in checks if e.seq > bad.seq and e.success and set(e.tags) & set(bad.tags)), None))
    return out
