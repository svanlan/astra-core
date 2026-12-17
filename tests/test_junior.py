import io
import sqlite3
import importlib.util
import sys
import tempfile
import types
import unittest
import wave
from pathlib import Path

# Allow running unit tests on hosts without fastapi installed
if "fastapi" not in sys.modules and importlib.util.find_spec("fastapi") is None:
    fa = types.ModuleType("fastapi")
    fa.Request = object
    fa_resp = types.ModuleType("fastapi.responses")
    class _StubResponse:
        def __init__(self, content=b"", media_type="", headers=None, status_code=200):
            self.body = content
            self.media_type = media_type
            self.headers = dict(headers or {})
            self.status_code = status_code

    fa_resp.FileResponse = _StubResponse
    fa_resp.JSONResponse = _StubResponse
    fa_resp.Response = _StubResponse
    fa_resp.StreamingResponse = _StubResponse
    sys.modules["fastapi"] = fa
    sys.modules["fastapi.responses"] = fa_resp

from astra_core.junior import JuniorStore, install_junior_routes


def _make_wav_bytes(duration_sec: float = 1.5, sample_rate: int = 8000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * int(duration_sec * sample_rate))
    return buf.getvalue()


class _FakeApp:
    def __init__(self):
        self.state = types.SimpleNamespace()
        self.routes = {}

    def get(self, path, **_kw):
        def deco(fn):
            self.routes[("GET", path)] = fn
            return fn
        return deco

    def post(self, path, **_kw):
        def deco(fn):
            self.routes[("POST", path)] = fn
            return fn
        return deco

    def patch(self, path, **_kw):
        def deco(fn):
            self.routes[("PATCH", path)] = fn
            return fn
        return deco

    def delete(self, path, **_kw):
        def deco(fn):
            self.routes[("DELETE", path)] = fn
            return fn
        return deco

    def api_route(self, path, methods=("GET",), **_kw):
        def deco(fn):
            for m in methods:
                self.routes[(m, path)] = fn
            return fn
        return deco


class JuniorStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "astra.sqlite3"
        self.stories_dir = Path(self.tmp.name) / "bedtime-stories"
        with sqlite3.connect(self.db_path) as con:
            con.execute(
                """CREATE TABLE IF NOT EXISTS terminal_commands (
                    id TEXT PRIMARY KEY,
                    terminal_id TEXT NOT NULL,
                    command TEXT NOT NULL,
                    args_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                )"""
            )
        self.store = JuniorStore(self.db_path, self.stories_dir)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_terminal_mode_persistence_and_default(self) -> None:
        self.assertEqual(self.store.get_mode("SOVEREIGN"), "standard")
        self.store.set_mode("SOVEREIGN", "kids", updated_by="nexus")
        self.assertEqual(self.store.get_mode("SOVEREIGN"), "kids")
        # Reload from SQLite to confirm persistence across restarts
        reloaded = JuniorStore(self.db_path, self.stories_dir)
        self.assertEqual(reloaded.get_mode("SOVEREIGN"), "kids")
        self.assertEqual(reloaded.get_mode("ATLAS"), "standard")

    def test_profile_and_pin_verification(self) -> None:
        prof = self.store.get_profile()
        self.assertEqual(prof["child_name"], "Jensen")
        self.assertNotIn("parent_pin", prof)
        self.assertTrue(self.store.verify_pin("1234"))
        self.assertFalse(self.store.verify_pin("9999"))
        updated = self.store.save_profile({
            "child_name": "Jensen",
            "talk_label": "Talk to Dad",
            "talk_target": "ATLAS",
            "parent_pin": "2468",
            "permitted_devices": ["light.jensen_bedroom"],
            "entertainment_locked": True,
        })
        self.assertTrue(updated["entertainment_locked"])
        self.assertTrue(self.store.verify_pin("2468"))
        self.assertFalse(self.store.verify_pin("1234"))

    def test_bedtime_story_lifecycle_and_voice_match(self) -> None:
        story = self.store.create_story(
            title="Jensen's First Lamborghini",
            description="A bedtime adventure recorded by Dad.",
            audio_bytes=_make_wav_bytes(2.0),
            audio_ext=".wav",
            published=True,
            assigned_terminals=["SOVEREIGN"],
        )
        self.assertEqual(story["title"], "Jensen's First Lamborghini")
        self.assertAlmostEqual(story["duration_sec"], 2.0, delta=0.1)
        self.assertTrue((self.stories_dir / story["audio_file"]).exists())

        # Visible to SOVEREIGN, hidden from ATLAS
        self.assertEqual(len(self.store.list_stories(terminal_id="SOVEREIGN", published_only=True)), 1)
        self.assertEqual(len(self.store.list_stories(terminal_id="ATLAS", published_only=True)), 0)

        # Voice story matching
        matched = self.store.find_story_by_voice("Jensen's First Lamborghini", terminal_id="SOVEREIGN")
        self.assertIsNotNone(matched)
        self.assertEqual(matched["id"], story["id"])

        # Signed URL verification
        sig = self.store._sign_media(story["id"], "audio")
        self.assertTrue(self.store.verify_media_sig(story["id"], "audio", sig))
        self.assertFalse(self.store.verify_media_sig(story["id"], "audio", "bad-sig"))

        # Terminal payload includes all 12 curated YouTube calming sounds with signed stream URLs
        payload = self.store.terminal_payload("tid-sovereign", terminal_name="SOVEREIGN")
        self.assertGreaterEqual(len(payload["calming_sounds"]), 12)
        self.assertEqual(len(payload["stories"]), 1)
        for s in payload["calming_sounds"]:
            self.assertIn("/v1/junior/calming/", s["stream_url"])
            self.assertIn("sig=", s["stream_url"])

        # Reorder & delete
        story2 = self.store.create_story(
            title="Rocket to Mars",
            description="Second story",
            audio_bytes=_make_wav_bytes(1.0),
            audio_ext=".wav",
        )
        reordered = self.store.reorder_stories([story2["id"], story["id"]])
        self.assertEqual([s["id"] for s in reordered], [story2["id"], story["id"]])

        self.assertTrue(self.store.delete_story(story["id"]))
        self.assertFalse((self.stories_dir / story["audio_file"]).exists())
        self.assertEqual(len(self.store.list_stories()), 1)

    def test_kids_artwork_save_and_delete(self) -> None:
        art = self.store.save_artwork("My Rocket", b"\x89PNG\r\n\x1a\nFAKEPNG", terminal_id="SOVEREIGN")
        self.assertEqual(art["title"], "My Rocket")
        self.assertIn("/v1/junior/artwork/", art["image_url"])
        self.assertTrue((self.store.art_dir / art["filename"]).exists())
        self.assertEqual(len(self.store.list_artworks()), 1)
        self.assertTrue(self.store.delete_artwork(art["id"]))
        self.assertFalse((self.store.art_dir / art["filename"]).exists())
        self.assertEqual(len(self.store.list_artworks()), 0)

    def test_voice_command_authorization_and_mode_switch(self) -> None:
        app = _FakeApp()
        terminals = {
            "tid-atlas": (types.SimpleNamespace(name="ATLAS"), None),
            "tid-sovereign": (types.SimpleNamespace(name="SOVEREIGN"), None),
        }
        install_junior_routes(app, self.db_path, terminals, lambda _r: None, lambda _r: None, RuntimeError)
        handler = app.state.junior_voice_handler
        junior = app.state.junior

        # Non-adult caller is denied switching Kids Mode
        denied = handler("ASTRA, put SOVEREIGN in Kids Mode", "tid-atlas", caller_profile="family")
        self.assertTrue(denied["handled"])
        self.assertIn("adult", denied["response"].lower())
        self.assertEqual(junior.get_mode("tid-sovereign"), "standard")

        # Authorized adult caller switches SOVEREIGN into Kids Mode
        res = handler("ASTRA, put SOVEREIGN in Kids Mode", "tid-atlas", caller_profile="adult")
        self.assertTrue(res["handled"])
        self.assertIn("ASTRA-KIDS", res["response"])
        self.assertEqual(junior.get_mode("tid-sovereign"), "kids")

        # Terminal currently in Kids Mode cannot disable Kids Mode even if claiming adult
        kid_denied = handler("ASTRA, take SOVEREIGN out of Kids Mode", "tid-sovereign", caller_profile="adult")
        self.assertIn("adult", kid_denied["response"].lower())
        self.assertEqual(junior.get_mode("tid-sovereign"), "kids")

        # Adult on Standard ATLAS can take SOVEREIGN out of Kids Mode
        res_off = handler("ASTRA, take SOVEREIGN out of Kids Mode", "tid-atlas", caller_profile="adult")
        self.assertIn("Standard ASTRA", res_off["response"])
        self.assertEqual(junior.get_mode("tid-sovereign"), "standard")

        # Story voice command returns recorded story action
        junior.create_story(
            title="Jensen's First Lamborghini",
            description="Dad recording",
            audio_bytes=_make_wav_bytes(1.0),
            audio_ext=".wav",
            published=True,
        )
        play_res = handler("ASTRA, play Jensen's First Lamborghini", "tid-sovereign", caller_profile="family")
        self.assertTrue(play_res["handled"])
        self.assertEqual(play_res["action"]["type"], "play_bedtime_story")
        self.assertEqual(play_res["action"]["story"]["title"], "Jensen's First Lamborghini")

    def test_media_types_and_recategorization_without_reupload(self) -> None:
        song = self.store.create_story(
            title="Rocket Dance Party",
            description="Jensen's favorite song",
            audio_bytes=_make_wav_bytes(1.0),
            audio_ext=".wav",
            published=True,
            media_type="music",
        )
        self.assertEqual(song["media_type"], "music")
        self.assertFalse(song["is_video"])

        # Existing default bedtime upload can be recategorized without re-uploading audio
        orig = self.store.create_story(
            title="Space Beats",
            description="Uploaded originally to bedtime",
            audio_bytes=_make_wav_bytes(1.0),
            audio_ext=".wav",
            published=True,
        )
        self.assertEqual(orig["media_type"], "bedtime")
        orig_file = orig["audio_file"]
        moved = self.store.update_story(orig["id"], media_type="music")
        self.assertEqual(moved["media_type"], "music")
        self.assertEqual(moved["audio_file"], orig_file)

        # Video upload sets is_video and media_type='video'
        vid = self.store.create_story(
            title="Home Race Video",
            description="Track day clip",
            audio_bytes=b"\x00\x00\x00\x18ftypmp42",
            audio_ext=".mp4",
            published=True,
            media_type="video",
        )
        self.assertEqual(vid["media_type"], "video")
        self.assertTrue(vid["is_video"])

    def test_magic_art_status_and_vault_resolve(self) -> None:
        from astra_core.junior_magic_art import magic_art_status, resolve_gemini_key
        class _FakeVault:
            def __init__(self):
                self.saved = {}
            def resolve(self, service):
                return self.saved.get(service)
        v = _FakeVault()
        self.assertFalse(magic_art_status(v)["configured"])
        v.saved["junior-gemini-api-key"] = {"token": "AIzaFakeTestKey1234567890"}
        key, src = resolve_gemini_key(v)
        self.assertEqual(key, "AIzaFakeTestKey1234567890")
        self.assertEqual(src, "vault")
        self.assertTrue(magic_art_status(v)["configured"])

    def test_kids_tts_caching(self) -> None:
        import asyncio
        app = _FakeApp()
        calls = []
        wav = _make_wav_bytes(0.4)

        async def _fake_synth(text: str):
            calls.append(text)
            return types.SimpleNamespace(body=wav, headers={"X-Astra-Voice": "af_bella"})

        install_junior_routes(
            app, self.db_path, {}, lambda _r: None, lambda _r: None, RuntimeError,
            synthesize=_fake_synth,
        )
        r1 = asyncio.run(app.state.kids_tts("A is for Astronaut!"))
        r2 = asyncio.run(app.state.kids_tts("A is for Astronaut!"))
        self.assertEqual(len(calls), 1)
        self.assertEqual(r1.headers.get("X-Kids-TTS-Cache"), "miss")
        self.assertEqual(r2.headers.get("X-Kids-TTS-Cache"), "hit")
        self.assertEqual(r1.body, wav)
        self.assertEqual(r2.body, wav)
        calls.clear()
        long_text = "The train crosses a bridge. " * 48 + "Last stop!"
        response = asyncio.run(app.state.kids_tts(long_text))
        self.assertEqual(" ".join(calls), long_text)
        with wave.open(io.BytesIO(response.body)) as full, wave.open(io.BytesIO(wav)) as part:
            self.assertEqual(full.getnframes(), part.getnframes() * len(calls))


if __name__ == "__main__":
    unittest.main()
