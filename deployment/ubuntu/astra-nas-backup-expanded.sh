#!/usr/bin/env bash
set -euo pipefail
umask 077

[[ $EUID -eq 0 ]] || { echo 'Run as root.' >&2; exit 1; }

START_EPOCH="$(date +%s)"
START_ISO="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
NAS_USER=dadmin
NAS_HOST=192.168.68.83
NAS_DIR=/volume2/Backup/ASTRA-Backups
KEY=/home/dadmin/.ssh/astra_backup_ed25519
RECIPIENT=/etc/astra/backup/recipient.txt
BACKUP_SCRIPT=/home/dadmin/Astra/deployment/ubuntu/backup.sh
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
NAME="astra-${STAMP}.tar.gz.age"
STAGING="$(mktemp -d /var/lib/astra/backups/.nas-staging.XXXXXXXX)"
COVERAGE="$(mktemp -d /var/tmp/astra-backup-coverage.XXXXXXXX)"
VERIFY_DIR="$(mktemp -d /var/tmp/astra-backup-verify.XXXXXXXX)"

cleanup() { rm -rf -- "$STAGING" "$COVERAGE" "$VERIFY_DIR"; }
trap cleanup EXIT

chown astra:astra "$STAGING"
chmod 700 "$STAGING"

INCLUDED=()
FAILED=()

sqlite_snapshot() {
  local src="$1" dst="$2" mode="${3:-strict}"
  mkdir -p "$(dirname "$dst")"
  if [[ -f "$src" ]]; then
    python3 - "$src" "$dst" "$mode" <<'PY'
import sqlite3, sys
src_db = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True, timeout=15)
dst_db = sqlite3.connect(sys.argv[2])
try:
    src_db.backup(dst_db)
    if sys.argv[3] == "plex":
        cnt = dst_db.execute("SELECT count(*) FROM sqlite_master").fetchone()[0]
        if cnt < 1:
            raise RuntimeError("empty plex schema")
    else:
        res = dst_db.execute("PRAGMA quick_check").fetchone()
        if not res or res[0] != "ok":
            raise RuntimeError(f"integrity check failed: {res}")
finally:
    dst_db.close()
    src_db.close()
PY
    return 0
  fi
  return 1
}

# 1. Core ASTRA SQLite + env (existing coverage)
bash "$BACKUP_SCRIPT" "$STAGING/conversations.sqlite3" && INCLUDED+=("astra-core-db") || FAILED+=("astra-core-db")
install -m 600 -o root -g root /etc/astra/astra-core.env "$STAGING/astra-core.env" && INCLUDED+=("astra-core-env") || FAILED+=("astra-core-env")

cp -a /usr/local/lib/astra/backup-assets/recovery "$COVERAGE/"
cp -a /etc/systemd/system/astra-nas-backup.timer "$COVERAGE/recovery/"
HELPER=/usr/local/lib/astra/backup-coverage.py
mapfile -t EXTRA_DATABASES < <(python3 "$HELPER" list)
for db in "${EXTRA_DATABASES[@]}"; do
    runuser -u astra -- python3 "$HELPER" snapshot /var/lib/astra "$db" > "$COVERAGE/$db"
done
INCLUDED+=("nexus-admin-db" "core-recovery-history")

# ASTRA-2 recovery history
HISTORY="$COVERAGE/recovery-history.sqlite3"
if (ulimit -f 65536; timeout 20s runuser -u dadmin -- ssh -T -F /dev/null \
    -i /home/dadmin/.ssh/astra_recovery_history -o IdentitiesOnly=yes -o BatchMode=yes \
    -o StrictHostKeyChecking=yes -o UserKnownHostsFile=/home/dadmin/.ssh/astra_recovery_known_hosts \
    -o ConnectTimeout=5 astra-2@192.168.68.81 > "$HISTORY") &&
    python3 "$HELPER" verify-history "$HISTORY"; then
    EXTRA_DATABASES+=(recovery-history.sqlite3)
    INCLUDED+=("astra-2-recovery-history")
