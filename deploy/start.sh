#!/usr/bin/env bash
# Starts the WhatsApp bridge and the remote MCP server in one container and
# keeps all state on the /data volume. If either process stops, the container
# exits so the host (Railway's restart policy, Docker's --restart) starts it
# again with both running.
set -uo pipefail

DATA_DIR="${DATA_DIR:-/data}"
APP_DIR="${APP_DIR:-/app}"
STORE_DIR="$DATA_DIR/store"
mkdir -p "$DATA_DIR/outbox"
chmod 700 "$DATA_DIR" 2>/dev/null || true

# A mount point sits on a different device from the container's root.
if [ "$(stat -c %d "$DATA_DIR")" = "$(stat -c %d /)" ]; then
  echo "WARNING: $DATA_DIR is not a persistent volume, so WhatsApp will be unlinked on every restart."
  echo "         On Railway, add a Volume to this service with the mount path $DATA_DIR."
fi

export PORT="${PORT:-8080}"
export WHATSAPP_BRIDGE_PORT="${WHATSAPP_BRIDGE_PORT:-8081}"
if [ "$PORT" = "$WHATSAPP_BRIDGE_PORT" ]; then
  echo "ERROR: PORT and WHATSAPP_BRIDGE_PORT are both $PORT. Use PORT=8080." >&2
  exit 1
fi

# The bridge's REST API stays inside the container; only the MCP server is public.
export WHATSAPP_API_URL="http://localhost:${WHATSAPP_BRIDGE_PORT}/api"
export WHATSAPP_DB_PATH="$STORE_DIR/messages.db"
export WHATSMEOW_DB_PATH="$STORE_DIR/whatsapp.db"
# No webhook receiver runs here, and auto-downloads would fill a small volume;
# the download_media and view_media tools still fetch media on request.
export WEBHOOK_ENABLED="${WEBHOOK_ENABLED:-false}"
export WHATSAPP_AUTO_DOWNLOAD_MEDIA="${WHATSAPP_AUTO_DOWNLOAD_MEDIA:-false}"
export WHATSAPP_MEDIA_ROOTS="${WHATSAPP_MEDIA_ROOTS:-$DATA_DIR/outbox}"
export WHATSAPP_DEVICE_NAME="${WHATSAPP_DEVICE_NAME:-Claude connector}"
# Hosted logs are kept by the provider: keep message text out of them.
export WHATSAPP_LOG_MESSAGE_TEXT="${WHATSAPP_LOG_MESSAGE_TEXT:-false}"
export WHATSAPP_LOG_LEVEL="${WHATSAPP_LOG_LEVEL:-INFO}"

if [ -z "${WHATSAPP_PHONE:-}" ]; then
  echo "NOTE: WHATSAPP_PHONE is not set, so no pairing code will be shown."
  echo "      If WhatsApp isn't linked yet, add WHATSAPP_PHONE (country code + number, digits only) under Variables."
fi

# The bridge keeps its files in ./store, so run it from the volume.
cd "$DATA_DIR" || exit 1
"$APP_DIR/bin/whatsapp-bridge" &
bridge_pid=$!

# The MCP server opens messages.db read-only, so let the bridge create it first.
for _ in $(seq 1 60); do
  [ -f "$WHATSAPP_DB_PATH" ] && break
  kill -0 "$bridge_pid" 2>/dev/null || break
  sleep 1
done

cd "$APP_DIR/whatsapp-mcp-server" || exit 1
"$APP_DIR/whatsapp-mcp-server/.venv/bin/python" remote_server.py &
mcp_pid=$!

shutdown() {
  kill -TERM "$bridge_pid" "$mcp_pid" 2>/dev/null
  wait "$bridge_pid" "$mcp_pid" 2>/dev/null
  exit 0
}
trap shutdown TERM INT

wait -n "$bridge_pid" "$mcp_pid"
status=$?
echo "A process stopped (exit code $status); stopping the container so it restarts." >&2
kill -TERM "$bridge_pid" "$mcp_pid" 2>/dev/null
wait 2>/dev/null
exit 1
