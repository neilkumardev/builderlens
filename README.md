<p align="center">
  <img src="docs/images/social-preview.png" alt="BuilderLens: see how you actually work with coding agents" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.11%2B-5f7355" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/runs-locally-5f7355" alt="Runs locally">
  <img src="https://img.shields.io/badge/API%20key-not%20needed-5f7355" alt="No API key needed">
  <img src="https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Cursor%20%C2%B7%20Gemini%20CLI-a8441f" alt="Works with Claude Code, Codex, Cursor and Gemini CLI">
</p>

<p align="center">
  <a href="#try-it-on-demo-data"><b>Try it</b></a> ·
  <a href="#what-you-get">What you get</a> ·
  <a href="#privacy">Privacy</a> ·
  <a href="#optional-web-dashboard">Dashboard</a> ·
  <a href="docs/ARCHITECTURE.md">Architecture</a>
</p>

# BuilderLens

**Do you check the work before you commit it? Do you run the tests?** You probably have an answer.
Your transcripts have a better one.

BuilderLens reads the session transcripts your coding agents already leave on your machine, redacts
them, and shows how often good habits actually happened, with the sessions behind each number. It
runs locally by default: no account, no API key, nothing uploaded.

![The BuilderLens dashboard showing work habit rates and one thing to change](docs/images/dashboard.png)

<sub>The dashboard on the bundled demo data.</sub>

> An independent project, not affiliated with Y Combinator or Paxel. Its identifiers are not Paxel tokens.

## Try it on demo data

The repo ships with synthetic transcripts, so you can see a report before pointing it at your own work.
You need Python 3.11+.

```bash
git clone https://github.com/neilkumardev/builderlens.git
```
```bash
cd builderlens
```
```bash
python3 -m venv .venv
```
```bash
.venv/bin/pip install -e '.[ai,server,dev]'
```
```bash
.venv/bin/builderlens analyze --home examples/demo_home
```

The demo's 36 sessions produce this (abridged):

```
36 sessions, 88 prompts, 3 repositories, 36 active days

Habit                                 Done   Chances   Rate
Checked the work after the last edit  24     36        67%
Ran tests when code changed           24     36        67%
Got failing checks passing            8      11        73%
Committed the work                    20     36        56%

Archetype: Quality Specialist + Product Builder
- Committed the work 20 of 36 times (56%). Ask for a commit once the checks pass,
  before starting the next thing.
```

## Analyse your own sessions

| Step | Command | What it does |
|---|---|---|
| 1 | `.venv/bin/builderlens scan` | Lists what would be analysed. Sends and saves nothing |
| 2 | `.venv/bin/builderlens preview` | Shows redacted prompts as an analyzer would see them |
| 3 | `.venv/bin/builderlens analyze` | Writes a report to `~/.builderlens` (mode 0600) |
| 4 | `.venv/bin/builderlens report` | Shows the latest report again |

Narrow any run with `--repo .`, `--days 30` or `--agent codex`. Add `--include-excerpts` to keep short
redacted prompt excerpts in the report.

## What you get

**Habit rates**, counted from what happened, each over the sessions that gave a chance for it:

| Habit | A chance | Done when |
|---|---|---|
| Planned before a large change | 5 or more code files changed | A plan was recorded before the first code edit |
| Checked the work after the last edit | Code changed | A test, build, lint or app preview ran after it |
| Ran tests when code changed | Code changed | Tests ran after the first code edit |
| Got failing checks passing | A test, build or lint failed | The last failure was followed by a passing run of the same kind |
| Committed the work | Code changed in a git project | A commit or pull request succeeded |

A habit needs five chances before it gets a percentage. Each one done is credited to you (your prompt
asked), your instruction files (`CLAUDE.md`, `AGENTS.md`), or the agent unprompted.

