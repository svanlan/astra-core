"""FORGE catalog and child-scoped, mergeable arcade saves."""
import json
from fastapi import Request
from fastapi.responses import JSONResponse

GAMES = {
    "blocks": ("Block Blitz", "Stack bright pieces and clear rows."),
    "frog": ("Frog Hop", "Dodge traffic and ride floating logs."),
    "astro": ("Astro Blast", "Steer through a belt of splitting rocks."),
    "breaker": ("Neon Breaker", "Bounce through glowing crystal walls."),
    "maze": ("Maze Munch", "Gather fireflies and outsmart the wisps."),
    "galaxy": ("Galaxy Defense", "Protect the star garden from invaders."),
    "turbo": ("Turbo Sprint", "Weave through sunset traffic and collect fuel."),
    "pinball": ("Pinball Panic", "Flip the comet through the star bumpers."),
    "jensen": ("Jensen's World", "Nine adventures with Digger!"),
    "bugatti": ("Bugatti Rainbow", ""), "crusher": ("Cardboard Crusher", ""),
    "monster": ("Monster Truck Volcano!", ""), "racer": ("Supercar Turbo Dash", ""),
    "rocket": ("Rocket Star Collector", ""), "memory": ("Cosmic Memory Match", ""),
    "simon": ("ASTRA Glow Simon", ""), "bubble": ("Neon Bubble Pop", ""),
}
LEVELS = "fern eggs fang pit lift axle moon bell crown".split()
BADGES = ["First play", "100 points", "Next stage", "1000 points", "Five minutes"]
HEADERS = {"Cache-Control": "no-store"}


def number(value, limit=999999999):
    if type(value) is not int or not 0 <= value <= limit:
        raise ValueError("Number outside allowed range")
    return value


def merge_records(old, incoming):
    result = dict(old)
    if not isinstance(incoming, dict):
        raise ValueError("Invalid save")
    for key, r in incoming.items():
        if key not in LEVELS or not isinstance(r, dict):
            raise ValueError("Invalid level")
        prev = old.get(key, {})
        result[key] = dict(cleared=prev.get("cleared") or r.get("cleared") is True,
                           bone=prev.get("bone") or r.get("bone") is True,
                           best=max(prev.get("best", 0), number(r.get("best", 0), 999)))
    return result


def install_forge(app, junior, challenges, identity, require_admin, push, ApiError):
    with junior._db() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS forge_games(
            child TEXT, game TEXT, data TEXT NOT NULL, PRIMARY KEY(child,game))""")

    def load(db, child):
        games = {k: dict(title=v[0], description=v[1], enabled=True, assigned=[], art="",
                         epoch=0, score=0, stage=1, badges=[], seconds={}, records={})
                 for k, v in GAMES.items()}
        for key, raw in db.execute("SELECT game,data FROM forge_games WHERE child=?", (child,)):
            if key in games:
                games[key].update(json.loads(raw))
        return games

    def catalog(tid=None):
        child, _ = challenges.current_child_key()
        with junior._db() as db:
            games = load(db, child)
        if tid is not None:
            for game in games.values():
                assigned = game.pop("assigned")
                game["enabled"] = game["enabled"] and (not assigned or str(tid) in assigned)
                game["elapsed"] = game.pop("seconds").get(str(tid), 0)
        return dict(child=child, games=games, badges=BADGES, levels=LEVELS)

    junior.forge = catalog

    def update(body, tid=None):
        child, _ = challenges.current_child_key()
        key = body.get("game")
        if not isinstance(key, str) or key not in GAMES or body.get("child") != child:
            raise ApiError(409, "forge_profile", "Reload the current child and game.")
        with junior._db() as db:
            db.execute("BEGIN IMMEDIATE")
            g = load(db, child)[key]
            if body.get("epoch") != g["epoch"]:
                raise ApiError(409, "forge_changed", "Save changed in FORGE. Reload the game.")
            if tid is None:
                if "enabled" in body:
                    assigned = body.get("assigned", [])
                    art = body.get("art", "")
                    if not isinstance(assigned, list) or len(assigned)>64 or not all(isinstance(a,str) and len(a)<=100 for a in assigned):
                        raise ValueError("Invalid terminal assignments")
                    if art and art not in {a["id"] for a in junior.list_artworks()}:
                        raise ValueError("Select an existing drawing")
                    g.update(title=str(body["title"]).strip()[:64] or GAMES[key][0],
                             description=str(body.get("description","")).strip()[:180],
                             enabled=body["enabled"] is True, assigned=assigned, art=art)
                else:
                    times = body.get("seconds", {})
                    badges = body.get("badges", [])
                    if not isinstance(times,dict) or set(times)-set(g["seconds"]):
                        raise ValueError("Unknown terminal")
                    if not isinstance(badges,list) or any(b not in BADGES for b in badges):
                        raise ValueError("Unknown achievement")
                    g.update(score=number(body["score"]),stage=max(1,number(body["stage"],99)),
                             badges=list(dict.fromkeys(badges)),epoch=g["epoch"]+1)
                    g["seconds"].update({t:number(v) for t,v in times.items()})
                    if key=="jensen":
                        g["records"]=merge_records({},body["records"])
            else:
                if not g["enabled"] or (g["assigned"] and tid not in g["assigned"]):
                    raise ApiError(403,"forge_hidden","Game unavailable")
                g["score"]=max(g["score"],number(body.get("score",0)))
                g["stage"]=max(g["stage"],number(body.get("stage",1),99))
                g["seconds"][tid]=max(g["seconds"].get(tid,0),number(body.get("elapsed",0)))
                if key=="jensen":
                    g["records"]=merge_records(g["records"],body.get("records",{}))
                conditions=[True,g["score"]>=100,g["stage"]>1,g["score"]>=1000,sum(g["seconds"].values())>=300]
                g["badges"]=[b for b,won in zip(BADGES,conditions) if won or b in g["badges"]]
            db.execute("INSERT OR REPLACE INTO forge_games VALUES(?,?,?)",(child,key,json.dumps(g)))

    def save(body,tid=None):
        try:
            if not isinstance(body,dict):
                raise ValueError("Invalid game data")
            update(body,tid)
        except (KeyError, ValueError, TypeError) as exc:
            raise ApiError(422,"forge_invalid","Check game fields and numeric limits.") from exc
        return JSONResponse(catalog(tid),headers=HEADERS)

    def play(body,tid):
        profile=junior.get_profile()
        if "games" not in profile["enabled_apps"] or profile.get("entertainment_locked"):
            raise ApiError(403,"forge_locked","Games are locked")
        return save(body,str(tid))

    app.state.forge_play=play

    @app.post("/v1/junior/forge",include_in_schema=False)
    async def report(request: Request):
        tid=await identity(request)
        return play(await request.json(),tid)

    @app.post("/nexus-api/junior/forge",include_in_schema=False)
    async def edit(request: Request):
        await require_admin(request)
        result=save(await request.json())
        push()
        return result
