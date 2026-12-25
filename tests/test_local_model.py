"""The detector only ever talks to this machine. Offline: nothing is sent."""

import pytest

from deid_roundtrip.local_model import build_model, is_loopback


def test_only_this_machine_is_local():
    for url in ("http://127.0.0.1:8001/v1", "http://localhost:11434/v1", "http://[::1]:8001/v1"):
        assert is_loopback(url)
    for url in ("https://api.anthropic.com", "http://192.168.1.10:8001/v1", "http://0.0.0.0/v1",
                "http://127.0.0.1.example.com/v1", ""):  # fmt: skip
        assert not is_loopback(url)


def test_a_remote_server_is_refused(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "any-model")
    monkeypatch.setenv("LLM_BASE_URL", "https://api.example.com/v1")
    with pytest.raises(SystemExit, match="Refused"):
        build_model()
