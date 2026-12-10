#!/bin/sh
set -eu
test "$(id -u)" = 0
stage=$1
root=/volume1/docker/astra-mobile-m3
m2=/volume1/docker/astra-mobile-m2
docker=/usr/local/bin/docker
tailscale=/var/packages/Tailscale/target/bin/tailscale
test -f "$m2/config/auth.json"
test ! -e "$root"
if "$docker" inspect --type=container astra-mobile-dispatcher >/dev/null 2>&1; then exit 1; fi
"$tailscale" serve status --json | /usr/bin/python3 -c 'import json,sys; d=json.load(sys.stdin); assert set(d.get("TCP",{}))=={"8443"} and not d.get("AllowFunnel"); h=next(iter(d["Web"].values()))["Handlers"]; assert h["/mobile-api"]["Proxy"]=="http://127.0.0.1:18765" and "/mobile-api/push" not in h'
local_code() {
    /usr/bin/curl -s --max-time 2 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$1/$2" || true
}
test "$(local_code 18765 health)" = 401
test "$(local_code 18766 health)" = 000
context=$(mktemp -d)
trap 'rm -f "$context/server.py" "$context/push.py" "$context/Dockerfile"; rmdir "$context"' EXIT
cp "$stage/server.py" "$stage/push.py" "$context/"
cp "$stage/Dockerfile.push" "$context/Dockerfile"
"$docker" build -t astra-mobile-dispatcher:m3 "$context"
install -d -m 0755 "$root"
install -d -m 0700 -o 65532 -g 65532 "$root/state"
install -d -m 0755 -o 65532 -g 65532 "$root/telemetry"
# The sidecar creates private state with umask 077. The setgid telemetry directory
# grants the existing CORE SSH collector read-only access through the NAS users group.
group=$(id -g dadmin)
chown 65532:"$group" "$root/telemetry"
chmod 2750 "$root/telemetry"
"$docker" run -d --name astra-mobile-dispatcher --restart unless-stopped --network host --read-only \
    --user 65532:65532 --cap-drop ALL --security-opt no-new-privileges \
    --memory 128m --cpu-shares 128 --pids-limit 32 --log-opt max-size=1m --log-opt max-file=2 \
    --mount "type=bind,src=$m2/config,dst=/config,readonly" \
    --mount "type=bind,src=$root/state,dst=/state" \
    --mount "type=bind,src=$root/telemetry,dst=/telemetry" astra-mobile-dispatcher:m3
for attempt in 1 2 3 4 5; do
    if [ "$(local_code 18766 health)" = 401 ] && test -s "$root/telemetry/dispatcher.json"; then break; fi
    sleep 2
done
test "$(local_code 18766 health)" = 401
test -s "$root/telemetry/dispatcher.json"
"$tailscale" serve --bg --https=8443 --set-path=/mobile-api/push http://127.0.0.1:18766
"$docker" inspect --format '{{.State.Status}} {{.HostConfig.RestartPolicy.Name}} {{.HostConfig.Memory}} {{.HostConfig.PidsLimit}}' astra-mobile-dispatcher
"$tailscale" serve status
