#!/usr/bin/env python3
"""Audited, scoped execution broker for FILES (Synology DS923+, 192.168.68.83).

Installed at /usr/local/lib/astra/files-broker.py (0755 root:root).
Enforces strict container allowlists, qBittorrent/Gluetun VPN isolation safeguard,
redacted inspect/logs, and read-only Synology SMART/RAID/DSM diagnostics.
"""

from __future__ import annotations

import glob
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ALLOWED_CONTAINERS = {
    "sonarr",
    "radarr",
    "lidarr",
    "prowlarr",
    "qbittorrent",
    "gluetun",
    "music-assistant",
    "adguardhome",
    "astra-mobile-api",
    "astra-mobile-dispatcher",
    "astra-mobile-web-downloads",
    "astra-mobile-terminal-downloads-api",
    "nexus-broker-test",
}

DOCKER = "/usr/local/bin/docker"
SYNOPKG = "/usr/syno/bin/synopkg"
SMARTCTL = "/usr/bin/smartctl"
SECRET_KEY_RE = re.compile(r"(?i)(pass|secret|token|key|auth|cookie|credential|pwd|wireguard|openvpn)")
SECRET_LINE_RE = re.compile(r"(?i)(bearer\s+[A-Za-z0-9._~+/-]{8,}|(?:api[_-]?key|password|token|secret)\s*[:=]\s*\S+)")


def redact(text: str) -> str:
    return SECRET_LINE_RE.sub("[REDACTED]", text or "")


def run_cmd(cmd: list[str], timeout: int = 25) -> tuple[int, str, str]:
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, shell=False)
    return p.returncode, p.stdout, p.stderr


def out_json(payload: dict, code: int = 0) -> None:
    print(json.dumps(payload))
    sys.exit(code)


def _docker_cmd(args: list[str], timeout: int = 25) -> tuple[int, str, str]:
    # Use direct docker if permitted, otherwise sudo -n /usr/local/bin/docker
    rc, st, err = run_cmd([DOCKER, *args], timeout)
    if rc != 0 and "permission denied" in (err or "").lower():
        rc, st, err = run_cmd(["sudo", "-n", DOCKER, *args], timeout)
    return rc, st, err


