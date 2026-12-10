#!/bin/sh
set -eu
test "$(id -u)" = 0
stage=$(readlink -f "$1")
docker=/usr/local/bin/docker
tailscale=/var/packages/Tailscale/target/bin/tailscale
root=/volume1/docker/astra-mobile-terminal
old=http://127.0.0.1:18767
new=http://127.0.0.1:18768
bridge=http://127.0.0.1:18769
test ! -e "$root"
for container in astra-mobile-web-terminal astra-mobile-terminal-api; do
    if "$docker" inspect --type=container "$container" >/dev/null 2>&1; then exit 1; fi
done
"$tailscale" serve status --json | /usr/bin/python3 -c '
import json,sys
d=json.load(sys.stdin)
assert set(d["TCP"])=={"8443"} and not d.get("AllowFunnel")
h=next(iter(d["Web"].values()))["Handlers"]
assert h["/"]["Proxy"]=="http://127.0.0.1:18767"
assert "/mobile-api" in h and "/mobile-api/push" in h and "/mobile-api/terminal" not in h
'
"$docker" inspect --type=container astra-mobile-web >/dev/null
context=$(mktemp -d)
trap 'rm -rf "$context"' EXIT
mkdir "$context/api" "$context/web"
cp "$stage/server.py" "$stage/terminal_api.py" "$context/api/"
cp "$stage/Dockerfile.terminal" "$context/api/Dockerfile"
cp "$stage/web_server.py" "$context/web/"
cp "$stage/Dockerfile.web" "$context/web/Dockerfile"
cp -R "$stage/web" "$context/web/web"
"$docker" build -t astra-mobile-terminal-api:recovery "$context/api"
# Keep the existing PWA on port 18767 as the immediate rollback.
sed 's/18767/18768/' "$stage/web_server.py" > "$context/web/web_server.py"
"$docker" build -t astra-mobile-web:recovery "$context/web"
install -d -m 0700 -o 65532 -g 65532 "$root"
install -m 0400 -o 65532 -g 65532 "$stage/terminal.key" "$root/terminal.key"
run() {
    "$docker" run -d --restart unless-stopped --network host --read-only --user 65532:65532 \
      --cap-drop ALL --security-opt no-new-privileges --memory 64m --cpu-shares 64 \
      --log-opt max-size=1m --log-opt max-file=2 "$@"
}
run --name astra-mobile-terminal-api --mount "type=bind,src=$root,dst=/config,readonly" astra-mobile-terminal-api:recovery
run --name astra-mobile-web-terminal astra-mobile-web:recovery
for attempt in 1 2 3 4 5; do
    web_code=$(/usr/bin/curl -s --max-time 2 -o /dev/null -w '%{http_code}' "$new/" || true)
    api_code=$(/usr/bin/curl -s --max-time 2 -o /dev/null -w '%{http_code}' "$bridge/home" || true)
    if [ "$web_code:$api_code" = 200:401 ]; then break; fi
    sleep 2
done
test "$web_code:$api_code" = 200:401
"$docker" exec -i astra-mobile-terminal-api python - <<'PYTHON'
import json
from pathlib import Path
from urllib.request import Request, urlopen
from uuid import uuid4
from cryptography.fernet import Fernet

cipher = Fernet(Path("/config/terminal.key").read_bytes().strip())
nonce = str(uuid4())
body = cipher.encrypt(json.dumps({"id": nonce, "action": "home", "arguments": {}}).encode())
with urlopen(Request("http://192.168.68.85:8765/v1/mobile/terminal", data=body), timeout=10) as response:
    reply = json.loads(cipher.decrypt(response.read(750001), ttl=30))
assert reply["id"] == nonce and isinstance(reply["data"]["areas"], list)
print("Encrypted CORE home read verified.")
PYTHON
"$tailscale" serve --bg --https=8443 --set-path=/mobile-api/terminal "$bridge"
if ! "$tailscale" serve --bg --https=8443 --set-path=/ "$new"; then
    "$tailscale" serve --https=8443 --set-path=/mobile-api/terminal off || true
    "$tailscale" serve --bg --https=8443 --set-path=/ "$old"
    exit 1
fi
rm -f "$stage/terminal.key"
"$tailscale" serve status
