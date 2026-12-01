#!/usr/bin/env bash
# Installs a separate service and one restricted, host-key-pinned operator profile.
set -euo pipefail
source_dir=$1
[[ $EUID = 0 && -f $source_dir/server.py ]]
for spec in astra-terminal astra-nexus-ops; do
    if ! getent passwd "$spec" >/dev/null; then
        shell=/usr/sbin/nologin
        [[ $spec != astra-nexus-ops ]] || shell=/bin/bash
        useradd --system --user-group --create-home --home-dir "/var/lib/$spec" --shell "$shell" "$spec"
    fi
done
install -d -m 0755 /opt/astra-terminal /opt/astra-terminal/web /etc/astra-terminal
install -d -o astra-terminal -g astra-terminal -m 0700 /var/lib/astra-terminal /var/lib/astra-terminal/keys
install -m 0644 "$source_dir/server.py" /opt/astra-terminal/server.py
for file in index.html terminal.js terminal.css xterm.js xterm.css xterm-LICENSE.txt Rajdhani.ttf; do
    install -m 0644 "$source_dir/web/$file" "/opt/astra-terminal/web/$file"
done
if [[ ! -e /var/lib/astra-terminal/keys/core ]]; then
    runuser -u astra-terminal -- ssh-keygen -q -t ed25519 -N '' -f /var/lib/astra-terminal/keys/core
fi
install -d -m 0755 /var/lib/astra-nexus-ops/.ssh
if [[ ! -e /var/lib/astra-nexus-ops/.ssh/authorized_keys ]]; then
    (printf 'restrict,pty,from="127.0.0.1" '; cat /var/lib/astra-terminal/keys/core.pub)         > /var/lib/astra-nexus-ops/.ssh/authorized_keys
    chmod 0644 /var/lib/astra-nexus-ops/.ssh/authorized_keys
fi
if [[ ! -e /etc/astra-terminal/known_hosts ]]; then
    (printf '127.0.0.1 '; cut -d ' ' -f 1,2 /etc/ssh/ssh_host_ed25519_key.pub) >/etc/astra-terminal/known_hosts
    chmod 0644 /etc/astra-terminal/known_hosts
fi
if [[ ! -e /etc/astra-terminal/profiles.json ]]; then
    cat >/etc/astra-terminal/profiles.json <<'JSON'
{"ASTRA-CORE":{"host":"127.0.0.1","user":"astra-nexus-ops","port":22,"identity":"/var/lib/astra-terminal/keys/core"}}
JSON
    chmod 0644 /etc/astra-terminal/profiles.json
fi
if [[ ! -e /var/lib/astra-terminal/password.scrypt && -e $source_dir/password.scrypt ]]; then
    grep -Eq '^[a-f0-9]{64}:[a-f0-9]{128}$' "$source_dir/password.scrypt"
    install -o astra-terminal -g astra-terminal -m 0600 "$source_dir/password.scrypt" /var/lib/astra-terminal/password.scrypt
    rm -f "$source_dir/password.scrypt"
fi
install -m 0644 "$source_dir/astra-terminal.service" /etc/systemd/system/astra-terminal.service
systemctl daemon-reload
systemctl enable --now astra-terminal.service
for i in {1..20}; do
    curl -fsS --max-time 2 http://127.0.0.1:8767/api/status && break
    sleep .5
done
runuser -u astra-terminal -- ssh -F /dev/null -oBatchMode=yes -oIdentitiesOnly=yes \
    -oStrictHostKeyChecking=yes -oUserKnownHostsFile=/etc/astra-terminal/known_hosts \
    -oGlobalKnownHostsFile=/dev/null -oConnectTimeout=5 -i /var/lib/astra-terminal/keys/core \
    astra-nexus-ops@127.0.0.1 'hostname; whoami; uptime'
