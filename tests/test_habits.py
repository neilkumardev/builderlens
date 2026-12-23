import os
import subprocess
from datetime import datetime, timedelta, timezone

from builderlens import outcomes
from builderlens.analysis import heuristic
from builderlens.metrics import own_words
from builderlens.practices import session_practices
from builderlens.profile import habits
from builderlens.schema import Event, Session

START = datetime(2026, 3, 1, 12, tzinfo=timezone.utc)


def session(*events, repo="/r", **kw):
    for i, e in enumerate(events):
        e.ts = START + timedelta(minutes=i)
    return Session(agent="codex", session_id="s", repo=repo, source_path="x", events=list(events), **kw).finalize()


def prompt(text):
    return Event(kind="prompt", text=text)


def edit(path="app.py"):
    return Event(kind="file_edit", path=path)


def run(tag, ok=True):
    return Event(kind="command", text=tag, tags=[tag], success=ok)


def test_no_chance_means_no_entry():
    assert session_practices(session(prompt("explain this"))) == {}
    assert session_practices(session(prompt("fix the docs"), edit("README.md"))) == {}
    assert session_practices(session(prompt("x"), edit(), prompt_only=True)) == {}


def test_check_before_the_last_edit_does_not_count():
    got = session_practices(session(prompt("change it"), edit(), run("test"), edit()))
    assert got["verify"]["done"] is False and got["tests"]["done"] is True


def test_credit_says_who_asked():
    events = lambda text: (prompt(text), edit(), run("test"))
    assert session_practices(session(*events("add a flag and run the tests")))["tests"]["by"] == "asked"
    assert session_practices(session(*events("add a flag")), {"tests"})["tests"]["by"] == "rules"
    assert session_practices(session(*events("add a flag")))["tests"]["by"] == "unprompted"
    late = session(prompt("add a flag"), edit(), run("test"), prompt("run the tests"))
    assert session_practices(late)["tests"]["by"] == "unprompted"


def test_recovery_and_large_change():
    broken = session(prompt("x"), run("test", False), edit(), run("build"))
    assert session_practices(broken)["recover"]["done"] is False  # a build does not settle a failing test
    assert session_practices(session(prompt("x"), run("test", False), edit(), run("test")))["recover"]["done"] is True
    wide = [edit(f"m{i}.py") for i in range(5)]
    assert session_practices(session(prompt("x"), *wide))["plan"]["done"] is False
    assert session_practices(session(prompt("x"), Event(kind="plan"), *[e.model_copy() for e in wide]))["plan"]["done"] is True


def test_pasted_material_is_not_read_as_your_words():
    pasted = '<pasted_content id="a1">Protect user privacy and permissions. Skip it for now.</pasted_content id="a1">'
    assert own_words(f"{pasted}\nbuild this") == "build this"
    assert own_words("> users said\nwhy?\n```\nsecurity\n```") == "why?"
    obs = heuristic.analyze_session(session(prompt(pasted)))
    assert not {"security_awareness", "user_focus", "scope_control"} & {o.signal for o in obs}


def test_rates_need_enough_chances():
    rows = [{"key": str(i), "started_at": "2026-03-01", "practices": {"verify": {"done": i < 3, "by": "asked" if i < 3 else None}},
             "outcome": "held"} for i in range(4)]
    [h] = habits.summarize(rows)
    assert (h["done"], h["chances"], h["rate"], h["by"], h["rework"]) == (3, 4, None, {"asked": 3}, None)
    assert habits.outcomes(rows)["judged"] == 4


def test_git_outcomes(tmp_path):
    repo = tmp_path / "proj"
    repo.mkdir()

    def git(*args, at=START):
        env = {**os.environ, "GIT_AUTHOR_DATE": at.isoformat(), "GIT_COMMITTER_DATE": at.isoformat()}
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                               "-C", str(repo), *args], env=env, check=True, capture_output=True, text=True).stdout

    def commit(name, message, at):
        (repo / name).write_text(message)
        git("add", name, at=at)
        git("commit", "-m", message, at=at)

    git("init", "-q")
    s = session(prompt("add it"), edit(str(repo / "app.py")), repo=str(repo))
    now = START + timedelta(days=30)

    def outcome(at=now):
        return outcomes.context([s], tmp_path, now=at)["codex:s"]["outcome"]

    assert outcome() is None  # nothing committed
    commit("app.py", "add feature", START + timedelta(minutes=5))
    assert outcome() == "held" and outcome(START + timedelta(days=2)) == "too_recent"
    commit("other.py", "fix unrelated thing", START + timedelta(days=1))
    assert outcome() == "held"
    commit("app.py", "fix crash in feature", START + timedelta(days=2))
    assert outcome() == "reworked"
    assert outcomes.context([s], tmp_path, use_git=False, now=now)["codex:s"] == {"standing": set(), "git": None, "outcome": None}
    (repo / "AGENTS.md").write_text("<!-- BEGIN:x -->\nrun the tests\n<!-- END:x -->\nVerify at node_modules.")
    assert outcomes.context([s], tmp_path, now=now)["codex:s"]["standing"] == set()  # tool-written text is not a rule
    (repo / "AGENTS.md").write_text("Always run the tests before finishing.")
    assert "tests" in outcomes.context([s], tmp_path, now=now)["codex:s"]["standing"]


def test_revert_is_noticed():
    s = session(prompt("x"), edit("app.py"))
    commits = [{"sha": "aaa", "at": START + timedelta(minutes=2), "subject": "add", "body": "", "files": {"app.py"}},
               {"sha": "bbb", "at": START + timedelta(days=1), "subject": 'Revert "add"', "body": "This reverts commit aaa.", "files": {"app.py"}}]
    assert outcomes.judge(s, outcomes.Path("/r"), commits, START + timedelta(days=30)) == "reverted"