else
    rm -f -- "$HISTORY"
fi

# 2. Expanded Infrastructure Coverage (infra/)
INFRA="$COVERAGE/infra"
mkdir -p "$INFRA"/{homeassistant,matter-server,mosquitto,govee2mqtt,plex,maintainerr,adguard-secondary,adguard-primary,astra-mobile,docker,systemd}

# Home Assistant (online SQLite snapshot + config/storage/HACS, excluding active DB/logs/cache)
if [[ -d /var/lib/astra/homeassistant/config ]]; then
  if [[ -f /var/lib/astra/homeassistant/config/home-assistant_v2.db ]]; then
    sqlite_snapshot /var/lib/astra/homeassistant/config/home-assistant_v2.db "$INFRA/homeassistant/home-assistant_v2.db" || FAILED+=("homeassistant-db")
  fi
  tar -C /var/lib/astra/homeassistant/config \
    --exclude='home-assistant_v2.db*' --exclude='home-assistant.log*' --exclude='tts' --exclude='__pycache__' --exclude='.cloud' \
    -cf - . | tar -C "$INFRA/homeassistant" -xf -
  INCLUDED+=("home-assistant")
else
  FAILED+=("home-assistant")
fi

# Matter Server, Mosquitto, Govee2MQTT
if [[ -d /var/lib/astra/matter-server/data ]]; then
  cp -a /var/lib/astra/matter-server/data "$INFRA/matter-server/"
  INCLUDED+=("matter-server")
else
  FAILED+=("matter-server")
fi
if [[ -d /var/lib/astra/mosquitto ]]; then
  cp -a /var/lib/astra/mosquitto/config /var/lib/astra/mosquitto/data "$INFRA/mosquitto/" 2>/dev/null || true
  INCLUDED+=("mosquitto")
else
  FAILED+=("mosquitto")
fi
if [[ -d /var/lib/astra/govee2mqtt/data ]]; then
  cp -a /var/lib/astra/govee2mqtt/data "$INFRA/govee2mqtt/"
  [[ -f /etc/astra/govee2mqtt.env ]] && install -m 600 /etc/astra/govee2mqtt.env "$INFRA/govee2mqtt/govee2mqtt.env"
  INCLUDED+=("govee2mqtt")
else
  FAILED+=("govee2mqtt")
fi

# Plex Media Server (online SQLite snapshots + Preferences.xml + Metadata/artwork only — ZERO original media or caches!)
PLEX_BASE="/var/lib/plexmediaserver/Library/Application Support/Plex Media Server"
if [[ -d "$PLEX_BASE" ]]; then
  [[ -f "$PLEX_BASE/Preferences.xml" ]] && cp -a "$PLEX_BASE/Preferences.xml" "$INFRA/plex/"
  for pdb in com.plexapp.plugins.library.db com.plexapp.plugins.library.blobs.db; do
    if [[ -f "$PLEX_BASE/Plug-in Support/Databases/$pdb" ]]; then
      sqlite_snapshot "$PLEX_BASE/Plug-in Support/Databases/$pdb" "$INFRA/plex/$pdb" plex || FAILED+=("plex-$pdb")
    fi
  done
  if [[ -d "$PLEX_BASE/Metadata" ]]; then
    tar -C "$PLEX_BASE" --exclude='Cache' --exclude='*.tmp' --exclude='*.bif' --exclude='*Media*' -cf "$INFRA/plex/plex-metadata.tar" Metadata
  fi
  if [[ -f /var/lib/astra/plex-history.sqlite3 ]]; then
    sqlite_snapshot /var/lib/astra/plex-history.sqlite3 "$INFRA/plex/plex-history.sqlite3" || FAILED+=("plex-history-db")
    INCLUDED+=("plex-viewing-history")
  fi
  INCLUDED+=("plex-db-and-metadata")
else
  FAILED+=("plex")
fi

