# Manga Multi-Agent MCP Server

Local-first MCP server for `/home/dtyubuntu/manga-multi-agent`.

## Why this setup
- Reuses the project's existing Python pipeline without Node or wrappers.
- Starts as **stdio** MCP server, debuggable locally and consumable by Hermes.
- Designed to move to public **HTTP** later via the same `mcp` SDK.

## Tools exposed

- `archive(title?)` — full pipeline run
- `resolve(title?)` — chapter resolution only
- `status` — pipeline/output status
- `list_outputs` — list artifacts
- `clean(all?)` — remove old outputs
- `set_title(title)` — update `config.yaml`

## Local usage / Hermes MCP config

```yaml
mcp_servers:
  manga:
    command: "python3"
    args: ["/home/dtyubuntu/manga-multi-agent/mcp/server.py"]
```

Restart Hermes after editing MCP config.

## Public usage later

Keep this entrypoint for stdio. Create a separate `mcp/http_app.py` using `mcp.server.streamable_http` or `mcp.server.sse` behind uvicorn / API gateway.
