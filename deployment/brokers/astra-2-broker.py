#!/usr/bin/env python3
"""Audited, root-owned, non-user-writable scoped execution broker for ASTRA-2.

Installed at /usr/local/sbin/astra-2-broker (0755 root:root).
Allows only strictly allowlisted service lifecycle, logs, and read-only hardware diagnostics.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys

ALLOWED_SYSTEM_UNITS = {
    "ollama.service",
    "nvidia-persistenced.service",
    "astra-2-watchdog.timer",
    "astra-2-watchdog.service",
}

ALLOWED_USER_UNITS = {
    "astra-nexus-tunnel.service",
}

SECRET_LINE_RE = re.compile(r"(?i)(bearer\s+[A-Za-z0-9._~+/-]{8,}|(?:api[_-]?key|password|token|secret)\s*[:=]\s*\S+)")


def redact(text: str) -> str:
    return SECRET_LINE_RE.sub("[REDACTED]", text or "")


def run_cmd(cmd: list[str], timeout: int = 20) -> tuple[int, str, str]:
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, shell=False)
    return p.returncode, p.stdout, p.stderr


def out_json(payload: dict, code: int = 0) -> None:
    print(json.dumps(payload))
    sys.exit(code)


def handle_service(action: str, unit: str) -> None:
    if action not in {"start", "stop", "restart", "status", "logs"}:
        out_json({"ok": False, "error": f"Disallowed action: {action}"}, 2)
    is_user = unit in ALLOWED_USER_UNITS
    if not is_user and unit not in ALLOWED_SYSTEM_UNITS:
        out_json({"ok": False, "error": f"Unit not allowlisted on ASTRA-2: {unit}"}, 2)
    if is_user:
        base = ["/usr/sbin/runuser", "-u", "astra-2", "--", "/usr/bin/env", "XDG_RUNTIME_DIR=/run/user/1000", "/usr/bin/systemctl", "--user"]
    else:
        base = ["/usr/bin/systemctl"]
    if action == "status":
        rc, st, _ = run_cmd(base + ["is-active", unit], 10)
        out_json({"ok": True, "host": "ASTRA-2", "unit": unit, "active": st.strip()})
    if action == "logs":
        cmd = (["/usr/sbin/runuser", "-u", "astra-2", "--", "/usr/bin/journalctl", "--user", "-u", unit, "-n", "60", "--no-pager"]
               if is_user else ["/usr/bin/journalctl", "-u", unit, "-n", "60", "--no-pager"])
        rc, st, err = run_cmd(cmd, 10)
        out_json({"ok": rc == 0, "host": "ASTRA-2", "unit": unit, "logs": redact(st or err)})
    rc, st, err = run_cmd(base + [action, unit], 25)
    _, post, _ = run_cmd(base + ["is-active", unit], 10)
    out_json({"ok": rc == 0, "host": "ASTRA-2", "unit": unit, "action": action, "post_state": post.strip(), "output": redact((st or err).strip()[:400])}, 0 if rc == 0 else 1)


def handle_smart() -> None:
    dk = shutil.disk_usage("/")
    gpu = []
    if shutil.which("nvidia-smi"):
        rc, out, _ = run_cmd(["/usr/bin/nvidia-smi", "--query-gpu=name,temperature.gpu,utilization.gpu,memory.used,memory.total", "--format=csv,noheader,nounits"], 8)
        if rc == 0:
            for line in out.strip().splitlines():
                parts = [p.strip() for p in line.split(",")]
                if len(parts) == 5:
                    gpu.append({"name": parts[0], "temp_c": int(parts[1]), "util_pct": int(parts[2]), "vram_used_mb": int(parts[3]), "vram_total_mb": int(parts[4])})
    out_json({
        "ok": True,
        "host": "ASTRA-2",
        "gpus": gpu,
        "volumes": [{"mount": "/", "total_gb": round(dk.total / (1024**3), 1), "used_gb": round(dk.used / (1024**3), 1), "free_gb": round(dk.free / (1024**3), 1), "pct": round(100 * dk.used / dk.total, 1)}],
    })


def main() -> None:
    argv = sys.argv[1:]
    if not argv:
        out_json({"ok": False, "error": "Missing command"}, 2)
    cmd = argv[0]
    if cmd == "ping":
        out_json({"ok": True, "host": "ASTRA-2", "broker": "astra-2-broker", "version": 1})
    elif cmd == "service" and len(argv) == 3:
        handle_service(argv[1], argv[2])
    elif cmd == "smart-status":
        handle_smart()
    else:
        out_json({"ok": False, "error": "Unsupported operation"}, 2)


if __name__ == "__main__":
    main()
