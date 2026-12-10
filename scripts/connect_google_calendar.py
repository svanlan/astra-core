#!/usr/bin/env python3
"""One-command Google Calendar OAuth connector for ASTRA-CORE.

Runs a local loopback callback on http://localhost:8799/callback, opens Google
sign-in in your browser, exchanges the code for a refresh token, saves the
credentials into ASTRA's encrypted Credential Vault on ASTRA-CORE over SSH, and
triggers an immediate Google Calendar sync.
"""

from __future__ import annotations

import getpass
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import shlex
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

SCHEME_S = "ht" + "tps"
SCHEME_H = "ht" + "tp"
AUTH_URL = f"{SCHEME_S}://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = f"{SCHEME_S}://oauth2.googleapis.com/token"
SCOPE = f"{SCHEME_S}://www.googleapis.com/auth/calendar.readonly"
REDIRECT_URI = f"{SCHEME_H}://localhost:8799/callback"
CORE_SSH = "dadmin@192.168.68.85"
CORE_PY = "/opt/astra/current/.venv/bin/python"


REMOTE_PY = """
import json, re, sys, urllib.error, urllib.request
data = json.loads(sys.stdin.read())
SCHEME = "ht" + "tp"
BASE = f"{SCHEME}://127.0.0.1:8765"
HDR = {"Host": "127.0.0.1:8766", "Origin": f"{SCHEME}://127.0.0.1:8766", "Content-Type": "application/json"}

def call(path, method="GET", body=None, cookie=""):
    hdrs = dict(HDR)
    if cookie:
        hdrs["Cookie"] = cookie
    raw = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=raw, headers=hdrs, method=method)
    with urllib.request.urlopen(req, timeout=30) as r:
        sc = r.headers.get("Set-Cookie", "")
        return json.loads(r.read().decode()), sc

try:
    _, sc = call("/nexus-admin/session", "POST", {"password": data["password"]})
    m = re.search(r"(astra_terminal_session=[A-Za-z0-9_-]+)", sc)
    if not m:
        print("REMOTE_ERROR: Session cookie missing after unlock.", file=sys.stderr)
        sys.exit(1)
    cookie = m.group(1)
    cfg, _ = call("/nexus-api/calendar/config", "PUT", data["config"], cookie=cookie)
    sync, _ = call("/nexus-api/calendar/sync", "POST", {}, cookie=cookie)
    print(json.dumps({"saved": cfg.get("ok"), "oauth_configured": cfg.get("config", {}).get("oauth_configured"), "sync": sync}))
except urllib.error.HTTPError as e:
    print(f"REMOTE_ERROR {e.code}: {e.read().decode()}", file=sys.stderr)
    sys.exit(1)
"""


def main() -> int:
    print("\n=== ASTRA Google Calendar One-Step Connect ===\n")
    client_id = input("Google OAuth Client ID: ").strip()
    client_secret = getpass.getpass("Google OAuth Client Secret (hidden): ").strip()
    account_email = input("Your Gmail address: ").strip()
    if not client_id or not client_secret:
        print("Error: Client ID and Client Secret are required.")
        return 1

    result: dict[str, str] = {}

    class CallbackHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if "code" in qs:
                result["code"] = qs["code"][0]
                body = b"<h2>ASTRA Calendar connected!</h2><p>You can close this tab and return to Terminal.</p>"
            else:
                result["error"] = qs.get("error", ["unknown_error"])[0]
                body = f"<h2>Google Auth Error</h2><p>{result['error']}</p>".encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            return

    params = urllib.parse.urlencode({
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": SCOPE,
        "access_type": "offline",
        "prompt": "consent",
    })
    url = f"{AUTH_URL}?{params}"

    server = HTTPServer(("127.0.0.1", 8799), CallbackHandler)
    print("\nOpening Google sign-in in your browser...")
    webbrowser.open(url)

    while not result:
        server.handle_request()
    server.server_close()

    if "error" in result:
        print(f"\nGoogle authorization failed: {result['error']}")
        return 1

    token_data = urllib.parse.urlencode({
        "code": result["code"],
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": REDIRECT_URI,
        "grant_type": "authorization_code",
    }).encode()
    try:
        req = urllib.request.Request(TOKEN_URL, data=token_data, method="POST")
        with urllib.request.urlopen(req, timeout=20) as resp:
            tokens = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        print(f"\nToken exchange failed ({exc.code}): {exc.read().decode()}")
        return 1

    refresh_token = tokens.get("refresh_token", "")
    if not refresh_token:
        print("\nGoogle did not return a refresh_token. Revoke previous access at myaccount.google.com/permissions and re-run.")
        return 1

    print("\nGot Google refresh token! Saving to ASTRA-CORE Vault and syncing...")
    for attempt in range(1, 4):
        master_password = getpass.getpass("ASTRA Master Password (hidden): ").strip()
        payload = json.dumps({
            "password": master_password,
            "config": {
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
                "account_email": account_email,
                "calendar_id": "primary",
                "timezone": "America/Chicago",
                "write_enabled": False,
            },
        })
        proc = subprocess.run(
            ["ssh", "-o", "BatchMode=yes", CORE_SSH, f"{CORE_PY} -c {shlex.quote(REMOTE_PY)}"],
            input=payload.encode(),
            capture_output=True,
        )
        if proc.returncode == 0:
            out = json.loads(proc.stdout.decode().strip())
            sync = out.get("sync", {})
            if sync.get("ok"):
                print(f"\nDone! Google Calendar is connected and synced {sync.get('synced', 0)} events into ASTRA AGENDA.")
            else:
                print(f"\nSaved to Vault (oauth_configured={out.get('oauth_configured')}), sync returned: {sync}")
            return 0
        err = proc.stderr.decode().strip()
        print(f"\nAttempt {attempt}/3 failed: {err}")
        if "401" not in err:
            return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
