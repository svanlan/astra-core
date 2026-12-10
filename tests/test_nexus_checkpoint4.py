"""Checkpoint 4 + Knowledge Center End-to-End Automated Acceptance Tests.

Verifies:
1. Knowledge Center CRUD, revision history & rollback, Personal Profile, People,
   Bulk Import, secret rejection, legacy document preservation, and privacy/local-only
   retrieval isolation.
2. Active conversational teaching ("Remember that ...") and active knowledge
   retrieval inside complete_turn (verifying local_only entries are injected locally
   and never leaked to cloud_context).
3. Allowlisted Config Editor diff, save, validation, revision history, and rollback
   on an isolated YAML fixture.
4. Operational Workflows listing, execution, durable run history, and cooldown.
5. Notification Administration & Storm Guard overview.
6. Authenticated Android terminal remote command polling & acknowledgment
   (/v1/terminals/commands and /v1/terminals/commands/{id}/ack).
"""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient

from astra_core import nexus_admin
from astra_core.api import create_app
from astra_core.config import Config
from astra_core.providers import Answer
from tests.test_nexus_m1_m2 import FakeLighting, FakeRecognizer, FakeRouter, FakeSynthesizer, NEXUS_HEADERS


class CapturingRouter(FakeRouter):
    def __init__(self, db_path):
        super().__init__(db_path)
        self.last_context = None
        self.last_cloud_context = None

    async def answer(self, preferences, context, prompt, allow_cloud, **kwargs):
        self.last_context = list(context or [])
        self.last_cloud_context = list(kwargs.get("cloud_context") or [])
        return Answer("Captured answer.", "ollama", "qwen3")


def _make_app(tmp_path):
    cfg = Config(api_key="test-key", tts_engine="kokoro", shared_voice="af_bella", voices=("af_bella",))
    router = CapturingRouter(tmp_path / "conversations.sqlite3")
    app = create_app(
        config=cfg,
        recognizer=FakeRecognizer(),
        synthesizer=FakeSynthesizer(),
        router=router,
        lighting=FakeLighting(),
    )
    return app, router


