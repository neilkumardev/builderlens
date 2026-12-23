"""builderlens command line."""
from __future__ import annotations

import json
import os
import webbrowser
from collections import Counter, defaultdict
from pathlib import Path
from typing import Optional

import httpx
import typer
from rich.console import Console
from rich.markup import escape
from rich.progress import Progress
from rich.table import Table

from . import outcomes
from .analysis import heuristic, model_analyzer
from .analysis.providers import ProviderError, make_provider
from .discovery import home_root, load_sessions, unsupported_agents
from .profile.report import build_report
from .redaction import redact_session, redact_text

app = typer.Typer(no_args_is_help=True, help="Local-first analytics for your AI coding sessions.")
console = Console()

Repo = typer.Option(None, "--repo", "-r", help="Limit to a repository (repeatable).")
Agent = typer.Option(None, "--agent", "-a", help="claude-code, codex, cursor or gemini-cli (repeatable).")
Days = typer.Option(None, "--days", help="Only sessions active in the last N days.")
Home = typer.Option(None, "--home", help="Read transcripts under another home folder (e.g. the demo data).")


def data_dir() -> Path:
    d = Path(os.environ.get("BUILDERLENS_DATA") or Path.home() / ".builderlens")
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    return d


def _write_private(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        fh.write(text)


def _config() -> dict:
    p = data_dir() / "config.json"
    return json.loads(p.read_text()) if p.exists() else {}


def _load(repo, agent, days, home):
    errors: list[str] = []
    sessions, stats = load_sessions(home, agent or None, repo or None, days, errors)
    for e in errors[:5]:
        console.print(f"[yellow]Could not parse[/] {escape(redact_text(e))}")
    return sessions, stats


def _inventory(sessions, stats, home):
    groups = defaultdict(list)
    for s in sessions:
        groups[(redact_text(s.repo), s.agent)].append(s)
    table = Table("Repository", "Agent", "Sessions", "Prompts", "From", "To")
    for (repo, agent), items in sorted(groups.items()):
        starts = [s.started_at for s in items if s.started_at]
        ends = [s.ended_at for s in items if s.ended_at]
        table.add_row(escape(repo), agent, str(len(items)), str(sum(len(s.prompts()) for s in items)),
                      str(min(starts).date()) if starts else "-", str(max(ends).date()) if ends else "-")
    console.print(table)
    console.print(f"{len(sessions)} sessions. Skipped: {stats['without_prompts']} without developer prompts, "
                  f"{stats['duplicates']} duplicates, {stats['failed_files']} unreadable files, {stats['malformed_lines']} malformed lines.")
    only = sum(s.prompt_only for s in sessions)
    if only:
        console.print(f"{only} of these are [bold]prompts only[/]: the transcript is gone and Claude Code's prompt history is all that "
                      "remains. They count towards activity and prompting, not planning, execution or engineering.")
    for name in unsupported_agents(home):
        console.print(f"[dim]{name} data found, but no parser for it yet.[/]")


@app.command()
def scan(repo: Optional[list[Path]] = Repo, agent: Optional[list[str]] = Agent, days: Optional[int] = Days, home: Optional[Path] = Home):
    """List what would be analysed. Reads transcripts, sends and saves nothing."""
    sessions, stats = _load(repo, agent, days, home)
    _inventory(sessions, stats, home)


@app.command()
def preview(repo: Optional[list[Path]] = Repo, agent: Optional[list[str]] = Agent, days: Optional[int] = Days, home: Optional[Path] = Home,
            lines: int = typer.Option(15, help="Redacted prompts to show.")):
    """Show redacted prompts exactly as an analyzer would see them."""
    sessions, _ = _load(repo, agent, days, home)
    counts: Counter = Counter()
    shown = 0
    for s in sessions:
        clean, c = redact_session(s)
        counts.update(c)
        for p in clean.prompts():
            if shown < lines:
                console.print(f"[dim]{s.agent}[/] {escape(' '.join(p.text.split())[:160])}")
                shown += 1
    console.print(f"Redactions across {len(sessions)} sessions: {dict(counts) or 'none matched'}")
    console.print("[dim]Redaction is pattern-based and can miss unusual secrets.[/]")


@app.command()
def analyze(
    repo: Optional[list[Path]] = Repo, agent: Optional[list[str]] = Agent, days: Optional[int] = Days, home: Optional[Path] = Home,
    local_only: bool = typer.Option(False, "--local-only", help="Force rule-based analysis; nothing leaves this machine."),
    provider: Optional[str] = typer.Option(None, help="anthropic or openai: sends redacted session text to that API."),
    model: Optional[str] = typer.Option(None, help="Model id (Anthropic default: claude-opus-5-6)."),
    max_usd: Optional[float] = typer.Option(None, "--max-usd", help="Stop sending requests past this estimated spend."),
    include_excerpts: bool = typer.Option(False, help="Store short redacted prompt excerpts in the report."),
    demo: bool = typer.Option(False, help="Label the report as demonstration data."),
    no_git: bool = typer.Option(False, "--no-git", help="Do not read project git histories to see what held up."),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip the confirmation before sending data."),
):
    """Analyse sessions and save a report. Local-only unless you pass --provider."""
    if local_only and provider:
        raise typer.BadParameter("--local-only and --provider cannot be combined")
    sessions, stats = _load(repo, agent, days, home)
    if not sessions:
        console.print("No sessions matched.")
        raise typer.Exit(1)
    _inventory(sessions, stats, home)
    redactions: Counter = Counter()
    clean = []
    for s in sessions:
        c, n = redact_session(s)
        clean.append(c)
        redactions.update(n)
    console.print(f"Redacted before analysis: {dict(redactions) or 'no matches'}")
    method = {"analyzer": "rules", "transmitted": False}
    ai = None
    with Progress(console=console) as bar:
        task = bar.add_task("Local analysis", total=len(clean))
        rules = []
        for s in clean:
            rules += heuristic.analyze_session(s)
            bar.advance(task)
    observations = rules
    if provider:
        try:
            ai = make_provider(provider, model)
            est = model_analyzer.estimate(clean, ai.model)
            cost = "unknown price" if est["usd"] is None else f"about ${est['usd']}"
            console.print(f"\n[bold]Data transmission:[/] {est['characters']:,} characters of redacted prompts, agent replies, commands and file "
                          f"paths go to {provider} ({ai.model}) in {est['requests']} requests, {cost} (estimate). "
                          "File contents and tool output are not sent.")
            if not yes and not typer.confirm("Send it?", default=False):
                raise typer.Exit(1)
            with Progress(console=console) as bar:
                task = bar.add_task("Model analysis", total=est["requests"])
                observations, run_stats = model_analyzer.analyze(clean, ai, data_dir() / "cache", max_usd,
                                                                 progress=lambda d, t: bar.update(task, completed=d))
        except ProviderError as exc:
            console.print(f"[red]{escape(str(exc))}[/]")
            raise typer.Exit(2)
        console.print(f"Requests: {run_stats['completed']} new, {run_stats['cached']} cached, {run_stats['failed']} failed, "
                      f"{run_stats['skipped_budget']} over budget. Estimated spend: {run_stats['usd']}")
        for err in run_stats["errors"]:
            console.print(f"[yellow]{escape(err)}[/]")
        if not observations:
            console.print("[red]No model observations, so no report was written. Re-run to resume from the cache.[/]")
            raise typer.Exit(2)
        method = {"analyzer": f"model:{ai.model}", "transmitted": True, "provider": provider,
                  **{k: run_stats[k] for k in ("requests", "failed", "skipped_budget")}}
    from_demo_home = (home_root(home) / ".builderlens-demo").exists()
    facts_on_disk = outcomes.context(sessions, home_root(home), use_git=not no_git)
    report = build_report(clean, observations, method, include_excerpts, demo or from_demo_home, facts_on_disk)
    if ai:
        try:
            facts = {"dimensions": {k: {x: v[x] for x in ("score", "confidence", "strengths", "improvements")} for k, v in report["dimensions"].items()},
                     "archetypes": report["archetypes"], "sessions": report["metrics"]["sessions"]}
            report["narrative"] = model_analyzer.synthesize(ai, facts)
        except ProviderError as exc:
            console.print(f"[yellow]Narrative skipped: {escape(str(exc))}[/]")
    stamp = report["created_at"][:19].replace(":", "")
    path = data_dir() / "reports" / f"{stamp}-{report['report_id'][:8]}.json"
    _write_private(path, json.dumps(report, indent=1))
    _print_report(report)
    console.print(f"\nSaved {escape(str(path))}\nUpload it to your dashboard with: builderlens push")


def _latest_report() -> tuple[Path, dict]:
    files = sorted((data_dir() / "reports").glob("*.json"))
    if not files:
        console.print("No reports yet. Run: builderlens analyze")
        raise typer.Exit(1)
    return files[-1], json.loads(files[-1].read_text())


def _print_report(r: dict):
    m = r["metrics"]
    label = " [DEMONSTRATION DATA]" if r.get("demo") else ""
    console.print(f"\n[bold]Builder profile[/]{escape(label)}  ({r['method']['analyzer']})")
    console.print(f"{m['sessions']} sessions, {m['prompts']} prompts, {m['repositories']} repositories, {m['active_days']} active days")
    if r.get("habits"):
        table = Table("Habit", "Done", "Chances", "Rate", "Agent unprompted")
        for h in r["habits"]:
            table.add_row(h["label"], str(h["done"]), str(h["chances"]), "too few" if h["rate"] is None else f"{h['rate']:.0%}",
                          str(h["by"].get("unprompted", 0)) if h["by"] else "-")
        console.print(table)
    o = r.get("outcomes") or {}
    if o.get("judged"):
        console.print(f"Committed work after 7 days: {o['held']} held, {o['reworked']} fixed again, {o['reverted']} reverted "
                      f"({o['too_recent']} too recent to say).")
    scored = [d for d in r["dimensions"].values() if d["score"] is not None]
    if scored:
        table = Table("Dimension", "Score", "Confidence", "Observations")
        for d in scored:
            table.add_row(d["label"], str(d["score"]), f"{d['confidence']:.0%}", str(d["observations"]))
        console.print(table)
    else:
        console.print("[dim]No 0-100 scores without model analysis: the rates above are counted from what happened.[/]")
    a = r["archetypes"]
    console.print("Archetype: " + (" + ".join(x["name"] for x in (a["primary"], a["secondary"]) if x) or a["status"].replace("_", " ")))
    for rec in r["recommendations"][:3]:
        console.print(f"- {escape(rec['observed'])} {escape(rec['action'])}")


@app.command()
def report(as_json: bool = typer.Option(False, "--json")):
    """Show the most recent local report."""
    _, data = _latest_report()
    if as_json:
        print(json.dumps(data))
    else:
        _print_report(data)


@app.command()
def login(server: str = typer.Option("http://127.0.0.1:8000", help="API address."),
          token: str = typer.Option(..., prompt="API token (create one under Settings)", hide_input=True)):
    """Store an API token for uploading reports."""
    _check_server(server)
    try:
        res = httpx.get(f"{server.rstrip('/')}/me", headers={"Authorization": f"Bearer {token}"}, timeout=15)
    except httpx.HTTPError as exc:
        console.print(f"[red]Cannot reach {escape(server)}: {type(exc).__name__}[/]")
        raise typer.Exit(2)
    if res.status_code != 200:
        console.print("[red]Token rejected.[/]")
        raise typer.Exit(2)
    _write_private(data_dir() / "config.json", json.dumps({"server": server.rstrip("/"), "token": token}))
    console.print(f"Logged in as {escape(res.json()['email'])}")


def _check_server(server: str):
    url = httpx.URL(server)
    if url.scheme != "https" and url.host not in ("127.0.0.1", "localhost", "::1"):
        raise typer.BadParameter("Remote servers must use https://")


@app.command()
def push(yes: bool = typer.Option(False, "--yes", "-y")):
    """Upload the latest report to your dashboard."""
    cfg = _config()
    if not cfg:
        console.print("Run builderlens login first.")
        raise typer.Exit(1)
    path, data = _latest_report()
    console.print(f"Uploading {escape(path.name)} to {escape(cfg['server'])}: metrics, scores, repository paths"
                  f"{' and redacted excerpts' if data['excerpts_included'] else ' (no transcript text)'}.")
    if not yes and not typer.confirm("Upload?", default=False):
        raise typer.Exit(1)
    res = httpx.post(f"{cfg['server']}/reports", json=data, headers={"Authorization": f"Bearer {cfg['token']}"}, timeout=120)
    if res.status_code >= 300:
        console.print(f"[red]Upload failed ({res.status_code}): {escape(res.text[:300])}[/]")
        raise typer.Exit(2)
    console.print("Uploaded." if res.json().get("created") else "Already uploaded.")


@app.command()
def dashboard(url: str = typer.Option("http://localhost:3000")):
    """Open the web dashboard."""
    webbrowser.open(url)
    console.print(url)


if __name__ == "__main__":
    app()
