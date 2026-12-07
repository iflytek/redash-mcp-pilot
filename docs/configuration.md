# Configuration

## Environment variables

| Variable | Description | Default |
|----------|-------------|---------|
| `REDASH_URL` | Redash API base URL (without `/api`) | **required** |
| `REDASH_PUBLIC_URL` | Public URL used in returned dashboard links | same as `REDASH_URL` |
| `REDASH_API_KEY` | Default user API key (fallback auth) | empty |
| `REDASH_API_TIMEOUT` | Redash API timeout in seconds | `120` |
| `MCP_PORT` | Listen port (host-side mapping in Compose) | `8000` |

Compose-only variables: `IMAGE_TAG`, `LOG_MAX_SIZE`, `LOG_MAX_FILE`, `CPU_LIMIT`, `MEMORY_LIMIT`, `CPU_RESERVATION`, `MEMORY_RESERVATION`.

## Authentication

Credentials are resolved per request, in priority order:

1. **`X-Redash-Api-Key` header** — used directly.
2. **`X-Redash-Email` + `X-Redash-Password` headers** — the server logs in to Redash and caches the resulting API key per email.
3. **`REDASH_API_KEY` environment variable** — shared fallback key.

For multi-user setups, prefer per-request headers (1 or 2) so each agent acts with its own Redash permissions. Without any credential, tools fail with a clear error message.

## SQL safety guard

`execute_sql` has a `safety` parameter:

| Mode | Behavior |
|------|----------|
| `warn` (default) | Detects dangerous statements (DROP/TRUNCATE/ALTER/DELETE/UPDATE/INSERT), returns warnings, still executes |
| `strict` | Blocks dangerous statements with an error |
| `off` | No checks |

Note: the guard only applies to ad-hoc `execute_sql`. Executing saved queries (`execute_query`) is not intercepted, so existing DDL workflows are not affected.
