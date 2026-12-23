# BuilderLens

Local-first analytics for how you work with AI coding agents. It reads your own session transcripts,
redacts them, measures what can be measured, and reports behavioral observations with the evidence
behind each one. It is an independent project, not affiliated with Y Combinator or Paxel, and its
identifiers are not Paxel tokens.

## Install

Needs Python 3.11+ and, for the dashboard, Node 22+.

```bash
python3 -m venv .venv
```
```bash
.venv/bin/pip install -e '.[ai,server,dev]'
```
```bash
npm --prefix web install
```

## Analyse your sessions

```bash
.venv/bin/builderlens scan
```
```bash
.venv/bin/builderlens preview
```
```bash
.venv/bin/builderlens analyze --local-only
```

`analyze` also takes `--repo .`, `--days 30`, `--agent codex` and `--include-excerpts`. Reports are
saved under `~/.builderlens` (mode 0600).

Model analysis is opt-in and sends redacted prompts, agent replies, commands and file paths to the
provider, after showing the size and estimated cost and asking:

```bash
.venv/bin/builderlens analyze --provider anthropic --days 30 --max-usd 5
```

It uses `claude-opus-5-6` unless you pass `--model`, and `ant auth login` or `ANTHROPIC_API_KEY`.
For OpenAI use `--provider openai --model <id>`. Claude Opus 5.6 requires 30-day data retention.

## Dashboard

```bash
./scripts/dev.sh
```

Open http://localhost:3000, create an account, create an API token under *Privacy & settings*, then
`builderlens login` and `builderlens push`.

With Docker instead:

```bash
python3 scripts/make_env.py
```
```bash
docker compose up --build
```

## Demo data

Synthetic transcripts for all three agents; reports built from them are labelled as demonstration data.

```bash
.venv/bin/python examples/make_demo.py
```
```bash
BUILDERLENS_DATA=/tmp/bl-demo .venv/bin/builderlens analyze --home examples/demo_home --include-excerpts
```

## Tests

```bash
.venv/bin/python -m pytest
```

## Status and limits

| Area | State |
|---|---|
| Claude Code, Codex CLI | Parsers built from real local transcript layouts |
| Cursor | Parser for `state.vscdb`; tool-call fields are the least exercised |
| Gemini CLI | Parser for `~/.gemini/tmp/*/chats`; tried on a few local chats |
| Codex desktop/CLI database | Read from `~/.codex/*.sqlite`; only the last model per thread is stored there |
| ChatGPT chats | Not read: the desktop app's copies are not plain text |
| Deleted Claude Code transcripts | Recovered as prompts only from `~/.claude/history.jsonl` |
| OpenCode, Copilot | Not implemented; the CLI says so when it finds their folders |
| Rule analysis | Works offline. Keyword cues, so confidence is discounted and *Product instinct* is not scored |
| Model analysis | Anthropic request handling tested against a local fake API; OpenAI adapter untested; no live call made |
| Benchmarks | Off until a cohort has 50 opted-in developers |
| Scores | A transparent heuristic over observed signals, not validated against any outcome |
| Encryption | Report payloads and excerpts are encrypted by the app; session metrics, paths and notes rely on database/disk encryption. TLS needs a reverse proxy |
| Accounts | No email verification or password reset |
| Windows | Paths are handled, but nothing has been run there |

Redaction is pattern-based and can miss secrets. Run `preview` before sending anything.
