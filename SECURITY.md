# Security Policy

## Reporting a Vulnerability

Please do **not** open a public issue for security vulnerabilities.

Report security issues via GitHub Security Advisories of this repository, or contact the maintainers privately. We will respond as soon as possible and coordinate a fix and disclosure timeline.

## Credential Handling

- Never commit your Redash API key, email/password, or `.env` file.
- `redash-mcp-pilot` supports per-request credentials (`X-Redash-Api-Key`, or `X-Redash-Email` + `X-Redash-Password`). Prefer per-request auth over a shared server-side key in multi-user setups.
- The ad-hoc SQL tool (`execute_sql`) ships with a safety guard (`strict` / `warn` / `off`). Keep `warn` or `strict` enabled when exposing the service to less-trusted callers.
- Screenshot tools embed the API key in the embed URL; only enable them in trusted environments.
