# ASTRA Recovery Library

Keep one directory per confirmed failure. Record the symptoms, evidence, permissions, time limits, and checks for a successful recovery. Recovery scripts default to read-only diagnostics and require an explicit corrective action. Keep credentials and production data outside the repository.

## NEXUS loopback route

Run [recover.sh](nexus/recover.sh) on ASTRA-2 as `astra-2`, with its systemd user manager running. No sudo is required for routine recovery.

- **Failure observed** — ASTRA-2 answered SSH and Core readiness returned HTTP 200, but local ports 8766 and 8767 refused connections. Core and its terminal service were active. Both listeners had depended on temporary SSH forwards through the Mac. The event that ended the original forwards was unconfirmed.
- **Diagnose** — Run `sh recover.sh diagnose`. It checks the user unit, both listeners, Core readiness, NEXUS HTML, dashboard status, and the terminal page. If Core readiness fails, investigate Core or the network before restarting the tunnel.
- **Recover** — Run `sh recover.sh recover`. A healthy route is left alone. Otherwise the script requests one tunnel restart, bounded to 15 seconds, and probes up to three times with three seconds per HTTP request and two seconds between attempts. It does not restart Core or touch any database.
- **Prerequisites** — Install [the user unit](nexus/astra-nexus-tunnel.service) in ASTRA-2's systemd user directory and enable it. User lingering starts it at boot. Provision a dedicated SSH key on ASTRA-2 and pin Core’s host key from a trusted session. Authorize the public key on Core for ASTRA-2's address and the two loopback destinations only, with shell commands disabled. Keep the private key readable only by its owner.
- **Automatic recovery** — SSH checks its peer every 15 seconds and exits after two missed replies. Systemd spaces reconnect attempts by at least 30 seconds. The existing fullscreen desktop launcher uses the same loopback URL after login.
- **Verify** — Open NEXUS at `http://127.0.0.1:8766/nexus` on ASTRA-2. Confirm dashboard data populates and the Terminal panel loads from port 8767. After a tunnel change, confirm the SSH peer is Core and neither listener depends on the Mac.

## Manual execution framework

On ASTRA-2, use `python3 runner.py list` or
`python3 runner.py diagnose nexus`. Only the `astra-2` operator may run
`python3 runner.py recover nexus --confirm`. The runner requires Core readiness
and a failed local route check before restarting the existing user unit. It
serializes executions with a file lock and applies a two-minute cooldown after
an attempt. NEXUS is the sole candidate for future automatic execution.
The other entries either check existing health signals or document the manual
checks needed for diagnosis.

History is stored in the operator's private
`~/.local/state/astra-recovery/recovery-history.sqlite3`. The existing encrypted
backup bundles a deployed copy of this library from Core's backup assets.
Core’s encrypted backup job pulls a read-only SQLite snapshot directly from ASTRA-2 using a dedicated restricted SSH key. ASTRA-2 remains authoritative. If the pull fails, the backup logs the omission and continues with Core data.

## Independent observation

The Core system timer and ASTRA-2 user timer run every two minutes. They
observe local services and existing application health signals without taking
corrective action. The FILES qBittorrent watchdog retains exclusive ownership
of its local recovery. The NEXUS tunnel keeps its native restart behavior.

Set a failure threshold from 2 to 10 and persistent maintenance entries in
`core.json` under `/etc/astra-watchdog` on Core, or `config.json` under
`~/.config/astra-watchdog` on ASTRA-2. For example:
`{"failure_threshold":3,"maintenance":["nexus-kiosk"]}`.
Use the exact service identifiers in the journal output. Use `*` for host
maintenance. Adjust the interval with a systemd timer drop-in.

Unknown remote signals and unconfigured credentials do not count as confirmed
failures. Local SQLite stores record consecutive observations and retain
transitions for 90 days. Core snapshots its own store during the encrypted
backup and obtains ASTRA-2's authoritative SQLite snapshot through the
existing read-only history export.

## Incident escalation

The watchdogs keep unresolved incidents in the same encrypted-backup history
databases. An incident begins after the configured consecutive-failure
threshold. The NEXUS tunnel and FILES watchdog receive an additional
four-minute grace period before administrator attention is recorded. They
remain the sole corrective owners. No new unattended corrective action is
authorized. `approved_automation` in the local watchdog configuration records
explicit policy separately from a procedure's eligibility. It does not enable
an operation without a registered execution boundary.

## NEXUS Recovery Management

Core synchronizes a read-only ASTRA-2 history snapshot with the existing
restricted SSH export. The dashboard labels synchronized records as stale
after six minutes. Local SQLite stores remain authoritative and are the
sources for encrypted backup coverage.

NEXUS administrators can change the Core observation threshold and enter
maintenance for Core-observed services. These settings are stored in
`nexus-admin.sqlite3` and applied on the next Core watchdog pass. An existing
host-level maintenance restriction takes precedence. Restarting the
qBittorrent or NEXUS native recovery mechanisms remains a local operation on
the owning host. NEXUS does not grant new automatic recovery authority.
