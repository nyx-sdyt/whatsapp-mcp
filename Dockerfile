# One container that runs the WhatsApp bridge and the MCP server together, for
# hosting the connector on the internet (Railway or any Docker host) so the
# Claude apps, including the phone app, can use it as a custom connector.
# Setup guide: docs/railway-phone-setup.md
#
# Keep /data on a persistent volume: it holds the WhatsApp session, the message
# history and the connector's secret address.

# --- Go bridge -----------------------------------------------------------------
FROM golang:1.26-bookworm AS bridge
WORKDIR /src
COPY whatsapp-bridge/go.mod whatsapp-bridge/go.sum ./
RUN go mod download
COPY whatsapp-bridge/ ./
# go-sqlite3 needs cgo; the golang image ships gcc.
RUN CGO_ENABLED=1 go build -trimpath -ldflags="-s -w" -o /out/whatsapp-bridge .

# --- Runtime -------------------------------------------------------------------
FROM python:3.11-slim-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PYTHON=/usr/local/bin/python3 \
    PORT=8080

RUN pip install --no-cache-dir "uv==0.11.32"

WORKDIR /app/whatsapp-mcp-server
COPY whatsapp-mcp-server/pyproject.toml whatsapp-mcp-server/uv.lock whatsapp-mcp-server/.python-version ./
RUN uv sync --frozen --no-install-project
COPY whatsapp-mcp-server/ ./

COPY --from=bridge /out/whatsapp-bridge /app/bin/whatsapp-bridge
COPY deploy/start.sh /app/start.sh
RUN chmod 0755 /app/start.sh /app/bin/whatsapp-bridge

# No VOLUME instruction: Railway rejects it. Attach a volume at /data instead
# (docker run -v whatsapp-data:/data ... elsewhere).
EXPOSE 8080
CMD ["/app/start.sh"]
