#!/bin/sh
set -eu
test "$(id -u)" = 0
cd "$(dirname "$0")"
root=/usr/local/etc/astra-qbit-recovery
install -d -m 0755 -o root -g root "$root"
install -m 0644 -o root -g root watchdog.py "$root/watchdog.py"
install -m 0644 -o root -g root astra-qbit-watchdog.service astra-qbit-watchdog.timer /etc/systemd/system/
systemctl daemon-reload
report=$(/usr/bin/python3 "$root/watchdog.py" diagnose)
printf '%s\n' "$report"
case "$report" in *dependency-mismatch*) exit 1 ;; esac
systemctl enable astra-qbit-watchdog.timer
systemctl start astra-qbit-watchdog.timer
systemctl is-enabled astra-qbit-watchdog.timer
