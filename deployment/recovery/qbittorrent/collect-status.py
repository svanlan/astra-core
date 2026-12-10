"""Read one sanitized FILES report for Core. This observer never starts services."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

result = subprocess.run(
    ["runuser", "-u", "dadmin", "--", "ssh", "-i", "/home/dadmin/.ssh/astra_backup_ed25519",
     "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=5",
     "dadmin@192.168.68.83", "/bin/cat /usr/local/etc/astra-qbit-recovery/status.json || exit $?; printf '\n' && "
     "( /bin/cat /volume1/docker/astra-mobile-m2/telemetry/status.json 2>/dev/null || true ); printf '\n'; "
     "( /bin/cat /volume1/docker/astra-mobile-m3/telemetry/dispatcher.json 2>/dev/null || true )"],
    timeout=10, capture_output=True, check=True,
)
if len(result.stdout) > 12288:
    raise SystemExit("Invalid FILES status report.")
parts = result.stdout.splitlines()
head, *telemetry = (part for part in parts if part.strip())
mobile = next((part for part in telemetry if b'"data_state"' in part), b"")
dispatcher = next((part for part in telemetry if b'"last_heartbeat_at"' in part), b"")
data = json.loads(head)
if not isinstance(data, dict) or type(data.get("checked")) is not int or not isinstance(data.get("status"), str):
    raise SystemExit("Invalid FILES status report.")
allowed = {"gluetun", "qbittorrent", "sonarr", "radarr", "prowlarr", "flaresolverr", "adguardhome", "music-assistant"}
containers = data.get("containers", {})
clean = {}
if isinstance(containers, dict):
    for key in allowed & containers.keys():
        row = containers[key]
        if isinstance(row, dict) and type(row.get("running")) is bool:
            health = row.get("health")
            clean[key] = {"running": row["running"],
                          "health": health if health in ("healthy", "unhealthy", "starting") else None}
host_allowed = ("mem_total_mb", "mem_available_mb", "mem_used_pct", "swap_total_mb", "swap_used_mb",
                "swap_used_pct", "swap_in_per_sec", "swap_out_per_sec", "memory_pressure_score",
                "load_1m", "load_5m", "cpu_pct", "iowait_pct", "disk_await_ms", "disk_util_pct",
                "volume1_used_pct", "volume1_free_gb", "volume2_used_pct", "volume2_free_gb")
raw_host = data.get("host")
clean_host = {k: float(raw_host[k]) for k in host_allowed
              if isinstance(raw_host, dict) and k in raw_host and type(raw_host[k]) in (int, float)}
report = {}
recovery = data.get("recovery")
for key in ("flaresolverr", "music-assistant", "prowlarr"):
    attempt = recovery.get(key) if isinstance(recovery, dict) else None
    if (isinstance(attempt, dict) and type(attempt.get("checked")) is int and type(attempt.get("attempts")) is int
            and 1 <= attempt["attempts"] <= 2 and attempt.get("reason") == "local-readiness-failure"
            and attempt.get("action") == "restart-existing-container"
            and attempt.get("outcome") in ("started", "recovered", "operation-failed", "verification-failed")
            and attempt.get("remaining_failure") in (None, "local-readiness-failure", "unknown", "dependency-unavailable")):
        report[key] = {name: attempt.get(name) for name in (
            "checked", "attempts", "reason", "action", "outcome", "remaining_failure")}
with tempfile.NamedTemporaryFile(dir="/run", mode="w", delete=False) as stream:
    stage = Path(stream.name)
    json.dump({"checked": data["checked"], "status": data["status"], "containers": clean, "host": clean_host, "recovery": report}, stream)
try:
    stage.chmod(0o644)
    os.replace(stage, "/run/astra-qbit-status.json")
finally:
    stage.unlink(missing_ok=True)

try:
    heartbeat = json.loads(mobile)
    if (heartbeat.get("status") != "ok" or type(heartbeat.get("checked")) is not int
            or heartbeat.get("core") not in {"online", "offline", "unknown"}
            or heartbeat.get("data_state") not in {"current", "stale", "disconnected"}):
        raise ValueError()
except (ValueError, AttributeError):
    heartbeat = None
if heartbeat is not None:
    with tempfile.NamedTemporaryFile(dir="/run", mode="w", delete=False) as stream:
        mobile_stage = Path(stream.name)
        json.dump({key: heartbeat[key] for key in ("checked", "core", "data_state")}, stream)
    try:
        mobile_stage.chmod(0o644)
        os.replace(mobile_stage, "/run/astra-mobile-status.json")
    finally:
        mobile_stage.unlink(missing_ok=True)

# Independent dispatcher health, with numeric metrics only.
try:
    push = json.loads(dispatcher)
    if push["status"] not in ("ok", "degraded", "action_required") or type(push["last_heartbeat_at"]) is not int:
        raise ValueError()
except (ValueError, TypeError, KeyError):
    push = None
if push is not None:
    allowed_metrics = ("last_heartbeat_at", "queue_depth", "oldest_queued_age_sec", "delivery_failures_1h",
                       "last_delivery_error_at", "last_successful_delivery_at", "deduplicated_count",
                       "vapid_errors", "active_subscriptions_count", "expired_subscriptions_count", "worker_failures")
    sanitized = {"status": push["status"], **{key: push[key] for key in allowed_metrics
                                             if key in push and (type(push[key]) is int or push[key] is None)}}
    with tempfile.NamedTemporaryFile(dir="/run", mode="w", delete=False) as stream:
        push_stage = Path(stream.name)
        json.dump(sanitized, stream)
    try:
        push_stage.chmod(0o644)
        os.replace(push_stage, "/run/astra-mobile-dispatcher-status.json")
    finally:
        push_stage.unlink(missing_ok=True)
