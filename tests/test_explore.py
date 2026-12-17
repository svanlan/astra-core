from collections import Counter
from pathlib import Path

import pytest

from astra_core.junior import JuniorStore
from astra_core.junior_explore import Explore, query
from astra_core.junior_universe import JuniorUniverseStore
from astra_core.explore_library import CATEGORIES, ENTRIES


def test_guide():
    assert len(CATEGORIES) == 14
    assert len({i["fact"] for i in ENTRIES.values()}) == 224
    assert set(Counter(i["category"] for i in ENTRIES.values()).values()) == {16}
    for c in CATEGORIES:
        assert (Path("astra_core/kids_web")/f"field{c['plate']}.jpg").is_file()
    for text,uid in [("Show me a Bugatti.","cars-0"),("How big was a T-Rex?","dino-0"),
                     ("Show me the biggest animal.","sea-0"),("What does a volcano do?","earth-0")]:
        assert query(text,list(ENTRIES.values()))["id"] == uid
    assert query("Tell me something cool.",list(ENTRIES.values()))


def test_parent_and_child(tmp_path):
    j = JuniorStore(tmp_path/"test.sqlite3")
    j.save_profile(dict(bedtime_start="00:00",bedtime_end="00:00"))
    guide = Explore(j,JuniorUniverseStore(j))
    child = guide.state()["child"]
    def post(op,**kw):
        return guide.state(dict(child=child,op=op,**kw),True)
    data = guide.state(dict(child=child,events=[dict(op="visit",id="cars-0"),dict(op="star",id="cars-0",on=True)]))
    assert data["favorites"] == ["cars-0"] and data["history"][0]["id"] == "cars-0"
    assert guide.voice("Show me a Bugatti.")
    post("visibility",id="cars",visible=False)
    assert not guide.voice("Show me a Bugatti.") and not guide.state()["favorites"]
    post("visibility",id="cars",visible=True)
    assert guide.state()["favorites"] == ["cars-0"]
    with pytest.raises(ValueError):
        post("publish",art="cars-0",name="Look",fact="https://example.org")
    item=post("publish",art="cars-0",name="Wheels",fact="Tires grip the road.")["items"][-1]
    assert guide.state()["items"][-1] == item
    post("delete",id=item["id"])
    assert len(guide.state()["items"]) == 224
    j.save_profile(dict(entertainment_locked=True))
    assert not guide.access()
