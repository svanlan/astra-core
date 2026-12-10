"""Evaluate persistent health evidence without competing with native recovery owners."""
import json
from pathlib import Path

PROCEDURES = Path(__file__).resolve().parent.parent / "procedures.json"
LOCAL_NATIVE = {
    ("astra-2", "nexus-tunnel"): ("nexus", "core-link", "systemd tunnel"),
    ("core", "music-assistant"): ("music-assistant", None, "FILES watchdog"),
    ("core", "prowlarr"): ("prowlarr", None, "FILES watchdog"),
    ("core", "flaresolverr"): ("flaresolverr", None, "FILES watchdog"),
    ("core", "qbittorrent"): ("qbittorrent", "gluetun", "FILES watchdog"),
}
DEPENDENCIES = {
    "qbittorrent": ("gluetun",),
    "prowlarr": ("flaresolverr", "adguard-dns"),
    "sonarr": ("prowlarr", "qbittorrent", "adguard-dns"),
    "radarr": ("prowlarr", "qbittorrent", "adguard-dns"),
}
MAPPING = {
    "core-service": "core", "core-readiness": "core", "core-database": "core",
    "ollama": "ollama", "astra-2-ollama": "inference", "gpu-route": "fallback",
    "encrypted-backup": "backup", "ATLAS": "tablets", "SOVEREIGN": "tablets",
}
GRACE = 240


def blocked_dependencies(host, service, states):
    if host != "core":
        return []
    return [dep for dep in DEPENDENCIES.get(service, ()) if dep in states and states.get(dep) != "operational"]


def decision(host, service, states, catalog, approvals, native_waiting):
    procedure, dependency, owner = LOCAL_NATIVE.get((host, service), (MAPPING.get(service, service), None, None))
    item = catalog.get(procedure)
    eligible = bool(item and item["auto"] and item["last_verified"])
    authorized = eligible and procedure in approvals
    blocked = blocked_dependencies(host, service, states)
    if native_waiting:
        result = "native-grace-period"
    elif dependency and (host != "core" or dependency in states) and states.get(dependency) != "operational":
        result = "dependency-unavailable"
    elif blocked:
        result = "dependency-unavailable"
    elif owner:
        result = "native-owner-attention"
    elif not item or not item["action"]:
        result = "diagnostic-only" if item else "unmatched"
    elif not eligible or not authorized:
        result = "automation-not-authorized"
    else:
        # The registered corrective operations already have local owners.
        # Leave new or unknown actions disabled until their execution gate is deployed.
        result = "no-executor-authorized"
    output = {"procedure": procedure if item else None, "eligible": eligible, "authorized": authorized,
              "owner": owner, "result": result, "intervention": result != "native-grace-period"}
    if blocked:
        output["blocked_by"] = blocked
    return output


def update(db, host, now, approvals=(), catalog=None):
    if catalog is None:
        catalog = {item["id"]: item for item in json.loads(PROCEDURES.read_text())}
    db.execute("""CREATE TABLE IF NOT EXISTS recovery_incidents(
      id INTEGER PRIMARY KEY, host TEXT NOT NULL, service TEXT NOT NULL,
      opened REAL NOT NULL, updated REAL NOT NULL, closed REAL, evidence TEXT NOT NULL)""")
    db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS recovery_incident_open
      ON recovery_incidents(host,service) WHERE closed IS NULL""")
    db.execute("""CREATE TABLE IF NOT EXISTS recovery_automation_policy(
      host TEXT PRIMARY KEY, approved TEXT NOT NULL)""")
    db.execute("INSERT OR REPLACE INTO recovery_automation_policy VALUES(?,?)",
               (host, json.dumps(sorted(approvals))))
    rows = db.execute("SELECT service,state,failures,incident,maintenance FROM watchdog_state WHERE host=?", (host,)).fetchall()
    states = {row[0]: row[1] for row in rows}
    for service, state, failures, incident, maintenance in rows:
        previous = db.execute("""SELECT id,opened,evidence FROM recovery_incidents
                              WHERE host=? AND service=? AND closed IS NULL""", (host, service)).fetchone()
        if maintenance or not incident:
            if previous:
                reason = "maintenance" if maintenance else "healthy" if state == "operational" else "no-confirmed-failure"
                evidence = {**json.loads(previous[2]), "closed_reason": reason, "state": state}
                db.execute("UPDATE recovery_incidents SET updated=?,closed=?,evidence=? WHERE id=?",
                           (now, now, json.dumps(evidence), previous[0]))
            continue
        opened = previous[1] if previous else now
        result = decision(host, service, states, catalog, approvals,
                          (host, service) in LOCAL_NATIVE and now - opened < GRACE)
        evidence = json.dumps({**result, "state": state, "consecutive_failures": failures}, sort_keys=True)
        if previous:
            db.execute("UPDATE recovery_incidents SET updated=?,evidence=? WHERE id=?", (now, evidence, previous[0]))
        else:
            db.execute("INSERT INTO recovery_incidents(host,service,opened,updated,evidence) VALUES(?,?,?,?,?)",
                       (host, service, now, now, evidence))
    db.execute("DELETE FROM recovery_incidents WHERE closed<?", (now - 90 * 86400,))
