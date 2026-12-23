# BuilderLens

**See how you actually work with AI coding agents.**

BuilderLens reads the session transcripts your agents already leave on your machine, redacts them,
and tells you what you do well, what keeps going wrong, and which sessions show it. It runs locally
by default: no account, no API key, nothing uploaded.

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

Dimension         Score                  Confidence   Observations
Planning          98                     45%          37
Steering          57                     66%          27
Execution         89                     64%          32
Engineering       84                     70%          68
Product instinct  needs model analysis   69%          53

Archetype: Quality Specialist + Product Builder
- Gives vague direction in 15 of 36 sessions (42%). When something is broken, paste what you did,
  what you expected and what happened before asking for a fix.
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

**Five scored dimensions**, each with strengths, things to improve and the evidence behind them:

| Dimension | Looks for |
|---|---|
| Planning | Plans before editing, scoped specs, work split into steps |
| Steering | Concrete direction, course corrections, delegation, correction loops |
| Execution | Reaching checkpoints, recovering from failures, file churn |
| Engineering | Running tests, verifying changes, reproducing bugs, security awareness |
| Product instinct | Focus on users, scope control, scope creep (needs model analysis) |

Also: recurring **patterns** by month, **recommendations**, and an **archetype** such as Systems
Architect, Rapid Experimenter or Agent Orchestrator (editable in
[`archetypes.json`](builderlens/profile/archetypes.json)).

A dimension gets no score until it has at least five observations from three sessions. Scores are a
transparent heuristic, not validated against any outcome.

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

Rules catch keywords and events but cannot read intent. A model can, and it is strictly opt-in:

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

```
transcripts (read-only)
  -> adapters      one parser per agent
  -> redaction     secrets, emails, home paths
  -> metrics       measured statistics
  -> analysis      offline rules, or a model if you opt in
  -> profile       scores, patterns, archetypes, recommendations
  -> push          optional: FastAPI server -> Next.js dashboard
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

- No email verification or password reset for dashboard accounts.
- Report payloads and excerpts are encrypted by the app. Session metrics, paths and notes rely on
  database or disk encryption.
- Benchmarks stay off until a cohort has 50 opted-in developers.
- Nothing has been run on Windows.
