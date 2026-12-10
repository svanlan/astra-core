import asyncio
from types import SimpleNamespace

import httpx

from astra_core import cinema_discovery as discovery
from astra_core.assistant_tools import AssistantTools


def test_plex_candidates_apply_all_objective_filters(monkeypatch):
    monkeypatch.setenv("ASTRA_PLEX_URL", "https://plex.example:32400")
    monkeypatch.setenv("ASTRA_PLEX_TOKEN", "private-plex-token")
    movie = {"ratingKey": "1", "type": "movie", "title": "Example",
             "year": 2001, "duration": 119 * 60000, "contentRating": "PG",
             "Genre": [{"tag": "Horror"}], "Role": [{"tag": "Bruce Campbell"}],
             "thumb": "/library/metadata/1/thumb/123"}
    def serve(request):
        assert request.headers["X-Plex-Token"] == "private-plex-token"
        if request.url.path == "/library/sections":
            return httpx.Response(200, json={"MediaContainer": {"Directory": [{"key": "3", "type": "movie"}]}})
        assert request.url.path == "/library/sections/3/all"
        assert request.headers["X-Plex-Container-Size"] == "150"
        entries = [movie, dict(movie, ratingKey="2", viewCount=1),
                   dict(movie, ratingKey="3", duration=120 * 60000),
                   dict(movie, ratingKey="4", year=2000), dict(movie, ratingKey="5", contentRating="R"),
                   dict(movie, ratingKey="6", Role=[])]
        return httpx.Response(200, json={"MediaContainer": {"Metadata": entries}})
    criteria = discovery.Criteria(kind="movie", genre="Horror", actor="Bruce Campbell",
                                  first_year=2001, under_minutes=120, watch="unwatched", family=True)
    items, limited = asyncio.run(discovery.candidates(criteria, httpx.MockTransport(serve)))
    assert not limited
    assert [item["id"] for item in items] == ["1"]
    assert items[0]["artwork_url"] == "/v1/media/plex/artwork/1/thumb/123"
    assert "private-plex-token" not in str(items)


def test_rank_and_ordinal_use_only_server_results(monkeypatch):
    movie = {"id": "1", "type": "movie", "name": "One", "summary": "", "genres": ["Horror"], "content_rating": "PG"}
    items = [movie, dict(movie, id="2", name="Two")]
    plans = iter([discovery.Ranking(choices=[2, 55, 2, 1])])
    async def structured(*args):
        assert args[1] is discovery.Ranking  # Objective filters no longer need extraction.
        return next(plans)
    async def candidates(criteria):
        assert criteria.genre == "Horror"
        return items, False
    async def details(identifier):
        assert identifier == "1"
        return {"status": "connected", "item": dict(movie, duration=800000, position=5000)}
    async def begin(*args):
        pass
    monkeypatch.setattr(discovery, "structured", structured)
    monkeypatch.setattr(discovery, "candidates", candidates)
    monkeypatch.setattr(discovery, "plex_details", details)
    tools = AssistantTools(None, None, None, None, SimpleNamespace())
    monkeypatch.setattr(tools, "begin", begin)
    result = asyncio.run(discovery.discover(tools, "Find a horror movie", {}, "req", "terminal", "digest", ""))
    assert [item["id"] for item in result.tool["items"]] == ["2", "1"]
    result = asyncio.run(discovery.discover(tools, "Play the second one", result.tool, "req", "terminal", "digest", ""))
    action = result.tool["terminal_action"]
    assert action["action"] == "cinema_play"
    assert action["arguments"]["item"]["position"] == 5000


def test_plain_language_constraints_take_precedence():
    assert discovery.explicit_filters("Find a scary movie released after 2000 under two hours that I have not watched") == {
        "kind": "movie", "genre": "Horror", "first_year": 2001, "under_minutes": 120, "watch": "unwatched",
    }
    assert discovery.explicit_filters("What movies have I added recently") == {"kind": "movie", "order": "recent"}
    assert discovery.explicit_filters("What movies do I have with Bruce Campbell")["kind"] == "movie"
