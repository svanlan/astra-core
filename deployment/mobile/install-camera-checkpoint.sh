#!/bin/sh
set -eu
test "$(id -u)" = 0
stage=$(readlink -f "$1")
docker=/usr/local/bin/docker
tailscale=/var/packages/Tailscale/target/bin/tailscale
root=/volume1/docker/astra-mobile-terminal
test -f "$root/terminal.key"
mode=${2:-}
case "$mode" in
    "") prior_web=18768; prior_api=18769; web_port=18770; api_port=18771; release=cameras; prev_web_name=astra-mobile-web-terminal; prev_api_name=astra-mobile-terminal-api ;;
    --playback-fix) prior_web=18770; prior_api=18771; web_port=18772; api_port=18773; release=camera-playback; prev_web_name=astra-mobile-web-camera; prev_api_name=astra-mobile-terminal-camera-api ;;
    --safari-fix) prior_web=18772; prior_api=18773; web_port=18774; api_port=18775; release=camera-safari; prev_web_name=astra-mobile-web-camera-playback; prev_api_name=astra-mobile-terminal-camera-playback-api ;;
    --latency-fix) prior_web=18774; prior_api=18775; web_port=18776; api_port=18777; release=camera-latency; prev_web_name=astra-mobile-web-camera-safari; prev_api_name=astra-mobile-terminal-camera-safari-api ;;
    --terminal-expansion) prior_web=18776; prior_api=18777; web_port=18778; api_port=18779; release=terminal-expansion; prev_web_name=astra-mobile-web-camera-latency; prev_api_name=astra-mobile-terminal-camera-latency-api ;;
    --downloads) prior_web=18778; prior_api=18779; web_port=18780; api_port=18781; release=downloads; prev_web_name=astra-mobile-web-terminal-expansion; prev_api_name=astra-mobile-terminal-terminal-expansion-api ;;
    *) exit 2 ;;
esac
old_web=http://127.0.0.1:$prior_web
old_api=http://127.0.0.1:$prior_api
web=http://127.0.0.1:$web_port
api=http://127.0.0.1:$api_port
"$tailscale" serve status --json | /usr/bin/python3 -c '
import json, sys
d = json.load(sys.stdin)
assert set(d["TCP"]) == {"8443"} and not d.get("AllowFunnel")
handlers = next(iter(d["Web"].values()))["Handlers"]
assert handlers["/"]["Proxy"] == sys.argv[1]
assert handlers["/mobile-api/terminal"]["Proxy"] == sys.argv[2]
' "$old_web" "$old_api"
context=$(mktemp -d)
trap 'rm -rf "$context"' EXIT
mkdir "$context/api" "$context/web"
cp "$stage/server.py" "$context/api/"
sed "s/18769/$api_port/" "$stage/terminal_api.py" > "$context/api/terminal_api.py"
cp "$stage/Dockerfile.terminal" "$context/api/Dockerfile"
sed "s/18767/$web_port/" "$stage/web_server.py" > "$context/web/web_server.py"
cp "$stage/Dockerfile.web" "$context/web/Dockerfile"
cp -R "$stage/web" "$context/web/web"
"$docker" build -t astra-mobile-terminal-api:"$release" "$context/api"
"$docker" build -t astra-mobile-web:"$release" "$context/web"
run() {
    "$docker" run -d --restart unless-stopped --network host --read-only --user 65532:65532 \
      --cap-drop ALL --security-opt no-new-privileges --cpu-shares 64 \
      --log-opt max-size=1m --log-opt max-file=2 "$@"
}
api_name=astra-mobile-terminal-"$release"-api
web_name=astra-mobile-web-"$release"
if [ -z "$mode" ]; then api_name=astra-mobile-terminal-camera-api; web_name=astra-mobile-web-camera; fi
run --name "$api_name" --memory 192m \
    --mount "type=bind,src=$root,dst=/config,readonly" astra-mobile-terminal-api:"$release"
run --name "$web_name" --memory 64m astra-mobile-web:"$release"
for attempt in 1 2 3 4 5; do
    web_code=$(/usr/bin/curl -s --max-time 2 -o /dev/null -w '%{http_code}' "$web/" || true)
    api_code=$(/usr/bin/curl -s --max-time 2 -o /dev/null -w '%{http_code}' "$api/cameras" || true)
    if [ "$web_code:$api_code" = 200:401 ]; then break; fi
    sleep 2
done
test "$web_code:$api_code" = 200:401
"$docker" exec -i "$api_name" python - <<'PYTHON'
import json
from pathlib import Path
from urllib.request import Request, urlopen
from uuid import uuid4
from cryptography.fernet import Fernet

cipher = Fernet(Path("/config/terminal.key").read_bytes().strip())
nonce = str(uuid4())
body = cipher.encrypt(json.dumps({"id": nonce, "action": "cameras", "arguments": {}}).encode())
with urlopen(Request("http://192.168.68.85:8765/v1/mobile/terminal", data=body), timeout=12) as response:
    reply = json.loads(cipher.decrypt(response.read(750001), ttl=30))
assert reply["id"] == nonce and isinstance(reply["data"]["cameras"], list)
print("Authenticated CORE camera inventory:", len(reply["data"]["cameras"]))
PYTHON
"$tailscale" serve --bg --https=8443 --set-path=/mobile-api/terminal "$api"
if ! "$tailscale" serve --bg --https=8443 --set-path=/ "$web"; then
    "$tailscale" serve --bg --https=8443 --set-path=/mobile-api/terminal "$old_api"
    "$tailscale" serve --bg --https=8443 --set-path=/ "$old_web"
    exit 1
fi
# Safety guard: verify Tailscale Serve no longer routes to the superseded ports before removing containers.
active_proxies=$("$tailscale" serve status --json | /usr/bin/python3 -c '
import json, sys
d = json.load(sys.stdin)
handlers = next(iter(d.get("Web", {}).values()), {}).get("Handlers", {})
print(" ".join(str(h.get("Proxy", "")) for h in handlers.values() if isinstance(h, dict)))
')
remove_if_unrouted() {
    name=$1
    port=$2
    case "$name" in
        "$web_name"|"$api_name"|astra-mobile-api|astra-mobile-dispatcher)
            echo "Refusing to remove protected/active container: $name" >&2
            return 0
            ;;
    esac
    case " $active_proxies " in
        *"http://127.0.0.1:$port "*|*"http://127.0.0.1:$port/"*)
            echo "Refusing to remove container $name: port $port is still routed by Tailscale Serve" >&2
            return 0
            ;;
    esac
    if "$docker" inspect --type=container "$name" >/dev/null 2>&1; then
        "$docker" update --restart=no "$name" >/dev/null 2>&1 || true
        "$docker" stop "$name" >/dev/null 2>&1 || true
        "$docker" rm "$name" >/dev/null 2>&1 || true
    fi
}
remove_if_unrouted "$prev_web_name" "$prior_web"
remove_if_unrouted "$prev_api_name" "$prior_api"
"$tailscale" serve status
