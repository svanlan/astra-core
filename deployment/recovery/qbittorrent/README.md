# qBittorrent startup on FILES

Compose already waits for healthy Gluetun and gives both containers the
`unless-stopped` policy. A daemon startup can still leave qBittorrent exited
128 with “cannot join network of a non running container”. The FILES timer
checks the existing containers about once per minute.

The watchdog starts only the stopped qBittorrent container matching this
specific failure, using its exact Docker ID. It verifies the protected
namespace and Gluetun health before and after starting. The local Web UI must
return HTTP 200, 401 or 403. A 401 or 403 confirms responsiveness and indicates
that authenticated API monitoring is still needed. It never restarts a running
container, recreates a container, or changes VPN or port-forward settings.

Create `/usr/local/etc/astra-qbit-recovery/maintenance` as root before an
intentional shutdown. Remove it to resume. Two attempts per container are
allowed, at least five minutes apart. Successful Web UI verification clears
the incident. After a retry-limit incident, inspect the cause before resetting
the root-owned attempts file. The current report is `status.json` in the same
directory. Recovery events are recorded in the watchdog service journal.

On FILES, an administrator can run
`python3 /usr/local/etc/astra-qbit-recovery/watchdog.py diagnose`. Stop and
disable `astra-qbit-watchdog.timer` to roll back scheduling. The Core status
timer only copies the sanitized report and has no recovery authority.

Gluetun has an existing forwarded-port hook. Its script was writable by
non-root accounts, and the unauthenticated Web UI returns 403. The watchdog
does not replay the hook. Verify the current forwarded port and authenticated
qBittorrent preference before authorizing a separate hook correction.
