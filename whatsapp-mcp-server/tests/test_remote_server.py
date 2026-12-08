"""Tests for the hosted connector entry point (remote_server.py)."""

import stat

import pytest

import remote_server


class TestLoadOrCreateSecret:
    def test_creates_private_secret_once_and_reuses_it(self, tmp_path, monkeypatch):
        monkeypatch.delenv("MCP_SECRET", raising=False)
        path = tmp_path / "store" / ".mcp-secret"

        first = remote_server.load_or_create_secret(path)
        second = remote_server.load_or_create_secret(path)

        assert first == second
        assert len(first) >= remote_server.MIN_SECRET_LENGTH
        assert stat.S_IMODE(path.stat().st_mode) == 0o600

    def test_env_secret_wins(self, tmp_path, monkeypatch):
        monkeypatch.setenv("MCP_SECRET", "a" * 30)
        path = tmp_path / ".mcp-secret"
        path.write_text("stored-secret-stored-secret-stored")

        assert remote_server.load_or_create_secret(path) == "a" * 30

    @pytest.mark.parametrize("bad", ["short", "has spaces in it but is long enough", "slash/in/the/secret/value/x"])
    def test_rejects_weak_or_unsafe_env_secret(self, tmp_path, monkeypatch, bad):
        monkeypatch.setenv("MCP_SECRET", bad)
        with pytest.raises(SystemExit, match="MCP_SECRET"):
            remote_server.load_or_create_secret(tmp_path / ".mcp-secret")


class TestPublicBaseUrl:
    @pytest.mark.parametrize(
        ("public", "railway", "expected"),
        [
            (None, None, None),
            (None, "app.up.railway.app", "https://app.up.railway.app"),
            ("https://wa.example.com/", "app.up.railway.app", "https://wa.example.com"),
            ("wa.example.com", None, "https://wa.example.com"),
        ],
    )
    def test_prefers_public_domain_then_railway(self, monkeypatch, public, railway, expected):
        for name, value in (("PUBLIC_DOMAIN", public), ("RAILWAY_PUBLIC_DOMAIN", railway)):
            if value is None:
                monkeypatch.delenv(name, raising=False)
            else:
                monkeypatch.setenv(name, value)
        assert remote_server.public_base_url() == expected
