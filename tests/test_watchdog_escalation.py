import importlib.util
import json
from pathlib import Path
import sqlite3

spec = importlib.util.spec_from_file_location("escalation", Path(__file__).resolve().parents[1] /
                                             "deployment/recovery/watchdogs/escalation.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_native_grace_and_unresolved_record(tmp_path):
    with sqlite3.connect(tmp_path / "history.sqlite3") as db:
        db.execute("CREATE TABLE watchdog_state(host,service,state,failures,incident,maintenance)")
        db.executemany("INSERT INTO watchdog_state VALUES(?,?,?,?,?,?)",
                       [("astra-2","nexus-tunnel","degraded",3,1,0),
                        ("astra-2","core-link","operational",0,0,0)])
        def result():
            return json.loads(db.execute("SELECT evidence FROM recovery_incidents").fetchone()[0])
        module.update(db, "astra-2", 100, {"nexus"})
        assert result()["result"] == "native-grace-period" and result()["authorized"]
        module.update(db, "astra-2", 341, set())
        assert result()["result"] == "native-owner-attention" and not result()["authorized"]
        db.execute("UPDATE watchdog_state SET maintenance=1 WHERE service='nexus-tunnel'")
        module.update(db, "astra-2", 342)
        assert result()["closed_reason"] == "maintenance"


def test_dependency_and_unknown_procedures_are_never_corrected():
    procedures = {row["id"]: row for row in json.loads(module.PROCEDURES.read_text())}
    assert module.decision("astra-2", "nexus-tunnel", {}, procedures, {"nexus"}, False)["result"] == "dependency-unavailable"
    assert module.decision("core", "radarr", {}, procedures, {"radarr"}, False)["result"] == "diagnostic-only"
    assert module.decision("core", "unregistered", {}, procedures, set(), False)["result"] == "unmatched"
    blocked = module.decision("core", "qbittorrent", {"gluetun": "offline"}, procedures, {"qbittorrent"}, False)
    assert blocked["result"] == "dependency-unavailable" and blocked["blocked_by"] == ["gluetun"]
    arr_blocked = module.decision("core", "sonarr", {"prowlarr": "degraded"}, procedures, set(), False)
    assert arr_blocked["result"] == "dependency-unavailable" and arr_blocked["blocked_by"] == ["prowlarr"]
