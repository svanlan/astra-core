import asyncio
from types import SimpleNamespace

from astra_core.aegis import Authority, HomeDiscovery, Recovery, Target
from astra_core.vault import home_assistant_token


def test_recovery_verifies_dependencies_and_limits_attempts():
    class Service:
        def __init__(self, running=False, connectable=True):
            self.running = running
            self.connectable = connectable
            self.starts = 0

        async def status(self):
            return "running" if self.running else "stopped"

        async def start(self):
            self.starts += 1
            self.running = True

        async def verify(self):
            return self.running and self.connectable

    async def run():
        clock = [20.0]
        nas = Service(running=True)
        broker = Service()
        bridge = Service(connectable=False)
        policy = Recovery({
            "nas": Target(nas),
            "broker": Target(broker, Authority.AUTO_RECOVER, ("nas",)),
            "bridge": Target(bridge, Authority.AUTO_RECOVER, ("broker",)),
            "storage": Target(Service(), Authority.APPROVAL_REQUIRED),
        }, enabled=True, clock=lambda: clock[0])
        async def start(target):
            return await policy.recover(target, "start", actor="simulation")
        assert await start("bridge") == "dependency unavailable"
        assert await start("storage") == "approval required"
        assert await policy.recover("broker", "delete", actor="simulation") == "denied"
        assert await start("broker") == "verified"
        assert await start("bridge") == "verification failed"
        assert await start("bridge") == "cooldown"
        assert broker.starts == bridge.starts == 1
        assert policy.audit[0]["result"] == "cooldown"
        clock[0] += 121
        policy.enabled = False
        assert await start("bridge") == "denied"

    asyncio.run(run())


def test_inventory_does_not_classify_off_as_failure():
    async def registry():
        pass
    async def states():
        return [{"entity_id":"switch.a","state":"off","attributes":{"value":"private-data"}},
                {"entity_id":"sensor.b","state":"unavailable"},
                {"entity_id":"sensor.inactive","state":"unavailable"},
                {"entity_id":"media_player.living_room","state":"unknown"}]
    source = SimpleNamespace(
        config=SimpleNamespace(enabled=True), registry=registry, client=SimpleNamespace(states=states), devices={"d": {}},
        entities={"switch.a": {"platform": "mqtt"}, "sensor.inactive": {"disabled_by": "user"}},
        areas={"room": {"name": "Room"}},

    )
    result = asyncio.run(HomeDiscovery(source).snapshot())
    assert result["status"] == "connected"
    assert result["unavailable"] == ["sensor.b"]
    assert result["disabled_count"] == 1
    assert result["domains"] == {"switch": 1, "sensor": 1, "media_player": 1}
    assert "private-data" not in str(result)


def test_vault_only_reads_enrolled_ha_credential(tmp_path, monkeypatch):
    monkeypatch.setenv("CREDENTIALS_DIRECTORY", str(tmp_path))
    (tmp_path / "unrelated").write_text("not-authorized")
    assert home_assistant_token() is None
    (tmp_path / "aegis-home-assistant").write_text("fixture-token\n")
    assert home_assistant_token() == "fixture-token"


def test_home_inventory_reuses_state_events_and_keeps_room_assignment():
    from types import SimpleNamespace

    async def run():
        async def states():
            return [{"entity_id": "light.desk", "state": "off", "attributes": {
                "friendly_name": "Desk", "entity_picture": "/private?token=fixture"}}]

        async def registry():
            return None

        lighting = SimpleNamespace(config=SimpleNamespace(enabled=True), client=SimpleNamespace(states=states),
                                   registry=registry, entities={"light.desk": {"device_id": "device"}},
                                   devices={"device": {"area_id": "office"}}, areas={"office": {"name": "Office"}},
                                   state_observers=[], live=True, lights=lambda: {"light.desk": True})
        observer = HomeDiscovery(lighting)
        first = (await observer.snapshot())["entity_states"][0]
        assert first["room"] == "Office" and first["state"] == "off" and first["power_control"]
        assert first["attributes"] == {}
        lighting.state_observers[0]({"entity_id": "light.desk", "new_state": {
            "entity_id": "light.desk", "state": "on", "attributes": {"brightness": 128}}})
        changed = (await observer.snapshot())["entity_states"][0]
        assert changed["state"] == "on" and changed["attributes"] == {"brightness": 128}

    asyncio.run(run())
