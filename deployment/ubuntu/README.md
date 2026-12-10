# ASTRA Core on Ubuntu 24.04 and 26.04 LTS

The scripts target x86-64 Ubuntu **Desktop or Server**. Platform validation uses
`/etc/os-release` (`ID=ubuntu`, `VERSION_ID=24.04` or `26.04`) and the distribution's Python.
Point release 26.04.1 retains `VERSION_ID=26.04`. Python patch versions within the validated minor
are accepted, including Python 3.14.4.

| OS | Python | Deployment profile | Current scope |
| --- | --- | --- | --- |
| Ubuntu 24.04 | 3.12 | `voice` (default) | Existing Core, recognition and Kokoro dependencies |
| Ubuntu 26.04, including Desktop 26.04.1 | 3.14 | `core` (explicit) | Core, Home Assistant, AI routing and Faster Whisper dependencies |
| Ubuntu 26.04 | 3.14 | `voice` | Rejected before installation or activation. Kokoro and Misaki require Python below 3.13. |

The [dependency compatibility record](COMPATIBILITY.md) distinguishes published wheel evidence,
local runtime checks, and checks still required on Linux. The Python 3.14 Core profile preserves the
speech API routes. Kokoro TTS requests report an engine-unavailable error until a supported voice
runtime is provisioned. Full voice support on Python 3.14 remains blocked by upstream package
requirements. The deployment does not override them, patch vendor metadata, or substitute a voice engine.

Start with a sudo-enabled user, network access to package repositories, and routes to the NAS and
any external Ollama host. No desktop login or graphical session is required by Core. The full voice
profile installs CPU Torch. Neither profile installs GPU drivers or downloads Ollama, Whisper,
or Kokoro inference weights. The voice profile installs Kokoro's English language support package.

## Layout and access

| Path | Contents and access |
| --- | --- |
| `/opt/astra/releases/` | Versioned releases and a virtual environment per release. The build account installs dependencies, then root owns the installed code. |
| `/opt/astra/current` | Symlink to the active release. |
| `/etc/astra/astra-core.env` | Private environment file, root-owned with mode `0600`. The systemd manager reads it and supplies the variables to Core. |
| `/var/lib/astra/` | Data owned by the dedicated `astra` service account, mode `0700`. Default DB is `conversations.sqlite3`. Includes `backups/` and `model-cache/`. |
| systemd journal | Service logs readable through `journalctl`. HTTP access logs are disabled. |

The unit runs one worker as `astra` with no Linux capabilities. It has a private temporary directory,
read-only system files, and writable service state. Keep the database on local storage. For a
nonstandard database location, set an absolute `ASTRA_MEMORY_DB`, create a private writable directory
owned by `astra`, and add it to `ReadWritePaths` in a systemd drop-in. NAS storage can hold copies of
verified backups when mounted and intentionally made writable to `astra`.

## Prepare the Ubuntu host

Copy a reviewed ASTRA source tree to your Ubuntu user's home directory. Transfer the source
without the Mac's `.env`, SQLite data, `build/`, model caches, or virtual environments. From the
reviewed source directory, run:

```bash
# Ubuntu Desktop 26.04.1 / Python 3.14.4
sudo env ASTRA_DEPLOY_PROFILE=core bash deployment/ubuntu/install.sh
# Ubuntu 24.04 / Python 3.12, full voice profile
# sudo env ASTRA_DEPLOY_PROFILE=voice bash deployment/ubuntu/install.sh
sudoedit /etc/astra/astra-core.env
sudo bash deployment/ubuntu/healthcheck.sh --config
```

The installer prepares a release and systemd unit. It leaves starting and enabling the service to
the operator and preserves an existing environment file. In that file use normal systemd
`EnvironmentFile` assignments, without `export`, shell substitutions, or variable references.
Fields that contain spaces or JSON may be single-quoted. Avoid placing secrets on command lines or
in shell history. Keep the real file out of Git and use `sudoedit` for changes.