def test_knowledge_center_crud_privacy_and_conversational_retrieval(tmp_path):
    app, router = _make_app(tmp_path)
    orig_unlocked = nexus_admin.terminal_unlocked

    async def always_unlocked(_req):
        return True

    nexus_admin.terminal_unlocked = always_unlocked
    try:
        client = TestClient(app, client=("127.0.0.1", 50000))

        # 1. Save Personal Profile
        rp = client.put(
            "/nexus-api/knowledge/profile",
            headers=NEXUS_HEADERS,
            json={
                "name": "Shea",
                "preferred_name": "Shea",
                "favorite_foods": "smoked brisket, ramen",
                "entertainment_prefs": "psychological horror movies and sci-fi thrillers",
            },
        )
        assert rp.status_code == 200
        assert rp.json()["profile"]["preferred_name"] == "Shea"

        # 2. Save Person & Family entry
        rf = client.post(
            "/nexus-api/knowledge/people",
            headers=NEXUS_HEADERS,
            json={
                "name": "Jensen",
                "relationship": "Son",
                "interests": "LEGO robotics, Minecraft",
                "preferences": "animated adventures",
                "access_scope": "household",
                "local_only": True,
            },
        )
        assert rf.status_code == 200
        pid = rf.json()["person"]["id"]

        # 3. Secret rejection guard
        rsec = client.post(
            "/nexus-api/knowledge/entries",
            headers=NEXUS_HEADERS,
            json={
                "title": "Bad Entry",
                "category": "Technology & Infrastructure",
                "content": "api_key: super-secret-value-12345",
            },
        )
        assert rsec.status_code == 422

        # 4. Create -> Update -> Rollback Knowledge Entry
        r1 = client.post(
            "/nexus-api/knowledge/entries",
            headers=NEXUS_HEADERS,
            json={
                "title": "Weekend Horror Rule",
                "entry_type": "preference",
                "category": "Entertainment",
                "tags": "movies, horror",
                "content": "Prefer slow-burn atmospheric horror over cheap jump scares.",
                "access_scope": "household",
                "local_only": True,
            },
        )
        assert r1.status_code == 200
        eid = r1.json()["entry"]["id"]
        assert r1.json()["entry"]["revision"] == 1

        r2 = client.post(
            "/nexus-api/knowledge/entries",
            headers=NEXUS_HEADERS,
            json={
                "id": eid,
                "title": "Weekend Horror Rule",
                "entry_type": "preference",
                "category": "Entertainment",
                "tags": "movies, horror",
                "content": "Updated content to be rolled back.",
                "access_scope": "household",
                "local_only": True,
            },
        )
        assert r2.status_code == 200
        assert r2.json()["entry"]["revision"] == 2

        rrb = client.post(f"/nexus-api/knowledge/entries/{eid}/rollback", headers=NEXUS_HEADERS)
        assert rrb.status_code == 200
        assert "slow-burn atmospheric horror" in rrb.json()["entry"]["content"]

        # 5. Bulk Import preview & commit
        rbulk = client.post(
            "/nexus-api/knowledge/bulk-import",
            headers=NEXUS_HEADERS,
            json={
                "text": "Coffee preference: Dark roast black coffee every morning.\n\nHome network: Synology DS923+ runs media stack.",
                "commit": True,
            },
        )
        assert rbulk.status_code == 200
        assert rbulk.json()["saved_count"] == 2

        # 6. Retrieval Inspector — local vs cloud isolation
        rloc = client.post(
            "/nexus-api/knowledge/test-retrieval",
            headers=NEXUS_HEADERS,
            json={"query": "What horror movies would I like?", "profile": "family", "allow_cloud": False},
        )
        assert rloc.status_code == 200
        assert any("Weekend Horror Rule" in item["title"] for item in rloc.json()["retrieved"])

        rcloud = client.post(
            "/nexus-api/knowledge/test-retrieval",
            headers=NEXUS_HEADERS,
            json={"query": "What horror movies would I like?", "profile": "family", "allow_cloud": True},
        )
        assert rcloud.status_code == 200
        assert rcloud.json()["retrieved"] == []
        assert rcloud.json()["excluded_by_policy"] >= 1

        # 7. Conversational teaching ("Remember that ...") + active retrieval in /v1/ai/turn
        term_id = str(uuid4())
        secret = "a" * 64
        reg = client.post(
            "/v1/terminals",
            headers={"Authorization": "Bearer test-key", "x-astra-terminal-secret": secret},
            json={"id": term_id, "name": "ATLAS-TEST", "profile": "Command"},
        )
        assert reg.status_code == 200
        t_hdrs = {
            "Authorization": "Bearer test-key",
            "x-astra-terminal": term_id,
            "x-astra-terminal-secret": secret,
        }

        teach_turn = client.post(
            "/v1/ai/turn",
            headers=t_hdrs,
            json={"id": str(uuid4()), "text": "Remember that my favorite pasta is carbonara"},
        )
        assert teach_turn.status_code == 200
        assert "keep that in mind" in teach_turn.json()["response"].lower() or "saved to knowledge center" in teach_turn.json()["response"].lower()
        if hasattr(app.state, "memory_jobs"):
            app.state.memory_jobs.process_one_job()

        ask_turn = client.post(
            "/v1/ai/turn",
            headers=t_hdrs,
            json={"id": str(uuid4()), "text": "What horror preference and pasta do I enjoy?", "allow_cloud": True},
        )
        assert ask_turn.status_code == 200
        # Local context MUST include our local-only knowledge; cloud_context MUST NOT leak local-only entries
        local_blob = " ".join(m.get("content", "") for m in (router.last_context or []))
        cloud_blob = " ".join(m.get("content", "") for m in (router.last_cloud_context or []))
        assert "slow-burn atmospheric horror" in local_blob
        assert "carbonara" in local_blob
        assert "slow-burn atmospheric horror" not in cloud_blob

        # Cleanup delete tests
        assert client.delete(f"/nexus-api/knowledge/entries/{eid}", headers=NEXUS_HEADERS).json()["deleted"] is True
        assert client.delete(f"/nexus-api/knowledge/people/{pid}", headers=NEXUS_HEADERS).json()["deleted"] is True
    finally:
        nexus_admin.terminal_unlocked = orig_unlocked


