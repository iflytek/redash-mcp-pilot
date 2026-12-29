# API Reference — 40 tools

All tools are also discoverable at runtime via `redash_help()` and `redash_help(category="...")`.

## MCP tool behavior annotations

The MCP `tools/list` response includes four boolean hints for every tool.

| Hint | Meaning when `true` |
|------|---------------------|
| `readOnlyHint` | The tool only reads data or returns local information. |
| `destructiveHint` | The tool can overwrite or remove existing state. Applies to tools that can write. |
| `idempotentHint` | Repeating the same call has no additional effect. Applies to tools that can write. |
| `openWorldHint` | The tool can interact with an external service. Only `redash_help` is local. |

Creating or copying resources is additive and can create duplicates on retry.
`get_schema` can enqueue a schema fetch on a Redash cache miss. Updates,
replacements, archives, restores, and favorite toggles can change existing
state. Hard deletes of a widget or visualization target a fixed ID. A retry can
return an error once the target is gone, even though it cannot delete it again.

`execute_query` and `execute_sql` can run SQL that writes to the database.
Both screenshot tools load a Redash embed page, which can execute the saved
query when the result is uncached and permissions allow it. These four tools
are marked potentially destructive and non-idempotent.

Use the hints for discovery and confirmation prompts. Redash permissions
govern access, and the existing `execute_sql` guard (`strict`, `warn`, or
`off`) still applies to ad-hoc SQL. Use your usual approval and audit
controls for sensitive calls.

## Datasource (3)

| Tool | Description |
|------|-------------|
| `test_connection` | Test Redash connectivity, returns current user |
| `list_data_sources` | List data sources (get `data_source_id`) |
| `get_schema` | Get tables/columns of a data source |

## Query (8)

| Tool | Description |
|------|-------------|
| `get_query` | Query definition with **full parameter definitions** (incl. `enumOptions` / `queryId`) |
| `list_queries` | Search/list queries (`search` supports any language, `tags`, pagination) |
| `create_query` | Create query; returns `hint` with next steps |
| `update_query` | Update name/sql/description/tags (empty = unchanged) |
| `delete_query` | Archive query (recoverable) |
| `fork_query` | Copy a query |
| `set_query_parameters` | Set parameters; defaults to `merge=True` upsert by name; `merge=False` first returns `would_remove` and requires `confirm_replace=True`; returns full saved definitions |
| `get_query_tags` | List all used tags |

### Parameter object fields

| Field | Notes |
|-------|-------|
| `name` | Matches `{{name}}` placeholder in SQL (required) |
| `title` | Display title (defaults to `name`) |
| `type` | `text` / `number` / `date` / `datetime-local` / `enum` / `query` (required) |
| `value` | Default value; dates support `d_today`, `d_yesterday`, `d_last_week`, ... |
| `enumOptions` | **`enum` only, required: newline-separated string**, e.g. `"Android\niOS"`. JSON arrays are rejected before writing. A default `value` outside the options is rejected up-front |
| `queryId` | `query` type only, required: source query for the dropdown |

## Execution (4)

| Tool | Description |
|------|-------------|
| `execute_query` | Execute and wait (up to 5 min); returns SQL source, preview, `query_result_id`; failures include the actual Redash error |
| `execute_sql` | Ad-hoc SQL without creating a query; `safety=strict/warn/off`; `max_rows` preview |
| `get_query_result` | Paginated full result by `query_result_id` (`max_rows` ≤ 1000, `offset`) |
| `list_query_results` | Latest cached result metadata |

## Visualization (4)

| Tool | Description |
|------|-------------|
| `get_visualization` | Read chart config |
| `create_visualization` | Create CHART/TABLE/COUNTER/MAP/PIVOT |
| `update_visualization` | Update name/options; options are **key-level merged** with existing config |
| `delete_visualization` | Delete (irreversible) |

## Dashboard (9)

| Tool | Description |
|------|-------------|
| `list_dashboards` | List with `search` and pagination |
| `get_dashboard` | Full detail; `compact=True` omits SQL/text bodies |
| `create_dashboard` | Create empty dashboard |
| `update_dashboard` | Update name/tags |
| `delete_dashboard` | Archive (recoverable) |
| `add_widget` | Add chart/text widget; `param_names` promotes parameters to dashboard level |
| `update_widget` | **In-place** position/size/text/parameter-mapping edit; widget ID unchanged. Optional `dashboard_id` speeds up lookup |
| `set_widget_parameters` | Only rewrite dashboard-level parameter mappings; other mapping types preserved |
| `remove_widget` | Delete widget (irreversible; prefer `update_widget` for layout changes) |

### Layout conventions

12-column grid: full width = 12, half = 6, third = 4. Recommended heights: charts 14, counters 8. `row` starts at 0.

### Widget parameter mappings

`param_names` is a comma-separated list of parameter names to expose as dashboard-level filters. Names must exactly match the `{{name}}` placeholders in the underlying SQL. In `set_widget_parameters` the list is the full desired set: existing same-name mappings are kept, new ones created, omitted dashboard-level mappings removed.

## Workspace (9)

Personal workspace: your own queries/dashboards, favorites, and the archive (trash) with restore.

| Tool | Description |
|------|-------------|
| `list_my_queries` | Queries **created by the current API key owner** (`search`, pagination). More precise than `list_queries` for "where is that query I wrote" |
| `list_my_dashboards` | Dashboards created by the current user (`search`, pagination) |
| `list_my_favorite_queries` | Your favorited queries |
| `list_my_favorite_dashboards` | Your favorited dashboards |
| `favorite_query` | Favorite / unfavorite a query (`favorite=False` to remove) |
| `favorite_dashboard` | Favorite / unfavorite a dashboard |
| `list_archived_queries` | **Trash**: queries archived by `delete_query` |
| `restore_query` | Un-archive a query deleted by `delete_query`; returns a verification `hint` |
| `restore_dashboard` | Un-archive a dashboard deleted by `delete_dashboard` |

### Soft delete and recovery

`delete_query` and `delete_dashboard` archive rather than permanently delete. Recovery path:

```text
delete_query(query_id)            # archived, not gone
list_archived_queries()           # find it in the trash
restore_query(query_id)           # back to active
```

Existing visualizations and dashboard widgets that reference a restored query keep working.

## Screenshot (2, requires Playwright)

| Tool | Description |
|------|-------------|
| `screenshot_dashboard` | Screenshot first visualization of a dashboard |
| `screenshot_visualization` | Screenshot a single visualization |

Without Playwright installed these return installation guidance; `redash_help(category="screenshot")` reports availability.

## Help (1)

| Tool | Description |
|------|-------------|
| `redash_help` | Category navigation, quickstart, per-category workflows |

## Error handling

- Redash API errors are raised as `RedashApiError` with HTTP status **and** the response body's `message`/`error` detail.
- Job failures surface Redash's job error; cancelled jobs (status=5) are reported distinctly.
- Parameter validation errors (`set_query_parameters`) fail fast with a descriptive message before any write.

## Verify-after-write convention

Every write tool returns a `hint` field describing the recommended verification step (e.g. re-run `execute_query`, or `get_dashboard(compact=True)`).
