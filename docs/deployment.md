# Deployment

## Production with Docker Compose

```bash
cp .env.example .env   # configure REDASH_URL / REDASH_API_KEY
docker compose up -d
docker compose ps      # expect healthy
```

The default service pulls `ghcr.io/iflytek/redash-mcp-pilot:${IMAGE_TAG:-latest}`.

## Zero-risk upgrade pattern (recommended)

1. Start the new version on a **candidate port** (e.g. 8002) alongside production.
2. Run the smoke suite against the candidate:

   ```bash
   python tests/smoke_e2e.py http://localhost:8002/mcp
   ```

3. Only switch production after the candidate passes; otherwise remove the candidate and production is untouched.

## Verification

Protocol-level check (no backend needed beyond a reachable Redash):

```bash
bash scripts/smoke.sh http://localhost:8000/mcp
```

Full functional suite (creates and cleans up temporary queries/dashboards):

```bash
python tests/smoke_e2e.py http://localhost:8000/mcp
```

## Troubleshooting

| Symptom | Likely cause |
|---------|--------------|
| `REDASH_URL environment variable is not set` | Missing env; check `.env` / `-e` flags |
| `无法连接 Redash` | URL unreachable from container; use the internal address, not a public domain that resolves outside the Docker network |
| Tools return auth errors | No `X-Redash-Api-Key` header and no `REDASH_API_KEY` fallback |
| `404` from a public domain | Reverse proxy must forward `/mcp` and allow SSE/streaming responses |
| Screenshot tools unavailable | Playwright not installed; see Installation → screenshot support |