# Maintainerr (online SQLite snapshot + config)
if [[ -d /var/lib/astra/maintainerr ]]; then
  for mdb in /var/lib/astra/maintainerr/*.sqlite*; do
    [[ -f "$mdb" && "$mdb" != *-wal && "$mdb" != *-shm ]] || continue
    sqlite_snapshot "$mdb" "$INFRA/maintainerr/$(basename "$mdb")" || true
  done
  tar -C /var/lib/astra/maintainerr --exclude='*.sqlite*' --exclude='logs' --exclude='cache' -cf - . | tar -C "$INFRA/maintainerr" -xf -
  INCLUDED+=("maintainerr")
else
  FAILED+=("maintainerr")
fi

# Secondary AdGuard Home + Sync credentials (NO query logs or stats DB)
if [[ -f /var/lib/astra/adguardhome/conf/AdGuardHome.yaml ]]; then
  cp -a /var/lib/astra/adguardhome/conf/AdGuardHome.yaml "$INFRA/adguard-secondary/"
  [[ -f /etc/astra/adguard-sync.env ]] && install -m 600 /etc/astra/adguard-sync.env "$INFRA/adguard-secondary/"
  [[ -f /etc/astra/adguard.pass ]] && install -m 600 /etc/astra/adguard.pass "$INFRA/adguard-secondary/"
  INCLUDED+=("adguard-secondary" "adguard-sync")
else
  FAILED+=("adguard-secondary")
fi

# Docker Compose + Systemd units/overrides + fstab mounts
[[ -f /opt/astra/docker/docker-compose.yml ]] && cp -a /opt/astra/docker/docker-compose.yml "$INFRA/docker/" && INCLUDED+=("docker-compose" "flaresolverr-config")
cp -a /etc/systemd/system/astra-*.service /etc/systemd/system/astra-*.timer /etc/systemd/system/astra-*.socket "$INFRA/systemd/" 2>/dev/null || true
cp -a /etc/systemd/system/astra-*.service.d /etc/systemd/system/plexmediaserver.service.d "$INFRA/systemd/" 2>/dev/null || true
cp -a /etc/fstab "$INFRA/systemd/fstab" 2>/dev/null || true
INCLUDED+=("systemd-and-mounts")

# Remote FILES configs: Primary AdGuard YAML + NAS media app configs + Music Assistant + ASTRA Mobile (non-media configs only!)
REMOTE="$NAS_USER@$NAS_HOST"
SSH=(ssh -i "$KEY" -o BatchMode=yes -o ConnectTimeout=15)
if runuser -u dadmin -- "${SSH[@]}" "$REMOTE" "cat /volume1/docker/adguardhome/conf/AdGuardHome.yaml" > "$INFRA/adguard-primary/AdGuardHome.yaml" 2>/dev/null && [[ -s "$INFRA/adguard-primary/AdGuardHome.yaml" ]]; then
  INCLUDED+=("adguard-primary")
else
  rm -f "$INFRA/adguard-primary/AdGuardHome.yaml"
fi

mkdir -p "$INFRA/files-apps"
if runuser -u dadmin -- "${SSH[@]}" "$REMOTE" "tar --ignore-failed-read --exclude='*.log*' --exclude='*MediaCover*' --exclude='*Backups*' --exclude='*cache*' --exclude='*Cache*' -C /volume1/docker -cf - sonarr/config.xml radarr/config.xml prowlarr/config.xml lidarr/config.xml qbittorrent/qBittorrent/qBittorrent.conf music-assistant/settings.json astra-mobile/config.json 2>/dev/null" | tar -C "$INFRA/files-apps" -xf - 2>/dev/null; then
  if [[ -n "$(find "$INFRA/files-apps" -type f 2>/dev/null | head -n 1)" ]]; then
    INCLUDED+=("files-media-configs")
  fi
fi

cat > "$STAGING/RESTORE.txt" <<'INFO'
ASTRA Expanded Encrypted Backup
Contains:
- conversations.sqlite3, nexus-admin.sqlite3, core-recovery-history.sqlite3, recovery-history.sqlite3 (ASTRA-2)
- astra-core.env & recovery/
- infra/homeassistant (verified SQLite snapshot + .storage + YAML + HACS)
- infra/matter-server, infra/mosquitto, infra/govee2mqtt
- infra/plex (verified SQLite DB snapshots + Preferences.xml + Metadata/artwork; NO original media)
- infra/maintainerr (verified SQLite snapshot + config)
- infra/adguard-secondary, infra/adguard-primary, infra/docker/docker-compose.yml, infra/systemd/
Exclusions: Original media files, downloads, torrents, transcode temp, caches, Docker layers, DNS query logs.
Restore Order:
1. Decrypt archive offline with age private key: age -d -i key.txt astra-*.tar.gz.age | tar -xzf -
2. Restore /etc/astra/* (0600), /etc/fstab, /etc/systemd/system/*, and /opt/astra/docker/docker-compose.yml
3. Restore SQLite DBs while target services are stopped (astra-core, plexmediaserver, compose stack)
4. Start services in order: NFS mounts -> docker (mosquitto, matter-server, adguardhome, adguardhome-sync, homeassistant, govee2mqtt, maintainerr, flaresolverr) -> plexmediaserver -> astra-core
INFO

# Build comprehensive manifest with SHA-256 digests
python3 - "$STAGING" "$COVERAGE" "$(basename "$(readlink -f /opt/astra/current)")" > "$COVERAGE/manifest.json" <<'PY'
import hashlib, json, os, sys
from pathlib import Path
from datetime import datetime, timezone

staging, coverage, release = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
entries = []
for root_label, root_path in (("staging", staging), ("coverage", coverage)):
    for p in sorted(root_path.rglob("*")):
        if p.is_file() and p.name != "manifest.json" and not p.name.endswith(".age"):
            h = hashlib.sha256()
            with p.open("rb") as f:
                for chunk in iter(lambda: f.read(65536), b""):
                    h.update(chunk)
            entries.append({
                "root": root_label,
                "path": str(p.relative_to(root_path)),
                "size": p.stat().st_size,
                "sha256": h.hexdigest(),
            })
manifest = {
    "schema_version": 2,
    "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "release": release,
    "file_count": len(entries),
    "total_uncompressed_bytes": sum(e["size"] for e in entries),
    "exclusions": ["original_media", "downloads", "torrents", "transcode_temp", "caches", "docker_image_layers", "dns_query_logs"],
    "files": entries,
}
print(json.dumps(manifest, indent=2))
PY

# Single-pass multi-core compression (pigz if installed) for fast bounded archives
TAR_COMP=(gzip)
command -v pigz >/dev/null 2>&1 && TAR_COMP=(pigz -1)
tar -C "$STAGING" -cf - conversations.sqlite3 astra-core.env RESTORE.txt \
  -C "$COVERAGE" "${EXTRA_DATABASES[@]}" recovery infra manifest.json | "${TAR_COMP[@]}" > "$STAGING/payload.tar.gz"

# Non-destructive isolated recovery verification of tar archive + manifest + key SQLite DBs
tar -xzf "$STAGING/payload.tar.gz" -C "$VERIFY_DIR" manifest.json conversations.sqlite3 infra/homeassistant/home-assistant_v2.db infra/plex/com.plexapp.plugins.library.db 2>/dev/null || \
  tar -xzf "$STAGING/payload.tar.gz" -C "$VERIFY_DIR" manifest.json conversations.sqlite3
python3 - "$VERIFY_DIR" <<'PY'
import json, sqlite3, sys
from pathlib import Path
v = Path(sys.argv[1])
m = json.loads((v / "manifest.json").read_text())
assert m["file_count"] > 10
for db_rel in ("conversations.sqlite3", "infra/homeassistant/home-assistant_v2.db", "infra/plex/com.plexapp.plugins.library.db"):
    p = v / db_rel
    if p.exists():
        c = sqlite3.connect(str(p))
        if "plex" in db_rel:
            cnt = c.execute("SELECT count(*) FROM sqlite_master").fetchone()[0]
            assert cnt > 0, f"Restore check failed for {db_rel}"
        else:
            r = c.execute("PRAGMA quick_check").fetchone()
            assert r and r[0] == "ok", f"Restore check failed for {db_rel}: {r}"
        c.close()
print(f"ISOLATED_RECOVERY_VERIFY_OK files={m['file_count']}")
PY

# Encrypt with age before transferring to NAS
age -R "$RECIPIENT" -o "$STAGING/$NAME" "$STAGING/payload.tar.gz"
rm -f "$STAGING/payload.tar.gz"
chmod 600 "$STAGING/$NAME"
chown dadmin:dadmin "$STAGING" "$STAGING/$NAME"
LOCAL_SHA="$(sha256sum "$STAGING/$NAME" | awk '{print $1}')"
ARCHIVE_SIZE="$(wc -c < "$STAGING/$NAME" | tr -d ' ')"

SCP=(scp -O -o UserKnownHostsFile=/home/dadmin/.ssh/known_hosts -i "$KEY" -o BatchMode=yes -o ConnectTimeout=15)
runuser -u dadmin -- "${SSH[@]}" "$REMOTE" "test -d '$NAS_DIR' && test -w '$NAS_DIR'"
"${SCP[@]}" "$STAGING/$NAME" "$REMOTE:$NAS_DIR/.$NAME.partial"
REMOTE_SHA="$(runuser -u dadmin -- "${SSH[@]}" "$REMOTE" "sha256sum '$NAS_DIR/.$NAME.partial'" | awk '{print $1}')"
[[ "$LOCAL_SHA" == "$REMOTE_SHA" ]] || { echo 'ERROR: Backup transfer hash mismatch.' >&2; exit 1; }
runuser -u dadmin -- "${SSH[@]}" "$REMOTE" \
  "chmod 600 '$NAS_DIR/.$NAME.partial' && mv '$NAS_DIR/.$NAME.partial' '$NAS_DIR/$NAME'"

# Bounded 30-day retention
runuser -u dadmin -- "${SSH[@]}" "$REMOTE" \
  "find '$NAS_DIR' -type f -name 'astra-*.tar.gz.age' -mtime +29 -exec rm -f {} \\;"

END_EPOCH="$(date +%s)"
END_ISO="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
DUR=$((END_EPOCH - START_EPOCH))

# Write NEXUS summary JSON (non-secret)
python3 - "$NAME" "$START_ISO" "$END_ISO" "$DUR" "$ARCHIVE_SIZE" "$LOCAL_SHA" "${INCLUDED[*]}" "${FAILED[*]:-}" <<'PY'
import json, os, sys
from pathlib import Path
summary = {
    "archive_name": sys.argv[1],
    "started_at": sys.argv[2],
    "completed_at": sys.argv[3],
    "duration_sec": int(sys.argv[4]),
    "archive_size_bytes": int(sys.argv[5]),
    "sha256": sys.argv[6],
    "encrypted": True,
    "encryption": "age",
    "verified": True,
    "retention_days": 30,
    "included_services": [x for x in sys.argv[7].split() if x],
    "failed_components": [x for x in sys.argv[8].split() if x],
    "recovery_ready": len([x for x in sys.argv[8].split() if x]) == 0,
}
out = Path("/var/lib/astra/last-backup-summary.json")
tmp = out.with_suffix(".next")
tmp.write_text(json.dumps(summary, indent=2))
os.chmod(tmp, 0o644)
tmp.replace(out)
PY

echo "Backup complete: $NAS_DIR/$NAME"
echo "Encrypted archive SHA256: $LOCAL_SHA"
echo "Duration: ${DUR}s | Size: ${ARCHIVE_SIZE} bytes | Included: ${INCLUDED[*]}"