- `ASTRA_HOST` defaults to `localhost`. For LAN clients set it to the Mini PC's reserved LAN IP
  or use `0.0.0.0` with firewall restrictions. The default `ASTRA_PORT` is `8765`.
- `ASTRA_API_KEY` is required on a non-loopback bind. Reuse the existing Core bearer token if
  appropriate, or prepare a replacement and enter it on clients. This key is separate from the
  Home Assistant token, the OpenAI key, and the per-terminal credential.
- `ASTRA_MEMORY_DB` defaults to `/var/lib/astra/conversations.sqlite3` under the Ubuntu unit. The
  unsupervised macOS default remains `~/.local/share/astra/conversations.sqlite3`.
- For Home Assistant, carry over the existing `HOME_ASSISTANT_*` settings including the URL, token,
  allowlists, aliases, and zones. Keep them in Core's environment. Start with a read-only inventory
  check after cutover.
- The [environment template](astra-core.env.example) lists the supported settings. The existing
  [Core configuration guide](../../README.md) describes AI routing, speech models and lighting.

Use a DHCP reservation or an existing, proven LAN DNS name. Check name resolution from the tablet's
network before relying on a hostname. Restrict TCP 8765 to the trusted LAN. For example, on a host
where UFW is already active, use a rule such as
`sudo ufw allow from YOUR_TRUSTED_LAN_CIDR to any port 8765 proto tcp`, substituting the actual subnet.
If enabling UFW for the first time, preserve your SSH access before enabling it. Keep the port off
router forwarding and public interfaces. Existing HTTP means bearer tokens and speech traffic are
readable to parties who can observe that connection. Trusted LAN access is the current deployment
scope.

## Migrate from the Mac

### Inventory and optional parallel test

1. Verify the current Mac Core, tablet registration, Home Assistant room grouping, and a previously
   authorized test light. Record the old Core base URL and configuration **names**. Keep actual
   values in the existing secure location.
2. Identify the exact running Mac database from the environment or launch command that starts Core.
   If that launcher never sets `ASTRA_MEMORY_DB`, use the documented macOS default. Verify with
   the command below. A different shell may have different settings from the running service.
3. For a parallel test, use a separate SQLite snapshot, a separate base URL, and no production
   lighting mutations. Each Core must have its own writable DB. Test writes to the parallel DB
   will not transfer into the final snapshot.

### Final cutover

1. Stop or quiesce the Mac Core using its existing launch method after clients finish their current
   requests. Take a final verified snapshot on the Mac. Substitute the real source DB path and
   choose a new backup filename each time.

   ```bash
   cd ~/Astra
   umask 077
   python3 -m astra_core.state --db "/absolute/path/to/current/conversations.sqlite3" backup "$PWD/astra-cutover.sqlite3"
   python3 -m astra_core.state verify "$PWD/astra-cutover.sqlite3"
   scp "$PWD/astra-cutover.sqlite3" YOUR_USER@YOUR_UBUNTU_HOST:astra-cutover.sqlite3
   ```

   Backups use SQLite's online backup API and include committed WAL state. Keep the original Mac
   database and the verified snapshot. If the service remains active during a trial snapshot,
   transactions after the snapshot may be missing.
2. On Ubuntu, stage the incoming file with private permissions and restore it while Core is
   stopped. Run the commands from the reviewed ASTRA source directory.

   ```bash
   chmod 600 ~/astra-cutover.sqlite3
   sudo systemctl stop astra-core
   sudo install -o astra -g astra -m 0600 ~/astra-cutover.sqlite3 /var/lib/astra/backups/import.sqlite3
   sudo bash deployment/ubuntu/restore.sh /var/lib/astra/backups/import.sqlite3
   sudo bash deployment/ubuntu/healthcheck.sh --config
   sudo systemctl enable --now astra-core
   sudo bash deployment/ubuntu/healthcheck.sh
   ```

   Restore verifies SQLite integrity, foreign keys, and ASTRA tables. It keeps a verified backup
   of any prior Ubuntu DB and refuses to replace a DB with live or unrecovered sidecar files. If
   a sidecar remains after shutdown, inspect and recover it using SQLite. Preserve those files
   while investigating. Keep a known-good private copy through the verification window.
