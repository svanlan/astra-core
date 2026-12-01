#!/bin/sh
set -eu
test "$(id -u)" = 0
cd "$(dirname "$0")"
install -d -m 0755 -o root -g root /usr/local/lib/astra/recovery/watchdogs
install -m 0644 -o root -g root watchdog.py escalation.py /usr/local/lib/astra/recovery/watchdogs/
install -m 0644 -o root -g root ../procedures.json /usr/local/lib/astra/recovery/procedures.json
install -m 0644 -o root -g root astra-core-watchdog.service astra-core-watchdog.timer /etc/systemd/system/
systemd-analyze verify /etc/systemd/system/astra-core-watchdog.service /etc/systemd/system/astra-core-watchdog.timer
systemctl daemon-reload
systemctl enable --now astra-core-watchdog.timer
systemctl start astra-core-watchdog.service