Also: rates **by month**, whether committed work **held for a week** according to the project's git
history (`--no-git` turns that off), **recommendations**, recurring **patterns** (those read from
wording are marked as guesses) and an **archetype** such as Systems Architect or Rapid Experimenter
(editable in [`archetypes.json`](builderlens/profile/archetypes.json)).

**0–100 scores** for planning, steering, execution, engineering and product instinct appear only with
model analysis. They are a transparent heuristic, not validated against any outcome.

## Supported agents

| Agent | Status |
|---|---|
| Claude Code | Parser built from real transcript layouts. Deleted transcripts are recovered as prompts only |
| Codex CLI | Parser built from real transcript layouts |
| Cursor | Reads `state.vscdb`. Tool-call fields are the least exercised |
| Gemini CLI | Tried on a few local chats |
| OpenCode, Copilot | Not implemented. The CLI says so when it finds their folders |
| ChatGPT chats | Not read |

## Privacy

- **Local by default.** `scan`, `preview` and `analyze` without `--provider` send nothing.
- **Redaction first.** API keys, tokens, private keys, passwords, emails, home paths and env-file
  commands are replaced before analysis. It is pattern-based and **can miss secrets**, so run `preview`
  before sending anything.
- **You confirm every transfer.** Model analysis and uploads show what will be sent and ask.
- **Raw transcripts never reach the server.**

## Optional: model analysis

Rules count events but cannot read intent. A model can, and it is strictly opt-in:

```bash
.venv/bin/builderlens analyze --provider anthropic --days 30 --max-usd 5
```

This sends redacted prompts, agent replies, commands and file paths to the provider, after showing the
size and estimated cost. File contents and tool output are not sent. It uses `claude-opus-5-6` unless
you pass `--model`, with credentials from `ant auth login` or `ANTHROPIC_API_KEY`. Claude Opus 5.6
requires 30-day data retention. For OpenAI, use `--provider openai --model <id>`.

A model cannot set a score. It can only report signals from a fixed rubric, citing real events, and
the arithmetic is done in code.

> The Anthropic path has been tested against a local fake API and the OpenAI adapter is untested.
> Neither has made a live call yet.

## Optional: web dashboard

History, patterns, recommendations and share links. Needs Node 22+.

```bash
npm --prefix web install
```
```bash
./scripts/dev.sh
```

Open http://localhost:3000, create an account and an API token under *Privacy & settings*, then:

```bash
.venv/bin/builderlens login
```
```bash
.venv/bin/builderlens push
```

Or run it with Docker (Postgres and Redis included):

```bash
python3 scripts/make_env.py
```
```bash
docker compose up --build
```

Ports bind to localhost only. Put a TLS reverse proxy in front before exposing it.

## How it works

```mermaid
flowchart LR
  T[(Transcripts<br>read-only)] --> A[Adapters<br>one per agent] --> R[Redaction] --> M[Metrics and<br>analysis] --> P[Habits, patterns,<br>recommendations]
  P -. optional push .-> S[FastAPI server] --> W[Next.js dashboard]
```

More in [Architecture](docs/ARCHITECTURE.md) and the [API reference](docs/API.md).

## Development

```bash
.venv/bin/python -m pytest
```

To regenerate the demo transcripts:

```bash
.venv/bin/python examples/make_demo.py
```

## Known limits

- Who asked for a habit is matched on a short list of phrasings, so requests worded differently are
  credited to the agent. Instruction files are read as they are today.
- Only tests, builds, linters and app previews count as checks. Running a script or using general
  browser control does not.
- "Fixed again" relies on later commit subjects saying fix or bug. Squashed or unmatched commits are
  missed.
- No email verification or password reset for dashboard accounts.
- Report payloads and excerpts are encrypted by the app. Session metrics, paths and notes rely on
  database or disk encryption.
- Benchmarks stay off until a cohort has 50 opted-in developers.
- Nothing has been run on Windows.

## License

[MIT](LICENSE) © 2026 Neil Kumar