3. On the existing tablet app, open **Settings → ASTRA Core and Terminal**. Change the address to
   `http://SERVER_ADDRESS:8765`, enter the Core API token, and choose **Save and connect**. Keep the
   existing installation and its app data. Re-enter the token after restarting existing APK build 5.
   The optional build 6 update stores the bearer token with Android Keystore, encrypted in
   private non-backed-up storage and bound to the Core URL. An in-place APK update needs the
   same signing key. Migration itself works with build 5. If Keystore storage fails on a device,
   the app reports the failure and uses the token for the current session.
4. Confirm that the same terminal reconnects, the expected history and preferences reappear,
   and Lighting shows the expected rooms and states. Compare with Home Assistant before
   trying the established single-light and voice checks. Keep the Mac copy offline for rollback.

The database contains terminal credential hashes, preferences, active sessions, messages and
lighting follow-up context. Names and profiles are sent by the terminal at registration and repopulate
on restart. Unsaved, memory-disabled sessions live in RAM. Credentials and model configuration
come from the environment. Incoming audio is not part of the database.

## Routine operation and release rollback

```bash
sudo systemctl start astra-core
sudo systemctl stop astra-core
sudo systemctl restart astra-core
sudo systemctl status astra-core
sudo journalctl -u astra-core -f
sudo bash deployment/ubuntu/healthcheck.sh
sudo bash deployment/ubuntu/backup.sh
sudo env ASTRA_DEPLOY_PROFILE=core bash deployment/ubuntu/deploy.sh /home/YOUR_USER/astra-reviewed-source
# For a Git checkout, select the exact commit or tag.
sudo env ASTRA_DEPLOY_PROFILE=core bash deployment/ubuntu/deploy.sh /home/YOUR_USER/astra-checkout REVIEWED_GIT_REVISION
```

Set `ASTRA_DEPLOY_PROFILE=voice` for Ubuntu 24.04 updates that need Kokoro. Always pass the intended
profile on updates. It is an installer argument, supplied with `sudo env`, and does not belong in
the service environment file. The selected profile and `pip freeze` output are retained per release.

Release updates install dependencies in a new release directory. Before touching the running
release they run `pip check`, validate every installed distribution's `Requires-Python`, import the
native speech libraries, and test CTranslate2 CPU int8 and SciPy resampling. Voice releases also test
CPU PyTorch, spaCy's English model, eSpeak, and Kokoro phonemization without downloading inference
weights. A failure leaves the active release untouched. Review failed staging directories manually.
Use `sudo bash deployment/ubuntu/healthcheck.sh --dependencies` to repeat the selected release's checks.
After dependency verification, deployment stops Core, backs up SQLite,
validates configuration, switches the release pointer and checks readiness. Failed activation restores
the prior release pointer and restarts it if it was active. The deployment keeps the database and
backup. If a future release introduces an incompatible database change, stop Core and restore
the pre-update DB explicitly. To recover an interrupted update, stop Core, select the prior
known-good directory under `/opt/astra/releases`, and run the following:

```bash
sudo ln -s /opt/astra/releases/PRIOR_RELEASE /opt/astra/.recovery
sudo mv -Tf /opt/astra/.recovery /opt/astra/current
sudo systemctl reset-failed astra-core
sudo systemctl start astra-core
sudo bash deployment/ubuntu/healthcheck.sh
```

Choose a private backup directory or a new filename as an optional argument to `backup.sh`.
Keep several dated backups, including the pre-cutover copy, until routine operation has been
verified. Review retention and delete only copies you intend to remove. Neither deployment nor
backup scripts prune automatically. For cutover rollback, stop Ubuntu Core, repoint the tablet
to the old Mac URL, enter the old Core token if requested, and start the Mac Core. Preserve a
separate backup of Ubuntu data first if it contains new turns. Those turns do not appear in the
original Mac snapshot automatically. Do not share one writable DB between hosts.

