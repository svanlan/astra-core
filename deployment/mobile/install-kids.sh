#!/bin/sh
# FILES only. Run with a verified iPad Tailscale IP and the staged gateway script.
set -eu
test "$(id -u)" = 0
ts=/var/packages/Tailscale/target/bin/tailscale
docker=/usr/local/bin/docker
device=$1
stage=$2
port=8444
name=astra-kids-private
root=/volume1/docker/$name
test ! -e "$root"
test -f "$stage/kids_gateway.py" && test ! -L "$stage/kids_gateway.py"
test "$("$docker" ps -aq --filter "name=^/${name}$")" = ""
"$ts" serve status --json | /usr/bin/python3 -c '
import json,sys
d=json.load(sys.stdin)
assert "8443" in d["TCP"] and "8444" not in d["TCP"] and not d.get("AllowFunnel")
'
host=$("$ts" status --json | /usr/bin/python3 -c 'import sys,json;print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))')
ips=$("$ts" status --json | /usr/bin/python3 -c '
import sys,json,ipaddress
target = str(ipaddress.ip_address(sys.argv[1]))
peers = [p for p in json.load(sys.stdin)["Peer"].values() if target in p["TailscaleIPs"] and p["OS"].lower() in ("ios","ipados")]
if len(peers)!=1: sys.exit("iPad not visible to FILES. Check the Tailscale grant.")
print(",".join(str(ipaddress.ip_address(ip)) for ip in peers[0]["TailscaleIPs"]))
' "$device")
image=$("$docker" inspect --type=container -f '{{.Image}}' astra-mobile-web-downloads)
install -d -m 0755 "$root"
install -m 0444 "$stage/kids_gateway.py" "$root/kids_gateway.py"
started=0
cleanup(){
    if [ "$started" = 1 ]; then "$docker" rm -f "$name" >/dev/null; fi
    rm -f "$root/kids_gateway.py"
    rmdir "$root"
}
trap cleanup EXIT
"$docker" run -d --name "$name" --restart unless-stopped --network host --read-only \
 --cap-drop ALL --security-opt no-new-privileges --user 65532:65532 --memory 96m --pids-limit 80 \
 --log-opt max-size=1m --log-opt max-file=2 --entrypoint python \
 --mount "type=bind,src=$root/kids_gateway.py,dst=/app/kids_gateway.py,readonly" \
 -e "KIDS_HOST=$host:$port" -e "KIDS_DEVICE_IPS=$ips" "$image" -B /app/kids_gateway.py
started=1
/usr/bin/python3 - <<'PY'
from http.client import HTTPConnection
import time
for i in range(8):
    try:
        c=HTTPConnection("127.0.0.1",18782,timeout=2)
        c.request("GET","/kids/")
        assert c.getresponse().status==403
        break
    except ConnectionRefusedError:
        time.sleep(.4)
else:
    raise SystemExit("Listener failed")
PY
"$ts" serve --bg --https="$port" http://127.0.0.1:18782
trap - EXIT
"$ts" serve status
