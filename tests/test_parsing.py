import hashlib
import json
import sqlite3

from builderlens.adapters import codex
from builderlens.adapters import ADAPTERS
from builderlens.discovery import load_sessions
from builderlens.metrics import parallel_sessions, session_metrics


def files(home):
    return {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in home.rglob("*") if p.is_file()}


def test_all_three_agents_parse_and_sources_are_untouched(demo_home):
    before = files(demo_home)
    sessions, stats = load_sessions(demo_home)
    assert files(demo_home) == before
    assert {s.agent for s in sessions} == {"claude-code", "codex", "cursor"}
    assert len(sessions) == 36 and stats["failed_files"] == 0
    for s in sessions:
        kinds = {e.kind for e in s.events}
        assert {"prompt", "file_edit"} <= kinds, s.key
        assert s.repo.startswith("/demo/projects/") and s.started_at


def test_test_outcomes_and_commits_match_across_agents(demo_home):
    for s in load_sessions(demo_home)[0]:
        m = session_metrics(s)
        first = s.prompts()[0].text
        if "Reproduce it with a failing test" in first:
            assert (m["test_runs"], m["failed_test_runs"], m["debug_cycles"], m["commits"]) == (2, 1, 1, 1), s.key
        if first == "make the button blue":
            assert (m["prompts"], m["file_edits"], m["corrections"], m["test_runs"]) == (4, 4, 1, 0), s.key


def test_filters(demo_home):
    repo = "/demo/projects/search-service"
    only, _ = load_sessions(demo_home, agents=["codex"], repos=[repo])
    assert only and all(s.agent == "codex" and s.repo == repo for s in only)


def test_malformed_and_duplicate_sessions(tmp_path):
    good = {"type": "user", "timestamp": "2026-01-01T00:00:00Z", "cwd": "/r", "message": {"role": "user", "content": "add a test for `x`"}}
    for folder, lines in (("a", [json.dumps(good), "{broken", "[1,2]", ""]), ("b", [json.dumps(good)])):
        p = tmp_path / ".claude" / "projects" / folder / "same.jsonl"
        p.parent.mkdir(parents=True)
        p.write_text("\n".join(lines))
    sessions, stats = load_sessions(tmp_path)
    assert len(sessions) == 1 and stats["duplicates"] == 1 and stats["malformed_lines"] == 2


def test_harness_messages_are_not_counted_as_prompts(tmp_path):
    def rec(content, **extra):
        return {"type": "user", "timestamp": "2026-01-01T00:00:00Z", "cwd": "/r", "message": {"role": "user", "content": content}, **extra}

    rows = [rec("<system-reminder>injected</system-reminder>"), rec("meta", isMeta=True), rec("summary", isCompactSummary=True),
            rec("done", origin={"kind": "task-notification"}), rec("sub-agent brief", isSidechain=True),
            rec("<system-reminder>x</system-reminder>real request")]
    p = tmp_path / "s.jsonl"
    p.write_text("\n".join(map(json.dumps, rows)))
    [session] = ADAPTERS["claude-code"].parse(p)
    assert [e.text for e in session.prompts()] == ["real request"]


def test_missing_data_stays_unknown(tmp_path):
    p = tmp_path / "s.jsonl"
    p.write_text(json.dumps({"type": "user", "message": {"role": "user", "content": "hi"}}))
    [session] = ADAPTERS["claude-code"].parse(p)
    m = session_metrics(session)
    assert m["started_at"] is None and m["active_minutes"] == 0 and session.repo == "unknown"


def test_parallel_uses_bursts_not_session_span():
    resumed = {"key": "a", "bursts": [["2026-01-01T09:00", "2026-01-01T09:10"], ["2026-01-05T09:00", "2026-01-05T09:10"]]}
    between = {"key": "b", "bursts": [["2026-01-03T09:00", "2026-01-03T09:10"]]}
    assert parallel_sessions([resumed, between]) == 0
    assert parallel_sessions([resumed, {"key": "c", "bursts": [["2026-01-01T09:05", "2026-01-01T09:20"]]}]) == 2


def test_history_recovers_sessions_without_transcripts(tmp_path):
    root = tmp_path / ".claude"
    (root / "projects" / "p").mkdir(parents=True)
    (root / "projects" / "p" / "kept.jsonl").write_text(json.dumps(
        {"type": "user", "timestamp": "2026-01-01T00:00:00Z", "cwd": "/w/kept", "message": {"role": "user", "content": "hello there"}}))
    (root / "history.jsonl").write_text("\n".join(json.dumps({"display": d, "sessionId": s, "project": p, "timestamp": 1767225600000}) for d, s, p in (
        ("duplicate of the transcript", "kept", "/w/kept"), ("/clear", "gone", "/w/old"), ("add login to `auth.py`", "gone", "/w/old"))) + "\n" + json.dumps(
        {"display": "see [Pasted text #1 +2 lines]", "sessionId": "gone", "project": "/w/old", "timestamp": 1767225600001,
         "pastedContents": {"1": {"content": "Traceback: boom"}}}))
    sessions = {s.session_id: s for s in load_sessions(tmp_path)[0]}
    assert set(sessions) == {"kept", "gone"}
    assert not sessions["kept"].prompt_only
    old = sessions["gone"]
    assert old.prompt_only and old.repo == "/w/old" and [e.text for e in old.events] == ["add login to `auth.py`", "see Traceback: boom"]