## AI and voice options

- **Home Assistant only.** Enable Home Assistant and its allowlist. Leave AI model names unset.
  Lighting via the touchscreen works independently of AI. Voice and AI requests may report
  that their models are unavailable.
- **Cloud AI.** Set `ASTRA_CLOUD_ENABLED=true`, `ASTRA_OPENAI_MODEL`, and `OPENAI_API_KEY`. Choose
  the desired terminal mode and use the existing explicit cloud consent flow.
- **CPU local AI.** Install Ollama independently and choose a model appropriate for 32 GB RAM and
  your latency needs. Set `ASTRA_OLLAMA_MODEL` and leave GPU setup optional. An external Ollama
  server can use the same API via a private URL in `ASTRA_OLLAMA_URL`.
- **Voice on the Python 3.12 profile.** Faster Whisper defaults to CPU and int8. Kokoro defaults to CPU and needs its model
  and voice weights on first use. The systemd cache uses `/var/lib/astra/model-cache`. Warm the
  required models through Core before the cutover or provision the same cache with correct
  ownership. Existing Piper settings remain available if its executable and voice files are
  provisioned separately. Neither provider needs to work for Core readiness.

## Troubleshooting

- Start failures: run `healthcheck.sh --config` and check `journalctl -u astra-core -n 100`.
  Correct missing settings, ownership, or the service's writable DB path. A dependency failure occurs
  before release activation. Read the preflight package and Python-version report. On Python 3.14,
  use the explicit Core profile, or keep the full voice service on Ubuntu 24.04/Python 3.12. If systemd hit its
  restart limit, correct the issue and run `sudo systemctl reset-failed astra-core` before starting.
- `/health` reports process liveness. `/ready` reports whether SQLite can accept a write transaction.
  Neither endpoint exposes configuration or integration details. Local diagnostics separately
  checks Home Assistant REST reachability and Ollama model availability. Cloud configuration is
  checked without a paid request. A healthy Core can have offline integrations.
- If SQLite is locked, check for another service or manual writer using that path. If the port
  is in use, inspect it with `sudo ss -ltnp`. Keep a single service instance for the production DB.
- If the tablet cannot connect, verify the configured Core URL, LAN bind, firewall, bearer token,
  DNS, and any Wi-Fi client isolation. Use the reserved IP to isolate a DNS failure.
- If Home Assistant is unreachable, check the private URL, token, and routing to the NAS. If
  Ollama is unavailable, check its bind address and installed model tag. Core keeps running.

