#!/bin/sh
set -eu
test "$(id -u)" = 0
cd "$(dirname "$0")"
install -m 0644 -o root -g root watchdog.py collect-astra2.sh /usr/local/lib/astra/recovery/watchdogs/
install -m 0644 -o root -g root astra-recovery-snapshot.service astra-recovery-snapshot.timer /etc/systemd/system/
systemd-analyze verify /etc/systemd/system/astra-recovery-snapshot.service /etc/systemd/system/astra-recovery-snapshot.timer
systemctl daemon-reload
systemctl enable --now astra-recovery-snapshot.timer
systemctl start astra-recovery-snapshot.service
