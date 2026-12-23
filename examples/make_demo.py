"""Generate SYNTHETIC transcripts in each agent's on-disk format under examples/demo_home.

    python examples/make_demo.py
    builderlens analyze --home examples/demo_home --include-excerpts
"""
from __future__ import annotations

import json
import random
import shutil
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPOS = ["/demo/projects/invoice-app", "/demo/projects/search-service", "/demo/projects/mobile-client"]
START = datetime(2026, 9, 1, 9, tzinfo=timezone.utc)

# Each scenario is a list of steps: (kind, payload, ok)
SCENARIOS = {
    "planned": [
        ("prompt", "Plan first: add CSV export to `reports/export.py`. It must stream rows, never load the whole table, and users need a progress message.\n- add the endpoint\n- add tests\n- update the docs", None),
        ("plan", "", None), ("edit", "reports/export.py", True), ("edit", "tests/test_export.py", True),
        ("cmd", "pytest tests/test_export.py", True), ("prompt", "For now skip XLSX, only do CSV. Make sure auth is checked on the endpoint.", None),
        ("edit", "api/routes.py", True), ("cmd", "pytest -q", True), ("cmd", "git commit -am 'CSV export'", True),
    ],
    "debug": [
        ("prompt", "The search for `customer_id` returns duplicates when I tried it with two tenants. Reproduce it with a failing test before changing search/query.py.", None),
        ("edit", "tests/test_query.py", True), ("cmd", "pytest tests/test_query.py", False), ("edit", "search/query.py", True),
        ("cmd", "pytest tests/test_query.py", True), ("cmd", "git commit -am 'dedupe results'", True),
    ],
    "quick": [
        ("prompt", "make the button blue", None), ("edit", "src/Button.tsx", True),
        ("prompt", "no, still wrong", None), ("edit", "src/Button.tsx", True), ("prompt", "also add a dark mode", None),
        ("edit", "src/theme.ts", True), ("prompt", "also a settings screen", None), ("edit", "src/Settings.tsx", True),
    ],
    "stuck": [
        ("prompt", "fix it", None), ("edit", "search/index.py", True), ("cmd", "pytest -q", False),
        ("prompt", "no, still broken", None), ("edit", "search/index.py", True), ("cmd", "pytest -q", False),
    ],
    "review": [
        ("prompt", "Why does the onboarding flow drop users on step 2? Look at `src/onboarding/Step.tsx` and explain before editing anything.", None),
        ("delegate", "map the onboarding events", None), ("prompt", "Instead of a modal, use an inline form so users don't lose their place.", None),
        ("edit", "src/onboarding/Step.tsx", True), ("cmd", "npm run test", True), ("cmd", "npm run build", True),
    ],
}
WEIGHTS = (["planned"] * 4) + (["debug"] * 3) + (["quick"] * 4) + (["stuck"] * 2) + ["review"] * 2


def stamp(t: datetime) -> str:
    return t.isoformat().replace("+00:00", "Z")


