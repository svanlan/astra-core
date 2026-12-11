#!/bin/sh
# Safe in-place update for ASTRA MOBILE HORIZON web container on FILES (port 18780)
set -eu
test "$(id -u)" = 0
stage=$1
docker=/usr/local/bin/docker
port=18780
upstream="http://127.0.0.1:${port}"

context=$(mktemp -d)
trap 'rm -rf "$context"' EXIT
sed "s/18767/${port}/" "$stage/web_server.py" > "$context/web_server.py"
cp "$stage/Dockerfile.web" "$context/Dockerfile"
cp -R "$stage/web" "$context/web"

"$docker" build -t astra-mobile-web:horizon "$context"

if "$docker" inspect --type=container astra-mobile-web-downloads >/dev/null 2>&1; then
    "$docker" rm -f astra-mobile-web-downloads >/dev/null
fi

"$docker" run -d --name astra-mobile-web-downloads --restart unless-stopped --network host --read-only \
    --user 65532:65532 --cap-drop ALL --security-opt no-new-privileges \
    --memory 64m --cpu-shares 64 --pids-limit 16 --log-opt max-size=1m --log-opt max-file=2 \
    astra-mobile-web:horizon

for attempt in 1 2 3 4 5; do
    code=$(/usr/bin/curl -sS --max-time 2 -o /dev/null -w '%{http_code}' "${upstream}/" || true)
    if [ "$code" = 200 ]; then break; fi
    sleep 1
done
test "$code" = 200
echo "ASTRA MOBILE HORIZON live on ${upstream} (HTTP ${code})"
"$docker" inspect --format '{{.State.Status}} {{.HostConfig.RestartPolicy.Name}} {{.HostConfig.Memory}}' astra-mobile-web-downloads