def handle_docker(action: str, container: str) -> None:
    if action not in {"start", "stop", "restart", "inspect", "logs", "status", "image-info", "compose-update", "compose-rollback"}:
        out_json({"ok": False, "error": f"Disallowed docker action: {action}"}, 2)
    if container not in ALLOWED_CONTAINERS:
        out_json({"ok": False, "error": f"Container not allowlisted on FILES: {container}"}, 2)

    # CRITICAL SAFEGUARD: Never start, restart, or update qBittorrent unless Gluetun VPN container is running & healthy!
    if container == "qbittorrent" and action in {"start", "restart", "compose-update", "compose-rollback"}:
        rc_g, st_g, _ = _docker_cmd(["inspect", "-f", "{{.State.Status}}|{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}", "gluetun"], 10)
        parts = st_g.strip().split("|")
        if rc_g != 0 or parts[0] != "running" or (len(parts) > 1 and parts[1] not in {"healthy", "none"}):
            out_json({
                "ok": False,
                "host": "FILES",
                "container": container,
                "error": f"VPN Safeguard Blocked: Gluetun is '{st_g.strip() or 'unavailable'}'. Recover Gluetun before starting qBittorrent.",
            }, 1)

    if action == "image-info":
        rc, st, err = _docker_cmd(["inspect", container], 12)
        if rc != 0:
            out_json({"ok": False, "error": redact(err.strip()[:300])}, 1)
        data = json.loads(st)[0]
        cfg = data.get("Config") or {}
        labels = cfg.get("Labels") or {}
        rc_img, img_st, _ = _docker_cmd(["image", "inspect", data.get("Image", ""), "-f", "{{json .RepoDigests}}"], 10)
        try:
            repo_digests = json.loads(img_st.strip()) if rc_img == 0 and img_st.strip() else []
        except Exception:
            repo_digests = []
        compose_files = labels.get("com.docker.compose.project.config_files", "")
        compose_file = compose_files.split(",")[0].strip()
        compose_avail = bool(compose_file and Path(compose_file).is_file())
        rb_avail = _docker_cmd(["image", "inspect", f"nexus-rollback/{container}:prev"], 6)[0] == 0
        out_json({
            "ok": True,
            "host": "FILES",
            "container": container,
            "image": cfg.get("Image") or "",
            "image_id": data.get("Image") or "",
            "repo_digest": (repo_digests or [""])[0],
            "repo_digests": repo_digests or [],
            "network_mode": (data.get("HostConfig") or {}).get("NetworkMode") or "",
            "compose_project": labels.get("com.docker.compose.project", ""),
            "compose_service": labels.get("com.docker.compose.service", ""),
            "compose_config_files": compose_files,
            "compose_available": compose_avail,
            "compose_workdir": labels.get("com.docker.compose.project.working_dir", ""),
            "rollback_available": rb_avail,
            "rollback_tag_present": rb_avail,
        })

    if action in {"compose-update", "compose-rollback"}:
        rc, st, err = _docker_cmd(["inspect", container], 12)
        if rc != 0:
            out_json({"ok": False, "error": redact(err.strip()[:300])}, 1)
        data = json.loads(st)[0]
        cfg = data.get("Config") or {}
        labels = cfg.get("Labels") or {}
        image_ref = cfg.get("Image") or ""
        prev_image_id = data.get("Image") or ""
        compose_svc = labels.get("com.docker.compose.service") or container
        compose_file = labels.get("com.docker.compose.project.config_files", "").split(",")[0].strip()
        if not compose_file or not Path(compose_file).is_file():
            out_json({
                "ok": False,
                "host": "FILES",
                "container": container,
                "unsupported_mechanism": True,
                "error": f"Container '{container}' on FILES is not managed by an accessible Docker Compose file. Update via Synology Container Manager to preserve networking, volumes, and VPN isolation.",
            }, 1)
        if action == "compose-update":
            rb_tagged = False
            if prev_image_id:
                rb_tagged = _docker_cmd(["tag", prev_image_id, f"nexus-rollback/{container}:prev"], 15)[0] == 0
            rc_p, out_p, err_p = _docker_cmd(["compose", "-f", compose_file, "pull", compose_svc], 160)
            if rc_p != 0:
                out_json({"ok": False, "host": "FILES", "container": container, "step": "pull", "error": redact((err_p or out_p).strip()[:500])}, 1)
            rc_u, out_u, err_u = _docker_cmd(["compose", "-f", compose_file, "up", "-d", "--no-deps", compose_svc], 90)
            _, post_st, _ = _docker_cmd(["inspect", "-f", "{{.State.Status}}|{{.Image}}", container], 10)
            parts = post_st.strip().split("|")
            out_json({
                "ok": rc_u == 0,
                "host": "FILES",
                "container": container,
                "compose_service": compose_svc,
                "previous_image_id": prev_image_id,
                "new_image_id": parts[1] if len(parts) > 1 else "",
                "post_state": parts[0] if parts else "",
                "rollback_tagged": rb_tagged,
                "image": image_ref,
                "output": redact((out_p + "\n" + out_u + "\n" + err_u).strip()[-1200:]),
            }, 0 if rc_u == 0 else 1)
        else:
            rb_tag = f"nexus-rollback/{container}:prev"
            if _docker_cmd(["image", "inspect", rb_tag], 8)[0] != 0 or not image_ref:
                out_json({"ok": False, "host": "FILES", "container": container, "error": f"No rollback image snapshot found for {container}."}, 1)
            rc_t, _, err_t = _docker_cmd(["tag", rb_tag, image_ref], 10)
            if rc_t != 0:
                out_json({"ok": False, "host": "FILES", "container": container, "error": redact(err_t.strip()[:300])}, 1)
            rc_u, out_u, err_u = _docker_cmd(["compose", "-f", compose_file, "up", "-d", "--no-deps", "--pull", "never", compose_svc], 90)
            _, post_st, _ = _docker_cmd(["inspect", "-f", "{{.State.Status}}|{{.Image}}", container], 10)
            parts = post_st.strip().split("|")
            out_json({
                "ok": rc_u == 0,
                "host": "FILES",
                "container": container,
                "post_state": parts[0] if parts else "",
                "new_image_id": parts[1] if len(parts) > 1 else "",
                "output": redact((out_u + "\n" + err_u).strip()[-800:]),
            }, 0 if rc_u == 0 else 1)

    if action == "inspect":
        rc, st, err = _docker_cmd(["inspect", container], 12)
        if rc != 0:
            out_json({"ok": False, "error": redact(err.strip()[:300])}, 1)
        data = json.loads(st)[0]
        env_raw = (data.get("Config") or {}).get("Env") or []
        env_safe = [
            f"{e.split('=', 1)[0]}=[REDACTED]" if ("=" in e and SECRET_KEY_RE.search(e.split("=", 1)[0])) else e
            for e in env_raw
        ]
        out_json({
            "ok": True,
            "host": "FILES",
            "container": container,
            "image": (data.get("Config") or {}).get("Image"),
            "state": data.get("State"),
            "network_mode": (data.get("HostConfig") or {}).get("NetworkMode"),
            "mounts": [{"type": m.get("Type"), "source": m.get("Source"), "dest": m.get("Destination"), "rw": m.get("RW")} for m in (data.get("Mounts") or [])],
            "networks": list(((data.get("NetworkSettings") or {}).get("Networks") or {}).keys()),
            "env": env_safe[:40],
        })
    if action == "logs":
        rc, st, err = _docker_cmd(["logs", "--tail", "80", container], 12)
        out_json({"ok": rc == 0, "host": "FILES", "container": container, "logs": redact((st + "\n" + err).strip()[-8000:])})
    if action == "status":
        rc, st, err = _docker_cmd(["inspect", "-f", "{{.State.Status}}|{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}", container], 10)
        out_json({"ok": rc == 0, "host": "FILES", "container": container, "status": st.strip(), "error": redact(err.strip())})

    rc, st, err = _docker_cmd([action, container], 30)
    _, post, _ = _docker_cmd(["inspect", "-f", "{{.State.Status}}", container], 10)
    out_json({
        "ok": rc == 0,
        "host": "FILES",
        "container": container,
        "action": action,
        "post_state": post.strip(),
        "output": redact((st or err).strip()[:400]),
    }, 0 if rc == 0 else 1)


