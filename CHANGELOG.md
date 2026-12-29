# Changelog

## [Unreleased]

### Added
- The MCP `tools/list` response exposes four behavior hints for all 40 tools (read-only, potentially destructive, idempotent, and external interaction). Authorization and SQL guard behavior are unchanged.

### Changed
- The MCP Python SDK requirement is `>=1.8.0,<2` for FastMCP annotations and the existing Streamable HTTP server API.

## [1.2.0] - 2026-12-04

### Added — personal workspace (9 tools, 31 → 40)
- `list_my_queries` / `list_my_dashboards` — list only the resources created by the current API key owner, instead of searching the whole instance.
- `list_my_favorite_queries` / `list_my_favorite_dashboards` — your favorites.
- `favorite_query` / `favorite_dashboard` — favorite or unfavorite (`favorite=False`).
- `list_archived_queries` — trash view of queries archived by `delete_query`.
- `restore_query` / `restore_dashboard` — recover soft-deleted queries and dashboards; restored queries keep working with existing visualizations and widgets.
- New `workspace` category in `redash_help`, bringing the navigation to 8 categories.

### Changed
- `delete_query` / `delete_dashboard` are now documented as recoverable soft deletes with an explicit restore path.

## [1.1.1] - 2026-12-04

### Security fixes
- `set_query_parameters` defaults to `merge=True` to prevent silently removing existing dashboard parameters.
- `merge=False` returns `would_remove` and requires explicit `confirm_replace=True` before replacing the full parameter list.
- `enumOptions` JSON arrays are rejected before writing; use a newline-separated string.
- Bridge example refreshes the upstream MCP session after a 404 session-invalid response.

## [1.1.0] - 2026-12-04

First open-source release as `redash-mcp-pilot` (Apache-2.0), based on the internal `redash_mcp` v1.1.0.

### Added
- `update_widget` / `set_widget_parameters` — in-place widget editing (position, size, text, dashboard-level parameter mappings); widget ID unchanged.
- `execute_sql` — ad-hoc SQL execution without creating a query, with a SQL safety guard (`strict` / `warn` / `off`).
- `get_query_result` — paginated full result retrieval (`max_rows` ≤ 1000, `offset`).
- `set_query_parameters(merge=True)` — upsert parameters by name without touching the others.
- Write tools return actionable `hint` fields ("verify after modifying").
- Open-source packaging: Apache-2.0, dual-language README, docs, examples, docker-compose, multi-stage non-root Dockerfile, CI, MCP Registry `server.json`.

### Changed / Fixed
- `get_query` / `set_query_parameters` return complete parameter definitions (incl. `enumOptions` / `queryId`).
- Enum parameter validation: `enumOptions` must be a newline-separated string (JSON arrays rejected); empty options, invalid types and out-of-options default values rejected up-front.
- Safe parameter replacement: `merge=True` is now the default; `merge=False` returns `would_remove` first and requires explicit `confirm_replace=True`.
- Redash API errors now include the response body's `message`/`error` detail instead of bare HTTP status lines.
- `get_dashboard(compact=True)` for layout-only output.
- `set_query_parameters` preserves other `options` keys (e.g. auto-limit settings).
- `update_visualization` options are truly key-level merged (previously replaced despite the docs saying merged).
- `list_queries` search string is URL-encoded (non-ASCII search fixed); `list_dashboards` gains search + pagination.
- `execute_query` handles cancelled jobs (status=5) and hints at `get_query_result` for large results.
- Screenshot tools preflight-check Playwright and return installation guidance; `redash_help` marks screenshot availability.
- Widget updates work on Redash versions without `GET /api/widgets/{id}` (dashboard-based lookup) and include `dashboard_id`/`width`/`text` (required by some versions).
