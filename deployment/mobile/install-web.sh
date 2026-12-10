#!/bin/sh
set -eu
test "$(id -u)" = 0
stage=$1
docker=/usr/local/bin/docker
tailscale=/var/packages/Tailscale/target/bin/tailscale
scheme=http
upstream="${scheme}://127.0.0.1:18767"

"$tailscale" serve status --json | /usr/bin/python3 -c '
import json, sys
d = json.load(sys.stdin)
assert set(d.get("TCP", {})) == {"8443"} and not d.get("AllowFunnel")
h = next(iter(d["Web"].values()))["Handlers"]
assert "/mobile-api" in h and "/mobile-api/push" in h
'

if "$docker" inspect --type=container astra-mobile-web >/dev/null 2>&1; then
    "$docker" rm -f astra-mobile-web >/dev/null
fi

context=$(mktemp -d)
trap 'rm -rf "$context"' EXIT
cp "$stage/web_server.py" "$context/web_server.py"
cp "$stage/Dockerfile.web" "$context/Dockerfile"
cp -R "$stage/web" "$context/web"
"$docker" build -t astra-mobile-web:m4 "$context"

"$docker" run -d --name astra-mobile-web --restart unless-stopped --network host --read-only \
    --user 65532:65532 --cap-drop ALL --security-opt no-new-privileges \
    --memory 64m --cpu-shares 64 --pids-limit 16 --log-opt max-size=1m --log-opt max-file=2 \
    astra-mobile-web:m4

for attempt in 1 2 3 4 5; do
    code=$(/usr/bin/curl -sS --max-time 2 -o /dev/null -w '%{http_code}' "${upstream}/" || true)
    if [ "$code" = 200 ]; then break; fi
    sleep 1
done
test "$code" = 200

"$tailscale" serve --bg --https=8443 --set-path=/ "$upstream"
"$docker" inspect --format '{{.State.Status}} {{.HostConfig.RestartPolicy.Name}} {{.HostConfig.Memory}}' astra-mobile-web
"$tailscale" serve status
