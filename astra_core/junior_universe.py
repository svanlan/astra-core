"""PROJECT JUNIOR — Connected Universe Expansion (Explore Worlds, Shared Creations, Jensen's Universe & Voice)."""
from __future__ import annotations

import base64
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from fastapi import Request
from fastapi.responses import FileResponse, JSONResponse


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


VALID_CREATION_KINDS = {
    "supercar", "monster_truck", "rocket", "robot", "dino", "block_city", "track", "artwork",
}
ALL_EXPLORE_WORLDS = ["galactic", "jurassic", "deep_sea", "extreme_terrain", "crystal_caverns"]

DEFAULT_UNIVERSE_SETTINGS = {
    "enabled_worlds": list(ALL_EXPLORE_WORLDS),
    "difficulty": "normal",  # easy | normal | explorer
    "narration_enabled": True,
    "sfx_enabled": True,
    "reduced_motion": False,
    "parent_cosmetics": [
        {"id": "cos_gold_chrome", "label": "24K Gold Hypercar Paint", "kind": "paint", "unlocked": True},
        {"id": "cos_chameleon", "label": "Chameleon Iridescent Paint", "kind": "paint", "unlocked": True},
        {"id": "cos_plasma_wing", "label": "Twin Plasma Rocket Jets", "kind": "rocket", "unlocked": True},
        {"id": "cos_rainbow_orb", "label": "Rainbow ASTRA Orb", "kind": "orb", "unlocked": True},
    ],
}

UNIVERSE_ACHIEVEMENTS = [
    ("ach_first_vehicle", "Master Mechanic", "Build and save your first custom vehicle in Hypercar Studio.", "🏎️", "#F59E0B", "vehicle_creations", 1, 15),
    ("ach_planet_landing", "Starship Captain", "Land on a planet and make a discovery in Galactic Expeditions.", "🚀", "#38BDF8", "galactic_discoveries", 1, 15),
    ("ach_dino_hunter", "Junior Paleontologist", "Discover your first dinosaur or excavate a fossil in Jurassic Expedition.", "🦖", "#22C55E", "jurassic_discoveries", 1, 15),
    ("ach_gem_collector", "Crystal Hunter", "Discover 3 glowing gemstones or minerals in Crystal Caverns.", "💎", "#A855F7", "crystal_discoveries", 3, 20),
    ("ach_mission_hero", "Universe Explorer", "Complete your first guided Explore adventure mission.", "🧭", "#EC4899", "explore_missions_completed", 1, 20),
    ("ach_creative_collection", "Creator Legend", "Save 5 custom creations to Jensen's Universe.", "🌟", "#FACC15", "total_creations", 5, 25),
]

