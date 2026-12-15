"""Connected Kids Universe integration with disposable Junior storage."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from astra_core.junior import install_junior_routes
from astra_core.kids_web_routes import install_kids_web_routes


def local_app(directory):
    async def deny(_request):
        raise HTTPException(401)

    def error(code, key, message):
        return HTTPException(code, message)

    app = FastAPI()
    install_junior_routes(app, Path(directory) / "kids.db", {}, deny, deny, error)
    install_kids_web_routes(app, None, None, {}, None, error)
    return app


class UniverseTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.app = local_app(directory.name)
        self.client = TestClient(self.app, client=("127.0.0.1", 12345))
        self.store = self.app.state.junior_universe

    def test_worlds_and_missions(self):
        worlds = self.client.get("/kids-api/universe/state").json()["worlds"]
        self.assertEqual(len(worlds), 5)
        for world in worlds:
            for mission in world["missions"]:
                wid, mid = world["id"], mission["id"]
                with self.assertRaises(ValueError):
                    self.store.complete_mission(wid, mid)
                self.store.record_discovery(wid, mission["target_item"])
                self.assertEqual(self.store.complete_mission(wid, mid)["stars_awarded"], 10)
                self.assertEqual(self.store.complete_mission(wid, mid)["stars_awarded"], 0)
        self.assertGreater(self.store.get_state()["star_balance"], 0)
        self.store.save_settings({"enabled_worlds": []})
        self.assertEqual(self.store.get_state()["worlds"], [])
        with self.assertRaises(ValueError):
            self.store.record_discovery(wid, mission["target_item"])

    def test_design_lifecycle_and_isolation(self):
        url = "/kids-api/universe/creations"
        data = {"kind":"supercar", "name":"Blue", "params":{"paint":"blue"}}
        item = self.client.post(url, json=data).json()["item"]
        cid = item["id"]
        self.assertEqual(self.client.post(url, json=dict(data, id=cid)).json()["item"]["id"], cid)
        copy = self.client.post(url + "/" + cid + "/duplicate").json()["item"]
        self.assertEqual(copy["params"], data["params"])
        self.assertTrue(self.store.delete_creation(copy["id"]))
        self.assertEqual(self.app.state.junior_voice_handler("drive my car", "IPAD-KIDS")["action"]["creation_id"], cid)
        self.assertIsNone(self.app.state.junior_voice_handler("drive my car", "OTHER"))
        self.app.state.junior.save_profile({"child_name":"Other"})
        self.assertIsNone(self.store.get_creation(cid))
        self.assertFalse(self.store.delete_creation(cid))

    def test_web_discovery_awards_once_and_resumes(self):
        world = self.store.get_state()["worlds"][1]
        payload = {"world": world["id"], "item_id": world["missions"][0]["target_item"]}
        for stars in (10, 0):
            response = self.client.post("/kids-api/universe/discover", json=payload)
            self.assertEqual(response.json()["award"]["stars_awarded"], stars)
        self.client.post("/kids-api/universe/progress", json={"world": world["id"]})
        self.assertEqual(self.store.get_state()["last_world"], world["id"])
        action = self.client.post("/kids-api/chat", json={"text":"continue my adventure"})
        self.assertEqual(action.json()["action"]["world"], world["id"])

    def test_permissions(self):
        for path in ["universe", "challenges"]:
            self.assertEqual(self.client.get("/nexus-api/junior/" + path + "/overview").status_code, 401)
        self.assertEqual(self.client.get("/v1/junior/universe/creations/x/thumb").status_code, 401)
        self.app.state.junior.save_profile({"entertainment_locked": True})
        self.assertEqual(self.client.get("/kids-api/universe/state").status_code, 403)
