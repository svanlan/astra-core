import asyncio

import httpx
import pytest

from astra_core.plex import discover_plex, plex_artwork


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv("ASTRA_PLEX_URL", "https://plex.example:32400")
    monkeypatch.setenv("ASTRA_PLEX_TOKEN", "test-token")


def test_movie_and_show_samples_keep_token_private(configured):
    def respond(request):
        assert request.headers["X-Plex-Token"] == "test-token"
        if request.url.path == "/library/sections":
            rows = [{"key": str(i), "title": kind, "type": kind}
                    for i, kind in enumerate(["movie", "show", "artist"], 1)]
            return httpx.Response(200, json={"MediaContainer": {"Directory": rows}})
        assert request.url.path in {"/library/sections/1/all", "/library/sections/2/all"}
        assert request.headers["X-Plex-Container-Size"] == "3"
        rows = [{"title": "Sample", "thumb": "/library/metadata/7/thumb/123"},
                {"title": "External test-token", "thumb": "//other.example/art"}] * 2
        return httpx.Response(200, json={"MediaContainer": {"Metadata": rows}})

    result = asyncio.run(discover_plex(httpx.MockTransport(respond)))
    assert result["status"] == "connected"
    assert [lib["type"] for lib in result["libraries"]] == ["movie", "show"]
    assert len(result["libraries"][0]["sample"]) == 3
    assert result["libraries"][0]["sample"][:2] == [
        {"name": "Sample", "artwork_url": "/v1/media/plex/artwork/7/thumb/123"},
        {"name": "External [redacted]", "artwork_url": None},
    ]
    assert "test-token" not in str(result)


@pytest.mark.parametrize(("code", "reason"), [(401, "access_denied"), (302, "upstream_error")])
def test_failures_do_not_follow_redirects(configured, code, reason):
    calls = []

    def respond(request):
        calls.append(request.url.host)
        return httpx.Response(code, headers={"Location": "https://other.example"})

    result = asyncio.run(discover_plex(httpx.MockTransport(respond)))
    assert result["reason"] == reason
    assert result["status"] == ("not_configured" if code == 401 else "failed")
    assert result["libraries"] == []
    assert calls == ["plex.example"]


def test_unconfigured_never_calls_provider(monkeypatch):
    monkeypatch.delenv("ASTRA_PLEX_TOKEN", raising=False)
    def unexpected(request):
        pytest.fail("Missing token must prevent a network request")

    result = asyncio.run(discover_plex(httpx.MockTransport(unexpected)))
    assert result["status"] == "not_configured"
    assert result["reason"] == "missing_configuration"
    assert "ASTRA_PLEX_TOKEN" in result["message"]

def test_artwork_uses_private_auth_and_rejects_arbitrary_paths(configured):
    def respond(request):
        assert request.url.path == "/library/metadata/7/thumb/123"
        assert request.headers["X-Plex-Token"] == "test-token"
        return httpx.Response(200, content=b"image fixture", headers={"Content-Type": "image/jpeg"})

    transport = httpx.MockTransport(respond)
    assert asyncio.run(plex_artwork("7/thumb/123", transport)) == (b"image fixture", "image/jpeg")
    assert asyncio.run(plex_artwork("../../identity", transport)) is None


def test_browse_returns_sanitized_episode_page(configured):
    from astra_core.plex import browse_plex

    def respond(request):
        assert request.url.path == "/library/metadata/7/children"
        assert request.headers["X-Plex-Token"] == "test-token"
        assert request.headers["X-Plex-Container-Start"] == "12"
        return httpx.Response(200, json={"MediaContainer": {"totalSize": 30, "Metadata": [
            {"ratingKey": "8", "title": "Episode", "type": "episode",
             "summary": "test-token", "thumb": "/library/metadata/8/thumb/1",
             "index": 4, "parentIndex": 2, "originallyAvailableAt": "2024-10-12"},
        ]}})

    result = asyncio.run(browse_plex("children", "7", 12, httpx.MockTransport(respond)))
    assert result["more"] and result["next_offset"] == 13 and result["items"][0]["id"] == "8"
    assert (result["items"][0]["episode"], result["items"][0]["season"], result["items"][0]["aired"]) == (4, 2, "2024-10-12")
    assert result["items"][0]["artwork_url"].startswith("/v1/media/plex/artwork/")
    assert "test-token" not in str(result)


