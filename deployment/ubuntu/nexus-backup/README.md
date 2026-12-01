# NEXUS backup adapter

Install the socket and broker on Core with `sudo bash install.sh`. Deploy the
Core release separately. The socket is local and restricted to root and the
Core service group. The broker exposes a fixed set of operations against the
existing encrypted NAS job. The systemd timer remains the source of the schedule.

## Emergency conversation recovery

On a trusted recovery host, verify the encrypted archive against its recorded
publication SHA-256 and decrypt it with the offline age identity into a
restricted staging directory. Extract only the expected regular
`conversations.sqlite3` member. Verify it with `python -m astra_core.state
verify FILE` using the installed ASTRA release.

On Core, authorize the maintenance window, stop `astra-core`, and use the
existing `deployment/ubuntu/restore.sh` against the staged SQLite file. It
requires Core to be offline, verifies the input, and archives the previous
database before replacement. Start Core and verify readiness, the NEXUS
dashboard and tablet connectivity. Keep the pre-restore snapshot available
until recovery is confirmed. Handle any encrypted Core configuration recovery
separately under root.

Archives created after the coverage update contain the NEXUS SQLite database,
the Recovery Library, the existing NAS backup timer, and an encrypted
`manifest.json` with the producing release and a SHA-256 digest for each member.
Older archives contain only the original backup coverage.

For NEXUS recovery, decrypt with the offline identity on a trusted recovery
host. Check every member against the manifest and reject duplicates, unexpected
paths, symlinks, and hash mismatches. Stage `nexus-admin.sqlite3` in an isolated
directory and run SQLite `PRAGMA integrity_check` and
`PRAGMA foreign_key_check`. Verify the expected documents, personality
revisions, assignments, and audit tables there before considering any
production replacement. Stop Core before replacing its NEXUS database, retain a
verified pre-restore snapshot, refuse live SQLite sidecars, and install the
validated database atomically as `astra:astra` with mode 0600. Restart Core and
verify the dashboard, Personality Lab, Knowledge Library and tablet
connectivity. Restore Recovery Library files separately to staging and review
them before reinstalling a unit or running a script.

To add a future SQLite module, add its filename and required tables to
`DATABASES` and its manifest labels to `CATEGORIES` in `coverage.py`.
Credential Vault data requires its own explicit encryption and key-recovery
policy before inclusion.

## Credential Vault recovery

The online NEXUS database snapshot includes encrypted Vault rows. Its live
Fernet key is loaded from a separate, host-bound systemd credential and is
outside the regular archive. FILES stores the separate
`astra-vault-key.recovery.age` escrow beside the archives. Keep an independent
copy of that encrypted escrow and the offline age identity.

After a hardware failure, verify the restored NEXUS snapshot in isolation.
An authorized operator can decrypt the escrow on a trusted offline recovery
host and securely supply the key on standard input to
`systemd-creds encrypt --with-key=host --name=astra-vault-key - /etc/credstore.encrypted/astra-vault-key`
on the replacement Core. Install the same service credential mapping and
verify a configured connection before restoring normal operation. Avoid
printing the recovered key or placing it in shell arguments.
