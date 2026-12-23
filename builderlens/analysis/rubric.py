"""The fixed behavioural rubric. Analyzers may only report these signals; scores are computed
from them deterministically, so neither a model nor a transcript can set a score directly."""
from __future__ import annotations

from pydantic import BaseModel

RUBRIC_VERSION = "1"
DIMENSIONS = {"planning": "Planning", "steering": "Steering", "execution": "Execution",
              "engineering": "Engineering", "product": "Product instinct"}

# id: (dimension, polarity, label, definition)
SIGNALS: dict[str, tuple[str, int, str, str]] = {
    "plan_before_code": ("planning", 1, "Plans before editing", "A plan or design step happens before the first code change."),
    "scoped_spec": ("planning", 1, "Writes scoped specifications", "The opening request states constraints, structure or acceptance conditions."),
    "decomposes_work": ("planning", 1, "Breaks work into steps", "The developer splits the work into explicit steps or phases."),
    "unplanned_broad_change": ("planning", -1, "Makes broad changes without a plan", "Many files are changed with no plan or specification beforehand."),
    "underspecified_start": ("planning", -1, "Starts underspecified", "A terse opening request leads to later corrections."),
    "specific_prompt": ("steering", 1, "Gives concrete direction", "Requests name files, symbols, behaviour or constraints."),
    "course_correction": ("steering", 1, "Corrects course explicitly", "The developer notices drift and redirects with a concrete alternative."),
    "delegates_work": ("steering", 1, "Delegates to sub-agents", "Work is delegated to sub-agents or parallel tasks."),
    "vague_prompt": ("steering", -1, "Gives vague direction", "Short requests with no concrete referent ('fix it', 'still broken')."),
    "correction_loop": ("steering", -1, "Falls into correction loops", "Three or more corrective prompts without new information."),
    "reaches_checkpoint": ("execution", 1, "Finishes at a checkpoint", "The session ends with a successful commit, PR or passing check."),
    "recovers_from_errors": ("execution", 1, "Recovers from failures", "A failing command or check is later made to pass."),
    "leaves_failure": ("execution", -1, "Leaves failures unresolved", "The last check in the session failed."),
    "file_churn": ("execution", -1, "Re-edits the same file repeatedly", "One file is edited many times without an intervening passing check."),
    "runs_tests": ("engineering", 1, "Runs tests", "Automated tests are executed."),
    "verifies_after_edit": ("engineering", 1, "Verifies changes", "A test, build or type check runs after the last code edit."),
    "reproduces_first": ("engineering", 1, "Reproduces before fixing", "A failing check is observed before the fix is attempted."),
    "security_awareness": ("engineering", 1, "Considers security", "The developer raises authentication, secrets, validation or privacy."),
    "unverified_change": ("engineering", -1, "Ships changes unverified", "Code is edited and no test, build or check runs afterwards."),
    "user_focus": ("product", 1, "Anchors on users", "Decisions are argued from user needs or experience."),
    "scope_control": ("product", 1, "Controls scope", "The developer defers, cuts or prioritises scope deliberately."),
    "integrates_feedback": ("product", 1, "Feeds observations back", "Observed behaviour or user feedback is brought back into the request."),
    "scope_creep": ("product", -1, "Expands scope mid-task", "Unrelated additions are stacked onto unfinished work."),
}

# The offline rules read these from wording, so they are shown as guesses to check, not as findings.
KEYWORD_SIGNALS = {"scoped_spec", "decomposes_work", "underspecified_start", "specific_prompt", "course_correction",
                   "vague_prompt", "correction_loop", "security_awareness", "user_focus", "scope_control",
                   "integrates_feedback", "scope_creep"}

# Visible only when the session records what the agent did.
ACTION_SIGNALS = {"plan_before_code", "unplanned_broad_change", "delegates_work", "reaches_checkpoint", "recovers_from_errors",
                  "leaves_failure", "file_churn", "runs_tests", "verifies_after_edit", "reproduces_first", "unverified_change"}


def allowed_for_prompt_only(signal: str) -> bool:
    """Prompt-only sessions cannot show actions, and could only ever flatter planning."""
    return signal not in ACTION_SIGNALS and SIGNALS[signal][0] != "planning"


class Observation(BaseModel):
    signal: str
    session_key: str
    repo: str
    refs: list[int]          # event seq numbers inside the session
    strength: int = 2        # 1 weak .. 3 strong
    note: str = ""           # what was observed
    excerpt: str = ""        # redacted, shared only when the user opts in
    method: str = "rules"    # "rules" or "model:<id>"
    ts: str | None = None