def test_playback_resolves_movie_and_proxies_only_its_byte_range(configured, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from types import SimpleNamespace
    from astra_core import media, plex

    class PartStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b"video"

    def respond(request):
        assert request.headers["X-Plex-Token"] == "test-token"
        if request.url.path == "/library/metadata/7":
            return httpx.Response(200, json={"MediaContainer": {"Metadata": [
                {"ratingKey": "7", "type": "movie", "Media": [
                    {"Part": [{"key": "/library/parts/12/34/file.mp4"}]}]},
            ]}})
        if request.url.path == "/:/timeline":
            assert request.url.params["ratingKey"] == "7"
            assert request.url.params["time"] == "15000"
            assert request.url.params["state"] == "stopped"
            return httpx.Response(200)
        assert request.url.path == "/library/parts/12/34/file.mp4"
        assert request.headers["Range"] == "bytes=0-4"
        return httpx.Response(206, stream=PartStream(), headers={
            "Content-Range": "bytes 0-4/100", "Content-Type": "video/mp4",
        })

    def client(origin, token, transport=None):
        return plex.plex_client(origin, token, httpx.MockTransport(respond))

    monkeypatch.setattr(media, "plex_client", client)

    async def playable(identifier):
        return await original_playable(identifier, httpx.MockTransport(respond))

    original_playable = plex.plex_playable_part
    monkeypatch.setattr(media, "plex_playable_part", playable)
    app = FastAPI()

    async def identity(request):
        return "fixture-terminal"

    media.install_media_routes(app, SimpleNamespace(obs=SimpleNamespace(limit=lambda *a, **k: True)), identity)
    with TestClient(app) as terminal:
        response = terminal.post("/v1/media/plex/play/7")
        assert response.status_code == 200
        assert "test-token" not in response.text
        stream = terminal.get(response.json()["path"], headers={"Range": "bytes=0-4"})
        assert stream.status_code == 206 and stream.content == b"video"
        assert stream.headers["Content-Range"] == "bytes 0-4/100"
        assert terminal.get("/v1/media/plex/stream/unknown").status_code == 404
        progress_path = response.json()["path"].replace("/stream/", "/progress/")
        update = {"position": 15000, "duration": 90000, "state": "stopped"}
        assert terminal.post(progress_path, json=update).status_code == 204
        assert terminal.post("/v1/media/plex/progress/unknown", json=update).status_code == 404
        replacement = terminal.post("/v1/media/plex/play/7")
        assert replacement.json()["path"] != response.json()["path"]
        assert terminal.get(response.json()["path"]).status_code == 404
        assert terminal.post(progress_path, json=update).status_code == 204


def test_search_queries_every_movie_and_show_section(configured):
    from astra_core.plex import search_plex

    def respond(request):
        assert request.headers["X-Plex-Token"] == "test-token"
        if request.url.path == "/library/sections":
            return httpx.Response(200, json={"MediaContainer": {"Directory": [
                {"key": "1", "type": "movie"}, {"key": "2", "type": "show"},
                {"key": "3", "type": "movie", "title": "Wrestling"}, {"key": "4", "type": "artist"},
            ]}})
        key = int(request.url.path.split("/")[-2])
        assert request.url.params["title"] == "tEsT"
        assert request.headers["X-Plex-Container-Start"] == "12"
        assert key in (1, 2, 3)
        return httpx.Response(200, json={"MediaContainer": {"totalSize": 13, "Metadata": [
            {"ratingKey": str(100 + key), "title": "Test title", "type": "show" if key == 2 else "movie"},
        ]}})

    result = asyncio.run(search_plex("tEsT", 12, httpx.MockTransport(respond)))
    assert [item["id"] for item in result["items"]] == ["101", "102", "103"]
    assert not result["more"]


def test_continue_watching_selects_newest_partial_movie_or_episode(configured):
    from astra_core.plex import continue_watching

    def respond(request):
        assert request.url.path == "/hubs/continueWatching"
        assert request.headers["X-Plex-Token"] == "test-token"
        movie = {"ratingKey": "1", "type": "movie", "title": "Movie",
                 "viewOffset": 20, "duration": 100, "lastViewedAt": 5}
        episode = {"ratingKey": "2", "type": "episode", "title": "Episode",
                   "grandparentTitle": "Series", "viewOffset": 40, "duration": 100,
                   "lastViewedAt": 8, "thumb": "/library/metadata/2/thumb/9"}
        return httpx.Response(200, json={"MediaContainer": {"Metadata": [
            movie, episode, dict(movie, lastViewedAt=10, viewOffset=0),
            dict(movie, lastViewedAt=12, viewOffset=100),
        ]}})

    result = asyncio.run(continue_watching(httpx.MockTransport(respond)))
    assert result["status"] == "connected"
    assert [item["id"] for item in result["items"]] == ["2", "1"]
    assert result["item"] == {
        "id": "2", "type": "episode", "name": "Series · Episode", "summary": "",
        "position": 40, "duration": 100, "artwork_url": "/v1/media/plex/artwork/2/thumb/9",
    }



def test_recent_plex_titles_use_real_add_date_and_safe_backdrop(configured):
    from astra_core.plex import browse_plex

    def respond(request):
        assert request.url.path == "/library/sections/1/all"
        assert request.url.params["sort"] == "addedAt:desc"
        return httpx.Response(200, json={"MediaContainer": {"Metadata": [
            {"ratingKey": "7", "type": "movie", "title": "New movie", "addedAt": 100,
             "art": "/library/metadata/7/art/123", "thumb": "/library/metadata/7/thumb/123"},
            {"ratingKey": "8", "type": "movie", "title": "Older movie", "addedAt": 99,
             "art": "https://example.com/art?token=test-token"},
        ]}})

    result = asyncio.run(browse_plex("recent", "1", 0, httpx.MockTransport(respond)))
    first, second = result["items"]
    assert first["added_at"] == 100
    assert first["backdrop_url"] == "/v1/media/plex/artwork/7/art/123"
    assert not second["backdrop_url"] and "test-token" not in str(result)


def test_plex_details_preserve_real_ratings_cast_and_next_episode(configured):
    from astra_core.plex import plex_details

    def respond(request):
        assert request.url.path == "/library/metadata/77"
        assert request.url.params["includeOnDeck"] == "1"
        return httpx.Response(200, json={"MediaContainer": {"Metadata": [{
            "ratingKey": "77", "type": "show", "title": "Series", "rating": 7.8, "audienceRating": 8.9,
            "leafCount": 12, "viewedLeafCount": 2, "contentRating": "TV-PG",
            "Role": [{"tag": "Actor", "role": "Lead", "thumb": "/library/people/5/thumb/10"}],
            "OnDeck": {"Metadata": [{"ratingKey": "78", "type": "episode", "title": "Next", "viewOffset": 30,
                                     "duration": 120, "index": 3}]},
            "Related": {"Hub": [{"Metadata": [{"ratingKey": "77", "type": "show"},
                                              {"ratingKey": "79", "type": "show", "title": "Other"}]}]},
        }]}})

    item = asyncio.run(plex_details("77", httpx.MockTransport(respond)))["item"]
    assert item["ratings"] == [{"label": "Audience", "value": 8.9}, {"label": "Critics", "value": 7.8}]
    assert item["cast"] == [{"name": "Actor", "character": "Lead",
                             "artwork_url": "/v1/media/plex/artwork/people/5/thumb/10"}]
    assert (item["watched_count"], item["episode_count"]) == (2, 12)
    assert item["next_episode"]["position"] == 30
    assert [row["id"] for row in item["related"]] == ["79"]


def test_plex_cast_cdn_only_accepts_fixed_portrait_paths_without_sending_token(configured):
    from astra_core.plex import plex_artwork

    reference = "portrait/a/people/" + "b" * 32 + ".jpg"

    def respond(request):
        assert request.url.host == "metadata-static.plex.tv"
        assert "X-Plex-Token" not in request.headers
        return httpx.Response(200, content=b"portrait", headers={"Content-Type": "image/jpeg"})

    transport = httpx.MockTransport(respond)
    assert asyncio.run(plex_artwork(reference, transport)) == (b"portrait", "image/jpeg")
    assert asyncio.run(plex_artwork("portrait/../" + reference, transport)) is None


def test_episode_neighbors_cross_page_and_season_boundary(configured):
    from astra_core.plex import plex_playback_context

    def episode(identifier, season=1):
        return {"ratingKey": str(identifier), "type": "episode", "title": f"Title {identifier}",
                "parentIndex": season, "index": identifier, "duration": 24000}

    def respond(request):
        if request.url.path == "/library/metadata/50":
            assert request.url.params["includeChapters"] == "1"
            return httpx.Response(200, json={"MediaContainer": {"Metadata": [
                {**episode(50), "grandparentRatingKey": "999",
                 "Chapter": [{"startTimeOffset": 1200}, {"startTimeOffset": 1200}, {"startTimeOffset": -1}]},
            ]}})
        assert request.url.path == "/library/metadata/999/allLeaves"
        offset = int(request.headers["X-Plex-Container-Start"])
        rows = [episode(index) for index in range(1, 51)] if offset == 0 else [episode(51, 2)]
        return httpx.Response(200, json={"MediaContainer": {"Metadata": rows, "totalSize": 51}})

    context = asyncio.run(plex_playback_context("50", httpx.MockTransport(respond)))
    assert context["chapters"] == [1200]
    assert context["previous"]["id"] == "49"
    assert (context["next"]["id"], context["next"]["season"]) == ("51", 2)


def test_library_picks_use_plex_ranking_and_skip_started_titles(configured):
    from astra_core.plex import browse_plex

    def respond(request):
        assert request.url.path == "/library/sections/1/all"
        assert request.url.params["unwatched"] == "1"
        assert request.url.params["sort"] == "audienceRating:desc,addedAt:desc"
        assert request.headers["X-Plex-Container-Size"] == "36"
        return httpx.Response(200, json={"MediaContainer": {"Metadata": [
            {"ratingKey": "7", "type": "movie", "title": "Zulu"},
            {"ratingKey": "8", "type": "movie", "title": "In progress", "viewOffset": 42},
            {"ratingKey": "9", "type": "show", "title": "Started show", "viewedLeafCount": 1},
            {"ratingKey": "10", "type": "movie", "title": "Alpha"},
        ]}})

    result = asyncio.run(browse_plex("picks", "1", 0, httpx.MockTransport(respond)))
    assert [item["name"] for item in result["items"]] == ["Zulu", "Alpha"]
    assert not result["more"]


def test_plex_health_reports_streams_transcoding_hw_and_latency(configured):
    from astra_core.plex import plex_health

    def respond(request):
        assert request.headers["X-Plex-Token"] == "test-token"
        if request.url.path == "/library/sections":
            return httpx.Response(200, json={"MediaContainer": {"Directory": []}})
        if request.url.path == "/status/sessions":
            return httpx.Response(200, json={"MediaContainer": {"Metadata": [
                {"Player": {"local": True, "relayed": False, "state": "playing"}},
                {"Player": {"local": False, "relayed": False, "state": "playing"},
                 "TranscodeSession": {"videoDecision": "transcode", "audioDecision": "transcode", "transcodeHwFullPipeline": True}},
            ]}})
        if request.url.path == "/:/prefs":
            return httpx.Response(200, json={"MediaContainer": {"Setting": [
                {"id": "HardwareAcceleratedCodecs", "value": "1"},
            ]}})
        return httpx.Response(404)

    result = asyncio.run(plex_health(httpx.MockTransport(respond)))
    assert result["status"] == "operational"
    tel = result["telemetry"]
    assert tel["active_streams"] == 2
    assert tel["direct_play"] == 1
    assert tel["transcoding"] == 1
    assert tel["hw_transcoding"] == 1
    assert tel["local_streams"] == 1
    assert tel["remote_streams"] == 1
    assert tel["hw_acceleration_enabled"] is True
    assert tel["latency_ms"] >= 0
    assert "test-token" not in str(result)