def claude(home: Path, repo: str, sid: str, t: datetime, steps, model: str):
    rows = []

    def rec(kind, content, **extra):
        nonlocal t
        t += timedelta(seconds=40)
        msg = {"role": kind, "content": content}
        if kind == "assistant":
            msg.update(model=model, id=f"m{len(rows)}", usage={"input_tokens": 900, "output_tokens": 200})
        rows.append({"type": kind, "timestamp": stamp(t), "cwd": repo, "sessionId": sid, "message": msg, **extra})

    for i, (kind, value, ok) in enumerate(steps):
        tid = f"t{i}"
        if kind == "prompt":
            rec("user", [{"type": "text", "text": value}])
            rec("assistant", [{"type": "text", "text": "Working on it."}])
            continue
        name, args = {"edit": ("Edit", {"file_path": f"{repo}/{value}"}), "cmd": ("Bash", {"command": value}),
                      "plan": ("ExitPlanMode", {}), "delegate": ("Agent", {"description": value})}[kind]
        rec("assistant", [{"type": "tool_use", "id": tid, "name": name, "input": args}])
        rec("user", [{"type": "tool_result", "tool_use_id": tid, "content": "synthetic", "is_error": ok is False}])
    path = home / ".claude" / "projects" / repo.replace("/", "-") / f"{sid}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def codex(home: Path, repo: str, sid: str, t: datetime, steps, model: str):
    rows = [{"timestamp": stamp(t), "type": "session_meta", "payload": {"session_id": sid, "cwd": repo}},
            {"timestamp": stamp(t), "type": "turn_context", "payload": {"model": model}}]

    def rec(kind, payload):
        nonlocal t
        t += timedelta(seconds=40)
        rows.append({"timestamp": stamp(t), "type": kind, "payload": payload})

    for i, (kind, value, ok) in enumerate(steps):
        if kind == "prompt":
            rec("response_item", {"type": "message", "role": "user", "content": [{"type": "input_text", "text": value}]})
        elif kind == "edit":
            rec("response_item", {"type": "custom_tool_call", "name": "apply_patch", "call_id": f"c{i}", "input": f"*** Begin Patch\n*** Update File: {value}\n*** End Patch"})
            rec("response_item", {"type": "custom_tool_call_output", "call_id": f"c{i}", "output": "Exit code: 0"})
        elif kind == "cmd":
            rec("response_item", {"type": "function_call", "name": "exec_command", "call_id": f"c{i}", "arguments": json.dumps({"cmd": value})})
            rec("response_item", {"type": "function_call_output", "call_id": f"c{i}", "output": f"Process exited with code {0 if ok else 1}"})
        elif kind == "plan":
            rec("response_item", {"type": "function_call", "name": "update_plan", "call_id": f"c{i}", "arguments": "{}"})
    path = home / ".codex" / "sessions" / f"{t:%Y/%m/%d}" / f"rollout-{sid}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def cursor(con: sqlite3.Connection, repo: str, sid: str, t: datetime, steps, model: str):
    headers = []
    for i, (kind, value, ok) in enumerate(steps):
        t += timedelta(seconds=40)
        bid = f"b{i}"
        bubble = {"type": 1 if kind == "prompt" else 2, "text": value if kind == "prompt" else "", "createdAt": stamp(t),
                  "workspaceUris": [f"file://{repo}"], "modelInfo": {"modelName": model}}
        if kind != "prompt":
            name, args = {"edit": ("edit_file_v2", {"relativeWorkspacePath": value}), "cmd": ("run_terminal_command_v2", {"command": value}),
                          "plan": ("todo_write", {}), "delegate": ("task_v2", {})}[kind]
            bubble["toolFormerData"] = {"name": name, "params": json.dumps(args), "status": "completed" if ok is not False else "error"}
        headers.append({"bubbleId": bid, "type": bubble["type"]})
        con.execute("INSERT INTO cursorDiskKV VALUES (?, ?)", (f"bubbleId:{sid}:{bid}", json.dumps(bubble)))
    con.execute("INSERT INTO cursorDiskKV VALUES (?, ?)", (f"composerData:{sid}", json.dumps(
        {"composerId": sid, "createdAt": int(t.timestamp() * 1000), "fullConversationHeadersOnly": headers})))


def build(home: Path, sessions: int = 36, seed: int = 7) -> Path:
    rng = random.Random(seed)
    if home.exists():
        if not (home / ".builderlens-demo").exists():
            raise SystemExit(f"refusing to overwrite {home}: it is not a demo folder")
        shutil.rmtree(home)
    home.mkdir(parents=True)
    (home / ".builderlens-demo").write_text("synthetic data\n")
    db = home / "Library/Application Support/Cursor/User/globalStorage/state.vscdb"
    db.parent.mkdir(parents=True)
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE cursorDiskKV (key TEXT PRIMARY KEY, value BLOB)")
    for n in range(sessions):
        t = START + timedelta(days=n * 2, hours=rng.randrange(8))
        steps = SCENARIOS[rng.choice(WEIGHTS)]
        repo, sid = rng.choice(REPOS), f"demo-{n:03d}"
        agent = rng.choice(["claude"] * 3 + ["codex"] * 2 + ["cursor"])
        if agent == "claude":
            claude(home, repo, sid, t, steps, "claude-sonnet-5-6")
        elif agent == "codex":
            codex(home, repo, sid, t, steps, "demo-codex-model")
        else:
            cursor(con, repo, sid, t, steps, "demo-cursor-model")
    con.commit()
    con.close()
    return home


if __name__ == "__main__":
    print(build(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "demo_home"))
