# redash-mcp-pilot

**English** | [简体中文](README.zh-CN.md)

A production-ready MCP server for [Redash](https://redash.io/).

redash-mcp-pilot exposes **40 tools** for queries, ad-hoc SQL execution, visualizations, dashboards, widgets and parameters — designed for AI agents that need to *operate* Redash beyond basic read-only usage.

## 🎯 Why this project?

Most public Redash MCP servers only cover "list queries / run a query". This project is designed for real BI operations work:

- ✅ Full query lifecycle: search / create / update / fork / archive / tags
- ✅ Ad-hoc SQL execution with a **safety guard** (DROP/TRUNCATE/ALTER detection, `strict` / `warn` / `off`)
- ✅ Complete parameter definitions (including `enumOptions` / `queryId`) with write-time validation
- ✅ Safe merge-mode parameter updates (`merge=True` by default) — change one parameter without wiping the others; full replacement requires an explicit `confirm_replace=True` after reviewing `would_remove`
- ✅ **In-place widget editing**: position / size / dashboard-level parameter mappings, widget ID unchanged
- ✅ Paginated result retrieval (`get_query_result`) — no more "5-row preview only"
- ✅ Redash error details passed through (no more bare `HTTP 400 BAD REQUEST`)
- ✅ Multi-tenant per-request auth: API key or email/password headers
- ✅ **Personal workspace**: your own queries/dashboards, favorites, and a trash view with `restore_query` / `restore_dashboard` for soft-deleted resources
- ✅ Optional screenshots via Playwright (with clear enablement guidance)

## 🚀 Key Features

- 40 tools across 8 categories: datasource / query / execution / visualization / dashboard / workspace / screenshot / help
- Two auth modes: `X-Redash-Api-Key`, or `X-Redash-Email` + `X-Redash-Password`
- Multi-tenant HTTP mode: each caller can use its own Redash credentials
- Streamable HTTP MCP endpoint (`/mcp`)
- Built-in `redash_help` tool for category navigation and quickstart guidance
- Write tools return actionable `hint` fields — "verify after modifying" is built in

## 🚀 Quick Start

### Prerequisites

- A running Redash instance whose API is reachable from the server
- Docker with Compose v2 (or Python 3.10+ for a source install)
- A Redash user API key (User Profile → API Key)

```bash
# 1. Clone the repository
git clone https://github.com/iflytek/redash-mcp-pilot.git
cd redash-mcp-pilot

# 2. Configure environment
cp .env.example .env
# Edit .env — set REDASH_URL and REDASH_API_KEY

# 3. Build and start the service from this checkout
docker compose --profile dev up -d redash-mcp-pilot-dev

# 4. Confirm that the container is healthy
docker compose --profile dev ps
```

The MCP endpoint is now `http://localhost:8000/mcp`. Add it to an HTTP-capable MCP client:

```json
{
  "mcpServers": {
    "redash": {
      "type": "streamable-http",
      "url": "http://localhost:8000/mcp",
      "headers": { "X-Redash-Api-Key": "your_api_key" }
    }
  }
}
```

As a safe first check, ask your agent: *"List my Redash data sources and dashboards. Do not make any changes."*

## 💡 Common Use Cases

| Scenario | Example request | Main tools |
|----------|-----------------|------------|
| Explore data without creating a query | "Run `SELECT ... LIMIT 10` on data source 1 and show me the columns." | `execute_sql` |
| Build a dashboard from SQL | "Create a query, verify it runs, add a line chart and put it on a new dashboard." | `create_query`, `execute_query`, `create_visualization`, `create_dashboard`, `add_widget` |
| Add a global date filter | "Add dashboard-level start/end date parameters to these widgets." | `set_query_parameters`, `set_widget_parameters` |
| Fix a widget layout | "Move this widget to row 2, full width — don't recreate it." | `update_widget` |
| Change one query parameter | "Add an enum parameter for platform, keep the existing date parameters." | `set_query_parameters(merge=True)` |
| Debug a failing query | "Why does this query fail? Show the actual Redash error." | `execute_query` / `execute_sql` |
| Get full results | "Fetch all rows of the last result, 100 at a time." | `get_query_result` |

Start with `redash_help(category="quickstart")` inside your MCP client to discover the recommended workflow for each task.

## 📚 Documentation

| Document | Description |
|----------|-------------|
| 📦 [Installation](docs/installation.md) | Docker Compose (dev/prod), from source, run modes |
| ⚙️ [Configuration](docs/configuration.md) | Environment variables, auth options, Compose tunables |
| 🚀 [Deployment](docs/deployment.md) | Production deployment, verification, troubleshooting |
| 🔐 [Client Config](docs/client-config.md) | MCP client setup (Claude Desktop, CodeBuddy, etc.), multi-tenant auth |
| 📖 [API Reference](docs/api-reference.md) | All 40 tools, parameter conventions, error handling |
| ❓ [FAQ](docs/faq.md) | Common issues and solutions |

## ⚠️ Verify After Modifying

Saving is not the same as working. Many Redash errors only surface at execution/render time:

- After changing SQL or parameters → re-run `execute_query`
- Enum/query parameters: bad `enumOptions` format or invalid `queryId` pass validation on save but fail on execution (this server validates what it can up-front)
- After editing widgets → `get_dashboard(compact=True)` to confirm layout and mappings
- After editing visualization options → `get_visualization` to confirm the merged result

All write tools return a `hint` field with the recommended verification step.

## 🤝 Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for project changes ([中文](CONTRIBUTING.zh-CN.md)).

## 📄 License

[Apache-2.0](LICENSE)

## 🙏 Acknowledgments

Built with the official [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk), inspired by the Redash community and open-source Redash MCP servers (ad-hoc SQL execution and SQL safety guard ideas).
