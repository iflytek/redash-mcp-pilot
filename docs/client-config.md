# Client Config

## Generic HTTP MCP client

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

Some clients use `"type": "sse"` for the same endpoint — both work with this server.

## Claude Desktop

Claude Desktop supports remote MCP servers via `mcp-remote`:

```json
{
  "mcpServers": {
    "redash": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "http://localhost:8000/mcp",
               "--header", "X-Redash-Api-Key: your_api_key"]
    }
  }
}
```

## CodeBuddy / Cursor

Use the streamable-http URL with headers as in the generic example. For CodeBuddy stdio bridges, point the bridge at the HTTP endpoint and set the API key via environment or headers.

## Multi-tenant: email/password auth

Instead of an API key, each caller can authenticate with its own Redash account:

```json
{
  "mcpServers": {
    "redash": {
      "type": "streamable-http",
      "url": "http://localhost:8000/mcp",
      "headers": {
        "X-Redash-Email": "user@example.com",
        "X-Redash-Password": "secret"
      }
    }
  }
}
```

The server logs in once per email and caches the API key in memory.

## Notes

- Header names are case-insensitive.
- If your client cannot send custom headers, set `REDASH_API_KEY` on the server as the shared fallback.
- The endpoint path is `/mcp` (no trailing slash required by this server).
