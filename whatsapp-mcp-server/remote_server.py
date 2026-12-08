"""Serve the WhatsApp MCP tools to Claude as a remote (custom) connector.

Claude reaches a custom connector from Anthropic's cloud, so the server has to
be on the public internet, for example on Railway. This entry point:

* binds 0.0.0.0:$PORT (Railway sets PORT) and serves streamable HTTP;
* serves it only at /mcp/<secret>: every other path answers 404, so the secret
  path is the lock on your messages;
* generates the secret once and keeps it next to the WhatsApp session in the
  store directory, so it survives restarts (set MCP_SECRET to choose or rotate
  it);
* prints the full CONNECTOR URL to paste into Claude when it knows the public
  domain (RAILWAY_PUBLIC_DOMAIN on Railway, or PUBLIC_DOMAIN elsewhere).

Run main.py instead for the local stdio server used by Claude Desktop.
"""

import os
import re
import secrets
import sys
from pathlib import Path

import uvicorn
from mcp.server.transport_security import TransportSecuritySettings

import main  # noqa: F401 - importing registers the tools on main.mcp
from mcp_config import resolve_port
from whatsapp import WHATSMEOW_DB_PATH

SECRET_ENV = "MCP_SECRET"
SECRET_FILE_NAME = ".mcp-secret"
MIN_SECRET_LENGTH = 24
_SECRET_PATTERN = re.compile(r"[A-Za-z0-9_-]+")


def secret_file() -> Path:
    """The secret lives beside whatsapp.db, on the persistent volume."""
    return Path(WHATSMEOW_DB_PATH).resolve().parent / SECRET_FILE_NAME


def load_or_create_secret(path: Path) -> str:
    """Return MCP_SECRET if set, else the stored secret, else a new random one."""
    configured = os.getenv(SECRET_ENV, "").strip()
    if configured:
        if len(configured) < MIN_SECRET_LENGTH or not _SECRET_PATTERN.fullmatch(configured):
            raise SystemExit(
                f"{SECRET_ENV} must be at least {MIN_SECRET_LENGTH} characters of letters, digits, '-' or '_'."
            )
        return configured

    try:
        stored = path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        stored = ""
    if stored:
        return stored

    path.parent.mkdir(parents=True, exist_ok=True)
    secret = secrets.token_urlsafe(32)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        # Another process wrote it first; use theirs so both agree.
        return path.read_text(encoding="utf-8").strip()
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(secret + "\n")
    return secret


def public_base_url() -> str | None:
    """https://<domain> from PUBLIC_DOMAIN or Railway's RAILWAY_PUBLIC_DOMAIN, if either is set."""
    domain = (os.getenv("PUBLIC_DOMAIN") or os.getenv("RAILWAY_PUBLIC_DOMAIN") or "").strip().rstrip("/")
    if not domain:
        return None
    if not domain.startswith(("https://", "http://")):
        domain = "https://" + domain
    return domain


def build_app(secret: str):
    """The streamable-HTTP app, mounted only at the secret path."""
    server = main.mcp
    server.settings.streamable_http_path = f"/mcp/{secret}"
    # DNS-rebinding checks protect servers bound to localhost from web pages in
    # a local browser. A public server has no such browser, and the checks
    # would reject the Host header of the public domain. The secret path is the
    # access control here.
    server.settings.transport_security = TransportSecuritySettings(enable_dns_rebinding_protection=False)
    return RequestLog(server.streamable_http_app(), secret)


class RequestLog:
    """Log one line per HTTP request, with the secret masked.

    Connecting a custom connector fails with opaque messages; these lines show
    which paths the client tried and what each got back.
    """

    def __init__(self, app, secret: str):
        self.app = app
        self.secret = secret

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        status = {"code": None}

        async def capture(message):
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, capture)
        finally:
            path = scope.get("path", "").replace(self.secret, "<secret>")
            headers = dict(scope.get("headers") or [])
            agent = headers.get(b"user-agent", b"-").decode("latin-1")[:60]
            auth = "yes" if b"authorization" in headers else "no"
            print(
                f"HTTP {scope.get('method')} {path} -> {status['code']} (auth header: {auth}, agent: {agent})",
                flush=True,
            )


def announce(secret: str) -> None:
    """Print the address Claude needs. Logs are private to the project owner."""
    path = f"/mcp/{secret}"
    base = public_base_url()
    print("", flush=True)
    if base:
        print(f"CONNECTOR URL: {base}{path}", flush=True)
        print("  Paste it into Claude: Customize > Connectors > + Add > Add custom connector.", flush=True)
    else:
        print(f"CONNECTOR PATH: {path}", flush=True)
        print("  No public domain yet. On Railway: Settings > Networking > Generate Domain, then redeploy.", flush=True)
    print("  Keep it private: anyone who has it can read and send your WhatsApp messages.", flush=True)
    print("", flush=True)


def run() -> None:
    try:
        port = resolve_port(os.getenv("PORT") or os.getenv("WHATSAPP_MCP_PORT"))
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    host = os.getenv("WHATSAPP_MCP_HOST", "").strip() or "0.0.0.0"

    secret = load_or_create_secret(secret_file())
    app = build_app(secret)
    announce(secret)
    print(f"WhatsApp MCP remote server listening on {host}:{port}", file=sys.stderr, flush=True)
    # access_log is off so the secret path isn't written to the logs on every call.
    uvicorn.run(
        app,
        host=host,
        port=port,
        access_log=False,
        proxy_headers=True,
        forwarded_allow_ips="*",
        log_level="info",
    )


if __name__ == "__main__":
    run()
