#!/bin/sh
set -eu
test "$(id -u)" = 0
stage=$1
root=/volume1/docker/astra-mobile-m2
docker=/usr/local/bin/docker
tailscale=/var/packages/Tailscale/target/bin/tailscale
resume=${2:-}
if [ "$resume" = --resume ]; then
    test -f "$root/config/auth.json"
    test ! -e "$stage/mobile-read.key"
else
    test -z "$resume"
    test ! -e "$root"
fi
if "$docker" inspect --type=container astra-mobile-api >/dev/null 2>&1; then exit 1; fi
"$tailscale" serve status --json | /usr/bin/python3 -c 'import json,sys; d=json.load(sys.stdin); assert set(d.get("TCP",{}))=={"8443"} and not d.get("AllowFunnel")'
if netstat -lnt | awk '$4 ~ /:18765$/ {found=1} END {exit !found}'; then exit 1; fi
if [ "$resume" != --resume ]; then
# The build context contains only the two public application files.
context=$(mktemp -d)
trap 'rm -f "$context/server.py" "$context/Dockerfile" "$context/auth.json"; rmdir "$context"' EXIT
cp "$stage/server.py" "$stage/Dockerfile" "$context/"
"$docker" build -t astra-mobile-api:m2 "$context"
/usr/bin/python3 "$stage/provision.py" "$context/auth.json" "$stage/mobile-read.key"
install -d -m 0755 "$root"
install -d -m 0700 -o 65532 -g 65532 "$root/state"
install -d -m 0755 -o 65532 -g 65532 "$root/telemetry"
install -d -m 0755 "$root/config"
install -m 0400 -o 65532 -g 65532 "$context/auth.json" "$root/config/auth.json"
rm -f "$stage/mobile-read.key"
fi
"$docker" run -d --name astra-mobile-api --restart unless-stopped --network host --read-only     --user 65532:65532 --cap-drop ALL --security-opt no-new-privileges     --memory 128m --cpu-shares 128 --pids-limit 32 --log-opt max-size=1m --log-opt max-file=2     --mount "type=bind,src=$root/config,dst=/config,readonly"     --mount "type=bind,src=$root/state,dst=/state" --mount "type=bind,src=$root/telemetry,dst=/telemetry"     astra-mobile-api:m2
for attempt in 1 2 3 4 5; do
    code=$(curl -sS --max-time 2 -o /dev/null -w '%{http_code}' http://127.0.0.1:18765/health || true)
    if [ "$code" = 401 ]; then break; fi
    sleep 2
done
test "$code" = 401
"$tailscale" serve --bg --https=8443 --set-path=/mobile-api http://127.0.0.1:18765
"$tailscale" serve status
