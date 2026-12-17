import base64
import io
import json
import tempfile
import unittest
import wave
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from uuid import NAMESPACE_DNS, uuid5
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from astra_core.junior import install_junior_routes
from astra_core.kids_web_routes import install_kids_web_routes


class KidsDeliveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tid = "a"
        self.mobile = str(uuid5(NAMESPACE_DNS, "astra-mobile-terminal.local"))
        terminals = {k: (SimpleNamespace(name=name), None)
                     for k, name in [("a","ATLAS"), ("s","SOVEREIGN"), (self.mobile,"VANGUARD")]}
        async def identity(request):
            return self.tid
        def error(code, key, message):
            return HTTPException(code, message)
        app = FastAPI()
        self.store = install_junior_routes(app, Path(temp.name)/"test.db", terminals, identity, identity, error)
        install_kids_web_routes(app, None, None, terminals, None, error)
        self.client = TestClient(app, client=("127.0.0.1", 5000))

    def test_jensen_world_assets(self):
        index = self.client.get("/kids/").text
        root = Path(__file__).parents[1] / "astra_core" / "kids_web"
        for asset in sorted(root.glob("jw_*")):
            if asset.suffix not in {".js", ".wav"}:
                continue
            route = "/kids/" + asset.name
            if asset.suffix == ".js":
                self.assertIn(route, index)
            response = self.client.get(route)
            self.assertEqual(response.status_code, 200, route)
            self.assertEqual(response.content, asset.read_bytes(), route)
        self.assertEqual(self.client.get("/kids/jw_play.html").status_code, 404)

    def test_voice_delivery(self):
        with self.store._db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS terminal_commands(id,terminal_id,command,args_json,status,created_at,expires_at)")
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav:
            wav.setparams((1, 2, 16000, 0, "NONE", ""))
            wav.writeframes(bytes(range(128))*50)
        reply = self.client.post("/kids-api/talk-to-dad", json={
            "audio_b64":base64.b64encode(buf.getvalue()).decode(), "audio_mime":"audio/wav"
        }).json()
        self.assertEqual(reply["message"], "Message sent to Dad.")
        self.assertEqual(reply["delivered_to"], ["ATLAS","VANGUARD"])
        with self.store._db() as db:
            rows = db.execute("SELECT terminal_id,args_json FROM terminal_commands").fetchall()
        self.assertEqual([r[0] for r in rows], ["a"])
        path = json.loads(rows[0][1])["audio_url"]
        for self.tid in ["a", self.mobile]:
            self.assertEqual(self.client.get(path).content, buf.getvalue())
            self.assertEqual(self.client.get("/v1/relay/kids-messages").json()["latest_unseen"]["relay_audio_url"],path)
        self.tid = "s"
        self.assertEqual(self.client.get(path).status_code,404)
        self.assertEqual(self.client.get("/v1/relay/kids-messages").json()["messages"],[])

    def test_daily_reset(self):
        zone = ZoneInfo("America/Chicago")
        self.store._routine_clock = lambda: datetime(2026,3,8,23,59,tzinfo=zone)
        routines = self.store.get_profile()["routines"]
        self.assertFalse(routines[0]["done"])
        self.store.toggle_routine(routines[0]["id"])
        renamed = dict(routines[0], title="Read")
        edited = self.store.save_profile({"routines":[{"title":"Wash"},renamed]})
        self.assertTrue(edited["routines"][1]["done"])
        self.store._routine_clock = lambda: datetime(2026,3,9,0,0,tzinfo=zone)
        self.assertEqual(self.store._routine_clock().timestamp()*1000,edited["routine_reset_ms"])
        self.assertFalse(self.store.get_profile()["routines"][1]["done"])
        self.assertEqual([r["title"] for r in self.store.get_profile()["routines"]],["Wash","Read"])
