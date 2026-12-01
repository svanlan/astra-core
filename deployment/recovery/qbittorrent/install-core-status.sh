#!/bin/sh
set -eu
test "$(id -u)" = 0
cd "$(dirname "$0")"
install -m 0644 -o root -g root collect-status.py /usr/local/lib/astra/qbit-collect-status.py
install -m 0644 -o root -g root astra-qbit-status.service astra-qbit-status.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now astra-qbit-status.timer
systemctl start astra-qbit-status.service
