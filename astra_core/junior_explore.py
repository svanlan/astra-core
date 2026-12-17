"""JUNIOR's approved discovery library and bounded per-child journal."""
import json
import re
import secrets
from datetime import timedelta
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse
from .explore_library import CATEGORIES, ENTRIES
from .junior import _in_bedtime_window

GROUPS = {c["id"] for c in CATEGORIES}
WORLDS = dict(dino="jurassic", space="galactic", sea="deep_sea", cars="extreme_terrain",
              trucks="extreme_terrain", earth="crystal_caverns")


def plain(value, limit):
    value = " ".join(str(value or "").split())
    if not 1 <= len(value) <= limit or re.search(r"[<>@/\\]|www\.|\w\.\w{2,}|\w+://", value, re.I):
        raise ValueError
    return value


def query(text, items):
    def clean(s):
        return re.sub("[^a-z0-9]", "", s.lower())
    key = clean(text).removeprefix("astra")
    if key in ("tellmesomethingcool", "surpriseme", "showmesomethingcool"):
        return secrets.choice(items) if items else None
    key = re.sub(r"^(?:showme|howbig(?:was|is)|tellmeabout|whatdoes|whatis)(?:the|an|a)?", "", key)
    aliases = {"trex":"dino-0","tyrannosaurusrex":"dino-0","bugatti":"cars-0",
               "lamborghini":"cars-1","biggestanimal":"sea-0","largestanimal":"sea-0",
               "volcanodo":"earth-0","dinosaur":"dino-0","monstertruck":"trucks-0"}
    return next((i for i in items if i["id"] == aliases.get(key) or clean(i["name"]) == key), None)


class Explore:
    def __init__(self, junior, universe):
        self.junior, self.universe = junior, universe
        with junior._db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS junior_field_guide(child TEXT PRIMARY KEY, data TEXT NOT NULL)")

    def access(self):
        p = self.junior.get_profile(include_pin=False)
        return ("explore" in p["enabled_apps"] and not p.get("entertainment_locked")
                and not _in_bedtime_window(p.get("bedtime_start","20:30"), p.get("bedtime_end","07:00"),
                                           self.junior.tz_name))

    def state(self, change=None, admin=False):
        child = self.universe._child_key()
        settings = self.universe.get_settings()
        now = self.junior._routine_clock()
        with self.junior._db() as db:
            if change:
                db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT data FROM junior_field_guide WHERE child=?", (child,)).fetchone()
            data = json.loads(row[0]) if row else dict(hidden=[], custom={}, favorites=[], history=[])
            if change and change.get("child") != child:
                raise ValueError
            hidden, custom, favorites, history = (data[k] for k in ("hidden","custom","favorites","history"))
            if admin and change:
                uid = change.get("id") or ""
                op = change.get("op")
                if op == "visibility" and uid in GROUPS | ENTRIES.keys() | custom.keys():
                    if uid in hidden:
                        hidden.remove(uid)
                    if not change.get("visible"):
                        hidden.append(uid)
                elif op == "publish":
                    art = ENTRIES[change["art"]]
                    if uid and uid not in custom or not uid and len(custom) >= 100:
                        raise ValueError
                    uid = uid or uuid4().hex
                    custom[uid] = dict(id=uid, name=plain(change["name"],64), fact=plain(change["fact"],900),
                                       category=art["category"], plate=art["plate"], tile=art["tile"], art=art["id"])
                elif op == "delete" and uid in custom:
                    del custom[uid]
                    for seq in (favorites, hidden):
                        if uid in seq:
                            seq.remove(uid)
                    history[:] = [h for h in history if h["id"] != uid]
                elif op == "clear":
                    history.clear()
                elif op == "unstar" and uid in favorites:
                    favorites.remove(uid)
                else:
                    raise ValueError
            categories = [c for c in CATEGORIES if admin or (c["id"] not in hidden and
                          (c["id"] not in WORLDS or WORLDS[c["id"]] in settings["enabled_worlds"]))]
            groups = {c["id"] for c in categories}
            items = {k:v for k,v in (ENTRIES | custom).items() if admin or (
                v["category"] in groups and k not in hidden and v.get("art") not in hidden)}
            if change and not admin:
                events = change["events"]
                if not isinstance(events,list) or len(events) > 64:
                    raise ValueError
                for event in events:
                    uid = event["id"]
                    if uid not in items:
                        continue
                    if event.get("op") == "visit":
                        history[:] = [h for h in history if h["id"] != uid]
                        history.insert(0, dict(id=uid, time=now.isoformat(timespec="minutes")))
                        del history[40:]
                    elif event.get("op") == "star":
                        if uid in favorites:
                            favorites.remove(uid)
                        if event.get("on") is True:
                            favorites.insert(0, uid)
                    else:
                        raise ValueError
            if change:
                db.execute("INSERT OR REPLACE INTO junior_field_guide VALUES(?,?)",(child,json.dumps(data)))
        p = self.junior.get_profile(include_pin=False)
        h,m = map(int,p.get("bedtime_start","20:30").split(":"))
        expires = now.replace(hour=h,minute=m,second=0,microsecond=0)
        if expires <= now:
            expires += timedelta(days=1)
        return dict(categories=categories, items=list(items.values()), child=child,
                    hidden=hidden if admin else [], day=now.date().toordinal(),
                    expires=int(min(expires,now+timedelta(hours=12)).timestamp()*1000),
                    favorites=[k for k in favorites if k in items],
                    history=[h for h in history if h["id"] in items],
                    narration=settings["narration_enabled"], sound=settings["sfx_enabled"])

    def voice(self, text):
        if not self.access():
            return
        state = self.state()
        item = query(text,state["items"])
        if item:
            return dict(handled=True, response=item["name"], action=dict(type="launch_explore", discovery=item["id"]))


def install_explore(app, junior, universe, identity, require_admin, require_lan, ApiError):
    service = app.state.explore = Explore(junior, universe)

    @app.api_route("/kids-api/explore", methods=["GET","POST"], include_in_schema=False)
    @app.api_route("/v1/junior/explore", methods=["GET","POST"], include_in_schema=False)
    @app.api_route("/nexus-api/junior/explore", methods=["GET","POST"], include_in_schema=False)
    async def explore(request: Request):
        path = request.url.path
        admin = path.startswith("/nexus-api/")
        if admin:
            await require_admin(request)
        else:
            if path.startswith("/kids-api/"):
                require_lan(request)
            elif junior.get_mode(await identity(request)) != "kids":
                raise ApiError(403,"restricted","Kids Mode required.")
            if not service.access():
                raise ApiError(403,"restricted","Explore is paused.")
        try:
            patch = None
            if request.method == "POST":
                if request.headers.get("content-type","").split(";")[0] != "application/json":
                    raise ValueError
                raw = bytearray()
                async for part in request.stream():
                    if len(raw)+len(part)>16384:
                        raise ValueError
                    raw.extend(part)
                patch = json.loads(raw)
                if not isinstance(patch,dict) or not patch:
                    raise ValueError
            data = service.state(patch, admin)
        except (KeyError,TypeError,ValueError,AttributeError):
            raise ApiError(422,"invalid_explore","Check the child, illustration and plain text fields.") from None
        return JSONResponse(data,headers={"Cache-Control":"no-store"})
