# Contributing to redash-mcp-pilot

[简体中文](CONTRIBUTING.zh-CN.md)

Thanks for your interest in contributing!

## Development Setup

```bash
git clone https://github.com/iflytek/redash-mcp-pilot.git
cd redash-mcp-pilot
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env   # fill in your Redash URL and API key
```

Run the server locally:

```bash
REDASH_URL=http://your-redash-host:8080 REDASH_API_KEY=xxx python -m redash_mcp_pilot
```

Or with Docker Compose (builds from source, mounts code read-only):

```bash
docker compose --profile dev up -d redash-mcp-pilot-dev
```

## Tests

```bash
# Unit tests (no Redash backend required)
python -m unittest discover tests -v

# Optional end-to-end smoke test against a real Redash
REDASH_API_KEY=xxx python tests/smoke_e2e.py http://localhost:8000/mcp
```

## Guidelines

- Keep the codebase dependency-light (standard library + MCP SDK + ASGI stack).
- Every new tool must be registered in `redash_mcp_pilot/tools/` **and** documented in `redash_help` (`tools/help.py`), `server/app.py` instructions, and `docs/api-reference.md`.
- Write tools must return actionable `hint` fields (e.g. "re-run execute_query to verify").
- Never commit real URLs, credentials, or internal hostnames.
- Update `CHANGELOG.md` for user-visible changes.

## Pull Requests

1. Fork and create a feature branch.
2. Add/adjust tests for your change.
3. Ensure unit tests pass and the Docker image builds.
4. Open a PR with a clear description of the change and how it was verified.