[systemd service execution](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html) ·
[Python SQLite backup API](https://docs.python.org/3/library/sqlite3.html#sqlite3.Connection.backup) ·
[Android Keystore](https://developer.android.com/privacy-and-security/keystore)

## Implementation files

| File | Change |
| --- | --- |
| `astra_core/__main__.py` | Configuration preflight, local diagnostics, and graceful service shutdown. |
| `astra_core/operations.py` | Secret-safe validation, SQLite write check, and optional integration probes. |
| `astra_core/api.py` | Additive `/ready` route. |
| `astra_core/config.py`, `astra_core/intelligence.py` | Omit bearer and cloud keys from configuration representations. |
| `astra_core/state.py` | Verified online backup and offline restore with a recovery snapshot. |
| `deployment/ubuntu/install.sh` | Ubuntu prerequisite checks, dedicated accounts, permissions, and initial release preparation. |
| `deployment/ubuntu/deploy.sh` | Release staging, pre-update backup, health check, and release rollback. |
| `deployment/ubuntu/common.sh` | Shared Ubuntu paths, lock, and unprivileged command execution. |
| `deployment/ubuntu/backup.sh` | Backup using the production DB path. |
| `deployment/ubuntu/restore.sh` | Stopped-service check and restore. |
| `deployment/ubuntu/healthcheck.sh` | Run preflight or local diagnostics under the service account. |
| `deployment/ubuntu/astra-core.service`, `astra-core.env.example` | systemd unit and safe production template. |
| `android/src/org/astra/terminal/CoreTokenStore.java` | Per-server Android Keystore token storage. |
| `voice/CoreClient.cpp`, `screens/CoreSettings.qml`, `CMakeLists.txt` | Use encrypted storage on Android, update its token label, and increment the Android build code. |
| `tests/test_operations.py` | Configuration, diagnostics, WAL backup, and restored terminal and history checks. |
| `.gitignore`, `.env.example`, `README.md`, `deployment/ubuntu/README.md` | Secret and backup ignore rules, deployment entry point, and migration runbook. |

## Commands for the planned 26.04.1 Desktop host

Run these **on Ubuntu**, from a reviewed source tree at `~/Astra`, when ready to prepare the host.
The target address supplied for planning is `192.168.68.85`. It is not embedded in application code.
These commands prepare and validate a release; enabling Core and migrating data remain separate
operator actions in the cutover runbook.

```bash
cd ~/Astra
python3 --version
uname -m
sudo env ASTRA_DEPLOY_PROFILE=core bash deployment/ubuntu/install.sh
sudoedit /etc/astra/astra-core.env
sudo bash deployment/ubuntu/healthcheck.sh --config
sudo bash deployment/ubuntu/healthcheck.sh --dependencies
```

When eventually configuring LAN access, use `ASTRA_HOST=192.168.68.85` and `ASTRA_PORT=8765`
in the private service environment and provide a Core bearer token. The tablet can then be set to
`http://192.168.68.85:8765`. Follow the existing final-snapshot, restore, service-start, and rollback
steps only at the planned cutover. The current Mac configuration is independent of this preparation.
# Routine Android builds

Use [the build-and-push workflow](../../docs/build-and-push.md) from Mac Terminal.
It packages the APK and deploys matching Core to `dadmin@192.168.68.85` automatically
using the release checks described below. Initial installation and migration remain
separate administration tasks.


## Production release rollback

From trusted repository source on CORE, copy `rollback-release.sh` and
`common.sh` together. Check the exact target without changing the service:

```sh
bash deployment/ubuntu/rollback-release.sh --check 20261202T170545Z-c0dw1y
```

Compare database schema and migration changes between the active and target
releases. Confirm the target supports the current persistent data and that
a verified encrypted backup is available. If compatibility is uncertain,
use the separate offline recovery procedure in [the backup guide](nexus-backup/README.md).
Record the active release, then, only during approved downtime, run:

```sh
sudo bash deployment/ubuntu/rollback-release.sh --apply 20261202T170545Z-c0dw1y
curl -fsS http://127.0.0.1:8765/ready
systemctl status astra-core --no-pager
```

Apply shares the deployment lock, takes the existing offline SQLite backup
with Core stopped, checks target configuration, switches the pointer and
starts Core. If activation fails, it selects the previous release and tries
to recover readiness. The script never replaces live database files. Check
NEXUS from ASTRA-2 and confirm terminal heartbeats and SENTINEL behavior.
NEXUS web assets follow the CORE pointer.

The updated pruning scripts honor an empty root-owned `.recovery-pin` in a
specific release or APK directory. Maintain pins under the corresponding
update or publication lock and use the updated scripts for future deploys
and APK publication. The normal five-artifact window still applies to
unpinned older artifacts. See the [production baseline](../../DEPLOYMENT_STATUS.md)
for exact candidates.

For a tablet already on build 85, verify its published APK with the adjacent
`SHA256SUMS` and signer, then reinstall in place only when needed with
`adb -s SERIAL install -r ASTRA-build-85.apk`. Preserve package identity and
data. For an installed version above the desired version, plan a signed
forward-version recovery build from the verified source and validate data
compatibility before installation. Android may reject in-place downgrades.
Never uninstall or clear tablet data to force a downgrade.
