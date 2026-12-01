#!/bin/bash
set -euo pipefail
[[ $EUID == 0 ]]
cd "$(dirname -- "${BASH_SOURCE[0]}")"
systemctl cat astra-nas-backup.service >/dev/null
install -d -o root -g root -m 0755 /usr/local/lib/astra
install -o root -g root -m 0644 broker.py /usr/local/lib/astra/nexus-backup-broker.py
install -o root -g root -m 0644 astra-nexus-backup.socket astra-nexus-backup@.service /etc/systemd/system/
systemd-analyze verify /etc/systemd/system/astra-nexus-backup.socket /etc/systemd/system/astra-nexus-backup@.service
# Core owns this tree. The root backup job uses the existing directory and
# must not ask systemd to change its ownership when the job starts.
install -d -o root -g root -m 0755 /etc/systemd/system/astra-nas-backup.service.d
dropin=/etc/systemd/system/astra-nas-backup.service.d/50-nexus-preserve-core-state.conf
printf '[Service]\nStateDirectory=\n' >"$dropin"
chmod 0644 "$dropin"
systemctl daemon-reload
systemctl enable --now astra-nexus-backup.socket
