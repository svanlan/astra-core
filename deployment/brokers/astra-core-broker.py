#!/usr/bin/env python3
"""Audited, root-owned, non-user-writable scoped execution broker for ASTRA-CORE.

Installed at /usr/local/sbin/astra-core-broker (0755 root:root).
Invoked by user `astra` ONLY via narrowly scoped /etc/sudoers.d/90-astra-nexus-broker.
Zero shell interpolation; strict operation & target allowlists; secret redaction.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ALLOWED_SYSTEMD_UNITS = {
    "astra-core.service",
    "plexmediaserver.service",
    "docker.service",
    "astra-nas-backup.service",
    "astra-adguard-status.service",
    "astra-core-docker-status.service",
}

ALLOWED_APT_PACKAGES = {
    "plexmediaserver",
}

ALLOWED_DOCKER_CONTAINERS = {
    "homeassistant",
    "matter-server",
    "mosquitto",
    "govee2mqtt",
    "maintainerr",
    "flaresolverr",
    "adguardhome",
    "adguardhome-sync",
    "nexus-broker-test",
}

ALLOWED_CONFIG_PATHS = {
    "nexus-fixture": ("/var/lib/astra/nexus-config-fixture.yaml", "yaml", "astra", "astra", 0o600),
    "docker-compose": ("/opt/astra/docker/docker-compose.yml", "yaml", "root", "root", 0o644),
    "ha-config": ("/var/lib/astra/homeassistant/config/configuration.yaml", "yaml", "root", "root", 0o644),
    "astra-core-unit": ("/etc/systemd/system/astra-core.service", "ini", "root", "root", 0o644),
    "backup-timer": ("/etc/systemd/system/astra-nas-backup.timer", "ini", "root", "root", 0o644),
}

SECRET_KEY_RE = re.compile(r"(?i)(pass|secret|token|key|auth|cookie|credential|pwd)")
SECRET_LINE_RE = re.compile(r"(?i)(bearer\s+[A-Za-z0-9._~+/-]{8,}|(?:api[_-]?key|password|token|secret)\s*[:=]\s*\S+)")

REMOTE_HOSTS = {
    "astra-2": {
        "dest": "astra-2@192.168.68.81",
        "key": "/home/dadmin/.ssh/astra_broker_ed25519",
        "broker": "/usr/local/sbin/astra-2-broker",
        "use_sudo": True,
    },
    "files": {
        "dest": "dadmin@192.168.68.83",
        "key": "/home/dadmin/.ssh/astra_backup_ed25519",
        "broker": "/usr/local/lib/astra/files-broker.py",
        "use_sudo": False,
    },
}


def redact_text(text: str) -> str:
    return SECRET_LINE_RE.sub("[REDACTED]", text or "")


def run_cmd(cmd: list[str], timeout: int = 20) -> tuple[int, str, str]:
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, shell=False)
    return p.returncode, p.stdout, p.stderr


def out_json(payload: dict, code: int = 0) -> None:
    print(json.dumps(payload))
    sys.exit(code)


def handle_service(action: str, unit: str) -> None:
    if action not in {"start", "stop", "restart", "reload", "status", "logs"}:
        out_json({"ok": False, "error": f"Disallowed service action: {action}"}, 2)
    if unit not in ALLOWED_SYSTEMD_UNITS:
        out_json({"ok": False, "error": f"Service unit not allowlisted: {unit}"}, 2)
    if action == "status":
        rc, st, err = run_cmd(["/usr/bin/systemctl", "is-active", unit], 10)
        rc2, sub, _ = run_cmd(["/usr/bin/systemctl", "show", unit, "-p", "SubState,MainPID,ActiveEnterTimestamp", "--value"], 10)
        lines = sub.splitlines()
        out_json({
            "ok": True,
            "host": "ASTRA-CORE",
            "unit": unit,
            "active": st.strip(),
            "sub_state": lines[0] if len(lines) > 0 else "",
            "main_pid": lines[1] if len(lines) > 1 else "",
            "since": lines[2] if len(lines) > 2 else "",
        })
    if action == "logs":
        rc, logs, err = run_cmd(["/usr/bin/journalctl", "-u", unit, "-n", "60", "--no-pager", "-o", "short-iso"], 10)
        out_json({"ok": rc == 0, "host": "ASTRA-CORE", "unit": unit, "logs": redact_text(logs or err)})
    if unit == "astra-core.service" and action == "restart":
        # Detach restart slightly so HTTP response / durable DB write flushes cleanly
        subprocess.Popen(
            ["/usr/bin/systemd-run", "--on-active=1s", "--unit=nexus-deferred-core-restart", "/usr/bin/systemctl", "restart", "astra-core.service"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, shell=False,
        )
        out_json({"ok": True, "host": "ASTRA-CORE", "unit": unit, "action": action, "deferred": True, "message": "Scheduled ASTRA Core restart in 1s"})
    rc, st, err = run_cmd(["/usr/bin/systemctl", action, unit], 25)
    _, post, _ = run_cmd(["/usr/bin/systemctl", "is-active", unit], 10)
    out_json({
        "ok": rc == 0,
        "host": "ASTRA-CORE",
        "unit": unit,
        "action": action,
        "post_state": post.strip(),
        "output": redact_text((st or err).strip()[:500]),
    }, 0 if rc == 0 else 1)


def handle_docker(action: str, container: str) -> None:
    if action not in {"start", "stop", "restart", "inspect", "logs", "status", "image-info", "compose-update", "compose-rollback"}:
        out_json({"ok": False, "error": f"Disallowed docker action: {action}"}, 2)
    if container not in ALLOWED_DOCKER_CONTAINERS:
        out_json({"ok": False, "error": f"Container not allowlisted: {container}"}, 2)
    docker = shutil.which("docker") or "/usr/bin/docker"
    if action == "image-info":
        rc, st, err = run_cmd([docker, "inspect", container], 12)
        if rc != 0:
            out_json({"ok": False, "error": redact_text(err.strip()[:300])}, 1)
        data = json.loads(st)[0]
        cfg = data.get("Config") or {}
        labels = cfg.get("Labels") or {}
        rc_img, img_st, _ = run_cmd([docker, "image", "inspect", data.get("Image", ""), "-f", "{{json .RepoDigests}}"], 10)
        try:
            repo_digests = json.loads(img_st.strip()) if rc_img == 0 and img_st.strip() else []
        except Exception:
            repo_digests = []
        compose_files = labels.get("com.docker.compose.project.config_files", "")
        compose_file = compose_files.split(",")[0].strip()
        compose_avail = bool(compose_file and Path(compose_file).is_file())
        rb_avail = run_cmd([docker, "image", "inspect", f"nexus-rollback/{container}:prev"], 6)[0] == 0
        out_json({
            "ok": True,
            "host": "ASTRA-CORE",
            "container": container,
            "image": cfg.get("Image") or "",
            "image_id": data.get("Image") or "",
            "repo_digest": (repo_digests or [""])[0],
            "repo_digests": repo_digests or [],
            "compose_project": labels.get("com.docker.compose.project", ""),
            "compose_service": labels.get("com.docker.compose.service", ""),
            "compose_config_files": compose_files,
            "compose_available": compose_avail,
            "compose_workdir": labels.get("com.docker.compose.project.working_dir", ""),
            "rollback_available": rb_avail,
            "rollback_tag_present": rb_avail,
        })
    if action == "compose-update":
        rc, st, err = run_cmd([docker, "inspect", container], 12)
        if rc != 0:
            out_json({"ok": False, "error": redact_text(err.strip()[:300])}, 1)
        data = json.loads(st)[0]
        cfg = data.get("Config") or {}
        labels = cfg.get("Labels") or {}
        image_ref = cfg.get("Image") or ""
        prev_image_id = data.get("Image") or ""
        compose_svc = labels.get("com.docker.compose.service") or container
        compose_file = labels.get("com.docker.compose.project.config_files", "").split(",")[0].strip() or "/opt/astra/docker/docker-compose.yml"
        if not Path(compose_file).is_file():
            out_json({"ok": False, "unsupported_mechanism": True, "error": f"Compose file not found: {compose_file}"}, 1)
        rb_tagged = False
        if prev_image_id:
            rb_tagged = run_cmd([docker, "tag", prev_image_id, f"nexus-rollback/{container}:prev"], 15)[0] == 0
        rc_p, out_p, err_p = run_cmd([docker, "compose", "-f", compose_file, "pull", compose_svc], 180)
        if rc_p != 0:
            out_json({"ok": False, "step": "pull", "error": redact_text((err_p or out_p).strip()[:500])}, 1)
        rc_u, out_u, err_u = run_cmd([docker, "compose", "-f", compose_file, "up", "-d", "--no-deps", compose_svc], 90)
        _, post_st, _ = run_cmd([docker, "inspect", "-f", "{{.State.Status}}|{{.Image}}", container], 10)
        parts = post_st.strip().split("|")
        out_json({
            "ok": rc_u == 0,
            "host": "ASTRA-CORE",
            "container": container,
            "compose_service": compose_svc,
            "previous_image_id": prev_image_id,
            "new_image_id": parts[1] if len(parts) > 1 else "",
            "post_state": parts[0] if parts else "",
            "rollback_tagged": rb_tagged,
            "image": image_ref,
            "output": redact_text((out_p + "\n" + out_u + "\n" + err_u).strip()[-1200:]),
        }, 0 if rc_u == 0 else 1)
    if action == "compose-rollback":
        rc, st, err = run_cmd([docker, "inspect", container], 12)
        if rc != 0:
            out_json({"ok": False, "error": redact_text(err.strip()[:300])}, 1)
        data = json.loads(st)[0]
        cfg = data.get("Config") or {}
        labels = cfg.get("Labels") or {}
        image_ref = cfg.get("Image") or ""
        compose_svc = labels.get("com.docker.compose.service") or container
        compose_file = labels.get("com.docker.compose.project.config_files", "").split(",")[0].strip() or "/opt/astra/docker/docker-compose.yml"
        rb_tag = f"nexus-rollback/{container}:prev"
        if run_cmd([docker, "image", "inspect", rb_tag], 8)[0] != 0 or not image_ref:
            out_json({"ok": False, "error": f"No rollback image snapshot found for {container}."}, 1)
        rc_t, _, err_t = run_cmd([docker, "tag", rb_tag, image_ref], 10)
        if rc_t != 0:
            out_json({"ok": False, "error": redact_text(err_t.strip()[:300])}, 1)
        rc_u, out_u, err_u = run_cmd([docker, "compose", "-f", compose_file, "up", "-d", "--no-deps", "--pull", "never", compose_svc], 90)
        _, post_st, _ = run_cmd([docker, "inspect", "-f", "{{.State.Status}}|{{.Image}}", container], 10)
        parts = post_st.strip().split("|")
        out_json({
            "ok": rc_u == 0,
            "host": "ASTRA-CORE",
            "container": container,
            "post_state": parts[0] if parts else "",
            "new_image_id": parts[1] if len(parts) > 1 else "",
            "output": redact_text((out_u + "\n" + err_u).strip()[-800:]),
        }, 0 if rc_u == 0 else 1)
    if action == "inspect":
        rc, st, err = run_cmd([docker, "inspect", container], 12)
        if rc != 0:
            out_json({"ok": False, "error": redact_text(err.strip()[:300])}, 1)
        data = json.loads(st)[0]
        env_raw = (data.get("Config") or {}).get("Env") or []
        env_safe = [
            f"{e.split('=', 1)[0]}=[REDACTED]" if ("=" in e and SECRET_KEY_RE.search(e.split("=", 1)[0])) else e
            for e in env_raw
        ]
        out_json({
            "ok": True,
            "host": "ASTRA-CORE",
            "container": container,
            "image": (data.get("Config") or {}).get("Image"),
            "state": data.get("State"),
            "mounts": [{"type": m.get("Type"), "source": m.get("Source"), "dest": m.get("Destination"), "rw": m.get("RW")} for m in (data.get("Mounts") or [])],
            "networks": list(((data.get("NetworkSettings") or {}).get("Networks") or {}).keys()),
            "env": env_safe[:40],
            "compose_project": ((data.get("Config") or {}).get("Labels") or {}).get("com.docker.compose.project", ""),
        })
    if action == "logs":
        rc, st, err = run_cmd([docker, "logs", "--tail", "80", container], 12)
        out_json({"ok": rc == 0, "host": "ASTRA-CORE", "container": container, "logs": redact_text((st + "\n" + err).strip()[-8000:])})
    if action == "status":
        rc, st, err = run_cmd([docker, "inspect", "-f", "{{.State.Status}}|{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}", container], 10)
        out_json({"ok": rc == 0, "host": "ASTRA-CORE", "container": container, "status": st.strip(), "error": redact_text(err.strip())})
    rc, st, err = run_cmd([docker, action, container], 30)
    _, post, _ = run_cmd([docker, "inspect", "-f", "{{.State.Status}}", container], 10)
    out_json({
        "ok": rc == 0,
        "host": "ASTRA-CORE",
        "container": container,
        "action": action,
        "post_state": post.strip(),
        "output": redact_text((st or err).strip()[:400]),
    }, 0 if rc == 0 else 1)


def handle_config_write(config_id: str) -> None:
    if config_id not in ALLOWED_CONFIG_PATHS:
        out_json({"ok": False, "error": f"Config ID not allowlisted: {config_id}"}, 2)
    path_str, fmt, owner, group, mode = ALLOWED_CONFIG_PATHS[config_id]
    content = sys.stdin.read(150000)
    if not content:
        out_json({"ok": False, "error": "Empty configuration payload"}, 2)
    if "[REDACTED]" in content or "[REDACTED_JWT]" in content:
        out_json({"ok": False, "error": "Refusing to write redacted placeholder tokens"}, 2)
    if fmt == "yaml":
        try:
            import yaml
            yaml.safe_load(content)
        except ImportError:
            pass
        except Exception as exc:
            out_json({"ok": False, "error": f"YAML syntax error: {str(exc)[:180]}"}, 2)
    elif fmt == "json":
        try:
            json.loads(content)
        except Exception as exc:
            out_json({"ok": False, "error": f"JSON syntax error: {str(exc)[:180]}"}, 2)
    target = Path(path_str).resolve()
    if str(target) != path_str:
        out_json({"ok": False, "error": "Canonical path mismatch"}, 2)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".nexus-cfg-", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        os.chmod(tmp_name, mode)
        shutil.chown(tmp_name, user=owner, group=group)
        os.replace(tmp_name, str(target))
    except Exception as exc:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        out_json({"ok": False, "error": f"Atomic write failed: {str(exc)[:180]}"}, 1)
    out_json({"ok": True, "config_id": config_id, "path": str(target), "bytes": len(content)})


def handle_smart() -> None:
    drives = []
    rc, ls_out, _ = run_cmd(["/usr/bin/lsblk", "-J", "-d", "-o", "NAME,SIZE,MODEL,TRAN,ROTA"], 10)
    if rc == 0:
        try:
            for dev in json.loads(ls_out).get("blockdevices", []):
                name = dev.get("name", "")
                if name.startswith("loop") or name.startswith("ram"):
                    continue
                entry = {"device": f"/dev/{name}", "size": dev.get("size"), "model": (dev.get("model") or "").strip(), "transport": dev.get("tran"), "smart_health": "unknown", "temp_c": None}
                if shutil.which("smartctl"):
                    rc2, sm, _ = run_cmd(["/usr/sbin/smartctl", "-H", "-A", "-j", f"/dev/{name}"], 10)
                    try:
                        sj = json.loads(sm)
                        entry["smart_health"] = "PASSED" if (sj.get("smart_status") or {}).get("passed") else "CHECK"
                        entry["temp_c"] = (sj.get("temperature") or {}).get("current")
                    except Exception:
                        pass
                drives.append(entry)
        except Exception:
            pass
    dk = shutil.disk_usage("/")
    out_json({
        "ok": True,
        "host": "ASTRA-CORE",
        "drives": drives,
        "volumes": [{"mount": "/", "total_gb": round(dk.total / (1024**3), 1), "used_gb": round(dk.used / (1024**3), 1), "free_gb": round(dk.free / (1024**3), 1), "pct": round(100 * dk.used / dk.total, 1)}],
    })


def handle_pkg(action: str, package: str) -> None:
    if action not in {"check", "upgrade"}:
        out_json({"ok": False, "error": f"Disallowed pkg action: {action}"}, 2)
    if package not in ALLOWED_APT_PACKAGES:
        out_json({"ok": False, "error": f"Package not allowlisted: {package}"}, 2)
    if action == "check":
        run_cmd(["/usr/bin/apt-get", "update", "-qq"], 60)
        rc, st, err = run_cmd(["/usr/bin/apt-cache", "policy", package], 15)
        installed = ""
        candidate = ""
        for ln in st.splitlines():
            s = ln.strip()
            if s.startswith("Installed:"):
                installed = s.split(":", 1)[1].strip()
            elif s.startswith("Candidate:"):
                candidate = s.split(":", 1)[1].strip()
        avail = bool(installed and candidate and candidate != "(none)" and installed != candidate)
        out_json({"ok": rc == 0, "host": "ASTRA-CORE", "package": package, "installed": installed, "candidate": candidate, "update_available": avail, "error": redact_text(err.strip()[:300])})
    rc_pre, st_pre, _ = run_cmd(["/usr/bin/dpkg-query", "-W", "-f=${Version}", package], 10)
    prev_ver = st_pre.strip() if rc_pre == 0 else ""
    env = {**os.environ, "DEBIAN_FRONTEND": "noninteractive"}
    p = subprocess.run(["/usr/bin/apt-get", "install", "-y", "--only-upgrade", package], capture_output=True, text=True, timeout=180, shell=False, env=env)
    _, new_ver, _ = run_cmd(["/usr/bin/dpkg-query", "-W", "-f=${Version}", package], 10)
    _, post_svc, _ = run_cmd(["/usr/bin/systemctl", "is-active", "plexmediaserver.service"], 10)
    out_json({
        "ok": p.returncode == 0,
        "host": "ASTRA-CORE",
        "package": package,
        "previous_version": prev_ver,
        "new_version": new_ver.strip(),
        "post_state": post_svc.strip(),
        "output": redact_text((p.stdout + "\n" + p.stderr).strip()[-1200:]),
    }, 0 if p.returncode == 0 else 1)


def handle_remote(host: str, args: list[str]) -> None:
    if host not in REMOTE_HOSTS:
        out_json({"ok": False, "error": f"Unknown remote host: {host}"}, 2)
    if not args or len(args) > 4:
        out_json({"ok": False, "error": "Invalid remote broker argument count"}, 2)
    for a in args:
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,64}", a):
            out_json({"ok": False, "error": f"Disallowed character in broker argument: {a}"}, 2)
    cfg = REMOTE_HOSTS[host]
    key = cfg["key"]
    if not Path(key).is_file():
        key = "/home/dadmin/.ssh/astra_backup_ed25519"
    remote_cmd = (["sudo", cfg["broker"]] if cfg["use_sudo"] else ["python3", cfg["broker"]]) + args
    ssh_cmd = [
        "/usr/bin/ssh", "-i", key, "-o", "BatchMode=yes", "-o", "ConnectTimeout=8",
        "-o", "StrictHostKeyChecking=accept-new", cfg["dest"], *remote_cmd,
    ]
    is_heavy = any(a in {"compose-update", "compose-rollback", "upgrade"} for a in args)
    rc, st, err = run_cmd(ssh_cmd, 180 if is_heavy else 35)
    try:
        parsed = json.loads(st)
        out_json(parsed, 0 if parsed.get("ok") else 1)
    except Exception:
        out_json({"ok": False, "host": host, "rc": rc, "error": redact_text((err or st).strip()[:400])}, 1)


def _dispatch_argv(argv: list[str], stdin_text: str = "") -> tuple[dict, int]:
    """Dispatches a single broker request and returns (payload_dict, exit_code) without exiting."""
    import io
    orig_stdin = sys.stdin
    orig_stdout = sys.stdout
    buf = io.StringIO()
    sys.stdin = io.StringIO(stdin_text or "")
    sys.stdout = buf
    code = 0
    try:
        cmd = argv[0] if argv else ""
        if cmd == "ping":
            out_json({"ok": True, "host": "ASTRA-CORE", "broker": "astra-core-broker", "version": 3, "transport": "unix-socket"})
        elif cmd == "service" and len(argv) == 3:
            handle_service(argv[1], argv[2])
        elif cmd == "docker" and len(argv) == 3:
            handle_docker(argv[1], argv[2])
        elif cmd == "pkg" and len(argv) == 3:
            handle_pkg(argv[1], argv[2])
        elif cmd == "config-write" and len(argv) == 2:
            handle_config_write(argv[1])
        elif cmd == "smart-status":
            handle_smart()
        elif cmd == "remote" and len(argv) >= 3:
            handle_remote(argv[1], argv[2:])
        else:
            out_json({"ok": False, "error": "Unsupported broker operation or argument count"}, 2)
    except SystemExit as exc:
        code = int(exc.code) if isinstance(exc.code, int) else 1
    finally:
        sys.stdin = orig_stdin
        sys.stdout = orig_stdout
    raw = buf.getvalue().strip()
    try:
        return json.loads(raw), code
    except Exception:
        return {"ok": False, "error": raw[:300] or "Empty broker response"}, code or 1


def serve_unix_socket(sock_path: str) -> None:
    import grp
    import socket as _socket

    p = Path(sock_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        p.unlink()
    srv = _socket.socket(_socket.AF_UNIX, _socket.SOCK_STREAM)
    srv.bind(sock_path)
    try:
        astra_gid = grp.getgrnam("astra").gr_gid
        os.chown(sock_path, 0, astra_gid)
    except KeyError:
        pass
    os.chmod(sock_path, 0o660)
    srv.listen(16)
    while True:
        conn, _ = srv.accept()
        try:
            conn.settimeout(185.0)
            chunks = []
            while True:
                data = conn.recv(65536)
                if not data:
                    break
                chunks.append(data)
                if b"\n" in data or sum(len(c) for c in chunks) > 200000:
                    break
            raw = b"".join(chunks).decode("utf-8", errors="replace").strip()
            req = json.loads(raw) if raw else {}
            argv = [str(x) for x in (req.get("args") or [])]
            stdin_text = str(req.get("stdin") or "")
            payload, _ = _dispatch_argv(argv, stdin_text)
            conn.sendall((json.dumps(payload) + "\n").encode("utf-8"))
        except Exception as exc:
            try:
                conn.sendall((json.dumps({"ok": False, "error": str(exc)[:240]}) + "\n").encode("utf-8"))
            except Exception:
                pass
        finally:
            conn.close()


def main() -> None:
    argv = sys.argv[1:]
    if not argv:
        out_json({"ok": False, "error": "Missing broker command"}, 2)
    if argv[0] == "--serve-socket" and len(argv) == 2:
        serve_unix_socket(argv[1])
        return
    payload, code = _dispatch_argv(argv, sys.stdin.read() if not sys.stdin.isatty() else "")
    print(json.dumps(payload))
    sys.exit(code)


if __name__ == "__main__":
    main()