EXPLORE_CATALOG = {
    "worlds": [
        {
            "id": "galactic",
            "title": "Galactic Expeditions",
            "subtitle": "Pilot your custom rocket between planets, land on alien worlds & collect cosmic discoveries!",
            "icon": "🚀",
            "color1": "#1D4ED8",
            "color2": "#090D24",
            "rim": "#60A5FA",
            "compatible_kinds": ["rocket"],
            "missions": [
                {"id": "m_gal_mars", "title": "Land on Mars", "goal": "Fly to Mars, touch down on the red canyon, and scan a Martian mineral!", "target_item": "gal_mars_canyon"},
                {"id": "m_gal_saturn", "title": "Scan Saturn's Rings", "goal": "Pilot through deep space to Saturn and scan its sparkling icy rings!", "target_item": "gal_saturn_rings"},
                {"id": "m_gal_comet", "title": "Catch the Ice Comet", "goal": "Chase down Halley's Comet and collect cosmic ice dust!", "target_item": "gal_comet"},
            ],
            "discoveries": [
                {"id": "gal_mars_canyon", "name": "Mars Red Canyon", "icon": "🔴", "category": "Planet", "fact": "Mars is covered in rusty iron dust, and its giant Valles Marineris canyon is wider than the whole United States!"},
                {"id": "gal_saturn_rings", "name": "Saturn's Ice Rings", "icon": "🪐", "category": "Planet", "fact": "Saturn's sparkling rings are made of billions of floating chunks of ice and rock orbiting like a giant racetrack!"},
                {"id": "gal_europa_ice", "name": "Europa Frozen Ocean", "icon": "🧊", "category": "Moon", "fact": "Europa is an icy moon of Jupiter with a huge secret ocean hiding underneath its frozen crust!"},
                {"id": "gal_jupiter_storm", "name": "Jupiter Great Red Spot", "icon": "🟠", "category": "Planet", "fact": "Jupiter's Great Red Spot is a giant spinning storm bigger than the entire planet Earth!"},
                {"id": "gal_titan_lakes", "name": "Titan Golden Haze", "icon": "🌕", "category": "Moon", "fact": "Titan is Saturn's largest moon and has thick golden clouds and real lakes on its surface!"},
                {"id": "gal_comet", "name": "Halley's Ice Comet", "icon": "☄️", "category": "Comet", "fact": "Comets are giant space snowballs that grow a bright glowing tail whenever they zoom near the Sun!"},
                {"id": "gal_moon_base", "name": "Lunar Crater Ridge", "icon": "🌙", "category": "Moon", "fact": "The Moon has no wind or rain, so astronauts' footprints from over fifty years ago are still there today!"},
                {"id": "gal_nebula_crystal", "name": "Orion Star Nursery", "icon": "🌌", "category": "Nebula", "fact": "The Orion Nebula is a colorful cloud of glowing space gas where brand-new stars are being born!"},
            ],
        },
        {
            "id": "jurassic",
            "title": "Jurassic Expedition",
            "subtitle": "Explore prehistoric jungles & volcanoes with your custom Cyber Dino and excavate ancient fossils!",
            "icon": "🦖",
            "color1": "#15803D",
            "color2": "#052E16",
            "rim": "#4ADE80",
            "compatible_kinds": ["dino", "robot"],
            "missions": [
                {"id": "m_jur_trex", "title": "Excavate T-Rex Skull", "goal": "Find the dig site near the volcano and brush away the rocks to uncover a T-Rex skull!", "target_item": "jur_trex_skull"},
                {"id": "m_jur_tri", "title": "Spot the Triceratops", "goal": "Explore the fern valley to find the horned Triceratops crest!", "target_item": "jur_tri_crest"},
                {"id": "m_jur_amber", "title": "Amber Treasure Dig", "goal": "Dig in the glowing forest floor to uncover golden prehistoric amber!", "target_item": "jur_amber_gem"},
            ],
            "discoveries": [
                {"id": "jur_trex_skull", "name": "T-Rex Fossil Skull", "icon": "🦖", "category": "Fossil", "fact": "Tyrannosaurus Rex had teeth as big as bananas and one of the strongest bites of any land animal ever!"},
                {"id": "jur_tri_crest", "name": "Triceratops Horn Crest", "icon": "🛡️", "category": "Dinosaur", "fact": "Triceratops had three strong horns and a giant bony shield around its neck to stay safe from T-Rex!"},
                {"id": "jur_stego_plates", "name": "Stegosaurus Plates", "icon": "🌵", "category": "Dinosaur", "fact": "Stegosaurus had seventeen big plates along its back and four spiky tail tips called a thagomizer!"},
                {"id": "jur_brachio_rib", "name": "Brachiosaurus Giant Rib", "icon": "🦕", "category": "Fossil", "fact": "Brachiosaurus stretched as tall as a four-story building so it could munch leaves right off the treetops!"},
                {"id": "jur_ptero_wing", "name": "Pteranodon Wing Fossil", "icon": "🦅", "category": "Fossil", "fact": "Pteranodon wasn't a dinosaur, it was a giant flying reptile with wings wider than a school bus!"},
                {"id": "jur_raptor_print", "name": "Velociraptor Feather Print", "icon": "⚡", "category": "Dinosaur", "fact": "Scientists discovered tiny quill bumps on Velociraptor bones proving they were covered in awesome feathers!"},
                {"id": "jur_amber_gem", "name": "Golden Prehistoric Amber", "icon": "🟠", "category": "Fossil", "fact": "Amber is ancient tree sap that turned into clear golden stone millions of years ago!"},
                {"id": "jur_volcano_egg", "name": "Volcano Nest Egg", "icon": "🥚", "category": "Dinosaur", "fact": "Some dinosaurs laid football-shaped eggs in warm nests made of earth and leaves!"},
            ],
        },
        {
            "id": "deep_sea",
            "title": "Deep Sea Explorer",
            "subtitle": "Pilot your customizable submarine with sonar pulses through reefs, shipwrecks & glowing trenches!",
            "icon": "🤿",
            "color1": "#0369A1",
            "color2": "#082F49",
            "rim": "#38BDF8",
            "compatible_kinds": ["robot"],
            "missions": [
                {"id": "m_sea_reef", "title": "Coral Reef Safari", "goal": "Swim through the bright coral reef and scan the clownfish colony!", "target_item": "sea_clownfish"},
                {"id": "m_sea_wreck", "title": "Shipwreck Sonar Hunt", "goal": "Dive to the sunken pirate ship and pulse your sonar to find the golden compass!", "target_item": "sea_compass"},
                {"id": "m_sea_trench", "title": "Glowing Trench Dive", "goal": "Turn on your deep-sea headlights and discover the bioluminescent jellyfish!", "target_item": "sea_jellyfish"},
            ],
            "discoveries": [
                {"id": "sea_clownfish", "name": "Clownfish Coral Reef", "icon": "🐠", "category": "Marine Life", "fact": "Clownfish live safely inside stinging sea anemones because they have a special protective coat!"},
                {"id": "sea_galleon", "name": "Sunken Pirate Galleon", "icon": "⚓", "category": "Shipwreck", "fact": "Old wooden shipwrecks turn into busy underwater apartments where hundreds of ocean fish move in!"},
                {"id": "sea_octopus", "name": "Giant Pacific Octopus", "icon": "🐙", "category": "Marine Life", "fact": "An octopus has three beating hearts, blue blood, and can change its skin color in less than a second!"},
                {"id": "sea_jellyfish", "name": "Bioluminescent Jellyfish", "icon": "🪼", "category": "Deep Sea", "fact": "Many deep-sea creatures make their own neon light called bioluminescence to glow in the dark ocean!"},
                {"id": "sea_blue_whale", "name": "Blue Whale Pod", "icon": "🐋", "category": "Marine Life", "fact": "The Blue Whale is the biggest animal to ever live on Earth—even larger than the biggest dinosaurs!"},
                {"id": "sea_lava_vent", "name": "Hydrothermal Lava Vent", "icon": "🌋", "category": "Geology", "fact": "Deep underwater vents shoot super-hot mineral water from beneath the seafloor where tough tube worms live!"},
                {"id": "sea_compass", "name": "Ancient Golden Compass", "icon": "🧭", "category": "Treasure", "fact": "Sailors used magnetic compasses for centuries because Earth itself acts like a giant bar magnet!"},
                {"id": "sea_trench", "name": "Crystal Sea Trench", "icon": "🐚", "category": "Geology", "fact": "The deepest ocean trench on Earth is more than six miles deep—deeper than Mount Everest is tall!"},
            ],
        },
        {
            "id": "extreme_terrain",
            "title": "Extreme Terrain",
            "subtitle": "Drive your custom Bugatti, Lambo or Monster Truck across deserts, snow peaks, jungles & volcanoes!",
            "icon": "🏔️",
            "color1": "#C2410C",
            "color2": "#431407",
            "rim": "#FDBA74",
            "compatible_kinds": ["supercar", "monster_truck", "track"],
            "missions": [
                {"id": "m_ter_desert", "title": "Red Canyon Jump", "goal": "Launch your custom vehicle over the Red Canyon arch in the Desert!", "target_item": "ter_canyon_arch"},
                {"id": "m_ter_snow", "title": "Snow Peak Rescue", "goal": "Drive up the snowy mountain ridge to activate the Alpine rescue beacon!", "target_item": "ter_snow_peak"},
                {"id": "m_ter_volcano", "title": "Volcano Ridge Rally", "goal": "Race across the volcanic ridge and grab the Hidden Canyon Trophy!", "target_item": "ter_trophy"},
            ],
            "discoveries": [
                {"id": "ter_canyon_arch", "name": "Red Canyon Arch", "icon": "🏜️", "category": "Desert", "fact": "Natural stone arches take millions of years for wind and rainwater to carve right through solid rock!"},
                {"id": "ter_snow_peak", "name": "Alpine Snow Peak", "icon": "🏔️", "category": "Mountain", "fact": "High mountain tops stay snowy even in summer because the air gets colder the higher up you climb!"},
                {"id": "ter_jungle_temple", "name": "Emerald Jungle Ruin", "icon": "🌴", "category": "Jungle", "fact": "Rainforests are home to more than half of all the plant and animal species on planet Earth!"},
                {"id": "ter_magma_ridge", "name": "Volcanic Magma Ridge", "icon": "🌋", "category": "Volcano", "fact": "When melted rock called lava cools down, it hardens into brand-new dark volcanic rock called basalt!"},
                {"id": "ter_oasis_relic", "name": "Desert Oasis Palm", "icon": "🏝️", "category": "Desert", "fact": "A desert oasis forms where underground water bubbles up to the surface so trees and wildlife can thrive!"},
                {"id": "ter_ice_bridge", "name": "Frozen Waterfall Bridge", "icon": "❄️", "category": "Mountain", "fact": "Glaciers are giant slow-moving rivers of ice that can carve huge valleys through solid mountain stone!"},
                {"id": "ter_crater_beacon", "name": "Rescue Ridge Beacon", "icon": "📡", "category": "Mission", "fact": "Mountain rescue teams use bright radio beacons so helicopters and off-road trucks can find hikers fast!"},
                {"id": "ter_trophy", "name": "Extreme Rally Trophy", "icon": "🏆", "category": "Trophy", "fact": "Off-road rally trucks use huge bouncy suspension springs so they can land smoothly after giant jumps!"},
            ],
        },
        {
            "id": "crystal_caverns",
            "title": "Crystal Caverns",
            "subtitle": "Shine your glowing flashlight into secret underground caves to excavate diamonds, emeralds & gold!",
            "icon": "💎",
            "color1": "#7C3AED",
            "color2": "#2E1065",
            "rim": "#E879F9",
            "compatible_kinds": ["robot", "block_city"],
            "missions": [
                {"id": "m_cav_diamond", "title": "Find the Starlight Diamond", "goal": "Sweep your flashlight across the deep cavern wall and excavate the Starlight Diamond!", "target_item": "cav_diamond"},
                {"id": "m_cav_geode", "title": "Crack the Amethyst Geode", "goal": "Locate the hollow rock chamber and tap to crack open a glowing purple Amethyst geode!", "target_item": "cav_amethyst"},
                {"id": "m_cav_gold", "title": "Gold & Emerald Vault", "goal": "Uncover the Pure Gold Nugget and Royal Emerald Cluster for your virtual museum!", "target_item": "cav_gold"},
            ],
            "discoveries": [
                {"id": "cav_diamond", "name": "Starlight Diamond", "icon": "💎", "category": "Gemstone", "fact": "Diamonds are the hardest natural material on Earth, formed deep underground under super-high pressure!"},
                {"id": "cav_emerald", "name": "Royal Emerald Cluster", "icon": "💚", "category": "Gemstone", "fact": "Emeralds get their rich sparkling green color from tiny traces of chromium hidden inside the crystal!"},
                {"id": "cav_ruby", "name": "Dragonfire Ruby", "icon": "❤️", "category": "Gemstone", "fact": "Rubies glow bright red and are actually made from the same mineral family as blue sapphires!"},
                {"id": "cav_amethyst", "name": "Cosmic Amethyst Geode", "icon": "🔮", "category": "Crystal", "fact": "Geodes look like plain round rocks on the outside until you crack them open to reveal sparkling purple crystals!"},
                {"id": "cav_gold", "name": "Pure Gold Nugget", "icon": "🪙", "category": "Mineral", "fact": "Gold never rusts or loses its shine, and scientists believe gold on Earth came from ancient colliding stars!"},
                {"id": "cav_quartz", "name": "Glowing Quartz Spire", "icon": "✨", "category": "Crystal", "fact": "Quartz crystals grow with six flat sides and vibrate so steadily that watches use them to keep exact time!"},
                {"id": "cav_trilobite", "name": "Ancient Trilobite Fossil", "icon": "🐚", "category": "Fossil", "fact": "Trilobites crawled along ancient ocean floors hundreds of millions of years before dinosaurs even existed!"},
                {"id": "cav_opal", "name": "Rainbow Opal Heart", "icon": "🌈", "category": "Gemstone", "fact": "Opals flash every color of the rainbow because tiny crystal spheres inside bend light like microscopic prisms!"},
            ],
        },
    ]
}