def handle_smart() -> None:
    mdstat = ""
    if Path("/proc/mdstat").is_file():
        mdstat = Path("/proc/mdstat").read_text(encoding="utf-8", errors="ignore")
    raid_arrays = []
    lines = mdstat.splitlines()
    for i, ln in enumerate(lines):
        if ln.startswith("md"):
            status_ln = lines[i + 1].strip() if i + 1 < len(lines) else ""
            healthy = "[UU]" in status_ln or "[UUUU]" in status_ln
            raid_arrays.append({"array": ln.split(":")[0].strip(), "summary": ln, "detail": status_ln, "healthy": healthy})

    volumes = []
    for vol in ("/volume1", "/volume2"):
        if Path(vol).is_dir():
            dk = shutil.disk_usage(vol)
            volumes.append({
                "mount": vol,
                "total_gb": round(dk.total / (1024**3), 1),
                "used_gb": round(dk.used / (1024**3), 1),
                "free_gb": round(dk.free / (1024**3), 1),
                "pct": round(100 * dk.used / dk.total, 1),
            })

    drives = []
    for dev in sorted(glob.glob("/dev/sata[0-9]") + glob.glob("/dev/nvme[0-9]n1")):
        entry = {"device": dev, "smart_health": "requires_root_smartctl", "temp_c": None, "model": ""}
        if Path(SMARTCTL).is_file():
            rc, sm, _ = run_cmd(["sudo", "-n", SMARTCTL, "-H", "-A", "-i", dev], 8)
            if rc in (0, 4):
                m_mod = re.search(r"(?:Device Model|Model Number):\s*(.+)", sm)
                if m_mod:
                    entry["model"] = m_mod.group(1).strip()
                if "PASSED" in sm:
                    entry["smart_health"] = "PASSED"
                elif "FAILED" in sm:
                    entry["smart_health"] = "FAILED"
                m_tmp = re.search(r"Temperature_Celsius.*?(\d+)\s*(?:\(|$)", sm) or re.search(r"Temperature:\s*(\d+)\s*C", sm)
                if m_tmp:
                    entry["temp_c"] = int(m_tmp.group(1))
        drives.append(entry)

    packages = []
    if Path(SYNOPKG).is_file():
        rc, pk, _ = run_cmd([SYNOPKG, "list", "--name"], 10)
        if rc == 0:
            for name in sorted(pk.splitlines())[:40]:
                name = name.strip()
                if name:
                    packages.append({"name": name})

    out_json({
        "ok": True,
        "host": "FILES",
        "model": "Synology DS923+",
        "raid_arrays": raid_arrays,
        "volumes": volumes,
        "drives": drives,
        "dsm_packages": packages,
    })


def main() -> None:
    argv = sys.argv[1:]
    if not argv:
        out_json({"ok": False, "error": "Missing command"}, 2)
    cmd = argv[0]
    if cmd == "ping":
        out_json({"ok": True, "host": "FILES", "broker": "files-broker", "version": 1})
    elif cmd == "docker" and len(argv) == 3:
        handle_docker(argv[1], argv[2])
    elif cmd == "smart-status":
        handle_smart()
    else:
        out_json({"ok": False, "error": "Unsupported operation"}, 2)


if __name__ == "__main__":
    main()