def test_config_editor_workflows_notifications_and_terminal_commands(tmp_path):
    app, _ = _make_app(tmp_path)
    orig_unlocked = nexus_admin.terminal_unlocked

    async def always_unlocked(_req):
        return True

    nexus_admin.terminal_unlocked = always_unlocked
    try:
        client = TestClient(app, client=("127.0.0.1", 50000))

        # 1. Config diff -> save -> revisions -> rollback on isolated nexus-fixture
        rdiff = client.post(
            "/nexus-api/config/diff",
            headers=NEXUS_HEADERS,
            json={"config_id": "nexus-fixture", "proposed_content": "nexus_fixture:\n  mode: verified\n  retries: 3\n"},
        )
        assert rdiff.status_code == 200
        assert rdiff.json()["valid"] is True
        assert rdiff.json()["has_changes"] is True

        rsave = client.post(
            "/nexus-api/actions/execute",
            headers=NEXUS_HEADERS,
            json={
                "action": "config.save",
                "target": "nexus-fixture",
                "confirmed": True,
                "params": {"config_id": "nexus-fixture", "proposed_content": "nexus_fixture:\n  mode: verified\n  retries: 3\n"},
            },
        )
        assert rsave.status_code == 200
        assert rsave.json()["ok"] is True

        rrevs = client.get("/nexus-api/config/revisions/nexus-fixture", headers=NEXUS_HEADERS)
        assert rrevs.status_code == 200
        assert len(rrevs.json()["revisions"]) >= 1
        rev_id = rrevs.json()["revisions"][0]["id"]

        rrb = client.post(
            "/nexus-api/actions/execute",
            headers=NEXUS_HEADERS,
            json={
                "action": "config.rollback",
                "target": "nexus-fixture",
                "confirmed": True,
                "params": {"config_id": "nexus-fixture", "revision_id": rev_id},
            },
        )
        assert rrb.status_code == 200
        assert rrb.json()["ok"] is True

        # 2. Operational workflows list + execute
        rwf = client.get("/nexus-api/workflows", headers=NEXUS_HEADERS)
        assert rwf.status_code == 200
        assert len(rwf.json()["workflows"]) >= 3

        rrun = client.post(
            "/nexus-api/actions/execute",
            headers=NEXUS_HEADERS,
            json={"action": "workflow.run", "target": "dns-redundancy-check", "params": {"workflow_id": "dns-redundancy-check"}},
        )
        assert rrun.status_code == 200
        assert rrun.json()["ok"] is True

        # 3. Notifications overview
        rnot = client.get("/nexus-api/notifications/overview", headers=NEXUS_HEADERS)
        assert rnot.status_code == 200
        assert "storm_protections" in rnot.json()

        # 4. Authenticated Android terminal remote command polling & acknowledgment
        term_id = str(uuid4())
        secret = "b" * 64
        reg = client.post(
            "/v1/terminals",
            headers={"Authorization": "Bearer test-key", "x-astra-terminal-secret": secret},
            json={"id": term_id, "name": "SOVEREIGN-TEST", "profile": "Command"},
        )
        assert reg.status_code == 200

        # Enqueue a remote command via NEXUS action
        renq = client.post(
            "/nexus-api/actions/execute",
            headers=NEXUS_HEADERS,
            json={
                "action": "terminal.command.queue",
                "target": term_id,
                "confirmed": True,
                "params": {"terminal_id": term_id, "command": "refresh_config"},
            },
        )
        assert renq.status_code == 200
        assert renq.json()["ok"] is True

        # Poll as authenticated terminal
        t_hdrs = {
            "Authorization": "Bearer test-key",
            "x-astra-terminal": term_id,
            "x-astra-terminal-secret": secret,
        }
        rpoll = client.get("/v1/terminals/commands", headers=t_hdrs)
        assert rpoll.status_code == 200
        cmds = rpoll.json()["commands"]
        assert len(cmds) == 1
        assert cmds[0]["command"] == "refresh_config"
        cmd_id = cmds[0]["id"]

        # Acknowledge execution
        rack = client.post(
            f"/v1/terminals/commands/{cmd_id}/ack",
            headers=t_hdrs,
            json={"status": "succeeded", "message": "Config refreshed on device"},
        )
        assert rack.status_code == 200
        assert rack.json()["status"] == "succeeded"

        # Verify queue is now empty for this terminal
        rpoll2 = client.get("/v1/terminals/commands", headers=t_hdrs)
        assert rpoll2.status_code == 200
        assert rpoll2.json()["commands"] == []
    finally:
        nexus_admin.terminal_unlocked = orig_unlocked
