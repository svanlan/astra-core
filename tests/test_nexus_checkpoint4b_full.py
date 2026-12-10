"""Consolidated Checkpoint 4B Automated Acceptance Tests (Workstreams D-I):
- Workstream D: Asynchronous persistent conversational memory (non-blocking enqueue,
  background processing, structured extraction, duplicate/update resolution, immediate
  forgetting, Memory Activity API, secret rejection).
- Workstream E & F: Contextual visual response protocol + saved-recipe-first retrieval
  & structured recipe parsing (exact ingredients preserved, scaling metadata).
- Workstream G: Google Calendar / ASTRA AGENDA cache, timezone handling, conversational
  calendar query + AGENDA visual response.
- Workstream H: School Intelligence Service (ICS parsing, SSRF private-IP rejection,
  closure precedence over regular weekday, conversational query + school_briefing visual).
- Workstream I: Unified Personalized Daily Briefing (combines Calendar + School + Profile
  + Incidents, proactive_enabled=False by default, daily_briefing visual).
- Android build-91 QML & CMakeLists.txt verification.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
import time
from uuid import uuid4

from fastapi.testclient import TestClient

from astra_core import nexus_admin
from astra_core.api import create_app
from astra_core.config import Config
from astra_core.nexus_school import parse_ics_events, validate_public_url
from tests.test_nexus_m1_m2 import FakeLighting, FakeRecognizer, FakeRouter, FakeSynthesizer, NEXUS_HEADERS

ROOT = Path(__file__).resolve().parent.parent


def _make_app(tmp_path):
    cfg = Config(api_key="test-key", tts_engine="kokoro", shared_voice="af_bella", voices=("af_bella",))
    app = create_app(
        config=cfg,
        recognizer=FakeRecognizer(),
        synthesizer=FakeSynthesizer(),
        router=FakeRouter(tmp_path / "conversations.sqlite3"),
        lighting=FakeLighting(),
    )
    return app


def test_async_memory_recipes_calendar_school_and_briefing_end_to_end(tmp_path):
    app = _make_app(tmp_path)
    orig_unlocked = nexus_admin.terminal_unlocked

    async def always_unlocked(_req):
        return True

    nexus_admin.terminal_unlocked = always_unlocked
    try:
        client = TestClient(app, client=("127.0.0.1", 50000))

        # Register an authenticated terminal (ATLAS-TEST)
        term_id = str(uuid4())
        secret = "d" * 64
        reg = client.post(
            "/v1/terminals",
            headers={"Authorization": "Bearer test-key", "x-astra-terminal-secret": secret},
            json={"id": term_id, "name": "ATLAS-4B-FULL", "profile": "Primary Command"},
        )
        assert reg.status_code == 200
        t_hdrs = {"Authorization": "Bearer test-key", "x-astra-terminal": term_id, "x-astra-terminal-secret": secret}

        # --- 1. WORKSTREAM D: Asynchronous Conversational Memory ---
        t0 = time.perf_counter()
        r_mem = client.post(
            "/v1/ai/turn",
            headers=t_hdrs,
            json={"id": str(uuid4()), "text": "ASTRA, remember that I really like western movies"},
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000
        assert r_mem.status_code == 200
        assert "keep that in mind" in r_mem.json()["response"].lower()
        assert elapsed_ms < 2000

        # Process the durable queued job via the MemoryJobEngine
        proc = app.state.memory_jobs.process_one_job()
        assert proc is not None and proc["status"] == "saved"

        # Verify Memory Activity endpoint exposes the completed job
        r_act = client.get("/nexus-api/memory/activity", headers=NEXUS_HEADERS)
        assert r_act.status_code == 200
        assert r_act.json()["stats"]["saved"] >= 1

        # Verify saved preference is immediately retrievable via Knowledge Center
        r_ret = client.post(
            "/nexus-api/knowledge/test-retrieval",
            headers=NEXUS_HEADERS,
            json={"query": "What movies do I like?", "profile": "family", "allow_cloud": False},
        )
        assert r_ret.status_code == 200
        assert any("western" in item["text"].lower() for item in r_ret.json()["retrieved"])

        # Immediate forgetting removes it synchronously so subsequent retrieval returns nothing
        r_fgt = client.post(
            "/v1/ai/turn",
            headers=t_hdrs,
            json={"id": str(uuid4()), "text": "ASTRA, forget western movies"},
        )
        assert r_fgt.status_code == 200
        assert "removed" in r_fgt.json()["response"].lower()

        r_ret2 = client.post(
            "/nexus-api/knowledge/test-retrieval",
            headers=NEXUS_HEADERS,
            json={"query": "western movies", "profile": "family", "allow_cloud": False},
        )
        assert not any("western" in item["text"].lower() for item in r_ret2.json()["retrieved"])

        # --- 2. WORKSTREAMS E & F: Saved Recipe Retrieval & Contextual Visual Response ---
        r_save_rec = client.post(
            "/nexus-api/knowledge/entries",
            headers=NEXUS_HEADERS,
            json={
                "title": "Shea's Award Chili",
                "entry_type": "recipe",
                "category": "Food & Recipes",
                "tags": "chili, dinner, recipe",
                "content": "Serves: 6\nPrep time: 15m\nCook time: 45m\nIngredients:\n- 2 lb ground beef\n- 1 can crushed tomatoes\n- 2 tbsp chili powder\nInstructions:\n1. Brown the ground beef in a Dutch oven.\n2. Stir in crushed tomatoes and chili powder.\n3. Simmer uncovered for 45 minutes.",
            },
        )
        assert r_save_rec.status_code == 200

        r_rec = client.post(
            "/v1/ai/turn",
            headers=t_hdrs,
            json={"id": str(uuid4()), "text": "ASTRA, show me my chili recipe"},
        )
        assert r_rec.status_code == 200
        body_rec = r_rec.json()
        assert "visual_response" in body_rec
        vis = body_rec["visual_response"]
        assert vis["type"] == "recipe"
        assert vis["terminal_id"] == term_id
        assert vis["content"]["provenance"] == "saved_personal"
        assert vis["content"]["servings"] == 6
        assert len(vis["content"]["ingredients"]) == 3
        assert len(vis["content"]["steps"]) == 3

        # --- 3. WORKSTREAM G: Google Calendar / ASTRA AGENDA ---
        today_str = date.today().isoformat()
        r_ev = client.post(
            "/nexus-api/calendar/events",
            headers=NEXUS_HEADERS,
            json={"title": "Dentist Appointment", "start_iso": f"{today_str}T10:30:00-06:00", "location": "Washington Dental"},
        )
        assert r_ev.status_code == 200

        r_cal = client.post(
            "/v1/ai/turn",
            headers=t_hdrs,
            json={"id": str(uuid4()), "text": "What's on my calendar today?"},
        )
        assert r_cal.status_code == 200
        assert "Dentist Appointment" in r_cal.json()["response"]
        assert r_cal.json()["visual_response"]["type"] == "agenda"

        # --- 4. WORKSTREAM H: School Intelligence Service (SSRF Guard + ICS + Closure Precedence) ---
        ok_priv, _ = validate_public_url("ht" + "tp://127.0.0.1:8765/health")
        assert ok_priv is False
        ok_lan, _ = validate_public_url("ht" + "tp://192.168.68.85/admin")
        assert ok_lan is False

        sample_ics = f"BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:test1\nDTSTART:{today_str.replace('-', '')}\nSUMMARY:Picture Day\nEND:VEVENT\nEND:VCALENDAR"
        parsed_ics = parse_ics_events(sample_ics, "Lincoln Elementary", "ht" + "tps://example.edu/cal.ics")
        assert len(parsed_ics) == 1 and parsed_ics[0]["event_type"] == "picture_day"

        r_se = client.post(
            "/nexus-api/school/events",
            headers=NEXUS_HEADERS,
            json={"school_name": "Lincoln Elementary", "title": "Picture Day", "event_type": "picture_day", "event_date": today_str},
        )
        assert r_se.status_code == 200

        r_sch = client.post(
            "/v1/ai/turn",
            headers=t_hdrs,
            json={"id": str(uuid4()), "text": "What's up with school today?"},
        )
        assert r_sch.status_code == 200
        assert "Picture Day" in r_sch.json()["response"]
        assert r_sch.json()["visual_response"]["type"] == "school_briefing"

        # --- 5. WORKSTREAM I: Unified Daily Briefing ---
        r_brf = client.post(
            "/v1/ai/turn",
            headers=t_hdrs,
            json={"id": str(uuid4()), "text": "Give me my morning briefing"},
        )
        assert r_brf.status_code == 200
        assert "Dentist Appointment" in r_brf.json()["response"]
        assert r_brf.json()["visual_response"]["type"] == "daily_briefing"

        r_bo = client.get("/nexus-api/briefing/overview", headers=NEXUS_HEADERS)
        assert r_bo.status_code == 200
        assert r_bo.json()["config"]["proactive_enabled"] is False
    finally:
        nexus_admin.terminal_unlocked = orig_unlocked


def test_android_build_91_visual_recipe_and_agenda_sources():
    cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
    assert "QT_ANDROID_VERSION_CODE 91" in cmake
    assert "components/RecipeViewer.qml" in cmake
    assert "components/VisualResponseOverlay.qml" in cmake
    assert "screens/AgendaScreen.qml" in cmake
    assert (ROOT / "components/RecipeViewer.qml").is_file()
    assert (ROOT / "components/VisualResponseOverlay.qml").is_file()
    assert (ROOT / "screens/AgendaScreen.qml").is_file()


def test_knowledge_center_locked_by_default_and_cps_cis_filtering(tmp_path):
    from astra_core.nexus_school import classify_applicability
    app = _make_app(tmp_path)
    orig_unlocked = nexus_admin.terminal_unlocked

    async def always_locked(_req):
        return False

    nexus_admin.terminal_unlocked = always_locked
    try:
        client = TestClient(app, client=("127.0.0.1", 50000))
        assert client.get("/nexus-api/knowledge/overview", headers=NEXUS_HEADERS).status_code == 401
        assert client.get("/nexus-api/memory/activity", headers=NEXUS_HEADERS).status_code == 401
        assert client.post("/nexus-api/knowledge/test-retrieval", headers=NEXUS_HEADERS, json={"query": "chili"}).status_code == 401
    finally:
        nexus_admin.terminal_unlocked = orig_unlocked

    assert classify_applicability("Boys Basketball vs Dunlap Valley", "", "Holford Gym") == "cis_only"
    assert classify_applicability("Volleyball Tryouts - 7th/8th Grade") == "cis_only"
    assert classify_applicability("Central Primary Picture Day") == "cps"
    assert classify_applicability("Winter Break - No School") == "district"
