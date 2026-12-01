#!/bin/bash
set -euo pipefail
umask 077
[[ $EUID == 0 ]]
store=/etc/credstore.encrypted
encrypted="$store/astra-vault-key"
escrow=/etc/astra/backup/astra-vault-key.recovery.age
install -d -o root -g root -m 0700 "$store"
install -d -o root -g root -m 0755 /etc/systemd/system/astra-core.service.d
if [[ ! -e $encrypted ]]; then
    [[ ! -e $escrow && -s /etc/astra/backup/recipient.txt ]]
    stage=$(mktemp -d "$store/.astra-vault.XXXXXXXX")
    trap 'rm -rf -- "$stage"' EXIT
    /usr/bin/python3 -c 'import secrets; print(secrets.token_urlsafe(32) + "=")' >"$stage/plain"
    systemd-creds encrypt --with-key=host --name=astra-vault-key "$stage/plain" "$stage/credential"
    age -R /etc/astra/backup/recipient.txt -o "$stage/escrow" "$stage/plain"
    scp -O -i /home/dadmin/.ssh/astra_backup_ed25519 -o UserKnownHostsFile=/home/dadmin/.ssh/known_hosts \
        -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=10 "$stage/escrow" \
        dadmin@192.168.68.83:/volume2/Backup/ASTRA-Backups/.astra-vault-key.recovery.age.partial
    local_hash=$(sha256sum "$stage/escrow" | cut -d' ' -f1)
    nas=(runuser -u dadmin -- ssh -i /home/dadmin/.ssh/astra_backup_ed25519 -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=10 dadmin@192.168.68.83)
    remote_hash=$("${nas[@]}" 'sha256sum /volume2/Backup/ASTRA-Backups/.astra-vault-key.recovery.age.partial' | cut -d' ' -f1)
    [[ "$local_hash" == "$remote_hash" ]]
    "${nas[@]}" 'cd /volume2/Backup/ASTRA-Backups && chmod 600 .astra-vault-key.recovery.age.partial && ln .astra-vault-key.recovery.age.partial astra-vault-key.recovery.age && rm .astra-vault-key.recovery.age.partial'
    install -m 0600 "$stage/escrow" "$escrow"
    install -m 0600 "$stage/credential" "$encrypted"
fi
[[ -s $escrow && -s $encrypted ]]
printf '[Service]\nLoadCredentialEncrypted=astra-vault-key:%s\n' "$encrypted" \
    >/etc/systemd/system/astra-core.service.d/60-astra-vault.conf
chmod 0644 /etc/systemd/system/astra-core.service.d/60-astra-vault.conf
systemctl daemon-reload
