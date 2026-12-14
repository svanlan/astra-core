#!/bin/sh
# Safe in-place update for ASTRA MOBILE 2100 web (18780) AND terminal bridge API (18781) on FILES
set -eu
test "$(id -u)" = 0
stage=$1
docker=/usr/local/bin/docker
web_port=18780
api_port=18781

context=$(mktemp -d)
trap 'rm -rf "$context"' EXIT

# 1. Build & swap web container (18780)
mkdir -p "$context/web_ctx" "$context/api_ctx"
sed "s/18767/${web_port}/" "$stage/web_server.py" > "$context/web_ctx/web_server.py"
cp "$stage/Dockerfile.web" "$context/web_ctx/Dockerfile"
cp -R "$stage/web" "$context/web_ctx/web"
"$docker" build -t astra-mobile-web:horizon "$context/web_ctx"

if "$docker" inspect --type=container astra-mobile-web-downloads >/dev/null 2>&1; then
    "$docker" rm -f astra-mobile-web-downloads >/dev/null
fi
"$docker" run -d --name astra-mobile-web-downloads --restart unless-stopped --network host --read-only \
    --user 65532:65532 --cap-drop ALL --security-opt no-new-privileges \
    --memory 64m --cpu-shares 64 --pids-limit 16 --log-opt max-size=1m --log-opt max-file=2 \
    astra-mobile-web:horizon

# 2. Build & swap terminal bridge API container (18781) preserving existing /config bind mount
cp "$stage/server.py" "$context/api_ctx/server.py"
sed "s/18769/${api_port}/" "$stage/terminal_api.py" > "$context/api_ctx/terminal_api.py"
cp "$stage/Dockerfile.terminal" "$context/api_ctx/Dockerfile"
"$docker" build -t astra-mobile-terminal-api:horizon "$context/api_ctx"

key_src=$("$docker" inspect --format '{{range .Mounts}}{{if eq .Destination "/config"}}{{.Source}}{{end}}{{end}}' astra-mobile-terminal-downloads-api 2>/dev/null || echo "/volume1/docker/astra-mobile-terminal")
if "$docker" inspect --type=container astra-mobile-terminal-downloads-api >/dev/null 2>&1; then
    "$docker" rm -f astra-mobile-terminal-downloads-api >/dev/null
fi
"$docker" run -d --name astra-mobile-terminal-downloads-api --restart unless-stopped --network host --read-only \
    --user 65532:65532 --cap-drop ALL --security-opt no-new-privileges \
    --memory 64m --cpu-shares 64 --pids-limit 32 --log-opt max-size=1m --log-opt max-file=2 \
    --mount "type=bind,src=${key_src},dst=/config,readonly" \
    astra-mobile-terminal-api:horizon

# 3. Rebuild & swap push dispatcher container (18766) preserving /config, /state, /telemetry
if "$docker" inspect --type=container astra-mobile-dispatcher >/dev/null 2>&1; then
    mkdir -p "$context/push_ctx"
    cp "$stage/server.py" "$stage/push.py" "$context/push_ctx/"
    cp "$stage/Dockerfile.push" "$context/push_ctx/Dockerfile"
    "$docker" build -t astra-mobile-dispatcher:m3 "$context/push_ctx"
    m2_cfg=$("$docker" inspect --format '{{range .Mounts}}{{if eq .Destination "/config"}}{{.Source}}{{end}}{{end}}' astra-mobile-dispatcher 2>/dev/null || echo "/volume1/docker/astra-mobile-m2/config")
    m3_state=$("$docker" inspect --format '{{range .Mounts}}{{if eq .Destination "/state"}}{{.Source}}{{end}}{{end}}' astra-mobile-dispatcher 2>/dev/null || echo "/volume1/docker/astra-mobile-m3/state")
    m3_tel=$("$docker" inspect --format '{{range .Mounts}}{{if eq .Destination "/telemetry"}}{{.Source}}{{end}}{{end}}' astra-mobile-dispatcher 2>/dev/null || echo "/volume1/docker/astra-mobile-m3/telemetry")
    "$docker" rm -f astra-mobile-dispatcher >/dev/null
    "$docker" run -d --name astra-mobile-dispatcher --restart unless-stopped --network host --read-only \
        --user 65532:65532 --cap-drop ALL --security-opt no-new-privileges \
        --memory 128m --cpu-shares 128 --pids-limit 32 --log-opt max-size=1m --log-opt max-file=2 \
        --mount "type=bind,src=${m2_cfg},dst=/config,readonly" \
        --mount "type=bind,src=${m3_state},dst=/state" \
        --mount "type=bind,src=${m3_tel},dst=/telemetry" \
        astra-mobile-dispatcher:m3
fi

# 4. Verify containers respond
for attempt in 1 2 3 4 5; do
    wcode=$(/usr/bin/curl -sS --max-time 2 -o /dev/null -w '%{http_code}' "http://127.0.0.1:${web_port}/" || true)
    acode=$(/usr/bin/curl -sS --max-time 2 -o /dev/null -w '%{http_code}' "http://127.0.0.1:${api_port}/home" || true)
    if [ "$wcode:$acode" = "200:401" ]; then break; fi
    sleep 1
done
test "$wcode:$acode" = "200:401"
echo "ASTRA MOBILE 2100 live: web=${web_port} (HTTP ${wcode}), bridge_api=${api_port} (HTTP ${acode})"
