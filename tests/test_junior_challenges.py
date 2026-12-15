"""Focused verification tests for PROJECT JUNIOR — ASTRA-KIDS Challenges."""
import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path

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

from astra_core.junior import JuniorStore
from astra_core.junior_challenges import ChallengesStore
from astra_core.junior_challenges_catalog import PREDEFINED_CHALLENGES


class JuniorChallengesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "astra_test.db"
        self.junior = JuniorStore(self.db_path)
        self.store = ChallengesStore(self.db_path, self.junior)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_100_predefined_challenges_and_foundation_seeded(self) -> None:
        self.assertEqual(len(PREDEFINED_CHALLENGES), 100)
        all_ch = self.store.list_challenges(include_unpublished=True, include_disabled=True)
        self.assertEqual(len(all_ch), 100)
        titles = {c["title"] for c in all_ch}
        for req in ("Speed Racer", "Monster Truck Engineer", "Secret Agent", "Master Builder",
                    "Dinosaur Detective", "Space Explorer", "Super Speed", "Balance Master",
                    "Treasure Hunter", "Junior Chef", "Kindness Captain", "Room Rescue",
                    "Story Master", "Memory Master", "Weather Reporter", "Little Scientist",
                    "Artistic Genius", "Lamborghini Designer", "Dance Commander", "Joke Master",
                    "Reading Ranger", "Mystery Mission"):
            self.assertIn(req, titles)

    def test_session_lifecycle_and_single_award_accounting(self) -> None:
        ck, _ = self.store.current_child_key()
        sess = self.store.start_challenge(ck, "ch_speed_racer")
        self.assertEqual(sess["status"], "active")
        paused = self.store.update_session(ck, sess["id"], "pause")
        self.assertEqual(paused["status"], "paused")
        resumed = self.store.update_session(ck, sess["id"], "resume")
        self.assertEqual(resumed["status"], "active")

        res1 = self.store.complete_challenge(ck, session_id=sess["id"])
        self.assertEqual(res1["stars_awarded"], 15)
        self.assertEqual(self.store.star_balance(ck), 15)

        # Re-completing same session MUST NOT double-award
        res1_dup = self.store.complete_challenge(ck, session_id=sess["id"])
        self.assertEqual(res1_dup["stars_awarded"], 0)
        self.assertEqual(self.store.star_balance(ck), 15)

        # Repeating same challenge on the same day MUST NOT double-award stars
        sess2 = self.store.start_challenge(ck, "ch_speed_racer")
        res2 = self.store.complete_challenge(ck, session_id=sess2["id"])
        self.assertEqual(res2["stars_awarded"], 0)
        self.assertEqual(self.store.star_balance(ck), 15)

    def test_dad_challenge_assignment_approval_and_rejection(self) -> None:
        ck, _ = self.store.current_child_key()
        dad_ch = self.store.create_challenge({
            "title": "Build Mega Garage with Dad",
            "activity": "Build a 5-car mega garage together!",
            "category": "Building",
            "challenge_type": "dad",
            "stars": 30,
            "approval_required": True,
            "with_dad": True,
            "assigned_child": "Jensen",
            "announce_spoken": True,
        })
        # Spoken announcement appears once then clears
        p1 = self.store.child_payload(mark_dad_announced=True)
        self.assertIsNotNone(p1["dad_announcement"])
        self.assertEqual(p1["dad_announcement"]["id"], dad_ch["id"])
        p2 = self.store.child_payload(mark_dad_announced=True)
        self.assertIsNone(p2["dad_announcement"])

        # Child completes via voice -> MUST go to pending_approval with 0 stars awarded
        sess = self.store.start_challenge(ck, dad_ch["id"])
        voice_res = self.store.handle_voice_command("I finished my challenge")
        self.assertTrue(voice_res["handled"])
        self.assertIn("Dad to approve", voice_res["response"])
        self.assertEqual(self.store.star_balance(ck), 0)

        # Dad approves in NEXUS -> awards 30 stars once
        rev = self.store.review_submission(sess["id"], approve=True, actor="nexus-admin")
        self.assertEqual(rev["stars_awarded"], 30)
        self.assertEqual(self.store.star_balance(ck), 30)

        # Test rejection path awards 0 stars
        dad2 = self.store.create_challenge({
            "title": "Tidy Lego Table",
            "activity": "Sort all bricks into bins",
            "challenge_type": "dad",
            "stars": 20,
            "approval_required": True,
        })
        s2 = self.store.start_challenge(ck, dad2["id"])
        self.store.complete_challenge(ck, session_id=s2["id"])
        rej = self.store.review_submission(s2["id"], approve=False, actor="nexus-admin")
        self.assertEqual(rej["stars_awarded"], 0)
        self.assertEqual(self.store.star_balance(ck), 30)

    def test_achievements_unlock_and_rewards_redemption_and_fulfillment(self) -> None:
        ck, _ = self.store.current_child_key()
        # Complete 5 distinct vehicle challenges -> unlocks Monster Truck Legend (+20 bonus stars!)
        veh_ids = ["ch_speed_racer", "ch_monster_truck_engineer", "ch_lamborghini_designer", "ch_bridge_builder", "ch_garage_crew"]
        unlocked_titles = []
        for cid in veh_ids:
            s = self.store.start_challenge(ck, cid)
            r = self.store.complete_challenge(ck, session_id=s["id"])
            unlocked_titles.extend(a["title"] for a in r["new_achievements"])
        self.assertIn("Monster Truck Legend", unlocked_titles)
        bal = self.store.star_balance(ck)
        self.assertGreaterEqual(bal, 90)

        # Redeem & auto-equip cosmetic ASTRA Orb
        red = self.store.redeem_reward(ck, "rew_orb_solar")
        self.assertEqual(red["status"], "unlocked")
        self.assertEqual(self.store.star_balance(ck), bal - 25)
        eq = self.store.equipped_cosmetics(ck)
        self.assertEqual(eq["orb"]["id"], "rew_orb_solar")

        # Duplicate cosmetic redemption blocked
        with self.assertRaises(ValueError):
            self.store.redeem_reward(ck, "rew_orb_solar")

        # Redeem real-world reward -> pending fulfillment -> Dad marks fulfilled
        rw = self.store.redeem_reward(ck, "rew_rw_story")
        self.assertEqual(rw["status"], "pending_fulfillment")
        ful = self.store.fulfill_redemption(rw["redemption_id"], actor="nexus-admin")
        self.assertEqual(ful["status"], "fulfilled")

        # Admin star adjustment + immutable ledger audit
        self.store.adjust_stars(ck, 15, "Great teamwork at grocery store", actor="dad")
        hist = self.store.star_history(ck)
        self.assertEqual(hist[0]["reason"], "Great teamwork at grocery store")
        self.assertEqual(hist[0]["delta"], 15)

    def test_voice_commands_and_disabled_category_enforcement(self) -> None:
        ck, _ = self.store.current_child_key()
        # Disable "Kindness" category -> child cannot start a Kindness challenge
        self.store.update_config({"disabled_categories": ["Kindness"], "allow_astra_generated": False})
        with self.assertRaises(ValueError):
            self.store.start_challenge(ck, "ch_kindness_captain")
        with self.assertRaises(ValueError):
            self.store.suggest_astra_challenge(ck, "Adventure")

        # Deterministic voice requests
        for phrase in (
            "What's my challenge today?",
            "Give me a monster truck challenge.",
            "Give me a mystery mission.",
            "What challenges did Dad give me?",
            "How many stars do I have?",
            "What achievements have I unlocked?",
            "Read me the instructions.",
        ):
            res = self.store.handle_voice_command(phrase)
            self.assertIsNotNone(res, f"Not handled: {phrase}")
            self.assertTrue(res["handled"])
            self.assertTrue(len(res["response"]) > 5)

        # Persistence across new ChallengesStore instance (simulating restart / second tablet)
        self.store.adjust_stars(ck, 42, "Persistence check")
        store2 = ChallengesStore(self.db_path, self.junior)
        self.assertEqual(store2.star_balance(ck), 42)


if __name__ == "__main__":
    unittest.main()