def test_gemini_project_is_recovered_from_touched_files(tmp_path):
    digest = hashlib.sha256(b"/w/game").hexdigest()
    p = tmp_path / ".gemini" / "tmp" / digest / "chats" / "session-1.json"
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps({"sessionId": "g1", "projectHash": digest, "messages": [
        {"type": "user", "timestamp": "2026-01-01T00:00:00Z", "content": "run the tests"},
        {"type": "gemini", "model": "m", "content": "ok", "toolCalls": [
            {"name": "replace", "args": {"file_path": "/w/game/src/a.py"}, "status": "success"},
            {"name": "run_shell_command", "args": {"command": "pytest"}, "status": "error"}]}]}))
    [s] = load_sessions(tmp_path)[0]
    assert (s.agent, s.repo) == ("gemini-cli", "/w/game")
    assert [(e.kind, e.success) for e in s.events[2:]] == [("file_edit", True), ("command", False)]


def test_cursor_uses_the_real_workspace_and_old_codex_cwd(tmp_path):
    db = tmp_path / ".config/Cursor/User/globalStorage/state.vscdb"
    db.parent.mkdir(parents=True)
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE cursorDiskKV (key TEXT PRIMARY KEY, value BLOB)")
    con.execute("INSERT INTO cursorDiskKV VALUES ('composerData:c', '{}')")
    con.execute("INSERT INTO cursorDiskKV VALUES ('bubbleId:c:1', ?)", (json.dumps(
        {"type": 1, "text": "hi", "workspaceProjectDir": "/h/.cursor/projects/x", "workspaceUris": ["file:///w/real%20app"]}),))
    con.commit()
    con.close()
    old = tmp_path / ".codex/sessions/r.jsonl"
    old.parent.mkdir(parents=True)
    old.write_text(json.dumps({"type": "message", "role": "user", "content": [
        {"type": "input_text", "text": "<environment_context><cwd>/w/old</cwd></environment_context>"},
        {"type": "input_text", "text": "fix the bug"}]}))
    assert sorted(s.repo for s in load_sessions(tmp_path)[0]) == ["/w/old", "/w/real app"]


def test_codex_database_threads(tmp_path):
    root = tmp_path / ".codex"
    root.mkdir()
    state = sqlite3.connect(root / "state_5.sqlite")
    state.execute("CREATE TABLE threads (id TEXT, source TEXT, thread_source TEXT, cwd TEXT, git_branch TEXT, model TEXT)")
    state.executemany("INSERT INTO threads VALUES (?,?,?,?,?,?)", [
        ("t1", "vscode", "user", "/w/app", "main", "gpt-x"),
        ("g1", '{"subagent":{"other":"guardian"}}', "guardian_review", "/w/app", None, "codex-auto-review")])
    state.commit()
    state.close()
    hist = sqlite3.connect(root / "thread_history_1.sqlite")
    hist.execute("CREATE TABLE thread_turns (thread_id TEXT, turn_id TEXT, status TEXT)")
    hist.execute("CREATE TABLE thread_items (thread_id TEXT, turn_id TEXT, rollout_ordinal INT, item_json TEXT, created_at_ms INT)")
    hist.execute("INSERT INTO thread_turns VALUES ('t1', 'a', 'interrupted')")
    items = [{"type": "userMessage", "content": [{"type": "text", "text": "# Files mentioned by the user:\n## a.py\n## My request for Codex:\nfix the bug"}]},
             {"type": "commandExecution", "command": "/bin/bash -lc 'pytest -q'", "exitCode": 1},
             {"type": "fileChange", "status": "completed", "changes": [{"path": "/w/app/a.py"}]}]
    for tid in ("t1", "g1"):
        hist.executemany("INSERT INTO thread_items VALUES (?,?,?,?,?)",
                         [(tid, "a", i, json.dumps(item), 1767225600000 + i) for i, item in enumerate(items)])
    hist.commit()
    hist.close()
    [s] = load_sessions(tmp_path)[0]
    assert (s.session_id, s.repo, s.branch) == ("t1", "/w/app", "main")
    assert [e.kind for e in s.events] == ["prompt", "command", "file_edit", "interrupt"]
    assert s.events[0].text == "fix the bug"
    assert s.events[1].tags == ["test"] and s.events[1].success is False and s.events[1].model == "gpt-x"


def test_codex_wrappers_are_reduced_to_the_developers_words():
    block = lambda text: codex._text([{"type": "text", "text": text}])
    assert block('<send_user_message_question_reply>[{"question":"Which db?","answer":"sqlite"}]</send_user_message_question_reply>') == "sqlite"
    assert block("<in-app-browser-context>x</in-app-browser-context>\n## My request:\nfix it") == "fix it"
    assert "rename this" in block("# Diff comments:\n## User Comment 1\nrename this\n## My request:\n")
    assert codex.CHAT_FOLDER_RE.sub(r"\1", "/h/Documents/Codex/2026-01-01/hi") == "/h/Documents/Codex"
