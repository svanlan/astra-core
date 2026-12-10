from contextlib import asynccontextmanager
from types import SimpleNamespace

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from astra_core.home.cameras import install_camera_routes, safe_playlist


def test_camera_snapshots_and_private_hls_relay(monkeypatch):
    from astra_core.home import cameras as routes
    clock = [100.0]
    monkeypatch.setattr(routes, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    token = "a" * 64

    def respond(request):
        if request.url.path == "/api/camera_proxy/camera.tapo":
            return httpx.Response(200, content=b"snapshot", headers={"Content-Type": "image/jpeg"})
        assert request.url.path == f"/api/hls/{token}/master_playlist.m3u8"
        return httpx.Response(200, content=b"#EXTM3U\nplaylist.m3u8\n")

    class Home:
        http = httpx.AsyncClient(base_url="http://ha.example", transport=httpx.MockTransport(respond))

        async def states(self):
            return [
                {"entity_id": "camera.tapo", "state": "idle", "attributes": {"supported_features": 2}},
                {"entity_id": "camera.other", "state": "idle", "attributes": {"supported_features": 2}},
            ]

        @asynccontextmanager
        async def socket(self):
            async def send(message):
                assert '"camera/stream"' in message
            yield SimpleNamespace(send=send)

        async def receive(self, _):
            return {"id": 1, "success": True, "result": {"url": f"/api/hls/{token}/master_playlist.m3u8"}}

    async def registry():
        pass

    async def identity(request):
        assert request.headers["Authorization"] == "Bearer fixture-core"
        return "tablet"

    lighting = SimpleNamespace(client=Home(), registry=registry, config=SimpleNamespace(enabled=True),
                               devices={}, entities={"camera.tapo": {"platform": "tplink"}})
    app = FastAPI()
    install_camera_routes(app, lighting, identity)
    with TestClient(app, headers={"Authorization": "Bearer fixture-core"}) as client:
        cameras = client.get("/v1/cameras").json()["cameras"]
        assert [row["id"] for row in cameras] == ["camera.tapo"]
        assert client.get("/v1/cameras/snapshot/camera.tapo").content == b"snapshot"
        result = client.post("/v1/cameras/play/camera.tapo")
        assert result.status_code == 200 and token not in result.text
        assert client.get(result.json()["path"]).text == "#EXTM3U\nplaylist.m3u8\n"
        assert client.get(result.json()["path"].replace("master_playlist.m3u8", "unrelated")).status_code == 404
        replacement = client.post("/v1/cameras/play/camera.tapo").json()["path"]
        assert client.get(result.json()["path"]).status_code == 200
        clock[0] += 21
        assert client.get(result.json()["path"]).status_code == 404
        assert client.get(replacement).status_code == 200
        assert client.post("/v1/cameras/play/camera.other").status_code == 404
    assert not safe_playlist(b'#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI="https://external.example/key"\n')

    assert safe_playlist(b'#EXTM3U\n#EXT-X-MAP:URI="init.mp4"\n#EXTINF:3.0,\n./segment/10.m4s\n')


def test_tapo_relay_remuxes_h264_and_encodes_alaw_to_aac(tmp_path):
    import av
    from fractions import Fraction

    from astra_core.home.tapo_relay import mux_camera

    source = tmp_path / "camera.mov"
    with av.open(str(source), "w") as fixture:
        video = fixture.add_stream("libx264", rate=10, options={"preset": "ultrafast", "tune": "zerolatency"})
        video.width, video.height, video.pix_fmt = 64, 64, "yuv420p"
        video.codec_context.gop_size = 10
        audio = fixture.add_stream("pcm_alaw", rate=8000)
        audio.layout = "mono"
        for index in range(35):
            frame = av.VideoFrame(64, 64, "yuv420p")
            for plane in frame.planes:
                plane.update(bytes(plane.buffer_size))
            frame.pts = index
            for packet in video.encode(frame):
                fixture.mux(packet)
            sample = av.AudioFrame(format="s16", layout="mono", samples=800)
            sample.planes[0].update(bytes(sample.planes[0].buffer_size))
            sample.sample_rate = 8000
            sample.time_base = Fraction(1, 8000)
            sample.pts = index * 800
            for packet in audio.encode(sample):
                fixture.mux(packet)
        for stream in (video, audio):
            for packet in stream.encode(None):
                fixture.mux(packet)

    mux_camera(str(source), tmp_path, lambda: True)
    playlist = tmp_path / "playlist.m3u8"
    assert "#EXTINF:" in playlist.read_text()
    with av.open(str(playlist)) as result:
        assert [stream.codec_context.name for stream in result.streams.video] == ["h264"]
        assert [stream.codec_context.name for stream in result.streams.audio] == ["aac"]
        assert next(result.decode(audio=0)).samples > 0


def test_saved_camera_survives_disabled_ha_entity_and_only_matching_sound_triggers(monkeypatch):
    import asyncio
    from astra_core.home import cameras

    entity = cameras.BEDROOM
    sensor = cameras.SOUND_TRIGGERS[entity]
    monkeypatch.setattr(cameras, "load_sources", lambda: {
        entity: {"address": "192.168.68.77", "username": "fixture", "password": "private"}})

    async def states():
        return []

    async def registry():
        pass

    async def identity(request):
        return "tablet"

    relay = object.__new__(cameras.TapoRelay)

    async def start_relay(relays, selected):
        assert selected == entity
        return relay

    monkeypatch.setattr(cameras, "start_relay", start_relay)
    lighting = SimpleNamespace(client=SimpleNamespace(states=states), registry=registry,
                               config=SimpleNamespace(enabled=True), devices={},
                               entities={entity: {"disabled_by": "user"}})
    app = FastAPI()
    cameras.install_camera_routes(app, lighting, identity)

    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            listing = (await client.get("/v1/cameras")).json()["cameras"]
            assert listing[0]["id"] == entity and listing[0]["sound"] and listing[0]["stream"]
            result = await client.post("/v1/cameras/play/" + entity)
            assert result.status_code == 200 and "private" not in result.text
            path = "/v1/cameras/listen/" + entity
            assert (await client.get("/v1/cameras/listen/camera.other")).status_code == 404

            def emit(selected, old, detection):
                lighting.camera_activity({"entity_id": selected, "old_state": {"state": old},
                                          "new_state": {"state": "on", "last_changed": detection}})

            emit(sensor, "off", "before-arming")
            listener = asyncio.create_task(client.get(path))
            await asyncio.sleep(0)
            emit(sensor, "off", "before-arming")
            emit("binary_sensor.other", "off", "other-camera")
            emit(sensor, "unknown", "reconnect")
            await asyncio.sleep(0)
            assert not listener.done()
            emit(sensor, "off", "new-sound")
            assert (await asyncio.wait_for(listener, 1)).json() == {"activity": True}

    asyncio.run(run())


def test_local_hls_start_uses_latest_complete_segment_without_renumbering():
    from astra_core.home.cameras import latest_segment_playlist

    prefix = b"#EXTM3U\n#EXT-X-TARGETDURATION:5\n"
    manifest = (prefix + b"#EXT-X-MEDIA-SEQUENCE:288\n#EXT-X-INDEPENDENT-SEGMENTS\n"
                b"#EXTINF:2.0,\nsegment-288.ts\n#EXTINF:5.2,\nsegment-289.ts\n")
    result = (prefix + b"#EXT-X-MEDIA-SEQUENCE:289\n#EXT-X-INDEPENDENT-SEGMENTS\n"
              b"#EXTINF:5.2,\nsegment-289.ts\n")
    assert latest_segment_playlist(manifest) == result
    assert latest_segment_playlist(result) == result


def test_normalize_video_packet_repairs_missing_and_non_monotonic_timestamps():
    from astra_core.home.tapo_relay import normalize_video_packet

    state = {"first_dts": None, "last_dts": None}
    pre_key = SimpleNamespace(size=100, is_keyframe=False, pts=896400, dts=896400)
    assert not normalize_video_packet(pre_key, state, 3600)

    key = SimpleNamespace(size=1000, is_keyframe=True, pts=900000, dts=900000)
    assert normalize_video_packet(key, state, 3600)
    assert (key.dts, key.pts) == (0, 0)

    missing_ts = SimpleNamespace(size=400, is_keyframe=False, pts=None, dts=None)
    assert normalize_video_packet(missing_ts, state, 3600)
    assert (missing_ts.dts, missing_ts.pts) == (3600, 3600)

    dup_dts = SimpleNamespace(size=420, is_keyframe=False, pts=903600, dts=903600)
    assert normalize_video_packet(dup_dts, state, 3600)
    assert (dup_dts.dts, dup_dts.pts) == (7200, 7200)

    next_normal = SimpleNamespace(size=410, is_keyframe=False, pts=907200, dts=907200)
    assert normalize_video_packet(next_normal, state, 3600)
    assert (next_normal.dts, next_normal.pts) == (10800, 10800)

    flush = SimpleNamespace(size=0, is_keyframe=False, pts=None, dts=None)
    assert not normalize_video_packet(flush, state, 3600)


def test_inventory_reports_observed_camera_and_sound_health(monkeypatch):
    from astra_core.home import cameras
    from astra_core.home.client import HomeError

    clock = [100.0]
    monkeypatch.setattr(cameras, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    entity = cameras.BEDROOM
    sensor = cameras.SOUND_TRIGGERS[entity]
    monkeypatch.setattr(cameras, "load_sources", lambda: {
        entity: {"address": "192.168.68.77", "username": "fixture", "password": "private"}})
    sensor_state = ["off"]

    async def states():
        if sensor_state[0] is None:
            raise HomeError("ha_offline", "Offline", 503)
        return [{"entity_id": sensor, "state": sensor_state[0]}]

    async def registry():
        pass

    async def identity(request):
        return "tablet"

    relay = object.__new__(cameras.TapoRelay)

    async def start_relay(relays, selected):
        relays[selected] = relay
        return relay

    monkeypatch.setattr(cameras, "start_relay", start_relay)
    lighting = SimpleNamespace(client=SimpleNamespace(states=states), registry=registry,
                               config=SimpleNamespace(enabled=True), live=True, devices={}, entities={})
    app = FastAPI()
    cameras.install_camera_routes(app, lighting, identity)
    with TestClient(app) as client:
        def row():
            return client.get("/v1/cameras").json()["cameras"][0]

        initial = row()
        assert initial["health"]["configured"] and initial["online"] and initial["stream"]
        assert initial["health"]["reachability"]["status"] == initial["health"]["video"]["status"] == "unknown"
        assert initial["health"]["sound"]["status"] == "available"
        assert client.post("/v1/cameras/play/" + entity).status_code == 200
        relay.reachability = "reachable", 100
        relay.video = "operational", 100
        assert row()["health"]["reachability"]["status"] == "reachable"
        assert row()["health"]["video"]["status"] == "operational"
        lighting.live = False
        assert row()["health"]["sound"]["status"] == "unavailable"
        lighting.live = True
        sensor_state[0] = "unavailable"
        relay.reachability = relay.video = "unavailable", 100
        failed = row()
        assert not failed["online"] and failed["stream"] and failed["sound"]
        assert [failed["health"][key]["status"] for key in ("reachability", "video", "sound")] == ["unavailable"] * 3
        assert client.post("/v1/cameras/play/" + entity).status_code == 200
        clock[0] += 31
        sensor_state[0] = None
        old = row()
        assert old["online"] and old["sound"]
        assert [old["health"][key]["status"] for key in ("reachability", "video", "sound")] == ["stale"] * 3


def test_core_capacity_and_graceful_camera_listener_shutdown():
    import asyncio
    import socket
    from contextlib import AsyncExitStack
    import uvicorn
    from fastapi.responses import StreamingResponse
    from astra_core.__main__ import CONCURRENCY_LIMIT, CoreServer
    from astra_core.home.cameras import BEDROOM

    async def scenario():
        app = FastAPI()
        listening = asyncio.Event()
        calls = 0
        release = asyncio.Event()

        async def identity(request):
            nonlocal calls
            calls += 1
            if calls == 2:
                listening.set()
            return request.headers["x-astra-terminal"]

        lighting = SimpleNamespace(client=None, config=SimpleNamespace(enabled=True))
        install_camera_routes(app, lighting, identity)

        @app.get("/stream")
        async def stream():
            async def data():
                yield b"ready"
                await release.wait()
            return StreamingResponse(data())

        @app.get("/ready")
        async def ready():
            return {"status": "ok"}

        with socket.socket() as bound:
            bound.bind(("127.0.0.1", 0))
            port = bound.getsockname()[1]
            server = CoreServer(uvicorn.Config(app, limit_concurrency=CONCURRENCY_LIMIT,
                                              log_level="error", timeout_graceful_shutdown=2))
            serving = asyncio.create_task(server.serve(sockets=[bound]))
            polls = []
            try:
                while not server.started:
                    await asyncio.sleep(0.01)
                async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}") as http:
                    async with AsyncExitStack() as streams:
                        for _ in range(17):
                            reply = await streams.enter_async_context(http.stream("GET", "/stream"))
                            assert reply.status_code == 200
                        polls = [asyncio.create_task(http.get("/v1/cameras/listen/" + BEDROOM,
                                                            headers={"x-astra-terminal": str(i)}))
                                 for i in range(2)]
                        await asyncio.wait_for(listening.wait(), 2)
                        response = await asyncio.wait_for(http.get("/ready"), 2)
                        assert response.json() == {"status": "ok"}
                        assert not any(poll.done() for poll in polls)
                        server.should_exit = True
                        for reply in await asyncio.wait_for(asyncio.gather(*polls), 1):
                            assert reply.json() == {"activity": False}
                        release.set()
            finally:
                release.set()
                server.should_exit = True
                await asyncio.gather(*polls, return_exceptions=True)
                await asyncio.wait_for(serving, 4)

    asyncio.run(asyncio.wait_for(scenario(), 12))


def test_buffered_camera_wire_contract(monkeypatch):
    import asyncio
    from astra_core.home import cameras

    now = [100.0]
    monkeypatch.setattr(cameras, "time", SimpleNamespace(monotonic=lambda: now[0]))
    monkeypatch.setattr(cameras, "load_sources", dict)
    sensor = cameras.SOUND_TRIGGERS[cameras.BEDROOM]
    path = "/v1/cameras/listen/" + cameras.BEDROOM

    async def identity(request):
        return request.headers["x-astra-terminal"]

    async def states():
        return []

    async def registry():
        pass

    def setup():
        app = FastAPI()
        lighting = SimpleNamespace(client=SimpleNamespace(states=states), registry=registry,
                                   config=SimpleNamespace(enabled=True), devices={}, entities={})
        cameras.install_camera_routes(app, lighting, identity)
        return app, lighting

    def emit(lighting, timestamp):
        lighting.camera_activity({"entity_id": sensor, "old_state": {"state": "off"},
                                  "new_state": {"state": "on", "last_changed": timestamp}})

    async def scenario():
        app, lighting = setup()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as http:
            async def poll(terminal, arm=None, session="", ack="0"):
                params = {} if arm is None else {"arm": arm, "core_session": session, "ack": ack}
                response = await http.get(path, params=params, headers={"x-astra-terminal": terminal})
                assert response.status_code == 200
                return response.json()

            emit(lighting, "before-arm")
            a, b, c = "a"*32, "b"*32, "c"*32
            first = await poll("atlas", a)
            session = first["core_session"]
            assert first == {"activity": False, "core_session": session, "cursor": "1"}
            assert (await poll("fire", b))["cursor"] == "1"

            active = asyncio.create_task(poll("atlas", a, session))
            legacy = asyncio.create_task(poll("legacy"))
            await asyncio.sleep(0)
            assert not active.done() and not legacy.done()
            emit(lighting, "active")
            assert (await active)["event_id"] == "2"
            assert await legacy == {"activity": True}
            assert (await poll("fire", b, session))["event_id"] == "2"
            assert (await poll("atlas", a, session))["event_id"] == "2"

            emit(lighting, "gap")
            emit(lighting, "active")  # Duplicate arriving after a different event.
            assert (await poll("atlas", a, session, "2"))["event_id"] == "3"
            assert (await poll("fire", b, session, "2"))["event_id"] == "3"
            assert (await poll("atlas", c))["cursor"] == "3"
            # A late request for the old arm cannot move the new arm floor.
            assert (await poll("atlas", a))["cursor"] == "2"
            assert (await poll("atlas", c))["cursor"] == "3"

            now[0] += 31
            pending = asyncio.create_task(poll("atlas", c, session))
            await asyncio.sleep(0)
            assert not pending.done()
            emit(lighting, "fresh")
            assert (await pending)["event_id"] == "4"
            for i in range(65):
                emit(lighting, f"overflow-{i}")
            overflow = await poll("atlas", c, session, "4")
            assert overflow["event_id"] == "6"
            status = (await http.get("/v1/cameras", headers={"x-astra-terminal": "atlas"})).json()
            assert status["event_delivery"] == {"received": 70, "delivered": 3, "buffered_retrieved": 4,
                                                "duplicates_suppressed": 1, "expired": 3, "overflows": 2}
            app.state.close_camera_listeners()

        restarted, new_lighting = setup()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=restarted), base_url="http://test") as http:
            emit(new_lighting, "new-core-before-handshake")
            reset = await poll("atlas", c, session, "6")
            assert reset["core_session"] != session and reset["cursor"] == "1" and not reset["activity"]
            emit(new_lighting, "new-core-after-handshake")
            assert (await poll("atlas", c, reset["core_session"], "1"))["event_id"] == "2"
            restarted.state.close_camera_listeners()

    asyncio.run(asyncio.wait_for(scenario(), 3))
