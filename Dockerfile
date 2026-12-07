# ---------- Stage 1: build dependencies into a self-contained venv ----------
FROM python:3.12-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=300

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install --timeout 300 -r requirements.txt

# ---------- Stage 2: slim runtime image ----------
FROM python:3.12-slim

LABEL io.modelcontextprotocol.server.name="io.github.iflytek/redash-mcp-pilot" \
      maintainer="redash-mcp-pilot contributors" \
      description="redash-mcp-pilot - Redash MCP Server (open source)" \
      org.opencontainers.image.title="redash-mcp-pilot" \
      org.opencontainers.image.description="Production-ready MCP server for Redash: queries, visualizations, dashboards" \
      org.opencontainers.image.licenses="Apache-2.0"

RUN groupadd --gid 1001 redash && \
    useradd --uid 1001 --gid redash --create-home --shell /bin/sh redash_mcp

COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" \
    VIRTUAL_ENV="/opt/venv"

WORKDIR /app

COPY --chown=1001:1001 redash_mcp_pilot ./redash_mcp_pilot

EXPOSE 8000

ENV MCP_PORT=8000 \
    PYTHONUNBUFFERED=1

# Lightweight health check: verify the MCP port is accepting connections.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import socket; s=socket.socket(); s.settimeout(2); s.connect(('127.0.0.1', 8000)); s.close()"]

USER 1001:1001

CMD ["python", "-m", "redash_mcp_pilot"]
