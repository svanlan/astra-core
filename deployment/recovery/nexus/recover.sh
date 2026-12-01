#!/bin/sh
set -eu
unit=astra-nexus-tunnel.service
nexus=http://127.0.0.1:8766/nexus
terminal=http://127.0.0.1:8767/
probe() {
    curl -fsS --max-time 3 -o /dev/null "$nexus" &&
        curl -fsS --max-time 3 -o /dev/null "$nexus-api/status" &&
        curl -fsS --max-time 3 -o /dev/null "$terminal"
}
case "${1:-diagnose}" in
    diagnose)
        systemctl --user show "$unit" -p ActiveState -p SubState -p NRestarts
        ss -ltn '( sport = :8766 or sport = :8767 )'
        curl -fsS --max-time 3 http://192.168.68.85:8765/ready
        probe
        ;;
    verify) probe ;;
    recover)
        if probe; then exit 0; fi
        curl -fsS --max-time 3 -o /dev/null http://192.168.68.85:8765/ready
        timeout 15s systemctl --user restart "$unit"
        for attempt in 1 2 3; do
            if probe; then exit 0; fi
            sleep 2
        done
        echo "NEXUS route still unavailable; inspect journalctl --user -u $unit." >&2
        exit 1
        ;;
    *) echo 'Usage: recover.sh [diagnose|verify|recover]' >&2; exit 2 ;;
esac
