import asyncio
import sqlite3
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from astra_core.api import create_app
from astra_core.config import Config
from astra_core.intelligence import AIConfig, Router
from astra_core.memory import Memory, timestamp
from astra_core.operations import ConfigurationError, check_storage, diagnostics, load_configuration
from astra_core.providers import ProviderError
from astra_core.state import backup, restore, verify


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    import os

    for key in tuple(os.environ):
        if key.startswith(("ASTRA_", "HOME_ASSISTANT_", "OPENAI_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("ASTRA_MEMORY_DB", str(tmp_path / "data" / "conversations.sqlite3"))


def test_default_and_configured_paths(monkeypatch, tmp_path):
    settings = load_configuration()
    assert settings.core.host == "localhost"
    assert settings.ai.db == tmp_path / "data" / "conversations.sqlite3"
    assert not settings.home.enabled and not settings.router.configured_cloud
    assert check_storage(settings.ai.db)
    assert (settings.ai.db.stat().st_mode & 0o777) == 0o600
    monkeypatch.delenv("ASTRA_MEMORY_DB")
    assert load_configuration().ai.db == Path.home() / ".local/share/astra/conversations.sqlite3"


def test_lan_authentication_required_and_validation_redacts(monkeypatch):
    monkeypatch.setenv("ASTRA_HOST", "0.0.0.0")
    with pytest.raises(ConfigurationError, match="Set ASTRA_API_KEY"):
        load_configuration()
    monkeypatch.setenv("ASTRA_API_KEY", "test-core-token-123")
    assert load_configuration().core.host == "0.0.0.0"
    monkeypatch.setenv("ASTRA_PORT", "do-not-print-raw-value")
    with pytest.raises(ConfigurationError) as result:
        load_configuration()
    assert "do-not-print-raw-value" not in str(result.value)


def test_home_config_requires_token_when_enabled(monkeypatch):
    monkeypatch.setenv("HOME_ASSISTANT_ENABLED", "true")
    monkeypatch.setenv("HOME_ASSISTANT_URL", "http://192.168.1.10:8123")
    with pytest.raises(ConfigurationError, match="HOME_ASSISTANT_TOKEN"):
        load_configuration()


def test_liveness_and_readiness_are_independent(tmp_path):
    db = tmp_path / "conversations.db"
    db.mkdir()
    router = Router(AIConfig(db=db))
    with TestClient(create_app(Config(), router=router)) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/ready").status_code == 503
        db.rmdir()
        assert client.get("/ready").json() == {"status": "ok"}
        assert client.get("/version").json()["api"] == 1


def test_online_backup_includes_wal_and_preserves_terminal_proof(tmp_path):
    original = tmp_path / "mac.sqlite3"
    ubuntu = tmp_path / "ubuntu.sqlite3"
    archive = tmp_path / "backup.sqlite3"
    terminal = str(uuid4())
    proof = "c" * 64
    Memory(original).claim(terminal, proof)
    with closing(sqlite3.connect(original)) as active:
        assert active.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        active.execute("BEGIN")
        active.execute("SELECT id FROM terminal").fetchone()
        Memory(original).preferences(terminal, {"verbosity": "Detailed"})
        memory = Memory(original)
        memory.append(memory.session(terminal), {
            "id": str(uuid4()), "cloud_consent": False, "heard": "Test message",
            "response": "Saved reply", "timestamp": timestamp(), "provider": "ollama",
            "model": "test", "input_tokens": None, "output_tokens": None, "estimated_usd": None,
            "language": "en", "lighting": {"targets": ["light.example"]},
        })
        assert Path(f"{original}-wal").is_file()
        backup(original, archive)
        with pytest.raises(FileExistsError):
            backup(original, archive)
    verify(archive)

    restore(archive, ubuntu, tmp_path)
    restored = Memory(ubuntu)
    restored.authenticate(terminal, proof)
    assert restored.preferences(terminal)["verbosity"] == "Detailed"

    with TestClient(create_app(Config(api_key="test-core-token-123"), router=Router(AIConfig(db=ubuntu)))) as client:
        headers = {
            "Authorization": "Bearer test-core-token-123",
            "X-Astra-Terminal": terminal, "X-Astra-Terminal-Secret": proof,
        }
        registration = {"id": terminal, "name": "Fire Test", "profile": "Bedside"}
        assert client.post("/v1/terminals", headers=headers, json=registration).status_code == 200
        state = client.get("/v1/ai/state", headers=headers).json()
        assert state["preferences"]["verbosity"] == "Detailed"
        assert state["history"][0]["response"] == "Saved reply"
        assert state["history"][0]["lighting"] == {"targets": ["light.example"]}
        assert client.get("/v1/ai/state", headers={**headers, "X-Astra-Terminal-Secret": "d" * 64}).status_code == 403


def test_restore_keeps_previous_copy_and_refuses_invalid_input(tmp_path):
    old = tmp_path / "old.sqlite3"
    replacement = tmp_path / "new.sqlite3"
    terminal = str(uuid4())
    Memory(old).claim(terminal, "b" * 64)
    Memory(replacement).claim(terminal, "a" * 64)
    restore(replacement, old, tmp_path)
    Memory(old).authenticate(terminal, "a" * 64)
    previous, = tmp_path.glob("before-restore-*.sqlite3")
    Memory(previous).authenticate(terminal, "b" * 64)

    bad = tmp_path / "corrupt.sqlite3"
    bad.write_bytes(b"invalid SQLite database")
    with pytest.raises(sqlite3.DatabaseError):
        restore(bad, old, tmp_path)
    Memory(old).authenticate(terminal, "a" * 64)
    Path(f"{old}-wal").touch()
    with pytest.raises(ValueError, match="sidecar"):
        restore(replacement, old, tmp_path)


def test_diagnostics_reports_optional_failure_without_failing_readiness(monkeypatch):
    import astra_core.operations as operations

    monkeypatch.setenv("ASTRA_OLLAMA_MODEL", "model")
    monkeypatch.setenv("ASTRA_CLOUD_ENABLED", "true")
    settings = load_configuration()

    class OfflineRouter:
        configured_cloud = False

        async def test(self, provider, preferences):
            raise ProviderError("local_unavailable", "Ollama is unreachable.")

    http_client = httpx.AsyncClient
    monkeypatch.setattr(operations.httpx, "AsyncClient", lambda **kwargs: http_client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"status": "ok"})), **kwargs,
    ))
    report = asyncio.run(diagnostics(replace(settings, router=OfflineRouter())))
    assert report == {"configuration": "valid", "liveness": "ok", "storage": "writable",
                      "readiness": "ok", "home_assistant": "disabled",
                      "local_ai": "local_unavailable", "cloud_ai": "configuration incomplete"}
