"""Execute the repaired detector start method against a fake FFmpeg sink."""
import ast
import asyncio
import importlib.util
from pathlib import Path
import shlex
from types import SimpleNamespace

import pytest

PATH = Path(__file__).resolve().parents[1] / "deployment/recovery/sentinel/repair-noise-transport.py"
spec = importlib.util.spec_from_file_location("noise_repair", PATH)
repair = importlib.util.module_from_spec(spec)
spec.loader.exec_module(repair)

ORIGINAL = '''class TapoNoiseBinarySensor:
    async def startNoiseDetection(self):
        LOGGER.debug("startNoiseDetection")
        self._hass.data[DOMAIN][self._config_entry.entry_id]["noiseSensorStarted"] = True
        LOGGER.debug(getStreamSource(self._config_entry, "stream2"))
        await self._noiseSensor.open_sensor(
            input_source=getStreamSource(self._config_entry, "stream2"),
            extra_cmd="-nostats",
        )
'''


@pytest.mark.parametrize("transport,url,expected", [
    ("tcp", "rtsp://fixture:p%24%27ass@192.168.68.107:554/stream2", True),
    ("tcp", "rtsps://fixture:test@192.168.68.107/stream2", True),
    ("udp", "rtsp://fixture:test@192.168.68.107/stream2", False),
    ("tcp", "http://192.168.68.107/custom", False),
])
def test_noise_sensor_honors_tcp_and_preserves_other_sources(transport, url, expected):
    calls, logs = [], []

    async def open_sensor(**kwargs):
        calls.append(kwargs)

    namespace = {"LOGGER": SimpleNamespace(debug=logs.append), "DOMAIN": "tapo_control",
                 "getStreamSource": lambda entry, stream: url}
    source = repair.repaired_source(ORIGINAL)
    exec(compile(ast.parse(source), "repaired-detector", "exec"), namespace)
    sensor = namespace["TapoNoiseBinarySensor"]()
    sensor._config_entry = SimpleNamespace(data={"rtsp_transport": transport}, entry_id="fixture")
    sensor._hass = SimpleNamespace(data={"tapo_control": {"fixture": {}}})
    sensor._noiseSensor = SimpleNamespace(open_sensor=open_sensor)
    asyncio.run(sensor.startNoiseDetection())
    assert calls[0]["extra_cmd"] == "-nostats"
    assert (shlex.split(calls[0]["input_source"]) == ["-rtsp_transport", "tcp", "-i", url]
            if expected else calls[0]["input_source"] == url)
    assert not any(url in line for line in logs)
    assert repair.repaired_source(source) == source


def test_unknown_source_is_rejected_without_mutation():
    with pytest.raises(ValueError):
        repair.repaired_source("class Unexpected: pass")