_DISCOVERY_LOOKUP: dict[str, tuple[str, dict]] = {}
_MISSION_LOOKUP: dict[str, tuple[str, dict]] = {}
for _w in EXPLORE_CATALOG["worlds"]:
    for _d in _w["discoveries"]:
        _DISCOVERY_LOOKUP[_d["id"]] = (_w["id"], _d)
    for _m in _w["missions"]:
        _MISSION_LOOKUP[_m["id"]] = (_w["id"], _m)


def _decode_png_b64(raw: str | None) -> bytes | None:
    if not raw:
        return None
    s = str(raw).strip()
    if "," in s and s.lower().startswith("data:"):
        s = s.split(",", 1)[1]
    try:
        data = base64.b64decode(s, validate=True)
        return data if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) <= 512 * 1024 else None
    except Exception:
        return None


class JuniorUniverseStore:
    """Persistent child-scoped Connected Universe store backed by junior.db + junior_storage."""

    def __init__(self, junior, challenges_store=None):
        self.junior = junior
        self.challenges = challenges_store
        self.thumb_dir = Path(junior.storage_dir) / "creations"
        self.thumb_dir.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _child_key(self) -> str:
        name = str(self.junior.get_profile(include_pin=False).get("child_name") or "Jensen").strip().lower()
        return re.sub(r"[^a-z0-9]+", "_", name).strip("_") or "jensen"

    def _init_schema(self):
        with self.junior._db() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS junior_creations (
                    id TEXT PRIMARY KEY,
                    child_key TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    name TEXT NOT NULL,
                    params_json TEXT NOT NULL DEFAULT '{}',
                    thumb_file TEXT NOT NULL DEFAULT '',
                    favorite INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_junior_creations_child ON junior_creations(child_key, kind, updated_at DESC);

                CREATE TABLE IF NOT EXISTS junior_discoveries (
                    child_key TEXT NOT NULL,
                    world TEXT NOT NULL,
                    item_id TEXT NOT NULL,
                    discovered_at TEXT NOT NULL,
                    times_found INTEGER NOT NULL DEFAULT 1,
                    PRIMARY KEY (child_key, item_id)
                );

                CREATE TABLE IF NOT EXISTS junior_explore_progress (
                    child_key TEXT NOT NULL,
                    world TEXT NOT NULL,
                    last_x REAL NOT NULL DEFAULT 0.5,
                    last_y REAL NOT NULL DEFAULT 0.5,
                    active_mission_id TEXT NOT NULL DEFAULT '',
                    completed_missions_json TEXT NOT NULL DEFAULT '[]',
                    sub_config_json TEXT NOT NULL DEFAULT '{}',
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (child_key, world)
                );

                CREATE TABLE IF NOT EXISTS junior_universe_settings (
                    id TEXT PRIMARY KEY,
                    config_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            if not db.execute("SELECT 1 FROM junior_universe_settings WHERE id='default'").fetchone():
                db.execute(
                    "INSERT INTO junior_universe_settings(id, config_json, updated_at) VALUES('default', ?, ?)",
                    (json.dumps(DEFAULT_UNIVERSE_SETTINGS), _now_iso()),
                )
            # Seed the 6 Connected Universe milestone achievements into existing junior_achievements if table exists
            has_ach = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='junior_achievements'").fetchone()
            if has_ach:
                existing = {r["id"] for r in db.execute("SELECT id FROM junior_achievements").fetchall()}
                for aid, title, desc, icon, col, metric, target, bonus in UNIVERSE_ACHIEVEMENTS:
                    if aid not in existing:
                        db.execute(
                            "INSERT INTO junior_achievements(id, title, description, icon, color, metric, target, bonus_stars, enabled) VALUES(?,?,?,?,?,?,?,?,1)",
                            (aid, title, desc, icon, col, metric, target, bonus),
                        )

    def get_settings(self) -> dict:
        with self.junior._db() as db:
            row = db.execute("SELECT config_json FROM junior_universe_settings WHERE id='default'").fetchone()
        stored = json.loads(row["config_json"]) if row else {}
        merged = {**DEFAULT_UNIVERSE_SETTINGS, **stored}
        merged["enabled_worlds"] = [w for w in (merged["enabled_worlds"]) if w in ALL_EXPLORE_WORLDS]
        return merged

    def save_settings(self, updates: dict) -> dict:
        cur = self.get_settings()
        if isinstance(updates.get("enabled_worlds"), list):
            cur["enabled_worlds"] = [str(w) for w in updates["enabled_worlds"] if str(w) in ALL_EXPLORE_WORLDS]
        if updates.get("difficulty") in ("easy", "normal", "explorer"):
            cur["difficulty"] = updates["difficulty"]
        for key in ("narration_enabled", "sfx_enabled", "reduced_motion"):
            if key in updates:
                cur[key] = bool(updates[key])
        if isinstance(updates.get("parent_cosmetics"), list):
            cur["parent_cosmetics"] = updates["parent_cosmetics"][:24]
        with self.junior._db() as db:
            db.execute(
                "INSERT OR REPLACE INTO junior_universe_settings(id, config_json, updated_at) VALUES('default', ?, ?)",
                (json.dumps(cur), _now_iso()),
            )
        return cur

    def _serialize_creation(self, row) -> dict:
        cid = row["id"]
        has_thumb = bool(row["thumb_file"] and (self.thumb_dir / row["thumb_file"]).is_file())
        try:
            params = json.loads(row["params_json"] or "{}")
        except Exception:
            params = {}
        return {
            "id": cid,
            "kind": row["kind"],
            "name": row["name"],
            "params": params if isinstance(params, dict) else {},
            "has_thumb": has_thumb,
            "thumb_url": f"/kids-api/universe/creations/{cid}/thumb" if has_thumb else "",
            "terminal_thumb_url": f"/v1/junior/universe/creations/{cid}/thumb" if has_thumb else "",
            "nexus_thumb_url": f"/nexus-api/junior/universe/creations/{cid}/thumb" if has_thumb else "",
            "favorite": bool(row["favorite"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def list_creations(self, kind: str | None = None) -> list[dict]:
        ck = self._child_key()
        with self.junior._db() as db:
            if kind and kind in VALID_CREATION_KINDS:
                rows = db.execute(
                    "SELECT * FROM junior_creations WHERE child_key=? AND kind=? ORDER BY updated_at DESC",
                    (ck, kind),
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT * FROM junior_creations WHERE child_key=? ORDER BY updated_at DESC",
                    (ck,),
                ).fetchall()
        return [self._serialize_creation(r) for r in rows]

    def get_creation(self, cid: str) -> dict | None:
        with self.junior._db() as db:
            row = db.execute("SELECT * FROM junior_creations WHERE id=? AND child_key=?", (str(cid), self._child_key())).fetchone()
        return self._serialize_creation(row) if row else None

    def _eval_milestones(self) -> tuple[list[dict], int]:
        if self.challenges is None:
            return [], 0
        ck = self._child_key()
        try:
            with self.challenges._db() as db:
                newly = self.challenges._evaluate_achievements(db, ck)
            return newly, self.challenges.star_balance(ck)
        except Exception:
            return [], 0

    def save_creation(
        self,
        *,
        kind: str,
        name: str,
        params: dict,
        creation_id: str | None = None,
        thumb_b64: str | None = None,
        favorite: bool | None = None,
    ) -> dict:
        clean_kind = str(kind or "").strip().lower()
        if clean_kind not in VALID_CREATION_KINDS:
            raise ValueError(f"Unsupported creation kind: {clean_kind}")
        clean_name = str(name or "").strip()[:80] or f"My {clean_kind.replace('_', ' ').title()}"
        clean_params = params if isinstance(params, dict) else {}
        ck = self._child_key()
        now = _now_iso()
        existing = self.get_creation(creation_id) if creation_id else None
        if creation_id and not existing:
            raise ValueError("Design no longer available.")
        if len(json.dumps(clean_params)) > 262144:
            raise ValueError("Design too large.")
        cid = existing["id"] if existing else ("jcr_" + uuid4().hex[:12])
        thumb_file = ""
        if existing:
            with self.junior._db() as db:
                r = db.execute("SELECT thumb_file, favorite FROM junior_creations WHERE id=? AND child_key=?", (cid, self._child_key())).fetchone()
                if r:
                    thumb_file = r["thumb_file"]
                    if favorite is None:
                        favorite = bool(r["favorite"])
        png = _decode_png_b64(thumb_b64)
        if png:
            thumb_file = f"{cid}.png"
            (self.thumb_dir / thumb_file).write_bytes(png)
        fav_int = 1 if favorite else 0
        with self.junior._db() as db:
            if existing:
                db.execute(
                    "UPDATE junior_creations SET kind=?, name=?, params_json=?, thumb_file=?, favorite=?, updated_at=? WHERE id=?",
                    (clean_kind, clean_name, json.dumps(clean_params), thumb_file, fav_int, now, cid),
                )
            else:
                db.execute(
                    """INSERT INTO junior_creations(id, child_key, kind, name, params_json, thumb_file, favorite, created_at, updated_at)
                       VALUES(?,?,?,?,?,?,?,?,?)""",
                    (cid, ck, clean_kind, clean_name, json.dumps(clean_params), thumb_file, fav_int, now, now),
                )
        newly, stars = self._eval_milestones()
        return {"item": self.get_creation(cid), "new_achievements": newly, "star_balance": stars}

    def duplicate_creation(self, cid: str) -> dict | None:
        src = self.get_creation(cid)
        if not src:
            return None
        thumb_b64 = None
        tp = self.thumb_path(cid)
        if tp:
            thumb_b64 = base64.b64encode(tp.read_bytes()).decode("ascii")
        return self.save_creation(
            kind=src["kind"],
            name=f"{src['name']} Copy"[:80],
            params=dict(src["params"]),
            thumb_b64=thumb_b64,
        )

    def delete_creation(self, cid: str) -> bool:
        with self.junior._db() as db:
            row = db.execute("SELECT thumb_file FROM junior_creations WHERE id=? AND child_key=?", (str(cid), self._child_key())).fetchone()
            if not row:
                return False
            if row["thumb_file"]:
                (self.thumb_dir / row["thumb_file"]).unlink(missing_ok=True)
            db.execute("DELETE FROM junior_creations WHERE id=? AND child_key=?", (str(cid), self._child_key()))
        return True

    def thumb_path(self, cid: str) -> Path | None:
        if not re.fullmatch(r"jcr_[a-f0-9]{12}", str(cid or "")):
            return None
        with self.junior._db() as db:
            row = db.execute("SELECT thumb_file FROM junior_creations WHERE id=? AND child_key=?", (cid, self._child_key())).fetchone()
        if not row or not row["thumb_file"]:
            return None
        p = self.thumb_dir / row["thumb_file"]
        return p if p.is_file() else None

    def record_discovery(self, world: str, item_id: str) -> dict:
        found = _DISCOVERY_LOOKUP.get(str(item_id or ""))
        if not found:
            raise ValueError("Unknown discovery item.")
        cat_world, meta = found
        if world != cat_world or world not in self.get_settings()["enabled_worlds"]:
            raise ValueError("Discovery unavailable.")
        ck = self._child_key()
        now = _now_iso()
        with self.junior._db() as db:
            db.execute("BEGIN IMMEDIATE")
            prev = db.execute(
                "SELECT times_found FROM junior_discoveries WHERE child_key=? AND item_id=?",
                (ck, item_id),
            ).fetchone()
            is_new = prev is None
            if is_new:
                db.execute(
                    "INSERT INTO junior_discoveries(child_key, world, item_id, discovered_at, times_found) VALUES(?,?,?,?,1)",
                    (ck, cat_world, item_id, now),
                )
            else:
                db.execute(
                    "UPDATE junior_discoveries SET times_found = times_found + 1 WHERE child_key=? AND item_id=?",
                    (ck, item_id),
                )
        newly, stars = self._eval_milestones()
        return {
            "ok": True,
            "is_new": is_new,
            "world": cat_world,
            "discovery": meta,
            "new_achievements": newly,
            "star_balance": stars,
        }

    def save_progress(self, world: str, *, last_x: float | None = None, last_y: float | None = None,
                      active_mission_id: str | None = None, sub_config: dict | None = None) -> dict:
        if world not in self.get_settings()["enabled_worlds"]:
            raise ValueError("Unknown Explore world.")
        ck = self._child_key()
        now = _now_iso()
        with self.junior._db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM junior_explore_progress WHERE child_key=? AND world=?", (ck, world)).fetchone()
            lx = float(last_x) if last_x is not None else (float(row["last_x"]) if row else 0.5)
            ly = float(last_y) if last_y is not None else (float(row["last_y"]) if row else 0.5)
            am = str(active_mission_id) if active_mission_id is not None else (row["active_mission_id"] if row else "")
            cm = row["completed_missions_json"] if row else "[]"
            sc = json.dumps(sub_config) if isinstance(sub_config, dict) else (row["sub_config_json"] if row else "{}")
            db.execute(
                """INSERT OR REPLACE INTO junior_explore_progress
                   (child_key, world, last_x, last_y, active_mission_id, completed_missions_json, sub_config_json, updated_at)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (ck, world, lx, ly, am, cm, sc, now),
            )
        return {"ok": True, "world": world}

    def complete_mission(self, world: str, mission_id: str) -> dict:
        found = _MISSION_LOOKUP.get(str(mission_id or ""))
        if not found:
            raise ValueError("Unknown Explore mission.")
        cat_world, meta = found
        ck = self._child_key()
        now = _now_iso()
        if world != cat_world or world not in self.get_settings()["enabled_worlds"]:
            raise ValueError("Mission unavailable.")
        stars_awarded = 0
        with self.junior._db() as db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM junior_discoveries WHERE child_key=? AND world=? AND item_id=?",
                              (ck, world, meta["target_item"])).fetchone():
                raise ValueError("Discover the mission target first.")
            row = db.execute("SELECT * FROM junior_explore_progress WHERE child_key=? AND world=?", (ck, cat_world)).fetchone()
            done = json.loads(row["completed_missions_json"]) if row else []
            is_new = mission_id not in done
            if is_new:
                done.append(mission_id)
            lx = float(row["last_x"]) if row else 0.5
            ly = float(row["last_y"]) if row else 0.5
            sc = row["sub_config_json"] if row else "{}"
            db.execute(
                """INSERT OR REPLACE INTO junior_explore_progress
                   (child_key, world, last_x, last_y, active_mission_id, completed_missions_json, sub_config_json, updated_at)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (ck, cat_world, lx, ly, "", json.dumps(done), sc, now),
            )
            if is_new and self.challenges is not None:
                self.challenges._add_stars(db, ck, 10, f"Explore mission: {meta['title']}", "explore_mission", mission_id, "system")
                stars_awarded = 10
        newly, stars = self._eval_milestones()
        return {
            "ok": True,
            "is_new": is_new,
            "mission": meta,
            "stars_awarded": stars_awarded,
            "new_achievements": newly,
            "star_balance": stars,
        }

    def storage_usage_bytes(self) -> int:
        total = 0
        for d in (self.thumb_dir, Path(self.junior.storage_dir) / "artworks"):
            if d.is_dir():
                for p in d.rglob("*"):
                    if p.is_file():
                        try:
                            total += p.stat().st_size
                        except OSError:
                            pass
        return total

    def get_state(self, include_disabled: bool = False) -> dict:
        ck = self._child_key()
        settings = self.get_settings()
        enabled_set = set(settings["enabled_worlds"])
        if not include_disabled and "explore" not in self.junior.get_profile(include_pin=False)["enabled_apps"]:
            enabled_set.clear()
        creations = self.list_creations() if include_disabled or "build" in self.junior.get_profile()["enabled_apps"] else []
        with self.junior._db() as db:
            disc_rows = db.execute("SELECT * FROM junior_discoveries WHERE child_key=?", (ck,)).fetchall()
            prog_rows = db.execute("SELECT * FROM junior_explore_progress WHERE child_key=? ORDER BY updated_at DESC", (ck,)).fetchall()
        discovered_map = {r["item_id"]: dict(r) for r in disc_rows}
        progress_map = {}
        last_world = "galactic"
        if prog_rows:
            last_world = prog_rows[0]["world"]
        for r in prog_rows:
            progress_map[r["world"]] = {
                "last_x": float(r["last_x"]),
                "last_y": float(r["last_y"]),
                "active_mission_id": r["active_mission_id"],
                "completed_missions": json.loads(r["completed_missions_json"] or "[]"),
                "sub_config": json.loads(r["sub_config_json"] or "{}"),
                "updated_at": r["updated_at"],
            }
        worlds_out = []
        for w in EXPLORE_CATALOG["worlds"]:
            if not include_disabled and w["id"] not in enabled_set:
                continue
            wp = progress_map.get(w["id"], {"completed_missions": [], "sub_config": {}, "active_mission_id": ""})
            discs = []
            for d in w["discoveries"]:
                hit = discovered_map.get(d["id"])
                discs.append({**d, "discovered": hit is not None, "discovered_at": hit["discovered_at"] if hit else "", "times_found": hit["times_found"] if hit else 0})
            missions = [{**m, "completed": m["id"] in wp.get("completed_missions", [])} for m in w["missions"]]
            worlds_out.append({
                **w,
                "enabled": w["id"] in enabled_set,
                "discoveries": discs,
                "missions": missions,
                "discovered_count": sum(1 for x in discs if x["discovered"]),
                "completed_missions_count": sum(1 for x in missions if x["completed"]),
                "progress": wp,
            })

        achievements = []
        star_balance = 0
        rewards = []
        if self.challenges is not None:
            try:
                achievements = self.challenges.list_achievements(ck, include_disabled=include_disabled)
                star_balance = self.challenges.star_balance(ck)
                rewards = self.challenges.list_rewards(ck, include_disabled=include_disabled)
            except Exception:
                pass

        return {
            "ok": True,
            "child_name": self.junior.get_profile(include_pin=False).get("child_name") or "Jensen",
            "settings": settings,
            "creations": creations,
            "worlds": worlds_out,
            "last_world": last_world if last_world in enabled_set else next((w for w in settings["enabled_worlds"] if w in enabled_set), ""),
            "stats": {
                "total_creations": len(creations),
                "total_discoveries": len(discovered_map),
                "total_catalog_discoveries": len(_DISCOVERY_LOOKUP),
                "completed_missions": sum(len(p.get("completed_missions", [])) for p in progress_map.values()),
                "storage_bytes": self.storage_usage_bytes(),
            },
            "star_balance": star_balance,
            "achievements": achievements,
            "rewards": rewards,
        }

    def _find_creation_by_query(self, query: str, kinds: set[str] | None = None) -> dict | None:
        q = str(query or "").lower()
        items = self.list_creations()
        if kinds:
            items = [x for x in items if x["kind"] in kinds]
        if not items:
            return None
        # Score by name & parameter keywords (e.g. "gold bugatti", "monster truck", "red rocket")
        best, best_score = None, 0
        tokens = [t for t in re.findall(r"[a-z0-9]+", q) if len(t) >= 3 and t not in ("the", "show", "let", "race", "built", "made", "with", "want", "open", "launch", "drive", "play")]
        for item in items:
            hay = f"{item['name']} {item['kind']} {json.dumps(item['params'])}".lower()
            score = sum(2 if t in item["name"].lower() else 1 for t in tokens if t in hay)
            if score > best_score:
                best, best_score = item, score
        return best or items[0]

    def handle_voice_command(self, text: str) -> dict | None:
        raw = str(text or "").strip()
        low = raw.lower()
        if not raw:
            return None
        prof = self.junior.get_profile(include_pin=False)
        if prof.get("entertainment_locked"):
            return None
        settings = self.get_settings()
        enabled_worlds = set(settings["enabled_worlds"]) if "explore" in prof["enabled_apps"] else set()

        # 1. "Continue my adventure"
        if re.search(r"\bcontinue\s+(?:my\s+)?adventure\b", low):
            st = self.get_state()
            w = st["last_world"]
            if w not in enabled_worlds:
                return {"handled": True, "response": "Explore worlds are paused right now by your parent settings."}
            return {"handled": True, "response": "Opening your last adventure!", "action": {"type": "launch_explore", "world": w}}

        # 2. "Take me to Mars" / "explore space" / "launch my rocket"
        if re.search(r"\b(?:take me to|go to|fly to|land on|explore)\s+(?:mars|saturn|jupiter|europa|moon|space|planets?|galaxy)\b", low) or re.search(r"\blaunch\s+(?:my\s+)?rocket\b", low):
            if "galactic" not in enabled_worlds:
                return {"handled": True, "response": "Galactic Expeditions is currently turned off in parent settings."}
            rocket = self._find_creation_by_query(low, {"rocket"})
            target = "mars" if "mars" in low else ("saturn" if "saturn" in low else ("moon" if "moon" in low else ""))
            rname = f" using {rocket['name']}" if rocket else ""
            dest = f" to {target.title()}" if target else " into space"
            return {
                "handled": True,
                "response": f"3, 2, 1, blast off{dest}{rname}!",
                "action": {"type": "launch_explore", "world": "galactic", "target": target, "creation_id": rocket["id"] if rocket else ""},
            }

        # 3. "Let's explore the ocean" / deep sea / submarine
        if re.search(r"\b(?:explore|dive|go to)\s+(?:the\s+)?(?:ocean|sea|deep sea|underwater|submarine)\b", low):
            if "deep_sea" not in enabled_worlds:
                return {"handled": True, "response": "Deep Sea Explorer is currently turned off in parent settings."}
            return {"handled": True, "response": "Diving into Deep Sea Explorer! Turn on your sonar!", "action": {"type": "launch_explore", "world": "deep_sea"}}

        # 4. "What diamonds / gems / crystals have I discovered?"
        if re.search(r"\b(?:what|which|how many)\s+(?:diamonds?|gems?|gemstones?|crystals?|minerals?)\b", low) or re.search(r"\bexplore\s+(?:the\s+)?(?:crystal|caverns?|caves?)\b", low):
            st = self.get_state()
            cav = next((w for w in st["worlds"] if w["id"] == "crystal_caverns"), None)
            found = [d["name"] for d in (cav["discoveries"] if cav else []) if d["discovered"]]
            if "explore" in low and "crystal_caverns" in enabled_worlds:
                return {"handled": True, "response": "Grabbing your flashlight for Crystal Caverns!", "action": {"type": "launch_explore", "world": "crystal_caverns"}}
            msg = f"You have discovered {len(found)} cavern treasures: {', '.join(found)}!" if found else "You haven't discovered any diamonds yet — let's shine your flashlight in Crystal Caverns!"
            return {"handled": True, "response": msg, "action": {"type": "open_universe", "tab": "discoveries", "world": "crystal_caverns"}}

        # 5. "Let me race the monster truck I built" / "race my ..."
        if re.search(r"\b(?:race|drive)\s+(?:the\s+|my\s+)?.*(?:monster\s*truck|truck|bugatti|lambo|supercar|car)\b", low):
            is_monster = "monster" in low or "truck" in low
            veh = self._find_creation_by_query(low, {"monster_truck"} if is_monster else {"supercar", "monster_truck"})
            if veh:
                game = "monster" if (is_monster or veh["kind"] == "monster_truck") else "racer"
                return {
                    "handled": True,
                    "response": f"Revving up {veh['name']}! Let's race!",
                    "action": {"type": "launch_game", "game": game, "creation_id": veh["id"]},
                }
            return {"handled": True, "response": "Starting the engines! Let's race!", "action": {"type": "launch_game", "game": "monster" if is_monster else "racer"}}

        # 6. "Show me my gold Bugatti" / "Show me my car / garage"
        if re.search(r"\bshow\s+me\s+my\s+.*(?:bugatti|lambo|car|supercar|truck|garage|vehicle)\b", low):
            veh = self._find_creation_by_query(low, {"supercar", "monster_truck"})
            if veh:
                return {
                    "handled": True,
                    "response": f"Opening {veh['name']} in your Garage!",
                    "action": {"type": "open_universe", "tab": "garage", "creation_id": veh["id"]},
                }
            return {"handled": True, "response": "Opening My Garage in your Universe!", "action": {"type": "open_universe", "tab": "garage"}}

        # 7. "Show me my dinosaurs" / "my robots" / "explore jurassic"
        if re.search(r"\b(?:show\s+me\s+my\s+(?:dinos?|dinosaurs?|robots?|mechs?|creatures?))\b", low):
            return {"handled": True, "response": "Opening My Creatures in your Universe!", "action": {"type": "open_universe", "tab": "creatures"}}
        if re.search(r"\b(?:explore|go to)\s+(?:the\s+)?(?:jurassic|dinosaur|jungle)\b", low):
            if "jurassic" not in enabled_worlds:
                return {"handled": True, "response": "Jurassic Expedition is turned off in parent settings."}
            dino = self._find_creation_by_query(low, {"dino"})
            return {"handled": True, "response": "Heading into Jurassic Expedition!", "action": {"type": "launch_explore", "world": "jurassic", "creation_id": dino["id"] if dino else ""}}

        # 8. "Show me my drawings" / gallery
        if re.search(r"\bshow\s+me\s+my\s+(?:drawings?|art|artwork|paintings?|gallery)\b", low):
            return {"handled": True, "response": "Opening My Gallery to show your masterpieces!", "action": {"type": "open_universe", "tab": "gallery"}}

        return None


def install_junior_universe_routes(app, junior, challenges, terminals, identity, require_admin, require_lan, ApiError):
    uni = JuniorUniverseStore(junior, challenges_store=challenges)
    app.state.junior_universe = uni

    def check_access(feature=None):
        profile = junior.get_profile(include_pin=False)
        if profile.get("entertainment_locked") or (feature and feature not in profile["enabled_apps"]):
            raise ApiError(403, "kids_restricted", "This activity is turned off.")

    # ---- Shared helpers ----
    def _send_art_to_dad(art_id: str, title: str, source_label: str) -> dict:
        from .junior_messages import dispatch_kid_message
        msg_store = getattr(app.state, "junior_messages", None)
        if msg_store is None:
            raise ApiError(503, "messaging_unavailable", "Messaging service unavailable.")
        art = next((item for item in junior.list_artworks() if item["id"] == art_id), None)
        if not art:
            raise ApiError(404, "not_found", "Artwork unavailable.")
        clean_title = art["title"][:120]
        return dispatch_kid_message(
            msg_store, junior, terminals,
            text=f"Look at the artwork I just made: \"{clean_title}\" 🎨 (check NEXUS Art Gallery!)",
            source_label=source_label,
        )

    # ---- iPad Web App Routes (/kids-api/universe/...) ----
    @app.get("/kids-api/universe/state", include_in_schema=False)
    async def kids_web_uni_state(request: Request):
        require_lan(request)
        check_access(None)
        return JSONResponse(uni.get_state(include_disabled=False), headers={"Cache-Control": "no-store"})

    @app.post("/kids-api/universe/creations", include_in_schema=False)
    async def kids_web_uni_save_creation(request: Request):
        require_lan(request)
        check_access('build')
        body = await request.json()
        try:
            res = uni.save_creation(
                kind=body.get("kind", ""),
                name=body.get("name", ""),
                params=body.get("params") or {},
                creation_id=body.get("id"),
                thumb_b64=body.get("thumb_b64"),
                favorite=body.get("favorite"),
            )
            return JSONResponse({"ok": True, **res}, headers={"Cache-Control": "no-store"})
        except ValueError as exc:
            raise ApiError(400, "invalid_creation", str(exc))

    @app.post("/kids-api/universe/creations/{cid}/duplicate", include_in_schema=False)
    async def kids_web_uni_dup_creation(request: Request, cid: str):
        require_lan(request)
        check_access('build')
        res = uni.duplicate_creation(cid)
        if not res:
            raise ApiError(404, "not_found", "Creation not found.")
        return JSONResponse({"ok": True, **res}, headers={"Cache-Control": "no-store"})

    @app.delete("/kids-api/universe/creations/{cid}", include_in_schema=False)
    async def kids_web_uni_del_creation(request: Request, cid: str):
        require_lan(request)
        check_access('build')
        if not uni.delete_creation(cid):
            raise ApiError(404, "not_found", "Creation not found.")
        return JSONResponse({"ok": True}, headers={"Cache-Control": "no-store"})

    @app.get("/kids-api/universe/creations/{cid}/thumb", include_in_schema=False)
    async def kids_web_uni_thumb(request: Request, cid: str):
        require_lan(request)
        check_access("build")
        p = uni.thumb_path(cid)
        if not p:
            raise ApiError(404, "not_found", "Thumbnail not found.")
        return FileResponse(p, media_type="image/png", headers={"Cache-Control": "private, max-age=300"})

    @app.post("/kids-api/universe/discover", include_in_schema=False)
    async def kids_web_uni_discover(request: Request):
        require_lan(request)
        check_access('explore')
        body = await request.json()
        try:
            world, item = str(body.get("world") or ""), str(body.get("item_id") or "")
            result = uni.record_discovery(world, item)
            for mid, (wid, mission) in _MISSION_LOOKUP.items():
                if wid == world and mission["target_item"] == item:
                    award = uni.complete_mission(world, mid)
                    result["award"] = award
                    result["new_achievements"].extend(award["new_achievements"])
                    result["star_balance"] = award["star_balance"]
                    break
            return JSONResponse(result, headers={"Cache-Control": "no-store"})
        except ValueError as exc:
            raise ApiError(400, "invalid_discovery", str(exc))

    @app.post("/kids-api/universe/mission/complete", include_in_schema=False)
    async def kids_web_uni_mission(request: Request):
        require_lan(request)
        check_access('explore')
        body = await request.json()
        try:
            return JSONResponse(uni.complete_mission(str(body.get("world") or ""), str(body.get("mission_id") or "")), headers={"Cache-Control": "no-store"})
        except ValueError as exc:
            raise ApiError(400, "invalid_mission", str(exc))

    @app.post("/kids-api/universe/progress", include_in_schema=False)
    async def kids_web_uni_progress(request: Request):
        require_lan(request)
        body = await request.json()
        if isinstance(body, dict) and "forge" in body:
            check_access("games")
            return app.state.forge_play(body["forge"], "IPAD-KIDS")
        check_access('explore')
        try:
            return JSONResponse(uni.save_progress(
                str(body.get("world") or ""),
                last_x=body.get("last_x"), last_y=body.get("last_y"),
                active_mission_id=body.get("active_mission_id"),
                sub_config=body.get("sub_config"),
            ), headers={"Cache-Control": "no-store"})
        except ValueError as exc:
            raise ApiError(400, "invalid_progress", str(exc))

    @app.post("/kids-api/universe/send-artwork-to-dad", include_in_schema=False)
    async def kids_web_send_art(request: Request):
        require_lan(request)
        check_access('create')
        body = await request.json()
        return JSONResponse(_send_art_to_dad(str(body.get("id") or ""), str(body.get("title") or ""), "iPad"), headers={"Cache-Control": "no-store"})

    # ---- Android Terminal Routes (/v1/junior/universe/...) ----
    @app.get("/v1/junior/universe/state", include_in_schema=False)
    async def term_uni_state(request: Request):
        await identity(request)
        check_access(None)
        return JSONResponse(uni.get_state(include_disabled=False), headers={"Cache-Control": "no-store"})

    @app.post("/v1/junior/universe/action", include_in_schema=False)
    async def term_uni_action(request: Request):
        await identity(request)
        check_access(None)
        body = await request.json()
        action = str(body.get("action") or "").strip().lower()
        try:
            check_access("build" if action.endswith("_creation") else "create" if action.startswith("send") else "explore")
            if action == "save_creation":
                res = uni.save_creation(
                    kind=body.get("kind", ""), name=body.get("name", ""),
                    params=body.get("params") or {}, creation_id=body.get("id"),
                    thumb_b64=body.get("thumb_b64"), favorite=body.get("favorite"),
                )
                return JSONResponse({"ok": True, "action": action, **res, "state": uni.get_state(include_disabled=False)})
            if action == "duplicate_creation":
                res = uni.duplicate_creation(str(body.get("id") or ""))
                if not res:
                    raise ApiError(404, "not_found", "Creation not found.")
                return JSONResponse({"ok": True, "action": action, **res, "state": uni.get_state(include_disabled=False)})
            if action == "delete_creation":
                uni.delete_creation(str(body.get("id") or ""))
                return JSONResponse({"ok": True, "action": action, "state": uni.get_state(include_disabled=False)})
            if action == "discover":
                res = uni.record_discovery(str(body.get("world") or ""), str(body.get("item_id") or ""))
                return JSONResponse({**res, "action": action, "state": uni.get_state(include_disabled=False)})
            if action == "complete_mission":
                res = uni.complete_mission(str(body.get("world") or ""), str(body.get("mission_id") or ""))
                return JSONResponse({**res, "action": action, "state": uni.get_state(include_disabled=False)})
            if action == "save_progress":
                uni.save_progress(str(body.get("world") or ""), last_x=body.get("last_x"), last_y=body.get("last_y"), active_mission_id=body.get("active_mission_id"), sub_config=body.get("sub_config"))
                return JSONResponse({"ok": True, "action": action})
            if action == "send_artwork_to_dad":
                res = _send_art_to_dad(str(body.get("id") or ""), str(body.get("title") or ""), "Tablet")
                return JSONResponse({**res, "action": action})
            raise ApiError(400, "unknown_action", f"Unknown universe action: {action}")
        except ValueError as exc:
            raise ApiError(400, "invalid_request", str(exc))

    @app.get("/v1/junior/universe/creations/{cid}/thumb", include_in_schema=False)
    async def term_uni_thumb(request: Request, cid: str):
        await identity(request)
        check_access("build")
        p = uni.thumb_path(cid)
        if not p:
            raise ApiError(404, "not_found", "Thumbnail not found.")
        return FileResponse(p, media_type="image/png", headers={"Cache-Control": "private, max-age=300"})

    # ---- NEXUS Admin Routes (/nexus-api/junior/universe/...) ----
    @app.get("/nexus-api/junior/universe/overview", include_in_schema=False)
    async def nexus_uni_overview(request: Request):
        await require_admin(request)
        return JSONResponse(uni.get_state(include_disabled=True), headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/universe/settings", include_in_schema=False)
    async def nexus_uni_settings(request: Request):
        await require_admin(request)
        body = await request.json()
        saved = uni.save_settings(body if isinstance(body, dict) else {})
        return JSONResponse({"ok": True, "settings": saved}, headers={"Cache-Control": "no-store"})

    @app.delete("/nexus-api/junior/universe/creations/{cid}", include_in_schema=False)
    async def nexus_uni_del_creation(request: Request, cid: str):
        await require_admin(request)
        if not uni.delete_creation(cid):
            raise ApiError(404, "not_found", "Creation not found.")
        return JSONResponse({"ok": True}, headers={"Cache-Control": "no-store"})

    @app.get("/nexus-api/junior/universe/creations/{cid}/thumb", include_in_schema=False)
    async def nexus_uni_thumb(request: Request, cid: str):
        await require_admin(request)
        p = uni.thumb_path(cid)
        if not p:
            raise ApiError(404, "not_found", "Thumbnail not found.")
        return FileResponse(p, media_type="image/png", headers={"Cache-Control": "private, max-age=300"})

    return uni
